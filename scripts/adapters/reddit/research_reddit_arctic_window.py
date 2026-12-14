"""Read a Reddit post's archived comments through Arctic Shift time windows.

Arctic Shift's public /api/comments/search caps each response at 100 rows,
but its ``after`` and ``before`` parameters accept Unix timestamps.  This
adapter walks both directions with overlapping one-second windows, deduplicates
by comment id, and preserves every raw response as a SHA-256-bound receipt.
It reads no cookies, tokens, login state or browser profile, and an archive
snapshot is never presented as a complete live comment tree unless the
anonymous time-window union reaches the public hint and both directions are
stagnant with clean responses.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths


import argparse
import datetime
import gzip
import hashlib
import http.client
import json
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

SCHEMA = "research-reddit-arctic-window-v1"
API = "https://arctic-shift.photon-reddit.com/api/comments/search"
POST_API = "https://arctic-shift.photon-reddit.com/api/posts/ids"
HEADERS = {
    "User-Agent": "deep-research-loop-reddit-arctic-window/1.0 (public read-only research)",
    "Accept": "application/json",
}


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def post_id(value: str) -> str:
    text = str(value or "").strip()
    parts = [part for part in urlsplit(text).path.split("/") if part] if "://" in text else [text]
    if "://" in text:
        parsed = urlsplit(text)
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
            "www.reddit.com", "reddit.com", "old.reddit.com", "redd.it"
        }:
            raise ValueError("reddit_url_required")
    if "comments" in parts:
        index = parts.index("comments")
        if index + 1 >= len(parts):
            raise ValueError("post_id_missing")
        candidate = parts[index + 1]
    elif parts:
        candidate = parts[0]
    else:
        raise ValueError("post_id_missing")
    if not candidate.isalnum() or not 4 <= len(candidate) <= 20:
        raise ValueError("invalid_post_id")
    return candidate


def canonical_id(row: dict[str, Any]) -> str:
    value = str(row.get("id") or row.get("name") or "").replace("t1_", "")
    return value


def parse_rows(payload: Any) -> list[dict[str, Any]]:
    rows = payload.get("data") if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        return []
    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        data = row.get("data") if isinstance(row.get("data"), dict) else row
        if not isinstance(data.get("body"), str):
            continue
        out.append({
            "id": canonical_id(data),
            "parent_id": data.get("parent_id"),
            "link_id": data.get("link_id"),
            "author": data.get("author"),
            "body": data["body"][:12000],
            "created_utc": data.get("created_utc"),
            "score": data.get("score"),
            "permalink": data.get("permalink"),
            "subreddit": data.get("subreddit"),
            "source": "arctic_shift_window",
        })
    return [row for row in out if row["id"]]


def timestamp(row: dict[str, Any]) -> int | None:
    value = row.get("created_utc")
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def fetch(url: str, timeout: int, retries: int) -> dict[str, Any]:
    events: list[dict[str, Any]] = []
    for attempt in range(retries + 1):
        try:
            with urlopen(Request(url, headers=HEADERS), timeout=timeout) as response:
                raw = response.read(30_000_001)
                return {"http_status": response.status, "raw": raw[:30_000_000],
                        "error": None, "events": events}
        except http.client.IncompleteRead as exc:
            if attempt < retries:
                events.append({"attempt": attempt + 1, "status": None,
                               "action": "bounded_read_retry", "reason": "incomplete_read",
                               "pause_seconds": 1})
                time.sleep(1)
                continue
            return {"http_status": None, "raw": b"", "error": "incomplete_read",
                    "events": events}
        except HTTPError as exc:
            body = exc.read(4096)
            error = f"http_{exc.code}"
            if exc.code == 422 and attempt < retries:
                events.append({"attempt": attempt + 1, "status": exc.code,
                               "action": "bounded_read_retry", "pause_seconds": 1})
                time.sleep(1)
                continue
            return {"http_status": exc.code, "raw": body, "error": error, "events": events}
        except (URLError, TimeoutError, OSError) as exc:
            return {"http_status": None, "raw": b"", "error": type(exc).__name__,
                    "events": events}
    return {"http_status": None, "raw": b"", "error": "retry_budget_exhausted",
            "events": events}


def merge(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in rows:
        key = canonical_id(row)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(row)
    return out


def load_prior(path: str | None) -> list[dict[str, Any]]:
    if not path:
        return []
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = payload.get("comments", payload) if isinstance(payload, dict) else payload
    if not isinstance(rows, list):
        raise ValueError("prior_receipt_comments_missing")
    return [row for row in rows if isinstance(row, dict) and canonical_id(row)]


def run(args: argparse.Namespace) -> int:
    if not 10 <= args.timeout <= 300 or not 1 <= args.batch <= 100:
        raise ValueError("timeout_10_300_batch_1_100_required")
    if not 1 <= args.pages <= 1000 or not 0 <= args.retries <= 6:
        raise ValueError("pages_1_1000_retries_0_6_required")
    identifier = post_id(args.url)
    out = Path(args.output_dir).resolve()
    marker = out / "reddit-arctic-window-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=True)
    raw_dir = out / "raw_pages"
    raw_dir.mkdir(exist_ok=True)
    pages: list[dict[str, Any]] = []
    collected: list[dict[str, Any]] = []
    retry_events: list[dict[str, Any]] = []
    last_page_error: str | None = None

    def read_page(direction: str, index: int, params: dict[str, Any]) -> list[dict[str, Any]]:
        nonlocal last_page_error
        url = API + "?" + urlencode(params)
        response = fetch(url, args.timeout, args.retries)
        retry_events.extend({"direction": direction, "page": index, **event}
                            for event in response["events"])
        raw_path = raw_dir / f"{direction}-{index:04d}.json.gz"
        with gzip.open(raw_path, "wb") as handle:
            handle.write(response["raw"])
        rows: list[dict[str, Any]] = []
        error = response["error"]
        if error is None:
            try:
                rows = parse_rows(json.loads(response["raw"].decode("utf-8")))
            except (ValueError, UnicodeDecodeError):
                error = "invalid_json"
        last_page_error = error
        pages.append({
            "direction": direction, "page": index, "url": url,
            "http_status": response["http_status"], "error": error,
            "rows": len(rows), "raw_sha256": sha256(response["raw"]),
            "raw_bytes": len(response["raw"]),
            "raw_gz": raw_path.relative_to(out).as_posix(),
            "first_created_utc": timestamp(rows[0]) if rows else None,
            "last_created_utc": timestamp(rows[-1]) if rows else None,
        })
        collected.extend(rows)
        return rows

    base = {"link_id": "t3_" + identifier, "limit": args.batch}
    first_asc = read_page("asc", 0, {**base, "sort": "asc"})
    first_desc = read_page("desc", 0, {**base, "sort": "desc"})
    stops: dict[str, str] = {}
    if not first_asc or not first_desc:
        stops["initial"] = "empty_or_error"

    if first_asc:
        cursor = min(value for row in first_asc if (value := timestamp(row)) is not None) - 1
        for index in range(1, args.pages + 1):
            previous = cursor
            rows = read_page("asc", index, {**base, "sort": "asc", "after": cursor})
            times = [value for row in rows if (value := timestamp(row)) is not None]
            if not rows or not times:
                stops["asc"] = "http_error" if last_page_error else "empty_batch"
                break
            cursor = max(times) - 1
            if cursor <= previous:
                stops["asc"] = "stagnant"
                break
        else:
            stops["asc"] = "budget_reached"

    if first_desc:
        cursor = max(value for row in first_desc if (value := timestamp(row)) is not None) + 1
        for index in range(1, args.pages + 1):
            previous = cursor
            rows = read_page("desc", index, {**base, "sort": "desc", "before": cursor})
            times = [value for row in rows if (value := timestamp(row)) is not None]
            if not rows or not times:
                stops["desc"] = "http_error" if last_page_error else "empty_batch"
                break
            cursor = min(times) + 1
            if cursor >= previous:
                stops["desc"] = "stagnant"
                break
        else:
            stops["desc"] = "budget_reached"

    prior = load_prior(args.union_receipt)
    union = merge(prior + collected)
    prior_ids = {canonical_id(row) for row in prior}
    fresh_ids = {canonical_id(row) for row in union} - prior_ids
    metadata_url = POST_API + "?" + urlencode({"ids": identifier})
    metadata_response = fetch(metadata_url, args.timeout, 0)
    hint = None
    if metadata_response["error"] is None:
        try:
            data = json.loads(metadata_response["raw"].decode("utf-8")).get("data")
            if isinstance(data, list) and data and isinstance(data[0], dict):
                hint = data[0].get("num_comments")
        except (ValueError, UnicodeDecodeError, AttributeError):
            hint = None
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "status": "ok" if first_asc or first_desc else "failed",
        "post_id": identifier,
        "api": API,
        "parameters": {"batch": args.batch, "pages_per_direction": args.pages,
                       "retries": args.retries, "overlap_seconds": 1},
        "pages": pages,
        "page_count": len(pages),
        "window_rows": len(collected),
        "unique_window_comments": len(merge(collected)),
        "prior_receipt": args.union_receipt,
        "prior_comments": len(prior),
        "union_unique": len(union),
        "new_ids_over_prior": len(fresh_ids),
        "comment_count_hint": hint,
        "stop_reasons": stops,
        "retry_events": retry_events,
        "automatic_retries": len(retry_events),
        "comments": union,
        "complete": bool(hint and len(union) >= hint
                         and all(page.get("http_status") == 200 and not page.get("error")
                                 for page in pages)
                         and all(reason == "stagnant" for reason in stops.values())),
        "complete_basis": "anonymous Arctic Shift time-window union reaches or exceeds the public num_comments hint with clean stagnant windows",
        "cookies_read": False,
        "login_state_read": False,
        "browser_profile_read": False,
        "challenge_solved": False,
        "tool": {"name": "arctic_shift_time_window", "read_only": True},
        "limitations": [
            "Arctic Shift is a public archive; a snapshot is not the live Reddit tree.",
            "The 100-row API cap is walked with bounded timestamp windows; equal-second comments are re-read through deliberate one-second overlap.",
            "Time-window walking stops on empty pages, stagnation, errors or the caller's page budget.",
            "Hint equality with stagnant windows closes the archived anonymous public corpus only; deleted comments and the live comment tree remain out of scope.",
            "No login, cookie, token, browser profile, identity rotation or challenge solving is performed.",
        ],
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "schema", "status", "page_count", "window_rows", "unique_window_comments",
        "prior_comments", "union_unique", "new_ids_over_prior", "stop_reasons")}, ensure_ascii=True))
    return 0 if result["status"] == "ok" else 2


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--batch", type=int, default=100)
    parser.add_argument("--pages", type=int, default=120)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--retries", type=int, default=1)
    parser.add_argument("--union-receipt", help="optional prior reddit receipt JSON to union by comment id")
    return run(parser.parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())

"""GitHub adapter — anonymous read of repos, files, issues, and search.

GitHub was listed in the skill's "global primary sources" copy but had no adapter: url_router
knew 28 hosts none of which was github.com. This adds the anonymous GitHub REST surface
(60 req/hr unauthenticated, 10 req/min for search):

    repo    GET /repos/{owner}/{repo}
    file    GET /repos/{owner}/{repo}/contents/{path}   (raw text via media type)
    issues  GET /repos/{owner}/{repo}/issues?state=all
    search  GET /search/repositories?q=...   |   /search/code?q=...

Usage:
    python research_github.py --url https://github.com/psf/requests --output-dir DIR
    python research_github.py --mode search --query "topic:llm stars:>1000" --output-dir DIR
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
import base64
import datetime
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

SCHEMA = "research-github-v1"
API = "https://api.github.com"
UA = "agent-wholly-reach/3.2 (research; contact: local-operator@example.com)"

REPO_RE = re.compile(r"github\.com/([^/]+)/([^/?#]+)", re.I)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _headers() -> dict[str, str]:
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _proxy() -> str:
    """Ask the egress probe for the machine proxy; GitHub TLS fails on a broken direct path."""
    explicit = (os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or "").strip()
    if explicit:
        return explicit
    try:
        import research_egress_probe as eg
        found = eg.detect_proxy(None)
        return str(found.get("proxy") or "") if isinstance(found, dict) else ""
    except Exception:  # noqa: BLE001
        return ""


def api_get(path: str, timeout: float = 30.0) -> tuple[int | None, Any, str | None]:
    """Fetch a GitHub API path through the shared fetch ladder.

    A bare urllib call to api.github.com fails here with SSL UNEXPECTED_EOF (the local VPN
    intercepts the handshake), while the ladder reaches it through jina_reader. Reusing the
    ladder also gets us wayback and the CORS relays for free when GitHub is rate limiting.
    """
    url = path if path.startswith("http") else f"{API}{path}"
    try:
        import research_fetch_fallback as ff
        result = ff.fetch(url, timeout=timeout, want="text")
    except Exception as exc:  # noqa: BLE001
        return None, None, f"{type(exc).__name__}: {str(exc)[:100]}"

    body = str(result.get("text") or "")
    status = result.get("status")
    if not result.get("ok") or not body.strip():
        return (status if isinstance(status, int) else None), None, (
            f"ladder_failed:{result.get('via')}")
    # jina wraps the JSON with a "Title:/URL Source:/Markdown Content:" preface; strip it.
    start = min((i for i in (body.find("{"), body.find("[")) if i >= 0), default=-1)
    payload = body[start:] if start >= 0 else body
    try:
        return 200, json.loads(payload), None
    except ValueError:
        return 200, None, "not_json"


def parse_repo(url: str) -> tuple[str, str]:
    m = REPO_RE.search(url or "")
    return (m.group(1), m.group(2).removesuffix(".git")) if m else ("", "")


def read_file(owner: str, repo: str, path: str, timeout: float) -> tuple[str, str]:
    """Return (text, note)."""
    status, data, err = api_get(f"/repos/{owner}/{repo}/contents/{urllib.parse.quote(path)}",
                                timeout)
    if status != 200 or not isinstance(data, dict):
        return "", err or f"http_{status}"
    if data.get("encoding") == "base64" and data.get("content"):
        try:
            return base64.b64decode(data["content"]).decode("utf-8", "replace"), ""
        except Exception as exc:  # noqa: BLE001
            return "", f"{type(exc).__name__}"
    return "", "not_base64"


def run(args) -> int:
    out = Path(args.output_dir).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    envelope: dict[str, Any] = {
        "ok": False, "schema": SCHEMA, "platform": "github", "retrieved_at": utc_now(),
        "access_mode": "anonymous" + ("+token" if os.environ.get("GITHUB_TOKEN") else ""),
        "items": [], "rows_returned": 0, "complete": False,
        "limitations": [
            "Anonymous GitHub API: 60 requests/hour (10/min for search).",
            "Private repos and anything behind auth stay out of scope.",
        ],
    }

    items: list[dict] = []
    note = ""
    if args.mode == "search" or (args.mode == "auto" and args.query):
        q = urllib.parse.urlencode({"q": args.query, "per_page": args.limit})
        status, data, err = api_get(f"/search/repositories?{q}", args.timeout)
        if status == 200 and isinstance(data, dict):
            for row in (data.get("items") or [])[: args.limit]:
                items.append({
                    "id": str(row.get("full_name")), "kind": "repo",
                    "title": str(row.get("full_name")), "url": row.get("html_url"),
                    "text": "\n".join(filter(None, [
                        str(row.get("description") or ""),
                        f"stars={row.get('stargazers_count')} forks={row.get('forks_count')} "
                        f"lang={row.get('language')}",
                        "topics=" + ",".join(row.get("topics") or []),
                    ])),
                })
        else:
            note = err or f"http_{status}"
    else:
        owner, repo = (args.owner, args.repo) if args.owner else parse_repo(args.url)
        if not owner or not repo:
            envelope["error"] = {"code": "BAD_INPUT", "hint": "pass --url or --owner/--repo"}
            _emit(envelope, out, 2)
            return 2

        if args.mode in ("repo", "auto") and not args.path:
            status, data, err = api_get(f"/repos/{owner}/{repo}", args.timeout)
            if status == 200 and isinstance(data, dict):
                items.append({
                    "id": f"{owner}/{repo}", "kind": "repo",
                    "title": str(data.get("full_name")), "url": data.get("html_url"),
                    "text": "\n".join(filter(None, [
                        str(data.get("description") or ""),
                        f"stars={data.get('stargazers_count')} forks={data.get('forks_count')} "
                        f"open_issues={data.get('open_issues_count')} "
                        f"lang={data.get('language')}",
                        str(data.get("readme_note") or ""),
                    ])),
                })
                # Fetch the README as the repo's own prose.
                text, rnote = read_file(owner, repo, "README.md", args.timeout)
                if text:
                    items.append({"id": f"{owner}/{repo}/README.md", "kind": "document",
                                  "title": f"{owner}/{repo} README", "url": data.get("html_url"),
                                  "text": text[:80_000]})
                elif rnote:
                    note = f"readme: {rnote}"
            else:
                note = err or f"http_{status}"

        if args.path:
            text, rnote = read_file(owner, repo, args.path, args.timeout)
            if text:
                items.append({"id": f"{owner}/{repo}/{args.path}", "kind": "document",
                              "title": args.path, "text": text[:120_000],
                              "url": f"https://github.com/{owner}/{repo}/blob/{args.path}"})
            else:
                note = rnote or "file_not_read"

        if args.mode == "issues":
            status, data, err = api_get(
                f"/repos/{owner}/{repo}/issues?state={args.state}&per_page={args.limit}",
                args.timeout)
            if status == 200 and isinstance(data, list):
                for row in data[: args.limit]:
                    items.append({
                        "id": f"issue:{row.get('number')}", "kind": "issue",
                        "title": str(row.get("title")), "url": row.get("html_url"),
                        "text": "\n".join(filter(None, [
                            str(row.get("body") or "")[:8000],
                            f"state={row.get('state')} comments={row.get('comments')}",
                        ])),
                    })
            else:
                note = note or (err or f"http_{status}")

    envelope["items"] = items
    envelope["rows_returned"] = len(items)
    envelope["ok"] = bool(items)
    envelope["complete"] = envelope["ok"] and not note
    envelope["stop_reason"] = "OK" if envelope["ok"] else (note or "EMPTY")
    if note:
        envelope["note"] = note
    _emit(envelope, out, 0 if envelope["ok"] else 2)
    return 0 if envelope["ok"] else 2


def _emit(envelope: dict, out_dir: Path, code: int) -> None:
    for name in ("result.json", "run-summary.json"):
        try:
            (out_dir / name).write_text(json.dumps(envelope, ensure_ascii=False, indent=1),
                                        encoding="utf-8")
        except OSError:
            pass
    print(json.dumps({k: envelope.get(k) for k in ("schema", "ok", "rows_returned",
                                                   "stop_reason", "access_mode")},
                     ensure_ascii=True))
    raise SystemExit(code)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("auto", "repo", "file", "issues", "search"),
                    default="auto")
    ap.add_argument("--url", default="")
    ap.add_argument("--owner", default="")
    ap.add_argument("--repo", default="")
    ap.add_argument("--path", default="", help="file path inside the repo")
    ap.add_argument("--query", default="", help="search query, e.g. topic:llm stars:>1000")
    ap.add_argument("--state", default="all", choices=("all", "open", "closed"))
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--output-dir", required=True)
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
    return run(build_parser().parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())

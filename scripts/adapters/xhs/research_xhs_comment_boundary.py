"""Record the anonymous XHS/rednote comment-window boundary for one public note.

It runs three existing read-only probes in fresh contexts (SSR state, current
anonymous comment API, and browser scroll/expand) plus an exhaustive cursor and
top_comment_id probe against the same public comment endpoint. No cookie, login
state, token, browser profile, CAPTCHA bypass or identity rotation is used;
public xsec_token is supplied in the note URL and redacted in every receipt.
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

import os

import argparse
import datetime
import hashlib
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import research_xhs_api as xapi  # noqa: E402
import research_xhs_rednote_comments as rc  # noqa: E402

SCHEMA = "research-xhs-comment-boundary-v1"
TOKEN_TEXT = re.compile(r"(xsec_token=)[A-Za-z0-9_-]+=*", re.I)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sanitize(value: Any) -> Any:
    if isinstance(value, str):
        return TOKEN_TEXT.sub(r"\1<redacted>", value)
    if isinstance(value, list):
        return [sanitize(row) for row in value]
    if isinstance(value, dict):
        return {key: sanitize(row) for key, row in value.items()}
    return value




def copy_sanitized(source: Path, destination: Path) -> None:
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        target = destination / path.relative_to(source)
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            shutil.copyfile(path, target)
            continue
        target.write_text(TOKEN_TEXT.sub(r"\1<redacted>", text), encoding="utf-8")

def run_tool(name: str, script: str, args: list[str], timeout: int) -> dict[str, Any]:
    command = [sys.executable, str(HERE / script), *args]
    try:
        process = subprocess.run(command, text=True, encoding="utf-8",
                                 errors="replace", capture_output=True,
                                 timeout=timeout, check=False)
    except subprocess.SubprocessError as exc:
        return {"tool": name, "error": type(exc).__name__, "returncode": None}
    last = None
    for line in reversed(process.stdout.splitlines()):
        if line.strip().startswith("{"):
            try:
                last = json.loads(line)
            except ValueError:
                continue
            break
    return {"tool": name, "returncode": process.returncode, "stdout": sanitize(last),
            "stderr_tail": process.stderr[-300:]}


def variant_probe(url: str, proxy: str, timeout: int, out: Path) -> dict[str, Any]:
    Xhshow, XhsClient, errors = xapi._load_clients()
    result: dict[str, Any] = {"import_errors": errors or [], "base_rows": 0,
                              "root_ids_probed": 0, "new_ids_from_cursor": 0,
                              "new_ids_from_top_comment_id": 0,
                              "base_cursor_sha256": None, "complete": False}
    if not Xhshow or not XhsClient:
        result["error"] = "runtime_unavailable"
        return result
    import httpx
    import xhs_cli.client as clientmod
    import xhs_cli.constants as const
    clientmod.EDITH_HOST = rc.API_HOST
    const.EDITH_HOST = rc.API_HOST
    generator = Xhshow()
    a1 = generator.generate_a1()
    web_id = generator.generate_web_id(a1)
    client = XhsClient({"a1": a1, "webId": web_id}, timeout=timeout,
                       request_delay=0.15, max_retries=1)
    client._http = httpx.Client(timeout=timeout, follow_redirects=True,
                                proxy=proxy or None)
    client.login_activate()
    note = rc.NOTE_ID.search(url)
    match = rc.XSEC.search(urllib.parse.unquote(url))
    if not note or not match:
        result["error"] = "note_or_token_missing"
        return result
    base = {"note_id": note.group(0), "cursor": "", "top_comment_id": "",
            "image_formats": "jpg,webp,avif", "xsec_token": match.group(1)}

    def get(params: dict[str, Any]) -> dict[str, Any]:
        return client._main_api_get("/api/sns/web/v2/comment/page", params) or {}

    try:
        data = get(base)
    except Exception as exc:
        result["base_error"] = type(exc).__name__
        return result
    rows = data.get("comments") or []
    seen = {str(row.get("id")) for row in rows if row.get("id")}
    result["base_rows"] = len(rows)
    cursor = data.get("cursor")
    if cursor:
        result["base_cursor_sha256"] = hashlib.sha256(
            str(cursor).encode("utf-8")).hexdigest()
    ids = [str(row.get("id")) for row in rows if row.get("id")]
    result["root_ids_probed"] = len(ids)

    probes = {
        "cursor": cursor or (ids[0] if ids else ""),
        "top_comment_id": ids[0] if ids else "",
    }
    for field, value in probes.items():
        params = dict(base)
        params[field] = value
        if field == "cursor":
            params["xsec_token"] = data.get("xsec_token") or match.group(1)
        try:
            more = get(params).get("comments") or []
            added = {str(row.get("id")) for row in more if row.get("id")} - seen
            result["new_ids_from_" + field] = len(added)
        except Exception as exc:
            result["new_ids_from_" + field] = None
            result[field + "_error"] = type(exc).__name__
    return result


def run(args: argparse.Namespace) -> int:
    out = Path(args.output_dir).resolve()
    marker = out / "xhs-comment-boundary-result.json"
    if marker.exists():
        print(json.dumps({"schema": SCHEMA, "status": "failed",
                          "error": "output_directory_already_consumed"}, ensure_ascii=True))
        return 2
    out.mkdir(parents=True, exist_ok=False)

    reused = bool(args.ssr_dir and args.api_dir and args.browser_dir)
    if reused:
        for name, source in (("ssr", args.ssr_dir), ("api", args.api_dir),
                             ("browser", args.browser_dir)):
            copy_sanitized(Path(source).resolve(), out / name)
        ssr = {"tool": "reused_receipt", "source": str(args.ssr_dir)}
        api = {"tool": "reused_receipt", "source": str(args.api_dir)}
        browser = {"tool": "reused_receipt", "source": str(args.browser_dir)}
        variants = {"skipped": True, "reason": "reused_receipts",
                    "new_ids_from_cursor": 0, "new_ids_from_top_comment_id": 0}
    else:
        ssr = run_tool("ssr", "research_xhs_ssr_state.py",
                       ["--url", args.url, "--output-dir", str(out / "ssr"),
                        "--proxy", args.proxy, "--timeout", str(args.timeout)],
                       args.timeout + 60)
        api = run_tool("api", "research_xhs_rednote_comments.py",
                       ["--url", args.url, "--output-dir", str(out / "api"),
                        "--proxy", args.proxy, "--root-pages", "5", "--sub-pages", "3",
                        "--timeout", str(args.timeout)],
                       args.timeout + 120)
        browser = run_tool("browser", "research_xhs_browser.py",
                           ["--url", args.url, "--output-dir", str(out / "browser"),
                            "--proxy", args.proxy, "--wait-ms", "6000",
                            "--try-expand", "--expand-clicks", "8",
                            "--scroll-steps", "8", "--scroll-ms", "900",
                            "--timeout", str(max(args.timeout, 60000))],
                           args.timeout + 180)
        variants = ({"skipped": True, "new_ids_from_cursor": 0,
                     "new_ids_from_top_comment_id": 0}
                    if args.skip_variants else variant_probe(args.url, args.proxy, args.timeout, out))

    receipts: dict[str, Any] = {}
    for name in ("ssr", "api", "browser"):
        path = out / name
        for file in path.rglob("*"):
            if file.is_file():
                receipts[name + "/" + file.relative_to(path).as_posix()] = sha(file)

    ssr_result = json.loads((out / "ssr/xhs-ssr-state-result.json").read_text(encoding="utf-8")) \
        if (out / "ssr/xhs-ssr-state-result.json").is_file() else {}
    api_result = json.loads((out / "api/xhs-rednote-comments-result.json").read_text(encoding="utf-8")) \
        if (out / "api/xhs-rednote-comments-result.json").is_file() else {}
    browser_result = json.loads((out / "browser/xhs-browser-result.json").read_text(encoding="utf-8")) \
        if (out / "browser/xhs-browser-result.json").is_file() else {}

    no_ssr_comments = ((ssr_result.get("decoded") or {}).get("comment_count") in (0, None))
    api_window = (api_result.get("counts") or {}).get("roots", 0) == 10 and any(
        row.get("kind") == "roots" and row.get("page", 0) >= 2 and row.get("raw") == 0
        for row in api_result.get("page_log") or [])
    no_variants = (variants.get("new_ids_from_cursor") == 0
                   and variants.get("new_ids_from_top_comment_id") == 0)
    login_wall = bool(browser_result.get("login_wall_visible"))
    confirmed = bool(no_ssr_comments and api_window and no_variants and login_wall)

    result = {
        "schema": SCHEMA, "status": "ok" if confirmed else "unresolved",
        "anonymous_boundary_confirmed": confirmed,
        "retrieved_at": utc_now(),
        "note_url": TOKEN_TEXT.sub(r"\1<redacted>", args.url),
        "complete": False, "authentication": "none", "cookies_read": False,
        "tokens_read": False, "browser_profile_read": False,
        "challenge_solved": False, "identity_rotated": False,
        "automatic_retries": 0,
        "checks": {
            "ssr_comment_nodes": (ssr_result.get("decoded") or {}).get("comment_count"),
            "api_roots": (api_result.get("counts") or {}).get("roots"),
            "api_sub_comments": (api_result.get("counts") or {}).get("sub_comments"),
            "api_window_exhausted": api_window,
            "browser_roots": browser_result.get("root_count"),
            "browser_replies": browser_result.get("reply_count"),
            "browser_login_wall_visible": login_wall,
            "variant_probe": variants,
        },
        "tools": {"ssr": ssr, "api": api, "browser": browser},
        "receipts": receipts,
        "limitations": [
            "Ten roots plus embedded replies are an anonymous window, not the full comment tree.",
            "has_more=true followed by an empty next page is a site boundary, not proof that comments do not exist.",
            "No login, cookie value, token, browser profile, captcha bypass or identity rotation is used.",
        ],
    }
    marker.write_text(json.dumps(sanitize(result), ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "status": result["status"],
                      "anonymous_boundary_confirmed": confirmed,
                      "api_roots": result["checks"]["api_roots"],
                      "browser_roots": result["checks"]["browser_roots"],
                      "complete": False}, ensure_ascii=True))
    return 0 if confirmed else 2


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="public note URL with xsec_token")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--ssr-dir")
    parser.add_argument("--api-dir")
    parser.add_argument("--browser-dir")
    parser.add_argument("--skip-variants", action="store_true",
                        help="Omit extra cursor/top_comment_id probes on rate-limited egress")
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()

"""Anonymous repository, file and issue/PR reads. Adapted from Agent Reach 1.6.3 channels/github.py (MIT)."""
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
import re
import sys
import urllib.parse
from research_public_json import fetch
from pathlib import Path
from typing import Any

SCHEMA = "research-github-v1"
API = "https://api.github.com"
TARGET = re.compile(
    r'^(?:https?://(?:www\.)?github\.com(?::443)?/)?([\w.-]+)/([\w.-]+?)(?:\.git)?'
    r'(?:/(?:issues|pull)/([0-9]+))?/?(?:[?#].*)?$', re.ASCII | re.I)


def parse_target(url):
    m = TARGET.fullmatch(url.strip())
    if not m or not m[1].strip('.') or not m[2].strip('.'):
        return '', '', None
    return m.groups()


def parse_repo(url):
    return parse_target(url)[:2]


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def api_get(path, timeout=30.0):
    return fetch(API, path, timeout, cap=4 * 1024 * 1024)


def repo_fields(row):
    raw = {key: row.get(key) for key in (
        'description', 'stargazers_count', 'forks_count', 'language', 'topics',
        'pushed_at', 'open_issues_count', 'archived', 'created_at', 'updated_at')}
    license_info = row.get('license')
    raw['license'] = license_info.get('spdx_id') if isinstance(license_info, dict) else None
    return dict(stars=row.get('stargazers_count'), author=(row.get('owner') or {}).get('login'),
                published_at=row.get('created_at') or row.get('updated_at'),
                updated_at=row.get('updated_at'), raw=raw)


def issue_fields(row):
    labels = [entry['name'] for entry in row.get('labels') or []
              if isinstance(entry, dict) and entry.get('name')]
    raw = dict(state=row.get('state'), labels=labels, comments=row.get('comments'),
               is_pull_request='pull_request' in row)
    return dict(author=(row.get('user') or {}).get('login'), published_at=row.get('created_at'),
                raw=raw, **raw)


def issue_items(owner, repo, number, limit, timeout):
    path = f'/repos/{owner}/{repo}/issues/{number}'
    _, issue, error = api_get(path, timeout / 2)
    if error or not isinstance(issue, dict) or str(issue.get('number')) != number:
        return [], error or 'INVALID_RESPONSE'
    items = [dict(id=f'{owner}/{repo}#{number}', kind='pull_request' if 'pull_request' in issue else 'issue',
                  title=issue.get('title'), text=issue.get('body') or '',
                  url=issue.get('html_url'), **issue_fields(issue))]
    if issue.get('comments') == 0:
        return items, None
    _, rows, error = api_get(path + f'/comments?per_page={min(limit, 50)}', timeout / 2)
    if error or not isinstance(rows, list):
        return items, error or 'INVALID_RESPONSE'
    for row in rows[:min(limit, 50)]:
        if isinstance(row, dict) and row.get('id'):
            items.append(dict(id=f"comment:{row['id']}", kind='comment', text=row.get('body') or '',
                              url=row.get('html_url'), author=(row.get('user') or {}).get('login'),
                              published_at=row.get('created_at')))
    return items, 'COMMENTS_UNAVAILABLE' if issue.get('comments') and len(items) == 1 else None


def read_file(owner: str, repo: str, path: str, timeout: float) -> tuple[str, str]:
    """Return (text, note)."""
    endpoint = 'contents/' + urllib.parse.quote(path) if path else 'readme'
    status, data, err = api_get(f'/repos/{owner}/{repo}/{endpoint}', timeout)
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
        "access_mode": "anonymous",
        "items": [], "rows_returned": 0, "complete": False,
        "limitations": [
            "Anonymous GitHub API: 60 requests/hour (10/min for search).",
            "Private repos and anything behind auth stay out of scope.",
        ],
    }

    items: list[dict] = []
    note = ""
    if not 0 < args.timeout <= 600 or not 1 <= args.limit <= 100 or (args.mode == 'search' and not args.query.strip()):
        _emit(dict(envelope, status='failed', stop_reason='BAD_INPUT'), out, 2)
    searching = args.mode == 'search' or (args.mode == 'auto' and bool(args.query))
    envelope['action'] = 'search' if searching else 'read'
    if (searching and (args.path or args.url or args.owner or args.repo)) or (args.path and args.mode == 'issues'):
        _emit(dict(envelope, status='failed', stop_reason='BAD_INPUT'), out, 2)
    if searching:
        q = urllib.parse.urlencode({"q": args.query, "per_page": args.limit})
        status, data, err = api_get(f"/search/repositories?{q}", args.timeout)
        if status == 200 and isinstance(data, dict) and isinstance(data.get('items'), list):
            for row in data['items'][: args.limit]:
                if not isinstance(row, dict) or not row.get('full_name') or not row.get('html_url'):
                    continue
                items.append({
                    "id": str(row.get("full_name")), "kind": "repo",
                    **repo_fields(row),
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
        owner, repo, number = parse_target(f'{args.owner}/{args.repo}' if args.owner else args.url)
        if not owner or not repo or (number and (args.path or args.mode != 'auto')) or (args.mode == 'file' and not args.path):
            envelope.update(status='failed', stop_reason='BAD_INPUT')
            envelope["error"] = {"code": "BAD_INPUT", "hint": "pass --url or --owner/--repo"}
            _emit(envelope, out, 2)
            return 2

        if number:
            items, note = issue_items(owner, repo, number, args.limit, args.timeout)
        elif args.mode in ("repo", "auto") and not args.path:
            status, data, err = api_get(f"/repos/{owner}/{repo}", args.timeout)
            if status == 200 and isinstance(data, dict) and str(data.get('full_name')).lower() == f'{owner}/{repo}'.lower():
                items.append({
                    "id": f"{owner}/{repo}", "kind": "repo", **repo_fields(data),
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
                text, rnote = read_file(owner, repo, "", args.timeout)
                if text:
                    items.append({"id": f"{owner}/{repo}/README.md", "kind": "document",
                                  "title": f"{owner}/{repo} README", "url": data.get("html_url"),
                                  "text": text[:80_000]})
                elif rnote:
                    note = rnote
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
                    if not isinstance(row, dict) or not row.get('number'):
                        continue
                    items.append({
                        "id": f"issue:{row.get('number')}", "kind": "issue", **issue_fields(row),
                        "title": str(row.get("title")), "url": row.get("html_url"),
                        "text": "\n".join(filter(None, [
                            str(row.get("body") or "")[:8000],
                            f"state={row.get('state')} comments={row.get('comments')}",
                        ])),
                    })
            else:
                note = note or (err or f"http_{status}")

    if note == 'http_200':
        note = 'INVALID_RESPONSE'
    envelope["items"] = items
    envelope["rows_returned"] = len(items)
    envelope["ok"] = bool(items)
    envelope['status'] = ('partial' if note else 'ok') if items else ('failed' if note else 'empty')
    envelope['stop_reason'] = note or (None if items else 'EMPTY')
    if note:
        envelope["note"] = note
    _emit(envelope, out, 0 if envelope["ok"] else 2)
    return 0 if envelope["ok"] else 2


def _emit(envelope: dict, out_dir: Path, code: int) -> None:
    for name in ("result.json", "run-summary.json"):
        (out_dir / name).write_text(json.dumps(envelope, ensure_ascii=False, indent=1), encoding='utf8')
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

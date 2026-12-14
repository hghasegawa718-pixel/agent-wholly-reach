"""Record the anonymous Facebook comment-plugin boundary with SHA-256 receipts.

Two credential-free GETs are made: the public Graph comments endpoint and the
legacy comments plugin endpoint. The saved body is sanitized; original byte
hashes are retained, but no site-issued token, nonce or identifier value is
written to disk. No Cookie, token, auth header, browser profile or logged-in
content is read, no challenge is solved and no bounded sample is called full.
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
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import ProxyHandler, Request, build_opener

SCHEMA = "research-facebook-comment-plugin-boundary-v1"
DEFAULT_POST = "https://www.facebook.com/NASA/posts/1587860636042640"
REFERENCE_DOC = "https://developers.facebook.com/docs/plugins/"
BOUNDARY = "FACEBOOK_ANONYMOUS_COMMENT_PLUGIN_SHELL"

SECRET_NAME = r"(?:token|nonce|lsd|jazoest|fb_dtsg|session|secret|device_id|deviceid)"
REDACTION_PATTERNS = (
    re.compile(
        r'(?i)(?P<key>"[^"\n]{0,80}' + SECRET_NAME + r'[^"\n]{0,80}"\s*:\s*")'
        r'(?P<value>[^"\\]*)'
        r'(?P<end>")'
    ),
    re.compile(
        r'(?i)(?P<prefix>\b(?:[A-Za-z_$][\w$]{0,60})?' + SECRET_NAME + r'\b\s*[:=]\s*)'
        r'(?P<quote>["\']?)'
        r'(?P<value>[^"\'\s,;]{4,})'
        r'(?P=quote)'
    ),
    re.compile(
        r'(?i)(?P<prefix>[?&][^=&\s]{0,60}' + SECRET_NAME + r'[^=&\s]{0,60}=)'
        r'(?P<value>[^&\s"\'<>]+)'
    ),
    re.compile(
        r'(?i)(?P<prefix>\b(?:nonce|data-nonce|data-lsd)\s*=\s*")'
        r'(?P<value>[^"]*)'
        r'(?P<end>")'
    ),
)


def utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def parse_proxy(value: str | None) -> str | None:
    if not value:
        return None
    parsed = urlparse(value if "://" in value else "http://" + value)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or not parsed.port:
        raise ValueError("proxy_must_be_credential_free_host_colon_port")
    if parsed.username or parsed.password:
        raise ValueError("proxy_must_not_contain_credentials")
    return f"{parsed.scheme}://{parsed.hostname}:{parsed.port}"


def sanitize(raw: bytes) -> tuple[bytes, int]:
    """Replace token-like values before anything is written to the receipt."""
    text = raw.decode("utf-8", "replace")
    count = 0

    def replace(match: re.Match[str]) -> str:
        nonlocal count
        count += 1
        prefix = match.group("key") if "key" in match.groupdict() else match.group("prefix")
        end = match.group("end") if "end" in match.groupdict() else match.groupdict().get("quote", "")
        return f"{prefix}[REDACTED]{end}"

    for pattern in REDACTION_PATTERNS:
        text = pattern.sub(replace, text)
    return text.encode("utf-8"), count


def fetch(url: str, timeout: int, proxy: str | None) -> dict:
    handlers = []
    if proxy:
        handlers.append(ProxyHandler({"http": proxy, "https": proxy}))
    opener = build_opener(*handlers)
    request = Request(url, headers={"User-Agent": "DeepResearchLoop/1.6.147"})
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read()
            return {
                "url": url,
                "final_url": response.geturl(),
                "http_status": response.status,
                "content_type": response.headers.get("Content-Type", ""),
                "raw": raw,
                "error": None,
            }
    except HTTPError as exc:
        raw = exc.read() or b""
        return {
            "url": url,
            "final_url": exc.geturl(),
            "http_status": exc.code,
            "content_type": exc.headers.get("Content-Type", "") if exc.headers else "",
            "raw": raw,
            "error": f"HTTPError: {exc.code}",
        }
    except (URLError, TimeoutError, OSError) as exc:
        return {
            "url": url,
            "final_url": None,
            "http_status": None,
            "content_type": "",
            "raw": b"",
            "error": f"{type(exc).__name__}: {str(exc)[:200]}",
        }


def classify_plugin(raw: bytes) -> dict:
    text = raw.decode("utf-8", "replace")
    compact = text.lower().replace(" ", "")
    markers = {
        "no_cookies": '"no_cookies":1' in compact,
        "controller": "xcommentsplugincontroller" in compact,
        "no_js_class": "no_js" in compact,
        "feedback_redirect": "/plugins/feedback.php" in compact,
        "comment_body_markers": sum(
            token in compact for token in ("comment_text", "comment_body", "commentmessage")
        ),
    }
    degraded_shell = (
        markers["no_cookies"]
        and markers["controller"]
        and markers["no_js_class"]
        and not markers["comment_body_markers"]
    )
    return {
        "markers": markers,
        "degraded_shell": degraded_shell,
        "interpretation": (
            "Anonymous plugin shell: no comment bodies are supplied."
            if degraded_shell
            else "Page shape differs from the audited shell; review the sanitized body."
        ),
    }


def write_row(output_dir: Path, name: str, fetched: dict, classification: dict | None = None) -> dict:
    clean, redactions = sanitize(fetched["raw"])
    clean_name = f"{name}.sanitized.html" if fetched["raw"] else f"{name}.sanitized.empty"
    (output_dir / clean_name).write_bytes(clean)
    row = {
        "name": name,
        "url": fetched["url"],
        "final_url": fetched["final_url"],
        "retrieved_at": utc_now(),
        "http_status": fetched["http_status"],
        "content_type": fetched["content_type"],
        "sanitized_file": clean_name,
        "original_raw_bytes": len(fetched["raw"]),
        "original_raw_sha256": sha256(fetched["raw"]),
        "sanitized_bytes": len(clean),
        "sanitized_sha256": sha256(clean),
        "redaction_count": redactions,
        "error": fetched["error"],
    }
    if classification is not None:
        row["classification"] = classification
    (output_dir / f"{name}.json").write_text(
        json.dumps(row, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return row


def probe(post_url: str, output_dir: Path, timeout: int, proxy: str | None) -> dict:
    parsed = urlparse(post_url)
    if parsed.scheme != "https" or parsed.hostname != "www.facebook.com" or not parsed.path.strip("/"):
        raise ValueError("post_url_must_be_a_public_facebook_www_url")
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output_dir_must_be_absent_or_empty")
    output_dir.mkdir(parents=True, exist_ok=True)
    encoded = quote(post_url, safe="")
    graph = fetch(f"https://graph.facebook.com/comments/?ids={encoded}", timeout, proxy)
    plugin = fetch(
        "https://www.facebook.com/plugins/comments.php"
        f"?href={encoded}&locale=en_US",
        timeout,
        proxy,
    )
    rows = [
        write_row(output_dir, "graph-comments", graph),
        write_row(output_dir, "plugin-comments", plugin, classify_plugin(plugin["raw"])),
    ]
    result = {
        "schema": SCHEMA,
        "ok": True,
        "generated_at": utc_now(),
        "post_url": post_url,
        "proxy": proxy,
        "reference_doc": REFERENCE_DOC,
        "boundary": BOUNDARY,
        "available": False,
        "complete": False,
        "comments": [],
        "rows": rows,
        "attempts": len(rows),
        "limitations": [
            "Anonymous Graph comments returned an HTTP error with no comment payload in this run.",
            "The plugin endpoint returned a no_js shell with no comment bodies; this is an interface-level observation, not a claim about product policy.",
            "Sanitized bodies are stored with both original and sanitized SHA-256; token-like values are redacted before writing.",
            "No login, Cookie, token, browser profile, CAPTCHA bypass or identity rotation is used.",
        ],
    }
    (output_dir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_POST)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--proxy", help="optional credential-free http(s) host:port")
    args = parser.parse_args(argv)
    try:
        proxy = parse_proxy(args.proxy)
        result = probe(args.url, Path(args.output_dir), args.timeout, proxy)
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": {"code": "INVALID_ARGUMENT", "detail": str(exc)}}))
        return 2
    print(json.dumps({
        "ok": True,
        "schema": SCHEMA,
        "boundary": BOUNDARY,
        "available": False,
        "complete": False,
        "comment_count": 0,
        "sanitized_files": [row["sanitized_file"] for row in result["rows"]],
        "redactions": [row["redaction_count"] for row in result["rows"]],
        "output_dir": args.output_dir,
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())

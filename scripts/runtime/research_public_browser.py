"""Read one public social page through an optional headed-browser bridge."""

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
import os
from pathlib import Path
import shutil
import subprocess
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


SCHEMA = "research-public-browser-v1"
SKILL_ROOT = _SKILL_ROOT
PLATFORM_HOSTS = {
    "douyin": {"douyin.com", "iesdouyin.com", "v.douyin.com"},
    "tiktok": {"tiktok.com", "vm.tiktok.com", "vt.tiktok.com"},
    "tieba": {"tieba.baidu.com"},
    "weibo": {"weibo.com", "m.weibo.cn"},
    "tumblr": {"tumblr.com"},
    "facebook": {"facebook.com", "fb.com", "fb.watch"},
    "xiaohongshu": {"xiaohongshu.com", "xhslink.com"},
    "instagram": {"instagram.com"},
}
SECURITY_MARKERS = (
    "百度安全验证",
    "安全验证",
    "captcha",
    "verify you are human",
    "confirm you are human",
    "not a robot",
    "checking your browser",
    "访问异常",
)
LOGIN_MARKERS = (
    "登录",
    "登录后查看全部评论",
    "登录贴吧",
    "登录后即可",
    "请先登录后",
    "log in",
    "sign in",
    "登录后查看",
    "登录探索更多内容",
)
REGION_MARKERS = (
    "decided to block",
    "not available in your country",
    "isn't available in your region",
    "is not available in your region",
)


def utc_now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def canonical_url(platform, value):
    parsed = urlsplit(value.strip())
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https" or parsed.username or parsed.password:
        raise ValueError("credential_free_https_url_required")
    if not any(host == allowed or host.endswith("." + allowed)
               for allowed in PLATFORM_HOSTS[platform]):
        raise ValueError("url_host_does_not_match_platform")
    pairs = parse_qsl(parsed.query, keep_blank_values=True)
    allowed_keys = {"pn"} if platform == "tieba" else set()
    # Xiaohongshu public note/share links require xsec_token to render the note
    # body; it is a public share parameter, not a login credential or cookie.
    if platform == "xiaohongshu":
        allowed_keys = {"xsec_token", "xsec_source"}
    kept = [row for row in pairs if row[0] in allowed_keys]
    query = urlencode(kept)
    return urlunsplit(("https", parsed.netloc.lower(), parsed.path, query, ""))


def resolve_browser_script(value):
    candidates = [
        value,
        os.environ.get("RESEARCH_PUBLIC_BROWSER_SCRIPT"),
        str(SKILL_ROOT / "assets" / "browser-bridge" / "pw.mjs"),
        str(Path.home() / ".codex" / "tools" / "pw.mjs"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    raise ValueError("public_browser_bridge_not_configured")


def default_node():
    try:
        from research_agent_reach_setup import bundled_node

        candidate = bundled_node()
        if candidate is not None:
            return str(candidate)
    except (ImportError, OSError, ValueError):
        pass
    return "node"


def runtime_environment():
    try:
        from research_agent_reach_setup import runtime_environment as build_env

        return build_env()
    except (ImportError, OSError, ValueError):
        return dict(os.environ)


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def final_path_matches(platform, final_url):
    path = urlsplit(str(final_url or "")).path
    expected = {
        "tiktok": ("/video/",),
        "douyin": ("/video/",),
        "tieba": ("/p/",),
        "weibo": ("/detail/", "/status/", "/upload/"),
        "tumblr": ("/post/",),
        "facebook": (
            "/posts/", "/permalink.php", "/story.php", "/watch/", "/photo/",
        ),
        "xiaohongshu": ("/explore", "/discovery/item/", "/search/", "/user/profile/"),
        "instagram": ("/p/", "/reel/", "/embed/", "/tv/"),
    }[platform]
    return any(marker in path for marker in expected)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--platform", required=True, choices=sorted(PLATFORM_HOSTS))
    parser.add_argument("--url", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--wait-ms", type=int, default=9000)
    parser.add_argument("--scrolls", type=int, default=0)
    parser.add_argument("--text-limit", type=int, default=120_000)
    parser.add_argument("--timeout", type=int, default=45_000)
    parser.add_argument("--node", default=default_node())
    parser.add_argument("--browser-script")
    parser.add_argument("--reuse-existing", action="store_true")
    parser.add_argument("--proxy", help="Optional explicit http(s)://host:port proxy")
    args = parser.parse_args(argv)

    if not 0 <= args.wait_ms <= 60_000:
        parser.error("--wait-ms must be between 0 and 60000")
    if not 0 <= args.scrolls <= 30:
        parser.error("--scrolls must be between 0 and 30")
    if not 1_000 <= args.text_limit <= 500_000:
        parser.error("--text-limit must be between 1000 and 500000")
    if not 5_000 <= args.timeout <= 180_000:
        parser.error("--timeout must be between 5000 and 180000")

    output = Path(args.output_dir).resolve()
    marker = output / "public-browser-result.json"
    if marker.exists() and not args.reuse_existing:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": "output_directory_already_consumed",
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2
    output.mkdir(parents=True, exist_ok=True)
    try:
        url = canonical_url(args.platform, args.url)
        browser_script = resolve_browser_script(args.browser_script)
        node = shutil.which(args.node)
        if not node:
            raise ValueError("node_not_found")
    except ValueError as exc:
        print(json.dumps({
            "schema": SCHEMA,
            "status": "failed",
            "error": str(exc),
            "automatic_retries": False,
        }, ensure_ascii=True))
        return 2

    actions = [{"type": "wait", "ms": args.wait_ms}]
    actions += [
        {"type": "scroll", "y": 900},
        {"type": "wait", "ms": 700},
    ] * args.scrolls
    task = {
        "url": url,
        "headless": True,
        "persist": False,
        "timeout": args.timeout,
        "actions": actions,
        "extract": {
            "text": True,
            "html": False,
            "title": True,
            "url": True,
            "links": False,
        },
        "textLimit": args.text_limit,
        "proxy": args.proxy,
    }
    timed_out = False
    try:
        completed = subprocess.run(
            [node, browser_script],
            input=json.dumps(task, ensure_ascii=False),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=max(60, args.timeout // 1000 + 30),
            check=False,
            env=runtime_environment(),
        )
        stdout = completed.stdout
        stderr = completed.stderr
        returncode = completed.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = (
            exc.stdout.decode("utf-8", "replace")
            if isinstance(exc.stdout, bytes) else (exc.stdout or "")
        )
        stderr = (
            exc.stderr.decode("utf-8", "replace")
            if isinstance(exc.stderr, bytes) else (exc.stderr or "")
        )
        returncode = None
    try:
        page = json.loads(stdout)
    except json.JSONDecodeError:
        page = {
            "ok": False,
            "error": (stderr or stdout or "invalid browser JSON")[:1000],
        }
    text = str(page.get("text") or "")
    title = str(page.get("title") or "")
    folded = f"{title}\n{text}".casefold()
    security = any(marker.casefold() in folded for marker in SECURITY_MARKERS)
    login = any(marker.casefold() in folded for marker in LOGIN_MARKERS)
    region_limited = any(marker.casefold() in folded for marker in REGION_MARKERS)
    redirected = bool(page.get("url")) and not final_path_matches(
        args.platform, page.get("url")
    )
    okay = (
        bool(page.get("ok"))
        and bool(text.strip())
        and not security
        and not region_limited
        and not redirected
    )
    status = (
        "timeout" if timed_out else
        "access_challenge" if security else
        "redirected_or_region_limited" if region_limited or redirected else
        "login_required" if not okay and login else
        "visible_public_partial" if okay and login else
        "ok" if okay else "failed"
    )
    text_path = output / "page.txt"
    text_path.write_text(text, encoding="utf-8")
    result = {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "platform": args.platform,
        "source_url": url,
        "final_url": page.get("url"),
        "title": title,
        "status": status,
        "characters": len(text),
        "login_gate_visible": login,
        "security_challenge_visible": security,
        "redirected_or_region_limited": region_limited or redirected,
        "text": text,
        "command": {
            "node": node,
            "browser_script": browser_script,
            "returncode": returncode,
            "timed_out": timed_out,
            "stderr": stderr[:4000],
        },
        "files": [{
            "relative_path": text_path.name,
            "bytes": text_path.stat().st_size,
            "sha256": sha256_file(text_path),
        }],
        "automatic_retries": False,
        "limitations": [
            "Only text visible in the public page after the declared wait and scrolls is retained.",
            "A visible login prompt does not prove the whole page is private; content read before the gate is marked partial.",
            "No password, cookie, token or browser profile is copied into the result.",
        ],
    }
    marker.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(result, ensure_ascii=True))
    return 0 if status in {"ok", "visible_public_partial"} else 2


if __name__ == "__main__":
    raise SystemExit(main())

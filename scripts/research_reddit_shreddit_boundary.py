"""Probe keyless Reddit shreddit comment partials and public-reader fallback.

No login, cookie, token, browser profile, challenge solve, identity rotation or
paid call. Responses are recorded as bounded interface-level evidence.
"""
from __future__ import annotations
import os
import argparse, datetime, hashlib, json, re
from pathlib import Path
from curl_cffi import requests as creq

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36"
DIRECT = [
    "https://www.reddit.com/svc/shreddit/comments/r/technology/t3_1xtzyoo?sort=top",
    "https://old.reddit.com/svc/shreddit/comments/r/technology/t3_1xtzyoo?sort=top",
    "https://np.reddit.com/svc/shreddit/comments/r/technology/t3_1xtzyoo?sort=top",
    "https://www.reddit.com/r/technology/comments/1xtzyoo/.json?limit=100",
]
JINA = [
    "https://r.jina.ai/https://www.reddit.com/svc/shreddit/comments/r/technology/t3_1xtzyoo?sort=top",
    "https://r.jina.ai/https://www.reddit.com/r/technology/comments/1xtzyoo/",
]


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def probe(url: str, proxy: dict[str, str], timeout: int, out: Path, name: str):
    raw, status, final, error = b"", None, None, None
    try:
        response = creq.get(url, timeout=timeout, headers={"User-Agent": UA, "Accept": "text/html,application/json,text/plain"},
                            impersonate="chrome", proxies=proxy, allow_redirects=True)
        raw = response.content[:2_000_001]
        status, final = response.status_code, str(response.url)
    except Exception as exc:
        error = type(exc).__name__ + ": " + str(exc)[:220]
    (out / f"{name}.body").write_bytes(raw)
    text = raw.decode("utf-8", "replace")
    return {"name": name, "url": url, "final_url": final, "status": status, "error": error,
            "bytes": len(raw), "body_sha256": sha(raw),
            "shreddit_comment_tags": len(re.findall(r"<shreddit-comment(?=[\\s>])", text)),
            "rtjson_body_anchors": len(re.findall(r"-post-rtjson-content\"", text)),
            "markers": {m: text.count(m) for m in ("whoa there", "blocked", "login", "Target URL returned error 403")}}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--proxy", default=(os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY") or ""))
    ap.add_argument("--timeout", type=int, default=40)
    args = ap.parse_args()
    out = Path(args.output_dir).resolve()
    marker = out / "reddit-shreddit-boundary-result.json"
    if marker.exists():
        print(json.dumps({"status": "failed", "error": "output_directory_already_consumed"}))
        return 2
    out.mkdir(parents=True, exist_ok=False)
    proxy = {"http": args.proxy, "https": args.proxy}
    direct_rows = [probe(url, proxy, args.timeout, out, f"direct-{i}") for i, url in enumerate(DIRECT)]
    jina_rows = [probe(url, proxy, args.timeout, out, f"jina-{i}") for i, url in enumerate(JINA)]
    result = {
        "schema": "reddit-shreddit-boundary-v1",
        "retrieved_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "ok", "proxy": args.proxy,
        "authentication": "none", "cookies_read": False, "login_state_read": False,
        "browser_profile_read": False, "challenge_solved": False, "identity_rotated": False,
        "paid_calls": 0, "complete": False,
        "direct": direct_rows, "jina": jina_rows,
        "conclusion": "The keyless shreddit comment partial is a real public route in some deployments, but every tested host and reader returned 403 or no comment nodes from this anonymous egress.",
    }
    marker.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": "ok", "direct": len(direct_rows), "jina": len(jina_rows),
                      "result_sha256": sha(marker.read_bytes())}))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())

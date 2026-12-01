"""Record anonymous access status of public Weibo comment service candidates.

No key, token, login or cookie is supplied. Raw secret values are never saved;
only status, byte length and SHA-256 of public responses are retained.
"""
from __future__ import annotations
import argparse, hashlib, json, urllib.error, urllib.request
from pathlib import Path


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def get(url: str, timeout: int) -> dict:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as response:
            raw = response.read()
            return {"status": response.status, "bytes": len(raw), "sha256": sha(raw)}
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        return {"status": exc.code, "bytes": len(raw), "sha256": sha(raw)}
    except Exception as exc:
        return {"status": None, "error": type(exc).__name__ + ": " + str(exc)[:120],
                "bytes": 0, "sha256": sha(b"")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()
    out = Path(args.output_dir).resolve()
    out.mkdir(parents=True)
    mirror = get("https://api.iosxy.top/api/v1/weibo/web/fetch_post_comments?post_id=5352434046339577", 15)
    (out / "public-mirror.json").write_text(json.dumps(mirror, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    readme = get("https://raw.githubusercontent.com/serenido/weibo-scraper/HEAD/README.md", 15)
    candidate = {
        "actor": "serenido/weibo-scraper",
        "readme": readme,
        "token_required": True,
        "executed": False,
        "note": "Public README says Apify actor, $1 per 1000 rows and APIFY_TOKEN required. No token was supplied or read.",
    }
    (out / "paid-actor-candidate.json").write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mirror_status": mirror.get("status"), "readme_status": readme.get("status")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()

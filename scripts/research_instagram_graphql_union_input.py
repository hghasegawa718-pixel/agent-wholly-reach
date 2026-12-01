"""Normalize an Instagram public GraphQL comment result for the comment-union adapter."""
from __future__ import annotations
import argparse,hashlib,json
from pathlib import Path

SCHEMA = "research-instagram-anon-comments-v1"


def run(args: argparse.Namespace) -> int:
    source = Path(args.result).resolve()
    raw = source.read_bytes()
    data = json.loads(raw.decode("utf-8"))
    out = Path(args.output).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    wrapper = {
        "schema": SCHEMA,
        "shortcode": args.shortcode,
        "comments": data.get("items") or [],
        "source_receipt_sha256": hashlib.sha256(raw).hexdigest(),
        "stop_reason": (data.get("paging") or {}).get("stop_reason"),
        "complete": False,
    }
    out.write_text(json.dumps(wrapper, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"schema": SCHEMA, "shortcode": args.shortcode,
                      "comments": len(wrapper["comments"])}, ensure_ascii=True))
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", required=True)
    parser.add_argument("--shortcode", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    raise SystemExit(run(args))


if __name__ == "__main__":
    main()

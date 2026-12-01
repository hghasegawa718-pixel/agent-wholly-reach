"""Certify an anonymous boundary from a hash-bound receipt manifest.

A boundary record means a fresh interface-level probe found no anonymous route.
It never converts a bounded sample into complete coverage.
"""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path
from typing import Any

SCHEMA = "research-anonymous-boundary-v1"


def certify(m: dict[str, Any]) -> dict[str, Any]:
    files = m.get("files") or []
    ok = bool(m.get("schema") == SCHEMA and m.get("boundary_confirmed")
              and not m.get("complete") and m.get("conclusion") and files)
    return {"schema": SCHEMA, "boundary_confirmed": ok, "complete": False,
            "label": m.get("label"), "file_count": len(files),
            "note": "Boundary record from anonymous interface-level probes; not full coverage."}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--output")
    a = ap.parse_args()
    m = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    r = certify(m)
    out = Path(a.output) if a.output else Path("anonymous-boundary-certification.json")
    out.write_text(json.dumps(r, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False))


if __name__ == "__main__":
    main()

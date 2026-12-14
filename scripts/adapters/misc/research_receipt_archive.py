"""Manage the historical receipt archive for the lean deep-research-loop 2.x install.

2.x keeps ~1.5 GB of historical ``assets/live-receipts-*`` evidence out of the
active plugin. This tool links an archive (the 1.6.x ``assets`` directory or an
unpacked release ZIP) back in on demand, without copying, so that historical
receipt tests and citations can be re-verified.

  python scripts/research_receipt_archive.py status [--archive DIR]
  python scripts/research_receipt_archive.py link --archive DIR      # junctions/symlinks for missing receipts
  python scripts/research_receipt_archive.py unlink                  # remove only links created by `link`

Links are directory junctions on Windows (no admin rights needed) and symlinks elsewhere.
Nothing is deleted from the archive; ``unlink`` only removes link entries.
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
import json
import os
import subprocess
import sys
from pathlib import Path

ASSETS = _SKILL_ROOT / "assets"
PREFIX = "live-receipts-"
MARK = ASSETS / ".receipt-archive-links.json"


def _is_link(p: Path) -> bool:
    try:
        return p.is_symlink() or (os.name == "nt" and p.is_dir() and bool(os.readlink(p)))
    except (OSError, ValueError):
        return False


def _receipts(root: Path) -> list[str]:
    if not root.is_dir():
        return []
    return sorted(d.name for d in root.iterdir() if d.name.startswith(PREFIX) and d.is_dir())


def status(archive: Path | None) -> dict:
    installed = _receipts(ASSETS)
    links = json.loads(MARK.read_text(encoding="utf-8")) if MARK.is_file() else []
    out = {"ok": True, "assets": str(ASSETS), "installed": len(installed),
           "linked": len(links), "physical": len(installed) - len([n for n in links if n in installed])}
    if archive:
        arch = _receipts(archive)
        out.update(archive=str(archive), archive_receipts=len(arch),
                   missing_from_install=len([n for n in arch if n not in installed]))
    return out


def link(archive: Path) -> dict:
    if not archive.is_dir():
        return {"ok": False, "error": "ARCHIVE_NOT_FOUND", "archive": str(archive)}
    links = json.loads(MARK.read_text(encoding="utf-8")) if MARK.is_file() else []
    made, failed = [], []
    for name in _receipts(archive):
        dst = ASSETS / name
        if dst.exists():
            continue
        src = archive / name
        try:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(src)], check=True,
                               capture_output=True, text=True)
            else:
                dst.symlink_to(src, target_is_directory=True)
            made.append(name)
        except (OSError, subprocess.CalledProcessError) as exc:
            failed.append({"name": name, "error": type(exc).__name__})
    links = sorted(set(links) | set(made))
    MARK.write_text(json.dumps(links, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": not failed, "linked_now": len(made), "failed": failed[:10], "total_links": len(links)}


def unlink() -> dict:
    links = json.loads(MARK.read_text(encoding="utf-8")) if MARK.is_file() else []
    removed, kept = 0, []
    for name in links:
        p = ASSETS / name
        if not p.exists():
            continue
        if _is_link(p):
            os.rmdir(p) if os.name == "nt" else p.unlink()
            removed += 1
        else:
            kept.append(name)  # physical directory: never deleted by this tool
    if MARK.is_file():
        MARK.unlink()
    return {"ok": True, "removed_links": removed, "not_links_kept": kept}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("status")
    s.add_argument("--archive", type=Path)
    l_ = sub.add_parser("link")
    l_.add_argument("--archive", type=Path, required=True)
    sub.add_parser("unlink")
    a = ap.parse_args(argv)
    res = status(a.archive) if a.cmd == "status" else link(a.archive) if a.cmd == "link" else unlink()
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())

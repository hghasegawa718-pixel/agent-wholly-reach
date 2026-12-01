#!/usr/bin/env python3
"""Download, SHA-256 verify, and safely unpack the GitHub Releases binary runtime pack.

Usage:
  python setup_runtime.py --check
  python setup_runtime.py --verify
  python setup_runtime.py --repo hghasegawa718-pixel/<repo>
  python setup_runtime.py --from-file ./<package>-runtime-win-x64-v3.1.0.zip
  python setup_runtime.py   # auto-detects local ../releases/ or git remote origin
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MANIFEST_PATH = HERE / "runtime-manifest.json"


def load_manifest() -> dict:
    if not MANIFEST_PATH.is_file():
        raise SystemExit(f"Missing runtime manifest: {MANIFEST_PATH}")
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_installed(manifest: dict, verify_hashes: bool = False) -> dict:
    files = manifest.get("files", [])
    present = 0
    missing: list[str] = []
    corrupted: list[str] = []
    for entry in files:
        rel = entry["path"]
        p = HERE / Path(rel)
        if not p.is_file():
            missing.append(rel)
            continue
        if p.stat().st_size != entry["bytes"]:
            corrupted.append(f"{rel} (size mismatch: expected {entry['bytes']}, got {p.stat().st_size})")
            continue
        if verify_hashes and sha256_file(p) != entry["sha256"]:
            corrupted.append(f"{rel} (sha256 mismatch)")
            continue
        present += 1
    complete = (len(missing) == 0 and len(corrupted) == 0)
    return {
        "ok": complete,
        "package": manifest.get("package"),
        "version": manifest.get("version"),
        "archive_name": manifest.get("archive_name"),
        "expected_files": len(files),
        "present_files": present,
        "missing_count": len(missing),
        "corrupted_count": len(corrupted),
        "sample_missing": missing[:10],
        "sample_corrupted": corrupted[:10],
    }


def detect_github_repo() -> str:
    env_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if env_repo and "/" in env_repo:
        return env_repo
    try:
        proc = subprocess.run(
            ["git", "-C", str(HERE), "config", "--get", "remote.origin.url"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5,
        )
        url = proc.stdout.strip()
        m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", url)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def download_archive(url: str, dest: Path) -> None:
    print(f"[runtime] Downloading {url} ...", flush=True)
    headers = {"User-Agent": "github-skill-runtime-installer/3.1.0"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp, dest.open("wb") as out_f:
            total = int(resp.headers.get("Content-Length") or 0)
            read_bytes = 0
            last_pct = -10
            while True:
                chunk = resp.read(1 << 20)
                if not chunk:
                    break
                out_f.write(chunk)
                read_bytes += len(chunk)
                if total > 0:
                    pct = int(read_bytes * 100 / total)
                    if pct >= last_pct + 10:
                        last_pct = pct
                        print(f"[runtime]   {pct}% ({read_bytes / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB)", flush=True)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"[runtime] HTTP {exc.code} downloading {url}: {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise SystemExit(f"[runtime] Network error downloading {url}: {exc.reason}") from exc


def safe_extract(zip_path: Path, target_dir: Path) -> int:
    count = 0
    target_resolved = target_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            norm = info.filename.replace("\\", "/")
            if norm.startswith("/") or ".." in norm.split("/"):
                raise ValueError(f"Unsafe zip member blocked: {norm}")
            dest = (target_dir / Path(norm)).resolve()
            if dest != target_resolved and target_resolved not in dest.parents:
                raise ValueError(f"ZipSlip path blocked: {norm}")
            if info.is_dir() or norm.endswith("/"):
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src_s, dest.open("wb") as dst_s:
                shutil.copyfileobj(src_s, dst_s, length=1 << 20)
            count += 1
    return count


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="Fast check of installed runtime files (size check).")
    parser.add_argument("--verify", action="store_true", help="Full SHA-256 verification of all unpacked runtime files.")
    parser.add_argument("--from-file", type=str, default="", help="Install from a local runtime .zip archive.")
    parser.add_argument("--repo", type=str, default="", help="GitHub owner/repo to download the Release archive from.")
    parser.add_argument("--tag", type=str, default="", help="GitHub Release tag (defaults to manifest release_tag).")
    parser.add_argument("--url", type=str, default="", help="Explicit HTTPS URL to the runtime .zip archive.")
    parser.add_argument("--force", action="store_true", help="Re-unpack even if all runtime files are already present.")
    parser.add_argument("--skip-hash", action="store_true", help="Skip archive SHA-256 verification.")
    args = parser.parse_args(argv)

    manifest = load_manifest()
    if args.check or args.verify:
        report = check_installed(manifest, verify_hashes=args.verify)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report["ok"] else 1

    if not args.force:
        current = check_installed(manifest, verify_hashes=False)
        if current["ok"]:
            print(f"[runtime] All {current['expected_files']} runtime files for {manifest['package']} are already installed.")
            return 0

    archive_name = manifest["archive_name"]
    expected_sha = manifest["archive_sha256"]
    local_zip: Path | None = None
    cleanup_temp = False

    if args.from_file:
        local_zip = Path(args.from_file).expanduser().resolve()
        if not local_zip.is_file():
            raise SystemExit(f"[runtime] File not found: {local_zip}")
    elif not args.url and not args.repo:
        for cand in (HERE / archive_name, HERE.parent / "releases" / archive_name, HERE.parent / archive_name):
            if cand.is_file():
                print(f"[runtime] Found local Release archive: {cand}", flush=True)
                local_zip = cand
                break

    if local_zip is None:
        url = args.url.strip()
        if not url:
            repo = args.repo.strip() or detect_github_repo() or str(manifest.get("repository", "")).strip()
            if not repo:
                raise SystemExit(
                    f"[runtime] Runtime binaries not yet installed ({archive_name}).\n"
                    f"Pass `--repo hghasegawa718-pixel/{manifest['package']}` to download from GitHub Releases,\n"
                    f"or `--from-file <path-to-{archive_name}>` to unpack a local archive."
                )
            tag = args.tag.strip() or manifest.get("release_tag", "v3.1.0")
            url = f"https://github.com/{repo}/releases/download/{tag}/{archive_name}"
        fd, tmp_name = tempfile.mkstemp(prefix="skill-rt-", suffix=".zip")
        os.close(fd)
        local_zip = Path(tmp_name)
        cleanup_temp = True
        download_archive(url, local_zip)

    try:
        if not args.skip_hash:
            print(f"[runtime] Verifying SHA-256 of {local_zip.name} ...", flush=True)
            actual_sha = sha256_file(local_zip)
            if actual_sha != expected_sha:
                raise SystemExit(
                    f"[runtime] SHA-256 mismatch on {local_zip.name}!\n"
                    f"  expected: {expected_sha}\n"
                    f"  actual  : {actual_sha}"
                )
            print("[runtime] Archive SHA-256 verified OK.", flush=True)

        print(f"[runtime] Extracting into {HERE} ...", flush=True)
        extracted = safe_extract(local_zip, HERE)
        post = check_installed(manifest, verify_hashes=False)
        if not post["ok"]:
            raise SystemExit(f"[runtime] Post-extract check failed: {json.dumps(post, ensure_ascii=False)}")
        print(f"[runtime] Successfully unpacked {extracted} runtime files for {manifest['package']} v{manifest['version']}.", flush=True)
        return 0
    finally:
        if cleanup_temp and local_zip is not None and local_zip.exists():
            local_zip.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Inspect the current host offline by default. Downloads require an explicit mode.

  python setup_runtime.py --check
  python setup_runtime.py --install-yt-dlp [--from-file FILE]
  python setup_runtime.py --windows-pack --verify
  python setup_runtime.py --windows-pack [--from-file FILE.zip]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

from agent_wholly_reach import portable_runtime as rt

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


def download_with_retry(url: str, dest: Path, expected_sha: str = "", retries: int = 3, *, limit=None) -> None:
    import urllib.request
    if not url.startswith('https://'):
        raise ValueError('HTTPS required')
    headers = {'User-Agent': 'github-skill-runtime-installer/3.2'}
    for attempt in range(1, retries + 1):
        print(f"[runtime] Downloading {url} (attempt {attempt}/{retries}) ...", flush=True)
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=180) as resp, dest.open("wb") as out_f:
                total = int(resp.headers.get("Content-Length") or 0)
                read_bytes = 0
                last_pct = -20
                while True:
                    chunk = resp.read(1 << 20)
                    if not chunk:
                        break
                    if limit and read_bytes + len(chunk) > limit:
                        raise ValueError("Download exceeded size limit")
                    out_f.write(chunk)
                    read_bytes += len(chunk)
                    if total > 0:
                        pct = int(read_bytes * 100 / total)
                        if pct >= last_pct + 20:
                            last_pct = pct
                            print(f"[runtime]   {pct}% ({read_bytes / (1024 * 1024):.1f} / {total / (1024 * 1024):.1f} MB)", flush=True)
            if expected_sha:
                actual = sha256_file(dest)
                if actual != expected_sha:
                    raise IOError(f"SHA-256 mismatch on {dest.name}: expected {expected_sha}, got {actual}")
            return
        except Exception as exc:
            if attempt == retries:
                raise SystemExit(f"[runtime] Failed downloading {url} after {retries} attempts: {exc}") from exc
            print(f"[runtime]   Warning: {exc}; retrying in 3s ...", flush=True)
            time.sleep(3)


def reassemble_parts(part_paths: list[Path], out_zip: Path) -> None:
    print(f"[runtime] Reassembling {len(part_paths)} archive parts -> {out_zip.name} ...", flush=True)
    with out_zip.open("wb") as out_f:
        for p in part_paths:
            with p.open("rb") as in_f:
                shutil.copyfileobj(in_f, out_f, length=4 << 20)


def install_ytdlp(system, from_file=''):
    """Stage on the destination filesystem; never overwrite on a failed check."""
    name = rt.asset_name(system)
    if not name:
        raise ValueError('No supported local yt-dlp asset for this host')
    digest = rt.expected_hash(HERE, name)
    directory = HERE / 'assets/runtime-tools'
    target = directory / name
    if directory.resolve() != directory or target.is_symlink():
        raise ValueError('Refusing redirected runtime directory or target')
    if not from_file and rt.verified(HERE, target):
        return 'already_installed'
    with tempfile.TemporaryDirectory(dir=directory, prefix='.yt-') as td:
        stage = Path(td) / name
        if from_file:
            given = Path(from_file).expanduser()
            if not given.is_file() or given.stat().st_size > 96 << 20:
                raise ValueError('Expected a local yt-dlp file of at most 96 MiB')
            shutil.copyfile(given, stage)
        else:
            url = f'https://github.com/yt-dlp/yt-dlp/releases/download/{rt.YTDLP_VERSION}/{name}'
            download_with_retry(url, stage, expected_sha=digest, retries=1, limit=96 << 20)
        if not rt.verified(HERE, stage):
            raise ValueError('yt-dlp SHA-256 mismatch; original file unchanged')
        stage.replace(target)
    return 'installed'


def describe(system):
    restricted = rt.restricted(system)
    tools = {}
    for name in rt.TOOLS:
        source, cmd = rt.resolve(name, HERE, system=system)
        tools[name] = {'source': source, 'discovered': bool(cmd)}
    asset = rt.asset_name(system)
    local = HERE / 'assets/runtime-tools' / asset if asset else None
    integrity = 'not_applicable' if not local else ('absent' if not local.exists() else
                'verified' if rt.verified(HERE, local) else 'invalid')
    return {'ok': sys.version_info >= (3, 10) and not restricted and integrity != 'invalid',
            'os': system[0], 'arch': system[1], 'python': sys.version.split()[0],
            'mode': 'external_host_required' if restricted else 'local',
            'tools': tools, 'yt_dlp_asset': asset, 'yt_dlp_integrity': integrity,
            'version_probed': False, 'windows_pack_required': False,
            'next': ('Replan on a trusted desktop or Termux host; no data transferred.' if restricted else
                     'Use --install-yt-dlp only for video tasks if needed.' if not tools['yt-dlp']['discovered'] or integrity == 'invalid' else
                     'Run doctor for tool versions. Optional dependencies vary by task.')}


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
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--check', action='store_true', help='Offline discovery, or pack size check with --windows-pack.')
    actions.add_argument('--verify', action='store_true', help='Check local yt-dlp integrity, or all hashes with --windows-pack.')
    actions.add_argument('--install-yt-dlp', action='store_true', help='Install just the verified host-compatible yt-dlp file.')
    parser.add_argument('--windows-pack', action='store_true', help='Opt in to the legacy Windows x64 archive.')
    parser.add_argument('--from-file', default='', help='Offline input; requires an explicit installation mode.')
    parser.add_argument("--repo", type=str, default="", help="GitHub owner/repo to download the Release archive from.")
    parser.add_argument("--tag", type=str, default="", help="GitHub Release tag (defaults to manifest release_tag).")
    parser.add_argument("--url", type=str, default="", help="Explicit HTTPS URL to a single runtime .zip archive.")
    parser.add_argument("--force", action="store_true", help="Re-unpack even if all runtime files are already present.")
    args = parser.parse_args(argv)
    system = rt.host()
    if args.windows_pack and args.install_yt_dlp:
        parser.error('choose one installation mode')
    if not args.windows_pack and (args.repo or args.tag or args.url or args.force):
        parser.error('archive options require --windows-pack')
    if args.from_file and (args.check or args.verify or not (args.windows_pack or args.install_yt_dlp)):
        parser.error('--from-file requires --install-yt-dlp or --windows-pack without a check')
    if not args.windows_pack:
        try:
            action = install_ytdlp(system, args.from_file) if args.install_yt_dlp else 'checked'
            report = describe(system)
            report['action'] = action
            if args.verify and report['yt_dlp_integrity'] != 'verified':
                report['ok'] = False
        except (OSError, ValueError) as exc:
            report = {'ok': False, 'error': str(exc)}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if report['ok'] else 1
    if system != ('windows', 'x64'):
        parser.error('the legacy pack is only for Windows x64; use --check instead')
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
    parts_spec: list[dict] = manifest.get("archive_parts") or []

    with tempfile.TemporaryDirectory(prefix="skill-rt-") as td:
        tmp_dir = Path(td)
        local_zip: Path | None = None

        if args.from_file:
            given = Path(args.from_file).expanduser().resolve()
            if not given.is_file():
                raise SystemExit(f"[runtime] File not found: {given}")
            if re.search(r"\.part\d+$", given.name) and parts_spec:
                part_files = [given.parent / p["name"] for p in parts_spec]
                missing_p = [str(p) for p in part_files if not p.is_file()]
                if missing_p:
                    raise SystemExit(f"[runtime] Missing sibling part files: {missing_p}")
                local_zip = tmp_dir / archive_name
                reassemble_parts(part_files, local_zip)
            else:
                local_zip = given
        elif not args.url and not args.repo:
            for cand in (HERE / archive_name, HERE.parent / "releases" / archive_name, HERE.parent / archive_name):
                if cand.is_file():
                    print(f"[runtime] Found local Release archive: {cand}", flush=True)
                    local_zip = cand
                    break

        if local_zip is None:
            if args.url.strip():
                local_zip = tmp_dir / archive_name
                download_with_retry(args.url.strip(), local_zip)
            else:
                repo = args.repo.strip() or str(manifest.get("repository", "")).strip()
                if not repo:
                    raise SystemExit(f"[runtime] Specify --repo <owner>/{manifest['package']} or --from-file.")
                tag = args.tag.strip() or manifest.get("release_tag", "v3.1.0")
                base_url = f"https://github.com/{repo}/releases/download/{tag}"
                if parts_spec:
                    dl_parts: list[Path] = []
                    for idx, pmeta in enumerate(parts_spec, 1):
                        pname = pmeta["name"]
                        pdest = tmp_dir / pname
                        psha = pmeta["sha256"]
                        print(f"[runtime] Part {idx}/{len(parts_spec)}: {pname}", flush=True)
                        download_with_retry(f"{base_url}/{pname}", pdest, expected_sha=psha)
                        dl_parts.append(pdest)
                    local_zip = tmp_dir / archive_name
                    reassemble_parts(dl_parts, local_zip)
                    for pdest in dl_parts:
                        pdest.unlink(missing_ok=True)
                else:
                    local_zip = tmp_dir / archive_name
                    download_with_retry(f"{base_url}/{archive_name}", local_zip)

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
        post = check_installed(manifest, verify_hashes=True)
        if not post["ok"]:
            raise SystemExit(f"[runtime] Post-extract check failed: {json.dumps(post, ensure_ascii=False)}")
        print(f"[runtime] Successfully unpacked {extracted} runtime files for {manifest['package']} v{manifest['version']}.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

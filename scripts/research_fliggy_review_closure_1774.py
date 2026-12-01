"""Print the Fliggy anonymous review-closure receipt manifest."""
from __future__ import annotations
import argparse, hashlib, json
from pathlib import Path

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--receipts', required=True)
    args = ap.parse_args()
    root = Path(args.receipts)
    manifest_path = root / 'manifest.json'
    data = json.loads(manifest_path.read_text(encoding='utf-8'))
    for row in data.get('files', []):
        target = root / row['path']
        assert hashlib.sha256(target.read_bytes()).hexdigest() == row['sha256'], row['path']
    print(json.dumps({
        'schema': data.get('schema'),
        'round': data.get('round'),
        'platform': data.get('platform'),
        'manifest_sha256': hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        'complete': data.get('complete'),
        'boundary_confirmed': data.get('boundary_confirmed'),
        'coverage': data.get('coverage'),
        'key_findings': data.get('key_findings'),
        'scope': data.get('scope'),
    }, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()

from pathlib import Path
import hashlib, json
base = (Path(__file__).resolve().parents[1] / 'assets/live-receipts-1.6.347/amap-gate-1778')

def load():
    m = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
    for row in m['files']:
        raw = (base / row['path']).read_bytes()
        assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    c = json.loads((base / 'conclusion.json').read_text(encoding='utf-8'))
    assert c['gate_passed'] and c['methods'] == 26
    assert c['boundary_confirmed'] and not c['complete']
    return {'files': len(m['files']), 'boundary_confirmed': True, 'complete': False, 'gate_passed': True}

if __name__ == '__main__':
    print(json.dumps(load(), ensure_ascii=False, indent=2))

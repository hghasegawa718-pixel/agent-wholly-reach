from pathlib import Path
import hashlib, json

def _local_receipt(p):
    cand = Path(p)
    if cand.is_file():
        return cand
    s = str(p).replace("\\", "/")
    idx = s.find("assets/live-receipts-")
    if idx != -1:
        rebased = Path(__file__).resolve().parents[1] / s[idx:]
        if rebased.is_file():
            return rebased
    return cand

ROOT = Path(__file__).resolve().parents[1]
H = {
 'kuaishou': ('assets/live-receipts-1.6.210/kuaishou-video-adapter-1210/visual-observation-1122.json','b58cfe4db739e4053d143e3807878ab1edd925fba44fc4249091c08b0987a65f'),
 'douyin': ('assets/live-receipts-1.6.211/douyin-video-media-adapter-1211/visual-observation-1122.json','bb2e610f3ec85853c005d91dbe8cad76d4a902a75b8b75f3388b174afbfc9c80'),
 'wechat_channels': ('assets/live-receipts-1.6.212/wechat-channels-video-media-adapter-1212/visual-observation-1122.json','54ae2046820e90ec4b4a164ffbfc6b8b4f1932c96b651b04035c592a01800417'),
}


def test_legacy_videos_have_direct_visual_observation():
    for name, (rel, digest) in H.items():
        p = ROOT / rel
        assert hashlib.sha256(p.read_bytes()).hexdigest() == digest
        d = json.loads(p.read_text(encoding='utf-8'))
        assert d['platform'] == name and d['view_image_reviewed'] is True
        assert len(d['view_image_paths']) == 7
        assert all(_local_receipt(row['path']).is_file() for row in d['view_image_paths'])
        assert all(hashlib.sha256(_local_receipt(row['path']).read_bytes()).hexdigest() == row['sha256']
                   for row in d['view_image_paths'])
        assert d['complete'] is False

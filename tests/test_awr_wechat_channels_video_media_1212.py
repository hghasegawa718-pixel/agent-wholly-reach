from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'assets' / 'live-receipts-1.6.212'
ADAPTER = _paths.find_script(ROOT / "scripts", "research_wechat_channels_video_media.py")
RESULT = BASE / 'wechat-channels-video-media-adapter-1212' / 'wechat-channels-video-media-result.json'
MEDIA = BASE / 'wechat-channels-video-media-adapter-1212' / 'media' / 'media-full-read-result.json'
RAW = BASE / 'bugpk-wx-1212' / 'bugpk-raw.bin'
OBS = BASE / 'wechat-channels-visual-observation-1212.json'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def test_adapter_bundled():
    s = ADAPTER.read_text(encoding='utf-8')
    assert 'api.bugpk.com/api/wxsph' in s and 'research_media_full_read.py' in s
    assert 'visual_review_images' in s and 'transcript_sha256' in s
    assert sha(ADAPTER) == '3e95bcfe7849a18c311872195875f7506b1e1a8909a18928070ce2f58f3ac202'
def test_real_wechat_channels_video_was_downloaded_and_visually_read():
    r = json.loads(RESULT.read_text(encoding='utf-8'))
    m = json.loads(MEDIA.read_text(encoding='utf-8'))
    assert sha(RAW) == '68d12765e755ae28c6fbfc0bafc3222364c0e77c2b54b219fe62985e57284ad1'
    assert sha(RESULT) == '2addb2dd65e36ec8e1237351b13928b9174ce6c86c317f8a44a5bf69547697c4'
    assert r['selected_media']['host'] == 'finder.video.qq.com'
    assert r['selected_media']['bytes'] == 6316416
    assert r['selected_media']['sha256'] == '4263dc72a13a3e3a6abfdf7809ba254177598035bf504c2af564de48cb632a99'
    assert r['frames'] == 6 and r['frame_ocr_ok'] == 6 and r['visual_review_images'] == 7
    assert r['audio']['sha256'] == 'fdc220a01d180542d131eafdd3ec6476411b0da74fe95a8aa995b6c1e50f8750'
    assert r['audio']['transcript_sha256'] == '421c1123ff9f24b7d933d0eeee980082f54d410af8ec0f87659c0acd7e6d21ac'
    assert len(m['visual_review']['images']) == 7 and m['download_status'] == 'direct_download'
    assert ['video', 'h264'] in r['probe_streams'] and ['audio', 'aac'] in r['probe_streams']
    assert r['complete'] is False and r['cookies_read'] is False and r['browser_profile_read'] is False
    assert 'url' not in r['selected_media']
    assert sha(OBS) == 'dd0fc3852763dc270395d2fcb16303e6c6273c3e674863c7aaf08b94902978bc'
    o = json.loads(OBS.read_text(encoding='utf-8'))
    assert o['tool'] == 'view_image' and o['complete'] is False
    assert 'ASR transcript is unrelated' in o['asr_reliability']

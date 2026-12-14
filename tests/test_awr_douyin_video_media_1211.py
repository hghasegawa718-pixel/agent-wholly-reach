from pathlib import Path
import hashlib, json
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'assets'/'live-receipts-1.6.211'
ADAPTER=_paths.find_script(ROOT / "scripts", "research_douyin_video_media.py")
RESULT=BASE/'douyin-video-media-adapter-1211'/'douyin-video-media-result.json'
MEDIA=BASE/'douyin-video-media-adapter-1211'/'media'/'media-full-read-result.json'
OBS=BASE/'douyin-visual-observation-1211.json'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def test_adapter_bundled():
    s=ADAPTER.read_text(encoding='utf-8')
    assert 'research_douyin_video.py' in s and 'research_media_full_read.py' in s
    assert 'visual_review_images' in s and 'transcript_sha256' in s
    assert sha(ADAPTER)=='147c8dc07ac6bf50117c349535c8d262e100e1a33f4ef15bf454c06b64b8a3e6'
def test_real_douyin_video_was_downloaded_and_visually_read():
    r=json.loads(RESULT.read_text(encoding='utf-8'))
    m=json.loads(MEDIA.read_text(encoding='utf-8'))
    assert sha(RESULT)=='7446c70a4e7ac1e75062741ed938dccc85f21d703f1c6319538031567b3107a9'
    assert r['selected_media']['bytes']==756459
    assert r['selected_media']['sha256']=='7a02b07d3224df41bda8c89393dedb52db43c485ed3ced221f93705f29a4debe'
    assert r['frames']==6 and r['frame_ocr_ok']==6 and r['visual_review_images']==7
    assert r['audio']['sha256']=='fd486ccf0911737249f35c5fda3f78e7878750d3717a1642d5595cf90378259f'
    assert r['audio']['transcript_sha256']=='5fcf8a05e7c19ed80f755cd4d7d2a5598dad25bc89609b0543a9b212d5b5dd4c'
    assert len(m['visual_review']['images'])==7 and m['download_status']=='direct_download'
    assert r['comments']=={'login_required':True,'items':0}
    assert r['complete'] is False and r['cookies_read'] is False and r['profile_reused'] is False
    assert 'url' not in r['selected_media']
    assert sha(OBS)=='14b50d07057ccb2212c435d3a6ee0bfe9a89a518d69222d4f980b912c404ea61'
    o=json.loads(OBS.read_text(encoding='utf-8'))
    assert o['tool'].startswith('view_image') and o['complete'] is False

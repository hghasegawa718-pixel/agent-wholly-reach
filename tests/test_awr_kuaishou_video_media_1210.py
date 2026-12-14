from pathlib import Path
import hashlib, json
ROOT=Path(__file__).resolve().parents[1]
ADAPTER=_paths.find_script(ROOT / "scripts", "research_kuaishou_video_media.py")
BASE=ROOT/'assets'/'live-receipts-1.6.210'
H5=BASE/'kuaishou-h5-fresh-1210'/'kuaishou-photo-result.json'
RESULT=BASE/'kuaishou-video-adapter-1210'/'kuaishou-video-media-result.json'
MEDIA=BASE/'kuaishou-video-adapter-1210'/'media'/'media-full-read-result.json'
OBS=BASE/'kuaishou-visual-observation-1210.json'

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()

def test_adapter_is_bundled():
    source=ADAPTER.read_text(encoding='utf-8')
    assert 'def collect_urls' in source and 'research_media_full_read.py' in source
    assert 'url_sha256' in source and 'visual_review_images' in source
    assert sha(ADAPTER)=='3bb270e2b0f46b342cff6c479702a4ab4b314e01d1dcef98e80d86f6189c4013'

def test_real_kuaishou_video_was_downloaded_and_visually_described():
    h5=json.loads(H5.read_text(encoding='utf-8'))
    r=json.loads(RESULT.read_text(encoding='utf-8'))
    m=json.loads(MEDIA.read_text(encoding='utf-8'))
    assert sha(H5)=='589b567bd497696f1c0c4cc230f0b2907f110ec08c29c4050494e1d2c7c9d0e8'
    assert sha(RESULT)=='1211a369adc46c7b56e9eeb20023de6f8a7c3088a1384f6058e622c3a9e9b947'
    assert h5['status']=='ok' and h5['photo']['photo_id']=='5241064284500551893'
    assert r['selected_media']['bytes']==9557027
    assert r['selected_media']['sha256']=='5fd78a66a814382d7c31baa29306dac656842bcc107ef5a13242c677aa9d78cd'
    assert r['frames']==6 and r['visual_review_images']==7 and r['frame_ocr_ok']==6
    assert r['audio']['sha256']=='11315c615cf6406db88e54d3964836898ca147bce0f3d5fdfd0df0053e2db470'
    assert r['audio']['transcript_sha256']=='6e37b1c879605a5598d9846138400756532aed22ac23c3200a141bfd6a6a8300'
    assert m['download_status']=='direct_download' and m['acquisition']=='network_download'
    assert len(m['visual_review']['images'])==7
    assert r['complete'] is False and r['cookies_read'] is False and r['tokens_read'] is False
    assert 'url' not in r['selected_media']
    assert sha(OBS)=='63a7fc208c05ceafaf6bce0f23052fdb162fe986fabc6b1c95e7a744bd7ad009'
    obs=json.loads(OBS.read_text(encoding='utf-8'))
    assert obs['tool'].startswith('view_image') and obs['complete'] is False
    assert len(obs['views'])==1 and 'marathon' in obs['views'][0]['observation']

from pathlib import Path
import hashlib, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_media_discovery_enforce as md
SCRIPT = _paths.find_script(ROOT / "scripts", "research_media_discovery_enforce.py")


def test_expanded_host_suffix_matching():
    assert md.host_matches("video.weixin.qq.com")
    assert md.host_matches("v11-weba.douyinvod.com")
    assert md.host_matches("i.redd.it")
    assert not md.host_matches("example.com")
    assert md.clean_url("https://video.weixin.qq.com/xyz")[1] == "video_page"


def test_declared_media_field_is_discovered():
    assert md.is_declared_media_key("video_url")
    assert md.is_declared_media_key("image")
    assert not md.is_declared_media_key("source_url")
    assert not md.is_declared_media_key("browser_url")
    assert md.clean_url("https://cdn.example.net/abc/def", declared_media=True)[1] == "declared_media"
    assert md.clean_url("https://cdn.example.net/abc/def")[1] == "not_media"


def test_signed_url_still_skipped_and_script_hash():
    assert md.clean_url("https://example.net/a.mp4?xsec_token=abc", declared_media=True)[1] == "signed_url_skipped"
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == "31748b3c32d78f7569e787abfef87168d7f45edcaf3d50484243dca54356330c"

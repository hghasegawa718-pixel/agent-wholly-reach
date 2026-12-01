"""1.6.163 bundled ToolzerHub Instagram union receipt."""
import hashlib, json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/'assets/live-receipts-1.6.163/instagram-toolzer-union'
R=DIR/'instagram-toolzer-union-result.json'
C=DIR/'comments.json'
SCRAPER=ROOT/'assets/instagram-toolzer-1.6.163/instagram_scraper.py'
def test_receipt_contract():
    assert hashlib.sha256(R.read_bytes()).hexdigest()=='87394a0b012f05ec90f5a75da2b2c63b6b9c31f716588d4d880f7e3a8a527ceb'
    assert hashlib.sha256(C.read_bytes()).hexdigest()=='23fbadd86a82bce0db991deb5427f1b35c678f6ac3ac55f544a3c5b27fb0a3a9'
    d=json.loads(R.read_text('utf-8'))
    assert d['schema']=='research-instagram-toolzer-union-v1' and d['status']=='ok'
    assert (d['toolzer_unique'],d['prior_unique'],d['overlap'],d['toolzer_only'],d['union_nodes'])==(2457,2518,2339,118,2636)
    assert d['comment_count_hint']==14725 and len(d['new_nodes'])==118
    assert d['complete'] is False and d['no_login'] is True and d['credential_values_persisted'] is False
    assert d['sources'][0]['sha256']=='23fbadd86a82bce0db991deb5427f1b35c678f6ac3ac55f544a3c5b27fb0a3a9'
def test_bundled_scraper_is_mit_and_loggedout():
    raw=SCRAPER.read_text('utf-8')
    assert 'PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery' in raw
    assert '27261273046856309' in raw
    assert (ROOT/'assets/instagram-toolzer-1.6.163/LICENSE').exists()

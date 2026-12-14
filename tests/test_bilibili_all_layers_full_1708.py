from pathlib import Path
import hashlib, json

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "assets/live-receipts-1.6.308"
BAS = BASE / "bilibili-all-layers-final-bv1xx411c7md"
VOTE = BASE / "bilibili-all-layers-final-bv12vnceDE4R"


def load(d, name="bilibili-danmaku-union-result.json"):
    return json.loads((d / name).read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_bas_full_decoded_retention_and_visual_receipt():
    path = BAS / "bilibili-danmaku-union-result.json"
    assert digest(path) == "a73179eeeb964883d7145bd8e4e1df883a59680a4f2212c5ad0c7e33b1205686"
    d = load(BAS)
    assert d["bvid"] == "BV1xx411c7mD" and d["oid"] == "62131"
    assert d["budget"]["max_nodes"] == 50000
    assert d["xml"]["truncated_by_max_nodes"] is False
    assert d["union"]["truncated_by_max_nodes"] is False
    assert d["union"]["by_source"]["bas"] == 155
    pkg = d["bas_packages"][0]
    assert pkg["entries"] == 164 and pkg["command_count"] == 163
    assert pkg["contents_retained"] == 163
    dec = pkg["decoded_receipt"]
    assert dec["sha256"] == "2ced822ea361017d321299107f742ad421737da2838584656f5432ff57092e90"
    assert digest(BAS / dec["file"]) == dec["sha256"]
    decoded = load(BAS, dec["file"])
    assert decoded["entries"] == 164
    assert len(decoded["commands"]) == 163
    assert all("text_7" in row for row in decoded["commands"])
    union = d["union"]["full_receipt"]
    assert union["sha256"] == "5aacce7d369baf8b9e24ca392072b38de2eccebd2b405f8d2a42ffe538225fb7"
    assert digest(BAS / union["file"]) == union["sha256"]
    icon = d["expressions"][0]["icon_receipt"]
    assert digest(BAS / icon["file"]) == icon["sha256"]
    assert d["complete"] is False


def test_interactive_commands_are_not_budget_truncated():
    path = VOTE / "bilibili-danmaku-union-result.json"
    assert digest(path) == "3ef76688eb9a562e4e044d97c3a544d1fa1d524779f5634cc41c5defec696e64"
    d = load(VOTE)
    assert d["meta"]["special_danmaku_url_count"] == 0
    assert d["bas_packages"] == []
    assert [row["command_type"] for row in d["interactive_commands"]] == ["#VOTE#", "#GRADE#"]
    assert d["interactive_commands"][0]["payload"]["question"] == "程心是职业选手吗"
    assert d["interactive_commands"][1]["payload"]["avg_score"] == 8.4
    assert len(d["interactive_commands"]) == d["meta"]["interactive_command_count"]
    assert d["xml"]["rows"] == 9600 and d["xml"]["truncated_by_max_nodes"] is False
    union = d["union"]["full_receipt"]
    assert digest(VOTE / union["file"]) == union["sha256"]
    assert d["complete"] is False
    assert d["cookies_read"] is False and d["browser_profile_read"] is False


def test_script_contract():
    s = (_paths.find_script(ROOT, "scripts/research_bilibili_all_layers.py")).read_text(encoding="utf-8")
    assert 'default=50000' in s
    assert "bas-package-{index}.decoded.json" in s
    assert "danmaku-union-full.txt" in s
    assert "expression-icon-" in s
    assert "truncated_by_max_nodes" in s

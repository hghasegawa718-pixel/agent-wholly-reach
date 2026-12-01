from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "assets" / "live-receipts-1.6.199" / "youtube-piped-ducks-1199" / "youtube-piped-tree-result.json"
U = ROOT / "assets" / "live-receipts-1.6.199" / "youtube-piped-union-1199" / "youtube-invidious-union-result.json"
B = ROOT / "assets" / "live-receipts-1.6.199" / "piped-instance-probe-1199" / "piped-instance-probe-result.json"


def test_new_piped_instance_tree():
    d = json.loads(P.read_text(encoding="utf-8"))
    assert d["status"] == "ok" and d["instance"] == "pipedapi.ducks.party"
    assert d["root_pages_fetched"] == 31 and d["reply_pages_fetched"] == 40
    assert d["unique_ids"] == 1022 and d["parent_child_edges"] > 0
    assert d["complete"] is False and d["cookies_read"] is False
    assert d["credential_values_persisted"] is False
    assert hashlib.sha256(P.read_bytes()).hexdigest() == "4adc1ad39167e70c6b264aa04d7b08c859016d2b8910a48ec97b96de5a81d36a"


def test_union_adds_sixty_one_nodes():
    u = json.loads(U.read_text(encoding="utf-8"))
    assert u["baseline_nodes"] == 1015
    assert u["unique_nodes"] == 1076 and u["added_nodes"] == 61
    assert u["complete"] is False and u["no_login"] is True
    assert hashlib.sha256(U.read_bytes()).hexdigest() == "f48d18c6edbf0d318551d5fcd6853283f7e7b93d93c3b64773e1abb854a85434"
    text = (ROOT / "references" / "youtube-piped-ducks-1.6.199.md").read_text(encoding="utf-8")
    assert "1076" in text and "complete=false" in text


def test_instance_probe_is_bounded_and_token_safe():
    b = json.loads(B.read_text(encoding="utf-8"))
    assert len(b["hosts"]) == 12
    assert b["usable_hosts"] == ["api.piped.private.coffee", "pipedapi.ducks.party"]
    assert all(row["raw_body_saved"] is False for row in b["hosts"])
    assert b["complete"] is False and b["challenge_solved"] is False
    assert hashlib.sha256(B.read_bytes()).hexdigest() == "4405c75de9e0ad6e2ba8619d66d27d7612bce927c2186202cd56daca098d6a3e"
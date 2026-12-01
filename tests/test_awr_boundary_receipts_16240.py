from pathlib import Path
import hashlib, json
ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "assets" / "live-receipts-1.6.240"

def load(rel, digest):
    raw = (B / rel).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    return json.loads(raw)

def test_nitter_readiness_receipt_is_hash_bound():
    d = load("nitter-readiness-16240/result.json", "a2847276250ac645be6c19a207424b8684d2f4395cf48258638723cefbfa91bf")
    assert d["proxy_used"] == "http://127.0.0.1:7890" and d["canary"] is True
    assert len(d["healthy_by_capability"]["timeline"]) == 7
    assert len(d["healthy_by_capability"]["search"]) == 4
    classes = {r.get("classification") for r in d["rows"]}
    assert {"BOT_CHECK", "RATE_LIMITED", "HTTP_ERROR"}.issubset(classes)
    assert d["complete"] is False

def test_nitter_real_search_receipt_is_hash_bound():
    d = load("nitter-real-search-16240/nitter-search-rss-result.json", "c56a9f96abb9a3f5efc90d2266d3e7cce4a4f06c8d42842083da171ab03f1a89")
    assert d["ok"] is True and d["instance"] == "nitter.mizuki.st"
    assert d["unique_status_count"] == 26
    rows = {r["query"]: r for r in d["query_rows"]}
    assert rows["MiroMind AI"]["items_found"] == 0
    assert rows["Qwen long writing lang:en"]["classification"] == "HTTP_ERROR"
    assert rows["from:OpenAI"]["items_found"] == 26
    assert d["complete"] is False and d["challenge_solved"] is False

def test_piped_new_instance_receipt_is_hash_bound():
    d = load("piped-new-instance-probe/result.json", "d68eff3d03ab5229a8c3fa9941f82ab2fc5f62f7070d5d318141f6af75da292c")
    assert d["usable"] == [] and len(d["hosts"]) == 12
    assert all(h["comment_rows"] == 0 for h in d["hosts"])
    assert d["complete"] is False and d["cookies_read"] is False

def test_jd_anonymous_receipts_are_hash_bound():
    g = load("jd-comment-gate-16240/jd-comment-gate-result.json", "57ed806349b8df35cc4503c30adfb5fea49a3bd259a56c757513e346e175b39d")
    assert g["sku"] == "100012043978" and g["classification"] == "frequency_control_or_login_gate"
    assert len(g["receipts"]) == 2 and g["receipts"][1]["http_status"] == 403
    a = load("jd-alt-probe-16240/result.json", "9e803249965df39a6565d5e42b38913c13cf00e0550b401e1fa468e9d4ad4f69")
    b = load("jd-alt-probe2-16240/result.json", "4a93231ca76a2c2ebd88e51ace309c7a23209c2c543191cf82bf5be78930bd47")
    assert [r.get("http_status") for r in a["rows"]] == [None, None, 200]
    assert "444" in a["rows"][0]["error"] and "404" in a["rows"][1]["error"]
    assert 'no access' in b["rows"][0]["head"] or 'no access' in b["rows"][1]["head"]
    assert all(r["complete"] is False for r in (a, b, g))

from pathlib import Path
import hashlib,json,importlib.util
ROOT=Path(__file__).resolve().parents[1]
R=ROOT/"assets/live-receipts-1.6.335/bilibili-danmaku-boundary-1736"
A=ROOT/"scripts/research_bilibili_danmaku_boundary.py"

def test_bilibili_danmaku_boundary_logic():
    spec=importlib.util.spec_from_file_location("dm_boundary",A)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
    union={"meta":{"count_hint":100},"xml":{"rows":60},"segments":{"messages_returned":30,"segments_read":3},"union":{"unique_text_count":50}}
    history={"login_required":True,"rows":[{"date":"2025-02-04"}]}
    ytdlp={"files":[{"kind":"media","bytes":10}]}
    media={"media_type":"video","frames":[{"file":"f"}],"audio":{"bytes":10},"visual_review":{"images":[{"file":"c"}]}}
    ok=m.boundary_check(union,history,ytdlp,media)
    assert ok["boundary_confirmed"] is True and ok["complete"] is False
    assert ok["xml_hint_gap"]==40 and ok["video_bytes"]==10
    history={"login_required":False,"rows":[{"date":"2025-02-04"}]}
    assert m.boundary_check(union,history,ytdlp,media)["boundary_confirmed"] is False

def test_bilibili_danmaku_live_boundary_receipt():
    man=json.loads((R/"manifest.json").read_text(encoding="utf-8"))
    assert man["cookies_read"] is False
    for n,meta in man["files"].items():
        assert hashlib.sha256((R/n).read_bytes()).hexdigest()==meta["sha256"]
    b=json.loads((R/"boundary.json").read_text(encoding="utf-8"))
    assert b["bvid"]=="BV12VNceDE4R" and b["count_hint"]==10971
    assert b["xml_rows"]==9600 and b["xml_hint_gap"]==1371
    assert b["history_login_required"] is True and b["video_bytes"]==316821751
    assert b["boundary_confirmed"] is True and b["complete"] is False
    media=json.loads((R/"media-full-read-result.json").read_text(encoding="utf-8"))
    assert media["media_type"]=="video" and len(media["frames"])==6

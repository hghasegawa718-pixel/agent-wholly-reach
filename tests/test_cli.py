import json, subprocess, sys
from agent_wholly_reach import __version__
from agent_wholly_reach.cli import main

def test_version(capsys):
    assert main(["version"]) == 0
    assert json.loads(capsys.readouterr().out)["version"] == __version__

def test_channels_are_public_contract(capsys, monkeypatch):
    from agent_wholly_reach import cli
    monkeypatch.setattr(cli, 'assess_routes', lambda rows, *a, **k: (rows, []))
    assert main(["channels"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert {"x", "xiaohongshu", "tumblr_notes", "tumblr_reply_union", "youtube_innertube", "youtube_invidious_tree", "youtube_invidious_direct_tree", "bilibili_union", "bilibili_wbi_search", "public_reader", "instagram_public_posts", "instagram_igwatcher_replies", "x_syndication", "anon_tweet", "adlicio_comments", "tumblr_thread", "tumblr_readv1", "x_guest_timeline", "x_guest_tweet", "instagram_comment_union", "reddit_receipt_union", "reddit_arctic_window", "weibo_receipt_union", "weibo_pc_search", "reddit_sort_union", "instagram_ssr", "instagram_http_ssr", "reddit_redlib", "reddit_gql", "x_twitterviewer", "douyin_native_scroll", "nitter", "bilibili_dynamic_reply_tree", "ctrip_comments", "mafengwo_poi_comments"} <= {c["name"] for c in data["channels"]}


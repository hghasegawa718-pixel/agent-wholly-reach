"""Offline tests for the anonymous URL router.

These pin the URL->id extraction and, importantly, prove that every route in the
table points at a channel that actually exists and a script that is a Python file.
"""
import pytest

from agent_wholly_reach import routes
from agent_wholly_reach.channels import by_name


@pytest.mark.parametrize("url,expected", [
    ("https://weibo.com/1234567890/AbCdEf", ""),
    ("https://m.weibo.cn/detail/5352434046339577", "5352434046339577"),
    ("https://weibo.com/1234567890/5352434046339577", "5352434046339577"),
    ("https://m.weibo.cn/status/5352434046339577", "5352434046339577"),
])
def test_weibo_mid(url, expected):
    assert routes.weibo_mid(url) == expected


@pytest.mark.parametrize("url,expected", [
    ("https://www.bilibili.com/video/BV1GJ411x7h7", "BV1GJ411x7h7"),
    ("https://www.bilibili.com/video/av80433022", "av80433022"),
])
def test_bilibili_bvid(url, expected):
    assert routes.bilibili_bvid(url) == expected


@pytest.mark.parametrize("url,expected", [
    ("https://www.reddit.com/r/nasa/comments/1wvzqhx/title/", "1wvzqhx"),
    ("https://redd.it/1wvzqhx", "1wvzqhx"),
])
def test_reddit_post_id(url, expected):
    assert routes.reddit_post_id(url) == expected


@pytest.mark.parametrize("url,expected", [
    ("https://www.youtube.com/watch?v=Ke6XX8FHOHM", "Ke6XX8FHOHM"),
    ("https://youtu.be/Ke6XX8FHOHM", "Ke6XX8FHOHM"),
    ("https://www.youtube.com/shorts/Ke6XX8FHOHM", "Ke6XX8FHOHM"),
])
def test_youtube_id(url, expected):
    assert routes.youtube_id(url) == expected


def test_instagram_shortcode():
    assert routes.instagram_shortcode("https://www.instagram.com/p/DfajF1zvsbl/") == "DfajF1zvsbl"
    assert routes.instagram_shortcode("https://www.instagram.com/reel/C8xq7XqJ8Zq/") == "C8xq7XqJ8Zq"


def test_wechat_channels_id():
    assert routes.wechat_channels_id("https://channels.weixin.qq.com/finder-preview/pages/sph?id=AFWYoXF5Bw") == "AFWYoXF5Bw"
    assert routes.wechat_channels_id("https://weixin.qq.com/sph/AYtAz05zXv") == "AYtAz05zXv"


def test_ctrip_and_mafengwo_ids():
    assert routes.ctrip_resource_id("https://you.ctrip.com/youDetail/1234567.html") == "1234567"
    assert routes.mafengwo_poi_id("https://www.mafengwo.cn/poi/3474.html") == "3474"


def test_chain_for_known_and_unknown():
    assert routes.chain_for("bilibili")
    assert routes.chain_for("instagram")
    assert routes.chain_for("nope") == []


def test_every_route_points_at_a_real_channel():
    missing = []
    for platform, chain in routes.PLATFORM_ROUTES.items():
        for route in chain:
            try:
                by_name(route.channel)
            except KeyError:
                missing.append(f"{platform}:{route.channel}")
    assert missing == [], f"routes reference unknown channels: {missing}"


def test_every_route_channel_is_python_script():
    from agent_wholly_reach.channels import CHANNELS
    by_channel = {c.name: c for c in CHANNELS}
    for chain in routes.PLATFORM_ROUTES.values():
        for route in chain:
            channel = by_channel.get(route.channel)
            if channel is None:
                continue
            assert channel.script.endswith(".py"), route.channel


def test_route_ids_are_extractable_from_typical_urls():
    # A route that needs an id must not silently produce an empty arg list.
    cases = {
        "weibo": "https://m.weibo.cn/detail/5352434046339577",
        "ctrip": "https://you.ctrip.com/youDetail/1234567.html",
        "mafengwo": "https://www.mafengwo.cn/poi/3474.html",
        "wechat_channels": "https://weixin.qq.com/sph/AYtAz05zXv",
    }
    for platform, url in cases.items():
        chain = routes.chain_for(platform)
        assert chain, platform
        assert chain[0].build(url), f"{platform} route produced no args for {url}"

"""Offline tests for the WeChat multi-engine search adapter and URL normalization."""
from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
_ADAPTER = HERE.parent / "scripts" / "adapters" / "wechat" / "research_wechat_search_multi.py"
_SPEC = importlib.util.spec_from_file_location("research_wechat_search_multi", _ADAPTER)
wm = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = wm
_SPEC.loader.exec_module(wm)


class WechatSearchMultiTests(unittest.TestCase):
    def test_article_url_filter_accepts_only_wechat_article_paths(self):
        self.assertTrue(wm._is_article_url("https://mp.weixin.qq.com/s?__biz=abc&mid=1&sn=x"))
        self.assertTrue(wm._is_article_url("https://mp.weixin.qq.com/s/AbCdEf123"))
        self.assertFalse(wm._is_article_url("https://mp.weixin.qq.com/cgi-bin/loginpage?t=wxm-login"))
        self.assertFalse(wm._is_article_url("https://example.com/s?x=1"))
        self.assertFalse(wm._is_article_url("https://mp.weixin.qq.com/mp/profile_ext?action=home"))

    def test_norm_url_keeps_only_stable_article_params(self):
        u = wm._norm_url("https://mp.weixin.qq.com/s?__biz=B&mid=2&idx=1&sn=S&scene=27&from=timeline&isappinstalled=0")
        self.assertIn("__biz=B", u)
        self.assertIn("sn=S", u)
        self.assertIn("scene=27", u)
        self.assertNotIn("from=timeline", u)
        self.assertNotIn("isappinstalled", u)

    def test_relevance_gate_rejects_unrelated_resolved_title(self):
        tokens = wm._tokens("晚安华师 美丽异木棉")
        self.assertTrue(wm._relevant("晚安华师 美丽异木棉", tokens))
        self.assertFalse(wm._relevant("暴跌88%，按摩一哥又炸雷了", tokens))

    def test_tokens_drop_site_operator_noise(self):
        toks = wm._tokens("site:mp.weixin.qq.com 辉记甜品 佛山")
        self.assertNotIn("site", toks)
        self.assertNotIn("com", toks)
        self.assertIn("辉记甜品", toks)
        self.assertIn("佛山", toks)

    def test_normalize_share_url_adds_scene_and_chksm(self):
        u = wm._normalize_share_url("https://mp.weixin.qq.com/s?__biz=Q&mid=3&idx=1&sn=Z")
        self.assertIn("chksm=", u)
        self.assertIn("scene=27", u)
        self.assertIn("__biz=Q", u)
        # Short links are left untouched.
        short = "https://mp.weixin.qq.com/s/abc123"
        self.assertEqual(wm._normalize_share_url(short), short)


class SogouIweixinParseTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "wechat" /
                   "research_sogou_wechat.py")
        spec = importlib.util.spec_from_file_location("research_sogou_wechat_iwx", adapter)
        self.sw = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.sw
        spec.loader.exec_module(self.sw)

    def test_parse_iweixin_result_card(self):
        html = (b'<article class="result-card" data-x="1">'
                b'<a href="https://mp.weixin.qq.com/s?__biz=A&amp;mid=1&amp;sn=X" '
                b'data-log="{&quot;linkid&quot;:&quot;title&quot;}"><h3>Test T</h3></a>'
                b'<div data-log="{&quot;linkid&quot;:&quot;summary&quot;}"><p>Sum</p></div>'
                b'<div data-log="{&quot;linkid&quot;:&quot;metainfo&quot;}">'
                b'<span>Acct</span><span>2026-12-01</span></div></article>')
        rows = self.sw.parse_iweixin_items(html)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["title"], "Test T")
        self.assertIn("__biz=A", rows[0]["url"])
        self.assertNotIn("&amp;", rows[0]["url"])
        self.assertEqual(rows[0]["account"], "Acct")
        self.assertEqual(rows[0]["publish_time"], "2026-12-01")
        self.assertEqual(rows[0]["route"], "iweixin_result_card")

    def test_modern_headers_include_fetch_metadata(self):
        h = self.sw.modern_headers("https://weixin.sogou.com/")
        self.assertIn("Sec-Fetch-Mode", h)
        self.assertIn("Edg/142", h["User-Agent"])
        self.assertEqual(h["Referer"], "https://weixin.sogou.com/")


class SmzdmSearchTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "smzdm" /
                   "research_smzdm_search.py")
        spec = importlib.util.spec_from_file_location("research_smzdm_search_t", adapter)
        self.sm = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.sm
        spec.loader.exec_module(self.sm)

    def test_normalize_links_dedups_and_limits(self):
        payload = {"links": [
            {"href": "https://www.smzdm.com/p/1", "title": "A", "meta": ["¥", "79.64", "京东"]},
            {"href": "https://www.smzdm.com/p/1", "title": "dup", "meta": []},
            {"href": "https://post.smzdm.com/p/x", "title": "B article", "meta": ["办公神器"]},
        ]}
        rows = self.sm.normalize_links(payload, 10)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["url"], "https://www.smzdm.com/p/1")
        self.assertEqual(rows[0]["title"], "A")
        self.assertEqual(rows[1]["url"], "https://post.smzdm.com/p/x")


class So360EcommerceTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "misc" /
                   "research_so360_ecommerce.py")
        spec = importlib.util.spec_from_file_location("research_so360_ecommerce_t", adapter)
        self.se = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.se
        spec.loader.exec_module(self.se)

    def test_parse_results_filters_platform_hosts(self):
        page = ('<li class="res-list"><h3><a href="https://www.so.com/link?m=x" '
                'data-mdurl="https://www.jd.com/chanpin/1.html">京东 静音键盘</a></h3>'
                '<p>价格</p></li>'
                '<li class="res-list"><h3><a data-mdurl="https://www.taobao.com/list/item/x.htm">'
                '淘宝 静音键盘</a></h3></li>')
        jd = self.se.parse_results(page, "jd", 5)
        tb = self.se.parse_results(page, "taobao", 5)
        self.assertEqual(len(jd), 1)
        self.assertIn("jd.com", jd[0]["url"])
        self.assertEqual(len(tb), 1)
        self.assertIn("taobao.com", tb[0]["url"])


class XhsSearchIndexTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "xhs" /
                   "research_xhs_search.py")
        spec = importlib.util.spec_from_file_location("research_xhs_search_t", adapter)
        self.xs = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.xs
        spec.loader.exec_module(self.xs)

    def test_parse_360_results_keeps_explore_notes(self):
        page = ('<li class="res-list"><h3><a data-mdurl="https://www.xiaohongshu.com/explore/'
                '6907b43a000000000700e3b7">佛山 甜品 - 小红书</a></h3><p>糖水</p></li>'
                '<li class="res-list"><h3><a data-mdurl="https://www.xiaohongshu.com/user/profile/x">'
                'profile</a></h3></li>')
        rows = self.xs.parse_results(page, 10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["id"], "6907b43a000000000700e3b7")
        self.assertEqual(rows[0]["title"], "佛山 甜品")
        self.assertNotIn("profile", rows[0]["url"])


class DouyinSearchIndexTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "douyin" /
                   "research_douyin_search.py")
        spec = importlib.util.spec_from_file_location("research_douyin_search_t", adapter)
        self.ds = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.ds
        spec.loader.exec_module(self.ds)

    def test_parse_results_keeps_video_note_shipin(self):
        page = ('<li class="res-list"><h3><a data-mdurl="https://www.douyin.com/video/'
                '7233186596441410855">静音键盘 推荐 - 抖音</a></h3><p>测试</p></li>'
                '<li class="res-list"><h3><a data-mdurl="https://www.douyin.com/note/'
                '7283053153098943799">笔记 - 抖音</a></h3></li>'
                '<li class="res-list"><h3><a data-mdurl="https://www.douyin.com/user/abc">'
                '用户 - 抖音</a></h3></li>')
        rows = self.ds.parse_results(page, 10)
        self.assertEqual([r["kind"] for r in rows], ["video", "note"])
        self.assertEqual(rows[0]["id"], "7233186596441410855")
        self.assertEqual(rows[0]["title"], "静音键盘 推荐")


class DianpingTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        for modname, fname, sub in [
            ("research_dianping_search_t", "research_dianping_search.py", "dianping"),
            ("research_dianping_shop_t", "research_dianping_shop.py", "dianping"),
        ]:
            adapter = HERE.parent / "scripts" / "adapters" / sub / fname
            spec = importlib.util.spec_from_file_location(modname, adapter)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            setattr(self, modname, mod)

    def test_parse_search_keeps_shop_review_discovery(self):
        page = ('<li class="res-list"><h3><a data-mdurl="https://m.dianping.com/shop/574588">'
                '【辉记甜品店】电话,地址 - 大众点评</a></h3><p>人均12</p></li>'
                '<li class="res-list"><h3><a data-mdurl="https://m.dianping.com/review/712122514">'
                '辉记甜品店,佛山老字号 - 大众点评</a></h3></li>'
                '<li class="res-list"><h3><a data-mdurl="https://www.dianping.com/discovery/2422454804">'
                '佛山糖水攻略 - 大众点评</a></h3></li>'
                '<li class="res-list"><h3><a data-mdurl="https://example.com/x">其他</a></h3></li>')
        rows = self.research_dianping_search_t.parse_results(page, 10)
        self.assertEqual([r["kind"] for r in rows], ["shop", "review", "discovery"])
        self.assertEqual(rows[0]["id"], "574588")
        self.assertEqual(rows[1]["url"], "https://m.dianping.com/review/712122514")
        self.assertEqual(rows[2]["url"], "https://www.dianping.com/discovery/2422454804")

    def test_parse_shop_prefers_shop_bin_fields(self):
        payload = {"GET_//m.dianping.com/wxmapi/shop/shopinfo": {"data": {"shopInfo": {"shopId": 574588, "shopName": "辉记甜品店(禅城店)"}}},
                   "GET_//mapi.dianping.com/mapi/base/unify/shop.bin": {"data": {"id": 574588, "name": "辉记甜品店", "avgPrice": 12,
                       "shopPowerRate": "4.4", "scoreTextList": ["口味:4.4", "环境:4.1", "服务:4.1"],
                       "address": "燎原路25******", "rank": {"title": "禅城区甜品好评榜 · 第1名"}}}}
        html = 'window.__xhrCache__ = ' + __import__('json').dumps(payload, ensure_ascii=False) + ';'
        out = self.research_dianping_shop_t.parse_shop_html(html)
        self.assertTrue(out["ok"])
        self.assertEqual(out["name"], "辉记甜品店")
        self.assertEqual(out["avg_price"], 12)
        self.assertEqual(out["rating"], "4.4")
        self.assertEqual(out["score_text_list"], ["口味:4.4", "环境:4.1", "服务:4.1"])


class InstagramProfileTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "instagram" /
                   "research_instagram_profile.py")
        spec = importlib.util.spec_from_file_location("research_instagram_profile_t", adapter)
        self.ig = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.ig
        spec.loader.exec_module(self.ig)

    def test_project_profile_parses_title_counts_bio(self):
        payload = {"title": "Enslaved (@enslavedofficial) · Instagram 照片和视频",
                   "body": "登录\n注册\nenslavedofficial\n9.5万粉丝\n78关注\nEnslaved\nAvant-garde Extreme Metal with a Progressive-Melodic edge.\nlinktr.ee/enslaved\n显示enslavedofficial的更多帖子\n你可能喜欢的账户",
                   "description": "", "canonical": ""}
        p = self.ig.project_profile(payload, "enslavedofficial")
        self.assertTrue(p["exists"])
        self.assertEqual(p["name"], "Enslaved")
        self.assertEqual(p["followers_text"], "9.5万粉丝")
        self.assertEqual(p["followers"], 95000)
        self.assertEqual(p["following"], 78)
        self.assertIn("Avant-garde Extreme Metal", p["bio"])
        self.assertFalse(p["joined_available"])

    def test_dataxapi_catalog_exposes_instagram_about_gap(self):
        import importlib.util
        p = (HERE.parent / "scripts" / "access" / "research_dataxapi.py")
        spec = importlib.util.spec_from_file_location("research_dataxapi_t", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.GAP_ENDPOINTS.get("instagram_about"), ("instagram.users.history.get",))


class FeedMcpPlanTests(unittest.TestCase):
    def test_wechat_channels_comments_plan_no_paid_call(self):
        import importlib.util
        p = HERE.parent / "scripts" / "access" / "research_feedmcp.py"
        spec = importlib.util.spec_from_file_location("research_feedmcp_t", p)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        out = mod.plan("wechat_channels_comments", {"id": "vid"})
        self.assertEqual(out["path"], "/v1/wechat_channels/videos/comments/list")
        self.assertEqual(out["planned_status"], "ready")
        self.assertEqual(out["paid_calls"], 0)
        self.assertEqual(out["max_price_usd"], "0.03")
        self.assertFalse(out["key_present"])


class ZhihuSearchIndexTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        adapter = (HERE.parent / "scripts" / "adapters" / "zhihu" /
                   "research_zhihu_search.py")
        spec = importlib.util.spec_from_file_location("research_zhihu_search_t", adapter)
        self.zh = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.zh
        spec.loader.exec_module(self.zh)

    def test_parse_results_keeps_zhihu_content(self):
        page = ('<li class="res-list"><h3><a data-mdurl="https://www.zhihu.com/question/'
                '358504073">有没有比较好的静音键盘推荐? - 知乎</a></h3><p>回答</p></li>'
                '<li class="res-list"><h3><a data-mdurl="https://www.zhihu.com/zvideo/'
                '1394003497684238336">清补凉 - 知乎</a></h3></li>'
                '<li class="res-list"><h3><a data-mdurl="https://example.com/x">no</a></h3></li>')
        rows = self.zh.parse_results(page, 10)
        self.assertEqual([r["kind"] for r in rows], ["question", "zvideo"])
        self.assertEqual(rows[0]["id"], "358504073")
        self.assertEqual(rows[0]["title"], "有没有比较好的静音键盘推荐?")


class ShortlinkForensicsTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = (HERE.parent / "scripts" / "adapters" / "misc" /
             "research_shortlink_forensics.py")
        spec = importlib.util.spec_from_file_location("research_shortlink_forensics_t", p)
        self.sf = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = self.sf
        spec.loader.exec_module(self.sf)

    def test_parse_live_tbshare_and_mobile_item_id(self):
        html = ('var shortName = "h.jDUM4iE"; var url = \'https://h5.m.goofish.com/item?'
                'forceFlush=1&itemId=1106324531703&id=1106324531703&xy_refer=x\'; '
                'var invalidUrl = "http://m.tb.cn/scanError.htm"; var ecode="ecode.2.1"; var status = "true";')
        parsed = self.sf.parse_tbshare(html)
        self.assertTrue(parsed["live"])
        self.assertEqual(parsed["short_name"], "h.jDUM4iE")
        self.assertEqual(self.sf.extract_item_id(parsed["target_url"]), "1106324531703")
        self.assertEqual(self.sf.classify(parsed=parsed, archive_snapshot=False, archived_target=None), "resolved")

    def test_expired_no_archive(self):
        html = 'var shortName = "h.86d4DJj"; var url = \'\'; var status = "false"; var invalidUrl = "http://m.tb.cn/scanError.htm";'
        parsed = self.sf.parse_tbshare(html)
        self.assertFalse(parsed["live"])
        self.assertIsNone(self.sf.extract_item_id(parsed["target_url"] or ""))
        self.assertEqual(self.sf.classify(parsed=parsed, archive_snapshot=False, archived_target=None), "expired_no_archive")
        self.assertEqual(self.sf.classify(parsed=parsed, archive_snapshot=True,
                         archived_target="https://www.goofish.com/item?id=123456"), "archived_resolvable")


class XianyuMcpAdapterTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "adapters" / "xianyu" / "research_xianyu_mcp.py"
        spec = importlib.util.spec_from_file_location("research_xianyu_mcp_t", p)
        self.xm = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.xm
        spec.loader.exec_module(self.xm)

    def test_tool_mapping_and_normalize_feed_items(self):
        self.assertEqual(self.xm.tool_for_mode("feed")[0], "browse_feed")
        self.assertEqual(self.xm.tool_for_mode("recommendations")[0], "recommendations")
        self.assertEqual(self.xm.tool_for_mode("search")[0], "search_items")
        env = {"ok": True, "data": {"source": "homepage_feed", "items": [
            {"item_id": "1062430537380", "title": "落地箱音箱分频器", "price": "17", "city": "东莞", "seller": "x"}]}}
        norm = self.xm.normalize(env)
        self.assertEqual(len(norm["items"]), 1)
        self.assertEqual(norm["items"][0]["url"], "https://www.goofish.com/item?id=1062430537380")
        self.assertEqual(norm["items"][0]["price"], "17")
        self.assertEqual(norm["data_meta"]["source"], "homepage_feed")
        self.assertEqual(self.xm.tool_for_mode("suggest", "静音键盘")[0], "search_suggest")
        self.assertEqual(self.xm.tool_for_mode("item", "", "123")[0], "item_view")
        sug = self.xm.normalize({"ok": True, "data": {"source": "search_suggest", "suggestions": [
            {"text": "静音键盘无线", "bucket_num": 30}]}})
        self.assertEqual(sug["items"][0]["title"], "静音键盘无线")


class DouyinDetailTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "adapters" / "douyin" / "research_douyin_detail.py"
        spec = importlib.util.spec_from_file_location("research_douyin_detail_t", p)
        self.dd = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.dd
        spec.loader.exec_module(self.dd)

    def test_parse_detail_text(self):
        text = ("因浏览器限制，当前为静音\n打开声音\n4\n抢首评\n收藏\n分享\n3/3\n成都依博克斯电脑\n"
                "粉丝602获赞1.3万\n关注\n静音键盘#键盘 #每天分享一下 #静音键盘推荐\n发布时间：2023-05-15 07:38:29\n评论(0)\n登录后查看更多评论")
        d = self.dd.parse_detail_text(text, "静音键盘 #键盘 - 抖音", "https://www.douyin.com/note/7233186596441410855")
        self.assertEqual(d["id"], "7233186596441410855")
        self.assertEqual(d["kind"], "note")
        self.assertEqual(d["author"], "成都依博克斯电脑")
        self.assertEqual(d["fans_text"], "602")
        self.assertEqual(d["total_likes_received_text"], "1.3万")
        self.assertEqual(d["publish_time"], "2023-05-15 07:38:29")
        self.assertIn("静音键盘", d["description"])
        self.assertFalse(d["comments_available"])

    def test_parse_share_router_structured_item(self):
        payload = {"loaderData": {"video_(id)/page": {"videoInfoRes": {"item_list": [{
            "aweme_id": "7233186596441410855", "desc": "静音键盘\n#键盘", "create_time": 1684107509,
            "aweme_type": 0, "statistics": {"digg_count": 4, "comment_count": 0, "collect_count": 0,
                                              "share_count": 0, "play_count": 0},
            "author": {"nickname": "成都依博克斯电脑", "unique_id": "sixniu2019", "sec_uid": "MS4wLjAB"},
            "comment_list": []}]}}}}
        html = "window._ROUTER_DATA = " + __import__('json').dumps(payload, ensure_ascii=False) + ";"
        d = self.dd.parse_share_router(html, "7233186596441410855")
        self.assertEqual(d["source"], "iesdouyin_share_router")
        self.assertEqual(d["title"], "静音键盘")
        self.assertEqual(d["author"], "成都依博克斯电脑")
        self.assertEqual(d["author_unique_id"], "sixniu2019")
        self.assertEqual(d["statistics"]["digg_count"], 4)
        self.assertEqual(d["publish_time"], "2023-05-15 07:38:29")
        self.assertFalse(d["comments_available"])
        self.assertIsNone(self.dd.parse_share_router(html, "999"))


class XhsPublicAdapterTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "adapters" / "xhs" / "research_xhs_public.py"
        spec = importlib.util.spec_from_file_location("research_xhs_public_t", p)
        self.xp = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.xp
        spec.loader.exec_module(self.xp)

    def test_normalize_note_and_feed(self):
        note = self.xp.normalize_note({"note_id": "6907b43a000000000700e3b7", "title": "佛山狮山｜甜品店",
            "desc": "正文", "tags": "佛山探店", "publish_time": "2025-11-03 03:42:50", "liked_count": 47,
            "collected_count": 10, "comment_count": 11, "share_count": 2, "author_nickname": "凉粉菌逛吃记",
            "comments_fetched": 0, "comments_has_more": True})
        self.assertEqual(note["id"], "6907b43a000000000700e3b7")
        self.assertEqual(note["comment_count"], 11)
        self.assertEqual(note["comments_fetched"], 0)
        feed = self.xp.normalize_feed([{"note_id": "6a820963000000003400c596", "title": "没有说罗子君一家不神的意思",
            "type": "normal", "liked_count": 3604, "xsec_token": "AB7", "note_url": "https://www.xiaohongshu.com/explore/6a820963000000003400c596?xsec_token=AB7"}])
        self.assertEqual(feed[0]["id"], "6a820963000000003400c596")
        self.assertEqual(feed[0]["xsec_token"], "AB7")
        self.assertIn("xsec_token=AB7", feed[0]["url"])

    def test_normalize_comment_top_and_reply(self):
        c = self.xp.normalize_comment({"comment_id": "6913e0ad0000000033007444", "parent_id": "",
            "user_id": "5d37ba8f000000001102062c", "nickname": "老夫的邵女心", "content": "真好",
            "like_count": 0, "ip_location": "辽宁", "time": None, "is_author": False})
        r = self.xp.normalize_comment({"comment_id": "69140ab7000000003902dc5c", "parent_id": "6913e0ad0000000033007444",
            "user_id": "56e7c932aed75817afbacc9b", "nickname": "凉粉菌逛吃记", "content": "[派对R]来",
            "like_count": 0, "ip_location": "广东", "is_author": True})
        self.assertEqual(c["comment_id"], "6913e0ad0000000033007444")
        self.assertIsNone(c["parent_id"])
        self.assertEqual(c["content"], "真好")
        self.assertEqual(r["parent_id"], "6913e0ad0000000033007444")
        self.assertTrue(r["is_author"])
        u = self.xp.normalize_user({"user_id": "56e7c932aed75817afbacc9b", "red_id": "535694645",
            "nickname": "凉粉菌逛吃记", "fans": "1千+", "liked_and_collected": "1万+", "notes_on_first_page": 30})
        self.assertEqual(u["red_id"], "535694645")
        self.assertEqual(u["fans"], "1千+")
        n = self.xp.normalize_user_note({"user_id": "56e7c932aed75817afbacc9b", "note_id": "", "title": "人生建议",
            "liked_count": 43, "publish_time": "2026-12-25 20:45:46", "note_url": ""})
        self.assertIsNone(n["id"])
        self.assertEqual(n["liked_count"], 43)


class DataXapiFreeExportTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "access" / "research_wechat_channels_dataxapi_free.py"
        spec = importlib.util.spec_from_file_location("research_wechat_dataxapi_free_t", p)
        self.dx = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.dx
        spec.loader.exec_module(self.dx)

    def test_normalize_export_comment_rows(self):
        got = self.dx.normalize_export({"video_id": "14559898883113486609", "comments": [
            {"name": "User A", "text": "祝福祖国", "published_at": "2024-12-31 20:01", "likes": 349,
             "location": "Guangdong"}]})
        self.assertEqual(got["count"], 1)
        self.assertEqual(got["rows"][0]["text"], "祝福祖国")
        self.assertEqual(got["rows"][0]["likes"], 349)
        self.assertEqual(got["video"]["video_id"], "14559898883113486609")

    def test_parse_dynamic_result_table(self):
        text = ("The first 2 comments\n2026-12-27 06:15\nAt a glance\n"
                "Commenter\tComment\tTime (UTC)\tLikes\tIP location\n"
                "KK Fong\t好看\t2026-02-03 22:37\t3\tMalaysia\n"
                "大英\t/:heart/:heart\t2026-05-09 06:11\t2\t中国香港\n\n"
                "Source: DataXAPI, fetched 2026-12-27 06:15 UTC\nDownload CSV\n")
        got = self.dx.parse_result_text(text)
        self.assertEqual(got["count"], 2)
        self.assertEqual(got["rows"][0]["name"], "KK Fong")
        self.assertEqual(got["rows"][0]["text"], "好看")
        self.assertEqual(got["rows"][0]["likes"], 3)
        self.assertEqual(got["rows"][1]["location"], "中国香港")


class DataXapiGenericExportTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "access" / "research_dataxapi_free_export.py"
        spec = importlib.util.spec_from_file_location("research_dataxapi_free_export_t", p)
        self.dg = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.dg
        spec.loader.exec_module(self.dg)

    def test_parse_six_column_xhs_and_douyin(self):
        text = ("The first 2 comments\n2026-12-27 06:21\nAt a glance\n"
                "Commenter\tComment\tTime (UTC)\tLikes\tReplies\tIP location\n"
                "爱养鱼的懒猫\t美\t2025-11-21 09:51\t0\t1\t\n"
                "小P今天探什么😆\t[偷笑R]\t2025-11-03 07:25\t2\t1\t广东\n\n"
                "Source: DataXAPI, fetched 2026-12-27 06:21 UTC\nDownload CSV\n")
        got = self.dg.parse_result_text(text)
        self.assertEqual(got["count"], 2)
        self.assertEqual(got["header"][-2], "Replies")
        self.assertEqual(got["rows"][0]["replies"], 1)
        self.assertEqual(got["rows"][1]["likes"], 2)
        self.assertEqual(got["rows"][1]["location"], "广东")

    def test_parse_instagram_four_columns(self):
        text = ("The first 1 comments\nCommenter\tUsername\tComment\tTime (UTC)\tLikes\n"
                "nasa\tNASA\tTouchdown!\t2026-10-10 07:45\t11\n")
        # generic expects first col Commenter/Username; IG tables use Username as first col
        text = ("The first 1 comments\nUsername\tComment\tTime (UTC)\tLikes\n"
                "nasa\tTouchdown!\t2026-10-10 07:45\t11\n")
        got = self.dg.parse_result_text(text)
        self.assertEqual(got["count"], 1)
        self.assertEqual(got["rows"][0]["name"], "nasa")
        self.assertEqual(got["rows"][0]["likes"], 11)
        self.assertNotIn("replies", got["rows"][0])
        self.assertIn("douyin", self.dg.PLATFORMS)
        self.assertIn("instagram", self.dg.PLATFORMS)
        self.assertIn("xiaohongshu", self.dg.PLATFORMS)
        self.assertIn("wechat_channels", self.dg.PLATFORMS)


class InstagramSearchTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "adapters" / "instagram" / "research_instagram_search.py"
        spec = importlib.util.spec_from_file_location("research_instagram_search_t", p)
        self.igs = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.igs
        spec.loader.exec_module(self.igs)

    def test_parse_yahoo_profiles_and_reels(self):
        import urllib.parse as up
        prof = "https://rd.search.yahoo.com/_ylt=x/RU=" + up.quote("https://www.instagram.com/enslavedofficial/", safe="") + "/RK=0"
        reel = "https://rd.search.yahoo.com/_ylt=y/RU=" + up.quote("https://www.instagram.com/reel/Dbfm181iVYE/", safe="") + "/RK=0"
        page = (f'<div class="algo"><h3><a href="{prof}">Enslaved (@enslavedofficial) • Instagram</a></h3>'
                '<span>96K Followers, 79 Following, 1,410 Posts</span></div>'
                f'<div class="algo"><h3><a href="{reel}">Reel</a></h3></div>')
        got = self.igs.parse_results(page, True, 10)
        self.assertEqual(len(got), 1)
        self.assertEqual(got[0]["kind"], "profile")
        self.assertEqual(got[0]["handle"], "enslavedofficial")
        self.assertEqual(got[0]["followers_text"], "96K")
        self.assertEqual(self.igs.decode_yahoo(prof), "https://www.instagram.com/enslavedofficial/")
        allrows = self.igs.parse_results(page, False, 10)
        self.assertEqual([r["kind"] for r in allrows], ["profile", "reel"])


class DianpingReviewsIndexTests(unittest.TestCase):
    def setUp(self):
        import importlib.util
        p = HERE.parent / "scripts" / "adapters" / "dianping" / "research_dianping_reviews_index.py"
        spec = importlib.util.spec_from_file_location("research_dianping_reviews_index_t", p)
        self.dri = importlib.util.module_from_spec(spec); sys.modules[spec.name] = self.dri
        spec.loader.exec_module(self.dri)

    def test_parse_yahoo_review_snippet(self):
        import urllib.parse as up
        href = "https://rd.search.yahoo.com/_ylt=x/RU=" + up.quote("https://m.dianping.com/review/53997561", safe="") + "/RK=0"
        page = f'<div class="algo"><a href="{href}">m.dianping.com/review/53997561</a><p>辉记甜品店 从小光顾的甜品店，便宜</p></div>'
        rows = self.dri.parse_results(page, 5)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["review_id"], "53997561")
        self.assertEqual(rows[0]["url"], "https://www.dianping.com/review/53997561")
        self.assertIn("从小光顾的甜品店", rows[0]["excerpt"])


if __name__ == "__main__":
    unittest.main()

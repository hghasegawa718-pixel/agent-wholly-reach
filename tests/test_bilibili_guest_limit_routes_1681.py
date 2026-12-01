"""Offline checks for the B站 guest-limit route-exhaustion adapter."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_bilibili_guest_limit_routes as mod  # noqa: E402

RECEIPT = (HERE.parent / "assets" / "live-receipts-1.6.281"
           / "bilibili-guest-limit-routes" / "bilibili-guest-limit-routes-result.json")


class GuestLimitRoutes1681(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(mod.classify({"json": {"code": 0, "data": {
            "cursor": {"all_count": 2125}, "replies": [{"rpid": 1}] * 30}}}),
            {"http_status": None, "api_code": 0, "all_count": 2125,
             "replies": 30, "error": None})
        self.assertEqual(mod.classify({"json": {"code": -404, "data": None}})["replies"], 0)

    def test_build_result_no_false_cross(self):
        baseline = {"summary": {"replies": 30}}
        variants = {
            "plat0": {"summary": {"all_count": 2125, "replies": 30}},
            "search": {"summary": {"all_count": None, "replies": 0}},
        }
        result = mod.build_result(411665573, baseline, variants, True, 2125)
        self.assertEqual(result["crossed_guest_limit"], [])
        self.assertFalse(result["complete"])
        self.assertEqual(result["schema"], "research-bilibili-guest-limit-routes-v1")

    def test_live_receipt(self):
        data = json.loads(RECEIPT.read_text(encoding="utf-8"))
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["hint"], 2125)
        self.assertEqual(data["baseline"]["summary"]["replies"], 30)
        self.assertEqual(data["crossed_guest_limit"], [])
        self.assertFalse(data["complete"])
        for name in ("type17", "type1", "type12", "search", "plat0", "plat2",
                     "mode2", "mode4", "mode5", "mode6", "nonwbi-main", "nohot0", "nohot1"):
            self.assertIn(name, data["variants"])
        for v in data["variants"].values():
            self.assertIn("sha256", v["receipt"])


if __name__ == "__main__":
    unittest.main()

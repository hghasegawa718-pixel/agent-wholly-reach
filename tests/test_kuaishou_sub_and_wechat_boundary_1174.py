import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import research_anonymous_boundary as boundary
try:
    import research_kuaishou_sub_gate as gate
except ModuleNotFoundError:
    gate = None


class KuaishouSubAndWechatBoundary1174(unittest.TestCase):
    def test_wechat_target_registered(self):
        spec = boundary.TARGETS["wechat_mp_comments"]
        self.assertIn("comment_id=", spec["url"])
        self.assertIn("verification_shell", spec["expect"])
        self.assertTrue(spec["referer"].startswith("https://mp.weixin.qq.com/s/"))

    @unittest.skipIf(gate is None, "DRL dependency scripts are not bundled in agent-wholly-reach")
    def test_sub_comment_projection(self):
        request = {"operationName": "visionSubCommentList",
                   "variables": {"photoId": "p1", "rootCommentId": "r1", "pcursor": ""},
                   "query": "mutation visionSubCommentList"}
        response = {"data": {"visionSubCommentList": {
            "pcursor": "", "subComments": [], "pcursorV2": "no_more",
            "subCommentsV2": [{"commentId": "c1", "authorName": "reader",
                               "content": "child", "replyToUserName": "root",
                               "timestamp": 1794804000226}]}}}
        network = [{"kind": "request", "body": json.dumps(request)},
                   {"kind": None, "body": json.dumps(response)}]
        with tempfile.TemporaryDirectory() as tmp:
            summary = gate.summarize({"network": network}, Path(tmp))
        self.assertEqual(summary["sub_comment_requests"], 1)
        self.assertEqual(summary["sub_comment_rows"], 1)
        self.assertEqual(summary["sub_comment_cursor_states"], ["no_more"])
        child = summary["sub_comments"][0]
        self.assertEqual(child["comment_id"], "c1")
        self.assertEqual(child["root_comment_id"], "r1")
        self.assertEqual(child["body"], "child")
        self.assertEqual(child["source_field"], "subCommentsV2")

    @unittest.skipIf(gate is None, "DRL dependency scripts are not bundled in agent-wholly-reach")
    def test_projection_deduplicates_children(self):
        response = {"data": {"visionSubCommentList": {
            "pcursorV2": "no_more",
            "subCommentsV2": [{"commentId": "c1", "content": "a"},
                              {"commentId": "c1", "content": "a"}]}}}
        with tempfile.TemporaryDirectory() as tmp:
            summary = gate.summarize({"network": [{"kind": None,
                        "body": json.dumps(response)}]}, Path(tmp))
        self.assertEqual(summary["sub_comment_rows"], 2)
        self.assertEqual(len(summary["sub_comments"]), 1)


if __name__ == "__main__":
    unittest.main()

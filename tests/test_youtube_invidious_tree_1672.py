"""Offline checks for YouTube Invidious comment-tree adapter."""
import sys, json, unittest
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import research_youtube_invidious_tree as m  # noqa: E402


class YoutubeInvidiousTree1672(unittest.TestCase):
    def test_extract_json_after_marker(self):
        text = "Title: \nURL Source: x\n\nMarkdown Content:\n{\"commentCount\": 9, \"comments\": []}"
        self.assertEqual(m.extract_json(text)["commentCount"], 9)

    def test_node_keeps_parent_edge_and_reduced_fields(self):
        row = {"commentId": "r1", "author": "@a", "content": "hi", "likeCount": 3,
               "replies": {"replyCount": 2}}
        n = m.node(row, "root1")
        self.assertEqual(n["parent_id"], "root1")
        self.assertEqual(n["reply_count_hint"], 2)
        self.assertEqual(n["text"], "hi")

    def test_node_root_has_null_parent(self):
        n = m.node({"commentId": "root", "author": "@x", "content": "c"}, None)
        self.assertIsNone(n["parent_id"])


if __name__ == "__main__":
    unittest.main()

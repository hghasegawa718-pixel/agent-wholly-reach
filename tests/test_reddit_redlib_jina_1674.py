"""Offline checks for Reddit Redlib-over-Jina comment tree adapter."""
import sys, unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'scripts'))
import research_reddit_redlib_jina as m  # noqa: E402

SAMPLE = """
67 comments sorted by
[u/root](https://redlib.test/user/root)[2h ago](https://redlib.test/r/x/comments/abc/title/aaaaaa11/?context=3)
Root body.
> [u/child](https://redlib.test/user/child)[1h ago](https://redlib.test/r/x/comments/abc/title/bbbbbb22/?context=3)
Child body.
> > [u/deep](https://redlib.test/user/deep)[1h ago](https://redlib.test/r/x/comments/abc/title/cccccc33/?context=3)
Deep body.
[u/other](https://redlib.test/user/other)[1h ago](https://redlib.test/r/x/comments/abc/title/dddddd44/?context=3)
Other body.
"""

class RedditRedlibJina1674(unittest.TestCase):
    def test_nesting_and_edges(self):
        d=m.parse_body(SAMPLE)
        self.assertEqual(d['unique_ids'],4)
        self.assertEqual(d['comment_count_hint'],67)
        self.assertEqual(d['max_depth'],2)
        byid={n['id']:n for n in d['nodes']}
        self.assertIsNone(byid['aaaaaa11']['parent_id'])
        self.assertEqual(byid['bbbbbb22']['parent_id'],'aaaaaa11')
        self.assertEqual(byid['cccccc33']['parent_id'],'bbbbbb22')
        self.assertIsNone(byid['dddddd44']['parent_id'])

    def test_parent_child_edge_count(self):
        d=m.parse_body(SAMPLE)
        self.assertEqual(d['parent_child_edges'],2)

    def test_challenge_page_has_no_nodes(self):
        d=m.parse_body("Just a moment...\nVerify You're Human")
        self.assertEqual(d['nodes'],[])


if __name__=='__main__':
    unittest.main()

import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import research_bilibili_dynamic_reply_tree as m

class BiliDynamicDeep1153(unittest.TestCase):
    def test_deep_flag_widens_default_budget(self):
        seen={}
        def fake_run(args):
            seen.update(max_root_pages=args.max_root_pages,page_sizes=args.page_sizes,
                        max_child_roots=args.max_child_roots)
            return 0
        original=m.run; m.run=fake_run
        try:
            code=m.main(["--dynamic-id","123","--output-dir","x","--deep"])
        finally:
            m.run=original
        self.assertEqual(code,0)
        self.assertEqual(seen,{"max_root_pages":90,"page_sizes":[30],"max_child_roots":300})

    def test_deep_does_not_override_explicit_budget(self):
        seen={}
        def fake_run(args):
            seen.update(max_root_pages=args.max_root_pages,page_sizes=args.page_sizes,
                        max_child_roots=args.max_child_roots)
            return 0
        original=m.run; m.run=fake_run
        try:
            m.main(["--dynamic-id","123","--output-dir","x","--deep","--max-root-pages","12",
                    "--page-sizes","49","--max-child-roots","7"])
        finally:
            m.run=original
        self.assertEqual(seen,{"max_root_pages":12,"page_sizes":[49],"max_child_roots":7})

if __name__=="__main__":unittest.main()

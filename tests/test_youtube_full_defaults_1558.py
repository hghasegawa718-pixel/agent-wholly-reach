from pathlib import Path
import importlib.util, unittest
SCRIPTS=Path(__file__).resolve().parents[1]/'scripts'
spec=importlib.util.spec_from_file_location('research_youtube_comments_api_1558',_paths.find_script(SCRIPTS, "research_youtube_comments_api.py"))
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
class TestFullDefaults(unittest.TestCase):
 def test_budget_defaults_cover_live_full_tree(self):
  captured={}
  original=mod.run
  mod.run=lambda args: (captured.update(vars(args)) or 0)
  try:
   mod.main(['--video-id','LF9sd-2jCoY','--output-dir','C:/tmp/unused-1558'])
  finally:
   mod.run=original
  self.assertEqual(captured['pages'],400)
  self.assertEqual(captured['max_reply_threads'],5000)
  self.assertEqual(captured['max_comments'],20000)
  self.assertEqual(captured['reply_pages'],40)
  self.assertEqual(captured['sort'],'both')
if __name__=='__main__': unittest.main()

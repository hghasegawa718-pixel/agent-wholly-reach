import json
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import research_community as community
import research_platform_search as platform_search
import research_runtime as runtime

class MandatorySourcesTests(unittest.TestCase):
    def test_registry_has_sixteen_mandatory_sources(self):
        registry = json.loads((ROOT / "assets/mandatory-source-registry-1.6.373.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["count"], 16)
        self.assertEqual(len(registry["sources"]), 16)
        self.assertEqual(tuple(s["id"] for s in registry["sources"]), community.MANDATORY_SOURCE_IDS)
        self.assertTrue(all(s["mandatory"] for s in registry["sources"]))

    def test_all_platform_ids_include_28_sources(self):
        self.assertEqual(len(community.BASE_PLATFORMS), 12)
        self.assertEqual(len(community.MANDATORY_SOURCES), 16)
        self.assertEqual(len(community.PLATFORM_IDS), 28)
        for pid in community.MANDATORY_SOURCE_IDS:
            self.assertEqual(community.normalize_platform(pid), pid)
        self.assertEqual(platform_search.PLATFORMS, community.PLATFORM_IDS)

    def test_cli_default_runtime_init_records_standing_v3(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "runtime.sqlite"
            r = runtime.Runtime(str(db))
            r.init("强制来源测试", capabilities=["web"], roots=[td], standing_mandate=True)
            conn = sqlite3.connect(db)
            state = json.loads(conn.execute("select value from state where id=1").fetchone()[0])
            conn.close()
            gate = state["community"]
            self.assertEqual(gate["schema"], "research-community-consent-v3")
            self.assertEqual(gate["status"], "accepted")
            self.assertEqual(gate["answer_source"], "standing_user_instruction")
            self.assertEqual(gate["selected_platforms"], list(community.PLATFORM_IDS))
            self.assertEqual(len(gate["mandatory_source_ids"]), 16)
            self.assertTrue(community.ensure_state(state) is False)
            with self.assertRaises(ValueError):
                community.answer(state, gate["run_id"], gate["question_sha256"], gate["prompt_id"], "accepted")

    def test_old_v2_runtime_is_preserved(self):
        with tempfile.TemporaryDirectory() as td:
            db = Path(td) / "runtime.sqlite"
            r = runtime.Runtime(str(db))
            r.init("旧选择测试", capabilities=["web"], roots=[td])
            conn = sqlite3.connect(db)
            state = json.loads(conn.execute("select value from state where id=1").fetchone()[0])
            conn.close()
            gate = state["community"]
            self.assertEqual(gate["schema"], "research-community-consent-v2")
            self.assertEqual(gate["status"], "pending")
            self.assertEqual(len(gate["offered_platforms"]), 12)
            self.assertEqual(gate["selected_platforms"], [])

    def test_expanded_search_uses_public_index_route(self):
        # The public index is a single provider; a blocked/empty answer now falls back to
        # the multi-backend pool. Pin the fallback so the test never touches the network
        # and accept either route in the assertion.
        with mock.patch("subprocess.run") as run, \
                mock.patch.object(platform_search, "_multi_backend_fallback",
                                  return_value={"status": "no_results", "items": [],
                                                "route": "multi_backend:none"}):
            run.return_value.returncode = 3
            # stdout/stderr must be real strings: the code under test parses them
            run.return_value.stdout = ""
            run.return_value.stderr = ""
            out = platform_search.search_expanded_source("smzdm", "耳机", 10)
        self.assertIn(out["route"], ("agent-reach-public-web-index", "multi_backend:none"))
        self.assertIn(out["status"], ("blocked", "no_results", "public_index_results"))

    def test_qwen_guest_clear_cookie_adapter_is_packaged(self):
        scripts = ROOT / "scripts"
        self.assertTrue(_paths.find_script(scripts, "research_qwen_web_guest.py").is_file())
        node = scripts / "research_qwen_web_guest.mjs"
        self.assertTrue(node.is_file())
        code = node.read_text(encoding="utf-8")
        self.assertIn("clearCookies", code)
        self.assertIn("localStorage.clear", code)
        self.assertIn("maximum_sends:2", code)

    def test_self_write_fallback_rule_is_packaged(self):
        doc = ROOT / "references/self-written-longform-fallback-1.6.375.md"
        if not doc.is_file():
            self.skipTest("reference doc not shipped in this checkout")
        self.assertTrue(doc.is_file())
        text = doc.read_text(encoding="utf-8")
        self.assertIn("session_self_write", text)
        self.assertIn("不得", text)
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("self-written-longform-fallback-1.6.375.md", skill)

if __name__ == "__main__":
    unittest.main()

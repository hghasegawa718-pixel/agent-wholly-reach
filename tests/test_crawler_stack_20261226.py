from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = [
    "research_scrapy.py",
    "research_crawlee.py",
    "research_markitdown.py",
    "research_autoscraper.py",
    "research_curl_impersonate.py",
    "research_upstream_cli.py",
]


class CrawlerStack20261226(unittest.TestCase):
    def test_adapters_exist_and_help_is_callable(self):
        for name in ADAPTERS:
            p = ROOT / "scripts/runtime" / name
            self.assertTrue(p.is_file(), name)
            r = subprocess.run([sys.executable, str(p), "--help"], capture_output=True, text=True, timeout=20)
            self.assertEqual(r.returncode, 0, f"{name}: {r.stderr[-200:]}")
        self.assertTrue((ROOT / "scripts/runtime/research_crawlee_runner.mjs").is_file())
        self.assertTrue((ROOT / "scripts/runtime/research_upstream_cli.py").is_file())
        for removed in ("firecrawl_local_stack.py", "research_lightpanda.py", "research_camoufox.py"):
            self.assertFalse((ROOT / "scripts/runtime" / removed).exists(), removed)
        for removed in ("research_firecrawl.py", "research_gallery_dl.py"):
            self.assertFalse((ROOT / "scripts/adapters/misc" / removed).exists(), removed)

    def test_awr_run_aliases_cover_crawler_stack(self):
        sys.path.insert(0, str(ROOT))
        from agent_wholly_reach import cli

        expected = {
            "scrapy": "research_scrapy.py",
            "crawlee": "research_crawlee.py",
            "markitdown": "research_markitdown.py",
            "autoscraper": "research_autoscraper.py",
            "curl_impersonate": "research_curl_impersonate.py",
            "crawl4ai": "research_crawl4ai.py",
            "upstream_cli": "research_upstream_cli.py",
        }
        for short, script in expected.items():
            self.assertEqual(cli._RUN_ALIASES.get(short), script)
        self.assertNotIn("firecrawl", cli._RUN_ALIASES)
        self.assertNotIn("firecrawl_stack", cli._RUN_ALIASES)

    def test_setup_check_passes_when_vendor_present(self):
        if not (ROOT / "vendor/upstream").is_dir():
            self.skipTest("vendor not installed in this checkout")
        r = subprocess.run([sys.executable, str(ROOT / "scripts/setup_crawler_runtimes.py"), "--check", "--json"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        data = json.loads(r.stdout)
        self.assertEqual(data["count"], 7)
        self.assertEqual(data["mode"], "offline-check-only")
        self.assertTrue(data["ok"], [t for t in data["tools"] if not t["ok"]])
        self.assertTrue(all(t["adapter_ok"] for t in data["tools"]))
        self.assertFalse(any(t["key"] == "firecrawl" for t in data["tools"]))
        import ast
        tree = ast.parse((ROOT / "scripts/setup_crawler_runtimes.py").read_text(encoding="utf-8"))
        funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        self.assertTrue({"check", "main"}.issubset(funcs))
        self.assertFalse(funcs & {"install", "_clone", "_pip_install", "_download_verified"})

    def test_toolchain_manifest_covers_seven_self_contained_tools(self):
        data = json.loads((ROOT / "references/crawler-toolchain.json").read_text(encoding="utf-8"))
        self.assertEqual(len(data["tools"]), 7)
        keys = [t["key"] for t in data["tools"]]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(set(keys), {"crawl4ai", "crawlee", "scrapy", "markitdown", "Scrapling", "autoscraper", "curl-impersonate"})
        for t in data["tools"]:
            self.assertTrue((ROOT / t["adapter"]).is_file(), t["key"])
            if t.get("runner"):
                self.assertTrue((ROOT / t["runner"]).is_file())
            if t.get("stack_manager"):
                self.assertTrue((ROOT / t["stack_manager"]).is_file())
        self.assertFalse(any("scrcpy" in k.lower() for k in keys))


if __name__ == "__main__":
    unittest.main()

"""Offline execution of host bridges. Fixture packages test layout, not third-party functionality."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from agent_wholly_reach import portable_runtime as rt
from agent_wholly_reach.native_packages import package_dir


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / f'scripts/runtime/research_{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LocalBridges(unittest.TestCase):
    def test_layout_is_native(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            base = root / 'vendor/runtime/examplepkg'
            win = base / 'Lib/site-packages'
            posix = base / f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages'
            for site in (win, posix):
                (site / 'examplepkg').mkdir(parents=True)
                (site / 'examplepkg/__init__.py').touch()
            self.assertEqual(package_dir(root, 'examplepkg', system=('windows','x64')), win)
            self.assertEqual(package_dir(root, 'examplepkg', system=('linux','arm64')), posix)
            self.assertIsNone(package_dir(root, 'examplepkg', system=('android','arm64')))
            (posix / 'examplepkg/__init__.py').unlink()
            self.assertIsNone(package_dir(root, 'examplepkg', system=('linux','x64')))

    def test_no_launch_on_restricted(self):
        with patch.object(rt, 'host', return_value=('ios','arm64')), patch.object(subprocess, 'run', side_effect=AssertionError):
            self.assertFalse(load('mdream').health()['ok'])
            self.assertFalse(load('crawlee').health()['ok'])
            for key in ('markitdown','scrapy','autoscraper'):
                self.assertFalse(load(key).health()['ok'])
                self.assertIsNone(load('upstream_cli').resolve(key))

    def test_real_node_module_url_and_nonempty_result(self):
        if not rt.resolve('node', ROOT)[1]:
            self.skipTest('requires native node')
        bridge = load('mdream')
        with tempfile.TemporaryDirectory(prefix="test #中文 '") as tmp:
            bridge._SKILL_ROOT = Path(tmp)
            entry = Path(tmp) / 'node_modules/mdream/dist/index.mjs'
            entry.parent.mkdir(parents=True)
            entry.write_text('export function htmlToMarkdown(s) {return s.replace(/<[^>]*>/g, "");}', encoding='utf8')
            result = bridge.convert('<p>文档</p>')
            self.assertEqual(result, {'ok': True, 'content': '文档', 'chars': 2})
            self.assertEqual(bridge.convert('<p></p>')['error'], 'EMPTY_CONVERSION')
            entry.write_text('throw new Error("incompatible binding");', encoding='utf8')
            self.assertFalse(bridge.health()['ok'])


if __name__ == '__main__':
    unittest.main(verbosity=2)

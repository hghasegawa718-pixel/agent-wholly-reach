"""Local fixtures only. No probes, runtime imports, package installs, or network."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('inventory', Path(__file__).with_name('portability_inventory.py'))
inv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inv)


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git('init', '-q')
        self.write(inv.REGISTRY, json.dumps({'skill': 'fixture', 'cards': [
            {'path': 'app.py', 'role': 'candidate', 'requires': ['url'],
             'dependencies': {'local_scripts': ['pkg/helper.py'], 'optional': ['image-reader']}},
            {'path': 'absent.py', 'role': 'support'},
        ]}, indent=2))
        self.write('app.py', 'import sys\n')

    def git(self, *args):
        subprocess.run(['git', *args], check=True, capture_output=True, cwd=self.root)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode('utf-8'))
        self.git('add', '--', name)

    def test_static_only_registry_and_cycles(self):
        self.write('pkg/helper.py', 'from . import worker\n')
        self.write('pkg/worker.py', 'import app\nraise AssertionError("do not run")\n')
        report = inv.inventory(self.root)
        self.assertEqual(json.loads(inv.render(report)), report_as_json(report))
        self.assertEqual(report['status'], 'UNVERIFIED')
        self.assertEqual(report['coverage']['registry_denominator'], 2)
        self.assertEqual(report['coverage']['registry_uncovered'], 1)
        self.assertEqual(report['coverage']['tracked_entry_denominator'], 3)
        app = report['entries']['app.py']
        self.assertEqual(app['direct'], ['pkg/helper.py'])
        self.assertEqual(app['indirect'], ['pkg/worker.py'])
        self.assertIn((5, 'registry-optional', 'image-reader', 'optional', ''), app['evidence'])
        self.assertIn((5, 'local:registry', 'pkg/helper.py', 'required', ''), app['evidence'])
        self.assertFalse(report['registry'][1]['covered'])

    def test_python_evidence_strength_and_branches(self):
        self.write('app.py', '''import os, sys
from subprocess import run as launch
from agent_wholly_reach import portable_runtime as rt
try:
    import image_reader
except ImportError:
    image_reader = None
if os.name == "nt":
    launch(["chrome.exe"])
else:
    launch(["chromium"])
launch(["ffmpeg", "-version"])
launch([sys.executable, "-m", "pkg.worker"])
rt.resolve("x", root)
rt.venv_python(root)
launch(variable)
''')
        self.write('pkg/worker.py', 'pass')
        app = inv.inventory(self.root)['entries']['app.py']
        rows = [row[:4] for row in app['evidence']]
        self.assertIn((1, 'import', 'os', 'required'), rows)
        self.assertIn((5, 'import', 'image_reader', 'optional'), rows)
        self.assertIn((9, 'cli', 'chrome.exe', 'uncertain'), rows)
        self.assertIn((11, 'browser', 'chromium', 'uncertain'), rows)
        self.assertIn((12, 'cli', 'ffmpeg', 'required'), rows)
        self.assertIn('pkg/worker.py', app['direct'])
        self.assertIn((14, 'lookup', 'x', 'uncertain'), rows)
        self.assertIn((15, 'venv', 'resolver', 'uncertain'), rows)
        self.assertIn((16, 'dynamic', 'cli', 'uncertain'), rows)
        self.assertTrue(any(row[0:2] == (8, 'platform') for row in rows))
        self.assertTrue(any(row[0:2] == (8, 'fallback') for row in rows))

    def test_lexical_edges_binaries_and_parse_gaps(self):
        self.write('launch', '#!/bin/bash\ncommand -v node || exit 1\nnode main.mjs\n')
        self.write('main.mjs', 'import "./lib.js";\nspawnSync("ffprobe", args);')
        self.write('lib.js', 'const pw = require("playwright");\npw.chromium.launch();')
        self.write('check.ps1', 'if ($IsWindows) { Start-Process chrome.exe }')
        self.write('broken.py', 'if :\n')
        self.write('sample.exe', 'fixture')
        self.write('fixture-1-py3-none-any.whl', 'fixture')
        self.write('hint.py', 'example = "optional.exe"')
        entries = inv.inventory(self.root)['entries']
        self.assertEqual(entries['launch']['kind'], 'shell')
        self.assertIn('main.mjs', entries['launch']['direct'])
        self.assertIn('lib.js', entries['launch']['indirect'])
        for path, kind in [('check.ps1', 'platform'), ('main.mjs', 'cli'), ('lib.js', 'browser'),
                           ('sample.exe', 'opaque'), ('broken.py', 'parse-gap'), ('hint.py', 'path-hint'),
                           ('fixture-1-py3-none-any.whl', 'wheel-platform-tag')]:
            self.assertTrue(any(r[1] == kind and r[3] == 'uncertain' for r in entries[path]['evidence']), path)
        self.assertNotIn('cli', {r[1] for r in entries['hint.py']['evidence']})

    def test_write_check_stale_crlf_and_new_files(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(inv.main(['--check'], self.root), 1)
            self.assertEqual(inv.main(['--write'], self.root), 0)
            before = (self.root / inv.REPORT).read_bytes()
            self.write('app.py', 'import sys\r\n')
            self.assertEqual(inv.main(['--check'], self.root), 0)
            (self.root / 'app.py').write_bytes(b'import sys\n# change\n')
            self.assertEqual(inv.main(['--check'], self.root), 1)
            self.assertEqual((self.root / inv.REPORT).read_bytes(), before)
            (self.root / 'new.py').write_bytes(b'pass')
            (self.root / 'transient.pyc').write_bytes(b'fixture')
            report = inv.inventory(self.root)
            self.assertEqual(report['coverage']['new_entries'], 1)
            self.assertFalse(report['entries']['new.py']['tracked'])


def report_as_json(obj):
    return json.loads(json.dumps(obj))


if __name__ == '__main__':
    unittest.main()

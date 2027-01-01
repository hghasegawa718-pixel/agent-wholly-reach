"""Offline preflight contracts. Only the native fixture tests execute any program."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from agent_wholly_reach import adapter_status as st

YT = 'scripts/adapters/youtube/research_youtube_video.py'
MEDIA = 'scripts/runtime/research_media_full_read.py'
V2EX = 'scripts/adapters/v2ex/research_v2ex.py'
WEIBO = 'scripts/adapters/weibo/research_weibo_search.py'


class AdapterStatus(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='adapter-status-')
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        env = dict.fromkeys(('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'DRL_STATE_HOME'), temp.name)
        env.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
                   AWR_BYPASS='0', AWR_NO_SIGN_REPLAY='1', AWR_NO_ESCALATE='1',
                   DRL_NO_EGRESS_RETRY='1', DRL_DASHBOARD='off')
        context = patch.dict(os.environ, env)
        context.start()
        self.addCleanup(context.stop)

    def test_no_process_during_planning(self):
        with patch('subprocess.Popen', side_effect=AssertionError('no children')), \
             patch('socket.socket.connect', side_effect=AssertionError('no network')):
            for rel, action in ((YT, 'read'), (YT, 'search'), (MEDIA, 'frames'), (WEIBO, 'discovery'), (V2EX, 'node')):
                row = st.assess(ROOT, rel, action)
                self.assertIsInstance(row['missing'], list)
                self.assertIsInstance(row['evidence'], list)
                self.assertFalse(row['functional_tested'] or row['remote_tested'])
            self.assertNotEqual(st.assess(ROOT, YT, 'search')['status'], st.READY)
            self.assertFalse((self.tmp / 'adapter-probes-v1').exists())

    def test_known_stdlib_only_and_action_boundaries(self):
        with patch.object(st.rt, 'resolve', side_effect=AssertionError('wrong tool branch')):
            for rel, action in ((YT, 'metadata'), (YT, 'captions'), (V2EX, 'node')):
                row = st.assess(ROOT, rel, action)
                self.assertEqual(row['status'], st.READY, row)
                self.assertIn('static_only:not_live_tested', row['evidence'])
            self.assertEqual(st.assess(ROOT, YT, 'not-an-action')['status'], st.UNVERIFIED)
            self.assertEqual(st.assess(ROOT, 'scripts/../setup_runtime.py')['status'], st.UNVERIFIED)

    def test_installable_is_not_installed(self):
        with patch.object(st.rt, 'resolve', return_value=('missing', [])), \
             patch('subprocess.Popen', side_effect=AssertionError('no install')):
            for action in ('discovery', 'search'):
                row = st.assess(ROOT, YT, action, probe=True)
                self.assertEqual(row['status'], st.INSTALLABLE, row)
                self.assertEqual(row['missing'], ['yt-dlp'])
            with patch.object(st.rt, 'expected_hash', return_value='0' * 64):
                self.assertEqual(st.assess(ROOT, YT, 'search')['status'], st.MISSING_DEPENDENCY)

    def test_untrusted_launcher_never_probed(self):
        with patch.object(st.rt, 'resolve', return_value=('PATH', [sys.executable])), \
             patch('subprocess.Popen', side_effect=AssertionError('unverified launcher')):
            self.assertEqual(st.assess(ROOT, YT, 'search', probe=True)['status'], st.UNVERIFIED)

    def test_platform_rejections_are_not_native_passes(self):
        for system in (('ios', 'arm64'), ('android', 'arm64'), ('unknown', 'x64')):
            with patch.object(st.rt, 'host', return_value=system):
                row = st.assess(ROOT, V2EX, 'node')
                self.assertEqual(row['status'], st.UNSUPPORTED_PLATFORM)
        with patch.object(st.rt, 'host', return_value=('termux', 'arm64')):
            self.assertEqual(st.assess(ROOT, WEIBO, 'discovery')['status'], st.UNSUPPORTED_PLATFORM)

    def test_runtime_dependencies_are_action_specific(self):
        with patch.object(st.rt, 'resolve', return_value=('missing', [])), \
             patch.object(st.rt, 'tessdata_dir', return_value=None), \
             patch.object(st.rt, 'whisper_model', return_value=None):
            for action, expected in [('frames', ['ffmpeg', 'ffprobe']), ('audio', ['ffmpeg', 'ffprobe']),
                                     ('asr', ['ffmpeg', 'ffprobe', 'whisper-cli', 'whisper-model']),
                                     ('ocr', ['tessdata:eng+chi_sim', 'tesseract'])]:
                row = st.assess(ROOT, MEDIA, action)
                self.assertEqual(row['status'], st.MISSING_DEPENDENCY, row)
                self.assertEqual(row['missing'], expected)
            for name, tool in (('x', 'x'), ('facebook', 'fb'), ('tiktok', 'tt')):
                row = st.assess(ROOT, f'scripts/adapters/{name}/research_{name}_cli.py')
                self.assertIn(tool, row['missing'], row)
            self.assertIn('browser', st.assess(ROOT, WEIBO, 'discovery')['missing'])

    def test_module_closure_and_dynamic_imports_are_not_executed(self):
        rel = 'scripts/adapters/demo/research_demo.py'
        helper = 'scripts/runtime/research_helper.py'
        entry = ("import argparse, research_helper\n"
                 "def main():\n    argparse.ArgumentParser().parse_args()\n"
                 "if __name__ == '__main__': main()\n")
        registry = self.tmp / 'capabilities/registry.json'
        registry.parent.mkdir()
        def fixture(body):
            rows = []
            for key, content in ((rel, entry), (helper, body)):
                path = self.tmp / key
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content.encode())
                rows.append(dict(path=key, role='candidate', needs=['sample'],
                                 sha256=hashlib.sha256(content.encode()).hexdigest()))
            registry.write_text(json.dumps(dict(cards=rows)), encoding='utf-8')
            return st.assess(self.tmp, rel, 'sample')
        with patch('subprocess.Popen', side_effect=AssertionError('must not execute')):
            missing = fixture("from importlib import import_module as load\nload('drl_missing_fixture_module')\n")
            self.assertIn('drl_missing_fixture_module', missing['missing'])
            self.assertEqual(fixture('import importlib\nimportlib.import_module(variable)')['status'], st.UNVERIFIED)
            optional = fixture('try:\n    import drl_optional_module\nexcept ImportError:\n    pass\n')
            self.assertNotIn('drl_optional_module', optional['missing'])
            self.assertEqual(fixture('import urllib.missing_fixture_module')['status'], st.MISSING_DEPENDENCY)
            self.assertEqual(fixture('def !invalid:')['status'], st.UNVERIFIED)
            fixture('import json')
            (self.tmp / helper).write_text('import math', encoding='utf-8')
            self.assertEqual(st.assess(self.tmp, rel, 'sample')['status'], st.UNVERIFIED)
            (self.tmp / helper).unlink()
            self.assertIn(helper, st.assess(self.tmp, rel, 'sample')['missing'])
            (self.tmp / 'scripts/example.py').write_text('print(1)', encoding='utf-8')
            self.assertEqual(st.assess(self.tmp, 'scripts/example.py')['status'], st.UNVERIFIED)

    def test_native_yt_fixture_cache_is_authenticated_and_cross_process(self):
        source, _ = st.rt.resolve('yt-dlp', ROOT)
        if source not in ('bundled', 'managed'):
            self.skipTest('no pinned native yt-dlp on this host; not tested')
        row = st.assess(ROOT, YT, 'search', probe=True)
        self.assertEqual(row['status'], st.READY, row)
        self.assertTrue(any('probed_local_json:' in item for item in row['evidence']))
        code = ("import json,sys,subprocess; sys.path.insert(0,sys.argv[1]); "
                "from agent_wholly_reach import adapter_status as st; "
                "subprocess.Popen=None; print(json.dumps(st.assess(sys.argv[1],sys.argv[2],'discovery')))")
        output = subprocess.check_output([sys.executable, '-I', '-B', '-c', code, str(ROOT), YT],
                                         cwd=self.tmp, timeout=30)
        cached = json.loads(output)
        self.assertEqual(cached['status'], st.READY, cached)
        self.assertTrue(any('cached_local_json:' in item for item in cached['evidence']))
        with patch('socket.gethostname', return_value='different-invalid-host'):
            self.assertEqual(st.assess(ROOT, YT, 'search')['status'], st.UNVERIFIED)
        with patch('time.time', return_value=10**11):
            self.assertEqual(st.assess(ROOT, YT, 'search')['status'], st.UNVERIFIED)
        receipt, = (self.tmp / 'adapter-probes-v1').glob('*.json')
        receipt.write_text('{"status":"READY","mac":"forged","time":1}', encoding='utf-8')
        self.assertEqual(st.assess(ROOT, YT, 'search')['status'], st.UNVERIFIED)

    def test_native_analytics_fixture(self):
        rel = 'scripts/engine/research_comment_analytics.py'
        row = st.assess(ROOT, rel, 'sample')
        self.assertEqual(row['status'], st.READY, row)
        raw = self.tmp / 'comments.jsonl'
        raw.write_text('{"id":"t1","text":"local alpha"}\n{"id":"t2","text":"local beta"}\n', encoding='utf-8')
        out = self.tmp / 'out'
        subprocess.run([sys.executable, '-I', '-B', '-S', str(ROOT / rel), '--input', str(raw),
                        '--output-dir', str(out)], cwd=self.tmp, capture_output=True, check=True, timeout=30)
        result = json.loads((out / 'analytics.json').read_bytes())
        self.assertEqual(result['corpus_metrics']['total_unique_comments'], 2)
        self.assertEqual(result['stratified_sample']['exported_count'], 2)
        self.assertIn('<svg', (out / 'timeline.svg').read_text(encoding='utf-8'))

    def test_literal_cli_tokens_are_not_route_prose(self):
        ach = 'scripts/engine/research_ach.py'
        for prose in ('ach', 'hypothesis'):
            row = st.assess(ROOT, ach, prose, literal=True)
            self.assertEqual((row['status'], row['reason']), (st.UNVERIFIED, 'unknown_cli_action'), prose)
        declared = st.assess(ROOT, ach, 'score', literal=True)
        self.assertEqual(declared['status'], st.READY, declared)
        no_command = st.assess(ROOT, ach, None, literal=True)
        self.assertEqual((no_command['status'], no_command['reason']), (st.UNVERIFIED, 'missing_cli_action'))
        for prose in ('grounding', 'redteam'):
            self.assertEqual(st.assess(ROOT, 'scripts/engine/research_grounding_audit.py', prose, literal=True)['status'], st.UNVERIFIED)
        self.assertEqual(st.assess(ROOT, 'scripts/engine/research_grounding_audit.py', 'audit', literal=True)['status'], st.READY)
        yt = 'scripts/adapters/youtube/research_youtube_video.py'
        self.assertEqual(st.assess(ROOT, yt, 'read', literal=True)['status'], st.READY)
        self.assertNotEqual(st.assess(ROOT, yt, 'search', literal=True)['status'], st.READY)
        self.assertEqual(st.assess(ROOT, yt, 'metadata', literal=True)['status'], st.UNVERIFIED)

    def test_native_comparison_fixture(self):
        rel = 'scripts/adapters/misc/research_social_compare.py'
        if not (ROOT / rel).is_file():
            self.skipTest('DRL-only comparison adapter')
        self.assertEqual(st.assess(ROOT, rel, 'comparison')['status'], st.READY)
        sample = dict(id='s1', url='https://example.invalid/s1', platform='fixture', language='en',
                      public_author_role='sample', published_at='unknown', observed_at='2025-01-02',
                      locator='item1', source_family='example', voice_scope='post_body',
                      attribution='author', content_origin='original', stance={'label': 'neutral'},
                      action=dict(stage='none', basis='unknown', target='none', description='none'))
        data = dict(question='sample', proposition='fixture', sampling='synthetic',
                    stance_definitions={'neutral': 'neutral', 'unknown': 'unknown'}, samples=[sample])
        raw = self.tmp / 'samples.json'
        raw.write_text(json.dumps(data), encoding='utf-8')
        result = subprocess.check_output([sys.executable, '-I', '-B', '-S', str(ROOT / rel),
                                          'check', str(raw)], cwd=self.tmp, timeout=30)
        row = json.loads(result)
        self.assertEqual(row['counts']['valid'], 1)
        self.assertEqual(row['matrix'][0]['sample_ids'], ['s1'])


if __name__ == '__main__':
    unittest.main()

"""Harness contracts; these are not native platform evidence."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('native_smoke', Path(__file__).with_name('native_adapter_smoke.py'))
smoke = importlib.util.module_from_spec(spec)
spec.loader.exec_module(smoke)


class HarnessTests(unittest.TestCase):
    def test_host_expectation_cannot_override_detection(self):
        with patch.object(smoke, 'check_action', side_effect=AssertionError):
            report = smoke.run(expect_host='not-a-host')
            self.assertEqual(report['host']['system'], smoke.rt.host()[0])
            self.assertEqual(report['status'], 'UNVERIFIED')
            self.assertEqual(report['actions'], [])
            self.assertEqual(smoke.run(expect_arch='not-a-cpu')['status'], 'UNVERIFIED')

    def test_help_success_and_unsupported_are_not_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            for reply in (b'usage: transcript', b'{"status":"UNSUPPORTED_PLATFORM"}',
                          b'{"status":"excerpt_read"}', b'{}'):
                with self.subTest(reply=reply), patch.object(smoke, 'execute', return_value=reply):
                    row = smoke.check_action(*smoke.ACTIONS[0], Path(tmp))
                    self.assertEqual(row['status'], 'FAIL')

    def test_missing_tool_and_import_failure_are_not_skips(self):
        with patch.object(smoke.rt, 'resolve', return_value=('missing', [])):
            row = smoke.check_action(*smoke.ACTIONS[2], None)
            self.assertEqual(row['status'], 'FAIL')
            self.assertEqual(row['reason'], 'missing ffmpeg')
        with patch.object(smoke, 'execute', side_effect=ImportError('private-path')):
            with tempfile.TemporaryDirectory() as tmp:
                row = smoke.check_action(*smoke.ACTIONS[0], Path(tmp))
                self.assertEqual(row['status'], 'FAIL')
                self.assertNotIn('private-path', json.dumps(row))

    def test_unverified_is_nonzero_and_evidence_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'report.json'
            args = ['smoke', '--expect-host', 'not-a-host', '--output', str(out)]
            with patch.object(smoke.sys, 'argv', args), patch('builtins.print'):
                self.assertNotEqual(smoke.main(), 0)
                self.assertEqual(json.loads(out.read_bytes())['status'], 'UNVERIFIED')
                with self.assertRaises(FileExistsError):
                    smoke.main()


if __name__ == '__main__':
    unittest.main()

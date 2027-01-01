"""Offline contracts. Only the native tests run real binaries, never a site request."""
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
ADAPTERS = ROOT / 'scripts/adapters'
for folder in (ADAPTERS, ADAPTERS / 'x', ADAPTERS / 'facebook', ADAPTERS / 'tiktok'):
    sys.path.insert(0, str(folder))
import _special_cli as gate
import research_facebook_cli as fb
import research_tiktok_cli as tt
import research_tiktok_cli_meta as meta
import research_x_cli as x

REQUESTS = (
    ('x', x, ['--mode', 'tweet', '--post-id', '123456789']),
    ('fb', fb, ['--url', 'https://www.facebook.com/LocalFixture/posts/1/']),
    ('tt', tt, ['--mode', 'video', '--target', '123456789']),
    ('tt', meta, ['--url', '123456789']),
)


class OfflineContracts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='cli fixture ')
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        env = mock.patch.dict(os.environ, {k: tmp.name for k in (
            'HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'DRL_STATE_HOME')})
        env.start()
        self.addCleanup(env.stop)
        for tool in ('X', 'TT', 'FB'):
            for suffix in ('', '_SHA256'):
                os.environ.pop(f'AWR_{tool}_CLI{suffix}', None)

    def test_no_process_or_network_on_missing_restricted_or_ambiguous(self):
        for name, module, args in REQUESTS:
            for source, prefix, reason in (
                    ('missing', [], 'missing_or_untrusted'), ('restricted', [], 'unsupported_platform'),
                    ('PATH', [sys.executable], 'missing_or_untrusted'),
                    ('configured', [sys.executable, 'extra'], 'missing_or_untrusted')):
                out = self.tmp / 'out'
                with self.subTest(module=module.__name__, source=source), \
                     mock.patch.object(gate.rt, 'resolve', return_value=(source, prefix)) as resolve, \
                     mock.patch.object(subprocess, 'run') as run, \
                     mock.patch.object(meta, '_tikwm_detail') as mirror, redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(module.main([*args, '--output-dir', str(out)]), 2)
                    resolve.assert_called_once_with(name, ROOT)
                    self.assertEqual(json.loads(buf.getvalue())['error'], f'{name}_cli_{reason}')
                    run.assert_not_called()
                    mirror.assert_not_called()
                    self.assertFalse(out.exists())

    def test_reject_same_name_path_and_unpinned_absolute_file(self):
        os.environ['PATH'] = str(self.tmp)
        with mock.patch.object(subprocess, 'run') as run:
            for name in ('tt', 'fb', 'x'):
                path = self.tmp / (name + ('.exe' if os.name == 'nt' else ''))
                path.write_bytes(b'not an approved tool')
                path.chmod(0o700)
                with self.assertRaises(ValueError):
                    gate.require_cli(name, self.tmp)
                os.environ[f'AWR_{name.upper()}_CLI'] = str(path)
                with self.assertRaises(ValueError):
                    gate.require_cli(name, ROOT)
            run.assert_not_called()

    def test_renamed_pe_is_never_probed_on_non_windows(self):
        path = self.tmp / 'tt'
        path.write_bytes(b'MZ' + bytes(4096))
        path.chmod(0o700)
        os.environ['AWR_TT_CLI'] = str(path)
        os.environ['AWR_TT_CLI_SHA256'] = hashlib.sha256(path.read_bytes()).hexdigest()
        for host in (('linux', 'x64'), ('macos', 'arm64'), ('termux', 'arm64')):
            with mock.patch.object(gate.rt, 'host', return_value=host), mock.patch.object(subprocess, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'missing_or_untrusted'):
                    gate.require_cli('tt', ROOT)
                run.assert_not_called()

    def test_explicit_digest_recheck_and_exact_isolated_version_gate(self):
        path = self.tmp / 'native'
        path.write_bytes(b'test fixture')
        os.environ['AWR_X_CLI_SHA256'] = '0' * 64
        with mock.patch.object(gate.rt, 'resolve', return_value=('configured', [str(path)])), \
             mock.patch.object(subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'digest_mismatch'):
                gate.require_cli('x', ROOT)
            run.assert_not_called()
            os.environ['AWR_X_CLI_SHA256'] = hashlib.sha256(path.read_bytes()).hexdigest()
            run.return_value = subprocess.CompletedProcess([], 0, b'other version 0.5.0')
            with self.assertRaisesRegex(ValueError, 'version_mismatch'):
                gate.require_cli('x', ROOT)
            self.assertEqual(run.call_args.args[0], [str(path), '--version'])
            kwargs = run.call_args.kwargs
            self.assertNotIn('AWR_X_CLI_SHA256', kwargs['env'])
            self.assertEqual(kwargs['env']['HOME'], kwargs['cwd'])
            self.assertLessEqual(kwargs['timeout'], 5)
            self.assertEqual(kwargs['stdin'], subprocess.DEVNULL)
            run.side_effect = subprocess.TimeoutExpired([], 5)
            with self.assertRaisesRegex(ValueError, 'version_unverified'):
                gate.require_cli('x', ROOT)

    def test_configured_adapters_use_selected_executable_and_preserve_evidence(self):
        for name, module, args in REQUESTS:
            tool = gate.NativeCLI(self.tmp / name, 'configured', gate.VERSIONS[name], 'a' * 64, None)
            out = self.tmp / module.__name__
            data = '[{"id":"123456789","text":"fixture"}]'
            raw = data if module is fb else data.encode()
            if module is x:
                raw = raw[1:-1]
            done = subprocess.CompletedProcess([], 0, raw, '' if module is fb else b'')
            with self.subTest(module=module.__name__), mock.patch.object(module, 'require_cli', return_value=tool), \
                 mock.patch.object(subprocess, 'run', return_value=done) as run, \
                 mock.patch.object(meta, '_tikwm_detail') as mirror, redirect_stdout(io.StringIO()):
                self.assertEqual(module.main([*args, '--output-dir', str(out)]), 0)
                mirror.assert_not_called()
                for call in run.call_args_list:
                    argv = call.args[0]
                    self.assertEqual(argv[0], str(tool.path))
                    self.assertEqual(argv[argv.index('--retries') + 1], '0')
                    self.assertIn('--no-cache', argv)
                    self.assertIn('--data-dir', argv)
                    if module is fb:
                        self.assertEqual(argv[argv.index('--tier') + 1], '0')
                receipt = json.loads(next(out.glob('*-result.json')).read_text(encoding='utf-8'))
                self.assertEqual(receipt['tool']['source'], 'configured')
                self.assertEqual(receipt['tool']['binary_sha256' if module is fb else 'sha256'], tool.sha256)
                self.assertIsNone(receipt['tool'].get('commit'))
                self.assertNotIn(str(tool.path), receipt.get('command', []))

    def test_configured_failure_never_tries_another_command_or_provider(self):
        for name, module, args in REQUESTS:
            tool = gate.NativeCLI(self.tmp / name, 'configured', gate.VERSIONS[name], 'a' * 64, None)
            out = self.tmp / module.__name__
            raw = '' if module is fb else b''
            done = subprocess.CompletedProcess([], 4, raw, raw)
            with self.subTest(module=module.__name__), mock.patch.object(module, 'require_cli', return_value=tool), \
                 mock.patch.object(subprocess, 'run', return_value=done) as run, \
                 mock.patch.object(meta, '_tikwm_detail') as mirror, redirect_stdout(io.StringIO()):
                self.assertNotEqual(module.main([*args, '--output-dir', str(out)]), 0)
                self.assertEqual(run.call_count, 1)
                mirror.assert_not_called()

    def test_real_native_x_reference_and_fb_handle_offline(self):
        if not all(gate.rt.resolve(n, ROOT)[0] == 'bundled' for n in ('x', 'fb')):
            self.skipTest('no pinned local x/fb bundles on this host')
        binaries = {}
        for name in ('x', 'fb'):
            pinned = gate.require_cli(name, ROOT)
            dest = self.tmp / pinned.path.name
            shutil.copy2(pinned.path, dest)
            os.environ[f'AWR_{name.upper()}_CLI'] = str(dest)
            os.environ[f'AWR_{name.upper()}_CLI_SHA256'] = pinned.sha256
            configured = gate.require_cli(name, ROOT)
            self.assertEqual(configured.source, 'configured')
            binaries[name] = configured.path
        ref = 'https://x.com/LocalFixture/status/1234567890123456789'
        result = subprocess.run([str(binaries['x']), 'classify', ref, '-o', 'jsonl', '--quiet',
                                 '--no-cache', '--retries', '0', '--data-dir', str(self.tmp)],
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=10, check=True)
        rows, bad = x.parse_jsonl(result.stdout)
        self.assertEqual((bad, rows[0]['kind'], rows[0]['id']), (0, 'tweet', ref.rsplit('/', 1)[1]))
        handle = fb.invoke(binaries['fb'], 'id', 'LocalFixture', self.tmp, self.tmp, None, 1, 10)
        self.assertIsNone(handle['error'])
        self.assertEqual(fb.first(handle['parsed'])['handle'], 'LocalFixture')

    def test_real_native_tt_version_contract_only(self):
        if gate.rt.resolve('tt', ROOT)[0] != 'bundled':
            self.skipTest('no pinned local tt bundle on this host')
        pinned = gate.require_cli('tt', ROOT)
        dest = self.tmp / pinned.path.name
        shutil.copy2(pinned.path, dest)
        os.environ['AWR_TT_CLI'] = str(dest)
        os.environ['AWR_TT_CLI_SHA256'] = pinned.sha256
        self.assertEqual(gate.require_cli('tt', ROOT).version, '0.2.1')
        os.environ['AWR_TT_CLI_SHA256'] = '0' * 64
        with mock.patch.object(subprocess, 'run') as run, self.assertRaises(ValueError):
            gate.require_cli('tt', ROOT)
        run.assert_not_called()


if __name__ == '__main__':
    unittest.main()

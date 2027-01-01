"""Offline preflight for one local CLI action, never proof of remote access.

READY means the registered entry and its local prerequisites were checked on
this host. It does not mean a live request succeeded. Planning never imports an
adapter, runs a command, installs, extracts or writes anything. An explicit
probe can additionally exercise a pinned tool on synthetic local input.
"""
from __future__ import annotations

import ast
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from functools import lru_cache
from importlib.machinery import BuiltinImporter, FrozenImporter, PathFinder
from pathlib import Path

from . import portable_runtime as rt

READY = 'READY'
INSTALLABLE = 'INSTALLABLE'
MISSING_DEPENDENCY = 'MISSING_DEPENDENCY'
UNSUPPORTED_PLATFORM = 'UNSUPPORTED_PLATFORM'
UNVERIFIED = 'UNVERIFIED'

_YOUTUBE = 'scripts/adapters/youtube/research_youtube_video.py'
_SUBTITLE = 'scripts/adapters/youtube/research_youtube_subtitle.py'
_VIDEO = 'scripts/runtime/research_video_ytdlp.py'
_MEDIA = 'scripts/runtime/research_media_full_read.py'
_YT_ASSETS = {
    'yt-dlp': 'e51e69e89489f199530f13d32a4342da3ddb2cf34842f364603a066db05afbf3',
    'yt-dlp.exe': 'f5389d3698ecde4ef06f4e6b1ce0294fe9ac1396228c8990b8d3416d6d177a7d',
    'yt-dlp_arm64.exe': '0066dbac3c124028e2dcae2a197fccee33cd91f456313d24f7af89fd54590e98',
    'yt-dlp_x86.exe': 'c0407c66361f50a99e10949ae882ea2ad7de9086b75d226d8fd88da4f74828fa',
}
_CLI = {'x_cli': 'x', 'facebook_cli': 'fb', 'tiktok_cli': 'tt', 'tiktok_cli_meta': 'tt'}
_NODE_BROWSER = set('''weibo_search douyin_video douyin_comments douyin_browser_api
    xhs_browser xhs_dom_full xhs_notes tumblr_notes instagram_ssr_comments
    xianyu_recommend zhihu_question_hot_comments weibo_video_media xhs_note_media
    tumblr_post_media facebook_mobile_replies public_browser'''.split())
_VENV = {'sohu_author_feed', 'zhihu_question', 'smzdm_search'}
_PY_BROWSER = {'browser_render', 'facebook_permalink_comments', 'crawl4ai'}
_MEDIA_TOOLS = {
    'image': (), 'ocr': ('tesseract',), 'image-ocr': ('tesseract',),
    'frames': ('ffprobe', 'ffmpeg'), 'audio': ('ffprobe', 'ffmpeg'),
    'asr': ('ffprobe', 'ffmpeg', 'whisper-cli'),
    'transcribe': ('ffprobe', 'ffmpeg', 'whisper-cli'),
    'local-video': ('ffprobe', 'ffmpeg'), 'video': ('yt-dlp', 'ffprobe', 'ffmpeg'),
}


def _result(status, reason, missing=(), evidence=()):
    # A dependency fixture is not an end-to-end action test either.
    return dict(status=status, reason=reason, missing=sorted(set(missing)), evidence=list(evidence),
                scope='local_prerequisites', functional_tested=False, remote_tested=False)


def _file(root, rel):
    if not rel.startswith(('scripts/', 'capabilities/', 'agent_wholly_reach/', 'assets/')) or any(
            part in ('', '.', '..') or ':' in part or '\\' in part for part in rel.split('/')):
        raise ValueError('invalid relative path')
    path = root / rel
    if not path.resolve().is_relative_to(root) or path.is_symlink():
        raise ValueError('outside root')
    return path


def _stamp(path):
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


@lru_cache(maxsize=4)
def _cards(path, stamp):
    data = json.loads(path.read_bytes())['cards']
    cards, modules = {}, {}
    for card in data:
        rel = card['path']
        if rel in cards:
            raise ValueError('ambiguous registration')
        cards[rel] = card
        if rel.startswith('scripts/') and rel.endswith('.py'):
            name = Path(rel).stem
            modules[name] = None if name in modules else rel
    return cards, modules


@lru_cache(maxsize=1)
def _aliases():
    from .registry import ROUTES
    aliases = {}
    for route in ROUTES:
        names = aliases.setdefault(Path(route.script).name, set())
        names.update(route.actions)
        if route.args and not route.args[0].startswith('-'):
            names.add(route.args[0])
    return aliases


def _literal(node):
    return node.value if isinstance(node, ast.Constant) and isinstance(node.value, str) else ''


class _Scan(ast.NodeVisitor):
    """Conservative closure: inspect function bodies too, but not optional imports as blockers."""
    def __init__(self, rel, action):
        self.rel, self.action = rel, action
        self.imports, self.optional, self.choices, self.flags = set(), set(), set(), set()
        self.entry = self.parser = False
        self.action_required = False
        self.guarded = False
        self.dynamic_names = {'__import__', 'import_module'}

    def _add(self, module):
        if not module or not all(part.isidentifier() for part in module.split('.')):
            self.flags.add('dynamic_import')
        else:
            (self.optional if self.guarded else self.imports).add(module)

    def visit_Import(self, node):
        for alias in node.names:
            self._add(alias.name)

    def visit_ImportFrom(self, node):
        if node.level and not self.rel.startswith('agent_wholly_reach/'):
            self.flags.add('relative_import')
        elif node.module == 'agent_wholly_reach' or node.level and not node.module:
            for alias in node.names:
                self._add('agent_wholly_reach.' + alias.name)
        else:
            self._add(node.module)
            if node.module in ('importlib', 'builtins'):
                for alias in node.names:
                    if alias.name in ('import_module', '__import__'):
                        self.dynamic_names.add(alias.asname or alias.name)

    def visit_Try(self, node):
        old = self.guarded
        for handler in node.handlers:
            if handler.type and any(isinstance(n, ast.Name) and n.id in ('ImportError', 'ModuleNotFoundError')
                                    for n in ast.walk(handler.type)):
                self.guarded = True
                if any(isinstance(n, ast.Raise) for n in ast.walk(handler)):
                    self.flags.add('conditional_dependency')
        for child in node.body:
            self.visit(child)
        self.guarded = old
        for child in node.handlers + node.orelse + node.finalbody:
            self.visit(child)

    def visit_FunctionDef(self, node):
        # These branches have an explicit contract and a separate dependency check.
        if self.rel == _YOUTUBE and node.name == 'search' and self.action not in ('search', 'discovery'):
            return
        if self.rel.endswith('/research_tumblr_public.py') and node.name == 'browser_rss' and self.action != 'browser':
            return
        self.generic_visit(node)

    def visit_If(self, node):
        test = node.test
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Eq):
            left, right = test.left, test.comparators[0]
            if isinstance(left, ast.Name) and left.id == '__name__' and _literal(right) == '__main__':
                self.entry = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                                 and n.func.id in ('main', 'run', 'cli') for n in ast.walk(node))
            if isinstance(left, ast.Attribute) and left.attr in ('action', 'mode') and _literal(right):
                self.choices.add(_literal(right))
            if (self.action and isinstance(left, ast.Attribute) and left.attr in ('action', 'mode')
                    and _literal(right) and self.action in self.choices):
                for child in node.body if _literal(right) == self.action else node.orelse:
                    self.visit(child)
                return
        # Hand-written dispatchers may test args.action in ('a', 'b') instead
        # of declaring argparse choices. These are real CLI action tokens too.
        if (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.In)
                and isinstance(test.left, ast.Attribute) and test.left.attr in ('action', 'mode')
                and isinstance(test.comparators[0], (ast.List, ast.Tuple, ast.Set))):
            literals = {_literal(n) for n in test.comparators[0].elts} - {''}
            self.choices.update(literals)
            if self.action in literals:
                for child in node.body:
                    self.visit(child)
                return
        if self.rel.endswith('/research_public_window.py') and isinstance(test, ast.Name) and test.id == 'render':
            for child in node.body if self.action == 'render' else node.orelse:
                self.visit(child)
            return
        self.generic_visit(node)

    def visit_Call(self, node):
        func = node.func
        name = func.id if isinstance(func, ast.Name) else getattr(func, 'attr', '')
        if name in self.dynamic_names:
            self._add(_literal(node.args[0]) if node.args else '')
        if name in ('exec', 'eval', 'exec_module', 'run_path', 'run_module', 'spec_from_file_location',
                    'load_module', 'find_spec', 'CDLL', 'WinDLL', 'system', 'popen', 'which', 'dlopen'):
            self.flags.add('dynamic_runtime')
        if name == 'parse_args':
            self.parser = True
        if name in ('add_argument', 'add_argument_group', 'add_mutually_exclusive_group'):
            for arg in node.args:
                flag = _literal(arg)
                if flag in ('--action', '--mode', 'action', 'mode', 'command', 'subcommand', 'cmd'):
                    for kw in node.keywords:
                        if kw.arg == 'choices' and isinstance(kw.value, (ast.List, ast.Tuple, ast.Set)):
                            self.choices.update(filter(None, map(_literal, kw.value.elts)))
                        if kw.arg == 'required' and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                            self.action_required = True
        if name == 'add_subparsers':
            for kw in node.keywords:
                if kw.arg == 'required' and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    self.action_required = True
        if name == 'add_parser' and node.args:
            self.choices.add(_literal(node.args[0]))
            for kw in node.keywords:
                if kw.arg == 'aliases' and isinstance(kw.value, (ast.List, ast.Tuple, ast.Set)):
                    self.choices.update(filter(None, map(_literal, kw.value.elts)))
        self.choices.discard('')
        self.generic_visit(node)

    def visit_Constant(self, node):
        text = _literal(node)
        if re.search(r'(?i)\.(?:exe|bat|cmd|mjs|dll|so|dylib|ps1)$|^[a-z]:[\\/]', text):
            self.flags.add('native_asset')


@lru_cache(maxsize=768)
def _scan(blob, rel, branch):
    source = blob.decode('utf-8-sig')
    tree = ast.parse(source)
    compile(tree, rel, 'exec', dont_inherit=True)
    scan = _Scan(rel, branch)
    scan.visit(tree)
    # A guard that merely calls a nonexistent main is not an entry point.
    scan.entry = scan.entry and any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                                    and n.name in ('main', 'run', 'cli') for n in tree.body)
    return scan


def _module_exists(name):
    # No importlib.util.find_spec on dotted names: it executes parent packages.
    search = [p for p in sys.path if p and os.path.isabs(p)]
    parts = name.split('.')
    for i, part in enumerate(parts):
        if not part.isidentifier():
            return False
        dotted = '.'.join(parts[:i+1])
        spec = (BuiltinImporter.find_spec(dotted) or FrozenImporter.find_spec(dotted)
                or PathFinder.find_spec(dotted, search))
        if not spec:
            return False
        search = spec.submodule_search_locations or []
    return True


def _closure(root, rel, action, cards, modules):
    pending, seen, missing, flags = [rel], {}, set(), set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        path = _file(root, current)
        if not path.is_file():
            missing.add(current)
            continue
        blob = path.read_bytes().replace(b'\r\n', b'\n')
        seen[current] = hashlib.sha256(blob).hexdigest()
        card = cards.get(current, {})
        if seen[current] != card.get('sha256'):
            flags.add('unregistered_or_changed_source')
        if not current.endswith('.py'):
            flags.add('non_python_dependency')
            continue
        # Only prune a branch for the CLI itself and for explicitly mapped delegates.
        branch = action if current == rel else ''
        if current == _YOUTUBE and rel == _SUBTITLE:
            branch = 'subtitle'
        scan = _scan(blob, current, branch)
        if current == rel and not (scan.entry and scan.parser):
            flags.add('unverified_entry')
        # Tool discovery and the subprocess sites of these reviewed scripts are
        # accounted for separately, not a general exemption for subprocess users.
        explicit = current in (_YOUTUBE, _VIDEO, 'agent_wholly_reach/portable_runtime.py')
        flags.update(scan.flags - ({'dynamic_runtime', 'native_asset'} if explicit else set()))
        pending.extend(card.get('dependencies', {}).get('local_scripts', ()))
        for module in scan.imports:
            name = module.split('.')[0]
            if name == 'agent_wholly_reach':
                pending.append('agent_wholly_reach/__init__.py')
                if '.' in module:
                    pending.append(module.replace('.', '/') + '.py')
            elif name in modules:
                if modules[name]:
                    pending.append(modules[name])
                else:
                    flags.add('ambiguous_local_dependency')
            elif name.startswith('research_') or name in ('_paths', '_safe_extract', '_browser_runtime'):
                missing.add(name + '.py')
            elif name in ('winreg', 'msvcrt', 'winsound', 'fcntl', 'pwd', 'grp', 'resource', 'termios'):
                if not _module_exists(name):
                    flags.add('platform_module:' + name)
            elif name in getattr(sys, 'stdlib_module_names', ()):
                if not _module_exists(module):
                    missing.add(module)
                elif name in ('subprocess', 'ctypes', 'multiprocessing') and not explicit:
                    flags.add('unverified_external_call')
            else:
                flags.add('unverified_python_package:' + name)
                if not _module_exists(name) and not (root / 'vendor/runtime' / name).is_dir():
                    missing.add(name)
        if scan.optional - scan.imports and current != _VIDEO:
            flags.add('unverified_optional_branch')
        if current in (_YOUTUBE, _VIDEO) and rel not in (_YOUTUBE, _SUBTITLE, _VIDEO, _MEDIA):
            flags.add('unverified_indirect_tool')
    return seen, missing, flags


def _js_playwright(root):
    # Same ordered sources as _browser_runtime; never create or extract a cache.
    candidates = [Path(p).expanduser() for p in (os.getenv('PLAYWRIGHT_NODE_MODULES'),
                  *os.getenv('NODE_PATH', '').split(os.pathsep)) if p]
    cache = (Path(os.getenv('LOCALAPPDATA') or Path.home()) / 'deep-research-loop/cache' if os.name == 'nt'
             else Path(os.getenv('XDG_CACHE_HOME') or Path.home() / '.cache') / 'deep-research-loop')
    candidates.extend([root / 'assets/browser-bridge/node_modules', root / 'node_modules',
                       rt.runtime_home() / 'tools/browser-bridge/node_modules', cache / 'playwright-modules/node_modules'])
    if any(p.is_absolute() and (p / 'playwright/package.json').is_file() and
           (p / 'playwright/index.js').is_file() for p in candidates):
        return True
    archive = root / 'assets/agent-reach/runtime-tools/playwright-node-modules.zip'
    return archive.is_file() and _digest(archive, _stamp(archive)) == 'ddf487f8a49fe18f01f11126302cb2a87def4c00233ebf86a8cb3892b59a0dca'


@lru_cache(maxsize=16)
def _digest(path, stamp):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _extras(root, rel, action, system):
    name = Path(rel).stem.removeprefix('research_')
    tools, missing, flags = set(), set(), set()
    if rel == _VIDEO or rel == _YOUTUBE and action in ('search', 'discovery'):
        tools.add('yt-dlp')
    if rel == _MEDIA:
        tools.update(_MEDIA_TOOLS.get(action, ()))
        if 'tesseract' in tools and not rt.tessdata_dir(root, system=system):
            missing.add('tessdata:eng+chi_sim')
        if 'whisper-cli' in tools and not rt.whisper_model(root, system=system):
            missing.add('whisper-model')
        if action not in _MEDIA_TOOLS:
            flags.add('media_mode_required')
    if name in _CLI:
        tools.add(_CLI[name])
    if name in _NODE_BROWSER or name == 'tumblr_public' and action == 'browser':
        tools.update(('node', 'browser'))
        bridge = (Path(rel).with_suffix('.mjs') if name in ('xianyu_recommend', 'zhihu_question_hot_comments')
                  else Path('assets/browser-bridge/pw.mjs'))
        if not (root / bridge).is_file():
            missing.add(bridge.name)
        if not _js_playwright(root):
            missing.add('node:playwright')
    if name in _VENV:
        flags.add('unverified_venv')
        folders = [Path.home() / '.agent-reach/tools/cloakbrowser/venv']
        if name == 'zhihu_question':
            folders.insert(0, root / 'vendor/cloakbrowser-runtime')
        if name == 'sohu_author_feed':
            folders.extend(Path.home() / p / 'tools/cloakbrowser/venv' for p in (
                '.github/agent-reach', '.agents/skills/agent-wholly-reach'))
        explicit = os.getenv('CLOAKBROWSER_PYTHON')
        if not (rt.usable_executable(Path(explicit), system) if explicit else
                any(rt.venv_python(p, system) for p in folders)):
            missing.add('CLOAKBROWSER_PYTHON')
    if name in ('xhs_public', 'xianyu_mcp'):
        xhs = name == 'xhs_public'
        var, folder = ('XHS_PUBLIC_SCRAPER_DIR', 'xhs-public-scraper') if xhs else ('XIANYU_MCP_DIR', 'xianyu-mcp')
        dirs = [Path.home() / '.agent-reach/tools' / folder, Path.cwd() / '_boundary-fix-tools' / folder]
        if os.getenv(var):
            dirs.insert(0, Path(os.environ[var]).expanduser())
        if xhs:
            if not any((d / 'xhs_public.py').is_file() for d in dirs):
                missing.add(var)
            if not any(rt.resolve(n, root, system)[1] for n in ('edge', 'chrome')):
                missing.add('edge|chrome')
            if os.getenv('XHS_PUBLIC_PYTHON') and not rt.usable_executable(Path(os.environ['XHS_PUBLIC_PYTHON']), system):
                missing.add('XHS_PUBLIC_PYTHON')
        else:
            tools.add('node')
            if not any((d / 'src/index.ts').is_file() and (d / 'node_modules/@modelcontextprotocol/sdk').is_dir() for d in dirs):
                missing.add(var)
            if os.getenv('XIANYU_BROWSER_PATH'):
                if not rt.usable_executable(Path(os.environ['XIANYU_BROWSER_PATH']), system):
                    missing.add('XIANYU_BROWSER_PATH')
            else:
                tools.add('browser')
    if name in _PY_BROWSER:
        tools.add('browser')
        if not _module_exists('playwright') and not (root / 'vendor/runtime/scrapling/playwright/__init__.py').is_file():
            missing.add('playwright')
        if name == 'facebook_permalink_comments' and not rt.resolve('browser', root, system)[1]:
            # Python Playwright may provide its own browser. Never launch it to discover that.
            tools.remove('browser')
            flags.add('playwright_browser_unverified')
    if name in ('scrapy', 'markitdown', 'autoscraper', 'crawl4ai'):
        from .native_packages import package_dir
        if not package_dir(root, name, system=system):
            missing.add(name)
        flags.add('unverified_native_package')
    if name in ('mdream', 'crawlee'):
        tools.add('node')
        entries = [root / f'vendor/node/{name}/node_modules/{name}', root / 'node_modules' / name]
        if name == 'mdream':
            entries.append(root / 'vendor/node/mdream/package')
        elif not (root / 'scripts/runtime/research_crawlee_runner.mjs').is_file():
            missing.add('research_crawlee_runner.mjs')
        if not any((p / ('dist/index.mjs' if name == 'mdream' else 'package.json')).is_file() for p in entries):
            missing.add('node:' + name)
    if name in ('instagram_anon_comments', 'kuaishou_amagi_comments'):
        tools.add('node')
        runner = ('scripts/adapters/instagram/instagram_anon_pagination.mjs' if name == 'instagram_anon_comments'
                  else 'assets/kuaishou-amagi-runtime/run.mjs')
        if not (root / runner).is_file():
            missing.add(runner)
    if system[0] == 'termux' and ('browser' in tools or name in _VENV | {'xhs_public', 'xianyu_mcp'}):
        flags.add('platform_module:desktop_browser')
    return tools, missing, flags


def _probe_yt(argv):
    # Pinned executable only. No plugins, URL extraction, update or live provider.
    ident = secrets.token_hex(12)
    data = dict(id=ident, title='local-fixture', url='file:///local-fixture.mp4', ext='mp4',
                extractor='generic', extractor_key='Generic', webpage_url='file:///local-fixture.mp4')
    with tempfile.TemporaryDirectory(prefix='awr-local-') as tmp:
        env = {k: os.environ[k] for k in ('SYSTEMROOT', 'WINDIR') if k in os.environ}
        env.update(dict.fromkeys(('HOME', 'USERPROFILE', 'LOCALAPPDATA', 'APPDATA', 'TEMP', 'TMP', 'TMPDIR', 'PATH'), tmp))
        env.update(PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
        proc = subprocess.run([*argv, '--ignore-config', '--no-plugin-dirs', '--no-cache-dir', '--no-js-runtimes',
                               '--simulate', '--load-info-json', '-', '--print', '%(id)s %(title)s'],
                              input=json.dumps(data).encode(), cwd=tmp, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20, check=False)
        return proc.returncode == 0 and proc.stdout.strip() == (ident + ' local-fixture').encode()


def _cache(binding, *, store=False):
    """Private short-lived per-user receipts; no public/unsigned status files."""
    home = Path(os.environ.get('DRL_STATE_HOME') or rt.runtime_home())
    folder = home / 'adapter-probes-v1'
    if not home.is_absolute() or folder.is_symlink():
        return False
    if store:
        folder.mkdir(parents=True, mode=0o700, exist_ok=True)
    if not folder.is_dir() or folder.resolve() != home.resolve() / folder.name:
        return False
    if os.name != 'nt' and (folder.stat().st_uid != os.getuid() or folder.stat().st_mode & 0o077):
        return False
    key = folder / 'local.key'
    path = folder / (binding + '.json')
    if key.is_symlink() or path.is_symlink():
        return False
    if store and not key.exists():
        with key.open('xb') as out:
            out.write(secrets.token_bytes(32))
    if not key.is_file() or key.stat().st_size != 32 or key.stat().st_nlink != 1:
        return False
    secret = key.read_bytes()
    if store:
        ts = int(time.time())
    else:
        if not path.is_file() or path.stat().st_size > 512:
            return False
        record = json.loads(path.read_bytes())
        if not isinstance(record, dict) or type(record.get('time')) is not int:
            return False
        ts = record['time']
        if not 0 <= time.time() - ts < 3600:
            return False
    mac = hmac.digest(secret, f'yt-json-v1:{binding}:{ts}'.encode(), 'sha256').hex()
    if not store:
        return isinstance(record.get('mac'), str) and record['mac'].isascii() and hmac.compare_digest(record['mac'], mac)
    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as out:
        out.write(json.dumps(dict(time=ts, mac=mac)).encode())
    os.replace(out.name, path)
    return True


def _yt_evidence(root, system, argv, probe):
    asset = rt.asset_name(system)
    if asset not in _YT_ASSETS:
        return None
    path = _file(root, 'assets/runtime-tools/' + asset)
    expected = [str(path)] if system[0] == 'windows' else [sys.executable, '-I', str(path)]
    if argv != expected or not rt.verified(root, path) or _digest(path, _stamp(path)) != _YT_ASSETS[asset]:
        return None
    # This receipt attests only the shared local tool. Adapter source, action,
    # entry point and all local dependencies are checked anew on every lookup.
    registry = _file(root, 'capabilities/registry.json')
    binding = hashlib.sha256(repr((system, socket.gethostname(), sys.platform, sys.version, sys.executable,
                                   _stamp(Path(sys.executable)), argv, _stamp(path), _YT_ASSETS[asset],
                                   str(root), _digest(registry, _stamp(registry)))).encode()).hexdigest()
    try:
        if _cache(binding):
            return 'yt-dlp:cached_local_json:' + binding
    except (OSError, ValueError):
        pass
    if not probe:
        return None
    try:
        # Hash immediately before running; never rely on a cached stat alone to authorize execution.
        if hashlib.sha256(path.read_bytes()).hexdigest() != _YT_ASSETS[asset] or not _probe_yt(argv):
            return None
    except (OSError, subprocess.SubprocessError):
        return None
    try:
        _cache(binding, store=True)
    except (OSError, ValueError):
        pass
    return 'yt-dlp:probed_local_json:' + binding


def _assess(root, rel, action, system, probe, literal=False):
    registry = _file(root, 'capabilities/registry.json')
    cards, modules = _cards(registry, _stamp(registry))
    card = cards.get(rel)
    if not card:
        return _result(UNVERIFIED, 'unregistered_script')
    path = _file(root, rel)
    scan = _scan(path.read_bytes().replace(b'\r\n', b'\n'), rel, action)
    aliases = _aliases().get(path.name, set())
    # Planner/catalog needs ('metadata', 'captions', ...) are semantic labels;
    # route action tags are prose keywords, not necessarily CLI arguments.
    # Execution passes literal=True with the token actually given to argparse.
    actions = set(scan.choices) if literal else (set(card['needs']) | aliases | scan.choices)
    name = path.stem.removeprefix('research_')
    if not literal:
        if rel == _MEDIA:
            actions.update(_MEDIA_TOOLS)
        if rel.endswith('/research_tumblr_public.py'):
            actions.add('browser')
        if name == 'tiktok_cli_meta':
            actions.update(('video', 'metadata'))
        if name == 'zhihu_question':
            actions.update(('question', 'answers', 'read'))
    if literal and not action and scan.action_required:
        return _result(UNVERIFIED, 'missing_cli_action')
    if (action and action not in actions) or (not actions and card.get('role') != 'candidate'):
        return _result(UNVERIFIED, 'unknown_cli_action' if literal else 'unknown_action')
    if name == 'xueqiu' and action in ('hot_posts', 'hot_stocks'):
        return _result(UNVERIFIED, 'legacy_mode_not_covered')
    if rel == _YOUTUBE and action not in ('', 'read', 'metadata', 'search', 'discovery', 'subtitle', 'captions'):
        return _result(UNVERIFIED, 'unknown_action')
    tools, missing, flags = _extras(root, rel, action, system)
    seen, absent, unresolved = _closure(root, rel, action, cards, modules)
    missing.update(absent)
    flags.update(unresolved)
    fingerprint = hashlib.sha256(repr((system, sys.version, rel, action, sorted(seen.items()))).encode()).hexdigest()
    evidence = ['host:' + '/'.join(system), 'local_contract:' + fingerprint]
    if any(flag.startswith('platform_module:') for flag in flags):
        return _result(UNSUPPORTED_PLATFORM, 'host_lacks_required_runtime', missing, evidence + sorted(flags))
    yt = None
    for tool in sorted(tools):
        source, argv = rt.resolve(tool, root, system)
        if source == 'restricted':
            return _result(UNSUPPORTED_PLATFORM, 'restricted_tool:' + tool, [tool], evidence)
        if not argv:
            missing.add(tool)
        elif tool == 'yt-dlp':
            yt = argv
        else:
            flags.add('unverified_tool:' + tool)
            evidence.append('discovered:' + tool + ':' + source)
    if missing:
        if missing == {'yt-dlp'} and (asset := rt.asset_name(system)) and asset in _YT_ASSETS:
            try:
                if rt.expected_hash(root, asset) == _YT_ASSETS[asset] and (root / 'setup_runtime.py').is_file():
                    return _result(INSTALLABLE, 'pinned_yt_dlp_available_for_explicit_setup', missing, evidence)
            except (OSError, ValueError):
                pass
        return _result(MISSING_DEPENDENCY, 'required_local_dependency_missing', missing, evidence)
    if system[1] in ('', 'unknown') or not sys.executable or not Path(sys.executable).is_file():
        flags.add('unknown_host_or_interpreter')
    if flags:
        return _result(UNVERIFIED, sorted(flags)[0], evidence=evidence + sorted(flags))
    if yt:
        receipt = _yt_evidence(root, system, yt, probe)
        if not receipt:
            return _result(UNVERIFIED, 'yt_dlp_not_probed_or_untrusted', evidence=evidence)
        return _result(READY, 'local_entry_and_offline_tool_verified', evidence=evidence + [receipt])
    return _result(READY, 'local_stdlib_entry_verified', evidence=evidence + ['static_only:not_live_tested'])


def assess(root, relative_path, action=None, *, probe=False, literal=False):
    """Assess one CLI action. A malformed contract fails closed, never revealing user paths.

    literal=True is for execution gates: the action must be a declared argparse
    choice/subcommand (semantic catalog labels and route prose are not enough).
    """
    try:
        root = Path(root).resolve()
        rel = str(relative_path).replace('\\', '/')
        if not rel.startswith('scripts/') or not rel.endswith('.py'):
            return _result(UNVERIFIED, 'invalid_adapter_path')
        system = rt.host()
        if rt.restricted(system):
            return _result(UNSUPPORTED_PLATFORM, 'restricted_cli_host')
        if not _file(root, rel).is_file():
            return _result(MISSING_DEPENDENCY, 'missing_script', [rel])
        return _assess(root, rel, str(action or '').strip().lower(), system, probe is True, literal is True)
    except (OSError, ValueError, SyntaxError, KeyError, TypeError, AttributeError, RuntimeError, ImportError, OverflowError):
        return _result(UNVERIFIED, 'cannot_validate_local_contract')

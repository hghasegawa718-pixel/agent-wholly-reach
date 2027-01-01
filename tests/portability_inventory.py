"""Offline portability inventory. Parse sources; never import or launch an adapter.

Run from a skill checkout with python -B tests/portability_inventory.py --write
(or --check). Git is the only child process. No host probing, pip or network.
"""
from __future__ import annotations

import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import subprocess
import sys
import warnings

ROOT = Path(__file__).resolve().parents[1]
REPORT = 'docs/portability-inventory.json'
REGISTRY = 'capabilities/registry.json'
TYPES = {ext: kind for kind, exts in {
    'python': 'py pyw', 'javascript': 'js cjs mjs ts mts cts jsx tsx',
    'shell': 'sh bash zsh fish ksh', 'powershell': 'ps1 psm1 psd1', 'batch': 'cmd bat',
    'binary': 'exe dll dylib so pyd wasm pyc pyo bin jar', 'archive': 'whl pyz',
    'html': 'htm html', 'other': 'rb pl lua php vbs applescript swift go rs',
}.items() for ext in exts.split()}
INTERPRETERS = {'python': 'python', 'javascript': 'node', 'shell': 'sh',
                'powershell': 'powershell', 'batch': 'cmd'}
TOOLS = re.compile(r'(?<![\w.-])(yt-dlp|ffmpeg|ffprobe|whisper-cli|whisper|tesseract|'
                   r'msedge|edge|google-chrome(?:-stable)?|chrome|chromium(?:-browser)?|firefox|'
                   r'python(?:3(?:\.\d+)?)?|node(?:js)?|npm|npx|powershell|pwsh|bash|curl|'
                   r'playwright|puppeteer|selenium|chromedriver|osascript|xdg-open|git|pip3?|uv)'
                   r'(?:\.exe)?(?![\w.-])', re.I)
BROWSER = re.compile(r'chrome|chromium|browser|playwright|puppeteer|selenium|edge$|firefox|\bcdp\b', re.I)
OS = re.compile(r'\b(?:os\.name|sys\.platform|platform\.(?:system|machine)|process\.platform|'
                r'os\.platform|IsWindows|IsMacOS|IsLinux|OSTYPE|uname|Windows|win32|darwin|linux|'
                r'macOS|termux|android|ios|posix|nt)\b', re.I)
VENV = re.compile(r'(?i)(?:\b(?:venv|virtualenv|virtual_env|venv_python)\b|(?:scripts|bin)[\\/]+python)')
REF = re.compile(r'^[.\w@/+\\-]+\.(?:pyw?|[cm]?js|ts|sh|ps1|cmd|bat|exe|pyz)$', re.I)
RUN = re.compile(r'(?:subprocess\.(?:run|call|check_call|check_output|Popen|getoutput|getstatusoutput)|'
                 r'asyncio\.create_subprocess_(?:exec|shell)|os\.(?:system|popen|startfile|exec\w+|spawn\w+))$')
SAFE_NAME = re.compile(r'^[\w@.+-]{1,90}$')


def files(root):
    def git(*args):
        data = subprocess.check_output(['git', 'ls-files', '-z', *args], cwd=root,
                                       env={**os.environ, 'GIT_NO_LAZY_FETCH': '1'})
        return data.decode('utf-8').split('\0')[:-1]

    indexed = {}
    for record in git('--stage'):
        header, path = record.split('\t', 1)
        mode, _, stage = header.split()
        if stage != '0':
            raise ValueError(f'unmerged: {path}')
        indexed[path] = mode
    # Include new source files before staging, but never treat ignored files as inputs.
    extra = {p: 'new' for p in git('--others', '--exclude-standard')
             if TYPES.get(p.rpartition('.')[2].lower()) in INTERPRETERS
             and (p.startswith(('scripts/', 'agent_wholly_reach/', 'tests/', 'capabilities/')) or '/' not in p)
             and not {'node_modules', '.venv', '__pycache__'}.intersection(p.split('/'))
             and not (root / p).is_symlink()}
    return {**extra, **indexed}


def classify(root, path, mode):
    name = PurePosixPath(path)
    kind = TYPES.get(name.suffix.lower().lstrip('.'))
    if path.startswith('.github/workflows/') or path in ('pyproject.toml', 'plugin.json', 'mcp.json'):
        return 'launcher-config'
    if kind:
        return kind
    if mode in ('120000', '160000'):
        return 'link'
    if (root / path).is_symlink():
        return 'link'
    if not name.suffix or mode == '100755':
        try:
            with (root / path).open('rb') as fp:
                first = fp.read(128)
        except OSError:
            return 'missing'
        if first.startswith(b'#!'):
            return shebang(first.decode('utf-8', 'replace').splitlines()[0])[0]
        if first.startswith((b'MZ', b'\x7fELF', b'\xcf\xfa\xed\xfe')):
            return 'binary'
        if mode == '100755':
            return 'other'
    return None


def shebang(line):
    match = re.search(r'\b(python[\d.]*|node(?:js)?|(?:ba|z|k|fi)?sh|pwsh)\b', line)
    if not match:
        return 'other', '?'
    name = match[1]
    return ('python' if name.startswith('python') else 'javascript' if name.startswith('node')
            else 'powershell' if name == 'pwsh' else 'shell'), name


def dotted(node):
    if isinstance(node, ast.Attribute):
        return dotted(node.value) + '.' + node.attr
    return node.id if isinstance(node, ast.Name) else ''


class Scan:
    """Evidence rows are local to one file. Local edges retain their origin line."""
    def __init__(self, path, paths, by_name):
        self.path = path
        self.paths = paths
        self.by_name = by_name
        self.rows = set()
        self.edges = set()
        self.context = []

    def add(self, line, kind, value, strength='uncertain'):
        if strength == 'required' and self.context:
            strength = 'optional' if 'optional-import' in self.context and kind == 'import' else 'uncertain'
        self.rows.add((line, kind, value, strength, '/'.join(dict.fromkeys(self.context))))

    def link(self, line, target, origin, strength='uncertain'):
        if target not in self.paths:
            self.add(line, 'registry-unresolved' if origin == 'registry' else 'unresolved-local', target)
        elif target != self.path:
            self.edges.add(target)
            self.add(line, 'local:' + origin, target, strength)

    def reference(self, line, raw):
        raw = raw.replace('\\', '/')
        if not REF.fullmatch(raw):
            return
        sibling = posixpath.normpath(posixpath.join(posixpath.dirname(self.path), raw))
        targets = self.by_name.get(posixpath.basename(raw), ())
        if raw in self.paths or sibling in self.paths:
            self.link(line, raw if raw in self.paths else sibling, 'literal')
        elif len(targets) == 1:
            self.link(line, targets[0], 'basename')
        elif len(targets) > 1:
            self.add(line, 'ambiguous-local', posixpath.basename(raw))
        elif raw.startswith(('./', '../', 'scripts/', 'agent_wholly_reach/')):
            self.add(line, 'unresolved-local', posixpath.basename(raw))

    def hints(self, line, text):
        if VENV.search(text):
            self.add(line, 'venv', 'layout')
        if re.search(r'(?i)\.exe\b|\b[A-Za-z]:[\\/]|ProgramFiles|LOCALAPPDATA|APPDATA', text):
            self.add(line, 'path-hint', 'windows')
        if re.search(r'/(?:usr|opt|Applications|data/data/com.termux)/', text):
            self.add(line, 'path-hint', 'unix')
        for token in TOOLS.findall(text):
            self.add(line, 'browser' if BROWSER.search(token) else 'tool-hint', token.lower())

    def command(self, line, raw, kind='cli', strength='required'):
        name = posixpath.basename((raw or '').strip().replace('\\', '/').split(' ', 1)[0])
        if not SAFE_NAME.fullmatch(name) or name.startswith('-'):
            self.add(line, 'dynamic', kind)
            return
        self.add(line, kind, name, strength)
        if BROWSER.search(name):
            self.add(line, 'browser', name, strength)
        self.reference(line, name)

    def non_python(self, text, kind):
        for line, raw in enumerate(text.splitlines(), 1):
            s = raw.strip()
            if not s or s.startswith(('#', '//', '<!--')):
                continue
            self.context = ['lexical']
            if OS.search(s):
                self.add(line, 'platform', ','.join(sorted(set(OS.findall(s)))))
            if re.search(r'\|\||\?\?|\b(?:else|elif|catch|fallback|try|elseif|command -v|Get-Command)\b', s, re.I):
                self.context.append('fallback-candidate')
                self.add(line, 'fallback', 'lexical')
            self.hints(line, s)
            for ref in re.findall(r'[\w./@+-]+\.(?:py|[cm]?js|ps1|sh|exe)\b', s):
                self.reference(line, ref)
            if kind in ('javascript', 'html'):
                for mod in re.findall(r'''(?:\bfrom\s+|\b(?:require|import)\s*\(?\s*)['"]([@\w./:-]+)['"]''', s):
                    self.add(line, 'js-import', mod)
                    if mod.startswith('.'):
                        path = posixpath.normpath(posixpath.join(posixpath.dirname(self.path), mod))
                        self.link(line, next((path + e for e in ('', '.js', '.mjs', '.cjs', '/index.js')
                                              if path + e in self.paths), path), 'js')
                for token in re.findall(r'''\b(?:spawn|execFile|exec)(?:Sync)?\s*\(\s*([^,\)]+)''', s):
                    self.command(line, token.strip('"\'`') if token.startswith(('"', "'", '`')) else None)
                if re.search(r'\.(?:launch|launchPersistentContext|connectOverCDP)\s*\(', s):
                    self.add(line, 'browser', 'launch-or-connect')
            else:
                if kind == 'launcher-config':
                    for module in re.findall(r'''=\s*['"]([\w.]+):\w+['"]''', s):
                        self.link(line, module.replace('.', '/') + '.py', 'console-script')
                    if 'run:' not in s and 'command' not in s:
                        continue
                for token in re.findall(r'''(?:^|[;&|]|\$\(|\b(?:exec|command -v|Get-Command|Start-Process|run:)\s+)\s*['"]?([\w.$/\\:-]+)''', s, re.I):
                    if token.lower() not in ('if', 'then', 'else', 'fi', 'set', 'exit', 'for', 'do', 'done', 'echo', 'param'):
                        self.command(line, token, 'command-candidate')
        self.context = []


class PythonScan(ast.NodeVisitor):
    def __init__(self, scan):
        self.s = scan
        self.alias = {}
        self.bindings = {}

    def inside(self, nodes, label):
        self.s.context.append(label)
        for node in nodes:
            self.visit(node)
        self.s.context.pop()

    def visit_FunctionDef(self, node):
        names, bindings = self.alias.copy(), self.bindings.copy()
        self.inside(ast.iter_child_nodes(node), 'function')
        self.alias, self.bindings = names, bindings

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_If(self, node):
        line = node.lineno
        values = [dotted(n) if isinstance(n, (ast.Name, ast.Attribute)) else str(n.value)
                  for n in ast.walk(node.test) if isinstance(n, (ast.Name, ast.Attribute, ast.Constant))]
        markers = sorted({m for v in values for m in OS.findall(v)})
        branch = 'branch'
        if markers:
            self.s.add(line, 'platform', ','.join(markers))
            branch = 'platform'
        if '__main__' in values:
            self.s.add(line, 'entry', '__main__')
            branch = 'main'
        self.visit(node.test)
        expr = isinstance(node, ast.IfExp)
        self.inside([node.body] if expr else node.body, f'{branch}@{line}')
        if node.orelse:
            self.inside([node.orelse] if expr else node.orelse, f'else@{line}')
            if markers:
                self.s.add(line, 'fallback', 'alternate-platform-branch')

    visit_IfExp = visit_If

    def visit_Try(self, node):
        optional = any(isinstance(h.type, ast.Name) and h.type.id in ('ImportError', 'ModuleNotFoundError')
                       and not any(isinstance(n, ast.Raise) for n in ast.walk(h)) for h in node.handlers)
        self.inside(node.body, 'optional-import' if optional else 'try')
        for handler in node.handlers:
            self.s.add(handler.lineno, 'fallback', 'exception-handler')
            self.inside(handler.body, 'except')
        self.inside(node.orelse, 'try-else')
        self.inside(node.finalbody, 'finally')

    def visit_BoolOp(self, node):
        self.visit(node.values[0])
        self.inside(node.values[1:], 'or-fallback' if isinstance(node.op, ast.Or) else 'short-circuit')

    def visit_Assign(self, node):
        for target in node.targets:
            if isinstance(target, ast.Name):
                self.bindings[target.id] = self.literal(node.value)
        self.generic_visit(node)

    def literal(self, node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.Name):
            return self.bindings.get(node.id)
        if dotted(node) == 'sys.executable':
            return 'python'
        if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
            return self.literal(node.elts[0])
        if isinstance(node, ast.Starred):
            return self.literal(node.value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            return self.literal(node.right)
        if isinstance(node, ast.Call) and node.args and dotted(node.func) in ('Path', 'str', 'os.fspath'):
            return self.literal(node.args[0])
        return None

    def module(self, line, name, level=0, child=False):
        relative = name.replace('.', '/')
        parent = posixpath.dirname(self.s.path)
        if level:
            for _ in range(level - 1):
                parent = posixpath.dirname(parent)
        bases = [posixpath.join(parent, relative).rstrip('/')] if level else [relative, posixpath.join(parent, relative)]
        for base in bases:
            for path in (base + '.py', base + '/__init__.py'):
                if path in self.s.paths:
                    self.s.link(line, path, 'import', 'required')
                    return
        if child:
            return
        candidates = self.s.by_name.get(relative + '.py', ())
        if len(candidates) == 1 and not level and candidates[0].startswith(('scripts/', 'agent_wholly_reach/')):
            self.s.link(line, candidates[0], 'import-basename')
        elif level or relative.startswith(('scripts/', 'agent_wholly_reach/')):
            self.s.add(line, 'unresolved-local', '.' * level + name)
        else:
            self.s.add(line, 'import', name, 'required')
            if BROWSER.search(name):
                self.s.add(line, 'browser', name)
            if name.split('.')[0] in ('winreg', 'msvcrt', 'win32api', 'fcntl', 'pwd', 'grp', 'resource', 'termios', 'pty'):
                self.s.add(line, 'os-module', name, 'required')

    def visit_Import(self, node):
        for alias in node.names:
            if alias.asname:
                self.alias[alias.asname] = alias.name
            self.module(node.lineno, alias.name)

    def visit_ImportFrom(self, node):
        if node.module:
            self.module(node.lineno, node.module, node.level)
        for alias in node.names:
            name = ((node.module + '.') if node.module else '') + alias.name
            self.alias[alias.asname or alias.name] = name
            self.module(node.lineno, name, node.level, bool(node.module))

    def visit_Constant(self, node):
        if isinstance(node.value, str) and len(node.value) <= 300 and '\n' not in node.value:
            self.s.reference(node.lineno, node.value)
            self.s.hints(node.lineno, node.value)

    def visit_Call(self, node):
        head, dot, rest = dotted(node.func).partition('.')
        fn = self.alias.get(head, head) + dot + rest
        line = node.lineno
        arg = node.args[0] if node.args else next((k.value for k in node.keywords if k.arg in ('args', 'name', 'cmd')), None)
        value = self.literal(arg)
        if RUN.fullmatch(fn):
            first = arg.elts[0] if isinstance(arg, (ast.List, ast.Tuple)) and arg.elts else arg
            self.s.command(line, value, strength='required' if isinstance(first, ast.Constant) else 'uncertain')
            if isinstance(arg, (ast.List, ast.Tuple)):
                for flag, item in zip(arg.elts, arg.elts[1:]):
                    if self.literal(flag) == '-m' and value and value.startswith('python'):
                        module = self.literal(item)
                        if module and re.fullmatch(r'[\w.]+', module):
                            self.module(line, module)
                        else:
                            self.s.add(line, 'dynamic', 'python-module')
            if any(k.arg == 'shell' and isinstance(k.value, ast.Constant) and k.value.value for k in node.keywords):
                self.s.add(line, 'shell', 'shell=True')
        elif fn == 'shutil.which' or fn.endswith(('.portable_runtime.resolve', 'rt.resolve')) or fn in ('portable_runtime.resolve', 'resolve_tool'):
            self.s.command(line, value, 'lookup', 'uncertain')
        elif fn.endswith('venv_python') or fn.startswith('venv.'):
            self.s.add(line, 'venv', 'resolver')
        elif fn in ('__import__', 'importlib.import_module', 'runpy.run_module'):
            if value and re.fullmatch(r'[\w.]+', value):
                self.module(line, value)
            else:
                self.s.add(line, 'dynamic', 'module')
        elif fn in ('runpy.run_path', 'importlib.util.spec_from_file_location'):
            self.s.add(line, 'dynamic', 'script-loader')
        elif fn.endswith(('.launch', '.launch_persistent_context', '.connect_over_cdp')) or fn.startswith('webbrowser.'):
            self.s.add(line, 'browser', 'launch-or-connect')
        elif fn in ('platform.system', 'platform.machine'):
            self.s.add(line, 'platform', fn)
        self.generic_visit(node)


def inspect_file(root, path, mode, kind, scan):
    if mode in ('160000', '120000') or (root / path).is_symlink():
        scan.add(1, 'opaque', 'link')
        return
    if kind in ('archive', 'binary', 'link', 'other', 'missing'):
        scan.add(1, 'opaque', kind)
        name = posixpath.basename(path)
        if name.lower().endswith('.whl'):
            scan.add(1, 'wheel-platform-tag', name[:-4].rsplit('-', 1)[-1])
        if name.lower().endswith(('.exe', '.dll', '.pyd')):
            scan.add(1, 'path-hint', 'windows')
        return
    try:
        text = (root / path).read_text(encoding='utf-8-sig')
        if kind in INTERPRETERS:
            runtime = shebang(text.split('\n', 1)[0])[1] if text.startswith('#!') else INTERPRETERS[kind]
            scan.add(1, 'interpreter', runtime, 'required' if kind == 'python' or text.startswith('#!') else 'uncertain')
        if kind == 'python':
            with warnings.catch_warnings():
                warnings.simplefilter('ignore', SyntaxWarning)
                tree = ast.parse(text, filename=path)
            PythonScan(scan).visit(tree)
        else:
            scan.non_python(text, kind)
        return hashlib.sha256(text.encode('utf-8')).hexdigest()
    except (SyntaxError, UnicodeError, OSError, RecursionError) as exc:
        scan.add(getattr(exc, 'lineno', None) or 1, 'parse-gap', type(exc).__name__)


def registry(root):
    text = (root / REGISTRY).read_text(encoding='utf-8-sig')
    data = json.loads(text)
    cards = data['cards']
    positions = []
    cursor = 0
    for card in cards:
        path = card['path']
        found = re.search(r'"path"\s*:\s*' + re.escape(json.dumps(path, ensure_ascii=False)), text[cursor:])
        if not found:
            raise ValueError('cannot locate registry card: ' + path)
        cursor += found.end()
        positions.append(text.count('\n', 0, cursor) + 1)
    return data.get('skill'), list(zip(cards, positions))


def indirect(path, scans):
    # Traverse once per root, including cycles, but never clone the evidence.
    direct = scans[path].edges
    seen = {path, *direct}
    todo = sorted(direct)
    result = []
    for source in todo:
        for target in sorted(scans[source].edges - seen):
            seen.add(target)
            todo.append(target)
            result.append(target)
    return sorted(result)


def inventory(root):
    skill, cards = registry(root)
    repo = files(root)
    kinds = {p: k for p, mode in sorted(repo.items()) if (k := classify(root, p, mode))}
    by_name = defaultdict(list)
    for path in kinds:
        by_name[posixpath.basename(path)].append(path)
    scans = {p: Scan(p, kinds, by_name) for p in kinds}
    index = []
    for card, line in cards:
        path = card['path']
        deps = card.get('dependencies') or {}
        index.append({'path': path, 'line': line, 'role': card['role'], 'covered': path in kinds,
                      'requires': card.get('requires', []), 'dependencies': deps})
        if path in scans:
            scan = scans[path]
            for target in deps.get('local_scripts', []):
                scan.link(line, target, 'registry', 'required')
            for item in deps.get('optional', []):
                scan.add(line, 'registry-optional', item, 'optional')
    entries = {}
    for path, scan in scans.items():
        digest = inspect_file(root, path, repo[path], kinds[path], scan)
        entries[path] = {'kind': kinds[path], 'tracked': repo[path] != 'new', 'source_sha256': digest,
                         'evidence': sorted(scan.rows), 'direct': sorted(scan.edges)}
    for path, row in entries.items():
        row['indirect'] = indirect(path, scans)
    gaps = Counter(kind for scan in scans.values() for _, kind, _, strength, _ in scan.rows if strength == 'uncertain')
    covered = sum(c['covered'] for c in index)
    return {
        'schema': 1, 'skill': skill, 'status': 'UNVERIFIED', 'method': 'static-only',
        'scope': 'Git index: source extensions, launch configs, archives, binaries, executable modes and extensionless shebangs; plus nonignored new source outside assets/vendor. Includes tests and support files.',
        'evidence_columns': ['line', 'kind', 'name', 'strength', 'context'],
        'interpretation': [
            'Line is 1-based in the entry path; registry evidence uses the card path line in ' + REGISTRY + '. File-level classifications use line 1.',
            'Required is a direct unconditional syntactic requirement or local registry declaration. Optional is declared or ImportError-guarded. All other hints need review.',
            'Indirect lists possible local dependencies at distance >=2 excluding direct entries. Follow direct evidence for line-by-line provenance. Do not promote transitive hints to required.',
            'Imports include standard library names. Lexical JS, shell, PowerShell, config and literal hints can overmatch. Branches, dynamic dispatch, fallback usability and native ABI are not proven.',
            'No execution, package inspection or OS compatibility verdict. A Windows hint alone is not a blocker. Digests cover UTF-8 source normalized to LF, not opaque assets.'
        ],
        'coverage': {'tracked_entry_denominator': sum(repo[p] != 'new' for p in kinds),
                     'new_entries': sum(repo[p] == 'new' for p in kinds), 'entries': len(entries),
                     'kinds': dict(sorted(Counter(kinds.values()).items())), 'registry_denominator': len(index),
                     'registry_covered': covered, 'registry_uncovered': len(index) - covered},
        'uncertain_by_kind': dict(sorted(gaps.items())), 'registry': index, 'entries': entries,
    }


def render(report):
    # One entry/card per line keeps generated diffs scoped to affected files.
    def dump(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    header = {k: v for k, v in report.items() if k not in ('registry', 'entries')}
    cards = ',\n'.join('  ' + dump(c) for c in report['registry'])
    rows = ',\n'.join('  ' + dump(p) + ':' + dump(v) for p, v in report['entries'].items())
    return json.dumps(header, ensure_ascii=False, indent=2)[:-2] + ',\n "registry":[\n' + cards + '\n ],\n "entries":{\n' + rows + '\n }\n}\n'


def main(argv=None, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--write', action='store_true')
    group.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    result = inventory(root)
    expected = render(result)
    target = root / REPORT
    print(json.dumps(result['coverage'], sort_keys=True))
    if args.write:
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(expected.encode('utf-8'))
    elif not target.is_file() or target.read_text(encoding='utf-8') != expected:
        print('Static inventory absent or stale; regenerate with --write.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Anonymous Agent Reach web search without recording CLI health state."""
import sys as _sys
from pathlib import Path as _Path
_ROOT = _Path(__file__).resolve().parent
while _ROOT.name != "scripts" and _ROOT.parent != _ROOT:
    _ROOT = _ROOT.parent
_SKILL_ROOT = _ROOT.parent
for _p in [_ROOT] + [q for q in _ROOT.rglob("*") if q.is_dir()]:
    _s = str(_p)
    if _s not in _sys.path:
        _sys.path.insert(0, _s)
import _paths



import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener, install_opener


def interpreter_path():
    from research_agent_reach_setup import runtime_python

    python = runtime_python()
    if python.is_file():
        return python
    uv = shutil.which('uv')
    if not uv:
        return None
    try:
        tool_dir = subprocess.run([uv, 'tool', 'dir'], capture_output=True, text=True,
                                  encoding='utf-8', errors='replace', timeout=8, check=True)
    except (OSError, subprocess.SubprocessError):
        return None
    relative = 'Scripts/python.exe' if os.name == 'nt' else 'bin/python'
    candidate = Path(tool_dir.stdout.strip()) / 'agent-reach' / relative
    return candidate if candidate.is_file() else None


def search_provider(query, timeout, proxy):
    try:
        from agent_reach.channels.web import WebChannel
        from agent_reach.runtime.result import ReachError
    except ImportError:
        return {'error': 'agent_reach_import_failed', 'failure_layer': 'local_tool'}

    if proxy:
        install_opener(build_opener(ProxyHandler({'http': proxy, 'https': proxy})))
    try:
        # The public backend has no dependency on the CLI's health-history write.
        return {'items': WebChannel()._exa_search(query=query, limit=10, timeout=timeout)}
    except ReachError as exc:
        return {'error': exc.code, 'failure_layer': 'index_provider'}
    except HTTPError as exc:
        error = 'RATE_LIMITED' if exc.code == 429 else f'http_{exc.code}'
        return {'error': error, 'failure_layer': 'index_provider'}
    except (URLError, TimeoutError, OSError):
        return {'error': 'connection_error', 'failure_layer': 'transport'}
    except (ValueError, IndexError):
        return {'error': 'invalid_index_response', 'failure_layer': 'index_provider'}


def search_index(domain, allowed_domains, query, timeout, proxy=None):
    base = {'route': 'agent-reach-public-web-index', 'provider': 'exa', 'items': []}
    interpreter = interpreter_path()
    if interpreter is None:
        return {**base, 'status': 'blocked', 'error': 'agent_reach_runtime_missing', 'failure_layer': 'local_tool'}
    cmd = [str(interpreter), '-B', __file__, f'site:{domain} {query}', str(timeout), proxy or '']
    try:
        response = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                                  errors='replace', timeout=timeout + 8, check=True)
        data = json.loads(response.stdout)
    except subprocess.TimeoutExpired:
        return {**base, 'status': 'blocked', 'error': 'timeout', 'failure_layer': 'transport'}
    except (OSError, ValueError, subprocess.CalledProcessError):
        return {**base, 'status': 'blocked', 'error': 'index_worker_failed', 'failure_layer': 'local_tool'}
    if 'error' in data:
        return {**base, 'status': 'blocked', **data}

    items = []
    for item in data.get('items', []):
        try:
            host = (urlsplit(item.get('url') or '').hostname or '').lower()
        except ValueError:
            continue
        if any(host == site or host.endswith('.' + site) for site in allowed_domains):
            items.append({'title': item.get('title') or '', 'url': item['url'],
                          'author': item.get('author'), 'published_at': item.get('published_at'),
                          'text': (item.get('text') or '')[:2000], 'relevance': 'unknown'})
    return {**base, 'status': 'public_index_results' if items else 'no_results', 'items': items,
            'domain': domain, 'out_of_scope_count': len(data.get('items', [])) - len(items),
            'sample_bias': 'public index ranking; not a complete source scan'}


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] in ('-h', '--help'):
        print('usage: research_public_index.py QUERY TIMEOUT PROXY')
        raise SystemExit(0)
    if len(sys.argv) < 4:
        print('usage: research_public_index.py QUERY TIMEOUT PROXY', file=sys.stderr)
        raise SystemExit(2)
    query, timeout, proxy = sys.argv[1:]
    print(json.dumps(search_provider(query, int(timeout), proxy), ensure_ascii=True))

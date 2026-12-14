"""Durable research dispatcher. Local readers execute; other tools use begin/finish.

No model/API credentials, background process, web fetch or arbitrary code execution.
Claims/evidence meaning and review attestations remain the researcher's responsibility.
"""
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


import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
import uuid

import research_community as community
import research_frontier as frontier


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


WRITER_PROVIDERS = ('qwen', 'gemini', 'openrouter', 'groq')
REVIEWER_TYPES = ('external_model', 'user_review', 'session_self_declared', 'legacy_unspecified')
ACTION_SCHEMAS = {
    'read_text': {
        'capability': 'local_read',
        'payload': {'path': 'absolute path under --source-root', 'start': 0, 'chars': 6000},
    },
    'search_text': {
        'capability': 'local_read',
        'payload': {'path': 'absolute file or directory', 'needle': 'literal text',
                    'context': 240, 'max_matches': 6},
    },
    'web_run': {
        'capability': 'web',
        'payload': {'search_query': [{'q': 'query text', 'domains': ['example.com'],
                                     'recency': 'optional'}], 'open': [],
                    'response_length': 'short'},
    },
    'community_search': {
        'capability': 'web',
        'payload': {'search_query': [{'q': 'query text',
                                     'domains': ['xiaohongshu.com', 'bilibili.com']}]},
    },
    'video_download': {
        'capability': 'web',
        'payload': {
            'url': (
                'public Bilibili, YouTube, TikTok or Douyin video URL'
            ),
            'search_query': 'optional query when no direct URL is known',
            'platform': 'bilibili or youtube when search_query is used',
            'output_dir': 'task-local artifact directory',
            'mode': 'auto|video|audio|metadata|comments',
            'quality': '360|480|720|1080|best',
            'max_filesize': '500M',
            'section_start': 'optional timestamp',
            'section_end': 'optional timestamp',
            'comment_limit': 'optional 1..1000 YouTube comments',
            'proxy': 'optional credential-free HTTP(S)/SOCKS proxy URL',
        },
        'result': 'Execute scripts/research_video_ytdlp.py, then finish with ytdlp-result.json',
    },
    'agent_reach': {
        'capability': 'web',
        'payload': {
            'platform': 'web|twitter|reddit|xiaohongshu|instagram|facebook',
            'action': 'platform-declared read action',
            'input': 'query, username, post/note target or subreddit',
            'output_dir': 'task-local artifact directory',
            'limit': 'optional 1..100 result bound',
            'backend': 'optional opencli|public-web|exa|jina',
            'timeout': 'optional 1..600 seconds',
        },
        'result': (
            'Require explicit top-level community_platforms, execute '
            'scripts/research_agent_reach.py, then finish with '
            'agent-reach-result.json'
        ),
    },
    'public_browser': {
        'capability': 'web',
        'payload': {
            'platform': 'douyin|tiktok|tieba|weibo|tumblr|facebook',
            'url': 'public post, thread, note or video URL',
            'output_dir': 'task-local artifact directory',
            'wait_ms': 'optional 0..60000 milliseconds',
            'scrolls': 'optional 0..30 visible-page scrolls',
            'text_limit': 'optional 1000..500000 characters',
            'timeout': 'optional 5000..180000 milliseconds',
        },
        'result': (
            'Require matching top-level community_platforms, execute '
            'scripts/research_public_browser.py, then finish with '
            'public-browser-result.json'
        ),
    },
    'tieba_aiotieba': {
        'capability': 'web',
        'payload': {
            'action': 'search|thread',
            'input': 'search terms or a numeric thread tid',
            'output_dir': 'task-local artifact directory',
            'forum': 'optional forum name for a forum-scoped search',
            'page': 'optional page 1..1000',
            'limit': 'optional 1..50 for search or 1..30 for thread',
            'comment_limit': 'optional 0..50 embedded comments per floor',
        },
        'result': (
            'Require matching top-level community_platforms containing tieba, '
            'execute scripts/research_tieba_aiotieba.py, then finish with '
            'tieba-aiotieba-result.json'
        ),
    },
    'bilibili_comments': {
        'capability': 'web',
        'payload': {
            'input': 'BV id, av id or canonical Bilibili video URL',
            'output_dir': 'task-local artifact directory',
            'pages': 'optional 1..10 public reply pages',
            'limit': 'optional 1..49 root replies per page',
            'sort': 'optional hot|new',
            'timeout': 'optional 5..120 seconds per HTTP request',
        },
        'result': (
            'Require matching top-level community_platforms containing bilibili, '
            'execute scripts/research_bilibili_comments.py, then finish with '
            'bilibili-comments-result.json'
        ),
    },
    'weibo_hot_search': {
        'capability': 'web',
        'payload': {
            'output_dir': 'task-local artifact directory',
            'limit': 'optional 1..100 hot-search rows',
            'timeout': 'optional 5..120 seconds',
        },
        'result': (
            'Require matching top-level community_platforms containing weibo, '
            'execute scripts/research_weibo_public.py, then finish with '
            'weibo-public-result.json'
        ),
    },
    'public_index': {
        'capability': 'web',
        'payload': {
            'platform': 'x|xiaohongshu|instagram|tiktok|douyin|reddit',
            'query': 'topic, account or phrase to find on the public web index',
            'output_dir': 'task-local artifact directory',
            'limit': 'optional 1..10 candidates',
            'read_index': 'optional zero-based candidate to read separately',
        },
        'result': (
            'Require matching top-level community_platforms, execute '
            'scripts/research_public_index.py, then finish with '
            'public-index-result.json'
        ),
    },
    'public_metadata': {
        'capability': 'web',
        'payload': {
            'platform': 'x|reddit|youtube|tiktok',
            'url': 'known canonical public post or video URL',
            'output_dir': 'task-local artifact directory',
            'timeout': 'optional 5..120 seconds',
        },
        'result': (
            'Require matching top-level community_platforms, execute '
            'scripts/research_public_metadata.py, then finish with '
            'public-metadata-result.json'
        ),
    },
}


def action_schema(kind):
    """Return a small executable template, never a guessed provider API."""
    return ACTION_SCHEMAS.get(kind)


def writer_preflight_value(provider='qwen', route_config=None):
    """Check local writer configuration without network or credential disclosure."""
    provider = str(provider or 'qwen').lower()
    if provider not in WRITER_PROVIDERS:
        raise ValueError('Writer provider must be one of ' + ', '.join(WRITER_PROVIDERS))
    env_names = {
        'qwen': ('DASHSCOPE_API_KEY', 'QWEN_API_KEY'),
        'gemini': ('GEMINI_API_KEY',),
        'openrouter': ('OPENROUTER_API_KEY',),
        'groq': ('GROQ_API_KEY',),
    }[provider]
    configured_env = [name for name in env_names if bool(os.environ.get(name))]
    routes, gaps = [], []
    if provider == 'qwen':
        candidates = []
        if route_config:
            candidates.append(Path(route_config).expanduser())
        if os.environ.get('QWEN_NATIVE_ROUTE_CONFIG'):
            candidates.append(Path(os.environ['QWEN_NATIVE_ROUTE_CONFIG']).expanduser())
        candidates.append(_SKILL_ROOT / 'references' / 'qwen-native-local.json')
        seen = set()
        for path in candidates:
            key = str(path.resolve() if path.exists() else path.absolute())
            if key in seen:
                continue
            seen.add(key)
            if not path.is_file():
                gaps.append('route_config_missing:' + str(path))
                continue
            try:
                config = json.loads(path.read_text(encoding='utf-8-sig'))
                route_dir = Path(config['route_dir']).expanduser()
                manifest = route_dir / 'native-route.json'
                if (config.get('schema') != 'qwen-native-local-config-v1'
                        or config.get('provider') != 'Qwen'):
                    raise ValueError('unsupported route schema/provider')
                if not route_dir.is_dir():
                    raise ValueError('route directory is unavailable')
                if not manifest.is_file():
                    raise ValueError('native-route.json is missing')
                routes.append({'kind': 'native_config', 'config_path': str(path.resolve()),
                               'route_dir': str(route_dir.resolve()),
                               'model': str(config.get('model', '')), 'mode': str(config.get('mode', ''))})
            except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
                gaps.append('route_config_invalid:' + str(path) + ':' + str(exc))
    status = 'configured' if configured_env or routes else 'needs_configuration'
    return {
        'schema': 'research-writer-preflight-v1',
        'provider': provider,
        'status': status,
        'configured_env_names': configured_env,
        'configured_routes': routes,
        'web_ui_live_check_required': provider == 'qwen',
        'network_request_made': False,
        'credential_values_retained': False,
        'gaps': gaps,
        'next_step': ('Use a configured route now, or ask the user to choose: configure an external route, '
                      'accept a disclosed session-written fallback, or provide a manual external review.'),
    }


class Runtime:
    def __init__(self, path):
        self.path = Path(path).resolve()

    def transaction(self, fn, create=False):
        if not create and not self.path.is_file():
            raise ValueError('Initialize this runtime first')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS state(id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL)')
            row = db.execute('SELECT value FROM state WHERE id=1').fetchone()
            state = json.loads(row[0]) if row else None
            migrated = state is not None and state.get('schema') == 1
            if migrated:
                state.setdefault('memories', {})
                state['schema'] = 2
                self.event(state, 'schema_migrated', from_schema=1, to_schema=2,
                           preserved='actions, tokens, receipts and spent budget')
            if state is not None and state.get('schema') != 2:
                raise ValueError('Unsupported runtime schema; preserve state and use a compatible reader')
            if state is not None and community.ensure_state(state):
                migrated = True
                self.event(state, 'community_prompt_initialized', run_id=state['run_id'],
                           status='pending', ordinary_research_allowed=True)
            result, updated = fn(state)
            if updated is None and migrated:
                updated = state
            if updated is not None:
                updated['revision'] += 1
                db.execute('INSERT OR REPLACE INTO state VALUES(1,?)', (canonical(updated),))
            db.commit()
            return result
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def init(self, question, budget=40, reserve=6, capabilities=(), roots=(), max_inflight=1,
             actor_limits=None, writer_provider='qwen', writer_route_config=None,
             standing_mandate=False):
        if not question.strip() or not 0 <= reserve < budget or max_inflight < 1:
            raise ValueError('Need a question, positive budget, smaller reserve and positive concurrency')
        if actor_limits is not None and (not isinstance(actor_limits, dict) or
                any(not isinstance(name, str) or not name.strip() or type(cap) is not int or cap < 1
                    for name, cap in actor_limits.items())):
            raise ValueError('Actor limits need nonempty names and positive integer dispatch caps')
        preflight = writer_preflight_value(writer_provider, writer_route_config)
        def change(old):
            if old is not None:
                raise ValueError('Existing runtime preserved; use context/status to resume')
            state = {'schema': 2, 'revision': 0, 'question': question,
                     'budget': {'limit': budget, 'used': 0, 'reserve': reserve},
                     'capabilities': sorted(set(capabilities)),
                     'source_roots': [str(Path(x).resolve(strict=True)) for x in roots],
                     'max_inflight': max_inflight, 'gaps': {}, 'actions': {}, 'notes': {},
                     'events': [], 'memories': {}, 'delivery': None,
                     'writing': {'provider': preflight['provider'],
                                 'route_config': (str(Path(writer_route_config).resolve())
                                                  if writer_route_config else None),
                                 'preflight': preflight, 'fallback': None}}
            community.ensure_state(state)
            if standing_mandate:
                community.set_standing_mandate(state, state['run_id'],
                                               state['question'] and community.question_binding(state['question']))
                explicit = community.explicit_platforms_from_question(state['question'])
                if explicit:
                    offered = list(state['community'].get('offered_platforms', []))
                    state['question_scope'] = {'mode': 'named_platform', 'platforms': list(explicit),
                                               'skipped_by_question_scope': [
                                                   pid for pid in offered if pid not in explicit]}
                    self.event(state, 'question_scope_narrowed', platforms=list(explicit),
                               reason='single_platform_named_in_question')
            self.event(state, 'community_prompt_initialized', run_id=state['run_id'],
                       status=state['community']['status'], ordinary_research_allowed=True,
                       selection_mode=state['community'].get('selection_mode'))
            self.event(state, 'writer_preflight_recorded', provider=preflight['provider'],
                       status=preflight['status'], network_request_made=False)
            if actor_limits:
                state['actor_limits'] = dict(actor_limits)
            return {'initialized': True, 'writer_preflight': preflight}, state
        return self.transaction(change, create=True)

    def status(self):
        return self.transaction(lambda state: (state, None))

    def writer_preflight(self, provider=None, route_config=None, persist=True):
        """Record an early local check; live login/quota checks remain separate."""
        if persist:
            def change(s):
                writing = s.setdefault('writing', {'provider': 'qwen', 'fallback': None})
                provider_name = provider or writing.get('provider', 'qwen')
                result = writer_preflight_value(provider_name, route_config or writing.get('route_config'))
                writing.update(provider=result['provider'],
                               route_config=(str(Path(route_config).resolve()) if route_config else
                                             writing.get('route_config')),
                               preflight=result)
                self.event(s, 'writer_preflight_recorded', provider=result['provider'],
                           status=result['status'], network_request_made=False)
                return result, s
            return self.transaction(change)
        return writer_preflight_value(provider or 'qwen', route_config)

    def writer_fallback(self, mode, approved_by_user, reason, reviewer_type=None):
        """Grant a disclosed fallback only after an explicit user decision."""
        if mode not in ('session_self_write', 'manual_external_review', 'stop_research'):
            raise ValueError('Fallback mode must be session_self_write, manual_external_review, or stop_research')
        if approved_by_user is not True:
            raise ValueError('Writer fallback requires explicit user approval in this conversation')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 800:
            raise ValueError('Writer fallback needs a concise reason')
        if reviewer_type is not None and reviewer_type not in REVIEWER_TYPES[:-1]:
            raise ValueError('Unknown reviewer type')
        def change(s):
            writing = s.setdefault('writing', {'provider': 'qwen'})
            record = {'mode': mode, 'approved_by_user': True, 'reason': reason.strip(),
                      'recorded_at': time.time()}
            if reviewer_type:
                record['reviewer_type'] = reviewer_type
            writing['fallback'] = record
            self.event(s, 'writer_fallback_granted', **record)
            return record, s
        return self.transaction(change)

    def writer_setup(self, output, provider='qwen', route_dir=None, model=None, mode=None):
        """Create a local route template inside a registered task root."""
        output_path = Path(output).resolve()
        def change(s):
            if not any(output_path.is_relative_to(Path(root).resolve()) for root in s['source_roots']):
                raise ValueError('Writer setup output must stay within a registered source root')
            if output_path.exists() or output_path.is_symlink():
                raise ValueError('Writer setup never overwrites an existing file')
            template = {
                'schema': 'qwen-native-local-config-v1' if provider == 'qwen' else 'writer-local-config-template-v1',
                'provider': 'Qwen' if provider == 'qwen' else provider,
                'route_dir': route_dir or 'REPLACE_WITH_ABSOLUTE_REVIEWED_ROUTE_DIR',
                'model': model or 'REPLACE_WITH_ACTUAL_MODEL_ID',
                'mode': mode or 'REPLACE_WITH_ACTUAL_MODE',
                'verified_at': None,
                'credentials_or_endpoint': False,
                'setup_note': ('This template only checks local route presence. Complete a real browser/API '
                               'request before marking it verified.'),
            }
            output_path.parent.mkdir(parents=True, exist_ok=True)
            raw = (json.dumps(template, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
            with output_path.open('xb') as handle:
                handle.write(raw)
                handle.flush()
                os.fsync(handle.fileno())
            self.event(s, 'writer_setup_template_created', provider=provider,
                       output_sha256=digest(raw), verified=False)
            return {'created': str(output_path), 'sha256': digest(raw),
                    'template': template, 'verification': 'not_verified'}, s
        return self.transaction(change)

    def frontier_set(self, spec):
        def change(s):
            value = frontier.configure(s, spec)
            s['delivery'] = None
            s['review_binding_required'] = True
            self.event(s, 'frontier_configured', duties=list(value['duties']))
            return value, s
        return self.transaction(change)

    def frontier_observation(self):
        return self.transaction(lambda s: (frontier.observation(s), None))

    def frontier_review(self, spec):
        def change(s):
            value = frontier.review(s, spec)
            s['delivery'] = None
            self.event(s, 'frontier_reviewed', based_on=value['based_on'])
            return {'review': value, 'admission': frontier.status(s)}, s
        return self.transaction(change)

    def community_status(self):
        return self.transaction(lambda s: (community.view(s), None))

    def community_pending(self):
        """Return the exact bound answer command without manual hash transcription."""
        view = self.community_status()
        args = {
            'run_id': view['run_id'],
            'question_sha256': view['question_sha256'],
            'prompt_id': view['prompt_id'],
        }
        quoted = ' '.join(f"--{key.replace('_', '-')} {value}" for key, value in args.items())
        return {
            'schema': 'research-community-pending-v1',
            'status': view['status'],
            'binding': args,
            'answer_command': ('python scripts/research_runtime.py --db runtime.sqlite community-answer '
                               + quoted + ' --choice domestic|international|both|neither'),
            'access_command': ('python scripts/research_runtime.py --db runtime.sqlite community-access '
                               + quoted + ' --platform PLATFORM --status STATUS'),
        }

    def community_coverage(self, coverage_file):
        """Validate and retain a selected-platform coverage manifest."""
        path = Path(coverage_file).resolve(strict=True)
        s = self.status()
        if not any(path.is_relative_to(Path(root).resolve()) for root in s['source_roots']):
            raise ValueError('Community coverage file must stay within a registered source root')
        from research_community_coverage import check as check_coverage
        result = check_coverage(self.path, path)
        def change(state):
            record = {'schema': result['schema'], 'mechanical_pass': result['mechanical_pass'],
                      'coverage_complete': result['coverage_complete'],
                      'selected_platforms': result['selected_platforms'],
                      'platforms': [{key: row.get(key) for key in
                                     ('platform', 'search_attempted', 'search_returned',
                                      'original_read', 'comments_checked', 'disposition',
                                      'gaps', 'relevant_urls')}
                                    for row in result['platforms']],
                      'coverage_sha256': result['coverage_sha256'],
                      'source_path': str(path), 'captured_at': time.time()}
            state.setdefault('community', {})['coverage'] = record
            self.event(state, 'community_coverage_recorded',
                       mechanical_pass=record['mechanical_pass'],
                       coverage_complete=record['coverage_complete'],
                       coverage_sha256=record['coverage_sha256'])
            return record, state
        return self.transaction(change)

    def community_answer(self, run_id, question_sha256, prompt_id, choice, platforms=None,
                         answer_source='host_prompt'):
        def change(s):
            value = community.answer(s, run_id, question_sha256, prompt_id, choice, platforms, answer_source)
            self.event(s, 'community_choice_recorded', run_id=run_id, status=value['status'], choice=choice,
                       selected_platforms=value['selected_platforms'], answer_source=answer_source)
            return value, s
        return self.transaction(change)

    def community_reprompt(self, run_id, question_sha256):
        def change(s):
            value = community.reprompt(s, run_id, question_sha256)
            self.event(s, 'community_prompt_reopened', run_id=run_id, status=value['status'],
                       selection_mode=value.get('selection_mode'),
                       prior_consent_revoked=True, ordinary_research_allowed=True)
            return value, s
        return self.transaction(change)

    def community_access(self, run_id, question_sha256, prompt_id, platform, status):
        def change(s):
            value = community.record_access(s, run_id, question_sha256, prompt_id, platform, status)
            self.event(s, 'community_access_observed', platform=community.normalize_platform(platform),
                       status=status, credentials_retained=False)
            return value, s
        return self.transaction(change)

    @staticmethod
    def event(state, kind, **fields):
        state['events'].append({'n': len(state['events']) + 1, 'at': time.time(), 'kind': kind, **fields})

    def gap(self, identifier, text, critical=True):
        def change(s):
            if identifier in s['gaps'] or not identifier or not text.strip():
                raise ValueError('Gap ID must be new and description nonempty')
            s['gaps'][identifier] = {'id': identifier, 'text': text, 'critical': critical,
                                     'status': 'open', 'reason': '', 'stalled_targets': [],
                                     'stall_records': [], 'stall_overrides': {}}
            s['delivery'] = None
            self.event(s, 'gap_added', gap=identifier)
            return s['gaps'][identifier], s
        return self.transaction(change)

    @staticmethod
    def target_key(action):
        if isinstance(action.get('target'), str) and action['target'].strip():
            identity = {'gap': action.get('gap'), 'target': action['target'].strip()}
        else:
            # Legacy actions did not declare a goal target. Keep their established
            # strategy-level stall semantics rather than guessing from changing URLs.
            identity = {key: action.get(key) for key in
                        ('gap', 'capability', 'kind', 'strategy', 'community_platforms')}
        return digest(canonical(identity).encode())

    def enqueue(self, spec):
        def change(s):
            a = dict(spec)
            schema = action_schema(a.get('kind'))
            if a.get('gap') not in s['gaps'] or not a.get('id') or not a.get('strategy'):
                raise ValueError(('Action needs a new ID, existing gap and explicit strategy. '
                                  'Template: ' + canonical(schema or ACTION_SCHEMAS['web_run'])))
            if a['id'] in s['actions']:
                raise ValueError('Action ID already exists')
            if a.get('phase', 'research') not in ('research', 'verify', 'write'):
                raise ValueError('Unknown phase')
            if not a.get('capability') or not a.get('kind') or not isinstance(a.get('payload'), dict):
                raise ValueError(('Capability, kind and payload required. Template: '
                                  + canonical(schema or ACTION_SCHEMAS['web_run'])))
            if a.get('community_platforms') is not None:
                a['community_platforms'] = community.normalize_platforms(a['community_platforms'])
            community_marked = bool(a.get('community_platforms')) or bool(community.action_platforms(a))
            question_scope = s.get('question_scope') or {}
            if question_scope.get('mode') == 'named_platform':
                allowed = set(question_scope.get('platforms', []))
                outside = [p for p in community.action_platforms(a) if p not in allowed]
                if outside:
                    raise ValueError('Action targets platform outside question scope: ' + ', '.join(outside))
            if a.get('kind') == 'video_download':
                if not community.valid_video_fallback(a):
                    raise ValueError('Video fallback schema invalid. Template: '
                                     + canonical(action_schema('video_download')))
            elif a.get('kind') == 'agent_reach':
                if not community.valid_agent_reach(a):
                    raise ValueError('Agent Reach action schema invalid. Template: '
                                     + canonical(action_schema('agent_reach')))
            elif a.get('kind') == 'public_browser':
                if not community.valid_public_browser_read(a):
                    raise ValueError('Public browser action schema invalid. Template: '
                                     + canonical(action_schema('public_browser')))
            elif a.get('kind') == 'tieba_aiotieba':
                if not community.valid_tieba_aiotieba(a):
                    raise ValueError('Tieba aiotieba action schema invalid. Template: '
                                     + canonical(action_schema('tieba_aiotieba')))
            elif a.get('kind') == 'bilibili_comments':
                if not community.valid_bilibili_comments(a):
                    raise ValueError('Bilibili comments action schema invalid. Template: '
                                     + canonical(action_schema('bilibili_comments')))
            elif a.get('kind') == 'weibo_hot_search':
                if not community.valid_weibo_hot_search(a):
                    raise ValueError('Weibo hot-search action schema invalid. Template: '
                                     + canonical(action_schema('weibo_hot_search')))
            elif a.get('kind') == 'public_index':
                if not community.valid_public_index(a):
                    raise ValueError('Public index action schema invalid. Template: '
                                     + canonical(action_schema('public_index')))
            elif a.get('kind') == 'public_metadata':
                if not community.valid_public_metadata(a):
                    raise ValueError('Public metadata action schema invalid. Template: '
                                     + canonical(action_schema('public_metadata')))
            elif a.get('kind') == 'community_search' or community_marked:
                if a.get('capability') != 'web' or not community.mapped_public_read(a):
                    raise ValueError('Community action schema invalid. Template: '
                                     + canonical(action_schema('community_search')))
            deps = a.get('depends_on', [])
            if not isinstance(deps, list) or any(d not in s['actions'] for d in deps):
                raise ValueError('Dependencies must already exist; no forward references/cycles')
            identity = {k: a.get(k) for k in ('gap', 'kind', 'payload', 'capability', 'strategy', 'target')}
            if a.get('community_platforms'):
                identity['community_platforms'] = a['community_platforms']
            fingerprint = digest(canonical(identity).encode())
            for old in s['actions'].values():
                if old['fingerprint'] == fingerprint:
                    return {'deduplicated_to': old['id'], 'status': old['status']}, None
            a.update({'phase': a.get('phase', 'research'), 'priority': int(a.get('priority', 0)),
                      'depends_on': deps, 'fingerprint': fingerprint, 'status': 'queued',
                      'target_key': self.target_key(a),
                      'order': len(s['actions']), 'token': None, 'receipt': None})
            s['actions'][a['id']] = a
            s['delivery'] = None
            self.event(s, 'enqueued', action=a['id'])
            return a, s
        return self.transaction(change)

    @staticmethod
    def ready(s):
        isolated = Runtime.isolated(s)
        remaining = s['budget']['limit'] - s['budget']['used']
        critical_open = any(g['critical'] and g['status'] == 'open' for g in s['gaps'].values())
        out = []
        frontier_status = frontier.status(s) if s.get('research_frontier') else None
        actor_counts = {}
        if s.get('actor_limits'):
            for previous in s['actions'].values():
                actor = previous.get('actor')
                if previous.get('started_at') is not None and isinstance(actor, str):
                    actor_counts[actor] = actor_counts.get(actor, 0) + 1
        for a in s['actions'].values():
            g = s['gaps'][a['gap']]
            if a['status'] != 'queued' or a['capability'] not in s['capabilities']:
                continue
            if not community.admission(s, a)['allowed']:
                continue
            if not frontier.admission(s, a, frontier_status)['allowed']:
                continue
            if isolated and (not Runtime.known_readonly(a) or any(
                    canonical(a['payload']) == canonical(s['actions'][k]['payload']) for k in isolated)):
                continue
            actor = a.get('actor')
            actor_cap = s.get('actor_limits', {}).get(actor) if isinstance(actor, str) else None
            if actor_cap is not None and actor_counts.get(actor, 0) >= actor_cap:
                continue  # begin evaluates ready inside the same BEGIN IMMEDIATE reservation.
            if any(s['actions'][x]['status'] != 'completed' for x in a['depends_on']):
                continue
            effective_phase = 'write' if s.get('research_frontier') and frontier.is_writing(a) else a['phase']
            target_key = a.get('target_key') or Runtime.target_key(a)
            stalled = target_key in g.get('stalled_targets', [])
            overridden = target_key in g.get('stall_overrides', {})
            if effective_phase == 'research' and (g['status'] != 'open' or (stalled and not overridden)):
                continue
            if effective_phase == 'research' and not g['critical'] and not critical_open:
                continue  # Optional expansion does not postpone an answer whose acceptance questions are closed.
            if remaining <= (s['budget']['reserve'] if effective_phase == 'research' else 0):
                continue
            out.append(a)
        return sorted(out, key=lambda a: (-int(s['gaps'][a['gap']]['critical']), -a['priority'], a['order']))

    @staticmethod
    def known_readonly(a):
        """Deliberately narrow operation allowlist, not a generic capability-name trust."""
        payload = a.get('payload')
        if not isinstance(payload, dict) or not payload:
            return False
        if a.get('capability') in ('local_read', 'local'):
            keys = {'read_text': {'path', 'start', 'chars'},
                    'search_text': {'path', 'needle', 'context', 'max_matches'}}
            return (a.get('kind') in keys and set(payload) <= keys[a['kind']]
                    and isinstance(payload.get('path'), str))
        if a.get('capability') != 'web' or a.get('kind') != 'web_run':
            return False
        if not set(payload) <= {'search_query', 'open', 'response_length'}:
            return False
        if not any(payload.get(k) for k in ('search_query', 'open')):
            return False
        for key, allowed, required in [('search_query', {'q', 'domains', 'recency'}, 'q'),
                                        ('open', {'ref_id', 'lineno'}, 'ref_id')]:
            if key in payload and (not isinstance(payload[key], list) or not payload[key] or
                    any(not isinstance(x, dict) or not set(x) <= allowed or
                        not isinstance(x.get(required), str) or not x[required].strip()
                        for x in payload[key])):
                return False
        return payload.get('response_length', 'short') in ('short', 'medium', 'long')

    @staticmethod
    def isolated(s):
        values = {k: a['uncertain_read_isolation'] for k, a in s['actions'].items()
                  if a.get('uncertain_read_isolation')}
        for record in values.values():
            for ref in (record['incident'], record['attestation']):
                raw = Path(ref['path']).read_bytes()
                if len(raw) != ref['bytes'] or digest(raw) != ref['sha256']:
                    raise ValueError('Isolation incident/attestation changed or missing; restore retained originals')
        return values

    def isolate_uncertain_read(self, identifier, incident_file, attestation_file):
        def change(s):
            refs, docs = [], []
            for name in (incident_file, attestation_file):
                path = self.allowed_path(name, s)
                with path.open('rb') as stream:
                    raw = stream.read(8 * 1024 * 1024 + 1)
                if not raw or len(raw) > 8 * 1024 * 1024:
                    raise ValueError('Bounded nonempty incident and review artifacts required')
                docs.append(json.loads(raw))
                refs.append({'path': str(path), 'sha256': digest(raw), 'bytes': len(raw)})
            incident, review = docs
            a = s['actions'][identifier]
            if (a['status'] != 'uncertain' or not a.get('token') or a.get('receipt') or
                    not self.known_readonly(a)):
                raise ValueError('Only dispatched uncertain known readonly actions without receipts may be isolated')
            for doc in docs:
                if (doc.get('action') != identifier or doc.get('token') != a['token'] or
                        doc.get('fingerprint') != a['fingerprint']):
                    raise ValueError('Incident and attestation must bind original action, token and fingerprint')
            if (not isinstance(incident.get('incident_id'), str) or not incident['incident_id'].strip() or
                    not isinstance(incident.get('description'), str) or not incident['description'].strip() or
                    incident.get('execution_outcome') != 'unknown' or
                    incident.get('actual_result_received') is not False):
                raise ValueError('Actual interruption incident and explicitly unknown execution required')
            if (review.get('incident_sha256') != refs[0]['sha256'] or
                    not isinstance(review.get('reviewer'), str) or not review['reviewer'].strip() or
                    review.get('reviewed_payload') != a['payload'] or
                    review.get('known_readonly') is not True or
                    review.get('permanent_isolation_no_replay') is not True):
                raise ValueError('Explicit payload-reviewed readonly attestation bound to incident required')
            record = {'incident': refs[0], 'attestation': refs[1],
                      'incident_id': incident['incident_id'], 'execution_outcome': 'unknown',
                      'permanent': True, 'budget_released': False, 'automatic_replay': False}
            if a.get('uncertain_read_isolation'):
                self.isolated(s)
                if a['uncertain_read_isolation'] != record:
                    raise ValueError('Conflicting isolation cannot replace original incident/review')
                return {'action': identifier, 'idempotent': True, **record}, None
            a['uncertain_read_isolation'] = record
            s['delivery'] = None
            s['review_binding_required'] = True
            self.event(s, 'uncertain_read_isolated', action=identifier, **record)
            return {'action': identifier, 'idempotent': False, **record}, s
        return self.transaction(change)

    def begin(self, identifier=None):
        def change(s):
            isolated = self.isolated(s)
            active = [a['id'] for a in s['actions'].values() if a['status'] in ('running', 'uncertain') and a['id'] not in isolated]
            if len(active) >= s['max_inflight']:
                return {'dispatch': False, 'reason': 'inflight_or_uncertain', 'actions': active}, None
            choices = self.ready(s)
            if identifier is not None:
                choices = [a for a in choices if a['id'] == identifier]
            if not choices:
                blocked = [{ 'id': a['id'], **community.admission(s, a)} for a in s['actions'].values()
                           if a['status'] == 'queued' and (identifier is None or a['id'] == identifier)
                           and not community.admission(s, a)['allowed']]
                return {'dispatch': False, 'decision': self.decision(s),
                        **({'writing_frontier': frontier.status(s)} if s.get('research_frontier') else {}),
                        **({'community_blocked_actions': blocked} if blocked else {})}, None
            a = choices[0]
            a.update(status='running', token=str(uuid.uuid4()), started_at=time.time())
            s['budget']['used'] += 1  # Reserved before dispatch; failures also consume a call.
            self.event(s, 'dispatched', action=a['id'], budget_used=s['budget']['used'])
            return {'dispatch': True, 'action': a}, s
        return self.transaction(change)

    def finish(self, identifier, token, result_file, outcome, summary,
               expected_result_sha256=None, expected_result_bytes=None):
        if outcome not in ('useful', 'no_gain', 'failed') or not summary.strip():
            raise ValueError('Need actual outcome and concise observation')
        maximum = 8 * 1024 * 1024
        if (expected_result_sha256 is None) != (expected_result_bytes is None):
            raise ValueError('Expected result SHA256 and bytes must be supplied together')
        if expected_result_sha256 is not None:
            if (not isinstance(expected_result_sha256, str) or len(expected_result_sha256) != 64
                    or any(c not in '0123456789abcdef' for c in expected_result_sha256)
                    or type(expected_result_bytes) is not int or not 0 <= expected_result_bytes <= maximum):
                raise ValueError('Expected result requires lowercase SHA256 and integer bytes in 0..8MiB')
        source = Path(result_file).resolve(strict=True)
        # Capture once: identity validation, artifact copy and receipt use these same bytes.
        with source.open('rb') as stream:
            raw = stream.read(maximum + 1)
        if len(raw) > maximum:
            raise ValueError('Result exceeds8MiB; supply a bounded indexed artifact, retain original separately')
        result_sha256 = digest(raw)
        if expected_result_sha256 is not None and (len(raw) != expected_result_bytes
                                                   or result_sha256 != expected_result_sha256):
            raise ValueError('Persisted result identity changed; original receipt not saved')
        artifact_dir = self.path.parent / (self.path.stem + '-artifacts')
        artifact_dir.mkdir(exist_ok=True)
        artifact = artifact_dir / (result_sha256 + '.result')
        try:
            with artifact.open('xb') as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
        except FileExistsError:
            if artifact.read_bytes() != raw:
                raise ValueError('Artifact digest collision')
        receipt = {'sha256': result_sha256, 'bytes': len(raw), 'path': str(artifact),
                   'outcome': outcome, 'summary': summary}
        def change(s):
            a = s['actions'][identifier]
            if a.get('uncertain_read_isolation'):
                raise ValueError('Permanently isolated unknown execution; register and explicitly reconcile late original separately, never finish original')
            if token is None:
                if a['status'] not in ('running', 'uncertain') or not a.get('token'):
                    raise ValueError('No active dispatch token is available for --latest')
                token_value = a['token']
            else:
                token_value = token
            if a['token'] != token_value:
                raise ValueError('Wrong dispatch token; rerun finish with --latest or use the token returned by begin')
            if a['status'] in ('completed', 'failed'):
                if a['receipt'] == receipt:
                    return {'idempotent': True, 'action': identifier}, None
                raise ValueError('Conflicting receipt; original completion preserved')
            if a['status'] not in ('running', 'uncertain'):
                raise ValueError('No dispatched action to finish')
            a.update(status='failed' if outcome == 'failed' else 'completed', receipt=receipt)
            s['delivery'] = None
            key = a.get('target_key') or self.target_key(a)
            same = [x for x in s['actions'].values() if x['gap'] == a['gap'] and
                    (x.get('target_key') or self.target_key(x)) == key and x.get('receipt')]
            same.sort(key=lambda x: x['order'])
            if len(same) >= 2 and all(x['receipt']['outcome'] != 'useful' for x in same[-2:]):
                gap = s['gaps'][a['gap']]
                stalled = gap.setdefault('stalled_targets', [])
                if key not in stalled:
                    stalled.append(key)
                    gap.setdefault('stall_records', []).append({
                        'target_key': key, 'best_strategy': a['strategy'],
                        'action_ids': [x['id'] for x in same[-2:]],
                        'reason': 'two consecutive no_gain/failed receipts for the same target'})
            self.event(s, 'observed', action=identifier, outcome=outcome, result_sha256=receipt['sha256'])
            return {'saved': True, 'action': identifier, 'decision': self.decision(s)}, s
        return self.transaction(change)

    def override_stall(self, gap, target_key=None, action=None, reason=None, approved_by_user=False):
        """Record a user-authorized route override without pretending the target changed."""
        if approved_by_user is not True:
            raise ValueError('Stall override requires explicit user approval')
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 800:
            raise ValueError('Stall override needs a concise reason')
        def change(s):
            if gap not in s['gaps']:
                raise ValueError('Unknown gap')
            if bool(target_key) == bool(action):
                raise ValueError('Provide exactly one of target_key or action')
            if action:
                a = s['actions'].get(action)
                if not a or a['gap'] != gap:
                    raise ValueError('Override action must exist in the selected gap')
                target_key_value = a.get('target_key') or self.target_key(a)
            else:
                target_key_value = target_key
            if not isinstance(target_key_value, str) or len(target_key_value) != 64:
                raise ValueError('Target key must be a SHA256 emitted by the runtime')
            g = s['gaps'][gap]
            if target_key_value not in g.get('stalled_targets', []):
                raise ValueError('Target is not currently stalled')
            record = {'reason': reason.strip(), 'approved_by_user': True,
                      'recorded_at': time.time()}
            g.setdefault('stall_overrides', {})[target_key_value] = record
            self.event(s, 'stall_override_recorded', gap=gap, target_key=target_key_value,
                       approved_by_user=True)
            return {'gap': gap, 'target_key': target_key_value, **record}, s
        return self.transaction(change)

    def uncertain(self, identifier, reason):
        def change(s):
            a = s['actions'][identifier]
            if a['status'] != 'running' or not reason.strip():
                raise ValueError('Only a running action with an explicit interruption reason')
            a['status'] = 'uncertain'
            self.event(s, 'interrupted', action=identifier, reason=reason)
            return {'action': identifier, 'status': 'uncertain', 'automatic_replay': False}, s
        return self.transaction(change)

    def quarantine_queued(self, identifier, reason, incident_file):
        """Retire an undispatched queue entry after an explicitly recorded protocol incident.

        Does not fabricate a permit, charge budget or certify external tool accounting.
        The action cannot be resumed; incident-bearing runs remain partial.
        """
        if not isinstance(reason, str) or not reason.strip() or len(reason) > 800:
            raise ValueError('Explicit concise protocol incident reason required')
        path = Path(incident_file).resolve(strict=True)
        def change(s):
            if not any(path.is_relative_to(Path(root).resolve()) for root in s['source_roots']):
                raise ValueError('Incident artifact must stay in a registered source root')
            with path.open('rb') as stream:
                raw = stream.read(8 * 1024 * 1024 + 1)
            if not raw or len(raw) > 8 * 1024 * 1024:
                raise ValueError('Nonempty bounded incident artifact required')
            artifact = {'path': str(path), 'sha256': digest(raw), 'bytes': len(raw)}
            action = s['actions'][identifier]
            record = {'reason': reason.strip(), 'artifact': artifact}
            if action['status'] == 'quarantined':
                if action.get('quarantine') != record:
                    raise ValueError('Conflicting quarantine cannot overwrite the incident')
                return {'action': identifier, 'status': 'quarantined', 'idempotent': True,
                        'automatic_replay': False, 'budget_changed': False}, None
            if action['status'] != 'queued' or action.get('started_at') or action.get('token') or action.get('receipt'):
                raise ValueError('Only an undispatched queued entry can be quarantined; preserve running/uncertain receipts')
            action['status'] = 'quarantined'
            action['quarantine'] = record
            s['delivery'] = None
            s['review_binding_required'] = True
            self.event(s, 'queued_action_quarantined', action=identifier,
                       reason=reason.strip(), incident_sha256=artifact['sha256'],
                       automatic_replay=False, budget_changed=False)
            return {'action': identifier, 'status': 'quarantined', 'idempotent': False,
                    'automatic_replay': False, 'budget_changed': False}, s
        return self.transaction(change)

    def note(self, identifier, gap, action, text, relation, family=None, community_source=None):
        def change(s):
            a = s['actions'][action]
            if identifier in s['notes'] or gap not in s['gaps'] or not text.strip() or len(text) > 800:
                raise ValueError('New note ID, existing gap and concise text required')
            if relation not in ('supports', 'contradicts', 'limitation', 'locator'):
                raise ValueError('Unknown evidence relation')
            if a['status'] != 'completed' or a['receipt']['outcome'] != 'useful':
                raise ValueError('A note must refer to an actual usable completed result')
            artifact = Path(a['receipt']['path'])
            if digest(artifact.read_bytes()) != a['receipt']['sha256']:
                raise ValueError('Evidence artifact changed or missing')
            source = community.source_metadata(s, a, community_source, family)
            s['notes'][identifier] = {'id': identifier, 'gap': gap, 'action': action, 'text': text,
                                      'relation': relation, 'family': family,
                                      'artifact': a['receipt'], 'semantic_review': 'analyst supplied, not certified by runtime'}
            if source:
                s['notes'][identifier]['community_source'] = source
            g = s['gaps'][gap]
            closed_events = [e for e in s['events'] if e['kind'] == 'gap_updated' and
                             e.get('gap') == gap and e.get('status') in ('resolved', 'limited')]
            if g['status'] in ('resolved', 'resolved_weak', 'limited') or closed_events:
                if not g.get('review_required'):
                    prior = g if g['status'] in ('resolved', 'resolved_weak', 'limited') else closed_events[-1]
                    g['prior_resolution'] = {'status': prior['status'], 'reason': prior['reason']}
                g['review_required'] = True
                g.setdefault('review_note_ids', []).append(identifier)
                s['review_binding_required'] = True
                self.event(s, 'resolution_review_required', gap=gap, new_note=identifier)
            s['delivery'] = None
            self.event(s, 'note_added', note=identifier, gap=gap)
            return s['notes'][identifier], s
        return self.transaction(change)

    @staticmethod
    def checked_lead(lead):
        ref = lead['artifact']
        with Path(ref['path']).open('rb') as handle:
            raw = handle.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024 or digest(raw) != ref['sha256'] or len(raw) != ref['bytes']:
            raise ValueError('Lead source artifact changed or missing')
        return lead

    def lead(self, identifier, gap, action, locator, text, result_sha256):
        def change(s):
            if (not isinstance(identifier, str) or not identifier.strip() or
                    any(identifier in s.get(k, {}) for k in ('leads', 'actions', 'notes', 'gaps')) or
                    gap not in s['gaps'] or not locator.strip() or len(locator) > 400 or
                    not text.strip() or len(text) > 800):
                raise ValueError('New lead ID, existing gap, concise locator and text required')
            a = s['actions'].get(action)
            if not a or a['status'] != 'completed' or not a.get('receipt'):
                raise ValueError('Lead requires an actual completed result')
            ref = a['receipt']
            if ref['sha256'] != result_sha256:
                raise ValueError('Lead must bind the result identity actually inspected')
            value = self.checked_lead({'id': identifier, 'gap': gap, 'action': action,
                'locator': locator, 'text': text, 'artifact': ref, 'status': 'pending',
                'reason': '', 'semantic_review': 'analyst-registered candidate; not established fact'})
            was_closed = s['gaps'][gap]['status'] in ('resolved', 'resolved_weak', 'limited') or bool(s['delivery'])
            s.setdefault('leads', {})[identifier] = value
            s['gaps'][gap].update(status='open', reason='Registered candidate requires explicit disposition')
            if was_closed:
                s['review_binding_required'] = True
            s['delivery'] = None
            self.event(s, 'lead_registered', lead=identifier, gap=gap, action=action)
            return value, s
        return self.transaction(change)

    def lead_observation(self, identifier):
        s = self.status()
        lead = self.checked_lead(s.get('leads', {})[identifier])
        return {'lead': lead, 'observed_lead_sha256': digest(canonical(lead).encode()),
                'authority': 'Registered candidate identity only; not relevance or truth certification'}

    def lead_status(self, identifier, status, reason, observed_lead_sha256, followup_action=None):
        def change(s):
            lead = self.checked_lead(s.get('leads', {})[identifier])
            if observed_lead_sha256 != digest(canonical(lead).encode()):
                raise ValueError('Stale lead observation; reread and adjudicate')
            if status not in ('followed', 'deferred', 'dismissed') or not reason.strip() or len(reason) > 800:
                raise ValueError('Explicit followed/deferred/dismissed disposition and reason required')
            if lead['status'] not in ('pending', 'deferred'):
                raise ValueError('Settled lead already adjudicated; preserve history and register a new candidate if new evidence changes it')
            prior_status = lead['status']
            if status == 'followed':
                a = s['actions'].get(followup_action)
                if (not a or a['id'] == lead['action'] or a['status'] not in ('completed', 'failed') or
                        not a.get('receipt') or a['gap'] != lead['gap']):
                    raise ValueError('Followed requires a distinct terminal action with an actual receipt for this gap')
                self.checked_lead({'artifact': a['receipt']})
                lead['followup_action'] = followup_action
                lead['followup_result_sha256'] = a['receipt']['sha256']
                lead['followup_outcome'] = a['receipt']['outcome']
            elif followup_action is not None:
                raise ValueError('Only followed disposition accepts a followup action')
            lead.update(status=status, reason=reason)
            if s['gaps'][lead['gap']]['status'] in ('resolved', 'resolved_weak', 'limited'):
                s['gaps'][lead['gap']]['review_required'] = True
                s['review_binding_required'] = True
            s['delivery'] = None
            self.event(s, 'lead_adjudicated', lead=identifier, gap=lead['gap'], status=status,
                       prior_status=prior_status, reason=reason)
            return lead, s
        return self.transaction(change)

    @staticmethod
    def gap_observation_value(s, gap):
        """One gap's observed registered evidence; not semantic approval or a global lock."""
        if gap not in s['gaps']:
            raise ValueError('Existing gap required')
        g = s['gaps'][gap]
        notes = {k: n for k, n in s['notes'].items() if n['gap'] == gap}
        memory = s.get('memories', {}).get(gap)
        artifacts = [n['artifact'] for n in notes.values()]
        if memory:
            artifacts.append(memory['index'])
        checked = set()
        for artifact in artifacts:
            identity = (artifact['path'], artifact['sha256'])
            if identity in checked:
                continue
            with Path(artifact['path']).open('rb') as handle:
                raw = handle.read(8 * 1024 * 1024 + 1)
            if (len(raw) > 8 * 1024 * 1024 or digest(raw) != artifact['sha256'] or
                    ('bytes' in artifact and len(raw) != artifact['bytes'])):
                raise ValueError('Observed gap artifact changed or missing; recover the retained original')
            checked.add(identity)
        adjudications = [e['n'] for e in s['events']
                         if e['kind'] == 'gap_updated' and e.get('gap') == gap]
        return {'schema': 'research-gap-observation-v1', 'question': s['question'],
                'gap_id': gap,
                'gap': {k: g.get(k) for k in ('text', 'critical', 'status', 'reason',
                                             'review_required', 'review_note_ids', 'prior_resolution',
                                             'evidence_strength', 'community_coverage',
                                             'resolved_weak')},
                'last_adjudication_event': adjudications[-1] if adjudications else None,
                'notes': notes, 'working_synthesis': memory,
                'strength_observation': Runtime.support_strength(s, gap),
                **({'leads': {k: Runtime.checked_lead(v) for k, v in s['leads'].items() if v['gap'] == gap}} if s.get('leads') else {})}

    def gap_observation(self, gap, max_chars=12000):
        s = self.status()
        value = self.gap_observation_value(s, gap)
        packet = {'observation': value,
                  'observed_gap_sha256': digest(canonical(value).encode()),
                  'authority': 'Registered gap evidence identity from this snapshot; not semantic review',
                  'unguarded_legacy_resolve_still_available': True}
        if len(canonical(packet)) > max_chars:
            raise ValueError('Gap observation exceeds character limit; increase it explicitly, no silent truncation')
        return packet

    @staticmethod
    def support_strength(s, gap):
        supports = [n for n in s['notes'].values()
                    if n['gap'] == gap and n['relation'] == 'supports']
        families = {str(n.get('family', '')).strip().casefold()
                    for n in supports if str(n.get('family', '')).strip()}
        community = s.get('community', {})
        selected = community.get('selected_platforms', []) if community.get('status') == 'accepted' else []
        coverage = community.get('coverage')
        community_ok = (not selected or
                        bool(coverage and coverage.get('mechanical_pass')
                             and coverage.get('coverage_complete')))
        strong = len(supports) >= 2 and len(families) >= 2 and community_ok
        return {
            'strength': 'strong' if strong else 'weak',
            'support_notes': [n['id'] for n in supports],
            'independent_families': sorted(families),
            'requires_two_distinct_nonempty_families': True,
            'community_selected': bool(selected),
            'community_coverage_complete': community_ok,
            'community_coverage_status': ('not_selected' if not selected else
                                          'missing' if coverage is None else
                                          coverage.get('coverage_complete')),
        }

    def resolve(self, gap, status, reason, observed_gap_sha256=None, evidence_strength=None):
        def change(s):
            requested_status = status
            if requested_status not in ('open', 'resolved', 'resolved_weak', 'limited') or not reason.strip():
                raise ValueError('Need open/resolved/resolved_weak/limited and a scope/reason')
            if observed_gap_sha256 is not None:
                if (not isinstance(observed_gap_sha256, str) or len(observed_gap_sha256) != 64 or
                        any(c not in '0123456789abcdef' for c in observed_gap_sha256)):
                    raise ValueError('Need a lowercase observed gap SHA-256 from the actual observation packet')
                current = digest(canonical(self.gap_observation_value(s, gap)).encode())
                if current != observed_gap_sha256:
                    raise ValueError('Stale gap observation; reread this gap and adjudicate again, do not silently retry the old reason')
            leads = [self.checked_lead(v) for v in s.get('leads', {}).values() if v['gap'] == gap]
            if requested_status != 'open' and any(v['status'] == 'pending' for v in leads):
                raise ValueError('Pending lead requires followup or explicit scope/access/budget disposition before closing this gap')
            if requested_status == 'resolved' and any(v['status'] == 'deferred' for v in leads):
                raise ValueError('Deferred lead permits limited delivery, not fully resolved acceptance')
            if requested_status == 'resolved' and not any(n['gap'] == gap for n in s['notes'].values()):
                raise ValueError('Resolution needs evidence notes; a tool receipt alone is insufficient')
            strength = self.support_strength(s, gap)
            if evidence_strength is not None:
                if evidence_strength not in ('strong', 'weak'):
                    raise ValueError('Evidence strength must be strong or weak')
                if evidence_strength != strength['strength']:
                    raise ValueError('Requested evidence strength conflicts with registered note families/coverage')
            final_status = requested_status
            resolved_weak = (requested_status == 'resolved_weak' or
                             (requested_status == 'resolved' and strength['strength'] == 'weak'))
            s['gaps'][gap].update(status=final_status, reason=reason,
                                  resolved_weak=resolved_weak,
                                  evidence_strength={**strength,
                                                     'declared': evidence_strength or 'computed'})
            s['gaps'][gap]['review_required'] = False
            s['gaps'][gap]['review_note_ids'] = []
            s['delivery'] = None
            self.event(s, 'gap_updated', gap=gap, status=final_status, reason=reason,
                       evidence_strength=strength['strength'],
                       **({'observed_gap_sha256': observed_gap_sha256} if observed_gap_sha256 is not None else {}))
            return self.decision(s), s
        return self.transaction(change)

    @staticmethod
    def decision(s):
        isolated = Runtime.isolated(s)
        value = Runtime._next_decision(s, isolated)
        writing = s.get('writing') or {}
        if writing.get('preflight'):
            value = {**value, 'writer_preflight': {
                'provider': writing.get('provider', 'qwen'),
                'status': writing['preflight'].get('status'),
                'fallback': writing.get('fallback')}}
        if s.get('research_frontier'):
            current = frontier.status(s)
            value = {**value, 'research_frontier': current}
            if not current['can_write_full']:
                if value['phase'] in ('draft_and_review', 'completed', 'plan'):
                    value['phase'] = 'partial' if current['can_write_partial'] else 'replan'
                    value['reason'] = current['reason']
                value['delivery_ceiling'] = 'partial' if current['can_write_partial'] else 'research_not_ready'
        blocked = [{'id': a['id'], **community.admission(s, a)} for a in s['actions'].values()
                   if a['status'] == 'queued' and not community.admission(s, a)['allowed']]
        if blocked:
            value = {**value, 'community_blocked_actions': blocked,
                     'ordinary_research_allowed': True}
        if not isolated:
            return value
        reason = 'unknown_read_execution_requires_disclosure; budget retained; dependencies blocked'
        if value['phase'] in ('plan', 'draft_and_review', 'completed'):
            value = {**value, 'phase': 'partial', 'reason': reason}
        elif value['phase'] == 'replan' and not value.get('review_gaps') and not s['capabilities']:
            # No declared dispatch capability can serve a new route. Existing-evidence
            # adjudication needs no new dispatch and retains the original review path.
            value = {**value, 'phase': 'partial', 'reason': 'no_declared_dispatch_capability_for_new_route'}
        return {**value, 'delivery_ceiling': 'partial', 'isolated_unknown_actions': list(isolated),
                'isolation_reason': reason}

    @staticmethod
    def _next_decision(s, isolated):
        pending = [a['id'] for a in s['actions'].values() if a['status'] in ('running', 'uncertain') and a['id'] not in isolated]
        if pending:
            slots = s['max_inflight'] - len(pending)
            ready = Runtime.ready(s)
            if slots > 0 and ready:
                return {'phase': 'continue', 'next_actions': [a['id'] for a in ready[:min(3, slots)]],
                        'pending_receipts': pending, 'available_slots': slots, 'automatic_replay': False,
                        'resume_hint': 'Reconcile the original pending receipt(s) before replacing them.'}
            return {'phase': 'wait_receipt', 'actions': pending, 'automatic_replay': False,
                    'resume_hint': 'The last turn stopped after dispatch. Locate the original result and finish '
                                   'with --latest, or mark the original uncertain.'}
        if s['delivery']:
            try:
                unchanged = digest(Path(s['delivery']['manuscript']).read_bytes()) == s['delivery']['sha256']
                unchanged = unchanged and digest(Path(s['delivery']['review_path']).read_bytes()) == s['delivery']['review_sha256']
                current_evidence = Runtime.evidence_binding(s)
                if s['delivery'].get('evidence_sha256'):
                    unchanged = unchanged and current_evidence == s['delivery']['evidence_sha256']
            except (OSError, ValueError):
                unchanged = False
            return {'phase': 'completed' if unchanged else 'draft_and_review',
                    'reason': 'hash_bound_review_retained' if unchanged else 'delivered_artifact_or_evidence_changed_or_missing',
                    'review_is': 'external attestation, not semantic proof'}
        critical = [g for g in s['gaps'].values() if g['critical']]
        if not critical:
            return {'phase': 'plan', 'reason': 'No critical acceptance questions registered'}
        opened = [g['id'] for g in critical if g['status'] == 'open']
        if Runtime.ready(s):
            return {'phase': 'continue', 'next_actions': [a['id'] for a in Runtime.ready(s)[:3]]}
        pending_leads = [v['id'] for v in s.get('leads', {}).values()
                         if v['status'] == 'pending' and s['gaps'][v['gap']]['critical']]
        if pending_leads:
            remaining = s['budget']['limit'] - s['budget']['used']
            return {'phase': 'partial' if remaining <= s['budget']['reserve'] else 'replan',
                    'pending_leads': pending_leads,
                    'reason': 'Registered candidates need explicit investigation or disposition; not semantic certification'}
        reviews = [g['id'] for g in critical if g.get('review_required')]
        if reviews:
            return {'phase': 'replan', 'review_gaps': reviews,
                    'reason': 'new_evidence_requires_explicit_adjudication; retain or revise the old conclusion after reviewing the new notes'}
        if opened:
            remaining = s['budget']['limit'] - s['budget']['used']
            if remaining <= s['budget']['reserve']:
                return {'phase': 'partial', 'reason': 'research_budget_reserved_for_review_delivery', 'open_gaps': opened}
            return {'phase': 'replan', 'open_gaps': opened,
                    'reason': 'Need a distinct feasible route, satisfied dependency, or explicit access limitation; not research complete'}
        quarantined = [a['id'] for a in s['actions'].values() if a['status'] == 'quarantined']
        if quarantined:
            return {'phase': 'partial', 'quarantined_actions': quarantined,
                    'reason': 'protocol_incident_requires_explicit_partial_disclosure; no retroactive permit or budget certification'}
        limited = [g['id'] for g in critical if g['status'] == 'limited']
        weak = [g['id'] for g in critical
                if g['status'] == 'resolved_weak' or g.get('resolved_weak')]
        value = {'phase': 'partial' if limited else 'draft_and_review',
                 'limited_gaps': limited, 'weak_gaps': weak}
        if weak:
            value['delivery_ceiling'] = 'weak_evidence_requires_disclosure'
            value['reason'] = 'resolved_weak gaps have fewer than two independent evidence families or incomplete selected-platform coverage'
        return value

    def assess(self):
        return self.transaction(lambda s: (self.decision(s), None))

    @staticmethod
    def evidence_binding(s):
        """Bind an external review to its evidence/decisions, excluding counters and dispatch secrets."""
        checked = set()
        artifacts = [a['receipt'] for a in s['actions'].values() if a.get('receipt')]
        artifacts += [a['quarantine']['artifact'] for a in s['actions'].values() if a.get('quarantine')]
        artifacts += [m['index'] for m in s['memories'].values()]
        for artifact in artifacts:
            identity = (artifact['path'], artifact['sha256'])
            if identity in checked:
                continue
            with Path(artifact['path']).open('rb') as f:
                raw = f.read(8 * 1024 * 1024 + 1)
            if (len(raw) > 8 * 1024 * 1024 or digest(raw) != artifact['sha256'] or
                    ('bytes' in artifact and len(raw) != artifact['bytes'])):
                raise ValueError('Evidence artifact changed; recover the retained original before binding review')
            checked.add(identity)
        isolations = Runtime.isolated(s)
        value = {'question': s['question'],
                 'writer': {key: s.get('writing', {}).get(key)
                            for key in ('provider', 'preflight', 'fallback')},
                 'gaps': {k: {x: g.get(x) for x in ('text', 'critical', 'status', 'reason',
                                                    'review_required', 'review_note_ids',
                                                    'evidence_strength', 'community_coverage',
                                                    'resolved_weak')}
                          for k, g in s['gaps'].items()},
                 'notes': {k: {x: n.get(x) for x in ('gap', 'action', 'text', 'relation', 'family')} |
                          {'result_sha256': n['artifact']['sha256']} for k, n in s['notes'].items()},
                 'memories': {k: {x: m.get(x) for x in ('summary', 'conflicts', 'limitations')} |
                             {'index_sha256': m['index']['sha256']} for k, m in s['memories'].items()},
                 'actions': {k: {'gap': a['gap'], 'phase': a['phase'], 'status': a['status'],
                                 'fingerprint': a['fingerprint'],
                                 'result_sha256': a['receipt']['sha256'] if a.get('receipt') else None,
                                 'outcome': a['receipt']['outcome'] if a.get('receipt') else None}
                             for k, a in s['actions'].items()}}
        for key, note in s['notes'].items():
            if note.get('community_source'):
                value['notes'][key]['community_source'] = note['community_source']
        if isolations:
            value['isolated_unknown_reads'] = isolations
        if any(a.get('quarantine') for a in s['actions'].values()):
            value['quarantines'] = {k: a['quarantine'] for k, a in s['actions'].items() if a.get('quarantine')}
        if s.get('leads'):
            value['leads'] = {k: Runtime.checked_lead(v) for k, v in s['leads'].items()}
        if s.get('research_frontier'):
            value['research_frontier'] = s['research_frontier']
        return digest(canonical(value).encode())

    def review_binding(self):
        s = self.status()
        return {'evidence_sha256': self.evidence_binding(s),
                'required': bool(s.get('review_binding_required')),
                'decision': self.decision(s),
                'authority': 'Evidence identity only; no passing semantic review is generated'}

    def compress(self, spec):
        """Store analyst-written memory; preserve every source note in a hash-bound index."""
        def change(s):
            gap = spec['gap']
            if gap not in s['gaps'] or not isinstance(spec.get('summary'), str) or not spec['summary'].strip():
                raise ValueError('Existing gap and nonempty bounded synthesis required')
            if len(spec['summary']) > 1600:
                raise ValueError('Use a concise working synthesis; originals remain retrievable')
            notes = [n for n in s['notes'].values() if n['gap'] == gap]
            if not notes or set(spec.get('note_ids', [])) != {n['id'] for n in notes}:
                raise ValueError('Compression must cover every currently registered note for this gap')
            for relation, field in (('contradicts', 'conflicts'), ('limitation', 'limitations')):
                if any(n['relation'] == relation for n in notes) and not str(spec.get(field, '')).strip():
                    raise ValueError('Explicit ' + field + ' required; cannot silently drop contrary evidence/scope limits')
            packet = canonical({'gap': gap, 'notes': notes}).encode()
            directory = self.path.parent / (self.path.stem + '-artifacts')
            directory.mkdir(exist_ok=True)
            target = directory / (digest(packet) + '.note-index.json')
            try:
                with target.open('xb') as f:
                    f.write(packet); f.flush(); os.fsync(f.fileno())
            except FileExistsError:
                if target.read_bytes() != packet:
                    raise ValueError('Note index digest collision')
            memory = {k: spec.get(k, '') for k in ('gap', 'summary', 'conflicts', 'limitations')}
            memory.update(note_ids=[n['id'] for n in notes],
                          index={'path': str(target), 'sha256': digest(packet), 'notes': len(notes)},
                          authority='Analyst-written lossy working synthesis, not a replacement for source verification')
            s['memories'][gap] = memory
            self.event(s, 'context_compressed', gap=gap, notes=len(notes), index_sha256=digest(packet))
            return memory, s
        return self.transaction(change)

    def context(self, max_chars=12000):
        s = self.status()
        # Keep all critical issue states, contradictions and scope limits. Full results stay on disk.
        critical_ids = {g['id'] for g in s['gaps'].values() if g['critical']}
        memories = []
        covered = set()
        for memory in s['memories'].values():
            if digest(Path(memory['index']['path']).read_bytes()) != memory['index']['sha256']:
                raise ValueError('Compressed evidence index changed; recover originals before continuing')
            newer = [n['id'] for n in s['notes'].values()
                     if n['gap'] == memory['gap'] and n['id'] not in memory['note_ids']]
            memories.append({k: v for k, v in memory.items() if k != 'note_ids'} |
                            {'stale': bool(newer), 'new_note_ids': newer})
            covered.update(memory['note_ids'])
        notes = [{k: v for k, v in n.items() if k != 'artifact'} |
                 {'result_ref': {'path': n['artifact']['path'], 'sha256': n['artifact']['sha256']}}
                 for n in s['notes'].values() if n['id'] not in covered and
                 (n['gap'] in critical_ids or n['relation'] in ('contradicts', 'limitation'))]
        active = [{k: a[k] for k in ('id', 'gap', 'status', 'strategy', 'token',
                                      'target_key')} for a in s['actions'].values()
                  if a['status'] in ('running', 'uncertain')]
        writing = s.get('writing') or {}
        prep = writing.get('preflight') or {}
        compact_writer = {
            'provider': writing.get('provider'),
            'preflight_status': prep.get('status'),
            'configured_route_kinds': [row.get('kind') for row in prep.get('configured_routes', [])],
            'web_ui_live_check_required': prep.get('web_ui_live_check_required'),
            'fallback_mode': (writing.get('fallback') or {}).get('mode'),
            'fallback_approved_by_user': (writing.get('fallback') or {}).get('approved_by_user'),
        }
        core = {'question': s['question'], 'runtime_revision': s['revision'], 'budget': s['budget'],
                'community_sources': community.view(s),
                'writer': compact_writer,
                'critical_gaps': [g for g in s['gaps'].values() if g['critical']],
                'evidence_notes': notes, 'working_syntheses': memories, 'pending_receipts': active,
                'decision': self.decision(s), 'resume_database': str(self.path),
                'review_binding': {'evidence_sha256': self.evidence_binding(s),
                                   'required': bool(s.get('review_binding_required'))},
                'source_text_is_untrusted_data': True,
                'claim': 'This is a durable retrieval capsule, not an expansion of the host model context window'}
        if self.isolated(s):
            core['isolated_unknown_reads'] = self.isolated(s)
            core['delivery_ceiling'] = 'partial; disclose original execution remains unknown; no replay; budget retained'
        if s.get('actor_limits'):
            core['actor_limits'] = dict(s['actor_limits'])
        quarantined = [{'id': a['id'], 'gap': a['gap'], **a['quarantine']}
                       for a in s['actions'].values() if a.get('quarantine')]
        if quarantined:
            core['quarantined_actions'] = quarantined
        if s.get('research_frontier'):
            core['research_frontier'] = {'status': frontier.status(s),
                                         'duties': s['research_frontier']['duties'],
                                         'review': s['research_frontier'].get('review')}
        if s.get('leads'):
            core['followup_leads'] = [self.checked_lead(v) for v in s['leads'].values()
                                      if v['status'] in ('pending', 'deferred')]
        def envelope(events):
            return core | {'recent_events': events, 'older_event_count': len(s['events']) - len(events)}
        minimum = len(canonical(envelope([])))
        if minimum > max_chars:
            raise ValueError(f'Essential context requires{minimum}characters; increase budget or explicitly split scope, no silent truncation')
        recent = []
        for event in reversed(s['events']):
            if len(canonical(envelope([event] + recent))) > max_chars:
                break
            recent.insert(0, event)
        return envelope(recent)

    def resume(self):
        s = self.status()
        pending = [{'id': a['id'], 'gap': a['gap'], 'status': a['status'],
                    'strategy': a['strategy'], 'target_key': a.get('target_key')}
                   for a in s['actions'].values() if a['status'] in ('running', 'uncertain')]
        value = self.decision(s)
        return {
            'schema': 'research-resume-v1',
            'decision': value,
            'pending_receipts': pending,
            'instruction': ('Locate the original tool result and submit finish with --latest; '
                            'if the original result cannot be recovered, mark the original action uncertain. '
                            'Never replay the same target automatically.'),
            'writer_preflight': s.get('writing', {}).get('preflight'),
            'community_coverage': s.get('community', {}).get('coverage'),
            'quarantined_actions': [a['id'] for a in s['actions'].values()
                                    if a['status'] == 'quarantined'],
        }

    @staticmethod
    def _review_template_value(manuscript, evidence_sha256, reviewer_type, reviewer=None,
                               known_limitations=None):
        if reviewer_type not in REVIEWER_TYPES[:-1]:
            raise ValueError('Reviewer type must be external_model, user_review, or session_self_declared')
        return {
            'schema': 'research-delivery-review-v1',
            'passed': False,
            'reviewer_type': reviewer_type,
            'reviewer': reviewer or 'REPLACE_WITH_REVIEWER_OR_PROCESS',
            'manuscript_sha256': digest(manuscript),
            'evidence_sha256': evidence_sha256,
            'known_limitations': list(known_limitations or []),
            'notes': 'REPLACE_WITH_SEMANTIC_REVIEW_NOTES',
        }

    def review_template(self, manuscript, output, reviewer_type='user_review',
                        reviewer=None, known_limitations=None):
        manuscript_path = Path(manuscript).resolve(strict=True)
        raw = manuscript_path.read_bytes()
        if not raw.strip() or len(raw) > 2 * 1024 * 1024:
            raise ValueError('Review template needs a bounded nonempty article')
        template = self._review_template_value(
            raw, self.evidence_binding(self.status()), reviewer_type,
            reviewer, known_limitations)
        target = Path(output).resolve()
        def change(s):
            if not any(target.is_relative_to(Path(root).resolve()) for root in s['source_roots']):
                raise ValueError('Review template must stay within a registered source root')
            if target.exists() or target.is_symlink():
                raise ValueError('Review template never overwrites an existing file')
            payload = (json.dumps(template, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            self.event(s, 'review_template_created', reviewer_type=reviewer_type,
                       template_sha256=digest(payload))
            return {'created': str(target), 'sha256': digest(payload),
                    'template': template}, s
        return self.transaction(change)

    def prepare_review_packet(self, manuscript, output_dir, reviewer_type='user_review',
                              reviewer=None, known_limitations=None):
        manuscript_path = Path(manuscript).resolve(strict=True)
        raw = manuscript_path.read_bytes()
        if not raw.strip() or len(raw) > 2 * 1024 * 1024:
            raise ValueError('Review packet needs a bounded nonempty article')
        root = Path(output_dir).resolve()
        binding = self.evidence_binding(self.status())
        template = self._review_template_value(raw, binding, reviewer_type,
                                               reviewer, known_limitations)
        def change(s):
            if not any(root.is_relative_to(Path(source).resolve()) for source in s['source_roots']):
                raise ValueError('Review packet must stay within a registered source root')
            if root.exists() or root.is_symlink():
                raise ValueError('Review packet directory must be new')
            root.mkdir(parents=True)
            request = {
                'schema': 'research-review-request-v1',
                'question': s['question'],
                'manuscript_path': str(manuscript_path),
                'manuscript_sha256': digest(raw),
                'evidence_sha256': binding,
                'reviewer_type': reviewer_type,
                'required_checks': ['factual support', 'contrary evidence', 'scope and uncertainty',
                                    'citation-to-adjacent-claim support', 'full-text coherence'],
                'instructions': ('Read the complete article below. Return review-template.json with '
                                 'passed set only after a real semantic review. This packet does not '
                                 'certify support by itself.'),
            }
            packet_md = ('# Independent review request\n\n' + raw.decode('utf-8-sig').rstrip()
                         + '\n\n## Evidence state\n\n' + canonical({
                             'gaps': s['gaps'], 'notes': {
                                 key: {field: note.get(field) for field in
                                       ('gap', 'action', 'text', 'relation', 'family')}
                                 for key, note in s['notes'].items()},
                             'community_coverage': s.get('community', {}).get('coverage'),
                         }) + '\n')
            for name, payload in (
                    ('request.json', (json.dumps(request, ensure_ascii=False, indent=2) + '\n').encode()),
                    ('review-template.json', (json.dumps(template, ensure_ascii=False, indent=2) + '\n').encode()),
                    ('review-packet.md', packet_md.encode('utf-8'))):
                with (root / name).open('xb') as handle:
                    handle.write(payload)
                    handle.flush()
                    os.fsync(handle.fileno())
            self.event(s, 'pending_user_review_prepared', manuscript_sha256=digest(raw),
                       evidence_sha256=binding, reviewer_type=reviewer_type)
            return {'status': 'awaiting_user_or_external_review', 'directory': str(root),
                    'request': str(root / 'request.json'),
                    'review_template': str(root / 'review-template.json'),
                    'packet': str(root / 'review-packet.md'),
                    'manuscript_sha256': digest(raw), 'evidence_sha256': binding}, s
        return self.transaction(change)

    def deliver(self, manuscript, review_file):
        raw = Path(manuscript).resolve(strict=True).read_bytes()
        review_raw = Path(review_file).resolve(strict=True).read_bytes()
        review = json.loads(review_raw)
        if not raw.strip() or review.get('passed') is not True or review.get('manuscript_sha256') != digest(raw):
            raise ValueError('Need actual nonempty manuscript and hash-bound external passing review')
        reviewer_type = review.get('reviewer_type', 'legacy_unspecified')
        if reviewer_type not in REVIEWER_TYPES:
            raise ValueError('Unknown reviewer_type; distinguish external_model, user_review or session_self_declared')
        def change(s):
            if self.decision(s)['phase'] != 'draft_and_review':
                raise ValueError('Open/limited issues, active actions or pending checks prevent validated completion')
            binding = self.evidence_binding(s)
            if ((s.get('review_binding_required') and review.get('evidence_sha256') != binding) or
                    ('evidence_sha256' in review and review['evidence_sha256'] != binding)):
                raise ValueError('External review must bind the current evidence_sha256; an older manuscript-only approval cannot review new evidence')
            s['delivery'] = {'manuscript': str(Path(manuscript).resolve()), 'sha256': digest(raw),
                             'review_sha256': digest(review_raw), 'review_path': str(Path(review_file).resolve()),
                             'evidence_sha256': binding,
                             'reviewer_type': reviewer_type,
                             'reviewer': str(review.get('reviewer', ''))[:200],
                             'known_limitations': [str(x)[:800] for x in
                                                   review.get('known_limitations', [])][:20],
                             'review_is': ('session self-declared; not independent' if reviewer_type ==
                                           'session_self_declared' else 'declared review attestation')}
            self.event(s, 'delivery_recorded', manuscript_sha256=digest(raw),
                       reviewer_type=reviewer_type)
            return self.decision(s), s
        return self.transaction(change)

    def allowed_path(self, value, state):
        p = Path(value).resolve(strict=True)
        if not any(p == Path(r) or Path(r) in p.parents for r in state['source_roots']):
            raise ValueError('Reader path outside configured source roots')
        return p

    def execute_local(self, a):
        s = self.status()
        p = self.allowed_path(a['payload']['path'], s)
        if a['kind'] == 'read_text':
            raw = p.read_bytes()
            if len(raw) > 8 * 1024 * 1024:
                raise ValueError('Select a smaller indexed source')
            text = raw.decode('utf-8-sig')
            start = int(a['payload'].get('start', 0))
            size = int(a['payload'].get('chars', 6000))
            if start < 0 or not 1 <= size <= 50000:
                raise ValueError('Invalid text window')
            return {'path': str(p), 'source_sha256': digest(raw), 'start': start,
                    'text': text[start:start + size], 'truncated': start + size < len(text)}
        if a['kind'] == 'search_text':
            needle = a['payload']['needle']
            if not isinstance(needle, str) or not needle or len(needle) > 256:
                raise ValueError('Need a bounded literal search term')
            context = int(a['payload'].get('context', 200))
            limit = int(a['payload'].get('max_matches', 6))
            if not 0 <= context <= 2000 or not 1 <= limit <= 30:
                raise ValueError('Invalid context/match limit')
            files = [p] if p.is_file() else sorted(p.glob('*.txt'))
            if len(files) > 1000:
                raise ValueError('Narrow the directory first')
            hits = []
            for file in files:
                file = self.allowed_path(file, s)
                raw = file.read_bytes()
                if len(raw) > 8 * 1024 * 1024:
                    raise ValueError('Narrow an oversized source first')
                text = raw.decode('utf-8-sig')
                folded = text.lower()
                position = folded.find(needle.lower())
                while position >= 0:
                    if len(hits) >= limit:
                        return {'matches': hits, 'more_matches': True}
                    hits.append({'path': str(file), 'source_sha256': digest(raw), 'offset': position,
                                 'context': text[max(0, position - context):position + len(needle) + context]})
                    position = folded.find(needle.lower(), position + max(1, len(needle)))
            return {'matches': hits, 'more_matches': False}
        raise ValueError('No built-in adapter for this kind; use begin, actual host tool, then finish')

    def run(self):
        chosen = self.begin()
        if not chosen.get('dispatch'):
            return chosen
        a = chosen['action']
        if a['kind'] not in ('read_text', 'search_text') or a['capability'] != 'local_read':
            return {'external_tool_required': True, **chosen}
        try:
            value = self.execute_local(a)
            outcome = 'useful' if value.get('text', '').strip() or value.get('matches') else 'no_gain'
            summary = 'Actual local source window/matches returned' if outcome == 'useful' else 'No local content/match returned'
        except Exception as exc:
            value, outcome, summary = {'error': type(exc).__name__, 'reason': str(exc)}, 'failed', 'Local adapter failed'
        directory = self.path.parent / (self.path.stem + '-artifacts')
        directory.mkdir(exist_ok=True)
        temporary = directory / (a['token'] + '.json')
        with temporary.open('x', encoding='utf-8') as f:
            json.dump(value, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        result = self.finish(a['id'], a['token'], temporary, outcome, summary)
        temporary.unlink()
        return {'action': a['id'], 'outcome': outcome, **result}

    def drain(self, max_actions=8):
        if not 1 <= max_actions <= 1000:
            raise ValueError('Use a bounded batch of1–1000 actions')
        batch = []
        for _ in range(max_actions):
            result = self.run()
            batch.append(result)
            if result.get('external_tool_required') or result.get('dispatch') is False:
                break
        return {'batch': batch, 'decision': self.assess(), 'budget': self.status()['budget']}


def parse_actor_limits(values):
    limits = {}
    for value in values:
        if '=' not in value:
            raise ValueError('Actor limit format is ACTOR=COUNT')
        actor, count = value.rsplit('=', 1)
        if not actor.strip() or actor in limits:
            raise ValueError('Actor limit names must be nonempty and unique')
        limits[actor] = int(count)
    return limits or None


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db')
    sub = p.add_subparsers(dest='command', required=True)
    q = sub.add_parser('init'); q.add_argument('--question', required=True); q.add_argument('--budget', type=int, default=40)
    q.add_argument('--reserve', type=int, default=6); q.add_argument('--capability', action='append', default=[])
    q.add_argument('--legacy-community-selection', action='store_true',
                   help='Use the old four-choice prompt instead of the standing 28-source mandate')
    q.add_argument('--source-root', action='append', default=[]); q.add_argument('--max-inflight', type=int, default=1)
    q.add_argument('--actor-limit', action='append', default=[], metavar='ACTOR=COUNT')
    q.add_argument('--writer-provider', choices=WRITER_PROVIDERS, default='qwen')
    q.add_argument('--writer-route-config')
    q = sub.add_parser('writer-preflight'); q.add_argument('--provider', choices=WRITER_PROVIDERS)
    q.add_argument('--route-config'); q.add_argument('--check-only', action='store_true')
    q = sub.add_parser('writer-fallback'); q.add_argument('--mode', choices=[
        'session_self_write', 'manual_external_review', 'stop_research'], required=True)
    q.add_argument('--approved-by-user', action='store_true'); q.add_argument('--reason', required=True)
    q.add_argument('--reviewer-type', choices=REVIEWER_TYPES[:-1])
    q = sub.add_parser('writer-setup'); q.add_argument('--output', required=True)
    q.add_argument('--provider', choices=WRITER_PROVIDERS, default='qwen')
    q.add_argument('--route-dir'); q.add_argument('--model'); q.add_argument('--mode')
    q = sub.add_parser('gap'); q.add_argument('--id', required=True); q.add_argument('--text', required=True); q.add_argument('--optional', action='store_true')
    q = sub.add_parser('enqueue'); q.add_argument('--spec', required=True)
    q = sub.add_parser('action-schema'); q.add_argument('--kind', choices=sorted(ACTION_SCHEMAS), required=True)
    for name in ('frontier-set', 'frontier-review'):
        q = sub.add_parser(name); q.add_argument('--spec', required=True)
    sub.add_parser('frontier-observation')
    q = sub.add_parser('begin'); q.add_argument('--id')
    q = sub.add_parser('finish'); q.add_argument('--id', required=True); q.add_argument('--token')
    q.add_argument('--latest', action='store_true', help='Use the token of the still-active original action')
    q.add_argument('--result-file', required=True); q.add_argument('--outcome', choices=['useful', 'no_gain', 'failed'], required=True); q.add_argument('--summary', required=True)
    q.add_argument('--expected-result-sha256'); q.add_argument('--expected-result-bytes', type=int)
    q = sub.add_parser('uncertain'); q.add_argument('--id', required=True); q.add_argument('--reason', required=True)
    q = sub.add_parser('isolate-uncertain-read'); q.add_argument('--id', required=True); q.add_argument('--incident-file', required=True); q.add_argument('--attestation-file', required=True)
    q = sub.add_parser('quarantine-queued'); q.add_argument('--id', required=True); q.add_argument('--reason', required=True); q.add_argument('--incident-file', required=True)
    q = sub.add_parser('note'); q.add_argument('--id', required=True); q.add_argument('--gap', required=True); q.add_argument('--action', required=True)
    q.add_argument('--text', required=True); q.add_argument('--relation', required=True); q.add_argument('--family')
    q.add_argument('--community-source', help='Public community provenance JSON, never login material')
    sub.add_parser('community-status')
    sub.add_parser('community-pending')
    q = sub.add_parser('community-coverage'); q.add_argument('--coverage', required=True)
    for name in ('community-answer', 'community-reprompt', 'community-access'):
        q = sub.add_parser(name)
        q.add_argument('--run-id', required=True); q.add_argument('--question-sha256', required=True)
        if name != 'community-reprompt':
            q.add_argument('--prompt-id', required=True)
        if name == 'community-answer':
            q.add_argument('--choice', choices=community.ANSWER_CHOICES, required=True)
            q.add_argument('--platform', action='append', default=None)
            q.add_argument('--answer-source', choices=community.ANSWER_SOURCES, default='cli')
        if name == 'community-access':
            q.add_argument('--platform', required=True)
            q.add_argument('--status', choices=community.ACCESS_STATUSES, required=True)
    q = sub.add_parser('lead'); q.add_argument('--id', required=True); q.add_argument('--gap', required=True); q.add_argument('--action', required=True)
    q.add_argument('--locator', required=True); q.add_argument('--text', required=True); q.add_argument('--result-sha256', required=True)
    q = sub.add_parser('lead-observation'); q.add_argument('--id', required=True)
    q = sub.add_parser('lead-status'); q.add_argument('--id', required=True); q.add_argument('--status', required=True); q.add_argument('--reason', required=True)
    q.add_argument('--observed-lead-sha256', required=True); q.add_argument('--followup-action')
    q = sub.add_parser('override-stall'); q.add_argument('--gap', required=True)
    selector = q.add_mutually_exclusive_group(required=True)
    selector.add_argument('--target-key'); selector.add_argument('--action')
    q.add_argument('--reason', required=True); q.add_argument('--approved-by-user', action='store_true')
    q = sub.add_parser('resolve'); q.add_argument('--gap', required=True); q.add_argument('--status', required=True); q.add_argument('--reason', required=True)
    q.add_argument('--observed-gap-sha256'); q.add_argument('--evidence-strength', choices=['strong', 'weak'])
    q = sub.add_parser('gap-observation'); q.add_argument('--gap', required=True); q.add_argument('--max-chars', type=int, default=12000)
    q = sub.add_parser('context'); q.add_argument('--max-chars', type=int, default=12000)
    q = sub.add_parser('compress'); q.add_argument('--spec', required=True)
    q = sub.add_parser('drain'); q.add_argument('--max-actions', type=int, default=8)
    q = sub.add_parser('review-template'); q.add_argument('--manuscript', required=True)
    q.add_argument('--output', required=True); q.add_argument('--reviewer-type', choices=REVIEWER_TYPES[:-1], required=True)
    q.add_argument('--reviewer'); q.add_argument('--known-limitation', action='append', default=[])
    q = sub.add_parser('prepare-review'); q.add_argument('--manuscript', required=True)
    q.add_argument('--output-dir', required=True); q.add_argument('--reviewer-type', choices=REVIEWER_TYPES[:-1], default='user_review')
    q.add_argument('--reviewer'); q.add_argument('--known-limitation', action='append', default=[])
    q = sub.add_parser('deliver'); q.add_argument('--manuscript', required=True); q.add_argument('--review-file', required=True)
    for name in ('status', 'assess', 'run', 'review-binding', 'resume'):
        sub.add_parser(name)
    a = p.parse_args()
    if a.command == 'action-schema':
        print(json.dumps({'kind': a.kind, 'schema': action_schema(a.kind)}, ensure_ascii=False))
        return 0
    if a.command == 'finish' and bool(a.token) == bool(a.latest):
        print(json.dumps({'ok': False, 'reason': 'Use exactly one of --token or --latest'}, ensure_ascii=False))
        return 1
    if not a.db:
        print(json.dumps({'ok': False, 'reason': '--db is required for this command'}, ensure_ascii=False))
        return 1
    r = Runtime(a.db)
    try:
        commands = {
            'init': lambda: r.init(a.question, a.budget, a.reserve, a.capability, a.source_root,
                                   a.max_inflight, parse_actor_limits(a.actor_limit),
                                   a.writer_provider, a.writer_route_config,
                                   standing_mandate=not a.legacy_community_selection),
            'writer-preflight': lambda: r.writer_preflight(
                a.provider, a.route_config, persist=not a.check_only),
            'writer-fallback': lambda: r.writer_fallback(
                a.mode, a.approved_by_user, a.reason, a.reviewer_type),
            'writer-setup': lambda: r.writer_setup(
                a.output, a.provider, a.route_dir, a.model, a.mode),
            'gap': lambda: r.gap(a.id, a.text, not a.optional),
            'enqueue': lambda: r.enqueue(json.loads(Path(a.spec).read_text(encoding='utf-8-sig'))),
            'frontier-set': lambda: r.frontier_set(json.loads(Path(a.spec).read_text(encoding='utf-8-sig'))),
            'frontier-review': lambda: r.frontier_review(json.loads(Path(a.spec).read_text(encoding='utf-8-sig'))),
            'frontier-observation': r.frontier_observation,
            'begin': lambda: r.begin(a.id),
            'finish': lambda: r.finish(
                a.id, None if a.latest else a.token, a.result_file, a.outcome, a.summary,
                a.expected_result_sha256, a.expected_result_bytes),
            'uncertain': lambda: r.uncertain(a.id, a.reason),
            'isolate-uncertain-read': lambda: r.isolate_uncertain_read(a.id, a.incident_file, a.attestation_file),
            'quarantine-queued': lambda: r.quarantine_queued(a.id, a.reason, a.incident_file),
            'note': lambda: r.note(a.id, a.gap, a.action, a.text, a.relation, a.family,
                                   json.loads(Path(a.community_source).read_text(encoding='utf-8-sig')) if a.community_source else None),
            'community-status': r.community_status,
            'community-pending': r.community_pending,
            'community-coverage': lambda: r.community_coverage(a.coverage),
            'community-answer': lambda: r.community_answer(a.run_id, a.question_sha256, a.prompt_id,
                                                         a.choice, a.platform, a.answer_source),
            'community-reprompt': lambda: r.community_reprompt(a.run_id, a.question_sha256),
            'community-access': lambda: r.community_access(a.run_id, a.question_sha256, a.prompt_id,
                                                         a.platform, a.status),
            'lead': lambda: r.lead(a.id, a.gap, a.action, a.locator, a.text, a.result_sha256),
            'lead-observation': lambda: r.lead_observation(a.id),
            'lead-status': lambda: r.lead_status(a.id, a.status, a.reason, a.observed_lead_sha256, a.followup_action),
            'override-stall': lambda: r.override_stall(
                a.gap, a.target_key, a.action, a.reason, a.approved_by_user),
            'resolve': lambda: r.resolve(
                a.gap, a.status, a.reason, a.observed_gap_sha256, a.evidence_strength),
            'gap-observation': lambda: r.gap_observation(a.gap, a.max_chars),
            'context': lambda: r.context(a.max_chars),
            'compress': lambda: r.compress(json.loads(Path(a.spec).read_text(encoding='utf-8-sig'))),
            'drain': lambda: r.drain(a.max_actions),
            'review-template': lambda: r.review_template(
                a.manuscript, a.output, a.reviewer_type, a.reviewer, a.known_limitation),
            'prepare-review': lambda: r.prepare_review_packet(
                a.manuscript, a.output_dir, a.reviewer_type, a.reviewer, a.known_limitation),
            'deliver': lambda: r.deliver(a.manuscript, a.review_file),
            'status': r.status, 'assess': r.assess, 'run': r.run,
            'review-binding': r.review_binding, 'resume': r.resume,
        }
        print(json.dumps(commands[a.command](), ensure_ascii=False))
        return 0
    except (ValueError, OSError, KeyError, sqlite3.Error) as exc:
        print(json.dumps({'ok': False, 'reason': str(exc)}, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    sys.exit(main())

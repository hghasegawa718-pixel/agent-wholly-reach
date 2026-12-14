"""Check current selected-platform search receipts and honest reading gaps.

Local, read-only, standard-library checker. It verifies saved records and byte
bindings, not tool-origin authenticity, relevance, truth, or sufficient research.
It never searches, retries, logs in, or grants permission to any platform.
"""
from __future__ import annotations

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
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import research_community as community
from research_social_search import state_from_db


SCHEMA = 'research-community-coverage-v1'
RESTRICTED = {'login_required', 'captcha', 'robots', 'access_denied',
              'safety_restricted', 'rate_limited', 'unavailable', 'network_error'}
OPERATIONS = {'search', 'mixed_search_restricted', 'original', 'comments', 'access'}
READ_LEVELS = {'original_text', 'video_transcript', 'caption'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def timestamp(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        result = float(value)
        if math.isfinite(result):
            return result
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is not None:
            return parsed.timestamp()
    raise ValueError('Use a timestamp with timezone or numeric Unix seconds')


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def artifact(base, reference):
    if not isinstance(reference, dict) or not nonempty(reference.get('path')):
        raise ValueError('Actual return artifact path and SHA256 required')
    path = (base / reference['path']).resolve(strict=True)
    if not path.is_relative_to(base):
        raise ValueError('Return artifact must stay within the coverage file directory')
    with path.open('rb') as stream:
        raw = stream.read(8 * 1024 * 1024 + 1)
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError('Return artifact exceeds 8 MiB; retain raw separately and reference a bounded actual extract')
    if not raw or sha(raw) != reference.get('sha256'):
        raise ValueError('Return artifact is empty or SHA256 does not match')
    text = raw.decode('utf-8-sig')
    try:
        payload = json.loads(text)
    except ValueError:
        payload = None
    searchable = text + '\n' + '\n'.join(strings(payload))
    return raw, payload, searchable


def return_children(payload):
    """Inspect structures and JSON serialized in known return fields only."""
    for key, value in payload.items():
        if isinstance(value, (dict, list)):
            yield value
        elif key in ('raw', 'raw_return') and isinstance(value, str):
            try:
                decoded = json.loads(value)
            except ValueError:
                continue  # Ordinary prose is never guessed to be a typed return.
            if isinstance(decoded, (dict, list)):
                yield decoded


def plan_or_metadata(payload):
    """Recognize our existing nonexecuting plans/metadata receipts."""
    if isinstance(payload, dict):
        schema = payload.get('schema', '')
        if schema in ('social-search-plan-v1', 'social-public-read-v1'):
            return True
        if payload.get('status') in ('planned_not_executed', 'needs_terms', 'needs_new_alias_or_language'):
            return True
        if payload.get('evidence_level') in ('metadata_only', 'video_metadata'):
            return True
        if isinstance(payload.get('tools'), list) and any(
                isinstance(t, dict) and 'inputSchema' in t for t in payload['tools']):
            return True
        return any(plan_or_metadata(v) for v in return_children(payload))
    return isinstance(payload, list) and any(plan_or_metadata(v) for v in payload)


def nontext_read_return(payload):
    """Explicit raw metadata/plan markers cannot be relabeled as post text.

    A social-public-read public_embed_text can contain real X post text, so the
    receipt schema alone does not disqualify an original-text observation.
    """
    if isinstance(payload, dict):
        if (payload.get('schema') == 'social-search-plan-v1'
                or payload.get('status') == 'planned_not_executed'
                or payload.get('evidence_level') in ('metadata_only', 'video_metadata')):
            return True
        if isinstance(payload.get('tools'), list) and any(
                isinstance(t, dict) and 'inputSchema' in t for t in payload['tools']):
            return True
        return any(nontext_read_return(v) for v in return_children(payload))
    return isinstance(payload, list) and any(nontext_read_return(v) for v in payload)


def search_arguments(platform, tool, arguments, keywords):
    """Require a keyword search, not a URL reader or an interface inventory."""
    if re.search(r'plan|tools[/_.-]?list|list[/_.-]?tools|schema|oembed|metadata|health', tool, re.I):
        raise ValueError('A plan, interface listing, or metadata reader is not an executed search')
    queries = []
    for item in arguments.get('search_query', []):
        if not isinstance(item, dict) or not nonempty(item.get('q')):
            raise ValueError('Invalid search_query record')
        queries.append(item['q'])
    for key in ('query', 'q', 'keyword'):
        if nonempty(arguments.get(key)):
            queries.append(arguments[key])
    if not queries:
        raise ValueError('Actual search arguments must contain a query/q/keyword/search_query')
    joined = '\n'.join(queries).casefold()
    if not isinstance(keywords, list) or not keywords or any(
            not nonempty(k) or k.casefold() not in joined for k in keywords):
        raise ValueError('Record actual keywords present in the submitted search query')
    targets = set(community.action_platforms({'capability': 'web', 'payload': arguments}))
    explicit = arguments.get('platform')
    if explicit is not None:
        targets.add(community.normalize_platform(explicit))
    if not targets:
        # A platform-specific connected search may take only a plain query.
        for pid in community.PLATFORM_IDS:
            if re.search(r'(?:^|[_.:/-])' + re.escape(pid) + r'(?:[_.:/-]|$)', tool, re.I):
                targets.add(pid)
    if targets != {platform}:
        raise ValueError('Search must actually target this platform separately; record its site filter, platform argument, or platform-specific tool')


def public_source(platform, url):
    if not nonempty(url) or not url.startswith(('https://', 'http://')):
        raise ValueError('A public source URL is required')
    detail = community._url_details(url)
    if detail['unsafe'] or detail['platform'] != platform:
        raise ValueError('Source URL does not identify the selected platform safely')


def returned_text(payload):
    """Known saved web return shapes; never inspect submitted arguments as output."""
    if isinstance(payload, dict):
        for key in ('raw', 'raw_return'):
            if key in payload:
                return returned_text(payload[key])
        return None
    if isinstance(payload, str):
        return payload
    if isinstance(payload, list) and all(isinstance(v, str) for v in payload):
        return '\n'.join(payload)
    return None


def restricted_source_bound(item, state, payload, raw):
    """Bind a restricted source URL to an actual saved call/return, not notes."""
    arguments = item['arguments']
    bound = False
    if isinstance(payload, dict):
        bound = (payload.get('tool') == item['tool'] and
                 payload.get('arguments', payload.get('params')) == arguments)
    if item.get('runtime_action_id'):
        action = state.get('actions', {}).get(item['runtime_action_id'], {})
        bound = bound or (action.get('payload') == arguments and action.get('capability') == 'web')
    if not bound:
        return False
    urls = []
    def call_urls(value, key=None):
        if isinstance(value, dict):
            for field, child in value.items():
                call_urls(child, field)
        elif isinstance(value, list):
            for child in value:
                call_urls(child, key)
        elif key in ('url', 'source_url', 'ref_id', 'target_url') and isinstance(value, str):
            urls.append(value)
    call_urls(arguments)
    text = returned_text(payload)
    if text is None and payload is None:
        text = raw.decode('utf-8-sig')
    if text is not None:
        urls.extend(re.findall(r'https?://[^\s<>"\')]+', text))
    source = item['source_url']
    # Canonical post URLs may precede actual public tracking parameters. Requiring
    # a delimiter avoids crediting a different post with a longer numeric ID.
    return any((candidate := url.rstrip('.,;:]}')) == source or
               candidate.startswith(source + '?') or ('?' in source and candidate.startswith(source + '&'))
               for url in urls)


def mixed_robots_attempt(item, platform, state, payload):
    """One narrow host robots format, full call bound to envelope or runtime.

    Credits a real restricted keyword attempt only. It never attributes merged
    search results, counts a single-platform search return, or grants text credit.
    Unrecognized restrictions stay outside this path; do not retry to fit it.
    """
    if item['tool'] != 'web.run' or item['outcome'] != 'robots' or item.get('evidence_level') != 'none':
        raise ValueError('Mixed restricted attempts currently support only the observed web.run robots return')
    if plan_or_metadata(payload):
        raise ValueError('Plans and metadata cannot supply a restricted mixed search attempt')
    arguments = item['arguments']
    if not arguments.get('search_query') or set(arguments) - {'search_query', 'response_length'}:
        raise ValueError('Preserve a complete search-only mixed web.run invocation')
    # Prove the full arguments were retained; do not accept a manually split query.
    bound = False
    if isinstance(payload, dict):
        saved_args = payload.get('arguments', payload.get('params'))
        bound = payload.get('tool') == item['tool'] and saved_args == arguments
    if item.get('runtime_action_id'):
        action = state.get('actions', {}).get(item['runtime_action_id'], {})
        bound = bound or (action.get('payload') == arguments and action.get('capability') == 'web')
    if not bound:
        raise ValueError('Mixed attempt requires exact original arguments in the saved envelope or matching runtime action')
    targets = set(community.action_platforms({'capability': 'web', 'payload': arguments}))
    if platform not in targets or len(targets) < 2:
        raise ValueError('Mixed attempt must retain the original multi-platform search targets')
    if not targets <= set(state['community']['selected_platforms']):
        raise ValueError('Mixed invocation contains a platform outside the current selection')
    queries = arguments['search_query']
    if not isinstance(queries, list) or not queries or any(not isinstance(q, dict) for q in queries):
        raise ValueError('Invalid original mixed search_query')
    # Find a genuine query for this platform without changing the saved full call.
    own_queries = [q for q in queries if set(community.action_platforms(
        {'capability': 'web', 'payload': {'search_query': [q]}})) == {platform}]
    if not own_queries:
        raise ValueError('No individually identifiable target-platform query in the full mixed call')
    search_arguments(platform, item['tool'], {'search_query': own_queries}, item.get('keywords'))
    text = returned_text(payload)
    if text is None:
        raise ValueError('Unknown raw return shape; retain mixed attempt in an external appendix')
    matches = re.findall(r'\ABlocked by robots\.txt\s*\nThe following domains cannot be accessed '
                         r'\(non-retryable error\): ([^\r\n]+)', text)
    blocked = set()
    for line in matches:
        # Host output may append its inter-result separator on the same line.
        line = re.split(r'-{3,}', line, maxsplit=1)[0]
        for token in line.split(','):
            host = token.strip().casefold()
            if re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]{2,63}', host):
                if community.platform_for_url(host) == platform:
                    blocked.add(host)
    if not blocked:
        raise ValueError('Actual returned robots domain list does not explicitly restrict this platform; keep external appendix')
    return sorted(blocked)


def validate_observation(item, platform, state, base):
    if not isinstance(item, dict) or not nonempty(item.get('id')):
        raise ValueError('Observation needs an ID')
    operation, outcome = item.get('operation'), item.get('outcome')
    if operation not in OPERATIONS:
        raise ValueError('Observation operation must be search/mixed_search_restricted/original/comments/access')
    if outcome not in ({'results', 'empty', 'read'} | RESTRICTED):
        raise ValueError('Record an actual return outcome, not planned/skipped/unknown')
    tool, arguments = item.get('tool'), item.get('arguments')
    if not nonempty(tool) or not isinstance(arguments, dict) or not arguments:
        raise ValueError('Actual tool name and submitted arguments required')
    started, observed = timestamp(item.get('executed_at')), timestamp(item.get('observed_at'))
    if started < state['community']['answered_at'] or observed < started:
        raise ValueError('Observation predates current consent or return predates call')
    if not nonempty(item.get('summary')) or not nonempty(item.get('retrieval_order')):
        raise ValueError('Actual return summary and retrieval order required; use unknown when not exposed')
    raw, payload, text = artifact(base, item.get('return_artifact'))
    excerpt = item.get('return_excerpt')
    if not nonempty(excerpt) or excerpt not in text:
        raise ValueError('Return excerpt must locate content/status in the saved actual return')
    if operation == 'search' and plan_or_metadata(payload):
        raise ValueError('Saved plan/metadata response cannot satisfy search coverage')
    aid = item.get('runtime_action_id')
    if aid is not None:
        action = state.get('actions', {}).get(aid, {})
        receipt = action.get('receipt') or {}
        if (action.get('status') not in ('completed', 'failed') or not action.get('token')
                or receipt.get('sha256') != sha(raw) or receipt.get('bytes') != len(raw)):
            raise ValueError('Runtime action lacks a matching dispatched terminal return')
    level = item.get('evidence_level')
    result = {'id': item['id'], 'operation': operation, 'outcome': outcome,
              'tool': tool, 'executed_at': item['executed_at'],
              'observed_at': item['observed_at'], 'retrieval_order': item['retrieval_order'],
              'summary': item['summary'], 'evidence_level': level,
              'return_sha256': sha(raw), 'search_attempted': False,
              'search_returned': False, 'original_read': False,
              'comments_checked': False, 'items_read_count': 0, 'relevant_urls': [],
              'mixed_restricted_attempt': False, 'restricted_source_observed': False}
    if operation == 'mixed_search_restricted':
        blocked = mixed_robots_attempt(item, platform, state, payload)
        result.update(search_attempted=True, mixed_restricted_attempt=True,
                      keywords=item['keywords'], restricted_domains=blocked,
                      scope='Actual mixed keyword attempt with explicit target-domain robots; no independent search result or reading credit')
    if operation == 'access':
        if outcome not in RESTRICTED:
            raise ValueError('Access-only observation must describe an actual restriction')
        public_source(platform, item.get('source_url'))
        result['source_url'] = item['source_url']
        result['restricted_source_observed'] = restricted_source_bound(item, state, payload, raw)
    if operation == 'search':
        search_arguments(platform, tool, arguments, item.get('keywords'))
        result['keywords'] = item['keywords']
        result['search_attempted'] = True
        if outcome not in RESTRICTED:
            if level != 'search_results' or outcome not in ('results', 'empty'):
                raise ValueError('Metadata-only or content reading does not satisfy keyword search')
            rows, count = item.get('results'), item.get('returned_count')
            if not isinstance(rows, list) or type(count) is not int or count != len(rows):
                raise ValueError('Search returned_count must match recorded result candidates')
            if (outcome == 'empty') != (not rows):
                raise ValueError('Empty search must have zero candidates; results must have candidates')
            for row in rows:
                if (not isinstance(row, dict) or not nonempty(row.get('url'))
                        or row.get('relevance') not in ('relevant', 'irrelevant', 'unknown')
                        or not nonempty(row.get('reason'))):
                    raise ValueError('Every returned candidate needs URL, relevance, and a reason')
                if row['url'] not in text:
                    raise ValueError('Candidate URL must be located in the saved search return')
                if row['relevance'] == 'relevant':
                    public_source(platform, row['url'])
                    result['relevant_urls'].append(row['url'])
            result['search_returned'] = True
            result['returned_count'] = count
            result['unreviewed_count'] = sum(r['relevance'] == 'unknown' for r in rows)
    if operation in ('original', 'comments'):
        public_source(platform, item.get('source_url'))
        result['source_url'] = item['source_url']
        if outcome in RESTRICTED:
            result['restricted_source_observed'] = restricted_source_bound(item, state, payload, raw)
        if outcome not in RESTRICTED:
            if level == 'metadata_only':
                return result  # Keep the real observation; no text-reading credit.
            if nontext_read_return(payload) or re.search(
                    r'plan|tools[/_.-]?list|list[/_.-]?tools|metadata|bilibili_video_info|read_bilibili_video|youtube_oembed',
                    tool, re.I):
                raise ValueError('Raw metadata, unexecuted plan, or interface inventory cannot be relabeled as original/comment text')
            excerpts, count = item.get('excerpts'), item.get('items_read_count')
            if (not isinstance(excerpts, list) or type(count) is not int or count < 0
                    or count != len(excerpts) or any(not nonempty(s) or s not in text for s in excerpts)):
                raise ValueError('Actual read items need nonempty excerpts located in the saved return')
            if operation == 'original':
                if outcome != 'read' or level not in READ_LEVELS or count == 0:
                    raise ValueError('Original reading requires actual post/caption/transcript text')
                result['original_read'] = True
            else:
                if level != 'comments' or outcome not in ('read', 'empty') or (outcome == 'empty') != (count == 0):
                    raise ValueError('Comments need actual visible text, or an observed empty/disabled scope')
                result['comments_checked'] = True
            if not nonempty(item.get('read_scope')):
                raise ValueError('Record actual read scope, including visible/pagination/media limits')
            result.update(items_read_count=count, read_scope=item['read_scope'])
    return result


def check(db_path, coverage_path):
    state = state_from_db(db_path)
    if community.ensure_state(state):
        raise ValueError('Runtime requires explicit current community selection first')
    path = Path(coverage_path).resolve(strict=True)
    manifest = json.loads(path.read_text(encoding='utf-8-sig'))
    if manifest.get('schema') != SCHEMA:
        raise ValueError('Unsupported coverage schema')
    community.check_binding(state, manifest.get('run_id'), manifest.get('question_sha256'), manifest.get('prompt_id'))
    gate = state['community']
    selected = gate['selected_platforms'] if gate['status'] == 'accepted' else []
    rows = manifest.get('platforms')
    if not isinstance(rows, list):
        raise ValueError('platforms must be an array')
    errors, reports, by_platform, ignored = [], [], {}, []
    for row in rows:
        if not isinstance(row, dict) or row.get('platform') not in community.PLATFORM_IDS:
            errors.append('Unknown platform row')
            continue
        pid = row['platform']
        if pid not in selected:
            ignored.append(pid)  # Historic/unselected rows never become requirements.
        elif pid in by_platform:
            errors.append(pid + ': duplicate platform coverage row')
        else:
            by_platform[pid] = row
    for pid in selected:
        row = by_platform.get(pid)
        report = {'platform': pid, 'search_attempted': False, 'search_returned': False,
                  'original_read': False, 'comments_checked': False, 'observations': [], 'gaps': []}
        reports.append(report)
        if row is None:
            errors.append(pid + ': selected platform missing; actual keyword search is required')
            report['gaps'].append('selected_platform_not_recorded')
            continue
        observations = row.get('observations')
        if not isinstance(observations, list):
            errors.append(pid + ': observations must be an array')
            observations = []
        seen = set()
        for obs in observations:
            try:
                value = validate_observation(obs, pid, state, path.parent)
                if value['id'] in seen:
                    raise ValueError('Duplicate observation ID within platform')
                seen.add(value['id'])
                report['observations'].append(value)
            except (ValueError, TypeError, KeyError, OSError) as exc:
                errors.append(pid + ': ' + str(exc))
        valid = report['observations']
        for key in ('search_attempted', 'search_returned', 'original_read', 'comments_checked'):
            report[key] = any(v[key] for v in valid)
        restricted = [v for v in valid if v['outcome'] in RESTRICTED]
        report['restrictions'] = [{'operation': v['operation'], 'status': v['outcome'],
                                   'observed_at': v['observed_at'], 'summary': v['summary']} for v in restricted]
        relevant = {url for v in valid for url in v['relevant_urls']}
        search = [v for v in valid if v['search_returned']]
        query_no_related = bool(search) and not relevant and all(v.get('unreviewed_count') == 0 for v in search)
        # Empty keyword results do not erase a separately opened known post or
        # readable comments. Metadata stays metadata; it only records this URL
        # was actually reached, never grants original-text reading credit.
        known_sources = {v.get('source_url') for v in valid if v.get('source_url') and (
            (v['operation'] == 'original' and v['outcome'] == 'read') or
            (v['comments_checked'] and v['items_read_count'] > 0))}
        observed_sources = known_sources | {v['source_url'] for v in valid
            if v['restricted_source_observed']}
        no_related = query_no_related and not observed_sources
        report['query_no_related_results'] = query_no_related
        report['known_readable_source_urls'] = sorted(known_sources)
        report['known_observed_source_urls'] = sorted(observed_sources)
        report['mixed_restricted_attempt'] = any(v['mixed_restricted_attempt'] for v in valid)
        report['no_related_results'] = no_related
        report['relevant_urls'] = sorted(relevant)
        presearch_restriction = any(v['operation'] == 'access' for v in restricted)
        if not report['search_attempted'] and not presearch_restriction:
            errors.append(pid + ': no actual search call/return; plans, listed interfaces, and voluntary skipping do not count')
        if not report['search_returned']:
            report['gaps'].append('keyword_search_did_not_return_results_or_explicit_empty')
        if not no_related:
            originals = {v.get('source_url') for v in valid if v['original_read']}
            if not report['original_read'] or (relevant and not (originals & relevant)):
                report['gaps'].append('related_original_not_read')
            # Comments should belong to an original actually read, not another hit.
            linked = any(v['comments_checked'] and v.get('source_url') in originals
                         and (not relevant or v.get('source_url') in relevant) for v in valid)
            if not linked:
                report['gaps'].append('comments_of_read_original_not_checked')
        if any(v.get('unreviewed_count', 0) for v in search):
            report['gaps'].append('search_candidates_relevance_not_reviewed')
        limitations = row.get('limitations', [])
        if not isinstance(limitations, list) or any(not nonempty(v) for v in limitations):
            errors.append(pid + ': limitations must be an array of nonempty strings')
            limitations = []
        disposition = row.get('disposition')
        # A caller may conservatively keep an empty-query/known-source sample
        # partial even after reading its text and comments. It needs an explicit
        # limitation, not a fabricated search hit or a forced follow-up request.
        if query_no_related and observed_sources and disposition == 'partial' and not report['gaps']:
            report['gaps'].append('empty_query_known_source_scope_kept_partial')
        expected = 'partial' if report['gaps'] else ('no_related_results' if no_related else 'read_sample')
        if disposition != expected:
            errors.append(pid + ': disposition must be ' + expected + '; do not claim completed coverage')
        if report['gaps'] and not limitations:
            errors.append(pid + ': partial coverage must state the actual limitation')
        if disposition == 'no_related_results' and not nonempty(row.get('reason')):
            errors.append(pid + ': no_related_results needs an explicit relevance assessment')
        report.update(disposition=expected, limitations=limitations)
    complete = not errors and all(not r['gaps'] for r in reports)
    return {'schema': 'research-community-coverage-check-v1', 'mechanical_pass': not errors,
            'status': 'not_enabled' if not selected else ('complete' if complete else 'partial'),
            'coverage_complete': complete, 'selected_platforms': selected,
            'ignored_not_selected_platforms': sorted(set(ignored)), 'platforms': reports,
            'errors': errors, 'run_id': state['run_id'], 'prompt_id': gate['prompt_id'],
            'coverage_sha256': sha(path.read_bytes()),
            'scope': 'Current selection and recorded call/return byte bindings, keywords, time, outcome, reading scope and honest gaps only. Does not authenticate tool origin, certify relevance/truth, all-platform availability, full comments, independent sources, sufficient research, or delivery approval.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True)
    parser.add_argument('--coverage', required=True)
    parser.add_argument('--require-complete', action='store_true', help='Exit 2 for honestly documented partial coverage')
    args = parser.parse_args()
    try:
        result = check(args.db, args.coverage)
    except (ValueError, TypeError, KeyError, OSError) as exc:
        result = {'schema': 'research-community-coverage-check-v1', 'mechanical_pass': False,
                  'coverage_complete': False, 'errors': [str(exc)]}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 1 if not result['mechanical_pass'] else (2 if args.require_complete and not result['coverage_complete'] else 0)


if __name__ == '__main__':
    sys.exit(main())

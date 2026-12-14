"""Optional source-duty review over existing runtime gaps/notes/leads/actions.

No new queue, fetching, automatic source discovery, or semantic approval. A duty
is an analyst's declared evidence need, not a quota for a source or search count.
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


import hashlib
import json
from pathlib import Path
import time
from datetime import date

ROLES = {'original_claim', 'primary_document', 'latest_response', 'counterevidence', 'concrete_case'}
WRITER_KINDS = {'qwen_full_edit', 'qwen_source_rewrite'}


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def text(value):
    return isinstance(value, str) and bool(value.strip())


def is_writing(action):
    return (action.get('phase') == 'write' or action.get('kind') in WRITER_KINDS
            or action.get('writing') is True)


def checked_ref(ref):
    path = Path(ref['path'])
    if path.stat().st_size != ref['bytes']:
        raise ValueError('Frontier evidence artifact changed or missing')
    hasher, count = hashlib.sha256(), 0
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            hasher.update(chunk)
            count += len(chunk)
    if count != ref['bytes'] or path.stat().st_size != count or hasher.hexdigest() != ref['sha256']:
        raise ValueError('Frontier evidence artifact changed or missing')


def action_ref(state, aid, gap, terminal=True):
    action = state['actions'].get(aid)
    if not action or (gap is not None and action['gap'] != gap) or is_writing(action):
        raise ValueError('Frontier must reference an existing research action for this gap')
    if terminal:
        if action['status'] not in ('completed', 'failed') or not action.get('receipt'):
            raise ValueError('Frontier inspection requires an actual terminal research receipt')
        checked_ref(action['receipt'])
    return action


def configure(state, spec):
    if (spec.get('run_id') != state['run_id'] or spec.get('question_sha256') !=
            hashlib.sha256(state['question'].encode()).hexdigest()):
        raise ValueError('Frontier belongs to another research run/question')
    duties = spec.get('duties')
    if not isinstance(duties, list):
        raise ValueError('duties must be an array; an empty contract remains incomplete')
    by_id = {}
    for duty in duties:
        if (not isinstance(duty, dict) or any(not text(duty.get(k)) for k in ('id', 'gap', 'question'))
                or duty.get('role') not in ROLES or duty['gap'] not in state['gaps']
                or not state['gaps'][duty['gap']]['critical'] or duty['id'] in by_id):
            raise ValueError('Each duty needs a unique ID, critical gap, selected role and research question')
        if duty['role'] == 'latest_response':
            if not text(duty.get('party')):
                raise ValueError('Latest-response duty needs the party/investigator to check')
            date.fromisoformat(duty.get('cutoff', ''))
        by_id[duty['id']] = dict(duty)
    previous = state.get('research_frontier')
    if previous:
        for key, old in previous['duties'].items():
            if by_id.get(key) != old:
                raise ValueError('Retain existing duty identity; adjudicate it explicitly or append a new duty')
    value = {'schema': 'research-frontier-v1', 'duties': by_id,
             'review': None, 'review_history': (previous or {}).get('review_history', [])}
    if previous and previous.get('review'):
        value['review_history'] = value['review_history'] + [previous['review']]
    state['research_frontier'] = value
    return value


def observation_value(state):
    frontier = state.get('research_frontier')
    if frontier is None:
        return {'enabled': False}
    actions = {}
    for aid, action in state['actions'].items():
        if is_writing(action):
            continue  # Enqueueing/starting a writer must not invalidate its own gate.
        receipt = action.get('receipt')
        if receipt:
            checked_ref(receipt)
        actions[aid] = {key: action.get(key) for key in ('gap', 'kind', 'capability', 'phase', 'status', 'fingerprint')}
        actions[aid]['result_sha256'] = receipt['sha256'] if receipt else None
    notes = {}
    for nid, note in state['notes'].items():
        if is_writing(state['actions'][note['action']]):
            continue
        checked_ref(note['artifact'])
        notes[nid] = note
    for lead in state.get('leads', {}).values():
        checked_ref(lead['artifact'])
    return {'enabled': True, 'run_id': state['run_id'], 'question': state['question'],
            'duties': frontier['duties'], 'gaps': state['gaps'], 'research_actions': actions,
            'notes': notes, 'leads': state.get('leads', {})}


def observation(state):
    value = observation_value(state)
    return {'observation': value, 'observed_frontier_sha256': digest(value),
            'authority': 'Registered source duties and actual receipt identities only; not semantic sufficiency'}


def validate_row(state, duty, row):
    if row.get('status') not in ('read', 'pending', 'limited', 'not_applicable') or not text(row.get('reason')):
        raise ValueError('Explicit read/pending/limited/not_applicable and a substantive reason required')
    reads = row.get('reads', [])
    if not isinstance(reads, list):
        raise ValueError('reads must be an array of existing notes and exact source locators')
    for ref in reads:
        if not isinstance(ref, dict) or not text(ref.get('locator')):
            raise ValueError('Read mapping needs a real source locator')
        note = state['notes'].get(ref.get('note_id'))
        if not note or note['gap'] != duty['gap']:
            raise ValueError('Read mapping needs an existing evidence note for this gap')
        # Existing Runtime.note deliberately allows one original result to
        # answer a different question. The note's own gap is the binding here.
        action_ref(state, note['action'], None)
        checked_ref(note['artifact'])
    checked = row.get('checked_action_ids', [])
    following = row.get('next_action_ids', [])
    leads = row.get('lead_ids', [])
    if any(not isinstance(v, list) or len(v) != len(set(v)) for v in (checked, following, leads)):
        raise ValueError('Frontier action/lead references must be unique arrays')
    inspected = [action_ref(state, aid, duty['gap']) for aid in checked]
    next_actions = [action_ref(state, aid, duty['gap'], terminal=False) for aid in following]
    for lid in leads:
        lead = state.get('leads', {}).get(lid)
        if not lead or lead['gap'] != duty['gap']:
            raise ValueError('Frontier lead must already exist for this gap')
        checked_ref(lead['artifact'])
    status = row['status']
    if status == 'read':
        if not reads:
            raise ValueError('Read duty needs actual note/locator mapping, not a URL or useful batch alone')
        if duty['role'] == 'latest_response':
            latest = date.fromisoformat(row.get('latest_read_date', ''))
            if (latest > date.fromisoformat(duty['cutoff']) or not inspected or not any(
                    a['status'] == 'completed' and a['receipt']['outcome'] != 'failed' for a in inspected)):
                raise ValueError('Latest-response review needs a cutoff-bounded read date and actual follow-up check receipt')
        if following or leads:
            raise ValueError('Read duty cannot silently discard unresolved follow-up references')
    if status == 'pending' and not following and not leads:
        raise ValueError('Pending duty needs an existing next search/read action or registered lead')
    if status == 'not_applicable' and not inspected:
        raise ValueError('Not-applicable requires actual inspected research, not an empty declaration')
    if status == 'not_applicable' and (following or leads):
        raise ValueError('Adjudicate follow-ups explicitly before marking a source duty not applicable')
    if status == 'limited':
        kind = row.get('limitation_kind')
        if kind == 'access':
            failed = inspected and all(a['receipt']['outcome'] == 'failed' for a in inspected)
            unavailable = next_actions and all(a['capability'] not in state['capabilities'] for a in next_actions)
            if not (failed or unavailable) or any((a['status'] in ('queued', 'running', 'uncertain')
                    and a['capability'] in state['capabilities']) or
                    (a.get('receipt') and a['receipt']['outcome'] == 'useful') for a in next_actions):
                raise ValueError('Access-limited needs failed receipts or unavailable declared capability; do not defer an executable action')
        elif kind != 'budget':
            raise ValueError('Only actual access or current budget constraints permit limited writing')
    return dict(row)


def review(state, spec):
    frontier = state.get('research_frontier')
    if frontier is None:
        raise ValueError('Configure frontier duties before review')
    observed = observation(state)['observed_frontier_sha256']
    if spec.get('observed_frontier_sha256') != observed:
        raise ValueError('Stale frontier observation; inspect the new evidence before reviewing')
    rows = spec.get('duties')
    if not isinstance(rows, list):
        raise ValueError('Review duties must be an explicit array')
    result = {}
    for row in rows:
        if not isinstance(row, dict) or row.get('id') not in frontier['duties'] or row['id'] in result:
            raise ValueError('Unknown or duplicate reviewed duty')
        result[row['id']] = validate_row(state, frontier['duties'][row['id']], row)
    if set(result) != set(frontier['duties']):
        raise ValueError('Every configured duty needs a disposition; no empty-list sufficiency')
    if frontier.get('review'):
        frontier['review_history'].append(frontier['review'])
    frontier['review'] = {'based_on': observed, 'duties': result, 'reviewed_at': time.time(),
                          'semantic_review': 'Analyst supplied; identity checks do not certify relevance or completeness'}
    return frontier['review']


def status(state):
    frontier = state.get('research_frontier')
    if frontier is None:
        return {'enabled': False, 'state': 'legacy', 'can_write_full': True, 'can_write_partial': True}
    critical = {key for key, gap in state['gaps'].items() if gap['critical']}
    covered = {d['gap'] for d in frontier['duties'].values()}
    missing = sorted(critical - covered)
    base = {'enabled': True, 'can_write_full': False, 'can_write_partial': False,
            'missing_critical_gap_duties': missing, 'scope': 'Configured duties, never proof of all-source completeness'}
    if not critical or not frontier['duties'] or missing:
        return {**base, 'state': 'incomplete', 'reason': 'Empty/uncovered source duties do not establish research sufficiency'}
    recorded = frontier.get('review')
    if not recorded:
        return {**base, 'state': 'unreviewed', 'reason': 'Actual source-duty review required before writing'}
    if recorded['based_on'] != observation(state)['observed_frontier_sha256']:
        return {**base, 'state': 'stale', 'reason': 'New research action/receipt/note/lead or question state needs explicit review'}
    rows = [validate_row(state, frontier['duties'][key], row) for key, row in recorded['duties'].items()]
    pending = [r['id'] for r in rows if r['status'] == 'pending']
    limited = [r['id'] for r in rows if r['status'] == 'limited']
    budget_limited = state['budget']['limit'] - state['budget']['used'] <= state['budget']['reserve']
    fake_budget = any(r['status'] == 'limited' and r.get('limitation_kind') == 'budget' for r in rows) and not budget_limited
    opened = sorted(key for key in critical if state['gaps'][key]['status'] == 'open' or state['gaps'][key].get('review_required'))
    base.update(pending_duties=pending, limited_duties=limited, unadjudicated_gaps=opened)
    if fake_budget:
        return {**base, 'state': 'pending', 'reason': 'Declared budget limitation is not present in current runtime budget'}
    if budget_limited and (pending or opened or any(r.get('limitation_kind') == 'budget' for r in rows)):
        return {**base, 'state': 'partial', 'can_write_partial': True,
                'reason': 'Actual research reserve reached; retain unfinished duties and partial delivery ceiling'}
    if pending or opened:
        return {**base, 'state': 'pending', 'reason': 'High-impact duties or gap adjudications remain; continue feasible research'}
    if limited or any(state['gaps'][key]['status'] == 'limited' for key in critical):
        return {**base, 'state': 'partial', 'can_write_partial': True,
                'reason': 'Actual access-limited duties; partial writing only, never validated completion'}
    return {**base, 'state': 'ready', 'can_write_full': True, 'can_write_partial': True,
            'reason': 'Declared source duties mapped and explicitly reviewed; semantic support still external'}


def admission(state, action, current=None):
    if not state.get('research_frontier') or not is_writing(action):
        return {'allowed': True, 'scope': 'legacy_or_nonwriting'}
    current = current or status(state)
    partial = action.get('delivery_scope') == 'partial' and text(action.get('partial_reason'))
    allowed = current['can_write_full'] or (partial and current['can_write_partial'])
    return {'allowed': bool(allowed), 'frontier': current,
            'delivery_ceiling': 'partial' if not current['can_write_full'] else 'full_subject_to_review',
            'reason': current['reason'] if not allowed else 'Frontier writing admission checked in current transaction'}

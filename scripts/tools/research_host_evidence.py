"""Trusted delivery evidence. A transcript projection is never an authority.

Only a separately provisioned verifier may read the installation trust store.
Neither the CLI nor a workbench operation provisions secrets or signs events.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import time
from pathlib import Path

if __package__:
    from . import research_harness as harness
else:
    import research_harness as harness

# Service configuration, deliberately independent of HOME, DRL_* and call parameters.
# No default key, fallback to receipt.key, or writable per-case policy.
TRUST_DIR = Path('C:/Program Files/DRL/host-trust' if os.name == 'nt' else '/etc/drl/host-trust')
_STEPS = ('prompt_published', 'reviewer_spawned', 'reviewer_prompt_consumed',
          'reviewer_file_written', 'reviewer_turn_ended')


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError('duplicate fields')
    return obj


def _json(raw):
    obj = json.loads(raw, object_pairs_hook=_object)
    if not isinstance(obj, dict):
        raise ValueError('object required')
    return obj


def _authority(task, task_id, journal, events_hash, manifest_hash):
    directory = TRUST_DIR.resolve(strict=True)
    home = harness.gateway_home().resolve(strict=True)
    for root in (directory, home):
        if root.is_relative_to(task) or task.is_relative_to(root) or root.is_relative_to(Path.cwd().resolve()):
            raise ValueError('workspace trust root')
    if directory.is_relative_to(home) or home.is_relative_to(directory):
        raise ValueError('overlapping stores')
    keyfile = directory / 'host-journal.key'
    policyfile = directory / 'host-policy.json'
    sigfile = home / 'host-attestations' / (task_id + '.json')
    for p in (keyfile, policyfile, sigfile):
        if p.resolve(strict=True) != p or not p.is_file() or p.stat().st_nlink != 1:
            raise ValueError('redirected authority')
    policy_bytes = policyfile.read_bytes()
    policy = _json(policy_bytes)
    if policy.get('schema') != 'drl-host-policy-v1' or policy.get('gateway_home') != str(home):
        raise ValueError('gateway not pinned')
    caps = policy['capabilities']
    if not all(caps.get(name) is True for name in ('can_observe_subagent_spawn', 'can_observe_tool_calls',
                                                   'isolated_reviewer', 'protected_storage')):
        raise ValueError('observation or isolation not established')
    key = keyfile.read_bytes()
    if len(key) < 32 or hmac.compare_digest(key, (home / 'receipt.key').read_bytes()):
        raise ValueError('independent key required')
    receipt = _json(sigfile.read_bytes())
    signature = receipt.pop('hmac_sha256')
    canonical = json.dumps(receipt, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    if not hmac.compare_digest(hmac.new(key, canonical, hashlib.sha256).hexdigest(), signature):
        raise ValueError('signature')
    phase = 'delivery' if manifest_hash else 'review'
    required = {'schema': 'drl-host-receipt-v1', 'phase': phase, 'gateway_task_id': task_id,
                'task_dir': str(task), 'policy_sha256': _digest(policy_bytes), 'journal_sha256': _digest(journal),
                'events_sha256': events_hash, 'manifest_sha256': manifest_hash, 'decision': 'allow'}
    if not required.items() <= receipt.items() or type(receipt.get('expires_at')) is not int or receipt['expires_at'] <= time.time():
        raise ValueError('expired or mismatched binding')
    host = policy['harness']
    if host not in harness.PROFILE_NAMES or not harness.stable_id(receipt.get('main_session_id'), host):
        raise ValueError('host identity')
    channel = receipt.get('channel')
    if channel == 'host-presend' and caps.get('can_block_present') is True and caps.get('can_block_final') is True:
        level = 'host-enforced'
    elif channel == 'gateway-export' and caps.get('exclusive_gateway') is True and (
            caps.get('can_force_final_tool') is True or caps.get('can_proxy_output') is True):
        level = 'gateway-enforced'
    else:
        raise ValueError('unverified delivery channel')
    return level, host, receipt['main_session_id']


def _check_events(task, rows, rounds, host, main, artifact):
    """Check a task-scoped semantic stream, not the source transcript or prose."""
    if not rounds:
        return ['HOST_AUDIT_BINDINGS_MISSING']
    for seq, event in enumerate(rows, 1):
        if (event.get('schema') != 'drl-host-events-v1' or type(event.get('seq')) is not int
                or event['seq'] != seq or event.get('phase', 'complete') != 'complete'
                or event.get('success', True) is not True or event.get('ok', True) is not True
                or event.get('error') or event.get('isError') or event.get('is_error')
                or event.get('status', 'success') not in ('success', 'ok', 'completed')):
            return ['HOST_EVENT_INVALID']
    offset = 0
    seen = {main}
    for rd, binding in rounds.items():
        sid = binding['session_id']
        if not harness.stable_id(sid, host) or sid in seen:
            return [f'HOST_REVIEWER_ID_INVALID:{rd}']
        seen.add(sid)
        for kind in _STEPS:
            if offset >= len(rows) or rows[offset].get('event') != kind:
                return [f'HOST_EVENT_MISSING:{kind}:{rd}']
            event = rows[offset]
            offset += 1
            actor = main if kind == 'prompt_published' else sid
            if event.get('reviewer_session_id') != actor or event.get('round') != rd:
                return [f'HOST_EVENT_BINDING_MISMATCH:{rd}']
            if kind in ('prompt_published', 'reviewer_prompt_consumed', 'reviewer_file_written'):
                is_audit = kind == 'reviewer_file_written'
                target = binding['audit' if is_audit else 'prompt']
                p = (task / event['path']).resolve(strict=True)
                if target != p or not p.is_relative_to(task):
                    return [f'HOST_EVENT_PATH_MISMATCH:{rd}']
                expected = binding['audit_sha256' if is_audit else 'prompt_sha256']
                if _digest(p.read_bytes()) != expected or event.get('delivery_sha256', None) not in (None, expected):
                    return [f'HOST_EVENT_DIGEST_MISMATCH:{rd}']
    if artifact is not None:
        if offset >= len(rows) or rows[offset].get('event') != 'present_requested':
            return ['HOST_EVENT_MISSING:present_requested']
        event = rows[offset]
        offset += 1
        files = event.get('files')
        if (event.get('reviewer_session_id') != main or not isinstance(files, list) or len(files) != 1
                or event.get('round', rd) != rd):
            return ['HOST_PRESENT_BINDING_INVALID']
        raw = files[0]['path'] if isinstance(files[0], dict) else files[0]
        if (task / raw).resolve(strict=True) != artifact:
            return ['HOST_PRESENT_PATH_MISMATCH']
    return [] if offset == len(rows) else ['HOST_EVENT_UNEXPECTED']


def verify(task, task_id, rounds, events_hash, manifest_hash=None, artifact=None):
    task = Path(task).resolve()
    path = task / 'receipts/host-journal.jsonl'
    if not path.is_file():
        return 'advisory', ['HOST_JOURNAL_MISSING']
    try:
        # Parse exactly the bytes covered by the receipt. Reject nonobjects and duplicates.
        raw = path.read_bytes()
        rows = [_json(line) for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    except (OSError, ValueError, RecursionError):
        return 'advisory', ['HOST_JOURNAL_UNTRUSTED', 'HOST_JOURNAL_PARSE_FAILED']
    if not rows:
        return 'advisory', ['HOST_JOURNAL_UNTRUSTED', 'HOST_EVENTS_EMPTY']
    try:
        if (not isinstance(task_id, str) or not re.fullmatch('[0-9a-f]{32}', task_id) or not events_hash
                or bool(manifest_hash) != (artifact is not None) or path.resolve() != path):
            raise ValueError('unbound case')
        level, host, main = _authority(task, task_id, raw, events_hash, manifest_hash)
        errors = _check_events(task, rows, rounds, host, main, artifact)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, OverflowError):
        return 'advisory', ['HOST_JOURNAL_UNTRUSTED']
    if errors:
        return 'advisory', ['HOST_JOURNAL_UNTRUSTED', *errors]
    return level, []

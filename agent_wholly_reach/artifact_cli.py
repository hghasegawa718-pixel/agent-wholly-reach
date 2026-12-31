"""CLI boundary for local artifact packages and archived analyze receipts."""
import hashlib
import json
from pathlib import Path

from .artifact_evidence import MAX_BYTES, SUPPORTED_NEEDS, _check, _json, observe


def register(sub):
    parser = sub.add_parser('artifact', help='inspect local evidence bytes and emit a reproducible receipt')
    parser.add_argument('target', help='local evidence JSON package or archived analyze receipt.json')
    parser.add_argument('--need', required=True, choices=SUPPORTED_NEEDS)
    parser.add_argument('--object-url', required=True, help='supplier-declared object URL, never fetched')
    parser.add_argument('--verify-receipt-sha256', help='separately retained digest of the original analyze receipt')
    parser.add_argument('--package-out', help='new evidence package file for archive conversion')


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _read(path, limit):
    _check(not str(path).startswith(('\\\\', '//')) and not path.is_symlink() and path.is_file(), 'LOCAL_FILE_REQUIRED')
    with path.open('rb') as stream:
        raw = stream.read(limit + 1)
    _check(len(raw) <= limit, 'FILE_LIMIT')
    return raw


def _convert(path, expected, object_url):
    from .local_evidence import LIMIT, verify

    # Keep the existing verifier's engine fingerprint and artifact-set checks.
    result = verify(str(path), expected)
    _check(result['ok'], result.get('error', {}).get('code', 'INVALID_RECEIPT'))
    receipt_raw = _read(path, LIMIT)
    _check(_digest(receipt_raw) == expected, 'RECEIPT_CHANGED')
    receipt = _json(receipt_raw)
    digests = {'comments.jsonl': receipt['input_sha256'], **receipt['artifacts']}
    files = {name: _read(path.parent / name, LIMIT) for name in
             ('comments.jsonl', 'analytics.json', 'stratified-sample.jsonl')}
    _check(all(_digest(raw) == digests[name] for name, raw in files.items()), 'ARTIFACT_CHANGED')
    seen = {}
    total = 0
    for line in files['comments.jsonl'].decode('utf-8-sig').splitlines():
        if not line.strip():
            continue
        original = _json(line.encode('utf-8'))
        _check(type(original) is dict, 'INVALID_COMMENT_ROW')
        # Preserve explicit source binding. Never relabel a conflicting record.
        for key in ('object_url', 'post_url', 'source_object_url', 'source_url'):
            _check(key not in original or original[key] == object_url, 'ROW_OBJECT_MISMATCH')
        rid = original.get('id')
        text = original.get('text', original.get('content'))
        platform = original.get('platform') or 'unknown'
        _check(type(rid) in (int, str) and type(text) is str and type(platform) is str, 'INVALID_COMMENT_ROW')
        row = {'object_url':object_url, 'platform':platform.strip().lower(), 'id':str(rid).strip(), 'text':text.strip()}
        if original.get('kind') is not None:
            row['kind'] = original['kind']
        if original.get('parent_id') is not None and row.get('kind') == 'reply':
            _check(type(original['parent_id']) in (int, str), 'INVALID_COMMENT_PARENT')
            row['parent_id'] = str(original['parent_id']).strip()
        key = (row['platform'], row['id'])
        _check(key not in seen or row == seen[key], 'CONFLICTING_COMMENT_ID')
        seen[key] = row
        total += 1
    _check(total == receipt['raw_rows'] and len(seen) == receipt['unique_comments'], 'COUNT_MISMATCH')
    package = {'schema':'awr-evidence-v1', 'need':'comments', 'object_url':object_url,
               'rows':list(seen.values()), 'archive_digests':{'receipt.json':expected, **digests}}
    return json.dumps(package, ensure_ascii=False, separators=(',', ':')).encode('utf-8')


def run(args):
    try:
        path = Path(args.target)
        _check(not str(path).startswith(('\\\\', '//')), 'LOCAL_FILE_REQUIRED')
        if args.verify_receipt_sha256 is not None:
            _check(args.need == 'comments' and args.package_out, 'CONVERSION_REQUIRES_COMMENTS_AND_PACKAGE_OUT')
            raw = _convert(path, args.verify_receipt_sha256, args.object_url)
        else:
            _check(args.package_out is None, 'CONVERSION_REQUIRES_RECEIPT_DIGEST')
            raw = _read(path, MAX_BYTES)
        facts = observe(raw, args.need, args.object_url)
        if args.package_out:
            out = Path(args.package_out)
            _check(not str(out).startswith(('\\\\', '//')), 'LOCAL_FILE_REQUIRED')
            with out.open('xb') as stream:
                stream.write(raw)
        print(json.dumps({'schema':'awr-artifact-v1', 'object_url':args.object_url,
                          'need':args.need, 'input_sha256':_digest(raw), 'observation':facts},
                         ensure_ascii=False, separators=(',', ':')))
        return 0
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        print(json.dumps({'schema':'awr-artifact-error-v1','error':str(exc)}))
        return 2

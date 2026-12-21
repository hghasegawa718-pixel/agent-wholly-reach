"""Run-scoped read-only social content MCP (official mcp==1.26.0 SDK).

The caller supplies an existing consent-bearing research DB within --workspace.
Only fixed public Bilibili endpoints and Tumblr RSS may be fetched. A separate
SQLite journal reserves HTTP calls before transmission and serves labelled
cached receipts rather than replaying uncertain calls. No credentials or writes
to social platforms; no arbitrary URL fetching or browser-session access.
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
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import threading
import time

from mcp.server.fastmcp import FastMCP
from mcp.types import CallToolResult, TextContent, ToolAnnotations
import research_social_search as social
from research_social_content import bilibili_read
from research_public_text import parse_reddit_public_text, parse_tumblr_rss, read_tumblr_public_rss
from research_visible_social import platform_for_visible_schema, parse_visible_social
from research_visible_youtube import parse_visible_youtube
from research_visible_tumblr import parse_visible_tumblr
from research_visible_tieba import parse_tieba_json
from research_youtube_transcript import parse_transcript


class ReceiptStore:
    def __init__(self, folder, max_http):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = self.folder / 'social-mcp-journal.sqlite'
        self.max_http = max_http
        self.lock = threading.Lock()
        with closing(sqlite3.connect(self.db)) as con, con:
            columns = [row[1] for row in con.execute('PRAGMA table_info(reads)')]
            expected = ['key', 'namespace', 'run_id', 'state', 'cost', 'route', 'receipt', 'created']
            if columns and columns != expected:
                raise ValueError('Legacy or incompatible journal; use a new receipts directory, do not migrate live receipts')
            con.execute('CREATE TABLE IF NOT EXISTS reads (key TEXT PRIMARY KEY, namespace TEXT, run_id TEXT, state TEXT, cost INTEGER, route TEXT, receipt TEXT, created REAL)')

    @staticmethod
    def namespace(binding):
        if set(binding) != {'db', 'run_id', 'question_sha256', 'prompt_id'}:
            raise ValueError('Complete research binding required')
        return hashlib.sha256(json.dumps(binding, sort_keys=True).encode()).hexdigest()

    def call(self, binding, key_data, route, callback):
        namespace = self.namespace(binding)
        key = hashlib.sha256(json.dumps([namespace, key_data], sort_keys=True).encode()).hexdigest()
        # Serializes calls from this owner. SQLite BEGIN IMMEDIATE also protects
        # reservations if a second independently launched process shares this DB.
        with self.lock:
            with closing(sqlite3.connect(self.db)) as con, con:
                con.execute('BEGIN IMMEDIATE')
                old = con.execute('SELECT state,receipt FROM reads WHERE namespace=? AND key=?', (namespace, key)).fetchone()
                if old:
                    if old[0] != 'completed':
                        raise ValueError('Prior request is uncertain; inspect receipt, do not replay')
                    receipt = json.loads(old[1])
                    return {**receipt, 'served_from_cache': True, 'new_transport_attempts': 0}
                uncertain = con.execute('SELECT 1 FROM reads WHERE namespace=? AND route=? AND state!=? LIMIT 1',
                    (namespace, route, 'completed')).fetchone()
                if uncertain:
                    raise ValueError('Prior route request is uncertain; changing parameters cannot replay it')
                refused = con.execute('SELECT receipt FROM reads WHERE namespace=? AND route=? AND state=?',
                    (namespace, route, 'completed')).fetchall()
                if any(json.loads(r[0]).get('stop_route') for r in refused):
                    raise ValueError('This route stopped earlier; authorized access change is required')
                used = con.execute('SELECT COALESCE(SUM(cost),0) FROM reads WHERE namespace=?', (namespace,)).fetchone()[0]
                if used >= self.max_http:
                    raise ValueError('Separate MCP HTTP budget exhausted')
                con.execute('INSERT INTO reads VALUES (?,?,?,?,?,?,?,?)',
                    (key, namespace, binding['run_id'], 'pending', 1, route, None, time.time()))
            result = callback()
            # An exception leaves pending: a later host call cannot silently
            # repeat a transmission whose result failed to commit.
            result = {**result, 'served_from_cache': False, 'new_transport_attempts': 1,
                'mcp_journal_key': key, 'mcp_namespace': namespace,
                'budget_scope': 'separate MCP HTTP attempts per DB/run/question/prompt, not runtime web dispatch'}
            result['mcp_binding'] = dict(binding)
            with closing(sqlite3.connect(self.db)) as con, con:
                con.execute('UPDATE reads SET state=?, receipt=? WHERE key=?',
                    ('completed', json.dumps(result, ensure_ascii=False), key))
            return result

    def cached_detail(self, binding, url):
        with closing(sqlite3.connect(self.db)) as con, con:
            rows = con.execute('SELECT receipt FROM reads WHERE namespace=? AND state=? ORDER BY created DESC',
                (self.namespace(binding), 'completed')).fetchall()
        return next((r for value in rows if (r := json.loads(value[0])).get('operation') == 'detail'
            and r.get('source_url') == url and r.get('status') == 'ok'), None)

    def cached_page(self, binding, url, page):
        with closing(sqlite3.connect(self.db)) as con, con:
            rows = con.execute('SELECT receipt FROM reads WHERE namespace=? AND state=? ORDER BY created DESC',
                (self.namespace(binding), 'completed')).fetchall()
        return next((r for value in rows if (r := json.loads(value[0])).get('operation') == 'comments'
            and r.get('source_url') == url and r.get('requested_page') == page), None)


def create_server(workspace, receipts, max_http):
    workspace = Path(workspace).resolve(strict=True)
    store = ReceiptStore(receipts, max_http)
    server = FastMCP('research-social-content')
    annotations = ToolAnnotations(readOnlyHint=True, destructiveHint=False,
        idempotentHint=True, openWorldHint=True)

    def scope(db, run_id, question_sha256, prompt_id, platform=None):
        path = Path(db).resolve(strict=True)
        if not path.is_relative_to(workspace):
            raise ValueError('Research database must be within configured workspace')
        loader = lambda: social.state_from_db(path)
        social.gate(loader(), run_id, question_sha256, prompt_id, platform)
        return loader, {'db': str(path), 'run_id': run_id,
                        'question_sha256': question_sha256, 'prompt_id': prompt_id}

    def wrapped(value):
        error = value.get('stop_route', False) or value.get('status') in {'stopped', 'access_rejected'}
        return CallToolResult(isError=bool(error), structuredContent=value,
            content=[TextContent(type='text', text=json.dumps(value, ensure_ascii=False))])

    @server.tool(annotations=annotations)
    def plan_platform_search(db: str, run_id: str, question_sha256: str, prompt_id: str,
                             platform: str, terms: list[str], focus: str = '') -> CallToolResult:
        """Build a host-search action for one platform. It does not execute keyword search."""
        loader, binding = scope(db, run_id, question_sha256, prompt_id, platform)
        value = social.build_plan(loader(), run_id, question_sha256, prompt_id, {platform: terms}, focus)
        value['routes'] = [r for r in value['routes'] if r['platform'] == platform]
        return wrapped(value)

    @server.tool(annotations=annotations)
    def read_bilibili_video(db: str, run_id: str, question_sha256: str, prompt_id: str,
                            source_url: str) -> CallToolResult:
        """Fetch a known BV's description/author/parts; video transcript is outside this reader."""
        loader, binding = scope(db, run_id, question_sha256, prompt_id, 'bilibili')
        platform, url, _ = social.canonical_source(source_url)
        if platform != 'bilibili': raise ValueError('Expected a canonical Bilibili video')
        value = store.call(binding, ['bili-detail', url],
            'bili-detail:'+url, lambda: bilibili_read(loader, run_id, question_sha256, prompt_id, url))
        return wrapped(value)

    @server.tool(annotations=annotations)
    def read_bilibili_comments(db: str, run_id: str, question_sha256: str, prompt_id: str,
                               source_url: str, page: int = 1) -> CallToolResult:
        """Read hot comments plus embedded reply subset; first call read_bilibili_video for this BV.

        Pages 1-2 only; page 2 needs a successful saved page 1. Pagination anomalies
        stop the route. Counts are not a proof of complete discussion coverage.
        """
        loader, binding = scope(db, run_id, question_sha256, prompt_id, 'bilibili')
        platform, url, _ = social.canonical_source(source_url)
        if platform != 'bilibili' or type(page) is not int or page not in (1, 2):
            raise ValueError('Expected a Bilibili video and page 1 or 2')
        detail = store.cached_detail(binding, url)
        if not detail: raise ValueError('First read video details in this run')
        previous = store.cached_page(binding, url, page-1) if page > 1 else None
        if page > 1 and (not previous or previous.get('stop_route') or previous.get('status') != 'ok'):
            raise ValueError('A successful previous page is required')
        value = store.call(binding, ['bili-comments', url, page],
            'bili-comments:'+url, lambda: bilibili_read(loader, run_id, question_sha256, prompt_id,
                url, 'comments', video_receipt=detail, page=page, previous=previous))
        return wrapped(value)

    @server.tool(annotations=annotations)
    def parse_reddit_page(db: str, run_id: str, question_sha256: str, prompt_id: str,
                          source_url: str, page_text: str) -> CallToolResult:
        """Extract actual original post and visible comments from host-returned ordinary Reddit page text.

        No live fetch. Requires URL-matched line-located host output; flattened
        parent/child hierarchy remains unknown. Index snippets are not accepted.
        """
        scope(db, run_id, question_sha256, prompt_id, 'reddit')
        if len(page_text.encode('utf-8')) > 2_000_000: raise ValueError('Page text too large')
        return wrapped(parse_reddit_public_text(page_text, source_url))

    @server.tool(annotations=annotations)
    def parse_tumblr_feed(db: str, run_id: str, question_sha256: str, prompt_id: str,
                          source_url: str, xml_text: str) -> CallToolResult:
        """Parse an already retrieved first-party RSS page, preserving explicit reblog attributions.

        No fetch. The feed window and quoted trail do not provide notes/comments
        or the global reblog graph. RSS body completeness stays unverified.
        """
        scope(db, run_id, question_sha256, prompt_id, 'tumblr')
        return wrapped(parse_tumblr_rss(xml_text, source_url))

    @server.tool(annotations=annotations)
    def read_tumblr_feed(db: str, run_id: str, question_sha256: str, prompt_id: str,
                         blog: str) -> CallToolResult:
        """Read one normal public Tumblr RSS page, without credentials, retries or notes/comments."""
        _, binding = scope(db, run_id, question_sha256, prompt_id, 'tumblr')
        import re
        if not re.fullmatch(r'[a-zA-Z0-9-]{1,64}', blog): raise ValueError('Invalid public blog name')
        blog = blog.lower()
        def read():
            scope(db, run_id, question_sha256, prompt_id, 'tumblr')
            result = read_tumblr_public_rss(blog)
            return {**result, 'stop_route': result.get('content') is None}
        value = store.call(binding, ['tumblr-rss', blog],
            'tumblr-rss:'+blog, read)
        return wrapped(value)

    @server.tool(annotations=annotations)
    def parse_visible_social_context(db: str, run_id: str, question_sha256: str, prompt_id: str,
                                      visible_json: str) -> CallToolResult:
        """Parse supplied ordinary-browser X, Xiaohongshu, TikTok, Weibo, Douyin or Tieba visible export.

        No fetch or browser control. Actual browser observation is separately
        evidenced; UI group locators and end markers do not certify server trees.
        """
        if len(visible_json.encode('utf-8')) > 2_000_000: raise ValueError('Visible export too large')
        value = json.loads(visible_json)
        if not isinstance(value, dict): raise ValueError('Expected a visible object')
        platform = platform_for_visible_schema(value.get('schema'))
        scope(db, run_id, question_sha256, prompt_id, platform)
        result = parse_tieba_json(visible_json) if platform == 'tieba' else parse_visible_social(value)
        return wrapped({**result, 'new_transport_attempts': 0, 'execution_mode': 'supplied_visible_export_parse'})

    @server.tool(annotations=annotations)
    def parse_youtube_visible_context(db: str, run_id: str, question_sha256: str, prompt_id: str,
                                       visible_json: str) -> CallToolResult:
        """Parse supplied public YouTube description/chapter/comment export, not automatic summaries.

        No fetch, playback or caption read. Selected bodies, displayed counts
        and UI reply grouping remain separate; a supplied export is not attested.
        """
        scope(db, run_id, question_sha256, prompt_id, 'youtube')
        if len(visible_json.encode('utf-8')) > 2_000_000: raise ValueError('Visible export too large')
        value = json.loads(visible_json)
        result = parse_visible_youtube(value)
        return wrapped({**result, 'new_transport_attempts': 0, 'execution_mode': 'supplied_visible_export_parse'})

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                           idempotentHint=True, openWorldHint=False))
    def parse_tumblr_visible_context(db: str, run_id: str, question_sha256: str, prompt_id: str,
                                      visible_json: str) -> CallToolResult:
        """Parse supplied visible-tumblr-conversation-v1 original/reblog text and visible comments.

        No fetch or browser access. Original, reblog-added text and comment
        authors remain distinct. Shared notes do not prove a direct response to
        the page reblog; UI grouping never certifies server parent IDs or full
        coverage. Supplied browser observations are not attested by this parser.
        """
        scope(db, run_id, question_sha256, prompt_id, 'tumblr')
        if len(visible_json.encode('utf-8')) > 2_000_000: raise ValueError('Visible export too large')
        value = json.loads(visible_json)
        result = parse_visible_tumblr(value)
        return wrapped({**result, 'new_transport_attempts': 0, 'execution_mode': 'supplied_visible_export_parse'})

    @server.tool(annotations=annotations)
    def parse_youtube_transcript_window(db: str, run_id: str, question_sha256: str, prompt_id: str,
                                         source_url: str, transcript_text: str,
                                         from_seconds: int = 0, to_seconds: int = 60,
                                         max_segments: int = 6) -> CallToolResult:
        """Read a bounded time window from a host-exported public YouTube transcript.

        No download or arbitrary file access. Header/video ID and time order
        must match; auto-generated captions are not verified human speech text.
        """
        scope(db, run_id, question_sha256, prompt_id, 'youtube')
        result = parse_transcript(transcript_text, source_url, from_seconds=from_seconds,
                                  to_seconds=to_seconds, max_segments=max_segments)
        return wrapped({**result, 'new_transport_attempts': 0, 'execution_mode': 'supplied_transcript_window_parse'})

    return server


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--workspace', required=True)
    ap.add_argument('--receipts', required=True)
    ap.add_argument('--max-http', type=int, default=12)
    args = ap.parse_args()
    if not 1 <= args.max_http <= 100: ap.error('max-http must be 1..100 per run')
    create_server(args.workspace, args.receipts, args.max_http).run(transport='stdio')

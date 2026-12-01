#!/usr/bin/env node
/* Anonymous Weibo child-comment reader using a vendored MIT SDK in guest mode.
 * Reads no user cookie, token, credential file or browser profile. Every page's
 * upstream JSON is saved as a hashed NDJSON receipt; every result is bounded.
 */
import { WeiboSDK } from '../assets/vendor/weibo-sdk-0.8.0/browser.mjs';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { resolve, dirname } from 'node:path';

function argsOf(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    if (!argv[i].startsWith('--')) continue;
    const key = argv[i].slice(2);
    const value = (argv[i + 1] && !argv[i + 1].startsWith('--')) ? argv[++i] : '1';
    out[key] = value;
  }
  return out;
}
const sha = (value) => createHash('sha256').update(value).digest('hex');
const args = argsOf(process.argv.slice(2));
if (!args['post-id'] || !args['roots-file'] || !args['output-dir']) {
  console.error('usage: node research_weibo_sdk_replies.mjs --post-id <id> --roots-file <json> --output-dir <dir> [--max-roots N] [--max-pages N] [--page-size N]');
  process.exit(2);
}
const rootsDoc = JSON.parse(readFileSync(resolve(args['roots-file']), 'utf8'));
const rootRows = Array.isArray(rootsDoc) ? rootsDoc : (rootsDoc.items || []);
const candidates = rootRows.map((row) => typeof row === 'string' ? { id: row, reply_count: null } : row)
  .filter((row) => row && row.id && (row.reply_count === null || row.reply_count > 0))
  .slice(0, Number(args['max-roots'] || 200));
const maxPages = Number(args['max-pages'] || 10);
const pageSize = Number(args['page-size'] || 20);
const outDir = resolve(args['output-dir']);
mkdirSync(outDir, { recursive: true });
const rawPath = resolve(outDir, 'raw-replies.ndjson');
const sdk = new WeiboSDK({ auth: 'guest' });
const lines = [];
const roots = [];
const replies = new Map();
let pages = 0;
let errors = 0;
for (const root of candidates) {
  const rootId = String(root.id);
  const record = { root_id: rootId, hint: root.reply_count ?? null, pages: 0, replies: 0, error: null };
  let maxId = null;
  for (let page = 0; page < maxPages; page += 1) {
    let raw;
    try {
      raw = await sdk.tweets.fetchRawReplies(args['post-id'], rootId, {
        ...(maxId ? { maxId } : {}), count: pageSize, flow: 1,
      });
    } catch (error) {
      record.error = String(error?.message || error).slice(0, 300);
      errors += 1;
      break;
    }
    const rawJson = JSON.stringify(raw || {});
    const digest = sha(rawJson);
    lines.push(JSON.stringify({ root_id: rootId, page: page + 1, sha256: digest, raw: raw || {} }));
    pages += 1;
    record.pages += 1;
    if (!raw || raw.ok !== 1 || !Array.isArray(raw.data) || raw.data.length === 0) break;
    for (const row of raw.data) {
      const id = String(row.idstr || row.id || '');
      if (!id) continue;
      replies.set(id, {
        id,
        root_id: rootId,
        text: row.text_raw || row.text || '',
        author: (row.user || {}).screen_name || '',
        created_at: row.created_at || '',
        like_count: row.like_counts ?? null,
      });
    }
    record.replies = replies.size;
    const next = Number(raw.max_id || 0);
    if (!next || next === maxId) break;
    maxId = next;
  }
  roots.push(record);
}
writeFileSync(rawPath, lines.join('\n') + '\n', 'utf8');
const result = {
  schema: 'research-weibo-sdk-replies-v1',
  retrieved_at: new Date().toISOString(),
  post_id: args['post-id'],
  auth: 'guest',
  cookie_file_read: false,
  token_read: false,
  browser_profile_read: false,
  automatic_retries: 0,
  roots_targeted: candidates.length,
  roots_read: roots.filter((row) => !row.error && row.replies > 0).length,
  hinted_replies: roots.reduce((sum, row) => sum + (row.hint || 0), 0),
  replies_read: replies.size,
  pages,
  errors,
  complete: false,
  roots,
  replies: [...replies.values()],
  limitations: [
    'Guest SDK mode uses a site-issued anonymous session only; no user cookie, token, credential file or browser profile is read.',
    'Only roots already exposed by the public comment window can be expanded; hidden or deleted replies stay unknown.',
    'Platform hinted counts are not coverage; the result is a bounded sample with complete=false.',
  ],
};
writeFileSync(resolve(outDir, 'weibo-sdk-replies-result.json'), JSON.stringify(result, null, 2) + '\n', 'utf8');
const vendored = readFileSync(new URL('../assets/vendor/weibo-sdk-0.8.0/browser.mjs', import.meta.url));
const manifest = {
  schema: 'research-weibo-sdk-replies-manifest-v1',
  sdk: { name: '@chilfish/weibo-sdk', version: '0.8.0', license: 'MIT', file: 'assets/vendor/weibo-sdk-0.8.0/browser.mjs', sha256: sha(vendored) },
  input: { file: resolve(args['roots-file']), sha256: sha(readFileSync(resolve(args['roots-file']))) },
  raw: { file: 'raw-replies.ndjson', bytes: lines.join('\n').length + 1, sha256: sha(readFileSync(rawPath)) },
  result: { file: 'weibo-sdk-replies-result.json', sha256: sha(readFileSync(resolve(outDir, 'weibo-sdk-replies-result.json'))) },
};
writeFileSync(resolve(outDir, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n', 'utf8');
console.log(JSON.stringify({ roots_targeted: result.roots_targeted, roots_read: result.roots_read, hinted_replies: result.hinted_replies, replies_read: result.replies_read, pages, errors, manifest: manifest.raw.sha256 }));

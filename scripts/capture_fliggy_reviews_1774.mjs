import { createRequire } from 'node:module';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import crypto from 'node:crypto';
const require = createRequire(import.meta.url);
const nmCandidates = [
  process.env.PLAYWRIGHT_NODE_MODULES,
  process.env.NODE_PATH,
  path.join(os.homedir(), '.cache', 'codex-runtimes', 'codex-primary-runtime', 'dependencies', 'node', 'node_modules'),
  path.join(process.env.LOCALAPPDATA || '', 'deep-research-loop', 'agent-reach', 'tools', 'browser-bridge', 'node_modules'),
].filter(Boolean);
let pw = null;
try { pw = require('playwright'); } catch {
  for (const d of nmCandidates) { try { pw = require(path.join(d, 'playwright')); break; } catch {} }
}
if (!pw) { console.error('playwright_unavailable'); process.exit(2); }
const { chromium } = pw;
const item = process.argv[2] || '19913996656';
const out = process.argv[3] || 'fliggy-capture';
fs.mkdirSync(out, { recursive: true });
(async () => {
  const browser = await chromium.launch({
    executablePath: 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    headless: true,
    args: ['--no-sandbox', '--disable-gpu'],
  });
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, locale: 'zh-CN' });
  const page = await context.newPage();
  await page.goto('https://traveldetail.fliggy.com/item.htm?id=' + item, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForTimeout(5000);
  const rows = [];
  let total = null;
  const ids = new Set();
  for (let n = 1; n <= 20; n++) {
    const res = await page.evaluate(async ({ item, n }) => {
      const u = 'https://traveldetail.fliggy.com/async/queryRateList.do?id=' + item + '&tagId=:0&pageNo=' + n + '&sort=0&pageSize=20';
      const r = await fetch(u, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      return { status: r.status, text: await r.text() };
    }, { item, n });
    const sha = crypto.createHash('sha256').update(res.text).digest('hex');
    fs.writeFileSync(out + '/rate-sort0-page' + n + '.json', res.text);
    let cells = [];
    try {
      const d = JSON.parse(res.text);
      const rl = d.module && d.module.rateList;
      if (rl) { total = rl.total; cells = rl.rateCellList || []; }
    } catch {}
    cells.forEach(x => ids.add(String(x.rateId)));
    rows.push({ page: n, status: res.status, bytes: Buffer.byteLength(res.text), sha256: sha, cells: cells.length, cumulative_unique: ids.size });
    if (cells.length < 20 || (total !== null && ids.size >= total)) break;
    await page.waitForTimeout(1000);
  }
  await browser.close();
  const result = { item, total_hinted: total, unique_rate_ids: ids.size, complete: total !== null && ids.size === total, pages: rows };
  fs.writeFileSync(out + '/capture-summary.json', JSON.stringify(result, null, 2));
  console.log(JSON.stringify({ total, unique: ids.size, complete: result.complete, pages: rows.length }));
})();

import { createRequire } from "node:module";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
const require = createRequire(import.meta.url);
const url = process.argv[2];
const out = process.argv[3];
if (!url || !out) { console.log(JSON.stringify({ok:false,error:"url_and_output_required"})); process.exit(2); }
const exe = process.env.RESEARCH_PUBLIC_BROWSER_EXE;
if (!exe || !existsSync(exe)) {
  console.log(JSON.stringify({ok:false, error:"browser_not_found"})); process.exit(2);
}
let pw;
try {
  const modules = process.env.PLAYWRIGHT_NODE_MODULES;
  pw = require(modules ? join(modules, "playwright") : "playwright");
} catch {
  console.log(JSON.stringify({ok:false, error:"playwright_node_modules_unavailable"})); process.exit(2);
}
const browser = await pw.chromium.launch({ executablePath: exe, headless: true,
  args: ["--no-sandbox", "--disable-gpu", "--disable-blink-features=AutomationControlled"] });
const ctx = await browser.newContext({ locale: "zh-CN", timezoneId: "Asia/Shanghai",
  viewport: { width: 1440, height: 900 },
  userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36" });
const page = await ctx.newPage();
let httpStatus = null;
try { const response = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 30000 });
  httpStatus = response ? response.status() : null; } catch (e) {}
await page.waitForSelector("#js-initialData", { timeout: 15000 }).catch(() => {});
const initial = await page.evaluate(() => {
  const node = document.querySelector("#js-initialData");
  return node ? node.textContent : null;
});
let data = null;
try { data = initial ? JSON.parse(initial) : null; } catch (e) {}
const found = [];
function walk(value, path, depth) {
  if (!value || typeof value !== "object" || depth > 24) return;
  if (Array.isArray(value)) {
    value.forEach((row, index) => walk(row, path + "[" + index + "]", depth + 1));
    return;
  }
  for (const [key, child] of Object.entries(value)) {
    if (key === "hotComment" && Array.isArray(child) && child.length) {
      found.push({ path: path + "." + key, rows: child });
    }
    walk(child, path + "." + key, depth + 1);
  }
}
walk(data, "root", 0);
const seen = new Set();
const comments = [];
for (const group of found) {
  for (const row of group.rows) {
    if (!row || typeof row !== "object" || !row.id || seen.has(String(row.id))) continue;
    seen.add(String(row.id));
    comments.push({
      id: String(row.id),
      content: String(row.content || ""),
      author_name: row.author && row.author.name ? String(row.author.name) : null,
      author_token: row.author && row.author.urlToken ? String(row.author.urlToken) : null,
      like_count: row.likeCount === undefined ? null : row.likeCount,
      child_comment_count: row.childCommentCount === undefined ? null : row.childCommentCount,
      created_time: row.createdTime === undefined ? null : row.createdTime,
      resource_type: row.resourceType || null,
      object_id: row.objectId === undefined ? null : row.objectId,
      permalink: row.url ? String(row.url) : null,
      tags: Array.isArray(row.commentTag) ? row.commentTag.map(t => t && t.text).filter(Boolean) : [],
      embedded_at: group.path,
    });
  }
}
const label = await page.evaluate(() => {
  const t = document.body && document.body.innerText ? document.body.innerText : "";
  const m = t.match(/(\d+)\s*条评论/);
  return m ? Number(m[1]) : null;
});
const result = {
  schema: "research-zhihu-question-hot-comments-v1",
  retrieved_at: new Date().toISOString(),
  url: page.url() || url,
  http_status: httpStatus,
  initial_data_sha256: initial ? createHash("sha256").update(initial, "utf8").digest("hex") : null,
  initial_data_bytes: initial ? Buffer.byteLength(initial, "utf8") : 0,
  comment_label: label,
  hot_comment_arrays: found.length,
  unique_comments: comments.length,
  comments,
  complete: false,
  authentication: "none",
  cookies_read: false,
  tokens_read: false,
  browser_profile_read: false,
  challenge_solved: false,
  identity_rotated: false,
  automatic_retries: 0,
  limitations: [
    "Only hot comments embedded in the public server-rendered initialData are read; the comment API still returns need_login in this environment.",
    "A page can return HTTP 403 while still rendering public question content; status alone is not used as content evidence.",
    "Site-issued redirect/session values are never persisted; only public comment fields and a SHA-256 of initialData are retained.",
    "The visible comment label is a hint, not coverage; child replies and hidden/deleted comments are not inferred.",
  ],
};
mkdirSync(out, { recursive: true });
writeFileSync(join(out, "result.json"), JSON.stringify(result, null, 2) + "\n", "utf8");
console.log(JSON.stringify({ ok: true, http_status: httpStatus,
  hot_comment_arrays: found.length, unique_comments: comments.length,
  comment_label: label, initial_data_sha256: result.initial_data_sha256 }));
await browser.close();

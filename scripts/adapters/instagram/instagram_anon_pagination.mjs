import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const { chromium } = require(process.argv[2] + "/playwright");
const fs = require("node:fs");
const path = require("node:path");

const OUTDIR = process.argv[3];
const SC = process.argv[4];
const MAXPAGES = Number(process.argv[5] || 200);
const PROXY = (process.argv[6] || process.env.HTTPS_PROXY || process.env.HTTP_PROXY || "");
const WAIT_MS = Number(process.argv[7] || 8000);
const DOC = "29066632289630283";
const FRIENDLY = "PolarisLoggedOutDesktopWWWPostCommentsPaginationQuery";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
fs.mkdirSync(path.join(OUTDIR, "raw"), { recursive: true });

const SSR_JS = `(()=>{const found=[],comments=[];const walk=o=>{if(!o||typeof o!=='object')return;
 if(o.comments_connection&&Array.isArray(o.comments_connection.edges)){const c=o.comments_connection;
  found.push({media_id:String(o.id||''),edges:c.edges.length,page_info:c.page_info||null});
  for(const e of c.edges){const n=e.node;if(n)comments.push({pk:n.pk||n.id||null,text:n.text||null,author:n.user?.username||null,created_at:n.created_at??null});}}
 for(const k of Object.keys(o))walk(o[k]);};
 [...document.querySelectorAll('script')].forEach(s=>{const t=s.textContent||'';if(!t.trim().startsWith('{'))return;try{walk(JSON.parse(t));}catch(e){}});
 return {comments,found,script_count:document.querySelectorAll('script').length};})()`;

function write(name, obj) { fs.writeFileSync(path.join(OUTDIR, name), typeof obj === "string" ? obj : JSON.stringify(obj, null, 2)); }

(async () => {
 const browser = await chromium.launch({ executablePath: EDGE, headless: true, proxy: { server: PROXY }, args: ["--no-sandbox"] });
 const ctx = await browser.newContext({ viewport: { width: 1400, height: 1000 } });
 const page = await ctx.newPage();
 const captured = [];
 page.on("request", r => { if (r.url().includes("/api/graphql") && r.method() === "POST") captured.push({ headers: r.headers(), postData: r.postData() || "" }); });
 await page.goto(`https://www.instagram.com/p/${SC}/`, { waitUntil: "domcontentloaded", timeout: 90000 });
 await page.waitForTimeout(WAIT_MS);
 const ssr = await page.evaluate(SSR_JS);
 const conn = (ssr.found || []).find(x => x.media_id) || (ssr.found || [])[0] || {};
 const m = String(conn.media_id || "").match(/POLARIS_(\d+)/);
 const media_id = m ? m[1] : null;
 const template = captured.find(r => (r.postData || "").includes("fetchPolarisLoggedOutExperimentQuery")) || captured.find(r => (r.postData || "").includes("fb_api_req_friendly_name")) || null;
 if (!template || !media_id || !(conn.page_info || {}).end_cursor) {
   write("browser-summary.json", { schema:"insta-anon-pagination-v1", status:"failed", reason: !template ? "NO_GRAPHQL_TEMPLATE" : !media_id ? "NO_MEDIA_ID" : "NO_SSR_CURSOR", ssr_comments:ssr.comments.length, ssr_connections:ssr.found, captured_friendly_count:captured.length });
   console.log(JSON.stringify({status:"failed",reason:!template?"NO_GRAPHQL_TEMPLATE":!media_id?"NO_MEDIA_ID":"NO_SSR_CURSOR",ssr:ssr.comments.length}));
   await browser.close(); return;
 }
 let cursor = conn.page_info.end_cursor;
 const pages = [], comments = [], seen = new Set();
 let stop = "MAX_PAGES";
 for (let i = 0; i < MAXPAGES; i++) {
   const variables = JSON.stringify({ after: cursor, first: 24, media_id });
   const res = await page.evaluate(async ({ template, DOC, FRIENDLY, variables }) => {
     const headers = {};
     for (const [k, v] of Object.entries(template.headers || {})) if (!["host","content-length","accept-encoding","connection","origin"].includes(k.toLowerCase())) headers[k] = v;
     headers["content-type"] = "application/x-www-form-urlencoded";
     headers["x-fb-friendly-name"] = FRIENDLY;
     const body = new URLSearchParams(template.postData);
     body.set("doc_id", DOC); body.set("fb_api_req_friendly_name", FRIENDLY); body.set("variables", variables);
     const r = await fetch("/api/graphql", { method: "POST", body: body.toString(), headers, credentials: "same-origin" });
     return { status: r.status, text: await r.text() };
   }, { template, DOC, FRIENDLY, variables });
   const name = `raw/page-${String(i).padStart(3,"0")}.json`;
   write(name, res.text);
   let parsed = null; try { parsed = JSON.parse(res.text); } catch(e) {}
   const c = parsed?.data?.xig_polaris_media?.comments_connection;
   const edges = c?.edges || [], info = c?.page_info || {};
   let added = 0;
   for (const e of edges) { const n = e?.node; if (!n) continue; const id = n.pk || n.id; if (id && !seen.has(id)) { seen.add(id); added++; comments.push({ pk:id, text:n.text||null, author:n.user?.username||null, created_at:n.created_at??null, child_count:n.child_comment_count??null, parent_id:n.parent_comment_id||null }); } }
   const err = parsed?.errors?.[0] || null;
   pages.push({ index:i, status:res.status, raw_file:name, bytes:res.text.length, edges:edges.length, added, total_unique:seen.size, has_next_page:!!info.has_next_page, end_cursor_present:!!info.end_cursor, error_code:err?.code||null, error_message:err?.message||null });
   if (err) { stop = "GRAPHQL_ERROR"; break; }
   if (!info.has_next_page || !info.end_cursor) { stop = "CURSOR_EXHAUSTED"; break; }
   if (info.end_cursor === cursor) { stop = "CURSOR_REPEAT"; break; }
   cursor = info.end_cursor;
 }
 write("browser-summary.json", { schema:"insta-anon-pagination-v1", status: pages.length ? "ok" : "failed", shortcode:SC, media_id, doc_id:DOC, friendly:FRIENDLY, stop_reason:stop, ssr_comments:ssr.comments, ssr_connections:ssr.found, pages, unique_comments:seen.size, comments, no_user_login:true, no_cookie_file_read:true, no_token_persisted:true, complete:false });
 console.log(JSON.stringify({ status: pages.length ? "ok" : "failed", media_id, pages:pages.length, unique:seen.size, stop }));
 await browser.close();
})().catch(e => { console.error("ERR", e.message); process.exit(1); });

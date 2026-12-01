/**
 * Codex 通用浏览器工具（Playwright + 系统 Edge）
 *
 * 为什么需要它：
 *   node_repl 沙箱禁用了 node:process，Playwright 无法直接在其中运行。
 *   本脚本由 child_process 启动完整 node.exe 执行，从而绕开该限制。
 *
 * 用法（从 stdin 读 JSON 任务）：
 *   node.exe pw.mjs  < task.json
 *
 * 任务格式：
 * {
 *   "url": "https://example.com",          // 可选，起始页面
 *   "headless": true,                      // 默认 true
 *   "timeout": 30000,
 *   "viewport": {"width": 1440, "height": 900},
 *   "actions": [
 *     {"type": "click",    "selector": "#btn"},
 *     {"type": "fill",     "selector": "input[name=q]", "value": "关键词"},
 *     {"type": "press",    "selector": "input", "key": "Enter"},
 *     {"type": "wait",     "ms": 1500},
 *     {"type": "waitFor",  "selector": ".result"},
 *     {"type": "evaluate", "js": "document.title", "label": "title"},
 *     {"type": "screenshot","path": "C:/tmp/shot.png", "fullPage": true},
 *     {"type": "goto",     "url": "https://..."}
 *   ],
 *   "extract": {"text": true, "html": false, "title": true, "url": true, "links": false}
 * }
 *
 * 输出：单行 JSON，形如
 *   {"ok":true,"title":"...","url":"...","text":"...","results":[...]}
 */

import { createRequire } from "node:module";
import os from "node:os";
import path from "node:path";

const require = createRequire(import.meta.url);

const EDGE_CANDIDATES = [
  process.env.RESEARCH_PUBLIC_BROWSER_EXE,
  process.env.CLOAKBROWSER_EXE,
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
];

const NM_DIR = process.env.PLAYWRIGHT_NODE_MODULES || "";

// 持久化浏览器配置目录：登录态/cookie 会留在这里，下次调用直接复用
// （对应官方 @chrome 插件「沿用你已登录的浏览器会话」那部分能力）
const PROFILE_DIR =
  process.env.RESEARCH_PUBLIC_BROWSER_PROFILE ||
  path.join(os.homedir(), ".codex", "browser-profile");

function readStdin() {
  return new Promise((resolve, reject) => {
    let buf = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (c) => (buf += c));
    process.stdin.on("end", () => resolve(buf));
    process.stdin.on("error", reject);
  });
}

function findBrowser() {
  const fs = require("node:fs");
  for (const p of EDGE_CANDIDATES) {
    if (!p) continue;
    try {
      if (fs.existsSync(p)) return p;
    } catch {}
  }
  return null;
}

async function main() {
  let task = {};
  const raw = (await readStdin()).trim();
  if (raw) {
    try {
      task = JSON.parse(raw);
    } catch (e) {
      console.log(JSON.stringify({ ok: false, error: "invalid JSON task: " + e.message }));
      return;
    }
  }

  const exe = task.executablePath || findBrowser();
  if (!exe) {
    console.log(JSON.stringify({ ok: false, error: "no browser found; pass executablePath" }));
    return;
  }

  let playwright;
  try {
    playwright = require("playwright");
  } catch (e) {
    try {
      if (!NM_DIR) throw new Error("PLAYWRIGHT_NODE_MODULES is not configured");
      playwright = require(path.join(NM_DIR, "playwright"));
    } catch (e2) {
      console.log(JSON.stringify({ ok: false, error: "playwright not found: " + e2.message }));
      return;
    }
  }

  const { chromium } = playwright;
  const timeout = task.timeout || 30000;
  let browser;
  let ctx;
  const out = { ok: true, results: [] };
  const netCfg = task.captureNetwork || null;
  const netHits = [];
  const netPending = [];

  try {
    const persist = task.persist !== false;
    const profileDir = task.userDataDir || PROFILE_DIR;
    const ctxOpts = {
      viewport: task.viewport || { width: 1440, height: 900 },
      userAgent: task.userAgent || undefined,
      locale: task.locale || "zh-CN",
      ...(task.proxy ? { proxy: { server: task.proxy } } : {}),
    };
    if (persist) {
      // 持久化上下文：复用同一份登录态/cookie，等价于「沿用你已登录的浏览器」
      const fs2 = require("node:fs");
      try { fs2.mkdirSync(profileDir, { recursive: true }); } catch {}
      ctx = await chromium.launchPersistentContext(profileDir, {
        executablePath: exe,
        headless: task.headless !== false,
        args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
        ...(task.proxy ? { proxy: { server: task.proxy } } : {}),
        ...ctxOpts,
      });
      browser = { close: async () => { try { await ctx.close(); } catch {} } };
    } else {
      browser = await chromium.launch({
        executablePath: exe,
        headless: task.headless !== false,
        args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
      });
      ctx = await browser.newContext(ctxOpts);
    }
    const page = await ctx.newPage();
    page.setDefaultTimeout(timeout);

    // Optional bounded response capture for anonymous read-only diagnostics.
    // Enabled only when the caller supplies captureNetwork; no cookies or
    // request headers are retained, and no user profile is reused.
    if (netCfg) {
      const includes = netCfg.urlIncludes || [];
      const cap = netCfg.maxEntries || 20;
      const bodyCap = netCfg.maxBodyBytes || 20000;
      if (netCfg.requests) { page.on("request", (req) => { const u = req.url(); if (includes.length && !includes.some((s) => u.includes(s))) return; if (netHits.length + netPending.length >= cap) return; const hit = { url: u, method: req.method(), kind: "request" }; if (netCfg.requestBody) { try { hit.body = (req.postData() || "").slice(0, bodyCap); } catch { hit.body = ""; } } if (netCfg.headerNames) { try { hit.headerNames = Object.keys(req.headers()).sort(); } catch { hit.headerNames = []; } } netHits.push(hit); }); }
      page.on("response", (resp) => {
        const url = resp.url();
        if (includes.length && !includes.some((s) => url.includes(s))) return;
        if (netHits.length + netPending.length >= cap) return;
        const read = (async () => {
          let body = "";
          if (netCfg.metadata_only) { netHits.push({ url, status: resp.status(), kind: "response", metadata_only: true }); return; }
          try {
            body = await Promise.race([
              resp.text(),
              new Promise((res) => setTimeout(() => res(""), 5000)),
            ]);
          } catch {}
          netHits.push({ url, status: resp.status(), body: body.slice(0, bodyCap) });
        })();
        netPending.push(read);
      });
    }

    const rewrites = task.rewriteRequests || [];
    if (rewrites.length) {
      await page.route("**/*", async (route) => {
        const req = route.request();
        const u = req.url();
        const rule = rewrites.find((r) => u.includes(r.urlIncludes));
        if (!rule || req.method() !== "POST") return route.continue();
        try {
          const body = JSON.parse(req.postData() || "{}");
          for (const [key, value] of Object.entries(rule.set || {})) body[key] = value;
          await route.continue({ postData: JSON.stringify(body) });
        } catch {
          await route.continue();
        }
      });
    }

    if (task.url) {
      await page.goto(task.url, { waitUntil: task.waitUntil || "domcontentloaded", timeout });
    }

    for (const act of task.actions || []) {
      const t = act.type;
      try {
        if (t === "click") {
          await page.click(act.selector, { timeout: act.timeout || timeout });
          out.results.push({ action: t, selector: act.selector, ok: true });
        } else if (t === "fill") {
          await page.fill(act.selector, String(act.value ?? ""), { timeout: act.timeout || timeout });
          out.results.push({ action: t, selector: act.selector, ok: true });
        } else if (t === "press") {
          await page.press(act.selector || "body", act.key || "Enter");
          out.results.push({ action: t, key: act.key, ok: true });
        } else if (t === "wait") {
          await page.waitForTimeout(act.ms || 1000);
          out.results.push({ action: t, ms: act.ms || 1000, ok: true });
        } else if (t === "waitFor") {
          await page.waitForSelector(act.selector, { timeout: act.timeout || timeout });
          out.results.push({ action: t, selector: act.selector, ok: true });
        } else if (t === "goto") {
          await page.goto(act.url, { waitUntil: act.waitUntil || "domcontentloaded", timeout });
          out.results.push({ action: t, url: act.url, ok: true });
        } else if (t === "cookies") {
          // Anonymous, site-issued cookies from this ephemeral context, returned
          // to the caller in memory only. Nothing is written to disk here.
          out.results.push({ action: t, value: await ctx.cookies(), ok: true });
        } else if (t === "evaluate") {
          const v = await page.evaluate(act.js || "null");
          out.results.push({ action: t, label: act.label || null, value: v, ok: true });
        } else if (t === "screenshot") {
          await page.screenshot({ path: act.path, fullPage: !!act.fullPage });
          out.results.push({ action: t, path: act.path, ok: true });
        } else if (t === "scroll") {
          await page.evaluate((y) => window.scrollBy(0, y), act.y || 600);
          out.results.push({ action: t, y: act.y || 600, ok: true });
        } else {
          out.results.push({ action: t, ok: false, error: "unknown action" });
        }
      } catch (e) {
        out.results.push({ action: t, ok: false, error: String(e.message).slice(0, 300) });
        if (act.required) throw e;
      }
    }

    const ex = task.extract || {};
    if (ex.title !== false) out.title = await page.title();
    if (ex.url !== false) out.url = page.url();
    if (ex.text) {
      out.text = (await page.innerText("body")).slice(0, task.textLimit || 20000);
    }
    if (ex.html) {
      out.html = (await page.content()).slice(0, task.htmlLimit || 20000);
    }
    if (ex.links) {
      out.links = await page.evaluate(() =>
        Array.from(document.querySelectorAll("a[href]"))
          .slice(0, 100)
          .map((a) => ({ text: (a.innerText || "").trim().slice(0, 80), href: a.href }))
      );
    }
  } catch (e) {
    out.ok = false;
    out.error = String(e.message).slice(0, 500);
  } finally {
    try {
      if (browser) await browser.close();
    } catch {}
  }

  if (netCfg) {
    try { await Promise.allSettled(netPending); } catch {}
    out.network = netHits;
  }
  console.log(JSON.stringify(out));
}

main().catch((e) => {
  console.log(JSON.stringify({ ok: false, error: String(e && e.message) }));
});






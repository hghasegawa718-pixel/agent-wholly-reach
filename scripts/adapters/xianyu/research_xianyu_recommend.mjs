import { createRequire } from "node:module";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
const require = createRequire(import.meta.url);
const cfgPath = process.argv[2];
const cfg = JSON.parse(fs.readFileSync(cfgPath, "utf8"));
const exeCandidates = [process.env.CLOAKBROWSER_EXE, "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe","C:/Program Files/Microsoft/Edge/Application/msedge.exe","C:/Program Files/Google/Chrome/Application/chrome.exe","/usr/bin/chromium","/usr/bin/google-chrome"].filter(Boolean);
const nmCandidates = [process.env.PLAYWRIGHT_NODE_MODULES, process.env.NODE_PATH, path.join(os.homedir(), ".cache", "codex-runtimes", "codex-primary-runtime", "dependencies", "node", "node_modules"), path.join(process.env.LOCALAPPDATA || "", "deep-research-loop", "agent-reach", "tools", "browser-bridge", "node_modules")].filter(Boolean);
let exe = null; for (const p of exeCandidates) { try { if (fs.existsSync(p)) { exe = p; break; } } catch {} }
let pw = null; try { pw = require("playwright"); } catch { for (const d of nmCandidates) { try { pw = require(path.join(d, "playwright")); break; } catch {} } }
if (!exe || !pw) { console.log(JSON.stringify({ ok:false, error:"browser_or_playwright_unavailable" })); process.exit(2); }
const JS = 'Array.from(document.querySelectorAll(\'a[href*="/item?id="]\')).map(a=>{const q=s=>a.querySelector(s);const t=q(\'[class*="row1-wrap-title"]\');const p=q(\'[class*="number--"]\');const w=q(\'[class*="price-desc"] [class*="text--"]\');const s=q(\'[class*="seller-text-wrap"]\');return {href:a.href,title:(t&&(t.getAttribute("title")||t.innerText)||"").slice(0,180),price:(p&&p.innerText||"").slice(0,20),want:(w&&w.innerText||"").slice(0,30),seller:(s&&s.getAttribute("title")||"").slice(0,50)}})';
const browser = await pw.chromium.launch({ executablePath: exe, headless: !!cfg.headless, args:["--no-sandbox","--disable-gpu","--disable-dev-shm-usage"] });
try {
  const ctx = await browser.newContext({ viewport:{width:1440,height:900}, locale:"zh-CN" });
  const page = await ctx.newPage();
  page.setDefaultTimeout(cfg.timeout || 40000);
  await page.goto(`https://www.goofish.com/item?id=${cfg.item_id}`, { waitUntil:"domcontentloaded", timeout: cfg.timeout || 40000 });
  await page.waitForTimeout(4500);
  for (let i=0;i<(cfg.scrolls||3);i++) { await page.evaluate(y=>window.scrollBy(0,y), 2200+i*1800); await page.waitForTimeout(2200); }
  const cards = await page.evaluate(JS);
  console.log(JSON.stringify({ ok:true, url:page.url(), title:await page.title(), cards }));
} finally { await browser.close(); }

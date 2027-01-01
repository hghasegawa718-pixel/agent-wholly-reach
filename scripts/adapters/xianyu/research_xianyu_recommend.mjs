import { createRequire } from "node:module";
import fs from "node:fs";
import path from "node:path";
const require = createRequire(import.meta.url);
const cfgPath = process.argv[2];
const cfg = JSON.parse(fs.readFileSync(cfgPath, "utf8"));
const exe = process.env.RESEARCH_PUBLIC_BROWSER_EXE;
if (!exe || !fs.existsSync(exe)) {
  console.log(JSON.stringify({ok:false, error:"browser_not_found"})); process.exit(2);
}
let pw;
try {
  const modules = process.env.PLAYWRIGHT_NODE_MODULES;
  pw = require(modules ? path.join(modules, "playwright") : "playwright");
} catch {
  console.log(JSON.stringify({ok:false, error:"playwright_node_modules_unavailable"})); process.exit(2);
}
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

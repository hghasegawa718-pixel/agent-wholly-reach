/** Qwen normal web guest dispatch with bounded site-local storage recovery. */
import fs from "node:fs";
import path from "node:path";
import os from "node:os";
import crypto from "node:crypto";
import {createRequire} from "node:module";
const require=createRequire(import.meta.url);
const NM=[process.env.PLAYWRIGHT_NODE_MODULES,process.env.NODE_PATH,path.join(os.homedir(),".cache","codex-runtimes","codex-primary-runtime","dependencies","node","node_modules"),path.join(process.env.LOCALAPPDATA||"","deep-research-loop","agent-reach","tools","browser-bridge","node_modules")].filter(Boolean);
let pw;try{pw=require("playwright")}catch(e){for(const d of NM){try{pw=require(path.join(d,"playwright"));break}catch{}}}
if(!pw){console.log(JSON.stringify({status:"adapter_stopped",reason:"playwright_unavailable"}));process.exit(2)}
function flags(argv){const f={};for(let i=0;i<argv.length;i++){const k=argv[i];if(k==="--send"){f.send=true;continue}if(k==="--headless"){f.headless=true;continue}if(!["--plan","--prompt","--output-dir","--url","--timeout"].includes(k)||f[k]!==undefined||i+1>=argv.length)throw Error("fixed_arguments_required");f[k]=argv[++i]}for(const k of ["--plan","--prompt","--output-dir"])if(!f[k])throw Error("plan_prompt_output_required");return f}
const f=flags(process.argv.slice(2));
const plan=JSON.parse(fs.readFileSync(f["--plan"],"utf8"));
if(plan.schema!=="research-qwen-web-guest-v1"||plan.send!==true)throw Error("send_plan_required");
const promptBytes=fs.readFileSync(f["--prompt"]);
const sha=crypto.createHash("sha256").update(promptBytes).digest("hex");
if(sha!==plan.sha256||promptBytes.length!==plan.bytes)throw Error("frozen_prompt_changed");
const prompt=promptBytes.toString("utf8");new TextDecoder("utf-8",{fatal:true}).decode(promptBytes);
const OUT=path.resolve(f["--output-dir"]);fs.mkdirSync(OUT,{recursive:true});
const rec={schema:"research-qwen-web-guest-result-v1",schema_plan:plan.schema,prompt_sha256:sha,prompt_bytes:promptBytes.length,maximum_sends:2,automatic_retries:1,cleared_site_data:false,cookie_values_read:false,token_values_read:false,browser_profile_read:false,attempts:[],model_display:null,public_received:false,public_characters:0,status:"executing",started_at:new Date().toISOString()};
function save(){fs.writeFileSync(path.join(OUT,"qwen-web-guest-result.json"),JSON.stringify(rec,null,2)+"\n","utf8")}
const executable="C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const context=await pw.chromium.launchPersistentContext(path.join(OUT,"dedicated-profile"),{executablePath:executable,headless:f.headless===true,viewport:{width:1440,height:900},locale:"zh-CN",args:["--no-sandbox","--disable-gpu"]});
const page=context.pages()[0]||await context.newPage();page.setDefaultTimeout(30000);
const timeout=Number(f["--timeout"]||plan.timeout||300000);
async function sendOnce(){
 const t=Date.now();const before=await page.evaluate(()=>document.body.innerText);
 await page.fill("textarea.message-input-textarea",prompt,{timeout:30000});
 const pre=await page.evaluate(async()=>{const t=document.querySelector("textarea.message-input-textarea").value;const b=new TextEncoder().encode(t);const h=await crypto.subtle.digest("SHA-256",b);return{chars:t.length,bytes:b.length,sha256:Array.from(new Uint8Array(h)).map(x=>x.toString(16).padStart(2,"0")).join(""),model:document.querySelector("[aria-label=\"Select Model\"]")?.innerText||null}});
 if(pre.sha256!==sha)throw Error("page_input_hash_mismatch");rec.model_display=pre.model||rec.model_display;
 await page.locator("button.send-button").first().click({timeout:10000});
 const deadline=Date.now()+timeout;let answer="",stable=0,last="",login=false;
 while(Date.now()<deadline){
  await page.waitForTimeout(2500);
  const s=await page.evaluate(()=>({body:document.body.innerText,answers:Array.from(document.querySelectorAll(".response-message-content.t2t.phase-answer")).map(e=>e.innerText),stop:Array.from(document.querySelectorAll("button")).some(b=>/停止|stop/i.test((b.innerText||"")+" "+(b.getAttribute("aria-label")||"")))}));
  login=/请确认你的年龄|欢迎使用Qwen|登录解锁/.test(s.body);
  const joined=(s.answers||[]).join("\n\n---\n\n").trim();
  if(joined){if(joined===last&&!s.stop){stable++;if(stable>=3){answer=joined;break}}else stable=0;last=joined}
  if(Date.now()-t>20000&&!joined&&!s.stop&&!login){break}
 }
 const after=await page.evaluate(()=>document.body.innerText);
 rec.attempts.push({at:Date.now(),elapsed_ms:Date.now()-t,input_sha256:pre.sha256,input_bytes:pre.bytes,model:pre.model,login_prompt:login,answer_characters:answer.length,body_before_chars:before.length,body_after_chars:after.length});
 save();return{answer,login};
}
try{
 await page.goto(f["--url"]||"https://chat.qwen.ai/",{waitUntil:"domcontentloaded",timeout:60000});await page.waitForTimeout(3000);
 let r=await sendOnce();
 if(r.login){
  rec.cleared_site_data=true;
  await context.clearCookies({domain:"chat.qwen.ai"});await context.clearCookies({domain:".qwen.ai"});
  await page.evaluate(()=>{try{localStorage.clear()}catch{};try{sessionStorage.clear()}catch{}});
  await page.reload({waitUntil:"domcontentloaded",timeout:60000});await page.waitForTimeout(3000);
  r=await sendOnce();
 }
 if(r.answer){rec.public_received=true;rec.public_characters=r.answer.length;fs.writeFileSync(path.join(OUT,"answer.first.txt"),r.answer+"\n","utf8")}
 rec.status=rec.public_received?"public_reply_received":"no_public_reply";
}catch(e){rec.status="failed";rec.error=String(e&&e.message||e)}finally{rec.finished_at=new Date().toISOString();save();await context.close()}
console.log(JSON.stringify({status:rec.status,public_received:rec.public_received,characters:rec.public_characters,attempts:rec.attempts.length,cleared:rec.cleared_site_data,error:rec.error||null}));
if(!rec.public_received)process.exitCode=2;

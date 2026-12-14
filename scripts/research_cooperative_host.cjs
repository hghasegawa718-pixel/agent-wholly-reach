'use strict';
// Task host for a cooperative arm. The released Skill/runtime remains frozen.
// No network, auth, model selection or automatic source judgment is implemented here.
const fs=require('node:fs/promises'),path=require('node:path'),crypto=require('node:crypto');
const execFile=require('node:util').promisify(require('node:child_process').execFile);
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const stable=v=>JSON.stringify(v,(_,x)=>x&&typeof x==='object'&&!Array.isArray(x)?Object.fromEntries(Object.keys(x).sort().map(k=>[k,x[k]])):x);
async function createResearchHost(actor,{workspace}={}){
 if(typeof workspace!=='string'||!path.isAbsolute(workspace))throw Error('Explicit absolute task workspace required');
 const P=path.resolve(workspace),S=path.join(P,'skill');
 const config=JSON.parse(await fs.readFile(path.join(P,'harness/host-manifest.json'),'utf8'));
 if(!Object.hasOwn(config.actors,actor))throw Error('Unknown cooperative actor');
 const coordinatorActor=config.coordinator_actor;
 if(typeof coordinatorActor!=='string'||!Object.hasOwn(config.actors,coordinatorActor))throw Error('Explicit coordinating role required');
 const rule=config.actors[actor],F=path.join(P,config.frozen_directory),D=path.join(S,actor);
 await fs.mkdir(D,{recursive:true});
 const manifest=JSON.parse(await fs.readFile(path.join(P,'frozen-manifest.json'),'utf8'));
 async function pin(){
  if(sha(await fs.readFile(__filename))!==config.host_sha256||sha(await fs.readFile(path.join(P,'frozen-manifest.json')))!==config.frozen_manifest_sha256)throw Error('Pinned host or manifest changed');
  if(sha(await fs.readFile(path.join(P,'harness/cooperative-ledger-host.py')))!==config.ledger_gate_sha256)throw Error('Pinned ledger writer changed');
  for(const [name,h] of Object.entries(manifest.files))if(sha(await fs.readFile(path.join(F,name)))!==h)throw Error('Frozen Skill source changed');
 }
 async function rawCLI(args){
  const r=await execFile(config.python_executable||'python',['-B','-X','utf8',path.join(F,'scripts/research_runtime.py'),'--db',path.join(S,'runtime.sqlite'),...args],{encoding:'utf8',maxBuffer:5000000});
  return {exit_code:0,...JSON.parse(r.stdout)};
 }
 async function phaseGuard(){
  const phase=JSON.parse(await fs.readFile(path.join(S,'phase.json'),'utf8'));
  if(phase.status!=='research'||!phase.allowed_actors.includes(actor))throw Error('Actor research phase is not active');
 }
 async function cli(args){
  const common=['status','assess','context','gap-observation','note','lead','lead-observation','lead-status','review-binding'];
  const coordination=['gap','resolve','compress'];
  if(!common.includes(args[0])&&!(actor===coordinatorActor&&coordination.includes(args[0])))throw Error('Runtime operation outside actor role');
  const id=args[args.indexOf('--id')+1];
  if(args[0]==='note'&&!new RegExp('^N'+rule.prefix+'[0-9]{2,}$').test(id||''))throw Error('Note outside actor namespace');
  if(args[0]==='lead'&&!new RegExp('^L'+rule.prefix+'[0-9]{2,}$').test(id||''))throw Error('Lead outside actor namespace');
  if(args[0]==='lead-status'&&actor!==coordinatorActor&&!new RegExp('^L'+rule.prefix+'[0-9]{2,}$').test(id||''))throw Error('Other actor lead must be adjudicated by coordinator');
  if(!['status','assess','context','gap-observation','lead-observation','review-binding'].includes(args[0]))await phaseGuard();
  return rawCLI(args);
 }
 const {createResultStore}=require(path.join(F,'scripts/research_result_store.cjs'));
 const store=createResultStore({directory:path.join(D,'raw'),maxBytes:8*1024*1024});
 const permits=new Map(),artifacts=new Map(),localAttempts=new Set();
 async function budget(){
  const s=await rawCLI(['status']);
  const actions=Object.values(s.actions).filter(a=>a.actor===actor&&a.started_at!==undefined);
  return {actor,unit:'actual dispatches including web and local reads; failures count',actor_dispatched:actions.length,actor_limit:rule.max_calls??null,actor_remaining:rule.max_calls===undefined?null:Math.max(0,rule.max_calls-actions.length),web_dispatched:actions.filter(a=>a.capability==='web').length,local_dispatched:actions.filter(a=>a.capability==='local').length,whole:s.budget,
   completed:actions.filter(a=>a.status==='completed'||a.status==='failed').length,
   pending:actions.filter(a=>a.status==='running'||a.status==='uncertain').map(a=>a.id)};
 }
 async function prepare(spec){return store.guardedPrepare(async()=>{
  await pin();await phaseGuard();
  const free=await fs.statfs(S);if(Number(free.bavail)*Number(free.bsize)<2*1024**3)throw Error('Storage headroom below2GiB');
  const supported=Object.hasOwn(config.operations,spec.capability)&&config.operations[spec.capability].includes(spec.kind);
  if(!new RegExp('^A'+rule.prefix+'[0-9]{2,}$').test(spec.id)||!supported||!/^Q[0-9]{3,}$/.test(spec.gap)||!spec.payload||typeof spec.payload!=='object'||Array.isArray(spec.payload))throw Error('Action outside pinned actor contract');
  const value={...spec,actor},file=path.join(D,spec.id+'.request.json');
  let existing;
  try{existing=JSON.parse(await fs.readFile(file,'utf8'));}catch(e){if(e.code!=='ENOENT')throw e;}
  if(existing&&stable(existing)!==stable(value))throw Error('Existing action request differs; never overwrite');
  if(!existing)await fs.writeFile(file,JSON.stringify(value,null,2),{flag:'wx'});
  const state=await rawCLI(['status']);
  if(state.budget.limit!==config.budget||state.max_inflight!==config.max_inflight)throw Error('Shared budget/concurrency configuration changed');
  if(state.actor_limits?.[actor]!==rule.max_calls)throw Error('Persisted actor limit differs from pinned role configuration');
  const known=state.actions[spec.id];
  if(known&&known.status!=='queued')return {dispatch:false,existing_action:spec.id,status:known.status,receipt:known.receipt||null,automatic_replay:false};
  if(rule.max_calls!==undefined&&Object.values(state.actions).filter(a=>a.actor===actor&&a.started_at!==undefined).length>=rule.max_calls)return {dispatch:false,reason:'actor_budget_limit',automatic_replay:false};
  if(!known){
   const queued=await rawCLI(['enqueue','--spec',file]);
   if(queued.deduplicated_to)return {dispatch:false,...queued,automatic_replay:false};
  }
  const p=await rawCLI(['begin','--id',spec.id]);
  // A queued action can be attempted later with exactly the same request.
  // Running/uncertain/completed actions above are never dispatched again.
  if(p.dispatch===true){
   await fs.writeFile(path.join(D,spec.id+'.permit.json'),JSON.stringify(p,null,2),{flag:'wx'});
   permits.set(spec.id,p.action);
  }
  return p;
 })();}
 async function persist(id,result){const a=permits.get(id);if(!a)throw Error('Original in-memory permit missing; reconcile without replay');const ref=await store.persist(a,result);artifacts.set(id,{path:ref.path,sha256:ref.sha256,bytes:ref.bytes});return ref;}
 async function executeLocal(id){
  const a=permits.get(id);if(!a||a.capability!=='local'||a.kind!=='read_text')throw Error('Actual local-read permit required');
  // Consume before the first await: concurrent calls cannot both use one permit.
  if(localAttempts.has(id))throw Error('Local execution already attempted; inspect original result without replay');
  localAttempts.add(id);
  await pin();await phaseGuard();
  const current=(await rawCLI(['status'])).actions[id];
  if(!current||current.status!=='running')throw Error('Local action is no longer running; no replay');
  const file=await fs.realpath(path.resolve(a.payload.path)),allowed=await fs.realpath(S);
  const identity=x=>process.platform==='win32'?x.toLowerCase():x;
  if(!identity(file).startsWith(identity(allowed+path.sep)))throw Error('Local read outside study evidence root');
  const b=await fs.readFile(file);if(b.length>8*1024*1024)throw Error('Select a bounded indexed source');
  const hash=sha(b);if(a.payload.source_sha256!==undefined&&a.payload.source_sha256!==hash)throw Error('Cached source identity changed');
  const text=new TextDecoder('utf-8',{fatal:true}).decode(b),start=a.payload.start??0,size=a.payload.chars??6000;
  if(!Number.isSafeInteger(start)||start<0||!Number.isSafeInteger(size)||size<1||size>50000)throw Error('Invalid local text window');
  return {path:file,source_sha256:hash,start,text:text.slice(start,start+size),truncated:start+size<text.length,authority:'Actual saved-byte window only; not source authenticity or semantic approval'};
 }
 async function finish(id,observation){
  await pin();
  const a=permits.get(id),ref=artifacts.get(id);if(!a||!ref)throw Error('Original permit/result missing');
  const r=await rawCLI(['finish','--id',id,'--token',a.token,'--result-file',ref.path,'--expected-result-sha256',ref.sha256,'--expected-result-bytes',String(ref.bytes),'--outcome',observation.outcome,'--summary',observation.summary]);
  await fs.writeFile(path.join(D,id+'.receipt.json'),JSON.stringify(r,null,2));
  if(r.saved||r.idempotent)store.forgetAfterConfirmedReceipt(a,r);
  return r;
 }
 async function note(id,gap,action,relation,text,family){
  if(!new RegExp('^N'+rule.prefix+'[0-9]{2,}$').test(id))throw Error('Wrong note namespace');
  return cli(['note','--id',id,'--gap',gap,'--action',action,'--relation',relation,'--text',text,'--family',family]);
 }
 async function readLedger(){await pin();const b=await fs.readFile(path.join(S,'research-state.json'));return {state:JSON.parse(b.toString('utf8')),sha256:sha(b),bytes:b.length};}
 async function commitLedger({state,expectedSha256}){
  if(actor!==coordinatorActor)throw Error('Only coordinator writes canonical ledger');
  await pin();await phaseGuard();if(!/^[a-f0-9]{64}$/.test(expectedSha256||''))throw Error('Actual read ledger identity required');
  const proposal=path.join(D,'ledger-proposal-'+crypto.randomUUID()+'.json');await fs.writeFile(proposal,JSON.stringify(state,null,2),{flag:'wx'});
  const r=await execFile(config.python_executable||'python',['-B','-X','utf8',path.join(P,'harness/cooperative-ledger-host.py'),'--workspace',S,'--frozen',F,'--manifest',path.join(P,'frozen-manifest.json'),'--state',path.join(S,'research-state.json'),'--proposal',proposal,'--expected-sha256',expectedSha256],{encoding:'utf8',maxBuffer:5000000});
  const receipt=JSON.parse(r.stdout);if(receipt.saved!==true)throw Error('Canonical ledger commit not confirmed');
  await fs.writeFile(proposal+'.receipt.json',JSON.stringify(receipt,null,2),{flag:'wx'});return receipt;
 }
 await pin();
 return {actor,directory:D,prepare,persist,finish,executeLocal,note,cli,budget,readLedger,commitLedger,
  uncertain:(id,stage)=>rawCLI(['uncertain','--id',id,'--reason','Actual host interruption at '+stage+'; inspect original action, never automatically replay']),
  resolveObserved:async(packet,status,reason)=>{if(actor!==coordinatorActor)throw Error('Only coordinator adjudicates shared gaps');if(!packet?.observation?.gap_id||!/^[a-f0-9]{64}$/.test(packet.observed_gap_sha256||''))throw Error('Actual gap observation required');return cli(['resolve','--gap',packet.observation.gap_id,'--status',status,'--reason',reason,'--observed-gap-sha256',packet.observed_gap_sha256]);}};
}
module.exports={createResearchHost};

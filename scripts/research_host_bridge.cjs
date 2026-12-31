'use strict';
// Host-injected adapters only: no credentials, network, filesystem or arbitrary execution here.
// Keep prepare -> tool -> durable artifact -> observation in ONE awaited host control flow.
// The researcher still judges evidence relevance; this module enforces dispatch/receipt order.
class BridgeError extends Error {
  constructor(stage, message, actionId=null) {
    super(message); this.name='BridgeError'; this.stage=stage; this.actionId=actionId;
    this.automaticReplay=false;
  }
}
const UUID=/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;
// Additional patterns come only from trusted host configuration, never action payloads.
// A full-record match binds either a named URL or the legacy [source JSON, URL: error] pair.
const DEFAULT_WEB_OPEN_FAILURE_PATTERNS = Object.freeze([
  /^Internal Error \(\)\r?\ncite[^\r\n]+ \[wordlim: \d+\] Source: open\((\{[^\r\n]+\})\);\s*\r?\nFailed to fetch ([^\r\n]+)$/,
]);
function compileFailurePatterns(extra=[]) {
  if (!Array.isArray(extra)) throw new BridgeError('configuration','webOpenFailurePatterns must be an array');
  return [...DEFAULT_WEB_OPEN_FAILURE_PATTERNS, ...extra.map((pattern,i)=>{
    try {
      if (pattern instanceof RegExp) return new RegExp(pattern.source,pattern.flags.replace(/[gy]/g,''));
      if (typeof pattern==='string' && pattern.trim()) return new RegExp(pattern);
    } catch { /* Report the config index without echoing host data. */ }
    throw new BridgeError('configuration',`Invalid webOpenFailurePatterns[${i}]`);
  })];
}
function failureRef(record,patterns) {
  for (const pattern of patterns) {
    const m=pattern.exec(record);
    if (!m || m[0]!==record) continue;
    if (typeof m.groups?.url==='string') return m.groups.url;
    if (typeof m[1]!=='string' || typeof m[2]!=='string') continue;
    let source; try { source=JSON.parse(m[1]); } catch { continue; }
    if (typeof source?.ref_id==='string' && m[2].startsWith(source.ref_id+': ')) return source.ref_id;
  }
  return null;
}
function failedTransport(result,action,webOpenFailurePatterns) {
  return detectFailure(result,action,compileFailurePatterns(webOpenFailurePatterns));
}
// Recognize only a complete, known web open error envelope for every requested URL.
// Partial/mixed/unknown formats remain the researcher's classification responsibility.
function detectFailure(result,action,patterns) {
  if(action.capability!=='web' || typeof result!=='string') return null;
  const p=action.payload, opens=p.open;
  if(!Array.isArray(opens) || !opens.length ||
      Object.entries(p).some(([k,v])=>k!=='open' && k!=='response_length' && v!=null)) return null;
  const records=result.trim().split(/-{80}\r?\n/);
  if(records.length!==opens.length) return null;
  const pending=opens.map(x=>x && x.ref_id);
  if(pending.some(x=>typeof x!=='string' || !/^https?:\/\//.test(x))) return null;
  for(const record of records) {
    const index=pending.indexOf(failureRef(record.trim(),patterns));
    if (index<0) return null;
    pending.splice(index,1);
  }
  return {kind:'complete_web_open_failure',count:opens.length};
}
function guardObservation(result,action,proposed,webOpenFailurePatterns) {
  return adjustObservation(proposed,failedTransport(result,action,webOpenFailurePatterns));
}
function adjustObservation(proposed,failure) {
  if(!failure || proposed.outcome!=='useful') return {observation:proposed,adjustment:null};
  return {observation:{outcome:'failed',summary:`Transport guard: all ${failure.count} requested opens returned complete failure records; choose a different retrieval route. Original proposed useful summary (superseded): ${proposed.summary}`,
    transport_guard:{...failure,proposed_observation:proposed}},adjustment:failure};
}
async function runOne({prepare, adapters, persist, classify, finish, uncertain, webOpenFailurePatterns}) {
  const patterns=compileFailurePatterns(webOpenFailurePatterns); // reject bad configuration before dispatch
  if (![prepare,persist,classify,finish,uncertain].every(x=>typeof x==='function'))
    throw new BridgeError('configuration','Explicit prepare/persist/classify/finish/uncertain adapters required');
  const permit=await prepare(); // A failed CLI is data, never permission to invoke a tool.
  if (!permit || permit.exit_code!==0 || permit.dispatch!==true)
    throw new BridgeError('prepare','No successful durable dispatch; host tool was not invoked');
  const action=permit.action;
  if (!action || action.status!=='running' || !UUID.test(action.token||'') ||
      typeof action.id!=='string' || !action.id || typeof action.kind!=='string' ||
      typeof action.capability!=='string' || !action.payload || typeof action.payload!=='object' || Array.isArray(action.payload))
    throw new BridgeError('permit','Malformed running action; host tool was not invoked');
  const table=adapters && Object.hasOwn(adapters,action.capability) ? adapters[action.capability] : null;
  const invoke=table && Object.hasOwn(table,action.kind) ? table[action.kind] : null;
  if (typeof invoke!=='function')
    throw new BridgeError('adapter','No explicitly mapped host tool; host tool was not invoked',action.id);
  let stage='invoke';
  try {
    const result=await invoke(action.payload); // Exactly one invocation. There is no retry loop.
    stage='persist';
    const artifact=await persist(action,result);
    if (!artifact || typeof artifact.path!=='string' || !artifact.path ||
        !/^[a-f0-9]{64}$/.test(artifact.sha256||'') || !Number.isSafeInteger(artifact.bytes) || artifact.bytes<0)
      throw new Error('Durable artifact metadata missing');
    stage='classify';
    const proposed=await classify(result,artifact,action);
    if (!proposed || !['useful','no_gain','failed'].includes(proposed.outcome) ||
        typeof proposed.summary!=='string' || !proposed.summary.trim())
      throw new Error('Explicit observed outcome and summary required');
    const {observation,adjustment}=adjustObservation(proposed,detectFailure(result,action,patterns));
    stage='finish';
    const receipt=await finish(action,artifact,observation);
    if (!receipt || (receipt.exit_code!==undefined && receipt.exit_code!==0) || !(receipt.saved===true || receipt.idempotent===true))
      throw new Error('Original receipt acknowledgement not confirmed');
    return {action_id:action.id,artifact,observation,classification_adjustment:adjustment,proposed_observation:proposed,receipt,host_tool_invocations:1,automaticReplay:false};
  } catch (error) {
    // A failed response may follow a real external action or an already committed finish.
    // Only reconcile this original ID/token. A failing reconciliation must not hide the stage.
    let reconciliation='not_confirmed';
    try { reconciliation=await uncertain(action,{stage,automaticReplay:false}); }
    catch { reconciliation='reconciliation_failed; original ID must be inspected'; }
    const failure=new BridgeError(stage,'Host bridge interrupted; inspect original dispatch and artifact, do not replay',action.id);
    failure.reconciliation=reconciliation;
    throw failure;
  }
}
module.exports={runOne,BridgeError,failedTransport,guardObservation};

'use strict';
// Candidate host adapter only. No network, browser, credentials, tool invocation or shell interpolation.
const fs = require('node:fs/promises');
const path = require('node:path');
const crypto = require('node:crypto');

class PersistenceError extends Error {
  constructor(code, message, actionId=null) {
    super(message); this.name='PersistenceError'; this.code=code; this.actionId=actionId;
    this.automaticReplay=false;
  }
}
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const UUID=/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i;

// Accept actual intrinsic Object/Array prototypes across VM realms, without reading accessors.
// Constructor identity must point back to this exact prototype; a forged {constructor:Object}
// or custom class does not qualify. Reflection/Proxy traps remain outside this JSON contract.
function intrinsicPrototype(proto, name) {
  if(!proto || typeof proto!=='object') return false;
  const descriptor=Object.getOwnPropertyDescriptor(proto,'constructor');
  if(!descriptor || !Object.hasOwn(descriptor,'value') || typeof descriptor.value!=='function') return false;
  const constructor=descriptor.value;
  const declared=Object.getOwnPropertyDescriptor(constructor,'prototype');
  if(!declared || !Object.hasOwn(declared,'value') || declared.value!==proto) return false;
  if(Function.prototype.toString.call(constructor)!==`function ${name}() { [native code] }`) return false;
  return name==='Object' ? Object.getPrototypeOf(proto)===null :
    Array.isArray(proto) && intrinsicPrototype(Object.getPrototypeOf(proto),'Object');
}

function encodeJson(value) {
  // Accepted: ordinary own-enumerable-data JSON objects, dense native arrays, finite JSON primitives.
  // Serialize descriptors directly. Never hand an input object/array back to JSON.stringify/toJSON.
  // Reflection may run Proxy traps; arbitrary Proxy/non-ordinary hostile objects are outside this contract.
  const stack=new WeakSet();
  const quote=x=>JSON.stringify(x); // Called only with an already-validated primitive string.
  function render(x) {
    if(x===null) return 'null';
    if(typeof x==='string') return quote(x);
    if(typeof x==='boolean') return x?'true':'false';
    if(typeof x==='number' && Number.isFinite(x)) return Object.is(x,-0)?'-0':String(x);
    if(typeof x!=='object') throw new PersistenceError('UNSERIALIZABLE','Result must be finite JSON data');
    if(stack.has(x)) throw new PersistenceError('UNSERIALIZABLE','Circular result cannot be preserved as JSON');
    const array=Array.isArray(x),proto=Object.getPrototypeOf(x);
    if(array ? !intrinsicPrototype(proto,'Array') : (proto!==null && !intrinsicPrototype(proto,'Object')))
      throw new PersistenceError('UNSERIALIZABLE','Only ordinary JSON objects and native dense arrays are supported');
    const descriptors=Object.getOwnPropertyDescriptors(x);
    const names=Reflect.ownKeys(descriptors);
    if(names.some(k=>typeof k!=='string'))
      throw new PersistenceError('UNSERIALIZABLE','Symbol-keyed result is not JSON data');
    stack.add(x);
    try {
      if(array) {
        const length=descriptors.length;
        if(!length || !Object.hasOwn(length,'value') || !Number.isSafeInteger(length.value) || length.value<0)
          throw new PersistenceError('UNSERIALIZABLE','Ordinary array length required');
        for(const name of names) {
          if(name==='length') continue;
          const index=Number(name);
          if(!Number.isSafeInteger(index) || index<0 || index>=length.value || String(index)!==name)
            throw new PersistenceError('UNSERIALIZABLE','Array extra properties cannot be represented as JSON');
        }
        const parts=[];
        for(let i=0;i<length.value;i++) {
          const d=descriptors[String(i)];
          if(!d || !d.enumerable || !Object.hasOwn(d,'value'))
            throw new PersistenceError('UNSERIALIZABLE','Sparse/accessor/non-enumerable array element is not ordinary JSON data');
          parts.push(render(d.value));
        }
        return '['+parts.join(',')+']';
      }
      const parts=[];
      for(const name of names) {
        const d=descriptors[name];
        if(!d.enumerable || !Object.hasOwn(d,'value'))
          throw new PersistenceError('UNSERIALIZABLE','Non-enumerable/accessor object data cannot be represented as ordinary JSON');
        parts.push(quote(name)+':'+render(d.value));
      }
      return '{'+parts.join(',')+'}';
    } finally { stack.delete(x); }
  }
  return Buffer.from(render(value),'utf8');
}

function createResultStore({directory, maxBytes=8*1024*1024, io=fs}={}) {
  if (typeof directory!=='string' || !path.isAbsolute(directory))
    throw new PersistenceError('ABSOLUTE_PATH_REQUIRED','Configure an absolute result directory');
  if (!Number.isSafeInteger(maxBytes) || maxBytes<1)
    throw new PersistenceError('CONFIGURATION','Positive maximum artifact bytes required');
  const root=path.resolve(directory);
  const rescue=new Map(); // Process-local; never claimed durable before commit.

  function key(action) {
    if (!action || typeof action.id!=='string' || !action.id || !UUID.test(action.token||''))
      throw new PersistenceError('INVALID_ACTION','Original action ID and dispatch token required');
    return hash(encodeJson([action.id,action.token]));
  }
  function metadata(file,bytes,extra={}) {
    return {path:file,sha256:hash(bytes),bytes:bytes.length,...extra};
  }
  async function ensureRoot() { await io.mkdir(root,{recursive:true}); }
  async function readVerified(file,expected) {
    const actual=await io.readFile(file);
    if (!Buffer.from(actual).equals(expected))
      throw new PersistenceError('CONFLICT','Existing artifact differs; original file preserved');
    return metadata(file,actual);
  }
  async function syncDirectory() {
    // Windows/filesystem support differs. Report it; do not claim power-loss durability from a hash check.
    let handle;
    try { handle=await io.open(root,'r'); await handle.sync(); return true; }
    catch { return false; }
    finally { if(handle) await handle.close().catch(()=>{}); }
  }
  async function atomicNoReplace(file,bytes) {
    let temp=null,handle=null;
    try {
      await ensureRoot();
      // Existing identical bytes are idempotent. This check is not the race barrier; link(wx semantics) is.
      try { return {...await readVerified(file,bytes),idempotent:true,directory_sync:false}; }
      catch(e) { if(e.code!=='ENOENT') throw e; }
      temp=path.join(root,'.pending-'+crypto.randomUUID()+'.json');
      handle=await io.open(temp,'wx',0o600);
      await handle.writeFile(bytes); await handle.sync(); await handle.close();handle=null;
      await readVerified(temp,bytes);
      try { await io.link(temp,file); }
      catch(e) {
        if(e.code!=='EEXIST') throw e;
        return {...await readVerified(file,bytes),idempotent:true,directory_sync:false};
      }
      const actual=await readVerified(file,bytes);
      const directory_sync=await syncDirectory();
      return {...actual,idempotent:false,directory_sync};
    } finally {
      if(handle) await handle.close().catch(()=>{});
      if(temp) await io.unlink(temp).catch(()=>{});
    }
  }
  async function preflight() {
    await ensureRoot();
    const probe=path.join(root,'.preflight-'+crypto.randomUUID()+'.json');
    const bytes=encodeJson({fixture:'preflight-write-read',nonce:crypto.randomUUID(),unicode:'本地回执'});
    try {
      const observed=await atomicNoReplace(probe,bytes);
      return {write_read_preflight:true,bytes:observed.bytes,sha256:observed.sha256,
              atomic_no_replace_preflight:true,directory_sync:observed.directory_sync,
              scope:'Small current write/read probe only; future tool result persistence may still fail'};
    } finally {
      await io.unlink(probe).catch(()=>{});
    }
  }
  function guardedPrepare(prepare) {
    if(typeof prepare!=='function') throw new PersistenceError('CONFIGURATION','Actual prepare callback required');
    return async()=>{ await preflight(); return await prepare(); };
  }
  async function persist(action,result) {
    const k=key(action);let entry=rescue.get(k);
    if(!entry) {
      // Hold the same original return before serialization or any asynchronous filesystem write.
      entry={actionId:action.id,original:result,bytes:null,serializationError:null};rescue.set(k,entry);
      try {
        entry.bytes=encodeJson(result);
        if(entry.bytes.length>maxBytes) throw new PersistenceError('TOO_LARGE','Result exceeds configured JSON artifact limit',action.id);
      } catch(e) { entry.serializationError=e; throw e; }
    } else {
      if(entry.serializationError) throw entry.serializationError;
      const incoming=encodeJson(result);
      if(!incoming.equals(entry.bytes))
        throw new PersistenceError('CONFLICT','Same action/token cannot replace original rescue bytes',action.id);
    }
    return atomicNoReplace(path.join(root,k+'.result.json'),entry.bytes);
  }
  async function recover(action) {
    const k=key(action),entry=rescue.get(k);
    if(!entry) throw new PersistenceError('NO_MEMORY_RESCUE','No process-local original result; do not re-invoke tool or claim recovery',action.id);
    if(entry.serializationError) throw entry.serializationError;
    // Only original serialized snapshot, even if the caller later mutates its own object.
    return atomicNoReplace(path.join(root,k+'.result.json'),entry.bytes);
  }
  function rescuedJson(action) {
    const entry=rescue.get(key(action));
    if(!entry) throw new PersistenceError('NO_MEMORY_RESCUE','No process-local original result',action.id);
    if(entry.serializationError) throw entry.serializationError;
    return JSON.parse(entry.bytes.toString('utf8')); // Independent JSON value for classify(), not editable cache.
  }
  function rescueInfo(action) {
    const entry=rescue.get(key(action));
    return {memory_rescue_present:!!entry,serialized:!!entry?.bytes && !entry?.serializationError,
      error_code:entry?.serializationError?.code||null,
      sha256:entry?.bytes && !entry?.serializationError?hash(entry.bytes):null,
      bytes:entry?.bytes && !entry?.serializationError?entry.bytes.length:null,
      durable_certified:false,process_local:true};
  }
  function forgetAfterConfirmedReceipt(action) { return rescue.delete(key(action)); }
  return {preflight,guardedPrepare,persist,recover,rescuedJson,rescueInfo,forgetAfterConfirmedReceipt,
          boundary:{directory:root,format:'Strict JSON serialization bytes; not original network/source bytes',
            commit:'fsynced temp + atomic no-replace hard link + read-back hash; requires filesystem hard-link support',
            memory:'Original and serialized snapshot stay only in this owner process until confirmed receipt or host release',
            no_automatic_tool_replay:true}};
}
module.exports={createResultStore,PersistenceError,encodeJson};

/** Frozen-input normal Qwen web-client adapter. Plan by default; --send once. */
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
const digest=b=>createHash('sha256').update(b).digest('hex');
function flags(argv){const out={};for(let i=0;i<argv.length;i++){const k=argv[i];if(k==='--send'){if(out.send)throw Error('duplicate_send_flag');out.send=true;continue;}if(!['--route-dir','--prompt','--expected-sha256','--case-name'].includes(k)||out[k]!==undefined||i+1>=argv.length)throw Error('fixed_adapter_arguments_required');out[k]=argv[++i];}return out;}
export async function planNativeRequest(argv){
 const f=flags(argv);for(const k of ['--route-dir','--prompt','--expected-sha256','--case-name'])if(typeof f[k]!=='string')throw Error('route_prompt_identity_case_required');
 if(!/^[a-z0-9][a-z0-9-]{0,63}$/.test(f['--case-name'])||!/^[a-f0-9]{64}$/.test(f['--expected-sha256']))throw Error('finite_case_and_SHA256_required');
 const route=await fs.realpath(path.resolve(f['--route-dir'])),prompt=await fs.realpath(path.resolve(f['--prompt']));
 const routeManifest=JSON.parse(await fs.readFile(path.join(route,'native-route.json'),'utf8'));
 if(routeManifest.schema!=='qwen-machine-normal-native-route-v1'||routeManifest.provider!=='Qwen')throw Error('reviewed_local_route_required');
 const raw=await fs.readFile(prompt);if(raw.length<1||raw.length>2*1024*1024||digest(raw)!==f['--expected-sha256'])throw Error('input_identity_or_size_mismatch');
 const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(raw);if(!Buffer.from(text,'utf8').equals(raw))throw Error('input_UTF8_roundtrip_mismatch');
 const sources={};for(const [name,identity]of Object.entries(routeManifest.files)){if(!/^[A-Za-z0-9_.-]+$/.test(name))throw Error('route_source_name_invalid');const bytes=await fs.readFile(path.join(route,name));if(digest(bytes)!==identity.sha256||bytes.length!==identity.bytes)throw Error('route_source_identity_changed');sources[name]=bytes.toString('utf8');}
 const output=path.join(route,'normal-route-runs',f['--case-name']);
 try{await fs.lstat(output);throw Error('case_already_consumed_no_replay');}catch(e){if(e.code!=='ENOENT')throw e;}
 return{f,route,prompt,raw,text,sources,output,manifest:routeManifest};
}
export async function runNativeRequest(argv){
 const p=await planNativeRequest(argv),summary={schema:'qwen-normal-native-request-plan-v1',provider:'Qwen',model:p.manifest.model,mode:p.manifest.mode,input_bytes:p.raw.length,input_sha256:digest(p.raw),output:p.output,automatic_retries:0,GUI_or_Playwright:false,background_lifecycle_keepalive_ms:1000,send:p.f.send===true};
 if(!p.f.send)return summary;
 for(const k of ['DEBUG','NODE_DEBUG','NODE_OPTIONS','SSLKEYLOGFILE'])if(process.env[k])throw Error('runtime_injection_environment_refused');
 await fs.mkdir(path.dirname(p.output),{recursive:true});await fs.mkdir(p.output);
 await fs.writeFile(path.join(p.output,'input.first.utf8.txt'),p.raw,{flag:'wx'});
 let op=p.sources['guest-public-client-longform.mjs'];
 const literal=/const FIXED_WRITER_INPUT = ("(?:[^"\\]|\\.)*");/u;const found=literal.exec(op);
 if(!found||digest(Buffer.from(JSON.parse(found[1]),'utf8'))!==p.manifest.template_input_sha256)throw Error('template_input_not_exactly_bound');
 op=op.replace(literal,()=> 'const FIXED_WRITER_INPUT = '+JSON.stringify(p.text)+';');
 op=op.replaceAll(p.manifest.template_input_sha256,digest(p.raw)).replace('inputBytesVerified.byteLength!==20086','inputBytesVerified.byteLength!=='+p.raw.length);
 const opPath=path.join(p.output,'operation.fixed.mjs');await fs.writeFile(opPath,op,{flag:'wx'});const opSha=digest(Buffer.from(op,'utf8'));
 let host=p.sources['run-guest-native-longform.mjs'];
 const before="const HERE=path.dirname(fileURLToPath(import.meta.url)),OUT=path.join(HERE,'guest-native-longform-attempt1');";
 if(!host.includes(before))throw Error('host_template_changed');
 host=host.replace(before,'const HERE='+JSON.stringify(p.route)+',OUT='+JSON.stringify(p.output)+';').replace('await fs.mkdir(OUT);','// Case directory already exclusively reserved by adapter.');
 for(const name of ['goal-native-session-support.mjs','public-export-primitive.mjs'])host=host.replace("'./"+name+"'",JSON.stringify(pathToFileURL(path.join(p.route,name)).href));
 host=host.replace("'./guest-public-client-longform.mjs'",JSON.stringify(pathToFileURL(opPath).href));
 host=host.replace("'../headless-repair/json-business-observer/observer.mjs'",JSON.stringify(pathToFileURL(path.resolve(p.route,'../headless-repair/json-business-observer/observer.mjs')).href));
 const guard="for(const [file,expected]of [['guest-public-client-longform.mjs','38af5026deba2b89307daac5bc72c966cd112801ffbaf3c9edbd0de272c2307c'],['public-export-primitive.mjs','15485b4b37958e9d8d3181bbc92e9f03386460597a7857ee191b3d16e1e12e5f']])if(sha(await fs.readFile(path.join(HERE,file)))!==expected)throw Error('reviewed_source_changed');";
 if(!host.includes(guard))throw Error('host_source_guard_changed');
 host=host.replace(guard,"if(sha(await fs.readFile("+JSON.stringify(opPath)+"))!=="+JSON.stringify(opSha)+")throw Error('fixed_operation_changed');");
 host=host.replace("JOB='goal-longform-native-01'","JOB="+JSON.stringify('route-'+p.f['--case-name']));
 host=host.replace("input_file:'clean-handoff-v1/writer-prompt.txt',input_bytes:20086,input_sha256:'"+p.manifest.template_input_sha256+"'",'input_file:'+JSON.stringify(p.prompt)+',input_bytes:'+p.raw.length+',input_sha256:'+JSON.stringify(digest(p.raw)));
 const loop="if(!valid()){record.context_lost=true;break;}";
 if(!host.includes(loop))throw Error('host_loop_changed');
 const rootReady="root=await bindRoot(cdp,sid,b,contexts);";
 if(!host.includes(rootReady))throw Error('host_root_binding_changed');
 host=host.replace(rootReady,rootReady+"\n const version=await cdp.call('Runtime.callFunctionOn',{uniqueContextId:root.context.uniqueId,functionDeclaration:'function(url){return Array.from(document.querySelectorAll(\"script[type=module][src]\")).filter(e=>e.src===url).length===1;}',arguments:[{value:MODULE}],awaitPromise:false,returnByValue:true,silent:true},sid);if(version.exceptionDetails||version.result?.value!==true)throw Error('declared_public_client_version_changed');");
 host=host.replace('let feedbackSent=false;const deadline=Date.now()+310000;','let feedbackSent=false,nextBackgroundKeepalive=Date.now();record.background_keepalive_commands=0;const deadline=Date.now()+310000;');
 host=host.replace(loop,loop+"\n  if(Date.now()>=nextBackgroundKeepalive){await cdp.call('Page.setWebLifecycleState',{state:'active'},sid);record.background_keepalive_commands++;nextBackgroundKeepalive=Date.now()+1000;}");
 const hostPath=path.join(p.output,'host.fixed.mjs');await fs.writeFile(hostPath,host,{flag:'wx'});
 for(const file of [opPath,hostPath])execFileSync(process.execPath,['--check',file],{windowsHide:true,timeout:5000,stdio:'ignore'});
 await fs.writeFile(path.join(p.output,'dispatch.json'),JSON.stringify({...summary,operation_sha256:opSha,host_sha256:digest(Buffer.from(host,'utf8')),route_model_source:p.manifest.model_source},null,2)+'\n',{flag:'wx'});
 await import(pathToFileURL(hostPath).href);
 const actual=JSON.parse(await fs.readFile(path.join(p.output,'result.json'),'utf8'));
 return{...summary,status:actual.status,public_received:actual.longform_received===true,public_characters:actual.public_result?.public_characters??0,input_verified:actual.public_result?.input_verified??false,background_keepalive_commands:actual.background_keepalive_commands??0,article_quality:'separate_review_required'};
}
if(path.resolve(process.argv[1]??'')===fileURLToPath(import.meta.url)){
 runNativeRequest(process.argv.slice(2)).then(r=>{console.log(JSON.stringify(r));if(r.send&&!r.public_received)process.exitCode=2;}).catch(()=>{console.log(JSON.stringify({status:'adapter_stopped',reason:'input_route_binding_or_execution_incomplete',automatic_retries:0}));process.exitCode=2;});
}

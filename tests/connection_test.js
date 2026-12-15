'use strict';
const {createCoreTransport,pairCoreDevice}=require('../core-connection.js');
const assert=require('node:assert/strict');
(async()=>{
 let token='old',calls=0,locked=0,status=[];
 const make=fetcher=>createCoreTransport({fetcher,getToken:()=>token,onLocked:t=>{assert.equal(t,token);token='';locked++},onStatus:s=>status.push(s),wait:async()=>{},timeout:50});
 const response=(code,data={ok:true})=>({status:code,ok:code===200,json:async()=>data});
 const read=make(async()=>{calls++;if(calls<3)throw Error('offline');return response(200)});
 assert.deepEqual(await read('get',{id:'test'}),{ok:true});assert.equal(calls,3);assert.equal(token,'old');
 calls=0;const write=make(async()=>{calls++;throw Error('lost response')});
 for(const op of ['start','resume','delete','cancel','vault_save','source_approve']){
   calls=0;await assert.rejects(write(op),/outcome is unknown/);assert.equal(calls,1);assert.equal(token,'old');
 }
 calls=0;await assert.rejects(write('health'),/launcher/);assert.equal(calls,3);assert.equal(token,'old');
 const denied=make(async()=>response(403));await assert.rejects(denied('get'),/terminal code/);assert.equal(token,'');assert.equal(locked,1);
 token='old';const stale=make(async()=>{token='new';return response(403)});await assert.rejects(stale('health'),/session changed/);assert.equal(token,'new');assert.equal(locked,1);
 const rejected=make(async()=>response(400));await assert.rejects(rejected('preview'),/Request rejected/);assert.equal(token,'new');
 const delayed=make(async(_url,opts)=>new Promise((resolve,reject)=>opts.signal.addEventListener('abort',()=>reject(Error('timeout')))));
 await assert.rejects(delayed('start'),/unknown/);assert.equal(token,'new');
 let count=0;const brokenJSON=make(async()=>{count++;return {status:200,ok:true,json:async()=>{if(count===1)throw Error('truncated');return {restored:true}}}});
 assert.deepEqual(await brokenJSON('list'),{restored:true});assert.equal(count,2);
 const paired=await pairCoreDevice('synthetic-code',{fetcher:async(url,opts)=>{
  assert.equal(url,'/pair');assert.equal(opts.credentials,'omit');assert.equal(opts.redirect,'error');
  assert.equal(opts.headers.Authorization,undefined);assert.equal(JSON.parse(opts.body).code,'synthetic-code');
  return response(200,{token:'a'.repeat(43)});
 }});
 assert.equal(paired,'a'.repeat(43));
 let pairCalls=0;await assert.rejects(pairCoreDevice('used',{fetcher:async()=>{pairCalls++;return response(403)}}),/Pairing rejected/);assert.equal(pairCalls,1);
 const cookie=await pairCoreDevice('fresh',{cookieAuth:true,fetcher:async(url,opts)=>{
   assert.equal(opts.credentials,'same-origin');assert.equal(opts.headers.Authorization,undefined);
   return response(200,{paired:true,sessionTag:'a'.repeat(32)});
 }});
 assert.equal(cookie.tag,'a'.repeat(32));
 const cookieTransport=createCoreTransport({cookieAuth:true,getToken:()=>cookie,fetcher:async(url,opts)=>{
   assert.equal(opts.credentials,'same-origin');assert.equal(opts.headers.Authorization,undefined);
   assert.equal(opts.headers['X-Aqua-Session'],cookie.tag);
   return response(200,{ok:true});
 }});
 assert.deepEqual(await cookieTransport('list'),{ok:true});
 // Cookie identities are page-local epochs, not credentials; each
 // successful pairing gets a fresh identity even with HttpOnly auth.
 let current=cookie,staleLocks=0,staleStatus=[];
 let resolveOld;
 const oldCall=createCoreTransport({cookieAuth:true,getToken:()=>current,
   onLocked:()=>staleLocks++,onStatus:label=>staleStatus.push(label),
   fetcher:()=>new Promise(resolve=>{resolveOld=resolve})});
 const promise=oldCall('get',{id:'old'});
 current=await pairCoreDevice('second',{cookieAuth:true,fetcher:async()=>response(200,{paired:true,sessionTag:'b'.repeat(32)})});
 assert.notEqual(current,cookie);
 resolveOld(response(403));
 await assert.rejects(promise,/session changed/);
 assert.equal(staleLocks,0);assert.deepEqual(staleStatus,[]);
 // A delayed successful read must not paint an old session either.
 const oldSuccess=oldCall('list');
 current=await pairCoreDevice('third',{cookieAuth:true,fetcher:async()=>response(200,{paired:true,sessionTag:'c'.repeat(32)})});
 resolveOld(response(200,{old:true}));
 await assert.rejects(oldSuccess,/session changed/);
 assert.deepEqual(staleStatus,[]);
 // 503/429/502 observations recover within bounded attempts; no write replay.
 for(const code of [503,429,502]){
   let hits=0;
   const retry=make(async()=>response(++hits<3?code:200));
   assert.deepEqual(await retry('health'),{ok:true});assert.equal(hits,3);
   hits=0;const unknown=make(async()=>{hits++;return response(code)});
   await assert.rejects(unknown('start'),/outcome is unknown/);assert.equal(hits,1);
 }
 let hits=0;
 const unavailable=make(async()=>{hits++;return response(503)});
 await assert.rejects(unavailable('get'),/temporarily unavailable/);assert.equal(hits,3);
 // A page reload must bootstrap via health; no cookie-only mutation.
 let boot={tag:''},bootstrapCalls=0,bootLocks=0;
 const bootstrap=createCoreTransport({cookieAuth:true,getToken:()=>boot,
   onLocked:()=>bootLocks++,fetcher:async(url,opts)=>{
     bootstrapCalls++;
     const op=JSON.parse(opts.body).op;
     if(op==='health'&&!boot.tag){
       assert.equal(opts.headers['X-Aqua-Session'],undefined);
       return response(200,{sessionTag:'d'.repeat(32)});
     }
     assert.equal(opts.headers['X-Aqua-Session'],'d'.repeat(32));
     return op==='health'?response(200,{sessionTag:'e'.repeat(32)}):response(200,{ok:true});
   }});
 await assert.rejects(bootstrap('start'),/establish the current session/);
 assert.equal(bootstrapCalls,0);
 await bootstrap('health');assert.equal(boot.tag,'d'.repeat(32));
 await bootstrap('list');assert.equal(bootstrapCalls,2);
 await assert.rejects(bootstrap('health'),/session changed/);assert.equal(bootLocks,1);
 await assert.rejects(pairCoreDevice('bad',{cookieAuth:true,fetcher:async()=>response(200,{paired:true})}),/Invalid pairing response/);
 console.log('Connection: transient recovery, six no-replay commands, offline exhaustion, rejected/stale tokens, 400, timeout, truncated response, stale cookie epochs and temporary server errors passed.');
})().catch(e=>{console.error(e);process.exitCode=1});

// Public site with no API configured: no request is ever made and no code is sent anywhere.
const assert=require('assert');
const {createCoreTransport,exchangeAccessCode,aquaApi,aquaLive,AQUA_NOT_LIVE}=require('../core-connection.js');
const ok=(data={})=>({ok:true,status:200,json:async()=>data});
(async()=>{
  globalThis.document={documentElement:{dataset:{public:'1'}}};
  for(const apiBase of [null,undefined,'','/api','javascript:alert(1)','https://evil.example/path']){
    globalThis.window={AQUA_CONFIG:{apiBase}};
    let hits=0;const fetcher=async()=>{hits++;return ok({token:'x'.repeat(30)+'.'+'y'.repeat(30),role:'admin'})};
    assert.equal(aquaLive(),false,String(apiBase));
    await assert.rejects(exchangeAccessCode('SECRET-CODE',{fetcher}),e=>e.message===AQUA_NOT_LIVE);
    const call=createCoreTransport({fetcher,getToken:()=>'tok',onLocked(){}});
    await assert.rejects(call('health'),e=>e.message===AQUA_NOT_LIVE);
    await assert.rejects(call('start',{request:'hi'}),e=>e.message===AQUA_NOT_LIVE);
    assert.throws(()=>aquaApi('/unlock'),e=>e.message===AQUA_NOT_LIVE);
    assert.equal(hits,0,'no request while not live: '+String(apiBase));
  }
  globalThis.window={AQUA_CONFIG:{apiBase:'https://aqua.example'}};
  const urls=[];
  const s=await exchangeAccessCode('CODE',{fetcher:async u=>{urls.push(u);return ok({token:'a'.repeat(30)+'.'+'b'.repeat(30),role:'guest'})}});
  assert.equal(s.role,'guest');assert.deepEqual(urls,['https://aqua.example/unlock']);
  globalThis.document={documentElement:{dataset:{}}};globalThis.window={};
  assert.equal(aquaLive(),true);assert.equal(aquaApi('/core'),'/core');  // local launchers unchanged
  console.log('Public not-live guard: no requests and no code sent while apiBase is unset; configured and local modes unchanged.');
})().catch(e=>{console.error(e);process.exit(1)});

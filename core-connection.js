'use strict';
// Retry only non-mutating observations. Never retry a start, delete, approval,
// or other command whose effect may already have committed.
function createCoreTransport({fetcher=fetch, getToken, onLocked, onStatus=()=>{},
    wait=ms=>new Promise(resolve=>setTimeout(resolve,ms)), timeout=8000,cookieAuth=false}){
  const reads=new Set(['health','list','get','vault_list','activity']);
  return async function call(op,extra={}){
    const token=getToken();
    if(!token)throw Error('Unlock the local runtime first.');
    if(cookieAuth&&(!token.tag&&op!=='health'))throw Error('Reconnect to establish the current session.');
    const read=reads.has(op);
    const attempts=read?3:1;
    for(let i=0;i<attempts;i++){
      if(getToken()!==token)throw Error('Local session changed. Reconnect with the current terminal code.');
      const controller=new AbortController();
      const timer=setTimeout(()=>controller.abort(),timeout);
      let response,data;
      try{
        response=await fetcher('/core',{method:'POST',redirect:'error',credentials:cookieAuth?'same-origin':'omit',cache:'no-store',
          signal:controller.signal,headers:cookieAuth?{'Content-Type':'application/json',...(token.tag?{'X-Aqua-Session':token.tag}:{})}:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
          body:JSON.stringify({...extra,op})});
        if(response.ok)data=await response.json();
      }catch(e){
        if(getToken()!==token)throw Error('Local session changed. Reconnect with the current terminal code.');
        onStatus('Local Core · connection interrupted');
        if(i+1<attempts){await wait(250*2**i);continue;}
        throw Error(read?'Local Core unreachable. Check that the launcher is running, then reconnect. Saved runs remain available.':
          'Connection lost; command outcome is unknown. Check Execution before repeating it.');
      }finally{clearTimeout(timer);}
      if(getToken()!==token)throw Error('Local session changed. Reconnect with the current terminal code.');
      if(response.status===403){
        onLocked(token);
        throw Error('Unlock with the current terminal code.');
      }
      // A server or gateway error can follow a committed mutation. Only
      // observations may be automatically retried; writes remain ambiguous.
      if(response.status>=500||response.status===429){
        onStatus('Local Core · connection interrupted');
        if(read&&i+1<attempts){await wait(250*2**i);continue;}
        throw Error(read?'Local Core temporarily unavailable. Check the launcher and reconnect; no command was replayed.':
          'Server unavailable; command outcome is unknown. Check saved runs before repeating it.');
      }
      if(response.status===409){
        // the saved-run store is full: show the launcher's exact message (never a silent or generic failure)
        let detail=null;try{detail=await response.json()}catch{}
        if(detail&&typeof detail.storage==='object'&&typeof AquaRunLimit!=='undefined')AquaRunLimit.update(detail.storage);
        throw Error(typeof detail?.error==='string'&&detail.error.length<300?detail.error:'Saved-run limit reached. Delete old runs in Control Center → Execution to save new chats.');
      }
      if(!response.ok)throw Error('Request rejected. Check the input and active jobs.');
      if(cookieAuth&&op==='health'){
        if(typeof data?.sessionTag!=='string'||! /^[0-9a-f]{32}$/.test(data.sessionTag)|| (token.tag&&token.tag!==data.sessionTag)){
          onLocked(token);throw Error('Local session changed. Reconnect with the current terminal code.');
        }
        token.tag=data.sessionTag;
      }
      onStatus('Local Core · unlocked');
      return data;
    }
  };
}
async function pairCoreDevice(code,{fetcher=fetch,timeout=8000,cookieAuth=false}={}){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),timeout);
  try{
    const response=await fetcher('/pair',{method:'POST',redirect:'error',credentials:cookieAuth?'same-origin':'omit',cache:'no-store',
      signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({code})});
    if(!response.ok)throw Error('Pairing rejected. Request a fresh code from the computer.');
    const data=await response.json();
    if(cookieAuth){if(data.paired!==true||typeof data.sessionTag!=='string'||! /^[0-9a-f]{32}$/.test(data.sessionTag))throw Error('Invalid pairing response.');return {tag:data.sessionTag};}
    if(typeof data.token!=='string'||! /^[A-Za-z0-9_-]{40,60}$/.test(data.token))throw Error('Invalid pairing response.');
    return data.token;
  }finally{clearTimeout(timer)}
}
if(typeof module!=='undefined')module.exports={createCoreTransport,pairCoreDevice};

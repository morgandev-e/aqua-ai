'use strict';
// Saved-run storage notice. Fed by /core health (storage field) and by a 409 run_limit reply.
// Shows a warning from 90% (900 of 1000) and a clear stop message at the cap, in chat and Control Center.
const AquaRunLimit=(()=>{
  let last=null;
  function banner(where){
    const host=where==='chat'?document.querySelector('.composer-wrap'):document.querySelector('#lab');
    if(!host)return null;
    let el=document.querySelector('.run-limit[data-where="'+where+'"]');
    if(!el){
      el=document.createElement('div');el.className='run-limit';el.dataset.where=where;el.setAttribute('role','status');el.hidden=true;
      host.prepend(el);
    }
    return el;
  }
  function update(s){
    if(!s||typeof s.saved!=='number'||typeof s.limit!=='number')return;
    last=s;
    const pct=Math.round(100*s.saved/s.limit);
    const text=s.full?'Saved runs are full ('+s.saved+' of '+s.limit+'). New chats can\'t be saved until you delete old runs in Control Center → Execution. Nothing is deleted automatically.'
      :s.warning?'Saved runs at '+pct+'% ('+s.saved+' of '+s.limit+'). Delete old runs in Control Center → Execution before the limit is reached.':'';
    for(const where of ['chat','lab']){
      const el=banner(where);if(!el)continue;
      el.hidden=!text;el.classList.toggle('full',!!s.full);el.textContent=text;
    }
  }
  return {update,get state(){return last}};
})();

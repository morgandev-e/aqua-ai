'use strict';
// Both trusted launchers set data-local. Session tokens stay in this closure.
function localWorkspace({stage,text,button,go,allowed,refreshLog}){
  const enabled=document.documentElement.dataset.local==='1';
  const remote=document.documentElement.dataset.remote==='1';
  const sync=document.documentElement.dataset.sync==='1';
  // Public (GitHub Pages) build: the signed session token is kept in this browser so a reload stays unlocked.
  const pub=document.documentElement.dataset.public==='1';
  const SESSION='aqua.session',ROLE='aqua.role';
  const saved=k=>{try{return localStorage.getItem(k)||''}catch{return ''}};
  const keep=(k,v)=>{try{v?localStorage.setItem(k,v):localStorage.removeItem(k)}catch{}};
  let role=pub?saved(ROLE):'';
  const forget=()=>{if(pub){keep(SESSION,'');keep(ROLE,'');role=''}};
  async function publicUnlock(code){
    if(!aquaLive())throw Error(AQUA_NOT_LIVE);
    const s=await exchangeAccessCode(code);
    keep(SESSION,s.token);keep(ROLE,s.role);role=s.role;
    return s.token;
  }
  const status=document.querySelector('.lab-top .offline');
  let token=sync?{tag:''}:pub?saved(SESSION):'',authenticated=false,selected='',timer,epoch=0,events=[],pending=null,latest=null;
  let changingSession=false;
  const ready=()=>enabled&&allowed();
  // every health reply carries the saved-run storage level; refresh it after each saved start too
  const call=async(op,extra)=>{
    const data=await transport(op,extra);
    if(op==='health'&&data&&data.storage&&typeof AquaRunLimit!=='undefined')AquaRunLimit.update(data.storage);
    if(pub&&op==='health'&&data&&data.access&&['admin','guest'].includes(data.access.role)){role=data.access.role;keep(ROLE,role)}
    if(op==='start'&&!extra?.temporary&&typeof AquaRunLimit!=='undefined')transport('health').then(h=>h&&AquaRunLimit.update(h.storage)).catch(()=>{});
    return data;
  };
  const transport=createCoreTransport({
    cookieAuth:sync,
    getToken:()=>enabled?token:'',
    onLocked:rejected=>{if(token===rejected){token='';authenticated=false;forget();status.textContent='Local runtime locked'}},
    onStatus:label=>{authenticated=label==='Local Core · unlocked';status.textContent=label}
  });
  if(enabled)window.aquaCoreChat=installCoreChat({
    call,allowed,unlocked:()=>!!token&&authenticated,
    reconnect:async()=>{if(!token)return false;try{await call('health');return true}catch(e){if(!token)return false;throw e}},
    unlock:async code=>{
      if(changingSession)throw Error('A session change is already in progress.');
      changingSession=true;
      try{
        const next=pub?await publicUnlock(code):remote?await pairCoreDevice(code,{cookieAuth:sync}):code;
        token=next;authenticated=false;
        await call('health');status.textContent='Local Core · unlocked';
      }finally{changingSession=false;}
    },
    logout:async()=>{
      if(changingSession)throw Error('A session change is already in progress.');
      changingSession=true;
      try{if(!pub)await call("logout");token="";forget();authenticated=false;status.textContent='Local runtime locked';}
      finally{changingSession=false;}
    },
    record:run=>{
      if(stage.querySelector('.run-page')&&location.hash.startsWith('#lab'))return;
      selected=run.id;record(run);
    },
    inspect:key=>{if(allowed()){selected=key;pending=null;go('#lab/execution')}}
  });
  function leave(){clearTimeout(timer);epoch++}
  const requestList=()=>latest?.events.flatMap(e=>e.requests||[])||[];
  function record(run){
    latest=run;
    events=(run?.events||[]).map(e=>({
      occurredAt:new Date(e.started).toLocaleTimeString(),sequence:e.sequence,eventType:e.role,
      sourceRoomId:e.dependencies.join(' + ')||'Aqua Core',targetRoomId:e.room,status:e.status,
      safeSummary:[e.step,e.ms==null?e.status:e.ms+' ms · '+e.size+' bytes',
        ...(e.requests||[]).map(r=>r.host+' · '+r.status+' · '+r.ms+' ms'+(r.tokens==null?'':' · '+r.tokens+' tokens'))].join(' · ')
    }));
    refreshLog();
  }
  function command(message,attachments){
    if(!/^\/local(?:\s|$)/i.test(message))return false;
    if(!ready()){toast('Local jobs require the desktop Aqua launcher.');return true}
    if(attachments.length){toast('Paste text only. Attachments stay in Chat.');return true}
    const request=message.slice(6).trim();
    pending=request?{request,mode:model}:null;
    go('#lab/execution');
    return true;
  }
  function open(){
    leave();
    const id=epoch;
    const page=text('div','','center-page run-page');
    const head=text('header','');
    head.append(text('h1','Execution monitor'),text('p','Private workspace · Runs and outputs are saved on this computer until deleted.'));
    const bar=text('div','','cc-filters');
    const notice=text('div','','run-note');
    notice.setAttribute('role','status');
    const body=text('div','','run-body');
    page.append(head,bar,notice,body);
    stage.replaceChildren(page);
    const active=()=>id===epoch&&page.isConnected;
    function fail(e){
      if(!active())return;
      notice.textContent=e.message;
      if(!token)status.textContent='Local runtime locked';
      bar.replaceChildren(button('Reconnect',open,'reset'),button(pub?'Re-enter access code':'Re-enter terminal code',()=>{token='';authenticated=false;forget();open()},'shield'));
    }
    // Admin only (public site): one guest code per friend. A code is shown once; only its hash is stored.
    async function guestRoom(){
      leave();
      const roomEpoch=epoch;
      const alive=()=>roomEpoch===epoch&&page.isConnected;
      head.replaceChildren(text('h1','Guest codes'),text('p','Give each friend their own code. Turn a code off any time; that friend is signed out at once.'));
      bar.replaceChildren(button('Execution monitor',open,'back'));
      notice.textContent='';
      const panel=text('div','','cc-split'),make=text('section','','cc-info'),list=text('section','','cc-info');
      panel.append(make,list);body.replaceChildren(panel);
      const name=text('input','','cc-input');name.placeholder="Friend's name";name.maxLength=40;name.setAttribute('aria-label',"Friend's name");
      const shown=text('div','');
      const create=button('Create code',async()=>{
        const label=name.value.trim();if(!label){notice.textContent='Type a name first.';return}
        create.disabled=true;
        try{
          const g=await call('guest_issue',{label});
          if(!alive())return;
          name.value='';
          const code=text('pre',g.code,'guest-code');
          shown.replaceChildren(text('h3','Code for '+g.label),code,text('p','Copy it now and send it to '+g.label+'. It will not be shown again.'));
          await refresh();
        }catch(e){notice.textContent=e.message}finally{create.disabled=false}
      },'shield');
      name.onkeydown=e=>{if(e.key==='Enter')create.click()};
      name.style.width='100%';create.style.marginTop='10px';
      make.append(text('h2','New guest code'),name,create,shown);
      async function refresh(){
        try{
          const rows=await call('guest_list');
          if(!alive())return;
          list.replaceChildren(text('h2','Guests'));
          if(!rows.length)list.append(text('p','No guest codes yet.'));
          for(const g of rows){
            const card=text('div','','sync-run');
            const when=t=>t?new Date(t*1000).toLocaleString():'never';
            card.append(text('strong',g.label+(g.revoked?' · off':' · active')),text('p','Created '+when(g.created)+' · last used '+when(g.used)+' · '+g.runs+' runs'));
            if(!g.revoked)card.append(button('Turn off',async()=>{
              if(!confirm('Turn off '+g.label+"'s code? They will be signed out."))return;
              try{await call('guest_revoke',{guest:g.id});await refresh()}catch(e){notice.textContent=e.message}
            },'shield'));
            list.append(card);
          }
        }catch(e){if(alive())notice.textContent=e.message}
      }
      await refresh();
    }
    async function vaultRoom(){
      leave();
      const roomEpoch=epoch;
      const alive=()=>roomEpoch===epoch&&page.isConnected;
      head.replaceChildren(text('h1','Research vault'),text('p','Private, on-device evidence notebook. No model or network access.'));
      bar.replaceChildren(button('Execution monitor',open,'back'));
      notice.textContent='Source quotations are checked against supplied text, not independently verified online.';
      const panel=text('div','','cc-split');
      const entry=text('section','','cc-info');
      const library=text('section','','cc-info');
      panel.append(entry,library);body.replaceChildren(panel);
      const fields={}; let edit=null, grant=null;
      function field(key,label,tag='input'){
        const wrap=text('label','','vault-field');
        wrap.append(text('span',label));
        const el=text(tag,'','cc-input');
        el.setAttribute('aria-label',label);el.autocomplete='off';
        wrap.append(el);entry.append(wrap);fields[key]=el;return el;
      }
      entry.append(text('h2','Add source evidence'));
      field('title','Source title');
      field('publisher','Publisher / author');
      field('url','HTTPS source pointer (no query or fragment)');
      field('observed','Date observed').type='date';
      fields.observed.value=new Date().toISOString().slice(0,10);
      const rights=field('rights','Rights to retain excerpt','select');
      for(const [v,l] of [['own','My own material'],['licensed','Licensed material'],['public_domain','Public domain'],['permitted_excerpt','Permitted excerpt']])rights.add(new Option(l,v));
      field('rights_note','Rights / permission explanation');
      field('source_text','Paste authorized source text (12,000 characters max)','textarea').rows=6;
      field('quote','Exact quotation (500 characters max)','textarea').rows=3;
      field('interpretation','Your interpretation or study note (optional)','textarea').rows=3;
      const expiry=field('expires_days','Days until excluded from search');expiry.type='number';expiry.min=1;expiry.max=365;expiry.value=90;
      const state=text('p','');
      const preview=text('pre','');
      const save=button('Approve and save',async()=>{
        if(!grant)return;
        save.disabled=true;
        try{
          const result=await call('vault_save',{ticket:grant,approve:true});
          if(!alive())return;
          grant=null;edit=null;
          for(const k of ['source_text','quote','interpretation','title','publisher','url','rights_note'])fields[k].value='';
          preview.textContent='';state.textContent='Saved revision '+result.revision+'.';
          await refresh();
        }catch(e){state.textContent=e.message;grant=null;}
      },'check');save.disabled=true;
      function invalidate(){grant=null;save.disabled=true;preview.textContent=''}
      for(const el of Object.values(fields))el.addEventListener('input',invalidate);
      const create=button('Review exact quotation',async()=>{
        invalidate();create.disabled=true;
        try{
          const data=Object.fromEntries(Object.entries(fields).map(([k,el])=>[k,k==='expires_days'?Number(el.value):el.value]));
          if(edit)Object.assign(data,{id:edit.id,revision:edit.revision});
          const response=await call('vault_preview',{note:data});
          if(!alive())return;
          // If any field changed while the request was pending, require a new preview.
          if(Object.entries(fields).some(([k,el])=>data[k]!== (k==='expires_days'?Number(el.value):el.value)))return;
          grant=response.ticket;const r=response.record;
          preview.textContent=r.title+'\n'+r.status+'\nLine '+r.line+' · characters '+r.start+'–'+r.end+'\n'+r.quote+'\nYour interpretation: '+r.interpretation+'\nRights: '+r.rights+' · '+r.rights_note+'\nExpires: '+r.expires;
          state.textContent='Review before saving. Approval expires in two minutes. Only the excerpt, metadata and hashes will be saved.';
          save.disabled=false;
        }catch(e){state.textContent=e.message+' Check date, rights, URL and exact unique quotation.'}
        finally{create.disabled=false}
      },'research');
      const reset=button('New note',()=>{edit=null;invalidate();for(const k of ['source_text','quote','interpretation','title','publisher','url','rights_note'])fields[k].value='';state.textContent='New note.'});
      entry.append(create,save,reset,state,preview);
      library.append(text('h2','Saved evidence'));
      const search=text('input','','cc-input');search.placeholder='Search titles, excerpts or notes';search.setAttribute('aria-label',search.placeholder);
      const expired=text('input','');expired.type='checkbox';const expiredLabel=text('label','Include expired notes ');expiredLabel.append(expired);
      const results=text('div','');
      let seq=0;
      async function refresh(){
        const n=++seq;
        try{
          const list=await call('vault_list',{query:search.value,includeExpired:expired.checked});
          if(!alive()||n!==seq)return;
          results.replaceChildren(text('p',list.length+' matching notes'));
          for(const item of list){
            const card=text('section','','cc-info');
            card.append(text('h3',item.title),text('p',item.publisher+' · '+item.observed+' · revision '+item.revision+(item.expired?' · EXPIRED':'')),
              text('p',item.status),text('pre',item.quote),text('p','Your interpretation: '+item.interpretation),
              text('p','Source pointer: '+(item.url||'Own material')),text('p','Expires '+item.expires+' · line '+item.line),text('p','Source SHA-256: '+item.source_hash));
            card.append(button('Revise',()=>{
              edit=item;invalidate();
              for(const k of ['title','publisher','url','observed','rights','rights_note','quote','interpretation'])fields[k].value=item[k];
              fields.source_text.value='';state.textContent='Editing revision '+item.revision+'. Paste the source text again. Saving replaces the current note.';
              entry.scrollIntoView({block:'start'});
            }),button('Delete',async()=>{
              if(!confirm('Delete this saved note? Separately copied content and backups are unaffected.'))return;
              try{await call('vault_delete',{id:item.id,revision:item.revision,approve:true});if(alive()){if(edit?.id===item.id){edit=null;invalidate()}await refresh()}}catch(e){state.textContent=e.message}
            }));
            results.append(card);
          }
        }catch(e){if(alive())results.textContent=e.message}
      }
      library.append(search,expiredLabel,button('Search',refresh,'research'),results);
      search.onkeydown=e=>{if(e.key==='Enter')refresh()};expired.onchange=refresh;
      library.append(text('p','Expiry hides results by default; it does not erase records. Deleting removes the active note, not separate copies or backups.'));
      await refresh();
    }
    const help=()=>{
      const card=text('section','','cc-info');
      card.append(text('h2','Run from Chat'),text('p','Ask directly in Chat. For a separate local run outside conversation history, prefix your request with /local.'));
      for(const example of ['/local What is 19 * 23?','/local document: Paste text to extract line references','/local catalog: PDF','/local python: print(42)','/local html: <img src="logo.png">','/local graph: 3, 9, 4','/local map: 51.5,-0.12; 35.7,139.7','/local about','/local source: lab.js renderWorkspace'])
        card.append(text('pre',example));
      card.append(text('p','General questions require a local GGUF model. Deep and Aqua can add a critique and revision. The /local command does not call external providers.'));
      return card;
    };
    if(pub&&!aquaLive()){
      status.textContent="Aqua isn't live yet";
      body.replaceChildren(text('p',"Aqua isn't live yet. Her server is still being set up; nothing is sent anywhere. Please check back soon.",'cc-info'));
      return;
    }
    if(!token){
      status.textContent='Local runtime locked';
      const field=text('input','','cc-input');
      field.type='password';field.placeholder=pub?'Access code':'Temporary terminal code';field.autocomplete='off';
      field.setAttribute('aria-label',field.placeholder);
      const unlock=button('Unlock',async()=>{
        const value=field.value.trim();field.value='';if(!value)return;
        if(pub){try{token=await publicUnlock(value)}catch(e){notice.textContent=e.message;return}}else token=value;
        authenticated=false;load();
      },'shield');
      field.onkeydown=e=>{if(e.key==='Enter')unlock.click()};
      bar.append(field,unlock);
      body.append(help());
      return;
    }
    load();
    async function load(){
      try{
        const runs=await call('list');
        if(!active())return;
        status.textContent='Local Core · unlocked';
        const select=text('select','');
        select.setAttribute('aria-label','Saved runs');
        for(const r of runs)select.add(new Option(r.kind+' · '+r.state+' · '+new Date(r.created*1000).toLocaleString(),r.id));
        selected=runs.some(r=>r.id===selected)?selected:runs[0]?.id;
        select.value=selected||'';
        select.onchange=()=>{selected=select.value;open()};
        bar.replaceChildren();
        if(pending){
          const job=pending;
          bar.replaceChildren(button('Back to Chat',()=>go('#chat'),'back'));
          const preview=await call('preview',job);
          if(!active())return;
          const submit=button(preview.usesModel?'Run with local model':'Run locally',async()=>{
            submit.disabled=true;
            try{
              selected=await call('start',{...job,approveModel:preview.usesModel});
              pending=null;
              if(prompt.value.trim().slice(6).trim()===job.request){prompt.value='';updateInput()}
              if(active())open();
            }catch(e){notice.textContent=e.message;submit.disabled=false}
          },'execution');
          submit.className='cc-primary';
          bar.append(submit,button('Cancel',()=>{pending=null;open()}));
          const summary=text('section','','cc-info');
          summary.append(text('h2','Planned specialists'),text('p',preview.roles.join('  ·  ')),text('pre',job.request));
          if(preview.kind==='web'){
            submit.disabled=true;
            summary.append(text('p','Use normal Chat for public research with per-request approval.'));
          }
          if(preview.usesModel&&!preview.loaded){
            submit.disabled=true;
            summary.append(text('p','No local model loaded. Start the launcher with --model or use a supported local command.'));
          }
          body.replaceChildren(summary);
          notice.textContent=job.mode+' · Save this input and its results in the local run database? No chat history will be included.';
          return;
        }
        if(runs.length)bar.append(select);
        bar.append(...(pub&&role!=='admin'?[]:[button('Research vault',vaultRoom,'research')]),button('Open Chat',()=>go('#chat'),'back'),button('Commands',()=>{leave();bar.replaceChildren(button('Return',open,'back'));body.replaceChildren(help())},'list'),
          ...(pub&&role==='admin'?[button('Guest codes',guestRoom,'shield')]:[]),
          button('Lock',()=>{token='';authenticated=false;forget();record(null);open()},'shield'));
        if(!selected){record(null);body.replaceChildren(help());return}
        let previous='';
        async function poll(){
          const run=await call('get',{id:selected});
          if(!active())return;
          const signature=JSON.stringify(run.events)+run.state;
          if(signature!==previous){
            previous=signature;record(run);
            select.selectedOptions[0].textContent=run.kind+' · '+run.state+' · '+new Date(run.created*1000).toLocaleString();
            bar.querySelectorAll('.run-action').forEach(b=>b.remove());
            function action(label,op){
              const b=button(label,async()=>{
                if(op==='delete'&&!confirm('Delete this run, its input and all saved checkpoints?'))return;
                b.disabled=true;
                try{await call(op,{id:run.id});if(active())open()}catch(e){b.disabled=false;notice.textContent=e.message}
              });
              b.className='run-action';bar.append(b);
            }
            if(run.state==='running')action('Stop','cancel');
            else{
              if(run.state!=='complete'&&!run.destination)action('Resume','resume');
              action('Delete','delete');
            }
            paint(run);
          }
          if(run.state==='running')timer=setTimeout(()=>poll().catch(fail),250);
        }
        await poll();
      }catch(e){fail(e)}
    }
    function paint(run){
      notice.textContent=run.error||[run.mode,run.state,run.ms+' ms recorded',run.model_calls+(run.destination?' provider model calls':' local model calls'),run.destination||'On device',run.characters+' input characters'].join('  ·  ');
      const split=text('div','','cc-split');
      const steps=text('section','','cc-info run-steps');
      const output=text('aside','','cc-info');
      split.append(steps,output);
      body.replaceChildren(split);
      const show=(heading,value,contract=null)=>{
        output.replaceChildren(text('h2',heading),text('pre',value));
        if(contract){
          const block=text('section','','cc-info');
          block.append(text('h3','Operation contract'),
            text('p','Execution: '+contract.effect),
            text('p',contract.goal),
            text('p','Evidence expected: '+contract.evidence),
            text('p','Scope limit: '+contract.limit));
          output.insertBefore(block,output.lastChild);
        }
        const packaged=run.kind==='project'&&heading==='Final result'&&run.state==='complete';
        if(packaged){
          const frame=text('iframe','','artifact-layout');
          frame.title='Calculator layout preview';
          frame.setAttribute('sandbox','');
          frame.inert=true;
          frame.srcdoc=value.split('<script>')[0]+'</html>';
          const save=button('Download calculator',()=>{
            const a=text('a','');
            a.href=URL.createObjectURL(new Blob([value],{type:'application/octet-stream'}));
            a.download='aqua-calculator.html';a.click();
            setTimeout(()=>URL.revokeObjectURL(a.href),10000);
          },'file');
          const top=text('div','','artifact-head');
          top.append(text('h2','Calculator'),save);
          output.replaceChildren(top,text('p','Static preview · Download to use it offline.'),frame);
          return;
        }
        if(run.kind==='map'&&value.startsWith('Coordinates ·')){
          const canvas=text('canvas','');
          canvas.width=720;canvas.height=360;canvas.style.width='100%';
          const ctx=canvas.getContext('2d');
          ctx.fillStyle='#0d2238';ctx.fillRect(0,0,720,360);
          ctx.strokeStyle='#355068';
          for(let i=0;i<=720;i+=60){
            ctx.beginPath();ctx.moveTo(i,0);ctx.lineTo(i,360);
            ctx.moveTo(0,i);ctx.lineTo(720,i);ctx.stroke();
          }
          ctx.fillStyle='#73e9e3';ctx.font='17px sans-serif';
          for(const [i,line] of value.split('\n').slice(1).entries()){
            const [lat,lon]=line.split('● ')[1].split(',').map(Number);
            const x=360+lon*2,y=180-lat*2;
            ctx.beginPath();ctx.arc(x,y,6,0,2*Math.PI);ctx.fill();
            ctx.fillText(String(i+1),Math.min(692,x+9),Math.max(20,y-5));
          }
          output.insertBefore(canvas,output.lastChild);
        }
        if(run.kind==='merger_analysis'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.merger_verify){
          const assumptions=JSON.parse(run.artifacts.merger_intake),analysis=JSON.parse(run.artifacts.merger_analyze),verification=JSON.parse(run.artifacts.merger_verify),input=assumptions.input,deal=analysis.deal;
          const panel=text('section','','cc-info');
          panel.append(text('h3','M&A earnings and synergies'),text('p',input.acquirer.name+' acquiring '+input.target.name+' · '+input.acquirer.currency+' '+input.acquirer.scale+' · verified arithmetic'),text('p','Consideration '+deal.purchase_equity_value+' · standalone EPS '+deal.standalone_eps+' · new shares '+deal.new_shares),text('p','Cash '+deal.cash_consideration+' · new debt '+deal.new_debt+' · stock '+deal.stock_consideration+' · closing fees '+deal.transaction_fees));
          const scroll=text('div','');scroll.style.overflowX='auto';const table=text('table','');table.style.width='100%';
          const thead=text('thead',''),header=text('tr','');for(const label of ['Scenario','Net operating synergy','Recurring EPS','Recurring change %','First-year EPS','First-year change %','Break-even synergy'])header.append(text('th',label));thead.append(header);table.append(thead);
          const tbody=text('tbody','');for(const s of analysis.scenarios){
            const tr=text('tr','');tr.append(text('th',s.name));for(const z of [s.net_operating_synergy,s.recurring.eps,s.recurring.accretion_pct,s.first_year.eps,s.first_year.accretion_pct,s.break_even_net_synergy]){const cell=text('td',z??'N/M');cell.style.padding='8px';tr.append(cell)}tbody.append(tr);
          }table.append(tbody);scroll.append(table);panel.append(scroll);
          panel.append(text('p','N/M means not meaningful under this model. EPS accretion does not prove economic value creation.'),button('Download merger evidence (includes assumptions)',()=>{
            const link=text('a','');link.download='aqua-merger-evidence.json';link.href=URL.createObjectURL(new Blob([JSON.stringify({assumptions,analysis,verification},null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='leveraged_buyout'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.buyout_verify){
          const assumptions=JSON.parse(run.artifacts.buyout_intake),analysis=JSON.parse(run.artifacts.buyout_analyze),verification=JSON.parse(run.artifacts.buyout_verify),input=assumptions.input,su=analysis.sources_uses;
          const panel=text('section','','cc-info');
          panel.append(text('h3','Leveraged buyout scenarios'),text('p',input.currency+' '+input.scale+' · hypothetical · verified arithmetic'),text('p','Total uses '+su.total_uses+' · new debt '+su.new_debt+' · sponsor equity '+su.sponsor_equity));
          for(const scenario of analysis.scenarios){
            panel.append(text('h4',scenario.name),text('p',scenario.status==='modeled'?'MOIC '+scenario.moic+'x · IRR '+(scenario.irr_pct===null?'undefined (zero proceeds)':scenario.irr_pct+'%'):'Returns withheld · '+scenario.status.replaceAll('_',' ')+' · peak buffer gap '+scenario.peak_buffer_shortfall));
            const scroll=text('div','');scroll.style.overflowX='auto';const table=text('table','');table.style.width='100%';
            const cols=[['year','Year'],['ebitda','EBITDA'],['mandatory_paid','Mandatory'],['sweep','Sweep'],['closing_debt','Debt'],['closing_cash','Cash'],['buffer_shortfall','Buffer gap']];
            const thead=text('thead',''),header=text('tr','');for(const [,label] of cols)header.append(text('th',label));thead.append(header);table.append(thead);
            const tbody=text('tbody','');for(const y of scenario.years){const tr=text('tr','');for(const [k] of cols){const cell=text(k==='year'?'th':'td',String(y[k]));cell.style.padding='8px';tr.append(cell)}tbody.append(tr)}table.append(tbody);scroll.append(table);panel.append(scroll);
          }
          panel.append(text('h4',input.base+' exit sensitivity'));
          for(const x of analysis.base_sensitivity)panel.append(text('p',x.exit_multiple+'x exit · MOIC '+(x.moic===null?'withheld':x.moic+'x')+' · IRR '+(x.irr_pct===null?'unavailable':x.irr_pct+'%')));
          panel.append(text('p','No new funding assumed. Annual endpoints do not establish intra-year liquidity or covenant compliance.'),button('Download buyout evidence (includes assumptions)',()=>{
            const link=text('a','');link.download='aqua-buyout-evidence.json';link.href=URL.createObjectURL(new Blob([JSON.stringify({assumptions,analysis,verification},null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='peer_comparison'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.peers_verify){
          const assumptions=JSON.parse(run.artifacts.peers_intake),analysis=JSON.parse(run.artifacts.peers_analyze),verification=JSON.parse(run.artifacts.peers_verify),first=assumptions.input.peers[0];
          const panel=text('section','','cc-info');
          panel.append(text('h3','Comparable company analysis'),text('p',first.industry+' · '+first.basis+' · '+first.period_end+' · '+first.currency+' '+first.scale+' · verified arithmetic'));
          const labels={revenue_growth_pct:'Revenue growth (%)',gross_margin_pct:'Gross margin (%)',ebit_margin_pct:'EBIT margin (%)',ebitda_margin_pct:'EBITDA margin (%)',net_margin_pct:'Net margin (%)',return_average_assets_pct:'Return on average assets (%)',return_average_equity_pct:'Return on average equity (%)',current_ratio:'Current ratio (x)',debt_equity:'Debt / equity (x)',interest_coverage:'EBIT / interest (x)',cfo_margin_pct:'Operating cash margin (%)',fcf_margin_pct:'CFO less capex margin (%)',net_debt_ebitda:'Net debt / EBITDA (x)',ev_revenue:'EV / revenue (x)',ev_ebitda:'EV / EBITDA (x)',price_earnings:'P/E (x)',price_book:'P/B (x)'};
          const scroll=text('div','');scroll.style.overflowX='auto';
          const table=text('table','');table.style.width='100%';
          const thead=text('thead',''),header=text('tr','');
          for(const label of ['Metric',...analysis.companies.map(c=>c.name),'Median','Valid'])header.append(text('th',label));
          thead.append(header);table.append(thead);
          const tbody=text('tbody','');
          for(const [k,label] of Object.entries(labels)){
            const tr=text('tr','');tr.append(text('th',label));const group=analysis.group[k];
            for(const value of [...analysis.companies.map(c=>c.metrics[k]),group.median,group.valid]){const cell=text('td',String(value??'N/M'));cell.style.padding='8px';tr.append(cell)}
            tbody.append(tr);
          }
          table.append(tbody);scroll.append(table);panel.append(scroll);
          panel.append(text('p','N/M = unavailable or nonmeaningful. Medians are unweighted eligible observations, not investment rankings.'),button('Download peer evidence (includes figures)',()=>{
            const link=text('a','');link.download='aqua-peer-evidence.json';link.href=URL.createObjectURL(new Blob([JSON.stringify({assumptions,analysis,verification},null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));
          output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='financial_forecast'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.forecast_verify){
          const assumptions=JSON.parse(run.artifacts.forecast_intake),analysis=JSON.parse(run.artifacts.forecast_analyze),verification=JSON.parse(run.artifacts.forecast_verify),input=assumptions.input;
          const panel=text('section','','cc-info');
          panel.append(text('h3','Operating and liquidity scenarios'),text('p','Independent arithmetic verified · '+input.currency+' '+input.scale+' · hypothetical only'));
          for(const scenario of analysis.scenarios){
            panel.append(text('h4',scenario.name),text('p','Peak modeled buffer shortfall '+scenario.peak_buffer_shortfall+' · First breach '+(scenario.first_buffer_breach===null?'none':scenario.first_buffer_breach===0?'opening balance':'year '+scenario.first_buffer_breach)));
            const scroll=text('div','');scroll.style.overflowX='auto';
            const table=text('table','');table.style.width='100%';
            const columns=[['year','Year'],['revenue','Revenue'],['net_income','Net income'],['fcff','FCFF'],['closing_cash','Cash'],['closing_debt','Debt'],['buffer_shortfall','Shortfall']];
            const thead=text('thead',''),header=text('tr','');
            for(const [,label] of columns)header.append(text('th',label));
            thead.append(header);table.append(thead);
            const tbody=text('tbody','');
            for(const y of scenario.years){const tr=text('tr','');for(const [k] of columns){const cell=text(k==='year'?'th':'td',String(y[k]));cell.style.padding='8px';tr.append(cell)}tbody.append(tr)}
            table.append(tbody);scroll.append(table);panel.append(scroll);
          }
          panel.append(text('p','Negative cash is an unfunded model deficit. Year-end results do not establish intra-year liquidity.'),button('Download forecast evidence (includes assumptions)',()=>{
            const link=text('a','');link.download='aqua-forecast-evidence.json';link.href=URL.createObjectURL(new Blob([JSON.stringify({assumptions,analysis,verification},null,2)],{type:'application/json'}));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));
          output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='dcf_valuation'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.valuation_verify){
          const assumptions=JSON.parse(run.artifacts.valuation_intake), analysis=JSON.parse(run.artifacts.valuation_analyze), verification=JSON.parse(run.artifacts.valuation_verify), input=assumptions.input;
          const panel=text('section','','cc-info');
          panel.append(text('h3','Corporate valuation · hypothetical'),text('p','Independent arithmetic verified · '+input.currency+' '+input.scale+' · no live prices'));
          for(const scenario of analysis.scenarios){
            panel.append(text('h4',scenario.name),text('p','Operating value '+scenario.operating_value+' · equity residual '+scenario.equity_residual+' · per share '+(scenario.per_share??'not meaningful')));
          }
          panel.append(text('h4','Base sensitivity · equity residual'));
          const scroll=text('div','');scroll.style.overflowX='auto';
          const table=text('table','');table.style.width='100%';
          const header=text('tr','');header.append(text('th','WACC / growth'));
          for(const g of input.sensitivity.growth_pct)header.append(text('th',g+'%'));
          const thead=text('thead','');thead.append(header);table.append(thead);
          const tbody=text('tbody','');
          for(const [i,row] of analysis.sensitivity_equity.entries()){
            const tr=text('tr','');tr.append(text('th',input.sensitivity.wacc_pct[i]+'%'));
            for(const value of row){const td=text('td',value??'Invalid');td.style.padding='8px';tr.append(td);}
            tbody.append(tr);
          }
          table.append(tbody);scroll.append(table);panel.append(scroll);
          panel.append(button('Download valuation evidence (includes inputs)',()=>{
            const link=text('a','');link.download='aqua-valuation-evidence.json';
            link.href=URL.createObjectURL(new Blob([JSON.stringify({assumptions,analysis,verification},null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));
          output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='portfolio_risk'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.portfolio_verify){
          const summary=JSON.parse(run.artifacts.portfolio_intake), risk=JSON.parse(run.artifacts.portfolio_analyze);
          const verification=JSON.parse(run.artifacts.portfolio_verify);
          const panel=text('section','','cc-info');
          panel.append(text('h3','Portfolio risk · supplied sample'),text('p',summary.observations+' '+summary.frequency+' observations · constant-weight rebalancing · arithmetic verified'));
          panel.append(text('p','Compounded '+risk.compounded_return_pct+'% · maximum drawdown '+risk.max_drawdown_pct+'% · periodic volatility '+risk.sample_volatility_pct+'%'));
          const wealth=[100,...risk.series.map(r=>Number(r.wealth_index))];
          if(wealth.every(Number.isFinite)){
            const canvas=text('canvas','');canvas.width=640;canvas.height=280;canvas.style.width='100%';
            canvas.setAttribute('role','img');canvas.setAttribute('aria-label','Hypothetical sample wealth index starting at 100. Exact period values appear in the report.');
            const ctx=canvas.getContext('2d'),min=Math.min(...wealth),max=Math.max(...wealth),lo=min===max?min-1:min,hi=min===max?max+1:max,span=hi-lo;
            const px=i=>58+i*558/(wealth.length-1),py=v=>235-(v-lo)/span*189;
            ctx.fillStyle='#101e2b';ctx.fillRect(0,0,640,280);
            ctx.strokeStyle='#33475b';ctx.fillStyle='#b4c6d5';ctx.font='12px sans-serif';
            for(let i=0;i<=4;i++){const y=235-i*189/4;ctx.beginPath();ctx.moveTo(58,y);ctx.lineTo(616,y);ctx.stroke();
              const v=lo+(hi-lo)*i/4;ctx.fillText(Math.abs(v)>100000?v.toExponential(1):v.toFixed(1),4,y+4)}
            ctx.strokeStyle='#73dfe2';ctx.lineWidth=2.5;ctx.beginPath();
            wealth.forEach((v,i)=>i?ctx.lineTo(px(i),py(v)):ctx.moveTo(px(i),py(v)));ctx.stroke();
            ctx.fillStyle='#73dfe2';ctx.beginPath();ctx.arc(px(wealth.length-1),py(wealth.at(-1)),4,0,Math.PI*2);ctx.fill();
            ctx.fillStyle='#c4d6df';ctx.fillText('Start',58,258);ctx.textAlign='right';ctx.fillText('Period '+summary.observations,616,258);
            ctx.textAlign='left';ctx.fillText('Sample wealth index · 100 at start',58,23);
            panel.append(canvas);
          }
          panel.append(text('h4','Hypothetical stresses'));
          const list=text('ul','');
          for(const scenario of risk.scenarios)list.append(text('li',scenario.name+' · '+scenario.return_pct+'% · '+summary.currency+' '+scenario.pnl+' P/L'));
          if(risk.scenarios.length)panel.append(list);else panel.append(text('p','No stress scenarios supplied.'));
          panel.append(text('p','Historical sample only. This is not live market data or a forecast.'),button('Download risk JSON (includes source returns)',()=>{
            const link=text('a','');link.download='aqua-portfolio-evidence.json';
            link.href=URL.createObjectURL(new Blob([JSON.stringify({assumptions:summary,analysis:risk,verification},null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));
          output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='behavior_review'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.behavior_verify){
          const review=JSON.parse(run.artifacts.behavior_verify);
          const panel=text('section','','cc-info');
          panel.append(text('h3','Behavioral acceptance evidence'),text('p','Restricted interpreters · supplied expectations only · '+review.candidate_status.replaceAll('_',' ')));
          for(const side of ['before','after']){
            const counts=review.versions[side];
            panel.append(text('h4',side==='before'?'Baseline':'Candidate'),text('p',counts.pass+' passed · '+counts.fail+' failed · '+counts.inconclusive+' inconclusive'));
          }
          for(const contract of review.contracts){
            panel.append(text('h4',contract.path+' :: '+contract.function));
            const list=text('ul','');
            for(const c of contract.cases)list.append(text('li',JSON.stringify(c.args)+' → '+JSON.stringify(c.expected)+' · '+c.change.replaceAll('_',' ')+' · '+c.before.status+' → '+c.after.status));
            panel.append(list);
          }
          panel.append(button('Download verified behavior JSON',()=>{
            const link=text('a','');link.download='aqua-behavior-evidence.json';
            link.href=URL.createObjectURL(new Blob([JSON.stringify(review,null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));
          output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='regression_review'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.regression_verify){
          const review=JSON.parse(run.artifacts.regression_compare);
          const panel=text('section','','cc-info');
          panel.append(text('h3','Regression triage'),text('p','Proposed checks only · submitted source was not executed.'));
          for(const priority of [0,1,2,3]){
            const tasks=review.tests.filter(t=>t.priority===priority);
            if(tasks.length){
              panel.append(text('h4','P'+priority+' · '+tasks.length+' file'+(tasks.length===1?'':'s')));
              const list=text('ul','');
              for(const task of tasks)list.append(text('li',task.path+' · '+task.reasons.map(r=>r.replaceAll('_',' ')).join(', ')));
              panel.append(list);
            }
          }
          if(!review.tests.length)panel.append(text('p','No targeted checks inferred. Keep the existing test suite.'));
          panel.append(button('Download verified comparison JSON',()=>{
            const data={comparison:review,baseline:JSON.parse(run.artifacts.regression_before),candidate:JSON.parse(run.artifacts.regression_after),verification:run.artifacts.regression_verify};
            const link=text('a','');link.download='aqua-regression-evidence.json';
            link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));link.click();
            setTimeout(()=>URL.revokeObjectURL(link.href),10000);
          },'file'));
          output.insertBefore(panel,output.lastChild);
        }
        if(run.kind==='project_review'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.project_verify){
          // Only verified explicit import references become edges. The report is the accessible text equivalent.
          const inv=JSON.parse(run.artifacts.project_inventory), graph=JSON.parse(run.artifacts.project_dependencies);
          const files=inv.files, n=files.length;
          if(n>=1&&n<=12){
            const panel=text('section','','cc-info');
            panel.append(text('h3','Project dependency map'),text('p','Arrows point from importing file to referenced file. Dashed arrows are possible submodule references; amber nodes are in a potential cycle.'));
            const canvas=text('canvas','');canvas.width=600;canvas.height=430;canvas.style.width='100%';
            canvas.setAttribute('role','img');canvas.setAttribute('aria-label','Dependency graph. Exact paths and direction are listed in the report below.');
            const ctx=canvas.getContext('2d'), positions=files.map((_,i)=>({x:300+(n===1?0:235*Math.cos(i*2*Math.PI/n-Math.PI/2)),y:215+(n===1?0:170*Math.sin(i*2*Math.PI/n-Math.PI/2))}));
            ctx.fillStyle='#101e2b';ctx.fillRect(0,0,600,430);
            const exact=new Set(graph.references.filter(r=>r[4]==='local').map(r=>r[0]+':'+r[5]));
            const cycle=new Set(graph.cycles.flat());
            for(const [i,j] of graph.edges){
              const a=positions[i],b=positions[j];if(!a||!b)continue;
              ctx.strokeStyle=exact.has(i+':'+j)?'#72d7dd':'#aa9de8';ctx.fillStyle=ctx.strokeStyle;
              ctx.lineWidth=1.7;ctx.setLineDash(exact.has(i+':'+j)?[]:[5,5]);
              let endX,endY,angle;
              ctx.beginPath();
              if(i===j){
                ctx.arc(a.x+17,a.y-21,17,.65,Math.PI*2+.65);endX=a.x+17+17*Math.cos(.65);endY=a.y-21+17*Math.sin(.65);angle=.65+Math.PI/2;
              }else{
                const dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy),ux=dx/d,uy=dy/d;
                const x=a.x+ux*14,y=a.y+uy*14;
                endX=b.x-ux*15;endY=b.y-uy*15;
                const reciprocal=graph.edges.some(e=>e[0]===j&&e[1]===i);
                const cx=(x+endX)/2+(reciprocal?-uy*22:0),cy=(y+endY)/2+(reciprocal?ux*22:0);
                ctx.moveTo(x,y);ctx.quadraticCurveTo(cx,cy,endX,endY);angle=Math.atan2(endY-cy,endX-cx);
              }
              ctx.stroke();ctx.setLineDash([]);ctx.beginPath();ctx.moveTo(endX,endY);
              ctx.lineTo(endX-8*Math.cos(angle-.48),endY-8*Math.sin(angle-.48));
              ctx.lineTo(endX-8*Math.cos(angle+.48),endY-8*Math.sin(angle+.48));ctx.closePath();ctx.fill();
            }
            for(const [i,pos] of positions.entries()){
              ctx.beginPath();ctx.arc(pos.x,pos.y,13,0,Math.PI*2);
              ctx.fillStyle=inv.changed.includes(files[i].path)?'#1b6b83':'#183247';ctx.fill();
              ctx.lineWidth=2;ctx.strokeStyle=cycle.has(i)?'#f8bb73':'#83dce4';ctx.stroke();
              ctx.fillStyle='#fff';ctx.font='bold 12px sans-serif';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(String(i+1),pos.x,pos.y);
            }
            panel.append(canvas);
            const legend=text('ol','');
            for(const file of files)legend.append(text('li',file.path+(inv.changed.includes(file.path)?' · changed':'')));
            panel.append(legend,button('Download dependency evidence JSON',()=>{
              const link=text('a','');link.download='aqua-project-dependencies.json';
              link.href=URL.createObjectURL(new Blob([JSON.stringify({inventory:inv,graph,verification:run.artifacts.project_verify},null,2)],{type:'application/json'}));link.click();
              setTimeout(()=>URL.revokeObjectURL(link.href),10000);
            },'file'));
            output.insertBefore(panel,output.lastChild);
          }
        }
        if(run.kind==='code_repair'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.repair_verify){
          const checked=JSON.parse(run.artifacts.repair_verify);
          if(checked.status==='accepted'&&typeof checked.patch?.code==='string'){
            output.append(button('Download candidate .py',()=>{
              const link=text('a','');link.download='aqua-candidate.py';link.href=URL.createObjectURL(new Blob([checked.patch.code],{type:'text/plain'}));
              link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
            },'file'));
          }
        }
        if(run.kind==='statement_source'&&heading==='Final result'&&run.state==='complete'&&run.artifacts.source_extract){
          output.append(button('Review figures',()=>window.aquaCoreChat.reviewSource(run.id).catch(e=>{notice.textContent=e.message}),'check'));
        }
        if(value)output.append(button('Download text',()=>{
          const link=text('a','');
          link.href=URL.createObjectURL(new Blob([value],{type:'text/plain'}));
          link.download='aqua-'+run.id.slice(0,8)+'.txt';link.click();
          setTimeout(()=>URL.revokeObjectURL(link.href),10000);
        },'file'));
      };
      steps.append(text('h2',run.kind.toUpperCase()+' · '+run.events.length+' steps'));
      if(run.result)steps.append(button('Final result',()=>show('Final result',run.result),'check'));
      for(const e of run.events){
        const row=button(e.role,()=>show(e.role,run.artifacts[e.step]||e.status,e.contract||null));
        row.replaceChildren(text('small',(e.dependencies.join(' + ')||'Core')+' → '+e.step),
          text('strong',e.role),text('span',e.room+' · '+(e.contract?e.contract.effect+' · ':'')+(e.destination?e.destination+' · ':'')+e.status+(e.ms==null?'':' · '+e.ms+' ms · '+e.size+' B')));
        steps.append(row);
      }
      show(run.result?'Final result':'Checkpoint',run.result||run.error||run.state);
    }
  }
  function watchAgents(){
    if(!enabled||!token)return;
    const version=epoch;
    const tiles=stage.querySelectorAll('.cc-metrics>div');
    const server=stage.querySelector('.cc-dest-row strong');
    if(!server)return;
    const tick=async()=>{
      if(epoch!==version||!server.isConnected)return;
      let data;
      try{data=await call('health')}catch{}
      if(epoch!==version)return;
      server.textContent=data?'Local · 2 slots':'Unavailable';
      const sample=requestList().at(-1);
      const fields=stage.querySelectorAll('.cc-dest-row strong');
      if(sample&&fields.length>=4){
        fields[1].parentElement.querySelector('span').textContent='Selected API';
        fields[1].closest('.cc-destination').title='Most recent HTTP response in the selected execution. Time includes receiving and decoding metadata.';
        fields[1].textContent=sample.host;
        fields[1].title='Selected run · most recent HTTP request';
        fields[2].textContent=sample.ms+' ms';
        fields[3].textContent=sample.status;
      }
      const labels=['Busy slots','Free slots','Active runs'];
      for(const [i,k] of ['occupied','free','runs'].entries()){
        const tile=tiles[i+2];
        tile.title='Local worker pool · catalog profiles are not workers';
        tile.querySelector('span').textContent=labels[i];
        tile.querySelector('strong').textContent=data?.[k]??'—';
      }
      if(data)timer=setTimeout(tick,1500);
    };
    tick();
  }
  function flow(detail,inspect){
    if(!enabled||!token||!latest)return false;
    const run=latest;
    const rows=run.events.flatMap(e=>e.dependencies.map(key=>[run.events.find(a=>a.step===key&&a.status==='complete'),e])).filter(([a])=>a);
    if(!rows.length)return false;
    const list=text('section','','flow-list');
    list.append(text('h2','Recorded handoffs'),text('p',run.kind+' · '+rows.length+' dependencies · selected run snapshot'));
    for(const [a,b] of rows){
      const item=button(a.role+' to '+b.role,()=>{
        detail.replaceChildren(text('h3',a.role+' → '+b.role),text('p',a.room+' → '+b.room),
          text('p','Source output · '+a.size+' UTF-8 bytes'),text('p','Recipient at capture · '+b.status),
          button('Inspect outputs',()=>go('#lab/execution'),'execution'));
        inspect(true);
      });
      const line=text('span',a.step+' · '+a.size+' B');
      line.insertAdjacentHTML('beforeend','<svg viewBox="0 0 160 20" preserveAspectRatio="none" aria-hidden="true"><path stroke="var(--accent-lab)" d="M0 4C86 4 74 16 158 16m-6-4 6 4-6 4"/></svg>');
      item.replaceChildren(text('span',a.role),line,text('span',b.role));
      list.append(item);
    }
    stage.replaceChildren(list);
    detail.replaceChildren(text('h3','Local handoffs'),text('p','Each line identifies one dependency. Bytes measure the source output, not network traffic.'));
    return true;
  }
  function apiSummary(panel){
    if(!enabled||!token)return;
    const box=text('section','');
    panel.append(box);
    const sample=requestList().at(-1);
    if(sample)box.append(text('h4','Selected run · last response'),text('p',sample.host+' · '+sample.status+' · '+sample.ms+' ms'));
    call('health').then(info=>{
      if(!box.isConnected)return;
      box.append(text('h4','Launcher configuration'),text('p','Crossref · '+(info.web?'requires approval':'off')),
        text('p',info.providers.length?'Configured, availability unverified · '+info.providers.join(', '):'No external models configured.'));
    }).catch(()=>box.append(text('p','Configuration unavailable')));
  }
  // Live Network view: poll the activity journal (agent / file hops) with the unlocked session.
  const activity=since=>call('activity',{since});
  return {enabled,command,open,leave,events:()=>events,flow,watchAgents,apiSummary,activity};
}

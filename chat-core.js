'use strict';
// The launcher keeps the capability token inside localWorkspace. No history is
// forwarded to a model. Artifacts are retrieved by run ID, never from Markdown.
function installCoreChat({call,unlocked,unlock,reconnect,record,inspect,allowed,logout}){
  const remote=document.documentElement.dataset.remote==='1';
  const sync=document.documentElement.dataset.sync==='1';
  const pub=document.documentElement.dataset.public==='1';
  function node(tag,label='',cls=''){
    const el=document.createElement(tag);el.className=cls;el.textContent=label;return el;
  }
  function ask(title,description,action,preview='',password=false){
    return new Promise(resolve=>{
      const dialog=node('dialog','','core-dialog');
      dialog.setAttribute('aria-labelledby','coreTitle');
      const form=node('form'),heading=node('h2',title);
      heading.id='coreTitle';
      const logo=node('img');logo.alt='';if(password){logo.src='assets/brand/aqua-lockup-512.png';logo.alt='Aqua';logo.className='brand-lockup'}else logo.src='aqua.svg';
      form.append(logo,heading,node('p',description));
      if(preview)form.append(node('pre',preview));
      const field=node('input');
      if(password){
        field.type='password';field.placeholder=pub?'Access code':remote?'One-time pairing code':'Temporary terminal code';field.autocomplete='off';
        field.required=true;field.setAttribute('aria-label',field.placeholder);form.append(field);
      }
      const actions=node('footer'),cancel=node('button','Cancel'),submit=node('button',action);
      cancel.type='button';cancel.onclick=()=>dialog.close();
      form.onsubmit=e=>{e.preventDefault();dialog.close('approved')};
      dialog.onclose=()=>{
        resolve(dialog.returnValue==='approved'?(password?field.value.trim():true):false);
        field.value='';dialog.remove();
      };
      actions.append(cancel,submit);form.append(actions);dialog.append(form);
      document.body.append(dialog);dialog.showModal();(password?field:cancel).focus();
    });
  }
  let pendingConnection=null;
  function connect(){
    if(pendingConnection)return pendingConnection;
    const attempt=connectOnce();
    pendingConnection=attempt.finally(()=>{pendingConnection=null;});
    return pendingConnection;
  }
  async function connectOnce(){
    if(pub&&typeof aquaLive==='function'&&!aquaLive()){
      // Not live yet: a calm notice instead of an unlock prompt. No code field, no request.
      await ask("Aqua isn't live yet","Aqua's server is still being set up, so she can't answer yet. Nothing you type here is sent anywhere. Please check back soon.","OK");
      return false;
    }
    if(unlocked())return true;
    if(reconnect&&await reconnect())return true;
    const code=await ask(remote?'Pair this device':'Unlock Aqua Core',sync?'Enter a code from your computer. All paired owner devices can read and delete encrypted-at-rest shared saved runs. Temporary chats are unavailable. Use synthetic data only.':remote?'Enter a fresh one-time code from the computer. This private Wi-Fi pilot keeps separate temporary server runs and supports local tasks only. Reloading requires a new pairing. Use synthetic data.':pub?'Enter your access code. Aqua is invite-only: ask Morgan for a code. After 10 wrong tries, unlocking pauses for 15 minutes.':'Use the code printed by the launcher. Normal Chat saves runs and checkpoints on this computer separately from chat history. Delete saved runs in Execution. Temporary chats use memory only.',remote?'Pair device':'Unlock','',true);
    if(!code)return false;
    await unlock(code);
    return true;
  }
  async function prepare(text,files,search,mode,temporary){
    if(sync&&temporary)throw Error("Temporary chat is not available in shared mode. Use the isolated launcher for private temporary work.");
    if(search&&/^(?:statement(?:-source|-reviewed)?|claim-review|code-review|code-repair|project-review|regression-review|behavior-review|portfolio-risk|dcf-valuation|financial-forecast|peer-comparison|leveraged-buyout|merger-analysis|bond-valuation|options-pricing|monte-carlo|normal-risk|forward-valuation|swap-valuation|correlated-mc|efficient-frontier|portfolio-attribution|portfolio-stress|gbm-simulation|ratio-optimizer|portfolio-backtest|capm-analysis|risk-parity|walk-forward|backtest-bootstrap|multi-factor|bond-portfolio|drawdown-recovery|cost-optimizer|robust-covariance|threshold-rebalance|regime-diagnostics|strategy-compare)\s*:/i.test(text.trim()))throw Error('Switch Search off before submitting private source data.');
    if(!await connect())return null;
    let request=text;
    if(files.length){
      if(search||files.length>1)throw Error('Use one local text document at a time with Search off.');
      const file=files[0],doc=await AquaFiles.prepare(file);
      if(!doc.text.trim()||doc.images.length||doc.notice||doc.nativeOnly)
        throw Error('This file needs image analysis or has incomplete text. No content was sent to a provider.');
      const sourceReview=/^statement-source:?$/i.test(text.trim());
      const claimReview=/^claim-review:?$/i.test(text.trim());
      if(claimReview&&!/\.json$/i.test(file.name))throw Error("Attach a JSON claim evidence manifest.");
      const codeReview=/^code-review:?$/i.test(text.trim());
      const codeRepair=/^code-repair:?$/i.test(text.trim());
      const projectReview=/^project-review:?$/i.test(text.trim());
      const regressionReview=/^regression-review:?$/i.test(text.trim());
      const behaviorReview=/^behavior-review:?$/i.test(text.trim());
      const security=/^(bond-valuation|options-pricing|monte-carlo|normal-risk|forward-valuation|swap-valuation|correlated-mc|efficient-frontier|portfolio-attribution|portfolio-stress|gbm-simulation|ratio-optimizer|portfolio-backtest|capm-analysis|risk-parity|walk-forward|backtest-bootstrap|multi-factor|bond-portfolio|drawdown-recovery|cost-optimizer|robust-covariance|threshold-rebalance|regime-diagnostics|strategy-compare):?$/i.exec(text.trim());
      if(security&&!/\.json$/i.test(file.name))throw Error("Attach a JSON valuation contract.");
      const merger=/^merger-analysis:?$/i.test(text.trim());
      if(merger&&!/\.json$/i.test(file.name))throw Error("Attach a JSON merger contract.");
      const buyout=/^leveraged-buyout:?$/i.test(text.trim());
      if(buyout&&!/\.json$/i.test(file.name))throw Error("Attach a JSON buyout contract.");
      const peers=/^peer-comparison:?$/i.test(text.trim());
      if(peers&&!/\.json$/i.test(file.name))throw Error("Attach a JSON peer comparison contract.");
      const forecast=/^financial-forecast:?$/i.test(text.trim());
      if(forecast&&!/\.json$/i.test(file.name))throw Error("Attach a JSON forecast contract.");
      const valuation=/^dcf-valuation:?$/i.test(text.trim());
      if(valuation&&!/\.json$/i.test(file.name))throw Error("Attach a JSON DCF contract.");
      const portfolioRisk=/^portfolio-risk:?$/i.test(text.trim());
      if(portfolioRisk&&!/\.json$/i.test(file.name))throw Error('Attach a JSON portfolio contract for portfolio-risk.');
      if(behaviorReview&&!/\.json$/i.test(file.name))throw Error('Attach a JSON behavioral contract for behavior-review.');
      if(regressionReview&&!/\.json$/i.test(file.name))throw Error('Attach a JSON snapshot pair for regression-review.');
      if(projectReview&&!/\.json$/i.test(file.name))throw Error('Attach a JSON project manifest for project-review.');
      if(codeReview&&!/\.py$/i.test(file.name))throw Error('Attach a Python source file for code-review.');
      if(codeRepair&&!/\.json$/i.test(file.name))throw Error('Attach the JSON test contract for code-repair.');
      if(sourceReview&&!/\.(pdf|txt)$/i.test(file.name))throw Error('Use a TXT or text PDF for source review.');
      const prefix=security?security[1].toLowerCase():sourceReview?'statement-source':claimReview?'claim-review':codeReview?'code-review':codeRepair?'code-repair':projectReview?'project-review':regressionReview?'regression-review':behaviorReview?'behavior-review':portfolioRisk?'portfolio-risk':valuation?'dcf-valuation':forecast?'financial-forecast':peers?'peer-comparison':buyout?'leveraged-buyout':merger?'merger-analysis':/\.csv$/i.test(file.name)?(/^statement:?$/i.test(text.trim())?'statement':'csv'):/\.py$/i.test(file.name)?'python':/\.html?$/i.test(file.name)?'html':'document';
      const targeted=prefix==='document'&&(/\?|\b(find|where|which|who|locate|when|what|how much|how many)\b/i.test(text))&&!/summari[sz]e|key points/i.test(text);
      if((prefix==='document'||prefix==='statement-source')&&doc.pdfPages){
        request=prefix+': AQUA-PDF\n'+JSON.stringify({question:targeted?text.replace(/\s+/g,' '):'',pages:doc.pdfPages,total:doc.pdfTotal});
      }else request=prefix+': '+(targeted?'AQUA-DOC\n'+text.replace(/\s+/g,' ')+'\n':'')+doc.text;
    }else if(search&&!/^\s*(public-web|web):/i.test(text))request='web: '+text;
    if(!request.trim()||request.length>8000)throw Error('Use up to 8,000 characters including any extracted text. No partial file was analyzed.');
    const job={request,mode,temporary};
    const plan=await call('preview',{...job,external:!files.length});
    if(plan.blocked)throw Error(plan.blocked);
    if(files.length&&(plan.destination||plan.usesModel))throw Error('Attachments are local only.');
    if(plan.destination){
      const web=plan.kind==='web', publicWeb=plan.kind==='public_web';
      const ok=await ask(publicWeb?'Search public web?':web?'Search Crossref?':'Send to '+plan.destination+'?',
        (publicWeb?'Send only this public query to Brave Search (api.search.brave.com). Search-index snippets only; charges may apply.':web?'Search publication metadata and check up to three DOI records at api.crossref.org.':
        'Send this message and any generated drafts to the selected provider for '+plan.capability+'. Provider charges may apply.'+(plan.visualTools&&plan.visualTools.length?' If a chart would help, Aqua may also use: '+plan.visualTools.join(', ')+' (only the data topic is sent), with up to 3 more requests to the same provider.':''))+
        (plan.fallbacks&&plan.fallbacks.length?' If it fails, Aqua may instead send it to these free models only: '+plan.fallbacks.join(', ')+'.':'')+(plan.retries?' A rate-limited or failed request may be retried up to '+plan.retries+' times.':'')+
        ' Up to '+plan.calls+' requests. No previous messages or files. Approval expires in 90 seconds.',
        'Allow once',plan.payload);
      if(!ok)return null;
      job.ticket=plan.ticket;job.approveNetwork=true;
    }else if(sync){
      if(!await ask("Run in shared workspace?","Your supplied input and result will be stored on the host and accessible to all paired owner devices.","Run and save",plan.roles.join(" → ")))return null;
    }else if(files.length||plan.kind==='project'){
      const info=files.length?'Use the extracted file for '+plan.kind+' analysis only. '+(plan.kind==='document'?'Extract source passages and check their line references. ':'This tool uses the file contents only. ')+' ':
        'Build an offline, two-number calculator with four operations. Research uses the local design catalog. ';
      if(!await ask(files.length?'Analyze on this device?':'Build calculator?',info+
          (temporary?'This run stays in memory.':'Input and output will be saved in Execution.'),'Run locally',plan.roles.join(' → ')))return null;
    }
    job.approveModel=plan.usesModel;
    return job;
  }
  function begin(chat,job){
    const id=chat.id,started=performance.now();
    const state={phase:'thinking',status:'Preparing local run…',activity:[]};
    pending.set(id,state);
    return async()=>{
      let key;
      const message={role:'assistant',text:'',activity:[]};
      try{
        key=await call('start',job);
        state.cancel=async()=>{try{await call('cancel',{id:key})}catch(e){toast(e.message)}};
        let run;
        do{
          run=await call('get',{id:key});
          if(!job.temporary)record(run);
          if(run.state!=='running')break;
          state.status=run.events.filter(e=>e.status==='running').map(e=>e.role).join(' · ')||'Working…';
          if(active===id&&$('liveReply')){
            const live=$('liveReply');
            if(!live.querySelector('.core-stop'))live.replaceWith(replyElement(state));
            else live.firstChild.textContent=state.status;
          }
          await new Promise(resolve=>setTimeout(resolve,200));
        }while(true);
        message.activity=run.events.map(e=>({kind:['web','public_web'].includes(run.kind)?'web':'tool',title:e.role,
          detail:[e.status,e.room,e.destination,e.ms!=null?e.ms+' ms':''].filter(Boolean).join(' · ')}));
        if(!job.temporary)message.coreRun=key;
        if(run.answered_by&&run.answered_by.text)message.answeredBy={text:String(run.answered_by.text).slice(0,300)};
        if(run.state!=='complete')throw Error(run.error||'Run '+run.state+'.');
        if(run.kind==='project'){
          message.text='Your offline calculator is ready. It supports addition, subtraction, multiplication and division.';
          if(job.temporary)message.text+='\n\n'+String.fromCharCode(96).repeat(3)+'html\n'+run.result+'\n'+String.fromCharCode(96).repeat(3);
        }else{message.text=run.result;window.aquaVisuals?.attach(message)}
        message.coreKind=run.kind;
        message.literal=!['answer','web','public_web','syntax','coding','formula'].includes(run.kind);
      }catch(e){message.error=true;message.text=e.message||'Run unavailable.';if(key&&!job.temporary){message.coreRun=key;message.text+=sync?' Open Synced runs to check the saved run; do not submit it again automatically.':' Open Execution to check the saved run; do not submit it again automatically.'}}
      finally{
        if(job.temporary&&key)await call('delete',{id:key}).catch(()=>{});
        message.elapsedMs=performance.now()-started;
        pending.delete(id);
        if(chats.includes(chat)){chat.messages.push(message);persistChats()}
        if(active===id){
          const live=$('liveReply');
          if(live)live.replaceWith(messageElement(message,true,chat.messages.length-1));
          else renderChat();
          updateInput();scrollToEnd();
        }
      }
    };
  }
  async function reviewSource(id){
    if(!await connect())return;
    const preview=await call('source_preview',{id});
    const dlg=node('dialog','','core-dialog core-review');
    const form=node('form');
    const heading=node('h2','Review extracted figures');
    const desc=node('p','Compare each source line with the original statement. Entity, fiscal year, currency and scale are supplied by you, not inferred. Only complete, reviewed figures can create a new saved local analysis.');
    form.append(heading,desc);
    const fields={};
    for(const [key,label,placeholder] of [['entity','Entity','Company name'],['year','Fiscal year','2025'],['currency','Currency','USD'],['scale','Scale','']]){
      const block=node('label',label,'source-field');
      const field=node(key==='scale'?'select':'input');
      field.required=true;field.setAttribute('aria-label',label);
      if(key==='scale'){
        field.add(new Option('Choose scale',''));
        for(const s of ['units','thousands','millions'])field.add(new Option(s,s));
      }else field.placeholder=placeholder;
      block.append(field);form.append(block);fields[key]=field;
    }
    const choices={};let complete=true;
    const list=node('div','','source-review-list');
    for(const [metric,items] of Object.entries(preview.manifest.candidates)){
      const block=node('label',metric.replaceAll('_',' '),'source-field');
      const select=node('select');
      select.setAttribute('aria-label',metric);select.required=true;
      select.add(new Option(items.length===0?'Missing — extraction cannot be approved':'Select source amount',''));
      items.forEach((item,i)=>select.add(new Option(item[3]+' · L'+item[0]+(item[1]?' · '+item[1]:'')+' · '+item[2],String(i))));
      if(items.length===1)select.value='0';
      if(!items.length){complete=false;select.disabled=true}
      const exact=node('p',items.length===1?items[0][2]:items.length?'Choose a candidate after inspecting the exact source.':'Provide a clearer, complete source passage.');
      select.onchange=()=>{exact.textContent=select.value===''?'No candidate selected':items[Number(select.value)][2]};
      block.append(select,exact);list.append(block);choices[metric]=select;
    }
    form.append(list);
    const confirmLabel=node('label','');
    const confirmBox=node('input');confirmBox.type='checkbox';confirmBox.required=true;
    confirmLabel.append(confirmBox,node('span',' I checked the selected figures, accounting scope, period, currency, scale and sign conventions against the original source. Save a new local analysis.'));
    form.append(confirmLabel);
    const status=node('p',complete?'Approval expires in ten minutes.':'Incomplete extraction. Nothing will be calculated.');
    status.setAttribute('role','status');form.append(status);
    const footer=node('footer');const close=node('button','Close');close.type='button';close.onclick=()=>dlg.close();
    const submit=node('button','Approve and analyze');submit.disabled=!complete;footer.append(close,submit);form.append(footer);
    dlg.append(form);document.body.append(dlg);dlg.onclose=()=>dlg.remove();dlg.showModal();close.focus();
    form.onsubmit=async e=>{
      e.preventDefault();
      if(!complete||!confirmBox.checked||Object.values(choices).some(el=>el.value===''))return;
      const metadata=Object.fromEntries(Object.entries(fields).map(([k,el])=>[k,k==='year'?Number(el.value):el.value.trim()]));
      const selection=Object.fromEntries(Object.entries(choices).map(([k,el])=>[k,Number(el.value)]));
      submit.disabled=true;
      try{
        const child=await call('source_approve',{id,ticket:preview.ticket,choices:selection,metadata,approve:true});
        if(!dlg.isConnected)return;
        status.textContent='Running the approved local financial workflow…';
        let run;
        do{
          run=await call('get',{id:child});
          if(!dlg.isConnected)return;
          status.textContent=run.events.map(ev=>ev.role+' · '+ev.status).join('  |  ');
          if(run.state!=='running')break;
          await new Promise(r=>setTimeout(r,220));
        }while(true);
        record(run);
        if(run.state!=='complete')throw Error(run.error||'Analysis failed.');
        const result=node('pre',run.result,'source-review-result');
        const download=node('button','Download report');download.type='button';
        download.onclick=()=>{const link=node('a');link.download='aqua-reviewed-statement.txt';link.href=URL.createObjectURL(new Blob([run.result],{type:'text/plain'}));link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000)};
        footer.replaceChildren(close,download);
        if(allowed()){const show=node('button','Inspect run');show.type='button';show.onclick=()=>{dlg.close();inspect(child)};footer.append(show)}
        form.replaceChildren(node('h2','Reviewed statement'),node('p','Saved as a separate local Execution run.'),result,footer);
      }catch(e){status.textContent=e.message+' Close and reopen the review to get a fresh approval.'}
    };
  }
  function controls(message,el,index){
    window.aquaVisuals?.mount(message,el);
    if(message.coreKind==='document'){
      const previous=chats.find(c=>c.id===active)?.messages[index-1];
      const file=previous?.files?.[0];
      if(file&&/\.pdf$/i.test(file.name)){
        const pages=new Set(Array.from(message.text.matchAll(/^L\d+ · Physical PDF page (\d+) · offset /gm),m=>Number(m[1])));
        const links=node('div','','core-links');
        for(const page of pages){
          const link=node('button','View page '+page);
          link.onclick=async()=>{
            const dlg=node('dialog','','core-dialog core-page');
            const close=node('button','Close');
            const title=node('h2','Physical PDF page '+page);
            const canvas=node('canvas');canvas.setAttribute('aria-label',file.name+' · page '+page);
            const status=node('p','Reading original PDF…');
            const header=node('header');header.append(title,close);
            dlg.append(header,status,canvas);
            close.onclick=()=>dlg.close();
            dlg.onclose=()=>{dlg.remove();canvas.width=0};
            document.body.append(dlg);dlg.showModal();
            try{await AquaFiles.pagePreview(file,page,canvas);status.remove()}
            catch{status.textContent='Could not open the original PDF page.'}
          };
          links.append(link);
        }
        if(links.childElementCount)el.append(links);
      }
    }
    if(!/^[a-f0-9]{32}$/.test(message.coreRun||''))return;
    const bar=node('div','','core-links');
    if(!message.error&&['project','document','lookup','table','web','public_web','claim_review','graph','map','statement','statement_source','statement_reviewed','code_review','code_repair','project_review','regression_review','behavior_review','portfolio_risk','dcf_valuation','financial_forecast','peer_comparison','leveraged_buyout','merger_analysis','bond_valuation','options_pricing','monte_carlo','normal_risk','forward_valuation','swap_valuation','correlated_mc','efficient_frontier','portfolio_attribution','portfolio_stress','gbm_simulation','ratio_optimizer','portfolio_backtest','capm_analysis','risk_parity','walk_forward','backtest_bootstrap','multi_factor','bond_portfolio','drawdown_recovery','cost_optimizer','robust_covariance','threshold_rebalance','regime_diagnostics','strategy_compare','release_check'].includes(message.coreKind)){
      const download=node('button',message.coreKind==='project'?'Download calculator':'Download report');
      download.onclick=async()=>{
        try{
          if(!await connect())return;
          const run=await call('get',{id:message.coreRun});
          if(!run.result||run.kind!==message.coreKind)throw Error('Artifact unavailable.');
          const link=node('a');
          link.download='aqua-'+run.kind+(run.kind==='project'?'.html':'.txt');
          link.href=URL.createObjectURL(new Blob([run.result],{type:'application/octet-stream'}));
          link.click();setTimeout(()=>URL.revokeObjectURL(link.href),10000);
        }catch(e){toast(e.message)}
      };
      bar.append(download);
    }
    if(!message.error&&message.coreKind==='code_repair'&&message.text.startsWith('Bounded Python repair · ACCEPTED')){
      const save=node('button','Download candidate .py');
      save.onclick=async()=>{
        try{
          if(!await connect())return;
          const run=await call('get',{id:message.coreRun});
          if(run.kind!=='code_repair'||run.state!=='complete')throw Error('Candidate unavailable.');
          const checked=JSON.parse(run.artifacts.repair_verify);
          if(checked.status!=='accepted'||typeof checked.patch?.code!=='string')throw Error('No accepted candidate.');
          const a=node('a');a.download='aqua-candidate.py';a.href=URL.createObjectURL(new Blob([checked.patch.code],{type:'text/plain'}));
          a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000);
        }catch(e){toast(e.message)}
      };bar.append(save);
    }
    if(!message.error&&message.coreKind==='statement_source'&&message.text.includes('Financial source extraction · proposals only')){
      const review=node('button','Review figures');review.onclick=()=>reviewSource(message.coreRun).catch(e=>toast(e.message));bar.append(review);
    }
    {
      const open=node('button','Inspect run','core-inspect');
      if(remote||(!allowed()&&innerWidth>=960))open.hidden=true;
      open.onclick=()=>inspect(message.coreRun);bar.append(open);
    }
    if(bar.childElementCount)el.append(bar);
  }
  if(sync){
    const trigger=node("button","Synced runs","lab-entry sync-entry");
    trigger.type="button";trigger.setAttribute("aria-label","Open synced runs");
    $("topNew").before(trigger);
    trigger.onclick=async()=>{
      if(trigger.disabled)return;
      trigger.disabled=true;
      try{
        if(!await connect())return;
        const dialog=node("dialog","","core-dialog sync-dialog");
        const heading=node("h2","Synced runs");heading.id="sync-title";dialog.setAttribute("aria-labelledby",heading.id);
        const body=node("div","","sync-list"),status=node("p",""),footer=node("footer");
        status.setAttribute("role","status");
        const refresh=node("button","Refresh"),signout=node("button","Sign out"),close=node("button","Close");
        for(const b of [refresh,signout,close])b.type="button";
        footer.append(refresh,signout,close);
        dialog.append(heading,node("p","Saved runs shared by your paired devices. Chat transcripts and original files stay on their own device."),status,body,footer);
        document.body.append(dialog);dialog.showModal();close.onclick=()=>dialog.close();dialog.onclose=()=>dialog.remove();
        let busy=false;
        async function load(){
          if(busy||!dialog.isConnected)return;
          busy=true;status.textContent="Loading saved runs…";
          try{
            const runs=await call("list");body.replaceChildren();
            for(const run of runs){
              const card=node("div","","sync-run"),label=node("strong",run.kind.replaceAll("_"," ")+" · "+run.state),time=node("p",new Date(run.created*1000).toLocaleString());
              const open=node("button","View run");open.type="button";
              open.onclick=async()=>{
                try{
                  const full=await call("get",{id:run.id});
                  const prior=card.querySelector("pre");if(prior)prior.remove();
                  card.append(node("pre",full.state==="complete"?full.result:(full.error||full.state)+"\n"+full.events.map(e=>e.role+" — "+e.status).join("\n")));
                }catch(e){status.textContent=e.message;}
              };
              const remove=node("button",run.state==="running"?"Stop":"Delete");remove.type="button";
              remove.onclick=async()=>{
                if(!confirm(run.state==="running"?"Stop this shared run?":"Delete this saved run for every paired device?"))return;
                try{await call(run.state==="running"?"cancel":"delete",{id:run.id});await load()}catch(e){status.textContent=e.message;}
              };
              card.append(label,time,open,remove);body.append(card);
            }
            status.textContent=runs.length?runs.length+" saved runs":"No saved runs yet.";
          }catch(e){status.textContent=e.message;}finally{busy=false;}
        }
        refresh.onclick=load;signout.onclick=async()=>{try{await logout();dialog.close()}catch(e){status.textContent=e.message;}};
        await load();
      }catch(e){toast(e.message)}finally{trigger.disabled=false;}
    };
  }
  return {prepare,begin,controls,reviewSource};
}

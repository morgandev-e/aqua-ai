'use strict';
(() => {
 const el=id=>document.getElementById(id);
 const defaults={theme:get('aqua-dark',false)?'dark':'system',font:'default',motion:true,style:'adaptive',length:'adaptive',priorities:['accuracy','clarity'],instructions:'',memory:false,history:true,notifications:false,enabledModels:[],connections:{}};
 const prefs={...defaults,...get('aqua-settings',{})};
 if(!Array.isArray(prefs.enabledModels))prefs.enabledModels=[...defaults.enabledModels];
 if(!prefs.connections||typeof prefs.connections!=='object')prefs.connections={};
 if(!Array.isArray(prefs.priorities))prefs.priorities=[...defaults.priorities];
 const sections=[['Account','user','Profile and access'],['Appearance','monitor','Theme, size and motion'],['Personalization','sliders','How Aqua responds'],['Memory','spark','What Aqua remembers'],['Models','deep','Available AI engines'],['Usage','chart','Requests and limits'],['Privacy & data','shield','Your information'],['Notifications','bell','Task completion alerts'],['About Aqua','info','Version and details']];
 const overlay=el('settingsOverlay'),nav=el('settingsNav'),page=el('settingsPage'),windowEl=overlay.querySelector('.settings-window');
 let current='Settings',open=false,closeTimer,lastFocus,apiTimer;
 const icon=(id)=>'<svg aria-hidden="true"><use href="#'+id+'"/></svg>';
 const save=()=>{
  const saved=put('aqua-settings',prefs);
  if(saved||!prefs.history)sessionHistoryOff=!prefs.history;
  el('settingsStatus').textContent=saved?'Preferences saved on this device':'Could not save preferences. Check browser storage before reloading.';
 };
 const apply=()=>{
  setDark(prefs.theme==='dark'||(prefs.theme==='system'&&matchMedia('(prefers-color-scheme: dark)').matches));
  document.documentElement.dataset.font=prefs.font;document.body.classList.toggle('motion-off',!prefs.motion);
 };
 matchMedia('(prefers-color-scheme: dark)').addEventListener?.('change',()=>{if(prefs.theme==='system')apply()});
 function set(key,value){prefs[key]=value;save();apply()}
 function h(tag,cls,text){const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n}
 function textHeader(title,description){const block=h('div','page-intro');block.append(h('h3','',title),h('p','',description));page.append(block)}
 function appendCard(...children){const card=h('div','settings-card');card.append(...children);page.append(card);return card}
 function row(title,copy,control){const r=h('div','setting-row');const label=h('div','setting-copy');label.append(h('strong','',title));if(copy)label.append(h('small','',copy));r.append(label);if(control)r.append(control);return r}
 function toggle(key,label,off=false){const b=h('button','toggle-switch');b.type='button';b.setAttribute('role','switch');b.setAttribute('aria-label',label);b.setAttribute('aria-checked',String(!!prefs[key]));b.append(h('span'));b.disabled=off;b.onclick=()=>{set(key,!prefs[key]);b.setAttribute('aria-checked',String(!!prefs[key]))};return b}
 function segmented(key,options){const list=h('div','segments');for(const [value,label] of options){const b=h('button','segment',label);b.type='button';b.setAttribute('aria-pressed',String(prefs[key]===value));b.onclick=()=>{set(key,value);for(const c of list.children)c.setAttribute('aria-pressed',String(c===b))};list.append(b)}return list}
 function field(label,placeholder,value='',type='text',disabled=false){const wrap=h('label','settings-field');wrap.append(h('span','',label));const input=h('input');input.type=type;input.placeholder=placeholder;input.value=value;input.disabled=disabled;wrap.append(input);return [wrap,input]}
 function button(label,kind='secondary'){const b=h('button','settings-button '+kind,label);b.type='button';return b}
 function buildNav(){nav.replaceChildren();for(const [name,i,desc] of sections){const b=h('button','settings-nav-item');b.classList.toggle('selected',current===name||(current==='API connections'&&name==='Models'));b.innerHTML=icon(i);const copy=h('span','nav-copy');copy.append(h('strong','',name),h('small','',desc));b.append(copy);const arrow=h('span','nav-chevron');arrow.innerHTML=icon('chevron');b.append(arrow);b.onclick=()=>show(name);nav.append(b)}}
 function show(name){
  current=name;windowEl.classList.toggle('provider-settings-window',name==='Models'||name==='API connections');clearTimeout(apiTimer);windowEl.classList.toggle('mobile-detail',current!=='Settings');el('settingsTitle').textContent=innerWidth>680?'Settings':current;nav.inert=innerWidth<=680&&current!=='Settings';el('settingsBack').hidden=current==='Settings';buildNav();page.replaceChildren();page.scrollTop=0;
  if(name==='Settings'){textHeader('Make Aqua yours','Personalize your experience, manage your data and choose the engines behind Aqua.');appendCard(row('Your space','Select a section to get started.'));return}
  if(name==='Account'){textHeader('Account','Your profile and sign-in details.');const box=h('div','settings-empty');box.innerHTML=icon('user');box.append(h('strong','','Account setup coming later'),h('small','','There is no account connection in this preview.'));appendCard(box)}
  if(name==='Appearance'){
   textHeader('Appearance','Make Aqua feel comfortable on any screen.');
   const tiles=h('div','theme-tiles');for(const [value,label] of [['light','Light'],['dark','Dark'],['system','System']]){const tile=h('button','theme-tile');tile.setAttribute('aria-pressed',String(prefs.theme===value));tile.innerHTML='<div class="theme-preview '+value+'"><div class="preview-line"></div><div class="preview-bubble"></div><div class="preview-input"></div></div>';tile.append(h('span','',label));tile.onclick=()=>{set('theme',value);for(const b of tiles.children)b.setAttribute('aria-pressed',String(b===tile))};tiles.append(tile)}
   appendCard(h('strong','card-label','Color mode'),tiles);
   appendCard(row('Text size','Adjust the conversation text.',null),segmented('font',[['small','Small'],['default','Default'],['large','Large']]),row('Interface animations','Motion and transitions throughout Aqua.',toggle('motion','Interface animations')))
  }
  if(name==='Personalization'){
   textHeader('Personalization','Shape how Aqua responds. Its core identity stays consistent.');
   appendCard(row('Communication style','Set your preferred tone.'),segmented('style',[['adaptive','Adaptive'],['direct','Direct'],['professional','Professional']]),row('Response length','Choose how much detail you prefer.'),segmented('length',[['concise','Concise'],['adaptive','Adaptive'],['detailed','Detailed']]));
   const choices=h('div','priority-list');for(const [v,t] of [['accuracy','Accuracy'],['clarity','Clarity'],['creativity','Creativity'],['practicality','Practicality']]){const b=h('button','priority-chip',t);b.setAttribute('aria-pressed',String(prefs.priorities.includes(v)));b.onclick=()=>{set('priorities',prefs.priorities.includes(v)?prefs.priorities.filter(x=>x!==v):[...prefs.priorities,v]);b.setAttribute('aria-pressed',String(prefs.priorities.includes(v)))};choices.append(b)}
   const input=h('textarea','instructions');input.placeholder='Tell Aqua what matters to you, how to explain things, or how to collaborate.';input.value=prefs.instructions;input.setAttribute('aria-label','Custom instructions');input.addEventListener('input',()=>{prefs.instructions=input.value;save()});appendCard(row('What Aqua should prioritize','Choose the qualities that matter to you.'),choices,row('Custom instructions','Your preferences for future AI responses.'),input);page.append(h('p','settings-note','Preferences are saved locally. They will guide the AI once an engine is connected.'))
  }
  if(name==='Memory'){textHeader('Memory','Control what Aqua may remember across conversations.');appendCard(row('Saved memories','Allow future AI memory when available.',toggle('memory','Enable saved memories')));const empty=h('div','settings-empty');empty.innerHTML=icon('spark');empty.append(h('strong','','No saved memories'),h('small','','Memory processing is not connected yet.'));appendCard(h('strong','card-label','Manage memories'),empty)}
  if(document.documentElement.dataset.local&&['Models','API connections'].includes(name)){
   textHeader('Aqua Core','This launcher uses server-side credentials. Browser provider keys are ignored.');
   appendCard(row('Local tools','Calculations, file analysis and supported projects work without a model.'));
   appendCard(row('Optional inference','Start with --model for a local GGUF. Configure --provider and a server environment key for approved external text requests. See README.md.'));
   appendCard(row('Public research','Start with --web for Crossref. For broader search, configure a server-side Brave key and type public-web: followed by a topic. Each query requires approval.'));
   return;
  }
  if(name==='Models'){
   textHeader('Models','Three curated models per capability where available. OpenRouter is free-only; Gemini and GroqCloud require a free-tier account to avoid charges.');
   const total=AquaProviders.active().length,available=AquaProviders.available().length;
   const status=h('div','connection-state');const dot=h('span','connection-dot'+(total?' connected':''));const copy=h('div');copy.append(h('strong','',total?total+' models enabled':'No models enabled'),h('small','',available?available+' models available across your providers.':'Connect a provider to discover its models.'));status.append(dot,copy);appendCard(status);
   const tierCard=h('div','settings-card tier-overview');tierCard.append(h('strong','card-label','Intelligence modes'));
   for(const [tier,description,ico] of [['Surge','Fast everyday models','surge'],['Deep','Balanced reasoning and analysis','deep'],['Aqua','Most capable available models','aqua']]){
    const enabled=AquaProviders.active().filter(m=>m.tier===tier),r=h('div','tier-overview-row'),tile=h('span','tier-icon');tile.innerHTML=icon(ico);const copy=h('div','tier-overview-copy');copy.append(h('strong','',tier),h('small','',description+(enabled.length?' · '+enabled.length+' enabled':'')));r.append(tile,copy,h('span','tier-count',String(enabled.length)));tierCard.append(r)}
   page.append(tierCard);
   for(const p of [...AquaProviders.providers].sort((a,b)=>['openrouter','gemini','groq'].indexOf(a.id)-['openrouter','gemini','groq'].indexOf(b.id))){
    const info=AquaProviders.catalog(p.id),models=AquaProviders.key(p.id)&&info.verified?info.models.slice().sort((a,b)=>['Surge','Deep','Aqua'].indexOf(a.tier)-['Surge','Deep','Aqua'].indexOf(b.tier)):[],selected=new Set(AquaProviders.enabled());
    const head=h('div','provider-heading');const logo=h('span','provider-logo provider-'+p.id,p.mark);const label=h('div','provider-label');label.append(h('strong','',p.name),h('small','',models.length?models.filter(m=>selected.has(p.id+':'+m.id)).length+' of '+models.length+' enabled':AquaProviders.key(p.id)?'Key saved · test to load models':'Not connected'));head.append(logo,label);
    const all=button(models.length&&models.every(m=>selected.has(p.id+':'+m.id))?'Deselect all':'Select all');all.disabled=!models.length;head.append(all);const card=appendCard(head);card.classList.add('provider-model-card');
    if(models.length){
     const list=h('div','provider-model-list');for(const m of models){const label=h('label','provider-model-row');const detail=h('span','provider-model-copy');detail.append(h('strong','',m.name+(p.id==='openrouter'?' · Free':'')));if(m.id!==m.name)detail.append(h('small','',m.id));const tags=h('span','model-tags');tags.append(h('span','model-tier tier-'+m.tier.toLowerCase(),m.tier),h('span','model-cap','Chat'),h('span','model-cap','Files'));if(m.vision)tags.append(h('span','model-cap','Images / OCR'));detail.append(tags);const box=h('input','model-check');box.type='checkbox';box.checked=selected.has(p.id+':'+m.id);box.setAttribute('aria-label','Enable '+m.name);box.onchange=()=>{const ids=new Set(AquaProviders.enabled());box.checked?ids.add(p.id+':'+m.id):ids.delete(p.id+':'+m.id);AquaProviders.select([...ids]);const scroll=page.scrollTop;show('Models');page.scrollTop=scroll};label.append(detail,box);list.append(label)}card.append(list);
     all.onclick=()=>{const ids=new Set(AquaProviders.enabled()),allChecked=models.every(m=>ids.has(p.id+':'+m.id));for(const m of models)allChecked?ids.delete(p.id+':'+m.id):ids.add(p.id+':'+m.id);AquaProviders.select([...ids]);const scroll=page.scrollTop;show('Models');page.scrollTop=scroll};
    }else card.append(h('p','settings-note',AquaProviders.key(p.id)?'Open API connections to test the saved key and load compatible models.':'Add an API key in API connections below.'));
   }
   const api=button('API connections');api.innerHTML=icon('key')+'<span>API connections</span>'+icon('chevron');api.classList.add('api-link');api.onclick=()=>show('API connections');appendCard(api);
  }
  if(name==='API connections'){
   textHeader('API connections','Add your own provider API keys, verify connections and discover available models.');
   for(const p of AquaProviders.providers){
    const record=AquaProviders.catalog(p.id),saved=!!AquaProviders.key(p.id);
    const head=h('div','provider-heading');const logo=h('span','provider-logo provider-'+p.id,p.mark);const label=h('div','provider-label');label.append(h('strong','',p.name),h('small','',p.description));const badge=h('span','provider-status'+(record.verified&&saved?' verified':''),record.verified&&saved?'Connected':saved?'Key saved':'Not connected');head.append(logo,label,badge);
    const [wrap,input]=field(p.name+' API key',saved?'••••••••••••  Saved key':'Enter your API key','','password');input.autocomplete='off';input.spellcheck=false;input.setAttribute('aria-label',p.name+' API key');
    const fieldRow=h('div','api-field-row');const reveal=button('Show');reveal.onclick=()=>{input.type=input.type==='password'?'text':'password';reveal.textContent=input.type==='password'?'Show':'Hide'};fieldRow.append(wrap,reveal);
    const actions=h('div','api-actions');const keyLink=h('a','api-key-link','Get API key');keyLink.href=p.keyUrl;keyLink.target='_blank';keyLink.rel='noopener noreferrer';const test=button('Test');const saveBtn=button('Save','primary');const remove=button('Remove','danger');remove.hidden=!saved;actions.append(remove,test,saveBtn);
    const result=h('div','api-result'+(record.verified&&saved?' success':''),record.verified&&saved?'Verified · '+record.latency+' ms · '+record.models.length+' models found':saved?'Saved on this device. Test to verify.':'No key saved.');result.setAttribute('role','status');
    function busy(on){test.disabled=saveBtn.disabled=remove.disabled=input.disabled=on;reveal.disabled=on}
    async function verify(persist){
     const entered=input.value.trim(),secret=entered||AquaProviders.key(p.id);if(!secret){result.className='api-result error';result.textContent='Enter an API key first.';return}
     busy(true);result.className='api-result';result.textContent=persist?'Saving and testing…':'Testing connection…';let stored=false;
     try{if(persist){AquaProviders.saveKey(p.id,secret);stored=true;badge.className='provider-status';badge.textContent='Key saved';remove.hidden=false;input.value='';input.placeholder='••••••••••••  Saved key'}
      const r=await AquaProviders.test(p.id,secret);if(secret===AquaProviders.key(p.id)){AquaProviders.persistTest(p.id,r);badge.className='provider-status verified';badge.textContent='Connected'}
      result.className='api-result success';result.textContent='Verified · '+r.latency+' ms · '+r.models.length+' models found'+(secret!==AquaProviders.key(p.id)?' · Save to make available':'');el('settingsStatus').textContent='Connection verified';
     }catch(e){result.className='api-result error';result.textContent=(stored?'Key saved. ':'')+e.message;el('settingsStatus').textContent='Connection not verified'}finally{busy(false)}
    }
    test.onclick=()=>verify(false);saveBtn.onclick=()=>verify(true);remove.onclick=()=>{AquaProviders.remove(p.id);input.value='';show('API connections');el('settingsStatus').textContent='API key removed'};
    const footer=h('div','api-card-footer');footer.append(keyLink,result);const card=appendCard(head,fieldRow,actions,footer);card.classList.add('provider-api-card');
   }
   page.append(h('p','settings-note','Keys are saved only in this browser and sent directly to their respective provider. They are not included in Aqua data exports. Use restricted, low-spend keys for testing; remove them on shared devices. Tests verify authentication and discover models without generating a chat response.'));
   const back=button('Back to models');back.onclick=()=>show('Models');page.append(back)
  }
  if(name==='Usage'){
    textHeader('Usage','The usage ledger is not connected. Measurements will appear here when available.');
    const groups=[
      ['Activity',['Time range','Provider / model','Request count','Successful attempts','Failed attempts','Tokens']],
      ['Limits and cost',['Actual cost','Quota and limit type','Reset time and source','Budget caps (future)']],
      ['Performance',['Latency','Concurrency','Last updated']]
    ];
    for(const [title,fields] of groups){
      const card=appendCard(h('strong','card-label',title));
      for(const field of fields) card.append(row(field,'',h('span','usage-unknown','Unknown')));
    }
  }
  if(name==='Privacy & data'){
   textHeader('Privacy & data','Stay in control of the information saved on this device.');
   appendCard(row('Save new conversations','When off, new chats stay out of saved history.',toggle('history','Save new conversations')));
   const exportBtn=button('Export');exportBtn.onclick=()=>{const data=new Blob([JSON.stringify({conversations:chats.filter(c=>!c.temporary),preferences:{...prefs,connections:{}}},null,2)],{type:'application/json'});const a=document.createElement('a');const url=URL.createObjectURL(data);a.href=url;a.download='aqua-data.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};appendCard(row('Export local data','Download saved conversations and preferences.',exportBtn));
   const clear=button('Clear history','danger');const card=appendCard(row('Clear saved conversations','Remove all locally saved chats.',clear));clear.onclick=()=>{if(pending.size){el('settingsStatus').textContent='Wait for active responses before clearing history';return}if(card.querySelector('.delete-confirm'))return;const confirmBox=h('div','delete-confirm');confirmBox.append(h('p','','Permanently remove saved conversations on this device?'));const yes=button('Delete','danger'),no=button('Cancel');yes.onclick=()=>{if(pending.size){el('settingsStatus').textContent='Wait for active responses before clearing history';return}chats=chats.filter(c=>c.temporary);persistChats();AquaFiles.collect(chats);newChat();confirmBox.remove();el('settingsStatus').textContent='Saved conversations cleared'};no.onclick=()=>confirmBox.remove();const buttons=h('div','confirm-buttons');buttons.append(no,yes);confirmBox.append(buttons);card.append(confirmBox)}
   page.append(h('p','settings-note','This prototype stores chat history and preferences in your browser. Cloud storage and account-level controls are not connected.'))
  }
  if(name==='Notifications'){textHeader('Notifications','Choose which updates you want to receive when Aqua supports background tasks.');appendCard(row('Task completion alerts','Notify me when longer tasks finish.',toggle('notifications','Task completion alerts')));page.append(h('p','settings-note','This is a saved preference only. Notifications are not sent yet.'))}
  if(name==='About Aqua'){textHeader('About Aqua','An early look at a more capable conversational AI.');const b=h('div','about-aqua');const img=h('img');img.src='assets/brand/aqua-lockup-512.png';img.alt='Aqua';img.className='about-lockup';b.append(img,h('span','version-tag','Version 14 · PDF compatibility'));appendCard(b,row('Development stage','Interface and settings prototype'),row('AI connection',AquaProviders.active().length?'Models enabled':'Connect a provider in Models'))}
  page.classList.remove('page-enter');void page.offsetWidth;page.classList.add('page-enter');
 }
 function openSettings(){clearTimeout(closeTimer);lastFocus=document.activeElement;setSidebar(false);closeMenus();overlay.hidden=false;overlay.inert=false;el('app').inert=true;open=true;show(innerWidth<=680?'Settings':'Appearance');overlay.getBoundingClientRect();overlay.classList.add('shown');el('settingsClose').focus({preventScroll:true})}
 function closeSettings(){if(!open)return;open=false;overlay.classList.remove('shown');overlay.inert=true;el('app').inert=false;clearTimeout(closeTimer);closeTimer=setTimeout(()=>{if(!open)overlay.hidden=true},300);el('openSidebar').focus({preventScroll:true})}
 el('openSettings').onclick=openSettings;el('settingsClose').onclick=closeSettings;el('settingsBackdrop').onclick=closeSettings;el('settingsBack').onclick=()=>show(current==='API connections'?'Models':'Settings');
 document.addEventListener('keydown',e=>{if(!open)return;if(e.key==='Escape'){e.preventDefault();closeSettings()}else if(e.key==='Tab'){const list=[...overlay.querySelectorAll('button:not([disabled]),input:not([disabled]),textarea,select')].filter(n=>n.offsetParent!==null&&!n.closest('[hidden]'));if(!list.length)return;const first=list[0],last=list.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}});
 window.addEventListener('resize',()=>{if(open){nav.inert=innerWidth<=680&&current!=='Settings';if(innerWidth>680&&current==='Settings')show('Appearance');else el('settingsTitle').textContent=innerWidth>680?'Settings':current}});
 window.addEventListener('aqua-models-changed',()=>{if(open&&current==='Models'){const scroll=page.scrollTop;show('Models');page.scrollTop=scroll}});apply();buildNav();
})();

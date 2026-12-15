'use strict';
const $=id=>document.getElementById(id), prompt=$('prompt'), send=$('send'), modelBtn=$('modelBtn'), modelMenu=$('modelMenu'), attachBtn=$('attachBtn'), attachMenu=$('attachMenu'), sidebar=$('sidebar'), stream=$('stream');
let model='Surge', chats=[], active=null, files=[], searchRequested=false, editing=null,attachmentsLoading=false,attachmentEpoch=0;
const pending=new Map();
const reducedMotion=window.matchMedia('(prefers-reduced-motion: reduce)');
function get(k,f){try{return JSON.parse(localStorage.getItem(k))??f}catch{return f}}
function put(k,v){try{localStorage.setItem(k,JSON.stringify(v));return true}catch{return false}}
let sessionHistoryOff=false;
function temporaryChat(){
 if(sessionHistoryOff)return true;
 try{
  const prefs=JSON.parse(localStorage.getItem('aqua-settings')||'{}');
  return !prefs || typeof prefs!=='object'||Array.isArray(prefs)||('history' in prefs && prefs.history!==true);
 }catch{return true}
}
const menuTimers=new WeakMap();
function setMenu(button,menu,open){
  clearTimeout(menuTimers.get(menu));
  button.setAttribute('aria-expanded',String(open));
  if(open){
    menu.hidden=false;menu.inert=false;menu.scrollTop=0;
    // Establish the closed visual state before transitioning into the open state.
    menu.getBoundingClientRect();
    menu.classList.add('is-open');
  }else{
    menu.classList.remove('is-open');menu.inert=true;
    menuTimers.set(menu,setTimeout(()=>{if(button.getAttribute('aria-expanded')==='false')menu.hidden=true},220));
  }
}
function closeMenus(except){for(const [button,menu] of [[modelBtn,modelMenu],[attachBtn,attachMenu]])if(menu!==except&&button.getAttribute('aria-expanded')==='true')setMenu(button,menu,false)}
function toggleMenu(button,menu){
  const opening=button.getAttribute('aria-expanded')!=='true';
  closeMenus(menu);setMenu(button,menu,opening);
  if(opening)requestAnimationFrame(()=>{if(button.getAttribute('aria-expanded')==='true')menu.querySelector('button')?.focus({preventScroll:true})});
}
modelBtn.addEventListener('click',()=>toggleMenu(modelBtn,modelMenu));
attachBtn.addEventListener('click',()=>toggleMenu(attachBtn,attachMenu));
function setModel(name){
 const modes=['Surge','Deep','Aqua'];
 const previous=AquaProviders.available().find(m=>m.value===name);
 model=modes.includes(name)?name:previous?.tier||'Surge';
 $('modelName').textContent=model;$('modelIcon').setAttribute('href','#'+model.toLowerCase());modelBtn.dataset.mode=model;
 document.querySelectorAll('.model-option').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.model===model)));put('aqua-model',model)
}
function refreshModelMenu(){
 for(const b of modelMenu.querySelectorAll('.model-option')){
  const count=AquaProviders.modeModels(b.dataset.model).length;
  b.querySelector('.mode-count').textContent=count?count+' enabled '+(count===1?'engine':'engines'):'No engines enabled';
 }
 setModel(model)
}
document.querySelectorAll('.model-option').forEach(b=>b.addEventListener('click',()=>{setModel(b.dataset.model);closeMenus();modelBtn.focus()}));
window.addEventListener('aqua-models-changed',refreshModelMenu);
document.addEventListener('pointerdown',e=>{if(!e.target.closest('.popover-anchor'))closeMenus()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){closeMenus();if(!actionOpen&&!contextOpen)setSidebar(false)}});
modelMenu.addEventListener('keydown',e=>{if(!['ArrowDown','ArrowUp'].includes(e.key))return;e.preventDefault();const opts=[...modelMenu.querySelectorAll('button')],i=opts.indexOf(document.activeElement);opts[(i+(e.key==='ArrowDown'?1:-1)+opts.length)%opts.length].focus()});
function updateInput(){prompt.style.height='auto';prompt.style.height=Math.min(prompt.scrollHeight,160)+'px';send.disabled=attachmentsLoading||pending.has(active)||(!prompt.value.trim()&&!files.length)}
prompt.addEventListener('input',updateInput);
document.querySelectorAll('[data-prompt]').forEach(b=>b.addEventListener('click',()=>{prompt.value=b.dataset.prompt;updateInput();prompt.focus()}));
function setSearch(value){
 searchRequested=value;
 for(const id of ['searchBtn','chatSearch'])$(id).setAttribute('aria-pressed',String(value));
}
for(const id of ['searchBtn','chatSearch'])$(id).addEventListener('click',()=>setSearch(!searchRequested));
$('chooseFile').addEventListener('click',()=>{closeMenus();$('fileInput').click()});
$('fileInput').addEventListener('change',async e=>{
 const incoming=Array.from(e.target.files);e.target.value='';if(!incoming.length)return;
 if(attachmentsLoading)return;const epoch=attachmentEpoch;attachmentsLoading=true;updateInput();let added=0;
 try{for(const f of incoming.slice(0,Math.max(0,AquaFiles.MAX-files.length))){try{const item=await AquaFiles.add(f);if(epoch!==attachmentEpoch)return;files.push(item);added++;renderFiles()}catch(error){toast(error.message)}}if(incoming.length>added&&files.length>=AquaFiles.MAX)toast('You can attach up to '+AquaFiles.MAX+' files per message.')}
 finally{attachmentsLoading=false;updateInput()}
});
function attachmentTile(f,remove){
 const name=AquaFiles.name(f),isImage=AquaFiles.isImage(f)&&f.thumbnail;
 const item=document.createElement('div');item.className='attachment-tile '+(isImage?'attachment-photo':'attachment-document');item.title=name;
 if(isImage){const img=document.createElement('img');img.src=f.thumbnail;img.alt=name;item.append(img)}
 else{const icon=document.createElement('span');icon.className='attachment-doc-icon';icon.innerHTML='<svg aria-hidden="true"><use href="#file"/></svg>';const detail=document.createElement('span');detail.className='attachment-doc-detail';const n=document.createElement('strong');n.textContent=name;const meta=document.createElement('small');let ext=name.includes('.')?name.split('.').pop().toUpperCase():'FILE';meta.textContent=ext+(f?.size?' · '+AquaFiles.sizeLabel(f.size):'');detail.append(n,meta);item.append(icon,detail)}
 if(remove){const btn=document.createElement('button');btn.type='button';btn.className='attachment-remove';btn.setAttribute('aria-label','Remove '+name);btn.innerHTML='<svg><use href="#close"/></svg>';btn.onclick=remove;item.append(btn)}
 return item
}
function renderFiles(){const el=$('attachments');el.replaceChildren();el.hidden=!files.length;files.forEach((f,i)=>el.append(attachmentTile(f,()=>{files.splice(i,1);renderFiles()})));updateInput()}
let scrimTimer;
function setSidebar(open){
 clearTimeout(scrimTimer);const scrim=$('scrim');
 sidebar.classList.toggle('open',open);sidebar.inert=!open;$('openSidebar').setAttribute('aria-expanded',String(open));
 if(open){scrim.hidden=false;scrim.getBoundingClientRect();scrim.classList.add('is-open')}
 else{scrim.classList.remove('is-open');scrimTimer=setTimeout(()=>{if(!sidebar.classList.contains('open'))scrim.hidden=true},260)}
}
$('openSidebar').onclick=()=>setSidebar(!sidebar.classList.contains('open'));$('closeSidebar').onclick=()=>setSidebar(false);$('scrim').onclick=()=>setSidebar(false);
function setDark(d){document.body.classList.toggle('dark',d);document.querySelector('meta[name=theme-color]').content=d?'#1a1a1b':'#ffffff';put('aqua-dark',d)}
function persistChats(){put('aqua-chats',chats.filter(c=>!c.temporary))}
function renderHistory(){
 const el=$('history'),query=$('historySearch').value.trim().toLowerCase();el.replaceChildren();
 const matches=chats.filter(c=>!c.temporary&&(!query||c.title.toLowerCase().includes(query)||c.messages.some(m=>String(m.text||'').toLowerCase().includes(query))));
 if(!matches.length){const empty=document.createElement('div');empty.className='history-empty';empty.innerHTML='<svg><use href="#compose"/></svg><strong></strong><small></small>';empty.querySelector('strong').textContent=query?'No matching conversations':'A fresh start';empty.querySelector('small').textContent=query?'Try another search.':'Your conversations will appear here.';el.append(empty);return}
 const pinned=matches.filter(c=>c.pinned),unpinned=matches.filter(c=>!c.pinned);
 const groups=[['Pinned',pinned],['Today',unpinned.filter(c=>new Date(Number(c.id)).toDateString()===new Date().toDateString())],['Earlier',unpinned.filter(c=>new Date(Number(c.id)).toDateString()!==new Date().toDateString())]];
 for(const [label,items] of groups){if(!items.length)continue;const head=document.createElement('div');head.className='history-group';head.textContent=label;el.append(head);
  for(const c of items){
   const row=document.createElement('div');row.className='history-row'+(c.id===active?' active':'');
   const b=document.createElement('button');b.className='history-item';b.textContent=c.title;b.setAttribute('aria-haspopup','menu');
   b.onclick=()=>{resetEdit();active=c.id;prompt.value='';files=[];attachmentEpoch++;setSearch(false);renderFiles();renderChat();renderHistory();if(innerWidth<681)setSidebar(false)};
   bindContext(b,()=>historyActions(c), 'Conversation actions');
   row.append(b);el.append(row)
  }
 }
}
$('historySearch').addEventListener('input',renderHistory);
function scrollToEnd(){requestAnimationFrame(()=>{stream.scrollTop=stream.scrollHeight})}
function nearEnd(){return stream.scrollHeight-stream.scrollTop-stream.clientHeight<100}
let activityId=0;
function elapsedLabel(ms){
 const seconds=Math.max(0,Math.round(ms/1000));
 return seconds<1?'Worked for <1s':seconds<60?'Worked for '+seconds+'s':'Worked for '+Math.floor(seconds/60)+'m '+seconds%60+'s';
}
function activityElement(m,codeBlocks=[]){
 const events=Array.isArray(m.activity)?m.activity:[],hasDetails=events.length||codeBlocks.length;
 if(!Number.isFinite(m.elapsedMs)&&!hasDetails)return null;
 const wrap=document.createElement('div');wrap.className='response-activity';
 const label=Number.isFinite(m.elapsedMs)?elapsedLabel(m.elapsedMs):'Response details';
 if(!hasDetails){const text=document.createElement('div');text.className='activity-time';text.textContent=label;wrap.append(text);return wrap}
 const id='activity-panel-'+(++activityId),button=document.createElement('button');
 button.type='button';button.className='activity-toggle';button.setAttribute('aria-expanded','false');button.setAttribute('aria-controls',id);
 const time=document.createElement('span');time.textContent=label;
 button.append(time);button.insertAdjacentHTML('beforeend','<svg aria-hidden="true"><use href="#chevron"/></svg>');
 const panel=document.createElement('div');panel.id=id;panel.className='activity-panel';panel.inert=true;
 const inner=document.createElement('div');inner.className='activity-inner';
 const card=document.createElement('div');card.className='activity-card';
 if(events.length){
  const heading=document.createElement('div');heading.className='activity-heading';heading.textContent='Activity';card.append(heading);
  for(const item of events){
   if(!item||typeof item!=='object')continue;
   const event=document.createElement('div');event.className='activity-event';
   const icon=item.kind==='web'?'globe':item.kind==='attachment'?'file':'check';
   event.innerHTML='<svg aria-hidden="true"><use href="#'+icon+'"/></svg>';
   const content=document.createElement('div');const title=document.createElement('strong');title.textContent=item.title||'Activity';const detail=document.createElement('small');detail.textContent=item.detail||'';
   content.append(title,detail);
   if(item.url){try{const url=new URL(item.url);if(['http:','https:'].includes(url.protocol)){const link=document.createElement('a');link.href=url.href;link.rel='noopener noreferrer';link.target='_blank';link.textContent=url.hostname;content.append(link)}}catch{}}
   event.append(content);card.append(event);
  }
 }
 if(codeBlocks.length){
  card.classList.add('activity-with-code');
  const section=document.createElement('section');section.className='activity-code markdown-body';
  const heading=document.createElement('div');heading.className='activity-heading';heading.textContent='Code & technical details';section.append(heading);
  for(const block of codeBlocks)section.append(block);
  card.append(section);
 }
 inner.append(card);panel.append(inner);wrap.append(button,panel);
 button.onclick=()=>{const open=button.getAttribute('aria-expanded')!=='true';button.setAttribute('aria-expanded',String(open));panel.inert=!open;panel.classList.toggle('expanded',open)};
 return wrap;
}
function messageElement(m,animate=false,index=-1){
 const el=document.createElement('div');
 const assistant=m.role==='assistant';
 el.className='message '+(assistant?'assistant-message':'user-message')+(animate?' message-enter':'');
 el.setAttribute('aria-label',assistant?'Aqua response':'Your message');
 const content=document.createElement('div');content.className='message-text';
 const codeBlocks=[];
 if(m.text){
  if(assistant&&m.literal){
   content.classList.add('core-literal');content.dataset.kind=m.coreKind;content.textContent=m.text;
  }else if(assistant&&!m.error){
   AquaMarkdown.render(content,m.text);
   for(const block of content.querySelectorAll('.md-code-block')){
    codeBlocks.push(block);block.remove();
   }
   // Preserve the actual answer, with a discreet cue if the entire response was code.
   if(codeBlocks.length&&!content.textContent.trim()&&!content.querySelector('hr,table')){const note=document.createElement('p');note.className='code-only-note';note.textContent='Your code is ready in the response details above.';content.append(note)}
  }else content.textContent=m.text;
 }
 if(assistant){const meta=activityElement(m,codeBlocks);if(meta)el.append(meta)}
 if(m.files?.length){const stack=document.createElement('div');stack.className='message-attachments';for(const f of m.files)stack.append(attachmentTile(f));el.append(stack)}
 if(m.text)el.append(content);
 if(assistant&&m.answeredBy&&m.answeredBy.text){const note=document.createElement('div');note.className='answered-by';note.textContent=String(m.answeredBy.text);el.append(note)}
 if(assistant)window.aquaCoreChat?.controls(m,el,index);
 if(index>=0){el.tabIndex=0;el.setAttribute('aria-haspopup','menu');const chatId=active;bindContext(el,()=>messageActions(chatId,index,m),assistant?'Response actions':'Message actions')}
 return el;
}
function replyElement(state){
 const row=document.createElement('div');row.id='liveReply';row.className='assistant-message live-reply message-enter';
 if(state.phase==='thinking'){
  row.setAttribute('role','status');row.classList.add('thinking');row.textContent=state.status|| (state.activity.length?'Preparing search…':'Thinking…');
  if(state.cancel){
   const stop=document.createElement('button');stop.textContent='Stop';stop.className='core-stop';stop.onclick=state.cancel;row.append(stop);
  }
 }else{
  row.setAttribute('aria-label','Aqua response');const meta=activityElement({elapsedMs:state.elapsedMs,activity:state.activity});if(meta)row.append(meta);const content=document.createElement('div');content.className='message-text';content.textContent=state.text;row.append(content);
 }
 return row;
}
function renderChat(animateLast=false){
 const c=chats.find(c=>c.id===active),has=!!c?.messages.length, messages=$('messages');
 const welcome=$('welcome'),shortcuts=$('shortcuts');
 if(has&&!welcome.hidden&&animateLast&&!reducedMotion.matches){
  welcome.classList.add('welcome-leave');setTimeout(()=>{if(chats.find(c=>c.id===active)?.messages.length)welcome.hidden=true;welcome.classList.remove('welcome-leave')},200);
 }else{welcome.hidden=has;welcome.classList.remove('welcome-leave')}
 messages.hidden=!has;shortcuts.classList.toggle('shortcuts-closed',has);shortcuts.inert=has;$('chatSearch').hidden=!has;messages.replaceChildren();
 if(has){c.messages.forEach((m,i)=>messages.append(messageElement(m,animateLast&&i===c.messages.length-1,i)));const state=pending.get(c.id);if(state)messages.append(replyElement(state))}
 updateInput();scrollToEnd();
}
function newChat(){resetEdit();closeContext();active=null;prompt.value='';files=[];attachmentEpoch++;renderFiles();setSearch(false);renderChat();renderHistory();closeMenus();if(innerWidth<681)setSidebar(false)}
for(const id of ['newChat','sideNew','topNew'])$(id).onclick=newChat;
function demoReply(message,attachments,search){
 if(search)return 'Web search isn’t connected yet. You can preview the activity panel above; it shows what was requested, not live search results.';
 const input=message.toLowerCase().trim();
 if(attachments.length)return "I can see that you’ve added an attachment. File analysis isn’t connected in this preview yet.";
 if(/^(hi|hello|hey|hiya|good (morning|afternoon|evening))[!.?\s]*$/.test(input))return "Hello! How can I help you today?";
 if(/^(how are you|how are you doing|how's it going)[!.?\s]*$/.test(input))return "I’m ready to help. What would you like to explore today?";
 if(/^(thank(s| you)( so much)?|thx)[!.?\s]*$/.test(input))return "You’re welcome!";
 if(/^(who are you|what are you|what is aqua)[!.?\s]*$/.test(input))return "I’m Aqua, an AI chat interface in development. Right now, you’re trying a small conversation demo.";
 if(/^(bye|goodbye|see you)[!.?\s]*$/.test(input))return "Goodbye! Take care.";
 return "This is a preview of Aqua’s chat experience. The AI models aren’t connected yet, but you can try sending a simple greeting.";
}
function beginConnectedReply(chat,mode,attachments,search){
 const id=chat.id,started=performance.now(),state={phase:'thinking',text:'',activity:[],elapsedMs:0,status:attachments.length?'Analyzing attachments…':'Thinking…'};pending.set(id,state);
 return async()=>{
  let full,error=false,engine=null;
  try{
   if(search)throw Error('Web search is not connected yet. Turn off Search to use the AI model.');
   if(!AquaProviders.active().length)throw Error('No enabled live model yet. Go to Settings → Models, test your key, then enable a model.');
   const prepared=await AquaFiles.prepareHistory(chat.messages);
   if(attachments.length)state.activity.push({kind:'attachment',title:'Prepared attachments',detail:attachments.length+' attachment'+(attachments.length===1?'':'s')+' processed for the request.'});
   const needs={vision:prepared.some(x=>x.images.length),files:prepared.some(x=>x.files),nativePDF:prepared.some(x=>x.nativeOnly)};
   const candidates=AquaProviders.modeModels(mode,needs);
   if(!candidates.length){if(needs.nativePDF)throw Error('This PDF could not be read locally. Enable a native PDF-capable Gemini model for this mode, or try another mode.');if(needs.vision)throw Error('No image-capable model is enabled in '+mode+'. Try Deep or Aqua, or enable a compatible model in Settings → Models.');throw Error('No model is enabled in '+mode+'. Enable one in Settings → Models or choose another mode.')}
   for(let i=0;i<candidates.length;i++){
    engine=candidates[i];state.status=i?'Trying another available engine…':'Thinking…';
    if(active===id){const live=$('liveReply');if(live)live.textContent=state.status}
    try{full=await AquaProviders.chat(engine,prepared,mode,chat.temporary?undefined:LabSource.observe);state.activity.push({kind:'response',title:'Response generated',detail:mode+' mode'});break}
    catch(e){if(!e.retryable||i===candidates.length-1)throw e;state.activity.push({kind:'response',title:'Tried another engine',detail:'The previous engine was unavailable for this request.'})}
   }
  }catch(e){full='Could not complete this request. '+(e instanceof TypeError?'Aqua encountered a browser compatibility problem. Try again after refreshing the app.':e.message||'An unexpected error occurred. Please try again.');error=true}
  state.phase='reply';state.elapsedMs=performance.now()-started;state.text=full;
  chat.messages.push({role:'assistant',text:full,elapsedMs:state.elapsedMs,activity:state.activity,engine:engine?.name,error});pending.delete(id);persistChats();
  if(active===id){const row=$('liveReply');if(row)row.replaceWith(messageElement(chat.messages.at(-1),true,chat.messages.length-1));else renderChat();updateInput();scrollToEnd()}
 }
}
function beginReply(chat,message,attachments,search){
 if(attachments.length||AquaProviders.providers.some(p=>AquaProviders.key(p.id)))return beginConnectedReply(chat,model,attachments,search);
 const id=chat.id,full=demoReply(message,attachments,search),started=performance.now();
 const activity=search?[{kind:'web',title:'Web search requested',detail:'Preview only · no websites were contacted'}]:[];
 const state={phase:'thinking',text:'',activity,elapsedMs:0};pending.set(id,state);
 return ()=>{
  setTimeout(()=>{
   state.phase='reply';state.elapsedMs=performance.now()-started;
   if(active===id){const old=$('liveReply');if(old){const replacement=replyElement(state);old.replaceWith(replacement)}}
   const chunks=full.match(/\S+\s*|\s+/g)||[];let index=0;
   const tick=()=>{
    const pinned=active===id&&nearEnd();
    if(reducedMotion.matches){state.text=full;index=chunks.length;}else{state.text+=chunks[index++]||''}
    if(active===id){const row=$('liveReply');if(row){const content=row.querySelector('.message-text');if(content)content.textContent=state.text;}if(pinned)scrollToEnd()}
    if(index<chunks.length){setTimeout(tick,45);return}
    chat.messages.push({role:'assistant',text:full,elapsedMs:performance.now()-started,activity});pending.delete(id);persistChats();
    if(active===id){
     const row=$('liveReply');if(row){const oldToggle=row.querySelector('.activity-toggle'),expanded=oldToggle?.getAttribute('aria-expanded')==='true';const final=messageElement(chat.messages.at(-1),false,chat.messages.length-1);row.replaceWith(final);if(expanded)final.querySelector('.activity-toggle')?.click();if(pinned)scrollToEnd()}
     updateInput();
    }
   };tick();
  },search?1050:850);
 };
}
let routing=false;
async function sendMessage(){
 if(routing)return;
 const text=prompt.value.trim();if(attachmentsLoading||pending.has(active)||(!text&&!files.length))return;
 if(/^\/local(?:\s|$)/i.test(text)){
  if(window.aquaLocalCommand)window.aquaLocalCommand(text,files);
  else toast('Local runtime unavailable');
  return;
 }
 let chat=chats.find(c=>c.id===active);
 let job;
 if(document.documentElement.dataset.local){
  const context=[active,model,attachmentEpoch,searchRequested,editing];
  routing=true;
  try{
   if(!window.aquaCoreChat)throw Error('Core unavailable. Reload Aqua.');
   job=await window.aquaCoreChat.prepare(text,[...files],searchRequested,model,chat?.temporary??temporaryChat());
   if(!job||text!==prompt.value.trim()||[active,model,attachmentEpoch,searchRequested,editing].some((v,i)=>context[i]!==v))return;
  }catch(e){toast(e.message);return}
  finally{routing=false}
 }
 if(!chat){active=String(Date.now());chat={id:active,title:text.slice(0,45)||(files[0]&&AquaFiles.name(files[0]))||'New chat',messages:[],temporary:temporaryChat()};chats.unshift(chat)}
 const attachments=[...files];
 if(editing&&editing.chatId===chat.id){
  const index=editing.index;
  if(index===0&&!chat.renamed)chat.title=text.slice(0,45)||(files[0]&&AquaFiles.name(files[0]))||'New chat';
  chat.messages=chat.messages.slice(0,index);resetEdit();
 }
 chat.messages.push({role:'user',text,files:attachments});if(!chat.temporary)AquaFiles.persist(attachments);persistChats();
 const run=job?window.aquaCoreChat.begin(chat,job):beginReply(chat,text,attachments,searchRequested);setSearch(false);
 prompt.value='';files=[];attachmentEpoch++;renderFiles();renderChat(true);renderHistory();closeMenus();run();
}
send.addEventListener('click',sendMessage);prompt.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&innerWidth>680){e.preventDefault();sendMessage()}});
// Native-feeling context actions, without browser text selection.
const contextMenu=$('contextMenu'),actionOverlay=$('actionOverlay');
let contextOpen=false,contextTimer,contextTarget=null,actionOpen=false,actionTimer,actionHandler=null,actionFocus=null,toastTimer;
function toast(message){
 const el=$('toast');clearTimeout(toastTimer);el.hidden=false;el.textContent=message;el.getBoundingClientRect();el.classList.add('shown');
 toastTimer=setTimeout(()=>{el.classList.remove('shown');setTimeout(()=>{if(!el.classList.contains('shown'))el.hidden=true},200)},2100)
}
function closeContext(restore=false){
 if(!contextOpen)return;contextOpen=false;contextMenu.classList.remove('shown');contextMenu.inert=true;contextTarget?.classList.remove('context-active');
 if(restore&&contextTarget?.isConnected)contextTarget.focus({preventScroll:true});
 contextTarget=null;clearTimeout(contextTimer);contextTimer=setTimeout(()=>{if(!contextOpen)contextMenu.hidden=true},190)
}
function showContext(target,actions,label,x,y,keyboard=false){
 closeContext();clearTimeout(contextTimer);closeMenus();contextTarget=target;contextOpen=true;target.classList.add('context-active');
 contextMenu.replaceChildren();contextMenu.setAttribute('aria-label',label);
 for(const a of actions){const b=document.createElement('button');b.type='button';b.setAttribute('role','menuitem');b.className='context-option'+(a.danger?' danger':'');b.innerHTML='<svg aria-hidden="true"><use href="#'+a.icon+'"/></svg>';const text=document.createElement('span');text.textContent=a.label;b.append(text);b.disabled=!!a.disabled;b.onclick=()=>{closeContext();a.run()};contextMenu.append(b)}
 contextMenu.hidden=false;contextMenu.inert=false;contextMenu.classList.remove('shown');
 const r=target.getBoundingClientRect(),w=contextMenu.offsetWidth,h=contextMenu.offsetHeight,margin=12,view=window.visualViewport;
 const left=view?.offsetLeft||0,top=view?.offsetTop||0,vw=view?.width||innerWidth,vh=view?.height||innerHeight;
 const px=x??r.left+12,py=y??r.bottom;
 const posX=Math.max(left+margin,Math.min(px,left+vw-w-margin));
 const posY=py+h+12<=top+vh?py+8:Math.max(top+margin,py-h-8);
 contextMenu.style.left=posX+'px';contextMenu.style.top=Math.min(posY,top+vh-h-margin)+'px';contextMenu.style.transformOrigin=posY<py?'bottom left':'top left';
 contextMenu.getBoundingClientRect();contextMenu.classList.add('shown');
 if(keyboard)contextMenu.querySelector('button:not(:disabled)')?.focus({preventScroll:true});
}
function bindContext(target,actions,label){
 let timer,origin=null,suppressUntil=0,held=false;
 const stop=()=>{clearTimeout(timer);origin=null};
 const open=(x,y,k=false)=>{stop();suppressUntil=performance.now()+850;showContext(target,actions(),label,x,y,k)};
 target.addEventListener('pointerdown',e=>{
  if(e.button!==0||!e.isPrimary||(e.target!==target&&e.target.closest('button,input,textarea,a')))return;
  stop();held=false;origin={x:e.clientX,y:e.clientY,id:e.pointerId};
  timer=setTimeout(()=>{if(origin&&target.isConnected){held=true;open(origin.x,origin.y)}},500)
 });
 target.addEventListener('pointermove',e=>{if(origin&&Math.hypot(e.clientX-origin.x,e.clientY-origin.y)>10)stop()});
 target.addEventListener('pointerup',()=>{if(held){suppressUntil=performance.now()+500;held=false}stop()});
 for(const type of ['pointercancel','pointerleave','lostpointercapture'])target.addEventListener(type,()=>{stop();if(held){suppressUntil=performance.now()+500;held=false}});
 target.addEventListener('contextmenu',e=>{
  if(e.target!==target&&e.target.closest('button,input,textarea,a'))return;
  e.preventDefault();if(contextOpen&&contextTarget===target)return;open(e.clientX,e.clientY)
 });
 target.addEventListener('click',e=>{if(performance.now()<suppressUntil){e.preventDefault();e.stopImmediatePropagation();suppressUntil=0}},true);
 target.addEventListener('keydown',e=>{if(e.key==='ContextMenu'||(e.shiftKey&&e.key==='F10')){e.preventDefault();e.stopPropagation();open(undefined,undefined,true)}});
}
document.addEventListener('pointerdown',e=>{if(contextOpen&&!contextMenu.contains(e.target))closeContext()},true);
document.addEventListener('keydown',e=>{
 if(!$('lab').hidden)return;
 if(e.key==='Escape'&&contextOpen){e.preventDefault();e.stopImmediatePropagation();closeContext(true)}
 else if(e.key==='Escape'&&actionOpen){e.preventDefault();e.stopImmediatePropagation();closeAction()}
 else if(e.key==='Escape'&&editing){e.preventDefault();e.stopImmediatePropagation();cancelEdit()}
 else if(contextOpen&&['ArrowUp','ArrowDown'].includes(e.key)){e.preventDefault();const items=[...contextMenu.querySelectorAll('button:not(:disabled)')],i=items.indexOf(document.activeElement);items[(i+(e.key==='ArrowDown'?1:-1)+items.length)%items.length]?.focus()}
 else if(actionOpen&&e.key==='Tab'){const items=[...$('actionForm').querySelectorAll('button,input')].filter(n=>!n.hidden),first=items[0],last=items.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first.focus()}}
},true);
for(const el of [stream,$('history')])el.addEventListener('scroll',()=>{if(contextOpen)closeContext()},{passive:true});
window.addEventListener('resize',()=>closeContext());

function openAction({title,description,value,confirm,danger=false,run}){
 clearTimeout(actionTimer);actionFocus=document.activeElement;actionHandler=run;actionOpen=true;
 $('actionTitle').textContent=title;$('actionDescription').textContent=description;
 const input=$('actionInput');input.hidden=value===undefined;input.required=value!==undefined;input.value=value??'';
 const button=$('actionConfirm');button.textContent=confirm;button.classList.toggle('danger',danger);button.disabled=false;
 actionOverlay.hidden=false;actionOverlay.inert=false;$('app').inert=true;actionOverlay.getBoundingClientRect();actionOverlay.classList.add('shown');
 if(input.hidden)$('actionCancel').focus({preventScroll:true});else{input.focus({preventScroll:true});input.select()}
}
function closeAction(){
 if(!actionOpen)return;actionOpen=false;actionHandler=null;actionOverlay.classList.remove('shown');actionOverlay.inert=true;$('app').inert=false;
 if(actionFocus?.isConnected)actionFocus.focus({preventScroll:true});
 clearTimeout(actionTimer);actionTimer=setTimeout(()=>{if(!actionOpen)actionOverlay.hidden=true},240)
}
$('actionCancel').onclick=closeAction;actionOverlay.querySelector('.action-backdrop').onclick=closeAction;
$('actionInput').oninput=()=>{$('actionConfirm').disabled=!$('actionInput').value.trim()};
$('actionForm').onsubmit=e=>{e.preventDefault();if(!actionHandler)return;const value=$('actionInput').value.trim();if(!$('actionInput').hidden&&!value)return;const run=actionHandler;closeAction();run(value)};
function historyActions(c){
 return [
 {label:'Rename',icon:'pen',run:()=>openAction({title:'Rename conversation',description:'Choose a new name for this chat.',value:c.title,confirm:'Save',run:value=>{c.title=value;c.renamed=true;persistChats();renderHistory();toast('Conversation renamed')}})},
 {label:c.pinned?'Unpin':'Pin',icon:c.pinned?'unpin':'pin',run:()=>{c.pinned=!c.pinned;persistChats();renderHistory();toast(c.pinned?'Conversation pinned':'Conversation unpinned')}},
 {label:'Delete',icon:'trash',danger:true,run:()=>{if(pending.has(c.id)){toast('Wait for the response to finish.');return}openAction({title:'Delete conversation?',description:'“'+c.title+'” will be removed from your history on this device.',confirm:'Delete',danger:true,run:()=>{if(pending.has(c.id)){toast('Wait for the response to finish.');return}chats=chats.filter(item=>item.id!==c.id);persistChats();AquaFiles.collect(chats,files);if(active===c.id){resetEdit();active=null;prompt.value='';files=[];attachmentEpoch++;setSearch(false);renderFiles();renderChat()}renderHistory();toast('Conversation deleted')}})}}
 ];
}
async function copyMessage(text){
 try{if(navigator.clipboard?.writeText)await navigator.clipboard.writeText(text);else throw Error('fallback')}
 catch{const node=document.createElement('textarea');node.value=text;node.style.cssText='position:fixed;left:-9999px;top:0;font-size:16px';document.body.append(node);node.select();let ok=false;try{ok=document.execCommand('copy')}catch{}node.remove();if(!ok){toast('Copy unavailable on this device');return false}}
 toast('Copied to clipboard');return true
}
function messageActions(chatId,index,m){
 const actions=[];
 if(m.role==='user'||!m.role)actions.push({label:'Edit',icon:'pen',disabled:pending.has(chatId),run:()=>startEdit(chatId,index,m)});
 actions.push({label:'Copy',icon:'copy',run:()=>copyMessage(m.text)});return actions
}
function resetEdit(){editing=null;$('editingBar').hidden=true;send.setAttribute('aria-label','Send message')}
function cancelEdit(){if(!editing)return;const draft=editing.draft;resetEdit();prompt.value=draft.text;files=draft.files;setSearch(draft.search);renderFiles();prompt.focus({preventScroll:true})}
function startEdit(chatId,index,m){
 if(active!==chatId||pending.has(chatId))return;
 const draft=editing?.draft||{text:prompt.value,files:[...files],search:searchRequested};
 editing={chatId,index,draft};$('editingBar').hidden=false;send.setAttribute('aria-label','Send edited message');prompt.value=m.text;files=[...(m.files||[])];setSearch(false);renderFiles();prompt.focus({preventScroll:true});prompt.setSelectionRange(prompt.value.length,prompt.value.length)
}
$('cancelEdit').onclick=cancelEdit;
chats=get('aqua-chats',[]);if(!Array.isArray(chats))chats=[];model=get('aqua-model','Surge');refreshModelMenu();if(!location.hash.startsWith('#lab'))AquaProviders.migrateFree();setDark(get('aqua-dark',false));renderHistory();renderChat();updateInput();

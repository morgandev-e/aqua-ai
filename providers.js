'use strict';
/* Direct bring-your-own-key integration for the private Aqua prototype.
   Keys stay in this browser and are never included in exported preferences. */
const AquaProviders=(()=>{
 const providers=[
  {id:'groq',name:'GroqCloud',mark:'G',description:'High-speed AI inference',url:'https://api.groq.com/openai/v1',keyUrl:'https://console.groq.com/keys'},
  {id:'gemini',name:'Google Gemini',mark:'✦',description:'Google’s Gemini models',url:'https://generativelanguage.googleapis.com/v1beta',keyUrl:'https://aistudio.google.com/app/apikey'},
  {id:'openrouter',name:'OpenRouter',mark:'↗',description:'Free chat, vision and document models',url:'https://openrouter.ai/api/v1',keyUrl:'https://openrouter.ai/keys'}
 ];
 const storage='aqua-provider-keys-v1', records='aqua-provider-catalog-v1', selection='aqua-enabled-models-v1';
 const load=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))??d}catch{return d}};
 const save=(k,v)=>{localStorage.setItem(k,JSON.stringify(v))};
 function key(id){return load(storage,{})[id]||''}
 function rawCatalog(id){return load(records,{})[id]||{models:[],verified:false}}
 function catalog(id){const r=rawCatalog(id);return r.catalogVersion!==2?{models:[],verified:false}:r}
 function enabled(){return load(selection,[])}
 function select(ids){save(selection,[...new Set(ids)]);window.dispatchEvent(new Event('aqua-models-changed'))}
 function update(id,record){const all=load(records,{});all[id]=record;save(records,all);window.dispatchEvent(new Event('aqua-models-changed'))}
 function saveKey(id,value){const all=load(storage,{});const old=all[id];all[id]=value.trim();save(storage,all);if(old!==all[id]){update(id,{models:[],verified:false});select(enabled().filter(x=>!x.startsWith(id+':')))}}
 function remove(id){const all=load(storage,{});delete all[id];save(storage,all);update(id,{models:[],verified:false});select(enabled().filter(x=>!x.startsWith(id+':')))}
 function qualified(p,m){return p.id+':'+m.id}
 function available(){return providers.flatMap(p=>key(p.id)&&catalog(p.id).verified?catalog(p.id).models.map(m=>({...m,provider:p.id,providerName:p.name,value:qualified(p,m)})):[])}
 function active(){const set=new Set(enabled());return available().filter(m=>set.has(m.value))}
 function safeError(status){return ({400:'Request rejected. Check the key and provider settings.',401:'Invalid or expired API key.',403:'Access denied. Check the key’s permissions or region.',404:'Endpoint or model not available.',429:'Rate limit reached. Try again later.',402:'Insufficient credits or billing not configured.'})[status]||'Provider returned HTTP '+status+'.'}
 async function request(url,key,provider,opts={},observe){
  const headers=provider.id==='gemini'?{'x-goog-api-key':key}:{Authorization:'Bearer '+key};
  if(opts.body)headers['Content-Type']='application/json';
  const ctrl=new AbortController();const timer=setTimeout(()=>ctrl.abort(),opts.timeout||25000);
  // Only a non-private Chat POST supplies the observer. No request data is passed.
  let finish;
  try{finish=observe?.(provider.id)}catch{}
  let outcome='Failed';
  try{
   const r=await fetch(url,{...opts,headers,signal:ctrl.signal,credentials:'omit',referrerPolicy:'no-referrer',cache:'no-store'});
   if(!r.ok)throw Object.assign(Error(safeError(r.status)),{status:r.status,retryable:[401,402,403,404,408,409,429].includes(r.status)||r.status>=500});
   const data=await r.json();outcome="Response received";return data;
  }catch(e){if(e.name==='AbortError')throw Object.assign(Error('The provider did not respond in time.'),{retryable:true});if(e instanceof TypeError)throw Object.assign(Error('Could not reach the provider. Check your network or its browser access policy.'),{retryable:true});throw e}finally{clearTimeout(timer);try{finish?.(outcome)}catch{}}
 }
 const tiers=['Aqua','Deep','Surge'];
 const geminiPlan=[
  {ids:['gemini-3.8-flash','gemini-3.5-flash','gemini-2.5-flash'],tier:'Aqua'},
  {ids:['gemini-3.5-flash','gemini-3-flash-preview','gemini-2.5-flash'],tier:'Deep'},
  {ids:['gemini-3.5-flash-lite','gemini-2.5-flash-lite'],tier:'Surge'}
 ];
 const groqPlan=[
  {id:'openai/gpt-oss-120b',tier:'Aqua',vision:false},
  {id:'qwen/qwen3.8-27b',tier:'Deep',vision:true},
  {id:'openai/gpt-oss-20b',tier:'Surge',vision:false}
 ];
 const textModel=id=>!/(whisper|guard|moderation|embed|tts|speech|audio|transcri|vision-only|image-gen|safety|clip|rerank|orpheus|live)/i.test(id);
 function geminiText(m){return m.supportedGenerationMethods?.includes('generateContent')&&!/(image|tts|audio|embedding|imagen|veo|music|live)/i.test(m.name||'')}
 const orFree=m=>m.id&&m.architecture?.input_modalities?.includes('text')&&m.architecture?.output_modalities?.includes('text')&&m.id.endsWith(':free')&&m.pricing?.prompt!=null&&Number(m.pricing.prompt)===0&&m.pricing?.completion!=null&&Number(m.pricing.completion)===0&&textModel(m.id);
 function orModels(data){
  const all=data.filter(orFree),map=new Map();
  const groups=[['text',all.slice(0,3)],['vision',all.filter(m=>m.architecture.input_modalities.includes('image')).slice(0,3)],['files',all.filter(m=>m.architecture.input_modalities.includes('file')).slice(0,3)]];
  for(const [cap,group] of groups){let ranked=group.slice();
   // Keep the highest intelligence model in Aqua; prefer a fast model for Surge when it is among the shortlist.
   if(ranked.length===3){const i=ranked.findIndex((m,i)=>i>0&&/flash|lite|mini|nano|lightning|fast/i.test(m.id));if(i===1)[ranked[1],ranked[2]]=[ranked[2],ranked[1]]}
   for(const [i,m] of ranked.entries()){const tier=tiers[i],existing=map.get(m.id),caps=existing?.shortlists||[];if(!caps.includes(cap))caps.push(cap);const stronger=existing&&tiers.indexOf(existing.tier)<i?existing.tier:tier;map.set(m.id,{id:m.id,name:m.name||m.id,tier:stronger,vision:m.architecture.input_modalities.includes('image'),nativeFile:m.architecture.input_modalities.includes('file'),files:true,shortlists:caps,rank:all.indexOf(m)})}
  }
  return [...map.values()].sort((a,b)=>tiers.indexOf(a.tier)-tiers.indexOf(b.tier)||a.rank-b.rank)
 }
 async function test(id,secret){
  const p=providers.find(p=>p.id===id);if(!p||!secret.trim())throw Error('Enter an API key first.');
  const started=performance.now();let models=[];
  if(id==='gemini'){
   let token,available=[];do{const j=await request(p.url+'/models?pageSize=100'+(token?'&pageToken='+encodeURIComponent(token):''),secret,p);available.push(...(j.models||[]).filter(geminiText).map(m=>({id:m.name.replace(/^models\//,''),name:m.displayName||m.name})));token=j.nextPageToken}while(token);
   const used=new Set();for(const rule of geminiPlan){const m=rule.ids.map(id=>available.find(m=>m.id===id&&!used.has(id))).find(Boolean);if(m){used.add(m.id);models.push({...m,tier:rule.tier,vision:true,files:true,nativeFile:true,shortlists:['text','vision','files']})}}
  }else if(id==='openrouter'){
   await request(p.url+'/key',secret,p);
   const j=await request(p.url+'/models?output_modalities=text&sort=intelligence-high-to-low&max_price=0',secret,p);
   models=orModels(j.data||[]);
  }else{
   const j=await request(p.url+'/models',secret,p);
   models=groqPlan.filter(m=>(j.data||[]).some(x=>x.id===m.id&&x.active!==false)).map(m=>({...m,name:m.id,files:true,shortlists:m.vision?['text','vision','files']:['text','files']}));
  }
  return {models,verified:true,freeOnly:id==='openrouter',catalogVersion:2,checkedAt:Date.now(),latency:Math.round(performance.now()-started)};
 }
 function persistTest(id,record){
  const old=enabled(),prior=old.filter(x=>x.startsWith(id+':')),allowed=new Set(record.models.map(m=>id+':'+m.id)),previous=rawCatalog(id);
  const keep=old.filter(x=>!x.startsWith(id+':')||allowed.has(x));
  if(prior.length&&previous.catalogVersion!==2){const count=previous.models?.length||0;if(prior.length>=count||!keep.some(x=>x.startsWith(id+':')))keep.push(...allowed)}
  update(id,record);select(keep)
 }
 async function migrateFree(){if(document.documentElement.dataset.local)return;await Promise.all(providers.filter(p=>key(p.id)&&rawCatalog(p.id).catalogVersion!==2).map(async p=>{try{const r=await test(p.id,key(p.id));persistTest(p.id,r)}catch{}}))}
 function modeModels(mode,needs={}){
  if(!tiers.includes(mode))return [];
  const order=needs.vision?['gemini','groq','openrouter']:mode==='Surge'?['groq','gemini','openrouter']:['gemini','openrouter','groq'];
  return active().filter(m=>m.tier===mode&&(!needs.vision||m.vision)&&(!needs.files||m.files)&&(!needs.nativePDF||(m.provider==='gemini'&&m.nativeFile))).sort((a,b)=>order.indexOf(a.provider)-order.indexOf(b.provider)||(a.rank||0)-(b.rank||0));
 }
 function modeModel(mode,needs={}){return modeModels(mode,needs)[0]||null}
 function identity(mode){const p=load('aqua-settings',{});return 'You are Aqua, an intelligent, natural, honest and thoughtful AI assistant. Be professional but fun, curious, proactive, adaptive and decisive. Use humor only when appropriate. Do not automatically agree; give honest feedback and ask important clarifying questions. Never claim to use tools or access information you do not have. Answer the question directly first, especially simple comparisons or recommendations. Use natural, well-spaced paragraphs. Use short bold labels and bullets for useful comparisons; use a table only if several meaningful dimensions make it genuinely easier to compare. Avoid a title or summary for a simple question, repetitive conclusions, unnecessary lists, and excessive emphasis. Use standard Markdown. Put substantial code in fenced code blocks with language labels and leave a brief plain-language explanation outside them. Do not output links you merely considered or checked in the main answer; provide clickable Markdown links only when useful to the user, including relevant sources genuinely consulted. Never fabricate sources, tool activity, browsing, or reasoning logs. '+(mode==='Surge'?'Keep everyday replies efficient.':mode==='Deep'?'Reason carefully for mathematics, coding and analysis.':'Handle complex tasks thoughtfully.')+' Communication style: '+(p.style||'adaptive')+'. Response length: '+(p.length||'adaptive')+'. Priorities: '+(p.priorities||['accuracy','clarity']).join(', ')+'. '+(p.instructions?'User preferences: '+p.instructions:'')}
 async function chat(m,history,mode,observe){
  if(m.provider==='openrouter'&&!m.id.endsWith(':free'))throw Error('Paid OpenRouter models are disabled. Refresh free models in Settings.');
  const p=providers.find(p=>p.id===m.provider),secret=key(p.id);if(!secret)throw Error('API key is missing.');
  const system=identity(mode),messages=history.filter(x=>!x.error&&(x.text||x.images?.length)).map(x=>({role:x.role==='assistant'?'assistant':'user',text:x.text||'',images:x.images||[],directImages:x.directImages||x.images||[],pdfs:x.pdfs||[],nativeOnly:!!x.nativeOnly}));
  if(messages.some(x=>x.images.length)&&!m.vision)throw Error('This model does not support image recognition. Choose an enabled image-capable model.');
  let j,answer;
  if(p.id==='gemini'){
   const useNative=messages.reduce((total,x)=>total+x.pdfs.reduce((n,f)=>n+(f.size||0),0),0)<=12*1024*1024;
   if(!useNative&&messages.some(x=>x.nativeOnly))throw Error('The original PDF could not be read locally and the total PDF size exceeds the native request limit. Try a new chat with just this PDF.');
   const contents=await Promise.all(messages.map(async x=>{const native=useNative&&x.pdfs.length?await Promise.all(x.pdfs.map(f=>AquaFiles.nativePDF(f))):[];return {role:x.role==='assistant'?'model':'user',parts:[{text:x.text||'Analyze the attached image.'},...(native.length?x.directImages:x.images).map(url=>({inlineData:{mimeType:'image/jpeg',data:url.split(',')[1]}})),...native.map(data=>({inlineData:data}))]}}));
   j=await request(p.url+'/models/'+encodeURIComponent(m.id)+':generateContent',secret,p,{method:'POST',timeout:90000,body:JSON.stringify({systemInstruction:{parts:[{text:system}]},contents})},observe);
   answer=j.candidates?.[0]?.content?.parts?.filter(x=>!x.thought).map(x=>x.text||'').join('');
  }else{
   if(messages.some(x=>x.nativeOnly))throw Error('This PDF needs a native PDF-capable Gemini model. Enable a Gemini model in Settings.');
   const content=messages.map(x=>({role:x.role,content:x.images.length?[{type:'text',text:x.text||'Analyze the attached image.'},...x.images.map(url=>({type:'image_url',image_url:{url}}))]:x.text}));
   j=await request(p.url+'/chat/completions',secret,p,{method:'POST',timeout:90000,body:JSON.stringify({model:m.id,messages:[{role:'system',content:system},...content],stream:false})},observe);
   answer=j.choices?.[0]?.message?.content;
  }
  if(typeof answer!=='string'||!answer.trim())throw Object.assign(Error('The model returned no text response.'),{retryable:true});
  return answer;
 }
 return {providers,key,catalog,enabled,select,available,active,saveKey,remove,test,persistTest,modeModels,modeModel,chat,migrateFree};
})();

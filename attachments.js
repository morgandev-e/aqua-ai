'use strict';
const AquaFiles=(()=>{
 const blobs=new Map(), prepared=new Map();
 const LIMIT=10*1024*1024, MAX=5, chars=24000;
 const ext=f=>String(f?.name||f||'').split('.').pop().toLowerCase();
 const name=f=>typeof f==='string'?f:f.name;
 const isImage=f=>typeof f!=='string'&&f.kind==='image';
 const sizeLabel=n=>!n?'':n<1048576?Math.max(1,Math.round(n/1024))+' KB':(n/1048576).toFixed(1)+' MB';
 const supportedText=new Set(['txt','md','csv','tsv','json','xml','html','css','js','ts','jsx','tsx','py','java','c','cpp','h','hpp','cs','go','rs','rb','php','sql','yaml','yml','log','ini','toml','rtf','sh','svg']);
 const office=new Set(['docx','xlsx','pptx']);
 const allowed=f=>f.type?.startsWith('image/')&&!/svg/i.test(f.type)||f.type?.startsWith('text/')||supportedText.has(ext(f))||office.has(ext(f))||ext(f)==='pdf'||/^(png|jpe?g|webp|gif|heic|heif|bmp)$/.test(ext(f));
 function db(){return new Promise((res,rej)=>{const r=indexedDB.open('aqua-attachments-v1',1);r.onupgradeneeded=()=>r.result.createObjectStore('files');r.onsuccess=()=>res(r.result);r.onerror=()=>rej(r.error)})}
 async function disk(id,action,value){const d=await db();try{return await new Promise((res,rej)=>{const t=d.transaction('files',action==='get'?'readonly':'readwrite'),s=t.objectStore('files');const r=action==='get'?s.get(id):action==='put'?s.put(value,id):s.delete(id);let v;r.onsuccess=()=>{v=r.result};t.oncomplete=()=>res(v);t.onerror=()=>rej(t.error);t.onabort=()=>rej(t.error)})}finally{d.close()}}
 function dataURL(blob){return new Promise((res,rej)=>{const r=new FileReader();r.onload=()=>res(r.result);r.onerror=()=>rej(Error('Cannot read this attachment.'));r.readAsDataURL(blob)})}
 async function imageCanvas(blob,max,quality=.86){const url=URL.createObjectURL(blob);try{const img=new Image();img.src=url;await img.decode();const scale=Math.min(1,max/Math.max(img.naturalWidth,img.naturalHeight));const c=document.createElement('canvas');c.width=Math.max(1,Math.round(img.naturalWidth*scale));c.height=Math.max(1,Math.round(img.naturalHeight*scale));const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(img,0,0,c.width,c.height);return c.toDataURL('image/jpeg',quality)}finally{URL.revokeObjectURL(url)}}
 async function add(file){if(file.size>LIMIT)throw Error('Each attachment must be 10 MB or smaller.');if(!allowed(file))throw Error('Unsupported file. Add an image, PDF, Office document, or text/code file. Audio is not supported.');const id=crypto.randomUUID?.()||String(Date.now())+Math.random();const kind=(file.type?.startsWith('image/')&&!/svg/i.test(file.type))||/^(png|jpe?g|webp|gif|heic|heif|bmp)$/.test(ext(file))?'image':'file';const record={id,name:file.name,type:file.type||'',size:file.size,kind};if(kind==='image'){try{record.thumbnail=await imageCanvas(file,200,.77)}catch{throw Error('This image format could not be opened. Try PNG or JPEG.')}}blobs.set(id,file);return record}
 async function persist(items){for(const f of items){if(!f?.id||!blobs.has(f.id))continue;try{await disk(f.id,'put',blobs.get(f.id));blobs.delete(f.id)}catch{/* Keep it available in this session. */}}}
 async function get(f){if(!f?.id)throw Error('This older attachment is no longer available. Please reattach it.');const b=blobs.get(f.id)||await disk(f.id,'get').catch(()=>null);if(!b)throw Error('Attachment '+f.name+' is unavailable. Please reattach it.');return b}
 async function collect(chats,extra=[]){try{const keep=new Set([...chats.flatMap(c=>c.messages.flatMap(m=>m.files||[])),...extra].filter(f=>f?.id).map(f=>f.id));const d=await db();await new Promise((res,rej)=>{const t=d.transaction('files','readwrite'),s=t.objectStore('files'),r=s.openKeyCursor();r.onsuccess=()=>{const c=r.result;if(c){if(!keep.has(c.key))s.delete(c.key);c.continue()}};t.oncomplete=res;t.onerror=rej});d.close()}catch{}}
 async function unzip(buffer){const v=new DataView(buffer),bytes=new Uint8Array(buffer),out=new Map();let end=-1;for(let i=bytes.length-22;i>=Math.max(0,bytes.length-65557);i--)if(v.getUint32(i,true)===0x06054b50){end=i;break}if(end<0)throw Error('The Office document is not a valid ZIP container.');let pos=v.getUint32(end+16,true),count=v.getUint16(end+10,true),total=0;if(count>2000)throw Error('This Office file contains too many entries.');for(let i=0;i<count;i++){if(pos+46>bytes.length||v.getUint32(pos,true)!==0x02014b50)throw Error('Invalid ZIP entry.');const method=v.getUint16(pos+10,true),compressed=v.getUint32(pos+20,true),size=v.getUint32(pos+24,true),nl=v.getUint16(pos+28,true),ex=v.getUint16(pos+30,true),cl=v.getUint16(pos+32,true),offset=v.getUint32(pos+42,true),path=new TextDecoder().decode(bytes.slice(pos+46,pos+46+nl));pos+=46+nl+ex+cl;if(!/^(word\/document\.xml|word\/(header|footer)\d+\.xml|xl\/sharedStrings\.xml|xl\/worksheets\/sheet\d+\.xml|ppt\/slides\/slide\d+\.xml)$/.test(path))continue;if(size>5*1024*1024||(total+=size)>15*1024*1024)throw Error('The unpacked document exceeds the processing limit.');if(offset+30>bytes.length||v.getUint32(offset,true)!==0x04034b50)throw Error('Invalid ZIP data.');const start=offset+30+v.getUint16(offset+26,true)+v.getUint16(offset+28,true);if(start+compressed>bytes.length)throw Error('Invalid compressed data.');let data=bytes.slice(start,start+compressed);if(method===8){if(typeof DecompressionStream==='undefined')throw Error('Office document extraction needs a modern browser.');const reader=new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();const parts=[];let length=0;while(true){const next=await reader.read();if(next.done)break;length+=next.value.length;if(length>size||length>5*1024*1024){await reader.cancel();throw Error('Invalid document expansion size.')}parts.push(next.value)}data=new Uint8Array(length);let at=0;for(const part of parts){data.set(part,at);at+=part.length}}else if(method!==0)throw Error('Unsupported document compression.');out.set(path,new TextDecoder().decode(data))}return out}
 function xml(s){return new DOMParser().parseFromString(s,'application/xml')}
 const nodes=(el,n)=>Array.from(el.getElementsByTagNameNS('*',n));
 async function officeText(blob,t){const z=await unzip(await blob.arrayBuffer());let result=[];if(t==='docx'){for(const [path,val] of z)if(path.startsWith('word/'))result.push(nodes(xml(val),'p').map(p=>nodes(p,'t').map(n=>n.textContent).join('')).join('\n'))}
 else if(t==='pptx'){const entries=[...z].filter(([k])=>k.includes('/slides/')).sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true}));for(const [i,[path,val]] of entries.entries())result.push('Slide '+(i+1)+'\n'+nodes(xml(val),'p').map(p=>nodes(p,'t').map(n=>n.textContent).join('')).join('\n'))}
 else{const strings=z.has('xl/sharedStrings.xml')?nodes(xml(z.get('xl/sharedStrings.xml')),'si').map(s=>nodes(s,'t').map(n=>n.textContent).join('')):[];for(const [path,val] of [...z].filter(([k])=>k.includes('/worksheets/')).sort((a,b)=>a[0].localeCompare(b[0],undefined,{numeric:true}))){const rows=nodes(xml(val),'row').map(r=>nodes(r,'c').map(c=>{const v=nodes(c,'v')[0]?.textContent||'';return (c.getAttribute('r')||'')+': '+(c.getAttribute('t')==='s'?strings[Number(v)]||'':c.getAttribute('t')==='inlineStr'?nodes(c,'t').map(n=>n.textContent).join(''):v)}).join(' | '));result.push(path.split('/').pop()+'\n'+rows.join('\n'))}}
 return result.join('\n\n')}
 async function pdfText(page){
  // getReader works on Safari even when ReadableStream is not async-iterable.
  if(page.isPureXfa)return (await page.getTextContent()).items.map(x=>x.str||'').join(' ').trim();
  const reader=page.streamTextContent().getReader();const parts=[];let count=0,complete=false;
  try{while(true){const {done,value}=await reader.read();if(done){complete=true;break}for(const item of value?.items||[]){if(item.str){parts.push(item.str);count+=item.str.length+1}if(count>=chars)break}if(count>=chars)break}}
  finally{try{if(!complete)await reader.cancel()}finally{reader.releaseLock()}}
  return parts.join(' ').trim()
 }
 async function openPdf(blob){
  await import('./vendor/pdf-stream-compat.mjs');
  const pdfjs=await import('./vendor/pdf.min.mjs');
  pdfjs.GlobalWorkerOptions.workerSrc=new URL('./vendor/pdf.worker.compat.mjs',location.href).href;
  return pdfjs.getDocument({data:new Uint8Array(await blob.arrayBuffer()),isEvalSupported:false,useSystemFonts:true,disableFontFace:true});
 }
 async function pagePreview(file,number,canvas){
  const task=await openPdf(await get(file));
  try{
   const pdf=await task.promise;
   const page=await pdf.getPage(number);
   const {width,height}=page.getViewport({scale:1});
   const viewport=page.getViewport({scale:Math.min(2,1800/Math.max(width,height))});
   canvas.width=Math.ceil(viewport.width);canvas.height=Math.ceil(viewport.height);
   await page.render({canvasContext:canvas.getContext('2d'),viewport}).promise;
  }finally{await task.destroy()}
 }
 async function pdfParts(blob){
  const task=await openPdf(blob);
  let doc;
  try{
   doc=await task.promise;
   const labels=await doc.getPageLabels().catch(()=>null);
   const lines=[],scans=[],pages=[];let count=0,limit=Math.min(doc.numPages,60);
   for(let i=1;i<=limit&&count<chars;i++){
    const p=await doc.getPage(i);
    try{
     const text=await pdfText(p);
     pages.push({physical:i,label:labels?.[i-1]||null,text});
     if(text){lines.push('Page '+i+'\n'+text);count+=text.length}
     if(text.length<20&&scans.length<3){
      const natural=p.getViewport({scale:1}),scale=Math.min(1.5,1800/Math.max(natural.width,natural.height)),vp=p.getViewport({scale}),c=document.createElement('canvas');
      c.width=Math.ceil(vp.width);c.height=Math.ceil(vp.height);
      try{await p.render({canvasContext:c.getContext('2d'),viewport:vp}).promise;scans.push(c.toDataURL('image/jpeg',.84))}finally{c.width=c.height=0}
     }
    }finally{p.cleanup()}
   }
   return {pdfPages:pages,pdfTotal:doc.numPages,text:lines.join('\n\n'),images:scans,notice:(doc.numPages>limit||count>=chars?'PDF excerpt; page/text limit reached. ':'')+(scans.length?'Scanned-page images: first '+scans.length+' detected pages only.':'')}
  }finally{try{await (doc?doc.destroy():task.destroy())}catch{}}
 }
 async function prepare(f){if(prepared.has(f.id))return prepared.get(f.id);const blob=await get(f),t=ext(f);let out={name:f.name,text:'',images:[],notice:''};
  if(isImage(f))out.images.push(await imageCanvas(blob,1800,.9));else if(t==='pdf'){try{out={...out,...await pdfParts(blob)};if(!out.text.trim()&&!out.images.length)out.nativeOnly=true}catch(e){console.warn('Local PDF extraction could not complete',e);out.nativeOnly=true;out.notice='Local extraction was unavailable; the original PDF must be analyzed by a native PDF-capable model.'}}else if(office.has(t))out.text=await officeText(blob,t);else if(supportedText.has(t)||blob.type.startsWith('text/'))out.text=await blob.text();else throw Error('This attachment type is not supported.');
  if(out.text.length>chars){out.text=out.text.slice(0,chars);out.notice+=' Text truncated at '+chars+' characters.'}if(!out.text.trim()&&!out.images.length&&!out.nativeOnly)throw Error('No readable content was found in '+f.name+'.');prepared.set(f.id,out);return out}
 async function prepareHistory(history){const result=[];let images=0;for(const m of history.filter(x=>!x.error)){const entry={role:m.role==='assistant'?'assistant':'user',text:m.text||((m.files||[]).length?'Analyze the attached file(s).':''),images:[],directImages:[],pdfs:[],files:false,nativeOnly:false};if(entry.role==='user')for(const f of m.files||[]){entry.files=true;if(typeof f==='string'){entry.text+='\n[Earlier attachment not retained: '+f+']';continue}let p;try{p=await prepare(f)}catch(e){if(m===history.at(-1))throw e;entry.text+='\n[Earlier attachment unavailable: '+f.name+']';continue}entry.text+='\n\n[Attachment: '+p.name+']'+(p.text?'\n'+p.text:'')+(p.notice?'\n['+p.notice+']':'');entry.images.push(...p.images);if(isImage(f))entry.directImages.push(...p.images);if(ext(f)==='pdf'){entry.pdfs.push(f);if(p.nativeOnly)entry.nativeOnly=true}images+=p.images.length}if(entry.text||entry.images.length)result.push(entry)}
 if(images>3){let quota=3;for(let i=result.length-1;i>=0;i--){const r=result[i];if(r.images.length>quota){const omitted=r.images.length-quota;r.images=r.images.slice(0,quota);r.directImages=r.directImages.filter(x=>r.images.includes(x));r.text+='\n['+omitted+' image(s) omitted due to the three-image request limit.]'}quota-=r.images.length}}
 return result}
 async function nativePDF(f){const data=await dataURL(await get(f));return {mimeType:'application/pdf',data:data.split(',')[1]}}
 return {add,persist,collect,pagePreview,prepare,prepareHistory,isImage,name,sizeLabel,nativePDF,MAX};
})();

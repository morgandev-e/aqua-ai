'use strict';
// Render untrusted model output, never run model-supplied HTML or load remote images.
const AquaMarkdown=(()=>{
 const allowed=new Set(['P','BR','STRONG','EM','DEL','H1','H2','H3','H4','H5','H6','UL','OL','LI','BLOCKQUOTE','HR','PRE','CODE','TABLE','THEAD','TBODY','TR','TH','TD','A']);
 const renderer=new marked.Renderer();
 const escapeHTML=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
 renderer.html=token=>escapeHTML(token.text||token.raw||'');
 renderer.image=token=>escapeHTML(token.text||'Image');
 function safeURL(value){try{const u=new URL(value);return ['https:','http:','mailto:'].includes(u.protocol)?u.href:null}catch{return null}}
 function clean(node){
  if(node.nodeType===Node.TEXT_NODE)return document.createTextNode(node.textContent);
  if(node.nodeType!==Node.ELEMENT_NODE)return document.createDocumentFragment();
  if(!allowed.has(node.tagName)){
   if(node.tagName==='INPUT'&&node.getAttribute('type')==='checkbox'){const span=document.createElement('span');span.className='md-task';span.textContent=node.hasAttribute('checked')?'☑ ':'☐ ';return span}
   const fragment=document.createDocumentFragment();for(const c of node.childNodes)fragment.append(clean(c));return fragment
  }
  const el=document.createElement(node.tagName.toLowerCase());
  if(node.tagName==='A'){const href=safeURL(node.getAttribute('href'));if(href){el.href=href;el.target='_blank';el.rel='noopener noreferrer'}else{const span=document.createElement('span');for(const c of node.childNodes)span.append(clean(c));return span}}
  if(node.tagName==='OL'&&/^\d{1,9}$/.test(node.getAttribute('start')||''))el.start=Number(node.getAttribute('start'));
  if(['TD','TH'].includes(node.tagName)&&['left','center','right'].includes(node.getAttribute('align')))el.style.textAlign=node.getAttribute('align');
  if(node.tagName==='CODE'){const lang=(node.className||'').match(/^language-([\w+#.-]{1,40})$/);if(lang)el.dataset.language=lang[1]}
  for(const c of node.childNodes)el.append(clean(c));
  if(node.tagName==='TABLE'){const wrap=document.createElement('div');wrap.className='md-table-scroll';wrap.tabIndex=0;wrap.setAttribute('aria-label','Scrollable table');wrap.append(el);return wrap}
  if(node.tagName==='PRE'){const wrap=document.createElement('div');wrap.className='md-code-block';const bar=document.createElement('div');bar.className='md-code-bar';const label=document.createElement('span');label.textContent=el.querySelector('code')?.dataset.language||'Code';const copy=document.createElement('button');copy.type='button';copy.textContent='Copy code';copy.addEventListener('click',async e=>{e.stopPropagation();try{if(typeof copyMessage==='function'){if(!await copyMessage(el.textContent))throw Error('Copy unavailable')}else await navigator.clipboard.writeText(el.textContent);copy.textContent='Copied';setTimeout(()=>copy.textContent='Copy code',1600)}catch{copy.textContent='Copy failed'}});bar.append(label,copy);wrap.append(bar,el);return wrap}
  return el
 }
 function render(target,source){
  target.classList.add('markdown-body');
  try{const t=document.createElement('template');t.innerHTML=marked.parse(String(source),{gfm:true,breaks:false,renderer,async:false});const result=document.createDocumentFragment();for(const node of t.content.childNodes)result.append(clean(node));target.replaceChildren(result)}catch{target.textContent=source;target.classList.remove('markdown-body')}
 }
 return {render}
})();

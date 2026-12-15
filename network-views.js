'use strict';
// Extra Network views beside the Classic one: "Flow" (columns) and "Strings" (data-string tree).
// All views share the Classic engine's data: the registry (AquaOffice, or the labelled DEMO tree) and the
// live activity journal (same events, same demo generator). Only the active view renders; the choice is remembered.
const AquaViews=(()=>{
  const VIEWS=[['classic','Classic'],['flow','Flow'],['strings','Strings']];
  const KEY='aqua.network.view';
  const C={bg:'#0b0c0e',panel:'#141619',edge:'#2a2e33',edgeLive:'#3a4046',hair:'rgba(205,212,220,0.15)',hair2:'rgba(205,212,220,0.30)',
    live:'rgba(236,240,244,0.78)',text:'#dde1e5',dim:'#848a91',faint:'#50565d',aqua:'#4cbcc8',sand:'#c4a26b'};
  const SANS='Inter,"Albert Sans",system-ui,sans-serif',MONO='ui-monospace,SFMono-Regular,Menlo,Consolas,monospace';
  const TAU=Math.PI*2,clamp=(v,a,b)=>v<a?a:v>b?b:v,smooth=(a,b,v)=>{const t=clamp((v-a)/(b-a),0,1);return t*t*(3-2*t)};
  const easeInOut=t=>.5-.5*Math.cos(Math.PI*clamp(t,0,1));
  const HALF=9000; // activity half-life (ms)
  function stored(){try{const v=localStorage.getItem(KEY);return VIEWS.some(x=>x[0]===v)?v:'classic'}catch(e){return 'classic'}}
  function remember(v){try{localStorage.setItem(KEY,v)}catch(e){}}
  const label=n=>n?(n.label||n.name||n.id):'';
  const title=s=>String(s||'').replace(/^./,c=>c.toUpperCase());

  // ---------- shared tree model (any depth, any number of departments) ----------
  function model(office){
    const nodes=new Map();let maxDepth=0;
    const core=office.get('core')||{id:'core',label:'Aqua Core',kind:'Core'};
    function add(n,depth,parent){
      const m={id:n.id,n,depth,parent,kids:[],top:null};nodes.set(n.id,m);maxDepth=Math.max(maxDepth,depth);
      for(const c of office.children(n.id)||[])m.kids.push(add(c,depth+1,m));
      m.leaves=m.kids.length?m.kids.reduce((a,k)=>a+k.leaves,0):1;return m;
    }
    const root=add(core,0,null);
    for(const m of nodes.values()){let t=m;while(t.parent&&t.parent!==root)t=t.parent;m.top=m===root?root:t}
    return {root,nodes,maxDepth,office};
  }
  function resolve(M,id){return id&&M.nodes.has(id)?id:'core'}
  function chain(M,id){const out=[];for(let m=M.nodes.get(id);m;m=m.parent)out.push(m.id);return out.reverse()} // core..id

  function mount(viewport,flow,opts){
    const stage=viewport.parentElement||viewport;
    // ---- toolbar: "Classic · Flow · Strings" + zoom for the extra views ----
    const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
    const bar=el('div','net-views');bar.setAttribute('role','group');bar.setAttribute('aria-label','Network view');
    const seg=el('div','net-views-seg');const buttons={};
    VIEWS.forEach(([k,name],i)=>{const b=el('button','',name);b.type='button';b.dataset.view=k;b.setAttribute('aria-pressed','false');b.onclick=()=>set(k);buttons[k]=b;seg.append(b);
      if(i<VIEWS.length-1){const d=el('span','net-views-dot','·');d.setAttribute('aria-hidden','true');seg.append(d)}});
    const zoomBox=el('div','net-views-zoom');
    const zb=(t,lab,fn)=>{const b=el('button','',t);b.type='button';b.setAttribute('aria-label',lab);b.onclick=fn;zoomBox.append(b);return b};
    zb('−','Zoom out',()=>zoomBy(.8));zb('+','Zoom in',()=>zoomBy(1.25));zb('Fit','Fit view',()=>fit(true));
    const caption=el('div','net-views-caption','');
    bar.append(seg,zoomBox,caption);
    for(const t of ['pointerdown','wheel','click','dblclick'])bar.addEventListener(t,e=>e.stopPropagation(),{passive:t!=='wheel'});
    viewport.append(bar);
    // ---- canvas for the extra views (above the classic layers, below HUD and toolbar) ----
    const canvas=el('canvas','views-canvas');canvas.tabIndex=0;canvas.setAttribute('role','img');
    const ctx=canvas.getContext('2d');
    viewport.append(canvas);
    let view='classic',M=null,officeRef=null,L=null,W=0,H=0,dpr=1,frame=0,last=0,stopped=false;
    const cam={x:0,y:0,s:1},shown={x:0,y:0,s:1};let fitCam={x:0,y:0,s:1},flying=false;
    const act=new Map(),runs=[],particles=[],hits=new Map();
    const stats={view:'classic',fps:0,frames:0,drawn:0,merged:0,particles:0,nodes:0,draw_ms:0,levels:0};
    const ft=new Float32Array(90);let fi=0,fc=0;
    // ---- shared data: registry + activity journal ----
    function level(id,now){const a=act.get(id);return a?a.v*Math.pow(.5,Math.max(0,now-a.t)/HALF):0}
    function bump(id,at){if(!M)return;for(let m=M.nodes.get(id);m;m=m.parent){const a=act.get(m.id),v=a?a.v*Math.pow(.5,Math.max(0,at-a.t)/HALF):0;act.set(m.id,{v:Math.min(6,v+1),t:at})}}
    function onEvent(e,demoFlag){
      if(!M)return;
      const now=performance.now(),at=now-Math.max(0,Date.now()-(e.ts||0)*1000);
      const from=resolve(M,e.from&&(e.from.room||e.from.dept)),to=resolve(M,e.to&&(e.to.room||e.to.dept));
      if(e.type==='run_start'){runs.push({id:e.run,kind:String(e.detail||'run').split(' · ')[0],status:'running',demo:demoFlag});if(runs.length>200)runs.shift()}
      if(e.type==='run_end'){const r=runs.find(r=>r.id===e.run);if(r)r.status=e.status||'complete'}
      if(['agent_move','step_start','file_move','error'].includes(e.type)){bump(to,at);if(from!=='core')bump(from,at)}
      if(view==='classic'||e.live===false||from===to)return;
      if(!['agent_move','file_move','error','step_start'].includes(e.type))return;
      if(particles.length>(M.nodes.size>400?260:180))return;
      particles.push({from,to,t0:now,dur:(e.type==='file_move'?1500:1900)*(0.85+Math.random()*.3),kind:e.type==='file_move'?'file':'agent',failed:e.type==='error'||e.status==='failed',route:null});
    }
    const unsub=flow.subscribe(onEvent);
    function rebuild(){
      officeRef=flow.office();M=model(officeRef);act.clear();runs.length=0;particles.length=0;
      for(const r of flow.recent())onEvent(r.e,r.demoFlag);
      L=null;if(caption)caption.textContent=CAPTION[view]+(M.office.demo?' · DEMO data':'');
    }
    // ---- camera ----
    function screen(){const r=viewport.getBoundingClientRect();return {w:Math.max(1,r.width),h:Math.max(1,r.height)}}
    function size(){const {w,h}=screen(),r=window.devicePixelRatio||1;if(w!==W||h!==H||r!==dpr){W=w;H=h;dpr=r;canvas.width=Math.round(W*dpr);canvas.height=Math.round(H*dpr);canvas.style.width=W+'px';canvas.style.height=H+'px';L=null}}
    let logoAt=null;
    function computeFit(){
      const b=L.bounds,padX=70,padTop=86,padBot=118;
      const s=Math.min((W-2*padX)/(b.x1-b.x0),(H-padTop-padBot)/(b.y1-b.y0));
      fitCam={s,x:W/2-(b.x0+b.x1)/2*s,y:padTop+(H-padTop-padBot)/2-(b.y0+b.y1)/2*s};
    }
    function fit(animate){if(!L)return;computeFit();Object.assign(cam,fitCam);if(!animate)Object.assign(shown,fitCam)}
    function zoomAt(f,px,py){const s=clamp(cam.s*f,fitCam.s*.5,fitCam.s*40);const wx=(px-cam.x)/cam.s,wy=(py-cam.y)/cam.s;cam.s=s;cam.x=px-wx*s;cam.y=py-wy*s}
    function zoomBy(f){zoomAt(f,W/2,H/2)}
    function frameBox(b){const s=clamp(Math.min((W-200)/(b.x1-b.x0+40),(H-240)/(b.y1-b.y0+40)),fitCam.s,fitCam.s*40);Object.assign(cam,{s,x:W/2-(b.x0+b.x1)/2*s,y:H/2+20-(b.y0+b.y1)/2*s})}
    function flyTo(id){if(!L||!M)return;const m=M.nodes.get(id);if(!m)return;if(m===M.root)return fit(true);frameBox(L.subtreeBox(m))}
    // pointer: wheel zoom about the cursor, drag pan, click a node to drill in (fractal), double-click to fit
    let drag=null,moved=false;
    canvas.addEventListener('wheel',e=>{e.preventDefault();e.stopPropagation();const b=canvas.getBoundingClientRect();zoomAt(Math.exp(-Math.sign(e.deltaY)*Math.min(.25,Math.abs(e.deltaY)*.0032)),e.clientX-b.left,e.clientY-b.top)},{passive:false});
    canvas.addEventListener('pointerdown',e=>{e.stopPropagation();if(e.button!==0)return;drag={x:e.clientX,y:e.clientY,cx:cam.x,cy:cam.y};moved=false;canvas.setPointerCapture(e.pointerId)});
    canvas.addEventListener('pointermove',e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(!moved&&Math.hypot(dx,dy)<5)return;moved=true;cam.x=drag.cx+dx;cam.y=drag.cy+dy;Object.assign(shown,{x:cam.x,y:cam.y,s:shown.s})});
    canvas.addEventListener('pointerup',e=>{e.stopPropagation();if(drag&&!moved){const b=canvas.getBoundingClientRect(),id=pick(e.clientX-b.left,e.clientY-b.top);if(id)flyTo(id)}drag=null});
    canvas.addEventListener('dblclick',e=>{e.stopPropagation();fit(true)});
    canvas.addEventListener('click',e=>e.stopPropagation());
    canvas.addEventListener('keydown',e=>{const k=e.key;if(['+','='].includes(k))zoomBy(1.25);else if(k==='-')zoomBy(.8);else if(k==='Home')fit(true);
      else if(k.startsWith('Arrow')){const d={ArrowLeft:[60,0],ArrowRight:[-60,0],ArrowUp:[0,60],ArrowDown:[0,-60]}[k];cam.x+=d[0];cam.y+=d[1]}else return;e.preventDefault();e.stopPropagation()});
    function hit(id,x,y,r){const k=(x>>5)+','+(y>>5);let a=hits.get(k);if(!a)hits.set(k,a=[]);a.push({id,x,y,r})}
    function pick(mx,my){let best=null,bd=1e9;for(let gx=(mx>>5)-1;gx<=(mx>>5)+1;gx++)for(let gy=(my>>5)-1;gy<=(my>>5)+1;gy++)for(const h of hits.get(gx+','+gy)||[]){const d=Math.hypot(h.x-mx,h.y-my);if(d<=h.r&&d<bd){bd=d;best=h.id}}return best}
    // ---- text helpers (labels collide-culled on a coarse screen grid) ----
    let grid=new Set();
    function free(x,y,w,h){const keys=[];for(let gx=Math.floor(x/24);gx<=Math.floor((x+w)/24);gx++)for(let gy=Math.floor(y/10);gy<=Math.floor((y+h)/10);gy++){const k=gx+','+gy;if(grid.has(k))return false;keys.push(k)}for(const k of keys)grid.add(k);return true}
    function text(s,x,y,o={}){ctx.font=(o.w||400)+' '+(o.size||12)+'px '+(o.mono?MONO:SANS);const w=ctx.measureText(s).width,ax=o.a==='center'?x-w/2:o.a==='right'?x-w:x;
      if(o.cull!==false&&!free(ax,y-(o.size||12),w,(o.size||12)+2))return false;ctx.fillStyle=o.c||C.text;ctx.globalAlpha=o.alpha==null?1:o.alpha;ctx.textAlign='left';ctx.textBaseline='alphabetic';ctx.fillText(s,ax,y);ctx.globalAlpha=1;return true}
    const X=x=>shown.x+x*shown.s,Y=y=>shown.y+y*shown.s;

    // =========== FLOW: requests → Aqua Core bus → departments → rooms → agents (horizontal tidy tree) ===========
    function layoutFlow(){
      const gapAt=d=>d<=1?30:d===2?13:Math.max(1.6,13*Math.pow(.42,d-2));
      let step=250;const colX=d=>d===0?300:420+(d-1)*step,cardW=d=>Math.round((d===1?200:d===2?180:150)*Math.min(1.5,step/250));
      const pos=new Map();let y=0,lastTop=null;
      function place(m){
        if(!m.kids.length){if(m.depth===1||lastTop!==m.top){y+=lastTop?18:0;lastTop=m.top}const g=gapAt(m.depth);y+=g/2;pos.set(m.id,{d:m.depth,x:colX(m.depth),y,w:cardW(m.depth),h:g*.78});y+=g/2;return}
        for(const k of m.kids)place(k);
        const a=pos.get(m.kids[0].id),b=pos.get(m.kids[m.kids.length-1].id),g=gapAt(m.depth);
        pos.set(m.id,{d:m.depth,x:colX(m.depth),y:(a.y+b.y)/2,w:cardW(m.depth),h:Math.max(g*.78,Math.min(m.depth===1?46:22,(b.y-a.y)+g*.5))});
      }
      for(const k of M.root.kids)place(k);
      const total=Math.max(400,y);
      // fill the screen's aspect ratio: wider columns when the tree is tall, so the view is not a thin strip
      const wantW=(total+60)*Math.max(1,W-140)/Math.max(1,H-204),cols=Math.max(1,M.maxDepth-1);
      step=clamp((wantW-420-260)/cols,250,1100);
      for(const p of pos.values()){p.y-=total/2;p.x=colX(p.d);p.w=cardW(p.d)}
      const core={x:colX(0),y:0};pos.set('core',{x:core.x,y:0,w:0,h:0});
      // request kinds (real run_start events) on the left, spread over the same height
      const kinds=new Map();for(const r of runs){const k=kinds.get(r.kind)||{kind:r.kind,n:0,failed:0,demo:r.demo};k.n++;if(r.status==='failed')k.failed++;kinds.set(r.kind,k)}
      const K=[...kinds.values()].sort((a,b)=>b.n-a.n).slice(0,9),span=Math.min(total*.8,K.length*90);
      K.forEach((k,i)=>{k.x=40;k.w=170;k.h=40;k.y=K.length>1?-span/2+i*span/(K.length-1):0});
      let maxX=0;for(const p of pos.values())maxX=Math.max(maxX,p.x+p.w);
      const bounds={x0:0,y0:-total/2-30,x1:maxX+120,y1:total/2+30};
      return {kind:'flow',pos,K,core,total,bounds,logo:72,colX,kindsKey:runs.length,
        subtreeBox(m){let x0=1e9,y0=1e9,x1=-1e9,y1=-1e9;const st=[m];while(st.length){const n=st.pop(),p=pos.get(n.id);if(p){x0=Math.min(x0,p.x);x1=Math.max(x1,p.x+p.w);y0=Math.min(y0,p.y-p.h/2);y1=Math.max(y1,p.y+p.h/2)}st.push(...n.kids)}return {x0:x0-30,y0,x1:x1+40,y1}},
        edge(childId,t,out){const m=M.nodes.get(childId),c=pos.get(childId),pid=m.parent?m.parent.id:'core',p=pos.get(pid);
          const x0=pid==='core'?core.x+10:p.x+p.w,y0=p.y,x3=c.x,y3=c.y,dx=(x3-x0)*.5;const u=1-t;
          out.x=u*u*u*x0+3*u*u*t*(x0+dx)+3*u*t*t*(x3-dx)+t*t*t*x3;out.y=u*u*u*y0+3*u*u*t*y0+3*u*t*t*y3+t*t*t*y3;return out}};
    }
    function bez(x0,y0,x3,y3,style,w){const dx=(x3-x0)*.5;ctx.beginPath();ctx.moveTo(x0,y0);ctx.bezierCurveTo(x0+dx,y0,x3-dx,y3,x3,y3);ctx.strokeStyle=style;ctx.lineWidth=w;ctx.stroke()}
    function drawFlow(now){
      const s=shown.s,pos=L.pos;let drawn=0,merged=0;
      const vis=(y0,y1)=>Y(y1)>-40&&Y(y0)<H+40;
      // core bus
      const bx=X(L.core.x),top=Y(-L.total/2-10),bot=Y(L.total/2+10);
      ctx.fillStyle='#111316';ctx.strokeStyle=C.edge;ctx.lineWidth=1;ctx.beginPath();ctx.roundRect(bx-6,top,12,Math.max(1,bot-top),6);ctx.fill();ctx.stroke();
      // requests → bus (one strand per real run)
      L.K.forEach(k=>{const x=X(k.x),y=Y(k.y),w=k.w*s,h=k.h*s;
        for(let j=0;j<Math.min(k.n,24);j++){const py=Y(-L.total*.42+(Math.abs(j*37+Math.round(k.y)*7)%100)/100*L.total*.84);bez(x+w,y,bx-6,py,k.failed>j?C.sand:C.hair2,1);drawn++}
        if(h>4){ctx.fillStyle=C.panel;ctx.strokeStyle=C.edge;ctx.beginPath();ctx.roundRect(x,y-h/2,w,h,6*Math.min(1,s*2));ctx.fill();ctx.stroke();
          if(h>16){text(title(k.kind),x+12*s+4,y+4,{size:clamp(12*s*1.6,9,13),w:600,cull:false});text(k.n+' runs',x+w-8,y+4,{size:10,c:C.dim,a:'right',mono:true,cull:false})}}});
      if(!L.K.length)text('no runs yet in the activity journal',X(40),Y(0),{size:11,c:C.faint,mono:true});
      // tree: bus → departments → rooms → agents, with level of detail
      function node(m){
        const p=pos.get(m.id);if(!p)return;
        const box=m.kids.length?L.subtreeBoxCache.get(m.id):null;
        const y0=box?box.y0:p.y-p.h/2,y1=box?box.y1:p.y+p.h/2;
        if(!vis(y0,y1))return;
        const lv=level(m.id,now),hot=lv>.05;
        const pid=m.parent?m.parent.id:'core',pp=pos.get(pid);
        const x0=pid==='core'?bx+6:X(pp.x+pp.w),y0p=Y(pp.y);
        bez(x0,y0p,X(p.x),Y(p.y),hot?C.live:(m.depth<=1?C.hair2:C.hair),hot?1.1:.8);drawn++;
        const h=p.h*s,w=p.w*s,x=X(p.x),y=Y(p.y);
        if(h<2.2){ctx.fillStyle=hot?C.text:C.dim;ctx.fillRect(x,y-.5,Math.max(2,w*.4),1);}
        else{ctx.fillStyle=C.panel;ctx.strokeStyle=hot?C.edgeLive:C.edge;ctx.lineWidth=1;ctx.beginPath();ctx.roundRect(x,y-h/2,w,h,Math.min(6,h/3));ctx.fill();ctx.stroke();
          if(hot){ctx.fillStyle=C.aqua;ctx.fillRect(x+1,y-h/2+Math.min(6,h/4),2,Math.max(1,h-Math.min(12,h/2)))}
          if(h>=11){const fs=clamp(h*.42,9,13);text(m.depth===1?title(label(m.n)):label(m.n),x+10,y+fs*.36,{size:fs,w:m.depth===1?600:400,c:hot?C.text:C.dim,cull:false});
            if(w>120&&m.kids.length)text(m.kids.length+'',x+w-8,y+fs*.36,{size:10,c:C.faint,a:'right',mono:true,cull:false})}
          hit(m.id,x+w/2,y,Math.max(8,Math.min(w/2,40)))}
        if(!m.kids.length)return;
        // merge: a subtree squeezed under ~3px on screen draws one bundle instead of every child
        if((y1-y0)*s<3||h<1){merged+=m.kids.length;const c=pos.get(m.kids[0].id);bez(x+w,y,X(c.x),y,C.hair,.8);return}
        for(const k of m.kids)node(k);
      }
      for(const m of M.root.kids)node(m);
      stats.drawn=drawn;stats.merged=merged;
      // Aqua Core: the vector logo pinned to the core point on the bus (moves and scales with the graph)
      const cx=X(L.core.x),cy=Y(L.core.y),ls=L.logo*s;logoAt={x:cx,y:cy,size:ls};
      ctx.fillStyle=C.bg;ctx.strokeStyle='#30353b';ctx.lineWidth=1;ctx.beginPath();ctx.roundRect(cx-ls*.72,cy-ls*.78,ls*1.44,ls*1.62,Math.min(12,ls*.16));ctx.fill();ctx.stroke();
      AquaLogo.draw(ctx,cx,cy-ls*.06,ls);
      if(ls>40)text('Aqua Core',cx,cy+ls*.66,{size:11,w:600,a:'center',cull:false});
      hit('core',cx,cy,ls*.7);
      // column headings
      const head=(t,x,a)=>text(t,x,Math.max(70,Y(-L.total/2-30)),{size:10,c:C.faint,mono:true,a,cull:false});
      head('REQUESTS',X(40),'left');head('CORE BUS',bx,'center');head('DEPARTMENTS',X(L.colX(1)),'left');if(M.maxDepth>=2)head(M.office.demo?'SUB-DEPARTMENTS':'ROOMS',X(L.colX(2)),'left');if(M.maxDepth>=3)head(M.office.demo?'DEEPER LEVELS':'AGENTS',X(L.colX(3)),'left');
    }

    // =========== STRINGS: Aqua Core at the base, departments fan upward, one string per room / agent ===========
    function layoutStrings(){
      const wAt=d=>d<=1?1:Math.pow(.55,d-1);
      const weight=new Map();(function w(m){let v=m.kids.length?m.kids.reduce((a,k)=>a+w(k),0):wAt(m.depth);v=Math.max(v,wAt(m.depth));weight.set(m.id,v);return v})(M.root);
      const tops=[...M.root.kids].sort((a,b)=>weight.get(b.id)-weight.get(a.id));
      // busiest/biggest in the middle, smaller toward the flanks (a ragged skyline, not a circle)
      const order=[];tops.forEach((t,i)=>{if(i%2)order.unshift(t);else order.push(t)});
      const span=Math.max(1200,tops.length*70),pos=new Map(),levels=[0,120,265,380,465,530,580,620];
      const maxW=Math.max(...order.map(t=>weight.get(t.id)),1),tot=order.reduce((a,t)=>a+Math.sqrt(weight.get(t.id))+.6,0);
      let acc=-span/2;
      order.forEach((t,i)=>{
        const share=(Math.sqrt(weight.get(t.id))+.6)/tot*span,x0=acc,x1=acc+share;acc=x1;
        const centre=order.length>1?1-Math.abs(i-(order.length-1)/2)/((order.length-1)/2):1;
        const lift=.82+.28*centre+.22*Math.sqrt(weight.get(t.id)/maxW);
        (function place(m,a,b,depth){
          const cx=(a+b)/2,k=depth===1?.45:depth===2?.82:1;
          const parent=m.parent?pos.get(m.parent.id):{x:0,y:0};
          const x=depth===1?cx*k:parent?parent.x+(cx-parent.x)*k:cx;
          const lvl=levels[Math.min(depth,levels.length-1)]+(depth>=levels.length?(depth-levels.length+1)*30:0);
          let jitter=0;if(!m.kids.length){let h=0;for(const ch of m.id)h=(h*31+ch.charCodeAt(0))>>>0;jitter=(h%1000)/1000*26}
          pos.set(m.id,{x,y:-(lvl*lift+jitter),a,b,depth});
          if(!m.kids.length)return;
          const tw=m.kids.reduce((s,c)=>s+weight.get(c.id),0);let u=a;
          for(const c of m.kids){const v=(b-a)*weight.get(c.id)/tw;place(c,u+v*.06,u+v*.94,depth+1);u+=v}
        })(t,x0+share*.04,x1-share*.04,1);
      });
      pos.set('core',{x:0,y:0,a:-span/2,b:span/2,depth:0});
      let y0=0;for(const p of pos.values())y0=Math.min(y0,p.y);
      const tipY=new Map();(function tip(m){let v=pos.get(m.id).y;for(const k of m.kids)v=Math.min(v,tip(k));tipY.set(m.id,v);return v})(M.root);
      const bounds={x0:-span/2-60,y0:y0-70,x1:span/2+60,y1:110};
      const cp=(id)=>{const m=M.nodes.get(id),c=pos.get(id),p=pos.get(m.parent?m.parent.id:'core'),dy=c.y-p.y;return [p.x,p.y,p.x,p.y+dy*.55,c.x,c.y-dy*.45,c.x,c.y]};
      return {kind:'strings',pos,tipY,bounds,logo:90,cp,
        subtreeBox(m){const p=pos.get(m.id);return {x0:p.a-20,x1:p.b+20,y0:tipY.get(m.id)-50,y1:p.y+40}},
        edge(childId,t,out){const q=cp(childId),u=1-t;out.x=u*u*u*q[0]+3*u*u*t*q[2]+3*u*t*t*q[4]+t*t*t*q[6];out.y=u*u*u*q[1]+3*u*u*t*q[3]+3*u*t*t*q[5]+t*t*t*q[7];return out}};
    }
    function drawStrings(now){
      const s=shown.s,pos=L.pos;let drawn=0,merged=0;ctx.lineCap='round';
      const tips=[],labels=[];
      const seg=(q,style,w)=>{ctx.beginPath();ctx.moveTo(X(q[0]),Y(q[1]));ctx.bezierCurveTo(X(q[2]),Y(q[3]),X(q[4]),Y(q[5]),X(q[6]),Y(q[7]));ctx.strokeStyle=style;ctx.lineWidth=w;ctx.stroke();drawn++};
      function node(m){
        const p=pos.get(m.id),x0=X(p.a),x1=X(p.b),yt=Y(L.tipY.get(m.id)),yb=Y(m.parent?pos.get(m.parent.id).y:0);
        if(x1<-40||x0>W+40||yt>H+40||yb<-40)return; // whole subtree offscreen
        const lv=level(m.id,now),hot=lv>.05;
        seg(L.cp(m.id),hot?C.live:(m.depth<=1?C.hair2:C.hair),hot?(m.depth<=1?1.3:1):(m.depth<=1?.95:.7));
        const x=X(p.x),y=Y(p.y);
        if(m.depth===1)labels.push({m,x:(x0+x1)/2,y:yt-16,hot,lv});
        else if(m.kids.length&&x1-x0>90)labels.push({m,x,y:y-6,hot,lv,small:true});
        if(!m.kids.length){tips.push({x,y,hot,lv,failed:false});hit(m.id,x,y,6);return}
        hit(m.id,x,y,Math.max(6,Math.min(30,(x1-x0)/3)));
        if(hot)tips.push({x,y,hot:true,lv,fork:true});
        // merge per room/sub-tree when squeezed: a few strings to the subtree's tips instead of every leaf
        const px=x1-x0;
        if(px<Math.max(10,m.kids.length*3)&&m.depth>=1){
          const n=clamp(Math.round(px/3),1,4),ty=L.tipY.get(m.id);merged+=m.leaves;
          for(let i=0;i<n;i++){const tx=p.a+(p.b-p.a)*((i+.5)/n),q=[p.x,p.y,p.x,p.y+(ty-p.y)*.5,tx,ty-(ty-p.y)*.4,tx,ty];seg(q,hot?C.live:C.hair,.7);tips.push({x:X(tx),y:Y(ty),hot:hot&&i===0,lv})}
          return;
        }
        for(const k of m.kids)node(k);
      }
      for(const m of M.root.kids)node(m);
      for(const t of tips){ctx.globalAlpha=1;ctx.fillStyle=t.hot?C.text:'#80868d';ctx.beginPath();ctx.arc(t.x,t.y,t.hot?(t.fork?2.2:1.9):1.15,0,TAU);ctx.fill()}
      stats.drawn=drawn;stats.merged=merged;
      // labels: departments always (collision-culled), deeper ones when there is room
      labels.sort((a,b)=>(b.hot-a.hot)||(a.small-b.small));
      for(const l of labels){const name=l.m.depth===1?title(label(l.m.n)):label(l.m.n);
        if(l.small){text(name,l.x,l.y,{size:10,a:'center',c:l.hot?C.text:C.dim});continue}
        if(text(name,l.x,l.y,{size:12,w:600,a:'center',c:l.hot?C.text:C.dim}))
          text(l.m.kids.length+(M.office.demo?' units':' rooms')+(l.lv>.05?' · active':''),l.x,l.y+14,{size:10,a:'center',c:C.faint,mono:true})}
      const cx=X(0),cy=Y(0),ls=L.logo*s;logoAt={x:cx,y:cy,size:ls};
      AquaLogo.draw(ctx,cx,cy,ls);
      if(ls>36){text('Aqua Core',cx,cy+ls*.6,{size:12,w:600,a:'center',cull:false});text((M.office.demo?'demo data · ':'')+runs.length+' runs in journal',cx,cy+ls*.6+15,{size:10,a:'center',c:C.faint,mono:true,cull:false})}
      hit('core',cx,cy,ls*.6);
    }

    // ---------- particles: interpolated every frame along the view's own edges ----------
    const tmp={x:0,y:0};
    function routeOf(p){const a=chain(M,p.from),b=chain(M,p.to);let i=0;while(i<a.length&&i<b.length&&a[i]===b[i])i++;
      const up=a.slice(i).reverse().map(id=>({id,rev:true})),down=b.slice(i).map(id=>({id,rev:false}));return up.concat(down)}
    function drawParticles(now){
      let alive=0;
      for(let i=particles.length-1;i>=0;i--){
        const p=particles[i],u=(now-p.t0)/p.dur;if(u>=1){particles.splice(i,1);continue}
        if(!p.route)p.route=routeOf(p);if(!p.route.length){particles.splice(i,1);continue}
        alive++;const n=p.route.length,e=easeInOut(u);
        const at=t=>{const f=clamp(t,0,.9999)*n,k=Math.floor(f),r=p.route[k];L.edge(r.id,r.rev?1-(f-k):f-k,tmp);return tmp};
        ctx.beginPath();for(let j=4;j>=0;j--){const q=at(e-j*.018);const x=X(q.x),y=Y(q.y);if(j===4)ctx.moveTo(x,y);else ctx.lineTo(x,y)}
        const col=p.failed?C.sand:p.kind==='file'?C.text:C.aqua;
        ctx.strokeStyle=col;ctx.globalAlpha=.45;ctx.lineWidth=1.2;ctx.stroke();ctx.globalAlpha=1;
        const q=at(e);ctx.fillStyle=col;ctx.beginPath();ctx.arc(X(q.x),Y(q.y),p.kind==='file'?1.6:2.2,0,TAU);ctx.fill();
      }
      stats.particles=alive;
    }
    // ---------- loop (runs only while an extra view is showing) ----------
    function tick(now){
      frame=requestAnimationFrame(tick);
      const dt=Math.min(100,now-(last||now));last=now;
      ft[fi=(fi+1)%90]=dt;fc=Math.min(90,fc+1);
      if(flow.office()!==officeRef)rebuild();
      size();
      if(!L||(L.kind==='flow'&&L.kindsKey!==runs.length&&!drag)){const fresh=!L;L=view==='flow'?layoutFlow():layoutStrings();
        if(L.kind==='flow'){L.subtreeBoxCache=new Map();for(const m of M.nodes.values())if(m.kids.length&&m!==M.root)L.subtreeBoxCache.set(m.id,L.subtreeBox(m))}
        if(fresh)fit(false);else computeFit();}
      // eased camera: frame-rate independent exponential smoothing; zoom eases in log space (no stepping)
      const k=1-Math.exp(-dt/85);
      const ls=Math.log(shown.s),lt=Math.log(cam.s);
      shown.s=Math.abs(lt-ls)<1e-4?cam.s:Math.exp(ls+(lt-ls)*k);
      shown.x=Math.abs(cam.x-shown.x)<.05?cam.x:shown.x+(cam.x-shown.x)*k;
      shown.y=Math.abs(cam.y-shown.y)<.05?cam.y:shown.y+(cam.y-shown.y)*k;
      const t0=performance.now();
      ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle=C.bg;ctx.fillRect(0,0,canvas.width,canvas.height);ctx.setTransform(dpr,0,0,dpr,0,0);
      hits.clear();grid=new Set();
      // keep the toolbar/HUD areas free of labels
      free(W/2-260,0,520,64);
      if(view==='flow')drawFlow(now);else drawStrings(now);
      drawParticles(now);
      stats.draw_ms=performance.now()-t0;stats.frames++;
      let sum=0;for(let j=0;j<fc;j++)sum+=ft[j];stats.fps=fc?1000/(sum/fc):0;
      stats.nodes=M.nodes.size;stats.zoom=shown.s/(fitCam.s||1);
      flow.report({fps:stats.fps,particles:stats.particles,view:VIEWS.find(v=>v[0]===view)[1]});
    }
    const CAPTION={classic:'Classic · radial map',flow:'Flow · requests → Aqua Core → departments → rooms → agents',strings:'Strings · Aqua Core → departments → rooms → agents'};
    function set(v,{save=true}={}){
      if(!VIEWS.some(x=>x[0]===v))v='classic';
      view=v;stats.view=v;if(save)remember(v);
      for(const [k] of VIEWS){buttons[k].setAttribute('aria-pressed',String(k===v));buttons[k].classList.toggle('on',k===v)}
      const alt=v!=='classic';
      viewport.classList.toggle('alt-view',alt);stage.classList.toggle('alt-view-active',alt);
      viewport.dataset.netView=v;caption.textContent=CAPTION[v]+(M&&M.office.demo?' · DEMO data':'');
      canvas.hidden=!alt;zoomBox.hidden=!alt;
      canvas.setAttribute('aria-label',CAPTION[v]+'. Scroll to zoom, drag to pan, click a department to drill in, double-click to fit.');
      flow.setPaused(alt);
      cancelAnimationFrame(frame);frame=0;particles.length=0;
      if(alt){if(flow.office()!==officeRef||!M)rebuild();L=null;last=0;frame=requestAnimationFrame(tick)}
      else flow.report(null);
    }
    rebuild();
    set(stored(),{save:false});
    return {set,get view(){return view},stats:()=>{const b=canvas.getBoundingClientRect();return {...stats,camera:{...shown},fit:fitCam.s,demo:!!(M&&M.office.demo),logo:logoAt&&{x:b.left+logoAt.x,y:b.top+logoAt.y,size:logoAt.size}}},
      fit:()=>fit(true),zoom:zoomBy,zoomAt,flyTo,
      destroy(){stopped=true;cancelAnimationFrame(frame);unsub();bar.remove();canvas.remove();stage.classList.remove('alt-view-active')}};
  }
  return {mount,VIEWS,KEY};
})();

'use strict';
// Live Aqua Core network renderer. One canvas, one requestAnimationFrame loop, no DOM per particle.
// Particles come from real /core "activity" events (see core/activity.py for the schema).
// Demo mode injects clearly labelled synthetic events through the same pipeline.
const AquaFlow=(()=>{
  const TAU=Math.PI*2;
  const NEON={intelligence:'#00e5ff',research:'#4d7cff',design:'#b45cff',engineering:'#3dff8b',
    quality:'#ffc23d',debug:'#ff4d6d',operations:'#ff8a2a',security:'#ff4fd8',tools:'#a6ff3d',
    documents:'#5cf2d6',creation:'#ff6fa8',knowledge:'#9b8cff',core:'#3ff6ff'};
  function soften(hex){
    let r=parseInt(hex.slice(1,3),16)/255,g=parseInt(hex.slice(3,5),16)/255,b=parseInt(hex.slice(5,7),16)/255;
    const mx=Math.max(r,g,b),mn=Math.min(r,g,b);let h=0,sat=0,l=(mx+mn)/2;
    if(mx!==mn){const d=mx-mn;sat=l>.5?d/(2-mx-mn):d/(mx+mn);h=mx===r?(g-b)/d+(g<b?6:0):mx===g?(b-r)/d+2:(r-g)/d+4;h/=6}
    sat*=.87;l*=.92;
    const q=l<.5?l*(1+sat):l+sat-l*sat,pp=2*l-q;
    const f=t=>{t=(t+1)%1;const v=t<1/6?pp+(q-pp)*6*t:t<.5?q:t<2/3?pp+(q-pp)*(2/3-t)*6:pp;return Math.round(v*255).toString(16).padStart(2,'0')};
    return '#'+f(h+1/3)+f(h)+f(h-1/3);
  }
  for(const k of Object.keys(NEON))NEON[k]=soften(NEON[k]);
  // v3 calm palette: monochrome silver structure, one muted aqua accent (Aqua Core + live work), muted sand for failures.
  const SILVER='#b3bac2',AQUA='#4cbcc8',SAND='#c4a26b',PAPER='#dde1e5';
  for(const k of Object.keys(NEON))NEON[k]=SILVER;NEON.core=AQUA;
  const MAGENTA=SILVER,ORANGE=SILVER,CYAN=AQUA;
  function mix(a,b,t){const c=i=>Math.round(parseInt(a.slice(i,i+2),16)*(1-t)+parseInt(b.slice(i,i+2),16)*t).toString(16).padStart(2,'0');return '#'+c(1)+c(3)+c(5)}
  // Any department not in NEON (new ones from the registry, demo hierarchy) gets a stable neon hue from its id.
  const EXTRA=['#38e8ff','#ff5ec4','#a57bff','#ffb53d','#7dff5a','#ff7a45','#4f8bff','#3dffc8','#ff4f7a','#d6ff3d','#c46bff','#5cd6ff'].map(()=>SILVER);
  const hashed=new Map();
  function color(dept){
    if(NEON[dept])return NEON[dept];
    if(!dept)return NEON.core;
    let c=hashed.get(dept);
    if(!c){let h=0;for(const ch of String(dept))h=(h*31+ch.charCodeAt(0))>>>0;c=EXTRA[h%EXTRA.length];hashed.set(dept,c)}
    return c;
  }
  const clamp=(v,a,b)=>v<a?a:v>b?b:v;
  const smooth=(a,b,v)=>{const t=clamp((v-a)/(b-a),0,1);return t*t*(3-2*t)};
  const easeOutExpo=t=>t>=1?1:1-Math.pow(2,-10*t);
  const easeInOut=t=>.5-.5*Math.cos(Math.PI*clamp(t,0,1));
  const pad=(n,l=2)=>String(n).padStart(l,'0');
  function clock(ms){const d=new Date(ms);return pad(d.getHours())+':'+pad(d.getMinutes())+':'+pad(d.getSeconds())+'.'+pad(d.getMilliseconds(),3)}
  function bytes(n){return n==null?'':n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KB':(n/1048576).toFixed(1)+' MB'}
  // Dot sprites, one per colour: a crisp anti-aliased disc (no glow, no gradient, normal blending).
  const sprites=new Map();
  function sprite(hex,hot){
    const key=hex+(hot?'h':'');
    let c=sprites.get(key);
    if(c)return c;
    c=document.createElement('canvas');c.width=c.height=64;
    const g=c.getContext('2d');g.fillStyle=hex;g.beginPath();g.arc(32,32,9,0,Math.PI*2);g.fill();
    sprites.set(key,c);return c;
  }
  function cubic(p,t,out){
    const u=1-t,a=u*u*u,b=3*u*u*t,c=3*u*t*t,d=t*t*t;
    out.x=a*p[0]+b*p[2]+c*p[4]+d*p[6];out.y=a*p[1]+b*p[3]+c*p[5]+d*p[7];return out;
  }
  function split(p,t){ // left part of a cubic, for draw-in animation
    const l=(a,b)=>a+(b-a)*t;
    const x01=l(p[0],p[2]),y01=l(p[1],p[3]),x12=l(p[2],p[4]),y12=l(p[3],p[5]),x23=l(p[4],p[6]),y23=l(p[5],p[7]);
    const xa=l(x01,x12),ya=l(y01,y12),xb=l(x12,x23),yb=l(y12,y23);
    return [p[0],p[1],x01,y01,xa,ya,l(xa,xb),l(ya,yb)];
  }
  function mount(viewport,opts){
    const {office:liveOffice,getView,onClear=()=>{},source=null,reduced=matchMedia('(prefers-reduced-motion: reduce)')}=opts;
    let office=liveOffice,departments=office.children('core');
    // top-level ancestor (a department hanging off Aqua Core) of any node at any depth
    const topCache=new Map();
    function topOf(id){
      if(!id||id==='core')return 'core';
      let t=topCache.get(id);if(t)return t;
      let n=office.get(id);
      while(n&&n.parentId&&n.parentId!=='core')n=office.get(n.parentId);
      t=n&&n.parentId==='core'?n.id:'core';topCache.set(id,t);return t;
    }
    const C=id=>color(topOf(id));
    // on-screen node size (in "fit" pixels): majors largest, each level down smaller
    // denser trees (hundreds of departments) draw every node smaller, so zoom reveals them instead of clutter
    let density=1;
    const measureDensity=()=>{let d=0;for(const n of office.rooms)if(n.kind==='Department')d++;density=clamp(Math.sqrt(40/Math.max(1,d)),.3,1)};
    function nodeSize(n,depth){
      if(n.kind==='Department')return depth<=1?14:Math.max(2.5,9*Math.pow(.72,depth-2)*density);
      return (n.kind==='Station'?2:3.2)*density;
    }
    const canvas=document.createElement('canvas');
    canvas.className='flow-canvas';canvas.setAttribute('aria-hidden','true');
    const cache=document.createElement('canvas'),cctx=cache.getContext('2d');
    cache.className='flow-canvas static';cache.setAttribute('aria-hidden','true');
    const ctx=canvas.getContext('2d');
    // Lit-thread glow is soft by nature, so it renders at half resolution on its own layer.
    const glow=document.createElement('canvas'),gctx=glow.getContext('2d');
    glow.className='flow-canvas glow';glow.setAttribute('aria-hidden','true');
    viewport.prepend(cache,glow,canvas);
    const el=(tag,cls,txt)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(txt!=null)e.textContent=txt;return e};
    // HUD, console, focus panel and demo badge are overlays outside the camera world.
    const hud={};
    const corners={tl:el('div','flow-hud tl'),tr:el('div','flow-hud tr'),bl:el('div','flow-hud bl'),br:el('div','flow-hud br')};
    function cell(corner,key,label){const box=el('div','hud-cell');box.append(el('span','',label));hud[key]=el('strong','','—');box.append(hud[key]);corners[corner].append(box)}
    cell('tl','feed','LIVE FEED');cell('tl','source','SOURCE');
    cell('tr','time','SYSTEM TIME');cell('tr','runs','ACTIVE RUNS');
    cell('bl','samples','SAMPLES PROCESSED');cell('bl','threads','ACTIVE THREADS');
    cell('br','fps','FPS');cell('br','particles','IN FLIGHT');
    const badge=el('div','flow-demo-badge','DEMO · simulated load');badge.hidden=true;badge.setAttribute('role','status');
    const consoleBox=el('section','flow-console');consoleBox.setAttribute('aria-label','Live event console');
    const consoleHead=el('div','flow-console-head');
    const consoleTitle=el('span','','EVENT CONSOLE · agent and file hops');
    const consoleToggle=el('button','','Hide');consoleToggle.type='button';
    consoleToggle.onclick=()=>{const collapsed=consoleBox.classList.toggle('collapsed');consoleToggle.textContent=collapsed?'Show':'Hide';viewport.classList.toggle('console-collapsed',collapsed)};
    consoleHead.append(consoleTitle,consoleToggle);
    const lines=el('div','flow-lines');lines.setAttribute('role','log');lines.setAttribute('aria-live','off');
    consoleBox.append(consoleHead,lines);
    const panel=el('aside','flow-focus');panel.hidden=true;panel.setAttribute('aria-label','Focus details');
    viewport.append(corners.tl,corners.tr,corners.bl,corners.br,badge,panel);
    (viewport.parentElement||viewport).append(consoleBox);
    // Short windows start with the console folded so the map keeps its room; one click opens it.
    if(viewport.classList.contains('console-collapsed')){consoleBox.classList.add('collapsed');consoleToggle.textContent='Show'}
    for(const box of [consoleBox,panel,badge])for(const type of ['pointerdown','wheel','click'])box.addEventListener(type,e=>e.stopPropagation(),{passive:type!=='wheel'});
    // ---- geometry ----
    let geo=null,geoFor=null,threadVersion=0;
    const lanes=new Map(); // dept -> Set of busy fiber indices
    const fibers=new Map(); // key -> {dept,k,born,lastUsed}
    const BASE_FIBERS=2; // an idle department keeps just two quiet static strings
    const born=performance.now();
    function build(positions){
      const core=positions.get('core');
      const R=56/(getView().fit||1); // Aqua Core is the big central hub
      const list=departments.filter(d=>positions.get(d.id)).map(d=>{const p=positions.get(d.id);return {d,ang:Math.atan2(p.y-core.y,p.x-core.x)}}).sort((a,b)=>a.ang-b.ang);
      const seg=new Map();
      list.forEach((item,i)=>{
        const prev=list[(i+list.length-1)%list.length].ang,next=list[(i+1)%list.length].ang;
        let a0=(item.ang+(prev>item.ang?prev-TAU:prev))/2,a1=(item.ang+(next<item.ang?next+TAU:next))/2;
        if(list.length===1){a0=item.ang-Math.PI;a1=item.ang+Math.PI}
        const gap=Math.min(.045,(a1-a0)*.15);seg.set(item.d.id,{a0:a0+gap,a1:a1-gap,mid:(a0+a1)/2});
      });
      geo={core,R,seg,positions,trunks:new Map(),branches:new Map(),version:(geo?.version||0)+1};
      geoFor=positions;
    }
    function trunk(dept,k){
      const key=dept+'#'+k;
      let s=geo.trunks.get(key);
      if(s)return s;
      const c=geo.core,d=geo.positions.get(dept),g=geo.seg.get(dept);
      if(!d||!g)return null;
      // golden-ratio offsets give every strand its own path: they leave the ring spread out,
      // diverge through the middle and converge again on the department like "data strings".
      const off=k===0?0:((k*.6180339887)%1)*2-1,j2=k===0?0:((k*.7548776662)%1)*2-1;
      const half=(g.a1-g.a0)/2;
      const a=g.mid+off*half*.9;
      const x0=c.x+geo.R*Math.cos(a),y0=c.y+geo.R*Math.sin(a);
      const side=d.x>=c.x?1:-1,dx=Math.max(60,Math.abs(d.x-c.x)),span=Math.hypot(d.x-c.x,d.y-c.y);
      s={key:'t:'+key,dept,room:dept,p:[x0,y0,
        c.x+side*(geo.R+dx*(.3+j2*.06)),c.y+(y0-c.y)*.9+(d.y-c.y)*.15+off*span*.1,
        d.x-side*dx*(.32-j2*.05),d.y+off*span*.13+j2*span*.04,d.x,d.y],z0:0,z1:.5,k};
      s.len=Math.hypot(d.x-x0,d.y-y0)*1.15;
      geo.trunks.set(key,s);return s;
    }
    function branch(id,k=0){
      const key=k?id+'#'+k:id;
      let s=geo.branches.get(key);
      if(s)return s;
      const node=office.get(id),parent=node&&office.get(node.parentId);
      if(!node||!parent||parent.id==='core')return null;
      const a=geo.positions.get(parent.id),b=geo.positions.get(id),c=geo.core;
      if(!a||!b)return null;
      const station=node.kind==='Station';
      const ux=a.x-c.x,uy=a.y-c.y,ul=Math.hypot(ux,uy)||1,d=Math.hypot(b.x-a.x,b.y-a.y);
      const ox=station?0:ux/ul*d*.45,oy=station?0:uy/ul*d*.45;
      const jx=k?(((k*.6180339887)%1)*2-1)*d*.22:0,jy=k?(((k*.7548776662)%1)*2-1)*d*.22:0;
      const p1x=a.x+ox+jx,p1y=a.y+oy+jy;
      s={key:'b:'+key,dept:topOf(id),room:id,p:[a.x,a.y,p1x,p1y,b.x+(p1x-b.x)*.4-jy*.3,b.y+(p1y-b.y)*.4+jx*.3,b.x,b.y],z0:station?1:.5,z1:station?1.3:1,len:d*1.1,k};
      geo.branches.set(key,s);return s;
    }
    const rev=s=>({key:s.key,dept:s.dept,room:s.room,p:[s.p[6],s.p[7],s.p[4],s.p[5],s.p[2],s.p[3],s.p[0],s.p[1]],z0:s.z1,z1:s.z0,len:s.len,k:s.k});
    function resolve(id){
      if(!id||id==='core')return 'core';
      if(office.get(id))return id;
      const dept=String(id).split('.')[0];
      return office.get(dept)?dept:'core';
    }
    function chain(id,k){
      const out=[];
      let node=office.get(id);
      while(node&&node.parentId&&node.parentId!=='core'){const b=branch(node.id);if(b)out.unshift(b);node=office.get(node.parentId)}
      if(node&&node.parentId==='core'){const t=trunk(node.id,k);if(t)out.unshift(t)}
      return out;
    }
    function route(from,to,k){
      from=resolve(from);to=resolve(to);
      if(from===to)return [];
      if(from==='core')return chain(to,k);
      if(to==='core')return chain(from,k).reverse().map(rev);
      const a=chain(from,k),b=chain(to,k);
      let i=0;
      while(i<a.length&&i<b.length&&a[i].key===b[i].key)i++;
      if(i>0&&i<=a.length&&i<=b.length){
        // same department: hop through the department hub instead of Aqua Core
        return a.slice(i).reverse().map(rev).concat(b.slice(i));
      }
      return a.reverse().map(rev).concat(b);
    }
    function lane(dept){
      let set=lanes.get(dept);if(!set)lanes.set(dept,set=new Set());
      let k=0;while(set.has(k))k++;
      set.add(k);
      if(k>=BASE_FIBERS){
        const key=dept+'#'+k;
        if(!fibers.has(key)){fibers.set(key,{dept,k,born:performance.now(),lastUsed:performance.now()})}
        else fibers.get(key).lastUsed=performance.now();
      }
      return k;
    }
    const release=(dept,k)=>{lanes.get(dept)?.delete(k);const f=fibers.get(dept+'#'+k);if(f)f.lastUsed=performance.now()};
    // ---- state ----
    const particles=[];
    const residents=new Map();
    const bursts=[];
    const heat=new Map(); // segment key -> {seg, value}
    const counters=new Map();
    let samples=0,realSamples=0,demo=false,focus=null,cursor=0,activeRuns=0,feedState='connecting';
    const runsSeen=new Map();
    const finished=new Set(); // agents whose real work already ended (events can overtake slower particles)
    function count(id,field){
      for(let n=office.get(resolve(id));n;n=office.get(n.parentId)){
        let c=counters.get(n.id);if(!c)counters.set(n.id,c={ai:0,ao:0,fi:0,fo:0});c[field]++;
        if(n.id==='core')break;
      }
    }
    // ---- activity: how many strings each level shows comes only from journal events ----
    const HALF=45000,LEAF_LIFE=150000,LEAF_CAP=18;
    const act=new Map(); // node id -> {v,t} activity, halves every 45 s without new events
    const leaves=new Map(); // room/department id -> Map(key -> leaf)
    function level(id,now){const a=act.get(id);return a?a.v*Math.pow(.5,Math.max(0,now-a.t)/HALF):0}
    function bump(id,at){
      for(let n=office.get(resolve(id));n&&n.id!=='core';n=office.get(n.parentId)){
        let a=act.get(n.id);if(!a)act.set(n.id,a={v:0,t:at});
        a.v=a.v*Math.pow(.5,Math.max(0,at-a.t)/HALF)+1;a.t=Math.max(a.t,at);
      }
    }
    function leaf(id,kind,key,label,sub,status,at){
      id=resolve(id);if(id==='core')return;
      let m=leaves.get(id);if(!m)leaves.set(id,m=new Map());
      let l=m.get(key);
      if(!l){
        if(m.size>=LEAF_CAP){let old=null;for(const x of m.values())if(!old||x.t<old.t)old=x;m.delete(old.key)}
        const used=new Set([...m.values()].map(x=>x.slot));let slot=0;while(used.has(slot))slot++;
        m.set(key,l={key,kind,slot,room:id,t:at});
      }
      Object.assign(l,{label,sub:sub||l.sub||'',status:status||l.status||'',t:Math.max(l.t,at)});
      if(kind==='task')l.running=status==='running';
    }
    function leafStatus(agent,status){for(const m of leaves.values()){const l=m.get('a:'+agent);if(l){l.status=status;l.running=false}}}
    // String counts per level, recomputed a few times a second from the decaying activity.
    let structKey='',lastStruct=-1e9;
    const struct={trunk:new Map(),room:new Map(),leaves:[],total:0};
    let leafVisible=false; // leaves only change the cached picture when the zoom shows them
    function updateStruct(now){
      lastStruct=now;
      const parts=[];let total=0;
      struct.trunk.clear();struct.room.clear();struct.leaves.length=0;
      for(const d of departments){const n=BASE_FIBERS+Math.min(34,Math.round(level(d.id,now)*2.5));struct.trunk.set(d.id,n);parts.push(n);total+=n}
      for(const n of office.rooms){
        if(n.id==='core'||n.parentId==='core')continue;
        const lv=level(n.id,now);let c=lv<.2?0:Math.min(12,1+Math.round(lv*2));
        if(n.kind==='Department')c=Math.max(1,c);
        if(c){struct.room.set(n.id,c);parts.push(n.id+':'+c);total+=c}
      }
      for(const [id,m] of leaves){
        for(const l of m.values()){
          const age=now-l.t;
          let f=l.running&&age<300000?1:1-smooth(LEAF_LIFE*.35,LEAF_LIFE,l.running?age-300000+LEAF_LIFE*.35:age);
          f=Math.round(f*10)/10;
          if(f<=0){m.delete(l.key);continue}
          l.fade=f;struct.leaves.push(l);if(leafVisible)parts.push(l.key+f+l.status);total++;
        }
        if(!m.size)leaves.delete(id);
      }
      struct.total=total;
      const k=parts.join(',');if(k!==structKey){structKey=k;threadVersion++}
    }
    function nodesOf(id){const set=new Set();for(let n=office.get(resolve(id));n;n=office.get(n.parentId))set.add(n.id);return set}
    function name(id){const n=office.get(resolve(id));if(!n)return 'Aqua Core';if(n.id==='core')return 'Aqua Core';const p=office.get(n.parentId);return p&&p.id!=='core'?(p.kind==='Department'?p.label:p.name)+'/'+n.name:n.label}
    function spawn(kind,e,demoFlag){
      if(paused)return; // another view is showing: it draws its own particles from the same events
      const from=resolve(e.from?.room||e.from?.dept),to=resolve(e.to?.room||e.to?.dept);
      if(from===to)return;
      const fromDept=topOf(from),toDept=topOf(to);
      const agentDept=kind==='agent'?(to==='core'?fromDept:toDept):(from==='core'?toDept:fromDept);
      let k=0,laneDept=null;
      if(kind==='agent'&&agentDept!=='core'){laneDept=agentDept;k=lane(agentDept)}
      else k=(e.seq||samples)%BASE_FIBERS;
      const path=route(from,to,k);
      if(!path.length){if(laneDept)release(laneDept,k);return}
      const lens=[];let total=0;for(const s of path){total+=s.len;lens.push(total)}
      const tone=kind==='agent'?AQUA:PAPER; // live work = the one aqua accent; files = plain light dots
      const dur=clamp(total*(kind==='agent'?5.2:4.2),900,kind==='agent'?3200:2600)*(0.85+Math.random()*.3);
      const nodes=nodesOf(from);for(const n of nodesOf(to))nodes.add(n);
      particles.push({kind,path,lens,total,t0:performance.now(),dur,tone,demo:demoFlag,agent:e.agent||'',file:e.file||'',status:e.status||'',
        role:e.role||'',detail:e.detail||'',run:e.run||'',from,to,nodes,laneDept,k,b:e.bytes});
      for(const s of path){let h=heat.get(s.key);if(!h)heat.set(s.key,h={seg:s,value:0});h.seg=s;h.value=1}
    }
    function ingest(e,demoFlag){
      samples++;if(!demoFlag)realSamples++;
      const from=resolve(e.from?.room||e.from?.dept),to=resolve(e.to?.room||e.to?.dept);
      // when it really happened, on the performance clock (history arrives already faded)
      const at=performance.now()-Math.max(0,Date.now()-(e.ts||0)*1000);
      if(e.type==='agent_move'){
        bump(to,at);if(from!=='core')bump(from,at);
        if(to!=='core')leaf(to,'task','a:'+e.agent,e.agent,e.detail||e.role,e.status||'running',at);
        else leafStatus(e.agent,e.status||'complete');
      }else if(e.type==='step_start'){bump(to,at);leaf(to,'task','a:'+e.agent,e.agent||e.detail,e.role,'running',at)}
      else if(e.type==='step_end')leafStatus(e.agent,e.status);
      else if(e.type==='file_move'){
        bump(from,at);bump(to,at);
        if(from!=='core')leaf(from,'file','f:'+e.file,e.file,'→ '+name(to),e.status||'sent',at);
        if(to!=='core')leaf(to,'file','f:'+e.file,e.file,'← '+name(from),e.status||'received',at);
      }else if(e.type==='error'){bump(to,at);leaf(to,'task','a:'+(e.agent||'error'),e.agent||'error',e.detail,'failed',at)}
      if(e.run&&!demoFlag){
        if(e.type==='run_start')runsSeen.set(e.run,true);
        if(e.type==='run_end')runsSeen.delete(e.run);
      }
      if(e.type==='agent_move'){
        count(from,'ao');count(to,'ai');
        if(to==='core'||e.status==='complete'){finished.add(e.agent);if(finished.size>20000)finished.clear()}
        if(e.live!==false)spawn('agent',e,demoFlag);
      }
      else if(e.type==='file_move'){count(from,'fo');count(to,'fi');if(e.live!==false)spawn('file',e,demoFlag)}
      else if(e.type==='step_end'){finished.add(e.agent);const r=residents.get(e.agent);if(r){r.status=e.status;r.ms=e.ms}}
      else if(e.type==='error'){
        // failures travel to the Debugging department as a red agent comet
        if(e.live!==false){if(from!==to)spawn('agent',{...e,status:'complete'},demoFlag);burst(geo?.positions.get(to)||geo?.core,SAND,1.4)}
      }
      log(e,demoFlag,from,to);
      recent.push({e,demoFlag,from,to});if(recent.length>800)recent.splice(0,recent.length-600);
      for(const fn of listeners){try{fn(e,demoFlag,from,to)}catch(err){console.warn(err)}}
    }
    const listeners=new Set(),recent=[];let paused=false,external=null;
    // ---- console ----
    const queue=[];let dropped=0,lastFlush=0;
    function log(e,demoFlag,from,to){
      if(queue.length>400){dropped++;return}
      queue.push({e,demoFlag,from,to});
    }
    function flushConsole(){
      if(!queue.length&&!dropped)return;
      const stick=lines.scrollHeight-lines.scrollTop-lines.clientHeight<24;
      const frag=document.createDocumentFragment();
      let n=0;
      while(queue.length&&n<24){
        const {e,demoFlag,from,to}=queue.shift();n++;
        const row=el('div','flow-line'+(demoFlag?' demo':''));
        const dept=topOf(e.type==='file_move'&&from!=='core'?from:to!=='core'?to:from);
        row.style.setProperty('--tone',color(dept));
        row.append(el('time','',clock(e.ts*1000)),el('b','',demoFlag?'DEMO':'LIVE'),el('em','',e.type.replace('_',' ')));
        let txt;
        if(e.type==='agent_move')txt='agent '+e.agent+' '+name(from)+' → '+name(to)+(e.detail?'  · '+e.detail:'');
        else if(e.type==='file_move')txt='file '+e.file+(e.bytes!=null?' ('+bytes(e.bytes)+')':'')+' '+name(from)+' → '+name(to);
        else if(e.type==='step_end')txt=(e.agent||e.detail)+' '+e.status+(e.ms!=null?' · '+e.ms+' ms':'')+' @ '+name(from);
        else if(e.type==='step_start')txt=(e.agent||e.detail)+' started @ '+name(to)+(e.role?' · '+e.role:'');
        else if(e.type==='error')txt='error '+(e.run?e.run.slice(0,8)+' ':'')+name(from)+' → '+name(to)+(e.detail?' · '+e.detail:'');
        else txt=(e.run?'run '+e.run.slice(0,8)+' ':'')+e.status+(e.detail?' · '+e.detail:'');
        row.append(el('span','',txt));
        frag.append(row);
      }
      if(!queue.length&&dropped){const row=el('div','flow-line more','… '+dropped+' more hops (console throttled; all are drawn)');frag.append(row);dropped=0}
      lines.append(frag);
      while(lines.childElementCount>260)lines.firstElementChild.remove();
      if(stick)lines.scrollTop=lines.scrollHeight;
    }
    // ---- bursts ----
    function burst(p,tone,size=1){
      if(!p)return;
      let b=bursts.find(b=>!b.alive);
      if(!b){if(bursts.length>500)return;b={};bursts.push(b)}
      Object.assign(b,{alive:true,x:p.x,y:p.y,t0:performance.now(),tone,size});
    }
    // ---- polling real events ----
    let timer=0,stopped=false,polling=false;
    async function poll(){
      if(stopped||!source||demo)return;
      polling=true;
      try{
        const data=await source(cursor);
        if(stopped||demo){polling=false;return}
        if(data&&Array.isArray(data.events)){
          const first=cursor===0,now=Date.now()/1000;
          for(const e of data.events){
            if(e.seq<=cursor)continue;
            if(first&&now-e.ts>20)e.live=false; // history: console only
            if(historyBefore&&e.ts<historyBefore)e.live=false; // happened while demo was showing: console only
            ingest(e,false);
          }
          cursor=Math.max(cursor,data.cursor||0);
          activeRuns=data.active||0;feedState='live';
        }
      }catch(err){feedState=/Unlock|locked/i.test(err.message)?'locked':'offline'}
      polling=false;
      if(!stopped&&!demo)timer=setTimeout(poll,feedState==='live'?450:2500);
    }
    if(source)poll();else feedState='no launcher';
    // ---- demo generator ----
    let roomList=office.rooms.filter(r=>r.kind==='Room');
    // DEMO ONLY: a large synthetic hierarchy (200+ departments and sub-departments, any depth) to prove the
    // layout scales. It never appears in live mode; the badge says DEMO while it is shown.
    let demoTree=null,demoPos=null,demoFor=null;
    function makeDemoTree(){
      const nodes=[],by=new Map(),kids=new Map();
      const add=(id,name,parentId,kind)=>{const n={id,name,label:name,parentId,kind,department:null,sortOrder:nodes.length};nodes.push(n);by.set(id,n);kids.set(id,[]);if(parentId!=null)kids.get(parentId).push(n);return n};
      add('core','Aqua Core',null,'Core');
      const tops=['Finance & Markets','Life & World Services','Specialist Domains','Media & Language Studio','Intelligence','Research','Design','Engineering','Quality','Debugging','Operations','Security','Integrations','Documents','Creation','Knowledge','Legal','Health','Education','Science Lab','Data Platform','Growth','Support Desk','Robotics'];
      const subs=['Analysis','Review','Planning','Ingest','Modeling','Reporting','Verification','Delivery','Sourcing','Synthesis'];
      const rooms=['Intake','Drafting','Checks','Archive','Tooling','Handoff'];
      tops.forEach((name,i)=>{
        const top=add('demo-'+i,name,'core','Department');top.department=top.id;
        const ns=3+(i*7)%4;
        for(let j=0;j<ns;j++){
          const sub=add(top.id+'.s'+j,subs[(i+j)%subs.length],top.id,'Department');sub.department=top.id;
          const nss=(i+j)%3;
          for(let k=0;k<nss;k++){
            const ss=add(sub.id+'.d'+k,subs[(i+j+k+3)%subs.length]+' '+(k+1),sub.id,'Department');ss.department=top.id;
            for(let m=0;m<3;m++){const r=add(ss.id+'.r'+m,rooms[(j+k+m)%rooms.length],ss.id,'Room');r.department=top.id}
          }
          for(let m=0;m<2+(i+j)%3;m++){const r=add(sub.id+'.r'+m,rooms[(i+m)%rooms.length],sub.id,'Room');r.department=top.id}
        }
      });
      return {rooms:nodes,get:id=>by.get(id),children:id=>kids.get(id)||[],demo:true,
        departments:nodes.filter(n=>n.kind==='Department').length};
    }
    function demoPositions(live){
      if(demoFor===live&&demoPos)return demoPos;
      const core=live.get('core');let ry=1,rx=1;
      for(const p of live.values()){ry=Math.max(ry,Math.abs(p.y-core.y));rx=Math.max(rx,Math.abs(p.x-core.x))}
      // same footprint as the live map: outer ring (depth 4) lands on the live map's extent
      const R1=Math.min(ry,rx/1.25)/1.62;
      demoPos=OfficeMap.radialTree('core',id=>demoTree.children(id),core.x,core.y,R1,{sx:1.25,start:-Math.PI/2});
      demoFor=live;return demoPos;
    }
    function useTree(t){
      office=t;departments=office.children('core');topCache.clear();measureDensity();
      roomList=office.rooms.filter(r=>r.kind==='Room');
      geoFor=null;lanes.clear();fibers.clear();
      viewport.classList.toggle('demo-tree',!!t.demo);
    }
    const fileNames=['plan.md','report.md','brief.json','dataset.csv','patch.diff','notes.txt','summary.md','tests.py','chart.svg','sources.bib','spec.yaml','index.html','audit.log','model.out'];
    let demoSeq=0,demoAgents=[],nextFile=0,nextAgent=0,demoSince=0,historyBefore=0;
    const pick=a=>a[Math.random()*a.length|0];
    function demoTick(now){
      if(!demo)return;
      const ts=Date.now()/1000;
      while(nextAgent<now&&demoAgents.length<170){
        const room=pick(roomList),id='demo-agent-'+(++demoSeq);
        demoAgents.push({id,room:room.id,until:now+2500+Math.random()*6000});
        ingest({seq:0,ts,type:'agent_move',agent:id,role:room.name+' worker',from:{dept:'core',room:'core'},to:{dept:room.department,room:room.id},status:'running',detail:pick(['draft','analyze','verify','summarize','index','render','review'])+' step '+(1+demoSeq%6)},true);
        nextAgent=now+14;
      }
      demoAgents=demoAgents.filter(a=>{
        if(a.until>now)return true;
        const r=office.get(a.room);
        ingest({seq:0,ts,type:'agent_move',agent:a.id,role:r.name+' worker',from:{dept:r.department,room:r.id},to:{dept:'core',room:'core'},status:'complete',detail:'return'},true);
        return false;
      });
      while(nextFile<now){
        const a=pick(roomList),b=Math.random()<.35?{id:'core',department:'core'}:pick(roomList);
        if(a.id!==b.id)ingest({seq:0,ts,type:'file_move',file:pick(fileNames),bytes:200+(Math.random()*90000|0),from:{dept:a.department,room:a.id},to:{dept:b.department,room:b.id},status:'handoff'},true);
        if(Math.random()<.03){const f=pick(roomList),t=pick(roomList);ingest({seq:0,ts,type:'error',agent:'demo-debug-'+(++demoSeq),role:'Failure triage',from:{dept:f.department,room:f.id},to:{dept:t.department,room:t.id},status:'failed',detail:'simulated failure'},true)}
        nextFile+=9;
        if(nextFile<now-500)nextFile=now;
      }
    }
    function wipe(){
      for(const p of particles)if(p.laneDept)release(p.laneDept,p.k);
      particles.length=0;residents.clear();heat.clear();act.clear();leaves.clear();structKey='';
      for(const b of bursts)b.alive=false;
      lines.replaceChildren();queue.length=0;dropped=0;finished.clear();
    }
    function setDemo(on){
      on=!!on;
      if(on===demo)return demo;
      demo=on;badge.hidden=!demo;viewport.classList.toggle('demo',demo);
      wipe();
      if(demo){if(!demoTree)demoTree=makeDemoTree();useTree(demoTree);badge.textContent='DEMO · simulated load · '+demoTree.departments+' synthetic departments'}
      else useTree(liveOffice);
      if(demo){
        clearTimeout(timer);demoSince=Date.now()/1000;
        nextAgent=nextFile=performance.now();
      }else{
        demoAgents=[];
        if(source&&!stopped){clearTimeout(timer);historyBefore=Date.now()/1000;if(!polling)poll()}
      }
      dirty=true;
      return demo;
    }
    // ---- focus ----
    function setFocus(id){
      focus=id&&id!=='core'?id:null;
      panel.hidden=!focus;
      lastPanel=0;
      dirty=true;
    }
    function related(p){
      if(!focus)return true;
      if(focus.startsWith('agent:'))return p.agent===focus.slice(6);
      return p.nodes.has(focus);
    }
    function segRelated(s){
      if(!focus)return true;
      if(focus.startsWith('agent:'))return false;
      const f=office.get(focus);if(!f)return true;
      if(f.kind==='Department'&&f.parentId==='core')return s.dept===f.id;
      const room=office.get(s.room);
      if(s.key.startsWith('t:'))return s.dept===topOf(f.id);
      for(let n=room;n;n=office.get(n.parentId))if(n.id===focus)return true;
      for(let n=f;n;n=office.get(n.parentId))if(n.id===s.room)return true;
      return false;
    }
    let lastPanel=0;
    function renderPanel(now){
      if(!focus||now-lastPanel<250)return;
      lastPanel=now;
      const agentFocus=focus.startsWith('agent:');
      const node=agentFocus?null:office.get(focus);
      const tone=agentFocus?(residents.get(focus.slice(6))?.tone||NEON.core):C(node?.id);
      panel.style.setProperty('--tone',tone);
      const moving=particles.filter(related);
      const here=[...residents.values()].filter(r=>agentFocus?r.id===focus.slice(6):nodesOf(r.room).has(focus));
      const c=agentFocus?null:(counters.get(focus)||{ai:0,ao:0,fi:0,fo:0});
      const runs=new Set([...moving,...here].map(x=>x.run).filter(Boolean));
      const head=el('header','');
      head.append(el('small','',agentFocus?'AGENT':node.kind.toUpperCase()),el('h3','',agentFocus?focus.slice(6):node.name));
      const close=el('button','','×');close.type='button';close.setAttribute('aria-label','Exit focus');close.onclick=()=>exit();
      head.append(close);
      const totals=el('div','totals');
      const stat=(label,value)=>{const b=el('div','');b.append(el('strong','',String(value)),el('span','',label));totals.append(b)};
      if(c){stat('agents in',c.ai);stat('agents out',c.ao);stat('files in',c.fi);stat('files out',c.fo)}
      stat('in flight',moving.length);stat('working here',here.length);stat('active runs',runs.size);
      const table=el('table','');
      const thead=el('tr','');for(const h of ['','item','from → to'])thead.append(el('th','',h));table.append(thead);
      const rows=[...here.map(r=>({k:'◆',n:r.id,w:name(r.room)+' · '+(r.status||'working')})),
        ...moving.map(p=>({k:p.kind==='agent'?'▸':'•',n:p.kind==='agent'?p.agent:p.file,w:name(p.from)+' → '+name(p.to)}))].slice(0,16);
      for(const r of rows){const tr=el('tr','');tr.append(el('td','',r.k),el('td','',r.n),el('td','',r.w));table.append(tr)}
      if(!rows.length){const tr=el('tr','');const td=el('td','','Nothing moving through here right now.');td.colSpan=3;tr.append(td);table.append(tr)}
      const foot=el('p','','Click empty space or press Esc to exit focus.'+(moving.length+here.length>16?' Showing 16 of '+(moving.length+here.length)+'.':''));
      panel.replaceChildren(head,totals,table,foot);
    }
    function exit(){setFocus(null);onClear()}
    // empty-space click: pick an agent or exit focus
    let down=null;
    viewport.addEventListener('pointerdown',e=>{down={x:e.clientX,y:e.clientY}});
    viewport.addEventListener('click',e=>{
      if(!down||Math.hypot(e.clientX-down.x,e.clientY-down.y)>5)return;
      if(e.target.closest('[data-node],[data-link],button,aside,section,.flow-hud'))return;
      const box=viewport.getBoundingClientRect(),mx=e.clientX-box.left,my=e.clientY-box.top;
      let best=null,bd=10;
      for(const r of residents.values()){if(r.sx==null)continue;const d=Math.hypot(r.sx-mx,r.sy-my);if(d<bd){bd=d;best='agent:'+r.id}}
      for(const p of particles){if(p.kind!=='agent'||p.sx==null)continue;const d=Math.hypot(p.sx-mx,p.sy-my);if(d<bd){bd=d;best='agent:'+p.agent}}
      if(!best&&demo)best=pickNode(mx,my); // canvas-only demo nodes, via the spatial hash
      if(best)setFocus(best);else if(focus)exit();
    });
    const onKey=e=>{if(e.key==='Escape'&&focus&&viewport.isConnected&&!document.querySelector('dialog[open]'))exit()};
    window.addEventListener('keydown',onKey);
    // parallax
    let mx=0,my=0,pmx=0,pmy=0;
    viewport.addEventListener('pointermove',e=>{const b=viewport.getBoundingClientRect();mx=((e.clientX-b.left)/b.width-.5)*2;my=((e.clientY-b.top)/b.height-.5)*2});
    viewport.addEventListener('pointerleave',()=>{mx=my=0});
    // ---- render ----
    const GLOW=1;let glowFrame=0; // lit threads render at full resolution: crisp, never blurred
    let dpr=1,W=0,H=0,dirty=true,cacheKey='',frame=0,last=performance.now(),cacheCam=null;const cssVars={};
    const frameTimes=new Float32Array(120);let fi=0,fcount=0,fps=0,quality=1;
    const tmp={x:0,y:0};
    const textWidths=new Map();
    function size(){
      const v=getView();
      const r=window.devicePixelRatio||1;
      if(v.w!==W||v.h!==H||r!==dpr){
        W=v.w;H=v.h;dpr=r;
        for(const c of [canvas,cache]){c.width=Math.max(1,Math.round(W*dpr));c.height=Math.max(1,Math.round(H*dpr))}
        glow.width=Math.max(1,Math.round(W*dpr*GLOW));glow.height=Math.max(1,Math.round(H*dpr*GLOW));
        for(const c of [canvas,cache,glow]){c.style.width=W+'px';c.style.height=H+'px'}dirty=true;
      }
    }
    function tick(now){
      frame=requestAnimationFrame(tick);
      if(paused){last=now;demoTick(now);if(now-lastHud>250)updateHud(now);glowFrame++;if(now-lastFlush>160){lastFlush=now;flushConsole()}return}
      const dt=Math.min(100,now-last);last=now;
      frameTimes[fi=(fi+1)%120]=dt;fcount=Math.min(120,fcount+1);
      const v=getView();
      if(!v.positions)return;
      const P=demo&&demoTree?demoPositions(v.positions):v.positions;
      if(P!==geoFor){build(P);dirty=true;threadVersion++}
      size();
      demoTick(now);
      const still=reduced.matches;
      pmx+=(mx-pmx)*.08;pmy+=(my-pmy)*.08;
      const par=0; // no parallax: canvas strings, the logo and the DOM nodes stay locked together (no drift)
      const ox=pmx*par,oy=pmy*par;
      const s=v.scale;
      const X=(x,z)=>v.x+x*s+ox*z,Y=(y,z)=>v.y+y*s+oy*z;
      // semantic zoom levels (fade, never hide)
      const rel=s/(v.fit||1); // zoom relative to "whole map" fit
      const L1=smooth(1.4,2.4,rel),L2=smooth(2.9,4.6,rel),L3=smooth(5,8,rel);
      // only touch the CSS variables when they change: setting them every frame restyles the whole map subtree
      const rr=(.15+.85*L1).toFixed(2),hs=Math.round(clamp(geo.R*2*s,96,380))+'px';
      if(rr!==cssVars.rr){cssVars.rr=rr;viewport.style.setProperty('--room-reveal',rr)}
      if(hs!==cssVars.hs){cssVars.hs=hs;viewport.style.setProperty('--hub-size',hs)}
      const intro=1,drawing=false;
      // drop idle dynamic fibres (they are recreated on demand; no cap)
      for(const [key,f] of fibers){if(!lanes.get(f.dept)?.has(f.k)&&now-f.lastUsed>8000){fibers.delete(key);geo.trunks.delete(key)}}
      leafVisible=L1>.02;
      // structure refresh: 2.5x a second normally, once a second under heavy load (each repaint re-rasterises every string)
      if(now-lastStruct>(particles.length>150?(office.rooms.length>400?2000:1000):400))updateStruct(now);
      const key=[v.x.toFixed(1),v.y.toFixed(1),s.toFixed(4),W,H,dpr,focus,geo.version,threadVersion,ox.toFixed(1),oy.toFixed(1)].join('|');
      const t0=performance.now();
      // While the camera moves, the cached structure layer is moved with a GPU transform (exactly the same world->screen
      // mapping) and only re-rasterised every ~180 ms and once the camera settles; repainting thousands of strings every
      // frame is what made zooming stutter at demo scale.
      const sceneKey=[W,H,dpr,focus,geo.version,threadVersion].join('|');
      if(dirty||drawing||key!==cacheKey){
        const k=cacheCam?s/cacheCam.s:1;
        if(!dirty&&cacheCam&&sceneKey===cacheCam.key&&now-cacheCam.t<(office.rooms.length>400?420:220)&&k>.55&&k<1.8){
          const tx=v.x-cacheCam.x*k,ty=v.y-cacheCam.y*k;
          cache.style.transform='translate3d('+tx.toFixed(2)+'px,'+ty.toFixed(2)+'px,0) scale('+k.toFixed(5)+')';perf.moved=(perf.moved||0)+1;
        }else{
          cacheKey=key;dirty=false;paintStatic(cctx,v,X,Y,s,L1,L2,intro,now);perf.repaints++;
          cacheCam={x:v.x,y:v.y,s,key:sceneKey,t:now};if(cache.style.transform)cache.style.transform='';
        }
      }
      perf.static+=performance.now()-t0;
      ctx.setTransform(1,0,0,1,0,0);
      ctx.globalCompositeOperation='source-over';ctx.globalAlpha=1;
      ctx.clearRect(0,0,canvas.width,canvas.height);
      ctx.setTransform(dpr,0,0,dpr,0,0);
      ctx.globalCompositeOperation='source-over';
      // lit-thread glow is soft and slow: repaint it every 2nd frame, every 4th under very heavy traffic
      const every=heat.size>500?4:2;
      const paintGlow=(glowFrame++%every)===0||still;
      const decay=Math.exp(-dt*(paintGlow&&!still?every:1)/650);
      let active=0;
      if(paintGlow){
      const ctx=gctx;
      ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,glow.width,glow.height);
      ctx.setTransform(dpr*GLOW,0,0,dpr*GLOW,0,0);ctx.globalCompositeOperation='source-over';
      // dynamic fibres Aqua Core opened for extra concurrent agents: they draw themselves outwards
      ctx.lineCap='round';ctx.lineWidth=1.2;
      for(const f of fibers.values()){
        const t=trunk(f.dept,f.k);if(!t)continue;
        let p=t.p;
        const pr=still?1:easeOutExpo((now-f.born)/520);
        if(pr<1)p=split(p,Math.max(.001,pr));
        ctx.strokeStyle=color(f.dept);ctx.globalAlpha=.22*(segRelated(t)?1:.12);
        ctx.beginPath();ctx.moveTo(X(p[0],0),Y(p[1],0));ctx.bezierCurveTo(X(p[2],0),Y(p[3],0),X(p[4],.5),Y(p[5],.5),X(p[6],.5),Y(p[7],.5));ctx.stroke();
      }
      // lit (traversed) threads glow along their whole length, then fade
      const load=1/Math.sqrt(Math.max(1,heat.size/45));
      const litFloor=clamp((heat.size-260)/900,0,.75);
      ctx.lineCap='round';
      for(const [k,h] of heat){
        if(h.value<.02){heat.delete(k);continue}
        active++;
        // under very heavy load only the freshest lit strings are re-stroked (older ones are already faint)
        if(h.value<litFloor){h.value*=decay;continue}
        const dim=segRelated(h.seg)?1:.12;
        const p=h.seg.p,tone=color(h.seg.dept);
        ctx.strokeStyle=tone;
        ctx.beginPath();ctx.moveTo(X(p[0],h.seg.z0),Y(p[1],h.seg.z0));
        ctx.bezierCurveTo(X(p[2],h.seg.z0),Y(p[3],h.seg.z0),X(p[4],h.seg.z1),Y(p[5],h.seg.z1),X(p[6],h.seg.z1),Y(p[7],h.seg.z1));
        ctx.strokeStyle=PAPER;ctx.globalAlpha=.7*h.value*dim*load;ctx.lineWidth=1.1;ctx.stroke();
        h.value*=decay;
      }
      }else active=heat.size;
      // particles
      const trail=Math.max(2,Math.round((quality>.7?8:4)));
      const labels=[];
      for(let i=particles.length-1;i>=0;i--){
        const p=particles[i];
        const u=(now-p.t0)/p.dur;
        if(u>=1){arrive(p);particles.splice(i,1);continue}
        for(const s2 of p.path){const h=heat.get(s2.key);if(h)h.value=1;else heat.set(s2.key,{seg:s2,value:1})}
        const dim=related(p)?1:.12;
        const e=easeInOut(u);
        const agent=p.kind==='agent';
        const n=agent?trail:Math.max(2,trail>>1);
        const span=agent?.16:.07;
        ctx.beginPath();
        for(let j=n;j>=0;j--){
          const t=Math.max(0,e-span*j/n);
          at(p,t,tmp);
          const x=X(tmp.x,.5),y=Y(tmp.y,.5);
          if(j===n)ctx.moveTo(x,y);else ctx.lineTo(x,y);
          if(!j){p.sx=x;p.sy=y}
        }
        ctx.strokeStyle=p.tone;ctx.lineWidth=agent?1.4:1;ctx.globalAlpha=(agent?.55:.45)*dim;ctx.stroke();
        const r=agent?10:5.5;
        ctx.globalAlpha=dim;
        ctx.drawImage(sprite(p.tone,true),p.sx-r,p.sy-r,r*2,r*2);
        if(dim===1&&(p.kind==='agent'?L2>0.02:L3>0.02)&&p.sx>-50&&p.sx<W+50&&p.sy>-20&&p.sy<H+20)labels.push(p);
      }
      // resident agents working in rooms
      for(const r of residents.values()){
        const pos=geo.positions.get(r.room);if(!pos){residents.delete(r.id);continue}
        const rad=8+4*L1;
        const x=X(pos.x,1)+Math.cos(r.ang)*rad,y=Y(pos.y,1)+Math.sin(r.ang)*rad*.7;
        r.sx=x;r.sy=y;
        if(x<-20||x>W+20||y<-20||y>H+20)continue;
        const dim=focus?(focus==='agent:'+r.id||nodesOf(r.room).has(focus)?1:.12):1;
        ctx.globalAlpha=dim;
        const rr=4+2*L1;
        ctx.drawImage(sprite(r.tone,true),x-rr*1.6,y-rr*1.6,rr*3.2,rr*3.2);
      }
      // arrival starbursts
      for(const b of bursts){
        if(!b.alive)continue;
        const t=Math.max(0,(now-b.t0)/420);
        if(t>=1){b.alive=false;continue}
        const x=X(b.x,.8),y=Y(b.y,.8),r=(4+15*easeOutExpo(t))*b.size;
        ctx.globalAlpha=(1-t)*(1-t)*.85;
        ctx.globalAlpha*=.6;ctx.strokeStyle=b.tone;ctx.lineWidth=1;
        ctx.beginPath();ctx.arc(x,y,r,0,TAU);ctx.stroke();
        // (no rays, no sprite: a single fading hairline ring)
      }
      // Aqua logo: native vector (AquaLogo/Path2D) in the same transform as the strings, pinned to the core point
      if(typeof AquaLogo!=='undefined'&&geo){ctx.globalAlpha=1;AquaLogo.draw(ctx,X(geo.core.x,0),Y(geo.core.y,0),geo.R*s*1.18)}
      // labels (semantic zoom), collision-culled with a coarse screen grid
      const t1=performance.now();
      ctx.globalCompositeOperation='source-over';
      drawLabels(labels,L1,L2,L3,W,H);
      perf.labels+=performance.now()-t1;perf.live+=t1-t0;perf.frames++;
      // HUD and adaptive quality
      let sum=0;for(let k=0;k<fcount;k++)sum+=frameTimes[k];
      fps=fcount?1000/(sum/fcount):0;
      quality=fps<45?Math.max(.4,quality-.01):Math.min(1,quality+.005);
      hudCount=active;
      if(now-lastHud>100)updateHud(now);
      if(now-lastFlush>160){lastFlush=now;flushConsole()} // batched: ~6 console updates a second, not 20
      renderPanel(now);
    }
    let hudCount=0,lastHud=0;
    const perf={frames:0,repaints:0,static:0,live:0,labels:0};
    function updateHud(now){
      lastHud=now;
      hud.feed.textContent=demo?'DEMO · LIVE PAUSED':feedState.toUpperCase();
      hud.feed.dataset.state=feedState;
      hud.source.textContent=demo?'SIMULATED (NOT REAL)':source?'/core activity':'none';
      hud.time.textContent=clock(Date.now()).slice(0,8);
      hud.runs.textContent=String(Math.max(activeRuns,runsSeen.size));
      hud.samples.textContent=(demo?samples-realSamples:realSamples).toLocaleString()+(demo?' simulated':'');
      const total=struct.total+fibers.size;
      hud.threads.textContent=hudCount+' / '+total;
      hud.fps.textContent=(paused&&external?external.fps:fps).toFixed(0);
      hud.particles.textContent=paused&&external?external.particles+' · '+external.view:particles.length+' · '+residents.size+' working';
    }
    function at(p,t,out){
      const d=t*p.total;let i=0;while(i<p.lens.length-1&&p.lens[i]<d)i++;
      const start=i?p.lens[i-1]:0,seg=p.path[i];
      return cubic(seg.p,clamp((d-start)/(p.lens[i]-start||1),0,1),out);
    }
    function arrive(p){
      const pos=geo.positions.get(p.to);
      burst(pos,p.kind==='agent'?AQUA:p.tone,p.kind==='agent'?1:.6);
      if(p.kind==='agent'){
        if(p.to==='core'||p.status==='complete'||(!p.demo&&finished.has(p.agent))){
          if(p.to==='core'||p.status==='complete')residents.delete(p.agent);
          if(p.laneDept)release(p.laneDept,p.k);
        }
        else{
          const prev=residents.get(p.agent);
          residents.set(p.agent,{id:p.agent,room:p.to,role:p.role,detail:p.detail,status:p.status,demo:p.demo,run:p.run,tone:p.tone,ang:prev?.ang??Math.random()*TAU,laneDept:p.laneDept,k:p.k});
          if(p.laneDept)release(p.laneDept,p.k);
        }
      }
    }
    function measure(t,font){const k=font+t;let w=textWidths.get(k);if(w==null){if(textWidths.size>6000)textWidths.clear();ctx.font=font;w=ctx.measureText(t).width;textWidths.set(k,w)}return w}
    function drawLabels(moving,L1,L2,L3,W,H){
      const grid=new Set();
      const free=(x,y,w,h)=>{const keys=[];for(let gx=Math.floor(x/40);gx<=Math.floor((x+w)/40);gx++)for(let gy=Math.floor(y/12);gy<=Math.floor((y+h)/12);gy++){const k=gx+','+gy;if(grid.has(k))return false;keys.push(k)}for(const k of keys)grid.add(k);return true};
      let budget=320;
      const put=(text,x,y,font,fill,alpha)=>{
        if(budget<=0||alpha<.02)return false;
        const w=measure(text,font);
        if(x+w<0||x>W||y<-10||y>H+10)return false;
        if(!free(x,y-9,w,11))return false;
        budget--;
        const bx=Math.round(x)-4,by=Math.round(y)-7;
        ctx.globalAlpha=alpha*.86;ctx.fillStyle='#03090e';ctx.fillRect(bx,by,Math.ceil(w)+8,14);
        ctx.globalAlpha=alpha*.32;ctx.strokeStyle=fill;ctx.lineWidth=1;ctx.strokeRect(bx+.5,by+.5,Math.ceil(w)+7,13);
        ctx.globalAlpha=alpha;ctx.font=font;ctx.fillStyle=fill;ctx.fillText(text,Math.round(x),Math.round(y));return true;
      };
      ctx.textBaseline='middle';
      const mono='10px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace';
      const small='9px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace';
      // room labels (level 1); stations at level 2
      const rel=lastRel;
      const label=(id,pos)=>{
        const n=office.get(id);if(!n||n.kind==='Core')return;
        const top=n.parentId==='core';
        if(top&&!demo)return; // live department names are DOM captions
        const rs=top?99:nodeSize(n,pos.depth||2)*rel;
        const a=top?1:n.kind==='Department'?smooth(3,5.5,rs):n.kind==='Room'?smooth(4.4,7.4,rs):smooth(4,8,rs);
        if(a<.02)return;
        const z=top?.5:1,x=lastX(pos.x,z),y=lastY(pos.y,z);
        if(x<-80||x>W+10||y<-10||y>H+10)return;
        const dim=focus&&!focus.startsWith('agent:')&&!nodesOf(id).has(focus)&&!(office.get(focus)&&nodesOf(focus).has(id))?.15:1;
        const off=Math.min(n.kind==='Department'?18:9,rs)+6;
        if(top)put(n.name.toUpperCase(),x+off+6,y,'600 10px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace',color(id),dim);
        else if(n.kind==='Department')put(n.name,x+off,y,'600 10.5px system-ui,sans-serif',mix(C(id),'#ffffff',.45),a*.95*dim);
        else put(n.name,x+off,y,n.kind==='Room'?'11px system-ui,sans-serif':'10px system-ui,sans-serif','#dff6ff',a*.85*dim);
      };
      // majors first so they win label collisions, then deeper levels
      if(demo)for(const d of departments){const pos=geo.positions.get(d.id);if(pos)label(d.id,pos)}
      for(const [id,pos] of geo.positions)if(office.get(id)?.parentId!=='core')label(id,pos);
      // resident agents: id at level 1, task/step at level 2
      for(const r of residents.values()){
        if(r.sx==null||r.sx<-20||r.sx>W||r.sy<-10||r.sy>H+10)continue;
        const dim=focus?(focus==='agent:'+r.id||nodesOf(r.room).has(focus)?1:.12):1;
        if(put(r.id,r.sx+7,r.sy+11,mono,r.tone,L1*dim))
          put((r.role?r.role+' · ':'')+(r.detail||'')+' · '+(r.status||'working'),r.sx+7,r.sy+22,small,'#9fd8e6',L2*dim);
      }
      // tasks (level 2) and files (level 3) hanging off rooms on their own fine strings
      for(const l of struct.leaves){
        const a=(l.kind==='task'?L2:L3)*l.fade;if(a<.03||l.x==null)continue;
        const x=lastX(l.x,1),y=lastY(l.y,1);
        if(x<-120||x>W+10||y<-10||y>H+10)continue;
        const tone=C(l.room);
        if(l.kind==='task')put(l.label+' · '+(l.sub?l.sub.slice(0,38)+' · ':'')+l.status,x+6,y,small,l.status==='failed'?SAND:tone,a);
        else put(l.label+' '+l.sub,x+5,y,small,PAPER,a*.9);
      }
      // moving agents (task) and files (name + status) at the closest levels
      for(const p of moving){
        if(p.kind==='agent')put(p.agent+' · '+(p.detail||p.status),p.sx+8,p.sy-9,small,p.tone,L2);
        else put(p.file+' · '+bytes(p.b)+' · '+p.status,p.sx+6,p.sy-8,small,PAPER,L3);
      }
    }
    let lastX=x=>x,lastY=y=>y;
    const hits=new Map(); // "gx,gy" -> [{id,x,y,r}], 32px screen cells
    function hit(id,x,y,r){const k=Math.floor(x/32)+','+Math.floor(y/32);let a=hits.get(k);if(!a)hits.set(k,a=[]);a.push({id,x,y,r})}
    function pickNode(mx,my){
      let best=null,bd=Infinity;
      for(let gx=Math.floor(mx/32)-1;gx<=Math.floor(mx/32)+1;gx++)for(let gy=Math.floor(my/32)-1;gy<=Math.floor(my/32)+1;gy++)
        for(const h of hits.get(gx+','+gy)||[]){const d=Math.hypot(h.x-mx,h.y-my);if(d<=h.r&&d<bd){bd=d;best=h.id}}
      return best;
    }
    let lastRel=1,pmT=0,pmK='';
    function perfMark(k){const t=performance.now();if(pmK)perf[pmK]=(perf[pmK]||0)+t-pmT;pmK=k;pmT=t}
    function paintStatic(g,v,X,Y,s,L1,L2,intro,now){
      lastX=X;lastY=Y;lastRel=s/(v.fit||1);
      g.setTransform(1,0,0,1,0,0);g.globalCompositeOperation='source-over';g.globalAlpha=1;
      g.fillStyle='#0b0c0e';g.fillRect(0,0,cache.width,cache.height);
      g.setTransform(dpr,0,0,dpr,0,0);
      const cx=X(geo.core.x,0),cy=Y(geo.core.y,0);
      const vg=g.createRadialGradient(cx,cy,0,cx,cy,Math.max(W,H)*.7);
      vg.addColorStop(0,'rgba(0,70,90,.22)');vg.addColorStop(.5,'rgba(0,20,40,.08)');vg.addColorStop(1,'rgba(0,0,0,0)');
      g.globalCompositeOperation='source-over';g.lineCap='round';
      const stroke=(seg,alpha,width,progress=1)=>{
        let p=seg.p;if(progress<1)p=split(p,Math.max(.001,progress));
        const x0=X(p[0],seg.z0),y0=Y(p[1],seg.z0),x3=X(p[6],seg.z1),y3=Y(p[7],seg.z1);
        if(Math.max(x0,x3)<-200&&Math.max(x0,x3)<0||Math.min(x0,x3)>W+200||Math.max(y0,y3)<-200||Math.min(y0,y3)>H+200)return;
        g.beginPath();g.moveTo(x0,y0);
        g.bezierCurveTo(X(p[2],seg.z0),Y(p[3],seg.z0),X(p[4],seg.z1),Y(p[5],seg.z1),x3,y3);
        g.globalAlpha=alpha;g.lineWidth=width;g.stroke();
      };
      const dimOf=seg=>segRelated(seg)?1:.12;
      perfMark('pT');
      // core -> department strings: hair-thin, additive, colour-graded cyan -> magenta -> department.
      // Count per department = 2 quiet static strings + more for real recent activity.
      const pt={x:0,y:0};
      const hair=(seg,alpha,width,style,dot,tone)=>{
        const x0=X(seg.p[0],seg.z0),y0=Y(seg.p[1],seg.z0),x3=X(seg.p[6],seg.z1),y3=Y(seg.p[7],seg.z1);
        if(Math.max(x0,x3)<-300||Math.min(x0,x3)>W+300||Math.max(y0,y3)<-300||Math.min(y0,y3)>H+300)return;
        g.beginPath();g.moveTo(x0,y0);
        g.bezierCurveTo(X(seg.p[2],seg.z0),Y(seg.p[3],seg.z0),X(seg.p[4],seg.z1),Y(seg.p[5],seg.z1),x3,y3);
        g.strokeStyle=style;g.globalAlpha=alpha;g.lineWidth=width;g.stroke();
        if(dot){
          const t=.12+(((seg.k||0)*.381966+.23)%1)*.76;cubic(seg.p,t,pt);
          const z=seg.z0+(seg.z1-seg.z0)*t,x=X(pt.x,z),y=Y(pt.y,z);
          g.globalAlpha=Math.min(1,alpha*3.2);g.drawImage(sprite(tone,true),x-3,y-3,6,6);
        }
      };
      departments.forEach(d=>{
        const p=geo.positions.get(d.id);if(!p)return;
        const tone=color(d.id),x1=X(p.x,.5),y1=Y(p.y,.5);
        const grad=end=>{const gr=g.createLinearGradient(cx,cy,x1,y1);gr.addColorStop(0,CYAN);gr.addColorStop(.5,mix(tone,MAGENTA,.38));gr.addColorStop(1,end);return gr};
        const main=grad(tone),warm=grad(mix(tone,ORANGE,.5));
        const n=struct.trunk.get(d.id)||BASE_FIBERS;
        for(let k=0;k<n;k++){
          const t=trunk(d.id,k);if(!t)continue;
          const dim=dimOf(t);
          hair(t,(k===0?.3:k===1?.15:.12)*dim,k===0?.95:.55+.35*((k*.37)%1),k%4===3?warm:main,k>=1&&dim===1,tone);
        }
      });
      perfMark('pN');
      // parent -> child strings for every level below the departments (sub-departments, rooms, stations).
      // Strings exist only where work happened (sub-departments keep one quiet string so the tree reads);
      // nodes fade in by their on-screen size (LOD), offscreen ones are culled, drawn ones go in the hit index.
      const rel=s/(v.fit||1);
      hits.clear();
      // global strand budget per repaint (unlimited threads in the data; the picture merges them past ~900 strokes)
      let want=0;for(const c of struct.room.values())want+=c;
      const strandBudget=Math.min(1,900/Math.max(1,want));
      for(const n of office.rooms){
        if(n.id==='core'||n.parentId==='core')continue;
        const pos=geo.positions.get(n.id);if(!pos)continue;
        const sub=n.kind==='Department',station=n.kind==='Station',tone=C(n.id);
        const c=struct.room.get(n.id)||0;
        const rs=nodeSize(n,pos.depth||2)*rel,lod=smooth(.9,2.4,rs);
        if(lod<.02&&!c)continue;
        const b0=branch(n.id);if(!b0)continue;
        // visual merge: small on screen, a busy node's strings collapse into fewer (they split apart as you zoom in)
        const cn=c?Math.max(1,Math.round((lod>=.9?c:Math.min(c,Math.ceil(c*lod)))*strandBudget)):0;
        for(let k=0;k<cn;k++){const b=branch(n.id,k);if(b)hair(b,(k?.13:sub&&!level(n.id,now)?.16:.26)*dimOf(b)*Math.max(lod,c&&!sub?.6:0),k?.55:.8,k%3===2?mix(tone,MAGENTA,.3):tone,k>0&&lod>.5&&dimOf(b)===1,tone)}
        const x=X(pos.x,b0.z1),y=Y(pos.y,b0.z1);
        if(x<-30||x>W+30||y<-30||y>H+30)continue;
        const dim=dimOf(b0);
        // depth of field: far from the centre is dimmer and smaller
        const dist=Math.hypot(x-W/2,y-H/2)/Math.hypot(W/2,H/2);
        const dof=1-.4*smooth(.45,1,dist);
        const r=Math.min(sub?18:9,rs)*dof*(c?1.1:.85);
        g.globalAlpha=(station?.5:sub?.7:.8)*(c?1:.6)*dim*dof*Math.max(lod,c?.5:0);
        if(r<1.6){g.fillStyle=tone;g.fillRect(x-1,y-1,2,2)} // tiny on screen: a crisp 2px point is enough
        else g.drawImage(sprite(tone,false),x-r*2.4,y-r*2.4,r*4.8,r*4.8);
        if((sub||!station)&&rs>3.5){g.strokeStyle=tone;g.globalAlpha=smooth(3.5,6,rs)*dim*dof*(c||sub?1:.6);g.lineWidth=sub?1.2:1;g.beginPath();g.arc(x,y,r+1.5,0,TAU);g.stroke()}
        hit(n.id,x,y,Math.max(5,r+2));
      }
      perfMark('pL');
      // room / agent -> task and file strings: the finest level, revealed as you zoom in
      const fitS=v.fit||1;
      for(const l of struct.leaves){
        const node=office.get(l.room),pos=geo.positions.get(l.room);if(!node||!pos){l.x=null;continue}
        const parent=geo.positions.get(node.parentId)||geo.core;
        const out=Math.atan2(pos.y-parent.y,pos.x-parent.x)||0;
        const ang=out+((l.slot*.6180339887)%1-.5)*2.7,lr=(11+3.6*Math.sqrt(l.slot))/fitS*(node.kind==='Department'?1.6:1);
        l.x=pos.x+Math.cos(ang)*lr;l.y=pos.y+Math.sin(ang)*lr;
        const a=L1*l.fade;if(a<.02)continue;
        const x0=X(pos.x,1),y0=Y(pos.y,1),x3=X(l.x,1),y3=Y(l.y,1);
        if(Math.max(x0,x3)<-40||Math.min(x0,x3)>W+40||Math.max(y0,y3)<-40||Math.min(y0,y3)>H+40)continue;
        const tone=C(l.room),dim=focus&&!focus.startsWith('agent:')&&!nodesOf(l.room).has(focus)?.12:1;
        const bend=lr*.35*s,mxp=(x0+x3)/2-Math.sin(ang)*bend,myp=(y0+y3)/2+Math.cos(ang)*bend;
        g.strokeStyle=l.kind==='file'?mix(tone,'#ffffff',.25):tone;g.lineWidth=.6;g.globalAlpha=.42*a*dim;
        g.beginPath();g.moveTo(x0,y0);g.quadraticCurveTo(mxp,myp,x3,y3);g.stroke();
        const rr=1.2+1.6*L2;
        if(l.kind==='file'){g.globalAlpha=.9*a*dim;g.drawImage(sprite(mix(tone,'#ffffff',.35),true),x3-rr*2,y3-rr*2,rr*4,rr*4)}
        else{g.strokeStyle=l.status==='failed'?SAND:tone;g.globalAlpha=.85*a*dim;g.lineWidth=1;g.beginPath();g.arc(x3,y3,rr+.6,0,TAU);g.stroke();if(l.running){g.globalAlpha=.7*a*dim;g.drawImage(sprite(tone,false),x3-rr*2.5,y3-rr*2.5,rr*5,rr*5)}}
      }
      perfMark('pH');
      // department hubs
      for(const d of departments){
        const p=geo.positions.get(d.id);if(!p)continue;
        const x=X(p.x,.5),y=Y(p.y,.5),tone=color(d.id),dim=focus?(focus.startsWith('agent:')?.3:(nodesOf(focus).has(d.id)?1:.15)):1;
        if(demo){const r=Math.min(22,7*Math.sqrt(rel));g.strokeStyle=tone;g.globalAlpha=.9*dim;g.lineWidth=1.4;g.beginPath();g.arc(x,y,r,0,TAU);g.stroke();g.globalAlpha=.25*dim;g.fillStyle=tone;g.fill()}
        hit(d.id,x,y,14);
      }
      // Aqua Core: one thin hairline ring; the vector logo is drawn on the live layer exactly at the core point
      const R=geo.R*s;g.globalAlpha=.32;g.strokeStyle=SILVER;g.lineWidth=1;g.beginPath();g.arc(cx,cy,R*.92,0,TAU);g.stroke();
      perfMark('');pmK='';
      g.globalAlpha=1;g.globalCompositeOperation='source-over';
    }
    frame=requestAnimationFrame(tick);
    function destroy(){
      stopped=true;clearTimeout(timer);cancelAnimationFrame(frame);
      window.removeEventListener('keydown',onKey);
      for(const n of [canvas,badge,consoleBox,panel,...Object.values(corners)])n.remove();
    }
    const api={setDemo,focus:setFocus,destroy,
      subscribe:fn=>{listeners.add(fn);return ()=>listeners.delete(fn)},recent:()=>recent.slice(),office:()=>office,
      setPaused:on=>{on=!!on;if(on===paused)return;paused=on;if(on){for(const p of particles)if(p.laneDept)release(p.laneDept,p.k);particles.length=0;residents.clear()}else dirty=true},
      get paused(){return paused},report:x=>{external=x},
      inflight:()=>particles.map(p=>({kind:p.kind,id:p.kind==='agent'?p.agent:p.file,from:name(p.from),to:name(p.to),demo:p.demo,run:p.run.slice(0,8)})),
      get demo(){return demo},
      stats:()=>({fps:Math.round(fps*10)/10,particles:particles.length,agents:particles.filter(p=>p.kind==='agent').length,
        files:particles.filter(p=>p.kind==='file').length,residents:residents.size,samples,realSamples,cursor,
        threads:struct.total+fibers.size,dynamicThreads:fibers.size,leaves:struct.leaves.length,
        strings:{trunk:Object.fromEntries(struct.trunk),room:Object.fromEntries(struct.room)},
        litThreads:heat.size,perf:Object.fromEntries(Object.entries(perf).map(([k,v])=>[k,Math.round(v*10)/10])),focus,feed:feedState,demo,consoleLines:lines.childElementCount,quality})};
    if(typeof AquaViews!=='undefined'){
      const views=AquaViews.mount(viewport,api,{getView,layers:[canvas,cache,glow]});api.views=views;
      const base=api.destroy;api.destroy=()=>{views.destroy();base()};
    }
    return api;
  }
  return {mount,NEON,color};
})();

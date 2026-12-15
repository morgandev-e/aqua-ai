'use strict';
// Spatial layout is deterministic. The network projects the whole catalog. All coordinates are CSS pixels.
const OfficeMap = (() => {
  const order=['intelligence','research','design','engineering','quality','debug',
    'operations','security','tools','documents','creation','knowledge'];
  // Lay out the top-level anchors before placing their descendants.
  function layout(nodes,width,height,mode) {
    const result=new Map();
    const [hub,...others]=nodes;
    const cx=width/2,cy=height/2-4;
    if (mode==='api') {
      const rows=[
        [null,'parser','tools',null],['mode','router','gate','adapters'],
        ['usage','response','model','fallback']
      ];
      rows.forEach((row,r)=>row.forEach((id,col)=>{
        if(id) result.set(id,{x:cx+(col-1.5)*(width-168)/3,y:cy-18+(r-1)*(height-250)/2});
      }));
    } else {
      result.set(hub.id,{x:cx,y:cy});
      others.sort((a,b)=>order.indexOf(a.id)-order.indexOf(b.id));
      const half=Math.ceil(others.length/2);
      // Walk clockwise from the top right. Preserve neighbors across resizes.
      others.forEach((node,i)=>{
        const right=i<half;
        const count=right?half:others.length-half;
        const row=right?i:others.length-1-i;
        const v=count===1?0:2*row/(count-1)-1;
        const spread= Math.max(140,cx-Math.min(148,width*.134));
        const edge=count>3?.42:.67;
        const x=spread*(1-(1-edge)*Math.pow(Math.abs(v),1.85));
        const y=(cy-(hub.id==='core'?Math.min(118,height*.175):Math.min(width<830?108:126,height*.23)))*(count<=2?.62:v===0?0:Math.sin(v*1.13)/.904);
        result.set(node.id,{x:cx+(right?1:-1)*x,y:cy+(count<=2?v*y:y)});
      });
    }
    for (const point of result.values()) {
      if (!Number.isFinite(point.x+point.y)) throw Error('Invalid map coordinates');
    }
    return result;
  }
  // Collapse descendant relationships to their nearest visible ancestors.
  function project(office,nodes,filters) {
    const visible=new Set(nodes.map(n=>n.id));
    const ancestor=id=>office.path(id).reverse().find(n=>visible.has(n.id))?.id;
    const routes=[];
    for(const link of office.links) {
      if (filters.classification==='observed'||filters.kind && filters.kind!==link.kind) continue;
      const from=ancestor(link.fromRoomId),to=ancestor(link.toRoomId);
      if (!from || !to || from===to) continue;
      const touches=id=>id===from||id===to;
      if (filters.focus && !touches(filters.focus)) continue;
      if (filters.department && ![from,to].some(id=>office.get(id).department===filters.department)) continue;
      routes.push({from,to,link});
    }
    return routes;
  }
  function svg(tag,props) {
    const el=document.createElementNS('http://www.w3.org/2000/svg',tag);
    for (const [key,value] of Object.entries(props)) el.setAttribute(key,value);
    return el;
  }
  function curve(a,b,curveAmount,startPad,endPad) {
    const dx=b.x-a.x,dy=b.y-a.y;
    const len=Math.hypot(dx,dy)||1;
    const bend=Math.min(len*.34,curveAmount);
    const mid={x:a.x+dx*.5-dy/len*bend,y:a.y+dy*.5+dx/len*bend};
    function inset(point,padding) {
      const x=mid.x-point.x,y=mid.y-point.y;
      const t=Math.min(.66,padding/Math.hypot(x,y));
      return [point.x+x*t,point.y+y*t];
    }
    return 'M'+inset(a,startPad)+' Q'+mid.x+','+mid.y+' '+inset(b,endPad);
  }
  // Core emblem. These engraved contours are part of the glyph, never data.
  function orbit(){
    const halo=svg('svg',{viewBox:'-104 -104 208 208',class:'orbital','aria-hidden':'true'});
    for(let i=0;i<19;i++){
      let path='';
      for(let j=0;j<=144;j++){
        const t=j*Math.PI/72;
        const r=69+Math.sin(t*4+i*.224)*7+Math.sin(t*2-i*.16)*5;
        path+=(j?'L':'M')+(r*Math.cos(t)).toFixed(2)+' '+(r*Math.sin(t)).toFixed(2);
      }
      halo.append(svg('path',{d:path,opacity:.13,'stroke-width':.72}));
    }
    for(const [r,dash,alpha] of [[53,'',.78],[56,'1 3',.56],[86,'',.2],[93,'1 5',.6],[97,'',.09]]){
      halo.append(svg('circle',{r,'stroke-dasharray':dash,opacity:alpha,'stroke-width':1}));
    }
    return halo;
  }
  // Radial tree for the network view: data-driven from the registry, any number of departments and any
  // depth (department -> sub-department -> ... -> rooms -> stations). Each subtree gets angular space in
  // proportion to its size, so siblings never overlap; deeper levels sit on outer rings.
  function radialTree(rootId,kids,cx,cy,R1,{sx=1.25,gap=.32,decay=.5,start=-Math.PI/2,sort,even=.5}={}){
    const weight=new Map(),pos=new Map();
    const list=id=>{const k=kids(id).slice();return sort?k.sort(sort):k};
    const weigh=(id,d)=>{let s=0;const k=list(id);for(const c of k)s+=weigh(c.id,d+1);s=Math.max(k.length?s:1,d===1?2:1);weight.set(id,s);return s};
    weigh(rootId,0);
    const radius=d=>d<=0?0:R1*(1+gap*(1-Math.pow(decay,d-1))/(1-decay));
    pos.set(rootId,{x:cx,y:cy,depth:0,angle:0});
    const place=(id,a0,a1,d)=>{
      const k=list(id);if(!k.length)return;
      // top level: blend equal and proportional shares so majors spread evenly around Aqua Core
      const share=c=>d===0?(1-even)*weight.get(c.id)+even*avg:weight.get(c.id);
      const avg=k.reduce((sum,c)=>sum+weight.get(c.id),0)/k.length;
      const total=k.reduce((sum,c)=>sum+share(c),0);
      // the first major sits centred on the start angle (top), so no two captions straddle it side by side
      if(d===0){const f=(a1-a0)*share(k[0])/total/2;a0-=f;a1-=f}
      let a=a0;
      k.forEach((c,i)=>{
        const span=(a1-a0)*share(c)/total,mid=a+span/2;
        // stagger crowded sibling rows onto two sub-rings so their labels have room
        const r=radius(d+1)+(d>=1&&k.length>3&&!kids(c.id).length?(i%2)*R1*gap*Math.pow(decay,d)*.5:0);
        pos.set(c.id,{x:cx+Math.cos(mid)*r*sx,y:cy+Math.sin(mid)*r,depth:d+1,angle:mid});
        place(c.id,a,a+span,d+1);a+=span;
      });
    };
    place(rootId,start,start+Math.PI*2,0);
    return pos;
  }
  const rank=id=>{const i=order.indexOf(id);return i<0?order.length+(AquaOffice.get(id)?.sortOrder||0):i};
  // Keep all descendants anchored in the same coordinate system.
  function atlas(nodes,w,h,mode){
    if(mode==='api')return layout(nodes,w,h,mode);
    if(mode==='network'){
      const ids=new Set(nodes.map(n=>n.id));
      const kids=id=>AquaOffice.children(id).filter(n=>ids.has(n.id));
      const sx=1.25,R1=.33*Math.min(h,w/sx);
      const pos=radialTree('core',kids,w/2,h/2,R1,{sx,start:-Math.PI/2,sort:(a,b)=>a.parentId==='core'?rank(a.id)-rank(b.id):a.sortOrder-b.sortOrder});
      for(const p of pos.values())if(!Number.isFinite(p.x+p.y))throw Error('Invalid map coordinates');
      return pos;
    }
    const pos=layout(nodes.filter(n=>!n.department||n.kind==='Department'),w,h,mode);
    const unit=Math.min(w/1080,h/700,mode==='network'?2.6:1.35);
    for(const parent of nodes.slice(1)){
      const kids=AquaOffice.children(parent.id);
      const center=pos.get(parent.id);
      const small=parent.kind==='Room';
      kids.forEach((child,i)=>{
        const angle=(i+.15)*Math.PI*2/kids.length+parent.sortOrder*.47;
        const radius=unit*(small?16:76)*(1+.19*Math.sin(i*7.9+parent.sortOrder));
        pos.set(child.id,{x:center.x+radius*Math.cos(angle)*1.19,y:center.y+radius*Math.sin(angle)*.74});
      });
    }
    return pos;
  }
  function strand(a,b,offset){
    const dx=b.x-a.x,dy=b.y-a.y;
    const bend=Math.min(38,Math.hypot(dx,dy)*.21)*offset;
    return 'M'+a.x+' '+a.y+' C'+(a.x+dx*.48)+' '+(a.y+bend)+' '+(b.x-dx*.42)+' '+(b.y-bend)+' '+b.x+' '+b.y;
  }
  function mount(container,options) {
    const {nodes,layoutNodes=nodes,routes,camera,kindTable,makeNode,onEdge,onLevel,mode}=options;
    const viewport=document.createElement('div');
    viewport.className='map-viewport '+mode;
    // Reserve the live console strip before the first layout so the camera never jumps.
    if(mode==='network'&&typeof AquaFlow!=='undefined'){
      viewport.classList.add('flow');
      if((container.clientHeight||900)<640)viewport.classList.add('console-collapsed');
    }
    viewport.tabIndex=0;
    viewport.setAttribute('role','group');
    viewport.setAttribute('aria-label','Office map. Arrow keys to pan, plus and minus to zoom, Home to fit.');
    const world=document.createElement('div');
    world.className='map-world';
    const lines=svg('svg',{'class':'map-lines','aria-label':'Planned connections'});
    const defs=svg('defs',{});
    lines.append(defs);
    for(const [key,[,color]] of Object.entries(kindTable)){
      const marker=svg('marker',{id:'head-'+key,viewBox:'0 0 10 10',refX:9,refY:5,markerWidth:6,markerHeight:6,orient:'auto-start-reverse'});
      marker.append(svg('path',{d:'M0 0L10 5L0 10Z',fill:color,stroke:'none'}));
      defs.append(marker);
    }
    world.append(lines);
    viewport.append(world);
    container.replaceChildren(viewport);
    const elements=nodes.map(node=>{
      const el=makeNode(node);
      el.dataset.node=node.id;
      el.dataset.kind=node.kind||'API';
      world.append(el);
      return {node,el};
    });
    const connections=routes.map(route=>{
      const {link,from,to}=route;
      const [name,color,pattern]=kindTable[link.kind];
      const label=nodes.find(n=>n.id===from).name+' to '+nodes.find(n=>n.id===to).name+'. '+name+' · '+link.purpose;
      const group=svg('g',{'data-link':link.id,'role':'button','tabindex':'0','aria-label':'Planned connection. '+label});
      const path=svg('path',{stroke:color,'stroke-dasharray':pattern,'marker-end':'url(#head-'+link.kind+')',class:'route-line'});
      const hit=svg('path',{class:'route-hit'});
      const title=svg('title',{});
      title.textContent=label;
      const destination=elements.find(n=>n.node.id===to);
      const main=mode==='network'&&from===layoutNodes[0].id && link.kind==='assignment';
      group.classList.add(main?'trunk':'cross');
      group.style.setProperty('--tone',main?options.ink(destination.node):color);
      group.append(title,path,hit);
      if(mode==='network'){
        group.classList.toggle('branch',link.kind==='assignment'&&!main);
        group.style.setProperty('--tone',options.ink(destination.node));
        path.removeAttribute('marker-end');
      }
      group.onclick=()=>onEdge(route);
      group.onkeydown=e=>{
        if(e.key==='Enter'||e.key===' '){e.preventDefault();onEdge(route)}
      };
      lines.append(group);
      return {group,path,hit,from,to,link,main,destination};
    });
    let w=0,h=0,positions,frame=0;
    // Network mode lays out a world larger than the viewport; "fit" shows all of it with breathing room.
    const WORLD=mode==='network'?1.9:1;
    let fit={scale:1,x:0,y:0},bounds={x0:0,y0:0,x1:1,y1:1},atFit=camera.scale===1&&!camera.x&&!camera.y;
    const points=new Map();
    let drag=false,chosen,preview;
    function illuminate(id) {
      if(preview===id)return;
      preview=id;
      const edge=connections.find(c=>c.link.id===id);
      for(const c of connections){
        const active=edge?edge===c:id===c.to||id===c.from;
        c.group.classList.toggle('lit',!!id && active);
        c.group.classList.toggle('muted',!!id && !active);
      }
    }
    viewport.onpointerover=e=>{
      if(!e.buttons) illuminate(e.target.closest('[data-link]')?.dataset.link);
    };
    viewport.onpointerleave=()=>illuminate();
    function highlight(id) {
      chosen=id;
      if(flow)flow.focus(elements.some(e=>e.node.id===id)&&id!==layoutNodes[0].id?id:null);
      const edge=routes.find(r=>r.link.id===id);
      for (const {node,el} of elements) {
        const active=[id,edge?.from,edge?.to].includes(node.id);
        el.classList.toggle('selected',active);
        el.setAttribute('aria-pressed',String(active));
      }
      for (const c of connections) {
        c.group.classList.toggle('selected',c.link.id===id);
        const linked=!!edge ? c.link.id===id : [c.from,c.to].includes(id);
        c.group.classList.toggle('quiet',!!id && (mode==='api'||id!==nodes[0].id) && !linked);
      }
    }
    const shown={...camera};
    let lastTime=0,painted=null;
    function draw() {
      frame=0;
      const now=performance.now();
      const ease=world.classList.contains('easing') && !matchMedia('(prefers-reduced-motion: reduce)').matches;
      const t=ease?1-Math.exp(-Math.min(42,now-lastTime)/68):1;
      lastTime=now;
      for(const key of ['x','y','scale']){
        const delta=camera[key]-shown[key];
        shown[key]=Math.abs(delta)<(key==='scale'?.0001:.05)?camera[key]:shown[key]+delta*t;
        if(shown[key]!==camera[key])queue();
      }
      const {x,y,scale}=shown;
      // Reuse the painted map while panning within the 130px culling margin.
      // Keep SVG and HTML together so links and pointer targets stay registered.
      if(painted && scale===painted.scale && Math.abs(x-painted.x)<100 && Math.abs(y-painted.y)<100){
        world.style.transform='translate3d('+(x-painted.x)+'px,'+(y-painted.y)+'px,0)';
        return;
      }
      painted={x,y,scale};
      world.style.transform='translate3d(0,0,0)';
      // Network view: the SVG routes are faint hit targets under the canvas strings. Re-rasterising them on every
      // frame of a zoom was the main cause of stutter, so they sit out while the camera moves and return when it settles.
      const moving=mode==='network'&&(shown.x!==camera.x||shown.y!==camera.y||shown.scale!==camera.scale);
      viewport.classList.toggle('cam-moving',moving);
      if(!moving)lines.setAttribute('viewBox',[-x/scale,-y/scale,w/scale,h/scale].join(' '));
      const rs=scale/fit.scale; // zoom relative to the whole-map fit
      viewport.classList.toggle('rooms',rs>=2.55);
      viewport.classList.toggle('stations',rs>=8);
      viewport.classList.toggle('near',rs>1.23);
      for(const {node,el} of elements) {
        const p=positions.get(node.id);
        const px=x+p.x*scale,py=y+p.y*scale;
        const outside=px<-130||px>w+130||py<-130||py>h+130;
        el.style.visibility=outside?'hidden':'';
        if(!outside){
          // composited move (the CSS translate property) instead of left/top: no layout pass per frame while zooming
          if(el.style.left!=='0px'){el.style.left='0px';el.style.top='0px'}
          el.style.translate=px.toFixed(2)+'px '+py.toFixed(2)+'px';
        }
      }
      // Declutter neighboring labels while keeping the geometry visible.
      const boxes=[];
      for(const {node,el} of elements){
        if(!node.department||node.kind==='Department'||el.style.visibility==='hidden')continue;

        const p=positions.get(node.id);
        const cx=x+p.x*scale,cy=y+p.y*scale;
        const half=Math.min(68,node.label.length*3.3+6);
        const overlap=boxes.some(([a,b,r])=>Math.abs(a-cx)<half+r && Math.abs(b-cy)<26);
        el.classList.toggle('crowded',overlap);
        if(!overlap && rs>=(node.kind==='Station'?8:2.55))boxes.push([cx,cy,half]);
      }
      options.onScale(scale/fit.scale);
    }
    function queue() {
      if (!frame) frame=requestAnimationFrame(draw);
    }
    function reset() {
      Object.assign(camera,WORLD===1?{x:0,y:0,scale:1}:fit);atFit=true;
      world.classList.add('easing');
      queue();
    }
    function resize() {
      const width=viewport.clientWidth,height=viewport.clientHeight;
      if (!width||!height || width===w && height===h) return;
      if(w && WORLD===1) {
        const ratio=w/width;
        camera.x*=width/w;camera.y*=height/h;
        if (w!==width && h===height && matchMedia('(prefers-reduced-motion:no-preference)').matches) {
          viewport.animate([{transform:'scaleX('+ratio+')'},{transform:'scaleX(1)'}],
            {duration:270,easing:'cubic-bezier(.2,.77,.23,1)'});
        }
      }
      w=width;h=height;painted=null;
      viewport.classList.toggle('compact',h<600||w<830);
      positions=atlas(layoutNodes,w*WORLD,h*WORLD,mode);
      if(WORLD!==1){
        let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
        for(const p of positions.values()){x0=Math.min(x0,p.x);y0=Math.min(y0,p.y);x1=Math.max(x1,p.x);y1=Math.max(y1,p.y)}
        const m=70;x0-=m;y0-=m*.8;x1+=m;y1+=m*.8;
        bounds={x0,y0,x1,y1};
        const sc=Math.min(w/(x1-x0),h/(y1-y0));
        fit={scale:sc,x:w/2-(x0+x1)/2*sc,y:h/2-(y0+y1)/2*sc};
        if(atFit)Object.assign(camera,fit);
      }else bounds={x0:0,y0:0,x1:w,y1:h};
      const hubPoint=positions.get(layoutNodes[0].id);
      for(const {node,el,items,cloud} of elements) {
        const p=positions.get(node.id);
        el.style.left=p.x+'px';
        el.style.top=p.y+'px';
        if(mode==='network'&&hubPoint){
          el.dataset.side=p.x<hubPoint.x-1?'left':'right';
          // majors on the flanks put their caption outward, beside the node, so stacked neighbours never collide
          const dx=p.x-hubPoint.x,dy=p.y-hubPoint.y;
          el.dataset.flank=node.kind==='Department'&&Math.abs(dy)<Math.abs(dx)*.62?el.dataset.side:'';
        }

      }
      const lanes=new Map();
      for(const c of connections) {
        const pair=c.from+'-'+c.to;
        const lane=lanes.get(pair)||0;
        lanes.set(pair,lane+1);
        const hub=mode==='network'?layoutNodes[0].id:null;
        const central=c.from===hub||c.to===hub;
        const bypass=['api-model--usage','api-adapters--fallback','api-fallback--gate','api-gate--tools'];
        const bend=mode==='api'?(bypass.includes(c.link.id)?98:0):central?32:26;
        const scale=viewport.classList.contains('compact')?.8:1;
        const pad=id=>(id===hub?78:mode==='api'?36:29)*scale;
        const a=positions.get(c.from),b=positions.get(c.to);
        let path=curve(a,b,bend+lane*62,pad(c.from),pad(c.to));
        if(mode==='network'){
          path=strand(a,b,Math.sin(c.destination.node.sortOrder*13.3));
        }
        c.path.setAttribute('d',path);
        c.hit.setAttribute('d',path);
      }
      cancelAnimationFrame(frame);draw();
    }
    viewport.onfocusin=event=>{
      const target=event.target.closest('[data-node],[data-link]');
      if (!target || !target.matches(':focus-visible')) return;
      const rect=target.getBoundingClientRect();
      const bounds=viewport.getBoundingClientRect();
      if(rect.right<bounds.left || rect.left>bounds.right || rect.bottom<bounds.top || rect.top>bounds.bottom-50) reset();
    };
    const observer=new ResizeObserver(resize);
    observer.observe(viewport);
    resize();
    function pan(dx,dy) {
      const bound=(value,extent,lo,hi)=>Math.min(extent*.8-lo*camera.scale,Math.max(extent*.2-hi*camera.scale,value));
      camera.x=bound(camera.x+dx,w,bounds.x0,bounds.x1);
      camera.y=bound(camera.y+dy,h,bounds.y0,bounds.y1);
      atFit=false;
      queue();
    }
    function zoom(factor,px,py) {
      if (px===undefined) {
        const active=viewport.querySelector('[data-node]:focus-visible');
        const anchor=positions.get(active?.dataset.node||chosen);
        px=anchor?camera.x+anchor.x*camera.scale:w/2;
        py=anchor?camera.y+anchor.y*camera.scale:h/2;
      }
      world.classList.toggle('easing',!points.size);
      const previous=camera.scale;
      const scale=Math.min(22*fit.scale,Math.max(.54*fit.scale,previous*factor));
      const localX=(px-camera.x)/previous,localY=(py-camera.y)/previous;
      camera.scale=scale;
      pan((previous-scale)*localX,(previous-scale)*localY);
    }
    function fly(node){
      const p=positions.get(node.id);
      const unit=Math.min(w/1080,h/700,1.35);
      const wide=Math.min(w*WORLD/1080,h*WORLD/700,mode==='network'?2.6:1.35);
      let size=node.kind==='Core'?1:node.kind==='Department'?Math.max(3,(h-180)/(164*unit)):node.kind==='Station'||options.children(node.id).length?14:6;
      if(WORLD!==1){
        if(node.kind==='Core'){Object.assign(camera,fit);atFit=true;world.classList.add('easing');queue();return}
        atFit=false;
        // radial tree: frame the node together with its whole subtree (any depth)
        let x0=p.x,y0=p.y,x1=p.x,y1=p.y,stack=[...options.children(node.id)];
        while(stack.length){const n=stack.pop(),q=positions.get(n.id);if(q){x0=Math.min(x0,q.x);y0=Math.min(y0,q.y);x1=Math.max(x1,q.x);y1=Math.max(y1,q.y)}stack.push(...options.children(n.id))}
        if(x1>x0||y1>y0){
          size=Math.min(22*fit.scale,Math.max(fit.scale*1.3,Math.min((w-160)/(x1-x0+170),(h-190)/(y1-y0+120))));
          world.classList.add('easing');
          Object.assign(camera,{scale:size,x:w/2-(x0+x1)/2*size,y:h/2-(y0+y1)/2*size});
          queue();return;
        }
        size*=unit/wide;
      }
      world.classList.add('easing');
      Object.assign(camera,{scale:size,x:w/2-p.x*size,y:h/2-p.y*size});
      queue();
    }
    viewport.onwheel=e=>{
      e.preventDefault();
      const box=viewport.getBoundingClientRect();
      zoom(Math.exp(-Math.sign(e.deltaY)*Math.min(.23,Math.abs(e.deltaY)*.003)),e.clientX-box.left,e.clientY-box.top);
    };
    viewport.onkeydown=e=>{
      const shift={ArrowLeft:[60,0],ArrowRight:[-60,0],ArrowUp:[0,60],ArrowDown:[0,-60]}[e.key];
      if (shift) pan(...shift);
      else if(['+','=','-'].includes(e.key)) zoom(e.key==='-'?.8:1.25);
      else if(e.key==='Home') reset();
      else return;
      e.preventDefault();
    };
    function gesture() {
      const [a,b=a]=points.values();
      return {x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.hypot(b.x-a.x,b.y-a.y)};
    }
    let previous,start;
    viewport.onpointerdown=e=>{
      world.classList.remove('easing');

      if(e.button!==0) return;
      if(!points.size) {drag=false;start={x:e.clientX,y:e.clientY}}
      points.set(e.pointerId,{x:e.clientX,y:e.clientY});
      previous=gesture();
    };
    viewport.onpointermove=e=>{
      if(!points.has(e.pointerId)) return;
      if(!drag && points.size===1 && Math.hypot(start.x-e.clientX,start.y-e.clientY)<5) return;
      drag=true;
      viewport.setPointerCapture(e.pointerId);
      points.set(e.pointerId,{x:e.clientX,y:e.clientY});
      const now=gesture();
      pan(now.x-previous.x,now.y-previous.y);
      if(previous.d && now.d) {
        const r=viewport.getBoundingClientRect();
        zoom(now.d/previous.d,now.x-r.left,now.y-r.top);
      }
      previous=now;
    };
    viewport.onpointercancel=viewport.onpointerup=viewport.onlostpointercapture=e=>{
      if (e.type==='lostpointercapture' && e.target!==viewport) return;
      points.delete(e.pointerId);
      if(points.size) previous=gesture();
    };
    viewport.addEventListener('click',e=>{
      if(drag && e.detail){e.stopPropagation();e.preventDefault()}
    },true);
    // Live thread renderer (canvas) shares this camera; DOM nodes stay as accessible hit targets.
    const flow=mode==='network'&&typeof AquaFlow!=='undefined'?AquaFlow.mount(viewport,{office:AquaOffice,
      getView:()=>({x:shown.x,y:shown.y,scale:shown.scale,w,h,positions,fit:fit.scale}),...(options.flow||{})}):null;
    function destroy(){
      flow?.destroy();
      observer.disconnect();
      cancelAnimationFrame(frame);
      // A quick jump can replace the viewport while a camera move is still running.
      for (const animation of viewport.getAnimations({subtree:true})) animation.cancel();
    }
    return {fly,highlight,zoom,reset,destroy,flow};
  }
  return {layout,project,mount,orbit,radialTree};
})();

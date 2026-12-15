'use strict';
(() => {
  const lab = document.querySelector('#lab');
  const find = selector => lab.querySelector(selector);
  const all = selector => [...lab.querySelectorAll(selector)];
  const stage = find('#labStage');
  const detail = find('#labDetail');
  const inspector = find('#labInspector');
  const nav = find('.lab-nav');
  const work = find('.lab-work');
  const desktop=matchMedia('(min-width: 960px) and (any-pointer: fine)');
  const handheld=navigator.userAgentData?.mobile || /Android|Mobi|iPad|iPhone|iPod/i.test(navigator.userAgent)
    || (navigator.platform==='MacIntel' && navigator.maxTouchPoints>1);
  const allowed=()=>desktop.matches && !handheld && document.documentElement.dataset.remote!=='1';
  const icons = {
    people:'M14 21v-2q0-4-6-4t-6 4v2M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 3a4 4 0 0 1 0 8m1 4q5 1 5 5',
    sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0ZM12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
    moon:'M20 15A9 9 0 0 1 9 4a9 9 0 1 0 11 11Z',
    back:'M20 12H4m7-7-7 7 7 7', close:'M6 6l12 12M6 18 18 6',
    menu:'M3 6h18M3 12h18M3 18h18', panel:'M3 4h18v16H3zM14 4v16',
    core:'M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10',
    api:'M3 3h6v6H3zM15 15h6v6h-6zM9 6h7q2 0 2 2v3M6 9v7q0 2 2 2h3',
    network:'M9 3h6v5H9zM2 16h6v5H2zM16 16h6v5h-6zM12 8v4M5 16v-4h14v4',
    execution:'M4 5h16M4 12h6m4-3 6 4-6 4zM4 19h6',
    flow:'M3 5c10 0 8 14 18 14M3 12h18M3 19c10 0 8-14 18-14',
    terminal:'M4 5l7 7-7 7m9-1h7', next:'m9 6 6 6-6 6',
    search:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6',
    filter:'M3 7h5m4 0h9M3 17h9m4 0h5M8 4h4v6H8zM12 14h4v6h-4z',
    plus:'M4 12h16M12 4v16',minus:'M4 12h16', fit:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
    list:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
    focus:'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM2 12h5m10 0h5M12 2v5m0 10v5',
    reset:'M3 4v6h6M3 10a9 9 0 1 1 1 7',
    intel:'M12 2l2.6 7.4L22 12l-7.4 2.6L12 22l-2.6-7.4L2 12l7.4-2.6Z',
    design:'m4 15 11-11q2-2 5 1 2 2 0 4L9 20l-6 1zM13 6l5 5M4 15l5 5',
    code:'m7 7-5 5 5 5M17 7l5 5-5 5M14 4l-4 16',
    bug:'M6 11a6 6 0 0 1 12 0v4a6 6 0 0 1-12 0zM4 6l3 2m13-2-3 2M2 13h4m12 0h4M4 20l3-2m13 2-3-2M9 5 7 2m8 3 2-3M6 11h12m-6 0v9',
    check:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0ZM8 12l3 3 5-6',
    book:'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
    type:'M4 8V5h16v3M12 5v14m-4 0h8',
    phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2ZM11 18h2',
    globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20Z',
    columns:'M3 4h7v16H3zM14 4h7v16h-7z',
    file:'M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6',
    layers:'M2 7l10-5 10 5-10 5ZM2 12l10 5 10-5M2 17l10 5 10-5',
    shield:'M12 2 3 6q0 12 9 16 9-4 9-16zM8 12l3 3 5-6',
    ops:'M4 20V9m8 11V3m8 17v-6',
    research:'M15 15l6 6M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0'
  };
  function icon(key) {
    return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+(icons[key]||icons.layers)+'"/></svg>';  // unknown glyph: generic icon, never d="undefined"
  }
  function button(label, action, glyph, compact=false) {
    const el = document.createElement('button');
    if (glyph) el.innerHTML = icon(glyph);
    if (!compact) el.append(label);
    el.title = label;
    el.setAttribute('aria-label',label);
    el.onclick = action;
    return el;
  }
  function text(tag, content, cls='') {
    const el = document.createElement(tag);
    el.className = cls;
    el.textContent = content;
    return el;
  }
  for (const el of all('[data-icon]')) {
    el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon));
    if (el.ariaLabel) el.title = el.ariaLabel;
  }
  for (let slot=6;slot<=10;slot++) {
    const item = text('button',String(slot).padStart(2,'0'));
    item.disabled = true;
    item.setAttribute('aria-label','Reserved position '+slot);
    find('#labSlots').append(item);
  }
  let view = 'network';
  let lastRoute = '#lab/network';
  let deferredCatalog = location.hash.startsWith('#lab');
  const theme=find('[data-action=theme]');
  theme.onclick=()=>{
    const light=lab.classList.toggle('light');
    theme.innerHTML=icon(light?'moon':'sun');
    theme.setAttribute('aria-pressed',String(light));
  };
  const wide=find('[data-action=wide]');
  wide.onclick=()=>{
    const full=lab.classList.toggle('wide');
    wide.setAttribute('aria-pressed',String(full));
    wide.setAttribute('aria-label',full?'Show navigation':'Expand workspace');
    wide.title=wide.getAttribute('aria-label');
    if(full) inspect(false);
  };
  function inspect(open) {
    if(!open && inspector.contains(document.activeElement)) find('.lab-top [data-action=inspect]').focus({preventScroll:true});
    inspector.hidden = !open;
    find('[data-action=inspect]').setAttribute('aria-expanded',String(open));
  }
  function render() {
    pilot.leave();
    $('openLab').hidden=!allowed();
    if (!allowed() && location.hash.split('/')[0]==='#lab') {
      history.replaceState(history.state,'','#chat');
    }
    const parts = location.hash.split('/');
    if (parts[0] !== '#lab') {
      if (lab.hidden) return;
      for (const dialog of all('dialog[open]')) dialog.close();
      graph?.destroy();
      graph=null;
      lab.hidden = true;
      $('app').hidden = false;
      if (deferredCatalog) {
        deferredCatalog = false;
        AquaProviders.migrateFree();
      }
      $('openLab').focus();
      return;
    }
    const entering = lab.hidden;
    if (!$('settingsOverlay').hidden) $('settingsClose').click();
    closeAction();
    closeMenus();
    closeContext();
    setSidebar(false);
    $('app').hidden = true;
    lab.hidden = false;
    for (const dialog of all('dialog[open]')) dialog.close();
    view = ['network','api','execution','flow','agents','library','files'].includes(parts[1]) ? parts[1] : 'network';
    lastRoute = location.hash;
    for (const el of all('[data-section]')) el.setAttribute('aria-current',String(el.dataset.section===(sections[view]?view:'core')));
    for (const el of all('[data-view]')) el.setAttribute('aria-pressed',String(el.dataset.view===view));
    renderWorkspace(parts);
    if (entering) {
      work.tabIndex=-1;
      work.focus({preventScroll:true});
    }
  }
  function go(path) {
    if (path===location.hash) render();
    else location.hash = path;
  }
  $('openLab').onclick = () => go(lastRoute);
  for (const el of all('.back-chat')) el.onclick = () => go('#chat');
  for (const el of all('[data-action=inspect]')) el.onclick = () => inspect(inspector.hidden);
  const events = find('[data-action=events]');
  events.onclick = () => {
    const panel = find('#labEvents');
    panel.hidden = !panel.hidden;
    events.setAttribute('aria-expanded',String(!panel.hidden));
  };
  lab.addEventListener('keydown',event=>{
    if (event.key==='Escape' && !find('dialog[open]')) {
      if (!inspector.hidden) inspect(false);
      else if(lab.classList.contains('wide')) wide.click();
    }
  });
  desktop.addEventListener('change',render);
  const office = AquaOffice;
  // Keep the source colors available on white and use brighter inks on navy.
  const luminous=['#49e8d0','#52baff','#c795ff','#778fff','#ff7479','#ffbc56',
    '#60e2ae','#54dbff','#ef80d5','#8eaafa','#ff819d','#67dad7'];
  const palette=new Map(office.children('core').map((d,i)=>[d.id,luminous[i]]));
  function ink(node){
    if(node.id==='core')return 'var(--accent-lab)';
    return 'light-dark('+node.color+','+((typeof AquaFlow!=='undefined'&&AquaFlow.NEON[node.department])||palette.get(node.department)||({api:'#76b2ef',shield:'#ff92b9'}[node.icon])||'#66dcdc')+')';
  }
  for(const department of office.children('core')){
    const shortcut=button(department.label,()=>enter(department));
    shortcut.dataset.dept=department.id;
    shortcut.style.setProperty('--tone',ink(department));
    shortcut.append(text('small',office.children(department.id).length));
    find('#labDepartments').append(shortcut);
  }
  let current = office.get('core');
  let selection = current;
  const tools = find('.lab-tools');
  const searchDialog = document.createElement('dialog');
  searchDialog.className = 'lab-search';
  searchDialog.setAttribute('aria-label','Room directory');
  searchDialog.innerHTML = '<div class="lab-heading">Room directory</div><input type="search" aria-label="Search rooms" placeholder="Search names and descriptions"><div class="results"></div>';
  lab.append(searchDialog);
  const query = searchDialog.querySelector('input');
  searchDialog.firstChild.append(button('Close directory',()=>searchDialog.close(),'close',true));
  function enter(room) {
    if (searchDialog.open) searchDialog.close();
    go('#lab/network/'+room.id);
  }
  function row(room,subtitle,action=()=>enter(room)) {
    const item = button(room.name,action,room.icon);
    item.className = 'lab-row';
    item.style.setProperty('--tone',ink(room));
    const label = text('span',room.name);
    if (subtitle) label.append(text('small',subtitle));
    item.lastChild.replaceWith(label);
    item.insertAdjacentHTML('beforeend',icon('next'));
    return item;
  }
  function results() {
    const matches=office.search(query.value);
    const list=searchDialog.querySelector('.results');
    list.replaceChildren(...matches.map(room=>row(room,office.path(room.id).slice(0,-1).map(n=>n.name).join(' / '))));
    if (!matches.length) list.append(text('p','No matching rooms.'));
    list.scrollTop=0;
  }
  query.oninput = results;
  query.onkeydown = event=>{
    if (event.key==='Enter') { event.preventDefault(); searchDialog.querySelector('.results button')?.click(); }
  };
  function showDirectory() {
    query.value='';
    results();
    searchDialog.showModal();
    query.focus();
  }
  const searchButton=button('Room directory',showDirectory,'search');
  // Demo load is off by default and always labelled; it never replaces real activity.
  let demoOn=false;
  const demoButton=button('Demo load',()=>{
    demoOn=!demoOn;
    demoButton.setAttribute('aria-pressed',String(demoOn));
    graph?.flow?.setDemo(demoOn);
  },'layers');
  demoButton.classList.add('demo-toggle');
  demoButton.title='Demo load: simulated heavy traffic for screenshots (clearly labelled DEMO)';
  demoButton.setAttribute('aria-pressed','false');
  window.aquaNetwork={get flow(){return graph?.flow||null},setDemo:on=>{if(demoOn!==!!on)demoButton.click();return demoOn}};
  tools.append(searchButton);
  function breadcrumb() {
    const path=find('.lab-path');
    path.replaceChildren(text('span','Aqua Lab'));
    for (const room of office.path(current.id)) {
      path.insertAdjacentHTML('beforeend',icon('next'));
      path.append(button(room.label,()=>enter(room)));
    }
  }
  function describe(room) {
    selection=room;
    const kids=office.children(room.id);
    const parent=office.get(room.parentId);
    const badge=text('div','','lab-badge');
    badge.style.setProperty('--tone',ink(room));
    if (parent) badge.innerHTML=icon(room.icon);
    else badge.innerHTML='<img src="aqua.svg" alt="">';
    detail.replaceChildren(badge,text('h3',room.name),text('p',room.description));
    if(parent) detail.append(text('div','Unassigned','offline'));
    const count=AquaCatalog.filter(r=>r.room===room.id||r.department===room.id).length;
    if(count) detail.append(button('View '+count+' catalog entries',()=>go('#lab/library/'+room.id),'book'));
    if (room!==current && kids.length) detail.append(button('Enter '+room.kind.toLowerCase(),()=>enter(room),'next'));
    if (parent) {
      detail.append(text('h4','Parent'),row(parent));
      detail.append(text('h4','Future capability'),text('p',room.capabilityTags.join(', ')));
      detail.append(text('p','Input · '+room.plannedInputs.join(', ')),text('p','Output · '+room.plannedOutputs.join(', ')));
    }
    if (!parent) {
      const stats=text('div','','lab-stats');
      for(const kind of ['Department','Room','Station']) {
        const count=text('span',office.rooms.filter(r=>r.kind===kind).length);
        count.append(text('small',kind+'s'));
        stats.append(count);
      }
      detail.append(stats);
    }
    if (kids.length) {
      const label = room===office.get('core')?'Departments':room.kind==='Department'?'Rooms':'Stations';
      detail.append(text('h4',label+' · '+kids.length));
      for(const child of kids) detail.append(row(child));
    }
    // Surface adjacent departments even when the canvas is scoped to a single branch.
    const within=id=>id===room.id || id.startsWith(room.id+'.');
    const linked=office.links.filter(e=>parent && office.get(e.toRoomId).parentId!==e.fromRoomId &&
      within(e.fromRoomId)!==within(e.toRoomId) && !activeRoutes.some(r=>r.link===e));
    if(linked.length) detail.append(text('h4','Planned connections'));
    for(const e of linked) {
      const out=within(e.fromRoomId);
      detail.append(row(office.get(out?e.toRoomId:e.fromRoomId),(out?'To':'From')+' · '+e.purpose));
    }
    const info=document.createElement('details');
    info.append(text('summary','Directory ID'),text('code',room.id));
    detail.append(info);
    detail.scrollTop=0;
  }
  /** @typedef {{layoutVersion:1, mode:string, focusRoomId:string, camera:{x:number,y:number,scale:number}, filters:{kind:string,department:string,classification:string,focus:string}, selection:string}} GraphView */
  const defaultFilters=()=>({kind:'',department:'',classification:'planned',focus:''});
  /** @type {GraphView} */
  const state={layoutVersion:1,mode:'network',focusRoomId:'core',camera:{x:0,y:0,scale:1},filters:defaultFilters(),selection:'core'};
  let graph;
  let networkEdge;
  let activeRoutes=[];
  const filterDialog=document.createElement('dialog');
  filterDialog.className='lab-search filters';
  filterDialog.setAttribute('aria-label','Map filters');
  lab.append(filterDialog);
  function showFilters() {
    const header=text('div','Map filters','lab-heading');
    header.append(button('Close filters',()=>filterDialog.close(),'close',true));
    filterDialog.replaceChildren(header);
    function optionField(title,key,values) {
      const field=text('label',title);
      const select=document.createElement('select');
      for (const [value,name] of values) select.add(new Option(name,value));
      select.value=state.filters[key];
      select.onchange=()=>{state.filters[key]=select.value;drawNetwork()};
      field.append(select);
      filterDialog.append(field);
    }
    optionField('Department','department',[['','All departments'],...office.children('core').map(n=>[n.id,n.name])]);
    optionField('Relationship','kind',[['','All types'],...Object.entries(office.kinds).map(([key,[name]])=>[key,name])]);
    optionField('Connections','classification',[['planned','Planned architecture'],['observed','Observed handoffs']]);
    filterDialog.append(button('Clear filters',()=>{state.filters=defaultFilters();drawNetwork();filterDialog.close()}),
      button('Done',()=>filterDialog.close()));
    filterDialog.showModal();
  }
  function mapNode(node) {
    const center=node.id==='core';
    const el=button(node.name,()=>{
      if (view==='api') return describeApi(node);
      if (center) return node===current?selectNode(node):enter(node);
      if (!networkEdge && selection===node && office.children(node.id).length) return enter(node);
      selectNode(node);
    });
    const children=view==='api'?[]:office.children(node.id);
    el.className='office-node'+(center?' hub':'');
    el.style.setProperty('--tone',ink(node));
    const disc=text('span','','disc');
    if(node.id==='core') disc.innerHTML='<img src="aqua.svg" alt="">';
    else disc.innerHTML=icon(node.icon);
    const caption=text('span',node.label,'caption');
    if(children.length && !center) {
      caption.append(text('small',children.length+(node.kind==='Department'?' rooms':' stations')));
    }
    if(center) disc.prepend(OfficeMap.orbit());
    el.replaceChildren(disc,caption);
    return el;
  }
  function selectNode(node) {
    networkEdge=null;
    state.selection=node.id;
    describe(node);
    inspect(true);
    graph?.highlight(node.id);
    focusDetails();
    if (node!==current) {
      const focus=button(state.filters.focus===node.id?'Show all routes':'Focus routes',()=>{
        state.filters.focus=state.filters.focus===node.id?'':node.id;
        drawNetwork();
      },'focus');
      detail.querySelector('.offline').after(focus);
    }
    showRoutes(node);
  }
  function showRoutes(node) {
    const relevant=activeRoutes.filter(r=>(r.from===node.id||r.to===node.id) &&
      office.get(r.link.toRoomId).parentId!==r.link.fromRoomId);
    if (!relevant.length) return;
    const block=text('section','');
    block.append(text('h4','Planned routes'));
    for (const route of relevant) {
      const link=route.link;
      const a=office.get(link.fromRoomId),b=office.get(link.toRoomId);
      block.append(row({...b,name:a.name+' → '+b.name},office.kinds[link.kind][0],()=>edgeDetail(route)));
    }
    detail.lastChild.before(block);
  }
  function focusDetails() {
    if (document.activeElement?.matches(':focus-visible') && !find('dialog[open]')) {
      detail.tabIndex=-1;
      detail.focus({preventScroll:true});
    }
  }
  function edgeDetail(route) {
    if(view==='network') networkEdge=route.link.id;
    const {link,from,to}=route;
    const lookup=view==='api'?id=>api.nodes.find(n=>n.id===id):office.get;
    const a=lookup(link.fromRoomId),b=lookup(link.toRoomId);
    graph?.highlight(link.id);
    inspect(true);
    const jump=n=>view==='api'?describeApi(n):enter(n);
    detail.replaceChildren(text('div','Planned connection','planned-label'),
      text('h3',lookup(from).label+' → '+lookup(to).label),text('p',link.purpose),
      text('h4','Direction'),row(a,'From',()=>jump(a)),row(b,'To',()=>jump(b)),
      text('h4','Relationship'),text('p',office.kinds[link.kind][0]),
      text('h4','Allowed data type'),text('p',link.dataType),
      text('h4','Future capability'),text('p',link.capability),text('div','Runtime not connected','offline'));
    const extra=document.createElement('details');
    extra.append(text('summary','Connection ID'),text('code',link.id));
    detail.append(extra);
    detail.scrollTop=0;
    focusDetails();
  }
  function drawMap(nodes,routes,mode,layoutNodes=nodes) {
    graph?.destroy();
    const meter=text('output','100%');
    meter.setAttribute('aria-label','Zoom');
    const controls=text('div','','map-controls');
    controls.append(button('Zoom out',()=>graph.zoom(.8),'minus',true),meter,
      button('Zoom in',()=>graph.zoom(1.25),'plus',true),
      button('Fit map',()=>graph.reset(),'fit',true),
      button('Reset view',resetView,'reset',true));
    graph=OfficeMap.mount(stage,{nodes,layoutNodes,routes,mode,ink,lookup:office.get,children:office.children,camera:mode==='api'?apiCamera:state.camera,kindTable:office.kinds,makeNode:mapNode,
      onEdge:edgeDetail,onLevel:node=>enter(node||office.get(current.parentId)),
      onScale:scale=>meter.textContent=Math.round(scale*100)+'%',
      flow:{source:pilot.enabled?since=>pilot.activity(since):null,onClear:()=>{
        if(!graph)return;
        networkEdge=null;state.selection=current.id;describe(current);showRoutes(current);
        if(current.id==='core')inspect(false);
        for(const c of stage.querySelectorAll('.office-node.selected'))c.classList.remove('selected');
      }}});
    if(graph.flow){
      graph.flow.setDemo(demoOn);
      demoButton.setAttribute('aria-pressed',String(demoOn));
    }
    stage.append(controls);
    navigation(mode);
    const legend=text('div','','map-legend');
    // LEGEND
    const summary=button('Planned connections',()=>{key.hidden=!key.hidden;summary.setAttribute('aria-expanded',String(!key.hidden))});
    const key=text('div','','legend-key');
    key.hidden=true;
    summary.setAttribute('aria-expanded','false');
    for(const [kind,[name,color,pattern]] of Object.entries(office.kinds)) {
      const line=text('span',name);
      const sample=document.createElementNS('http://www.w3.org/2000/svg','svg');
      sample.innerHTML='<path d="M0 9H30" stroke="'+color+'" stroke-width="2" stroke-dasharray="'+pattern+'"/>';
      line.prepend(sample);
      key.append(line);
    }
    if(mode==='network') key.append(text('p','Points mark rooms and stations. Zoom to reveal labels. All paths are inactive plans.'));
    legend.append(key,summary);
    if(routes.length) stage.append(legend);
  }
  function navigation(mode){
    stage.querySelectorAll('.map-back,.map-stats,.map-message').forEach(el=>el.remove());
    if (mode==='network' && current.parentId) {
      const back=button('Back to '+office.get(current.parentId).label,()=>enter(office.get(current.parentId)),'back');
      back.className='map-back';
      stage.append(back);
    }
    if(mode==='network' && current.id==='core') {
      const counts=text('div','','map-stats');
      for(const kind of ['Department','Room','Station']){
        counts.append(text('strong',office.rooms.filter(n=>n.kind===kind).length),kind.toLowerCase()+'s');
      }
      stage.append(counts);
    }
  }
  function resetView() {
    if(view==='network') {
      state.filters=defaultFilters();
      networkEdge=null;
      state.selection='core';
      graph?.destroy(); graph=null;
    }
    if(view==='api') describeApi(null);
    graph?.reset();
    if (view==='network') enter(office.get('core'));
  }
  function drawNetwork() {
    tools.replaceChildren(searchButton,demoButton,button('Filters',showFilters,'filter'));
    const filters=state.filters;
    const filtered=filters.department||filters.focus||filters.kind||filters.classification==='observed';
    tools.lastChild.setAttribute('aria-pressed',String(Boolean(filtered)));
    const kids=office.children(current.id);
    const nodes=office.rooms;
    activeRoutes=OfficeMap.project(office,nodes,filters);
    const visible=new Set(activeRoutes.flatMap(r=>[r.from,r.to]));
    const subset=filtered && visible.size ? nodes.filter(n=>n===current || visible.has(n.id)):nodes;
    drawMap(subset,activeRoutes,'network',nodes);
    if (!activeRoutes.length && (filtered||kids.length)) {
      const message=text('div',filters.classification==='observed'?'No recorded handoffs':'No matching routes','map-message');
      message.append(button('Clear filters',()=>{state.filters=defaultFilters();drawNetwork()}));
      stage.append(message);
    }
    if (filters.focus) {
      const clear=button('Exit focus',()=>{filters.focus='';drawNetwork()},'close');
      clear.className='exit-focus';
      stage.append(clear);
    }
    const restored=activeRoutes.find(r=>r.link.id===networkEdge);
    if (restored) return edgeDetail(restored);
    networkEdge=null;
    const selected=subset.find(n=>n.id===state.selection)||current;
    if(selected===current) {
      describe(current);
      showRoutes(current);
    } else selectNode(selected);
    graph.highlight(selected.id);
  }
  function openNetwork(parts) {
    const next=office.get(parts[2])||office.get('core');
    const changed=current!==next;
    current=next;
    state.focusRoomId=next.id;
    state.selection=next.id;
    networkEdge=null;
    for(const shortcut of all('[data-dept]'))shortcut.setAttribute('aria-current',String(next.department===shortcut.dataset.dept));
    breadcrumb();
    if(!graph || !find('.network') || Object.values(state.filters).some(x=>x && x!=='planned')){
      state.filters=defaultFilters();
      drawNetwork();
    }else{
      navigation('network');
      describe(next);
      showRoutes(next);
      graph.highlight(next.id);
    }
    if(changed)graph.fly(next);
    inspect(!office.children(next.id).length);
    if (parts[2] && !office.get(parts[2])) {
      const warning=text('div','Room unavailable','map-message');
      warning.append(button('Show Aqua Core',()=>enter(office.get('core'))));
      stage.append(warning);
    }
  }
  const api=LabSource.api;
  const snapshot=LabSource.read();
  for (const tab of all('[data-view]')) tab.onclick=()=>go('#lab/'+tab.dataset.view+'/'+current.id);
  find('[data-section=core]').onclick=()=>enter(current);
  const sections={api:'API Network',agents:'Agent Center',library:'Libraries',files:'Project files'};
  for(const key of Object.keys(sections)) find('[data-section='+key+']').onclick=()=>go('#lab/'+key);
  const center=AquaCenter({stage,office,text,button,icon,ink,go,enter,remember:path=>{
    history.replaceState(history.state,'',path);
    lastRoute=path;
  }});

  function describeApi(node) {
    graph.highlight(node?.id);
    detail.replaceChildren(text('div','Planned architecture','planned-label'),
      text('h3',node?.name||'API Network'),
      text('p',node?.description||'The proposed path from a chat mode to a response. Select a component to inspect its dependencies.'),
      text('div',pilot.enabled?'Local launcher · planned topology':'Runtime not connected','offline'));
    pilot.apiSummary(detail);
    if(!pilot.enabled&&(!node || ['adapters','model'].includes(node.id))) {
      detail.append(text('h4','Provider status'));
      for(const field of ['Configured','Tested','Available','Disabled']) {
        const pair=text('div',field,'api-pair');
        pair.append(text('span','Unknown'));
        detail.append(pair);
      }
    }
    detail.append(text('h4',node?'Planned connections':'Components'));
    if (node) {
      for(const route of api.routes.filter(r=>[r.from,r.to].includes(node.id))) {
        const other=api.nodes.find(n=>n.id===(route.from===node.id?route.to:route.from));
        detail.append(row(other,(route.from===node.id?'To':'From')+' · '+route.link.purpose,()=>edgeDetail(route)));
      }
      detail.append(button('All components',()=>describeApi(null),'list'));
      inspect(true);
    } else for(const component of api.nodes) detail.append(row(component,'',()=>describeApi(component)));
    detail.scrollTop=0;
  }
  function emptyState(title,copy,glyph) {
    const block=text('div','','lab-empty');
    block.innerHTML=icon(glyph);
    block.append(text('h3',title),text('p',copy));
    stage.replaceChildren(block);
    detail.replaceChildren(text('h3',view==='execution'?'Execution':'Information flow'),
      text('div','Runtime not connected','offline'),text('p',copy));
  }
  function drawFlow() {
    const planned=button('Planned architecture',()=>{
      const active=planned.getAttribute('aria-pressed')!=='true';
      planned.setAttribute('aria-pressed',String(active));
      if (!active) {
        pilot.flow(detail,inspect)||emptyState('No recorded handoffs','Observed routes and measured volumes will appear when a runtime is connected.','flow');
        return;
      }
      const routes=OfficeMap.project(office,[office.get('core'),...office.children('core')],defaultFilters())
        .filter(r=>r.link.kind!=='assignment');
      const list=text('div','','flow-list');
      const head=text('div','Source','flow-head');
      head.append(text('span','Recipient'));
      list.append(head);
      detail.replaceChildren(text('h3','Planned architecture'),text('p','Select a route to inspect its purpose. All lines have equal weight.'));
      for(const route of routes) {
        const from=office.get(route.from),to=office.get(route.to);
        const [kind,color,dash]=office.kinds[route.link.kind];
        const item=button(from.name+' to '+to.name+'. '+route.link.purpose,()=>{
          for(const el of list.querySelectorAll('button')) el.setAttribute('aria-pressed',String(el===item));
          edgeDetail(route);
        });
        item.replaceChildren(text('span',from.label));
        const line=text('span',kind);
        line.insertAdjacentHTML('beforeend','<svg viewBox="0 0 160 20" preserveAspectRatio="none" aria-hidden="true"><path stroke="'+color+'" stroke-dasharray="'+dash+'" d="M0 4C86 4 74 16 158 16"/><path stroke="'+color+'" d="m151 12 7 4-7 4"/></svg>');
        item.append(line,text('span',to.label));
        list.append(item);
      }
      stage.replaceChildren(list);
    });
    planned.setAttribute('aria-pressed','false');
    tools.append(planned);
    pilot.flow(detail,inspect)||emptyState('No recorded handoffs','Observed routes and measured volumes will appear when a runtime is connected.','flow');
  }
  const pilot=localWorkspace({stage,text,button,go,allowed,refreshLog:displayEvents});
  window.aquaLocalCommand=pilot.command;
  if(pilot.enabled && allowed()){
    prompt.placeholder='Ask Aqua · Local tools ready';
    find('.lab-top .offline').textContent='Local runtime locked';
  }
  if(pilot.enabled && typeof aquaLive==='function' && !aquaLive()){
    prompt.placeholder="Aqua isn't live yet · check back soon";
    find('.lab-top .offline').textContent="Aqua isn't live yet";
  }
  function renderWorkspace(parts) {
    if(view==='network' && graph && find('.map-viewport.network'))return openNetwork(parts);
    graph?.destroy();
    graph=null;
    tools.replaceChildren();
    find('.lab-views').hidden=!!sections[view];
    find('.lab-bar').hidden=!!sections[view];
    find('.lab-top [data-action=inspect]').hidden=(!!sections[view] && view!=='api') || (view==='execution'&&pilot.enabled);
    if (view!=='network') for(const el of all('[data-dept]'))el.removeAttribute('aria-current');
    lab.dataset.view=view;
    if (view==='network') return openNetwork(parts);
    inspect(false);
    const path=find('.lab-path');
    path.replaceChildren(text('span','Aqua Lab'));
    path.insertAdjacentHTML('beforeend',icon('next'));
    path.append(text('strong',sections[view]||'Aqua Core'));
    if (sections[view] && view!=='api'){
      center[view](parts[2]);
      if(view==='agents')pilot.watchAgents();
      return;
    }
    if (view==='api') {
      drawMap(api.nodes,api.routes,'api');
      describeApi(null);
    } else if (view==='execution') {
      if(pilot.enabled)return pilot.open();
      emptyState('No workflow to inspect','Dependencies and checkpoints will appear here when a workflow is recorded.','execution');
    } else drawFlow();
  }
  const eventPanel=find('#labEvents');
  const sort=button('Newest first',()=>{
    descending=!descending;
    sort.textContent=descending?'Newest first':'Oldest first';
    displayEvents();
  });
  let descending=true;
  const eventFilter=document.createElement('input');
  eventFilter.type='search';
  eventFilter.placeholder='Filter events';
  eventFilter.setAttribute('aria-label','Filter events');
  eventFilter.oninput=displayEvents;
  const eventList=text('div','');
  eventPanel.replaceChildren(eventFilter,sort,eventList);
  function displayEvents() {
    const term=eventFilter.value.trim().toLowerCase();
    const activity=[...snapshot.events,...LabSource.attempts(),...pilot.events()];
    events.querySelector('span').textContent=activity.length;
    const entries=activity.filter(event=>[event.eventType,event.safeSummary,event.status]
      .some(value=>value.toLowerCase().includes(term))).sort((a,b)=>descending?b.sequence-a.sequence:a.sequence-b.sequence);
    eventList.replaceChildren();
    if (!entries.length) eventList.append(text('p',activity.length?'No matching events':'No events recorded'));
    for (const event of entries) {
      const item=document.createElement('details');
      item.append(text('summary',[event.occurredAt,event.eventType,event.sourceRoomId+' → '+event.targetRoomId,event.status].join(' · ')),
        text('p',event.safeSummary));
      eventList.append(item);
    }
  }
  const clear=button('Clear API history',LabSource.clear);
  eventPanel.insertBefore(clear,eventList);
  clear.hidden=true;
  window.addEventListener('aqua-attempt',()=>{
    clear.hidden=!LabSource.attempts().length;
    displayEvents();
    center.updateRoute();
  });
  displayEvents();
  const apiCamera={x:0,y:0,scale:1};
  lab.addEventListener('keydown',event=>{
    if((event.ctrlKey||event.metaKey) && event.key.toLowerCase()==='k' && !find('dialog[open]')) {
      event.preventDefault();
      showDirectory();
    }
  });
  inspect(false);
  window.addEventListener('hashchange',render);
  render();
})();

'use strict';
// Research evidence and execution authority are intentionally independent.
function AquaCenter({stage,office,text,button,icon,ink,go,enter,remember}) {
  const departments=office.children('core');
  const libraries={all:'All entries',specialist:'Specialists',tool:'Tools',model:'Models',integration:'Integrations'};
  const types={role:'Role',agent:'Agent app',tool:'Tool',model:'Model',framework:'Framework'};
  const badges={role:'people',agent:'core',tool:'code',model:'layers',framework:'network'};
  const catalog=AquaCatalog;
  const trials={
    '01-20':'Compare with direct planning on a read-only fixture. Block shell access, writes and nested delegation.',
    '01-21':'Evaluate as an independent desktop baseline. Limit extensions to a read-only test repository.',
    'R02-29':'Use a fixed source set and score each citation against its passage. Keep external search disabled.',
    'R02-30':'Compare retrieval on a private fixture with keyword search. Check that every citation opens and no requests leave the machine.',
    '04-01':'First coding candidate for an isolated, disposable repository. Review a proposed patch and test it outside the worker.',
    '04-02':'Compare against OpenCode on the same repository. Check whether the proposed patch applies cleanly and passes the same tests.',
    'K07-32':'Compare retrieval on a sealed document set. Disable external connectors and scheduled jobs.',
    'K07-33':'Test separation of two workspaces with similarly named files. Exclude private documents and disable action tools.'
  };
  function pane(title,caption) {
    const page=text('div','','center-page');
    const head=text('header','');
    head.append(text('h1',title),text('p',caption));
    page.append(head);
    stage.replaceChildren(page);
    return page;
  }
  function field(name,options,change){
    const el=text('select','');
    el.setAttribute('aria-label',name);
    for(const [value,label] of options) el.add(new Option(label,value));
    el.onchange=()=>change(el.value);
    return el;
  }
  function searchBox(placeholder,change){
    const wrap=text('label','','cc-search');
    wrap.innerHTML=icon('search');
    const el=text('input','');
    el.placeholder=placeholder;
    el.type='search';
    el.setAttribute('aria-label',placeholder);
    el.oninput=()=>change(el.value.trim().toLowerCase());
    wrap.append(el);
    return wrap;
  }
  const departmentOptions=[['','All departments'],...departments.map(d=>[d.id,d.label])];
  function glyph(room,key){
    const b=text('span','','cc-mark');
    b.innerHTML=icon(key||room.icon);
    b.style.setProperty('--color',ink(room));
    return b;
  }
  function sourceLinks(raw) {
    const node=text('div','','cc-links');
    // Keep both the Markdown labels and bare URLs. Never render catalog HTML.
    const pattern=/\[([^\]]+)\]\((https:\/\/[^\s)]+)\)|(https:\/\/[^\s,]+)/g;
    let end=0;
    for(const hit of raw.matchAll(pattern)){
      const href=hit[2]||hit[3];
      if(!URL.canParse(href)) continue;
      const a=text('a',(hit[1]||new URL(href).hostname)+' ↗');
      a.href=href;
      a.target='_blank';
      a.rel='noopener noreferrer';
      a.title=href;
      node.append(raw.slice(end,hit.index),a);
      end=hit.index+hit[0].length;
    }
    node.append(raw.slice(end));
    return node;
  }
  function profile(r,box){
    const room=office.get(r.room);
    const department=office.get(r.department);
    const trail=text('div',r.id+'   /   '+types[r.type],'cc-id');
    const roomLink=button(department.label+'  /  '+room.name,()=>enter(room),'next');
    box.replaceChildren(trail,text('h2',r.name),roomLink,text('p',r.purpose));
    if(trials[r.id]) box.append(text('h4','Proposed trial'),text('p',trials[r.id]));
    const meta=text('dl','');
    for (const [k,v] of [
      ['Status',r.status+' · '+r.review],['Subdepartment',r.subdepartment],['Priority',r.priority+' · '+r.difficulty+' difficulty'],
      ['Local mode',r.mode],['Requirements',r.dependencies],['License & cost',r.license],
      ['Hardware estimate',r.hardware],['Overlap',r.overlap]
    ]) meta.append(text('dt',k),text('dd',v));
    if(['role','agent'].includes(r.type)) meta.append(text('dt','Authorized tools'),text('dd','None granted'));
    box.append(meta,text('h4','Sources'),sourceLinks(r.sources));
    const more=text('details','');
    more.append(text('summary','Integration status'));
    for (const label of ['Compatible','Installed','Tested','Available','Active','Failed or unavailable'])
      more.append(text('p',label+' · '+(label==='Active'?'No':label==='Available'?'Not enabled':'Unverified')));
    box.append(more);
    box.scrollTop=0;
  }
  function library(id){
    const scope=office.get(id);
    const initial=catalog.find(r=>r.id===id);
    let group='all',term='',dept=scope?.department||'',room=scope?.kind==='Room'?id:'',mode='',priority='',kind='',selected=initial;
    const page=pane('Capability libraries','Research across 12 departments. Select an entry to review its purpose, requirements and sources.');
    const tabs=text('div','','cc-tabs');
    const filters=text('div','','cc-filters');
    const area=text('div','','cc-split');
    const list=text('div','','cc-list');
    const info=text('aside','','cc-info');
    info.setAttribute('aria-label','Catalog details');
    const tally=text('div','','cc-count');
    tally.setAttribute('role','status');
    const deptField=field('Department',departmentOptions,x=>{dept=x;room='';renderList()});
    deptField.value=dept;
    const typeField=field('Entry type',[['','All types'],...Object.entries(types)],x=>{kind=x;group='all';renderList()});
    filters.append(searchBox('Search all fields',x=>{term=x;renderList()}),deptField,typeField,
      field('Local mode',[['','All modes'],...['Offline','Local+network','Hosted','Role only'].map(v=>[v,v])],x=>{mode=x;renderList()}),
      field('Priority',[['','Priority'],...['P0','P1','P2','Skip'].map(v=>[v,v])],x=>{priority=x;renderList()}));
    for(const [id,label] of Object.entries(libraries)){
      const tab=button(label,()=>{group=id;kind=typeField.value='';renderList()});
      tab.dataset.group=id;
      tab.append(text('small',catalog.filter(r=>id==='all'||r.library===id).length));
      tabs.append(tab);
    }
    const index=catalog.map(r=>[r,Object.values(r).join(' ').toLowerCase()+' '+office.get(r.room).name.toLowerCase()]);
    function renderList(){
      for (const tab of tabs.children) tab.setAttribute('aria-pressed',String(tab.dataset.group===group));
      const rows=index.filter(([r,s])=>(group==='all'||r.library===group)&&(!kind||r.type===kind)&&(!dept||r.department===dept)&&(!room||r.room===room)&&(!mode||r.mode===mode)&&(!priority||r.priority===priority)&&term.split(/\s+/).every(t=>s.includes(t))).map(([r])=>r);
      if(!rows.includes(selected)) selected=rows[0];
      tally.replaceChildren(text('span',rows.length+' results'));
      if(room) tally.append(button(office.get(room).name,()=>{room='';renderList()},'close'));
      const frag=document.createDocumentFragment();
      for(const r of rows){
        const d=office.get(r.department);
        const row=button(r.name,()=>{
          list.querySelector('[aria-current=true]')?.removeAttribute('aria-current');
          row.setAttribute('aria-current','true');
          profile(selected=r,info);
        });
        row.dataset.entry=r.id;
        if(r===selected) row.setAttribute('aria-current','true');
        const title=text('span',r.name);
        title.append(text('small',d.label+'  /  '+r.subdepartment));
        row.replaceChildren(glyph(d,badges[r.type]),title,text('small',types[r.type]),text('code',r.priority));
        frag.append(row);
      }
      if(!rows.length) frag.append(text('p','No matches. Try removing a filter.'));
      list.replaceChildren(frag);
      if(selected) profile(selected,info);
      else info.replaceChildren();
      list.scrollTop=0;
      list.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'});
    }
    area.append(list,info);
    page.append(tabs,filters,tally,area);
    renderList();
  }
  // Each strand represents exactly one catalog record. No activity timer.
  function assignmentMap(entries,choose,pick){
    const body=text('div','','cc-assignment');
    const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');
    svg.setAttribute('viewBox','0 0 600 240');
    svg.setAttribute('preserveAspectRatio','none');
    svg.setAttribute('aria-hidden','true');
    const hub=button('All departments',()=>choose(''));
    hub.className='cc-hub';
    hub.replaceChildren(text('strong',entries.length),text('small',entries[0].type==='role'?'Roles':'Apps'));
    const rows=departments.map(d=>entries.filter(r=>r.department===d.id));
    const split=Math.ceil(rows.length/2);
    body.append(svg,hub);
    for(const [i,d] of departments.entries()){
      const sign=i<split?-1:1;
      const lane=i%split;
      const names=rows[i];
      const count=names.length;
      const b=button(d.label+' · '+count,()=>choose(d.id));
      b.replaceChildren(text('span',d.label),text('small',count));
      b.dataset.branch=d.id;
      b.style.setProperty('--color',ink(d));
      b.style[sign<0?'left':'right']='0';
      b.style.top=(lane+.5)*100/split+'%';
      b.disabled=!count;
      body.append(b);
      const startX=sign<0?2:598,baseY=(lane+.5)*240/split;
      const g=document.createElementNS(svg.namespaceURI,'g');
      g.dataset.group=d.id;
      g.style.color=ink(d);
      const sideRows=rows.slice(i<split?0:split,i<split?split:undefined);
      const total=sideRows.flat().length;
      const before=sideRows.slice(0,lane).flat().length;
      for(const [j,entry] of names.entries()){
        const t=(before+j+.5)/total;
        const angle=(t-.5)*2.56;
        const x=300+sign*(95*Math.cos(angle));
        const y=120+103*Math.sin(angle);
        const track=document.createElementNS(svg.namespaceURI,'path');
        const startY=baseY+(j-(count-1)/2)*2.6;
        const bend=sign*(58+56*t);
        track.setAttribute('d','M'+startX+' '+startY+' C'+(startX-sign*128)+' '+startY+' '+(x+bend)+' '+y+' '+x+' '+y);
        track.dataset.strand=entry.id;
        const pin=document.createElementNS(svg.namespaceURI,'circle');
        pin.setAttribute('cx',x);pin.setAttribute('cy',y);pin.setAttribute('r','2.6');
        for(const target of [track,pin]){
          const title=document.createElementNS(svg.namespaceURI,'title');
          title.textContent=entry.name;
          target.append(title);
          target.onclick=()=>pick(entry);
        }
        g.append(track,pin);
      }
      svg.append(g);
    }
    return body;
  }
  function collectionLink(page,isAgency){
    const switcher=text('div','','cc-toggle cc-collection');
    const home=button('Aqua',()=>go('#lab/agents'),'core');
    const profiles=button('Agency Agents',()=>go('#lab/agents/agency'),'people');
    profiles.append(text('small',AgencyProfiles.length));
    profiles.setAttribute('aria-pressed',String(isAgency));
    home.setAttribute('aria-pressed',String(!isAgency));
    switcher.append(home,profiles);
    page.querySelector('header').append(switcher);
  }
  function agency(){
    const page=pane('Agency Agents','');
    page.classList.add('cc-agency');
    collectionLink(page,true);
    const groups=Array.from(new Set(AgencyProfiles.map(p=>p.division))).sort();
    const colors=['#7cb7fa','#ee96dc','#65dfd8','#81dc9d','#e8af78','#bdadff'];
    const symbols=['book','design','code','ops','layers','globe','plus','flow','api','core','list','search','ops','shield','layers','intel','people','check'];
    const people=[...AgencyProfiles].sort((a,b)=>Number(b.name==='Agents Orchestrator')-Number(a.name==='Agents Orchestrator')||a.name.localeCompare(b.name));
    const toolbar=text('div','','cc-filters');
    const area=text('div','','cc-split');
    const list=text('div','','agency-list');
    const info=text('aside','','cc-info agency-info');
    const summary=text('div','','cc-count');
    summary.setAttribute('role','status');
    const prefix='#lab/agents/agency';
    const profilePath=p=>prefix+'/'+p.id.split('/').map(encodeURIComponent).join('/');
    const requested=people.find(p=>profilePath(p)===location.hash);
    let chosen=requested||people[0],query='',division='';
    const search=searchBox('Search Agency Agents',s=>{query=s;render()});
    const filter=field('Division',[['','All divisions'],...groups.map(g=>[g,g+' · '+people.filter(p=>p.division===g).length])],g=>{division=g;render()});
    const reset=button('Reset',()=>{
      division=filter.value=query=search.querySelector('input').value='';
      chosen=people[0];remember(prefix);render();
    },'reset');
    toolbar.append(search,filter,reset);
    area.append(list,info);
    page.append(toolbar,summary,area);
    function badge(person){
      const i=groups.indexOf(person.division);
      const b=text('span','','cc-mark');
      b.innerHTML=icon(symbols[i]||'people');
      b.style.setProperty('--color','light-dark(var(--accent-lab),'+colors[i%colors.length]+')');
      return b;
    }
    function show(){
      for(const b of list.querySelectorAll('button'))b.setAttribute('aria-current',String(b.dataset.profile===chosen?.id));
      info.replaceChildren();
      if(!chosen)return;
      info.append(badge(chosen),text('div',chosen.division+'   /   Cataloged','cc-id'),text('h2',chosen.name),text('p',chosen.description));
      if(chosen.character) info.append(text('h4','Working style'),text('p',chosen.character));
      if(chosen.sections.length) info.append(text('h4','In the source profile'),text('p',chosen.sections.join(' · ')));
      info.append(text('h4','Aqua access'),text('p','Reference only. No runner, tools or permissions assigned.'),text('hr',''),
        sourceLinks('[Original on GitHub]('+chosen.url+')'),text('small','MIT · © 2025 AgentLand Contributors'));
      info.scrollTop=0;
    }
    function render(){
      const rows=people.filter(p=>(!division||division===p.division)&&[p.name,p.description,p.division,p.summary].join(' ').toLowerCase().includes(query));
      if(!rows.includes(chosen)){
        chosen=rows[0];
        remember(prefix);
      }
      summary.textContent=rows.length+' of '+people.length+' profiles   ·   '+(division||groups.length+' divisions')+'   ·   Reference collection';
      const frag=document.createDocumentFragment();
      for(const person of rows){
        const b=button(person.name,()=>{chosen=person;remember(profilePath(person));show()});
        b.dataset.profile=person.id;
        const title=text('span',person.name);
        title.append(text('small',person.division));
        b.replaceChildren(badge(person),title,text('p',person.summary||person.description));
        frag.append(b);
      }
      if(!rows.length)frag.append(text('p','No matching profiles. Reset to see all divisions.'));
      list.replaceChildren(frag);
      list.scrollTop=0;
      show();
    }
    render();
    if(requested) list.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'});
  }
  function agents(collection){
    if(collection==='agency')return agency();
    const page=pane('Workforce overview','');
    page.classList.add('cc-agents');
    collectionLink(page,false);
    const metrics=text('div','','cc-metrics');
    const roles=catalog.filter(r=>r.type==='role'),apps=catalog.filter(r=>r.type==='agent');
    for(const [label,val,key] of [['Role profiles',roles.length,'people'],['Agent apps',apps.length,'layers'],['Working','—','execution'],['Available','—','check'],['Waiting','—','terminal']]){
      const tile=text('div','');
      tile.innerHTML=icon(key);
      tile.append(text('span',label),text('strong',val));
      if(val==='—') tile.title='Unknown · no worker telemetry';
      metrics.append(tile);
    }
    const grid=text('div','','cc-dashboard');
    const assignments=text('section','','cc-panel');
    const top=text('div','','cc-top');
    const toggle=text('div','','cc-toggle');
    const rolesButton=button('Roles',()=>switchTo(roles)),appsButton=button('Apps',()=>switchTo(apps));
    toggle.append(rolesButton,appsButton);
    top.append(text('strong','Department assignments'),toggle);
    const route=text('section','','cc-panel cc-destination');
    const link=button('API Network',()=>go('#lab/api'),'next');
    const title=text('div','','cc-top');
    title.append(text('strong','Execution route'),link);
    route.append(title);
    for(const [label,val,key] of [['Worker server','Disconnected','layers'],['Chat API','No request','api'],['API latency','Unmeasured','ops'],['Last attempt','No record','file']]){
      const item=text('div','','cc-dest-row');
      item.innerHTML=icon(key);
      item.append(text('span',label),text('strong',val));
      route.append(item);
    }
    route.title='Latest Chat request in this tab. Temporary chats are excluded. Time includes response download and JSON decoding.';
    updateRoute();
    const roster=text('section','','cc-panel cc-roster');
    const filter=text('div','','cc-top');
    const heading=text('strong','');
    let dept='',term='',entries=roles,selected=null,map;
    const selector=field('Filter by department',departmentOptions,choose);
    const search=searchBox('Find a profile',t=>{term=t;renderRoster()});
    filter.append(heading,search,selector);
    const people=text('div','','cc-list');
    roster.append(filter,people);
    const inspector=text('aside','','cc-info');
    inspector.setAttribute('aria-label','Profile inspector');
    grid.append(assignments,route,roster,inspector);
    page.append(metrics,grid);
    function choose(id){
      dept=selector.value=dept===id?'':id;
      renderRoster();
    }
    function switchTo(group){
      entries=group;
      dept=term=search.querySelector('input').value=selector.value='';
      rolesButton.setAttribute('aria-pressed',String(entries===roles));
      appsButton.setAttribute('aria-pressed',String(entries===apps));
      map=assignmentMap(entries,choose,r=>{
        selected=r;
        dept=selector.value=r.department;
        term=search.querySelector('input').value='';
        renderRoster();
        people.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'});
      });
      assignments.replaceChildren(top,map);
      renderRoster();
    }
    function renderRoster(){
      const rows=entries.filter(r=>(!dept||r.department===dept)&&[r.id,r.name,r.subdepartment,r.purpose].join(' ').toLowerCase().includes(term));
      if(!rows.includes(selected)) selected=rows[0];
      heading.textContent=(entries===roles?'Role directory':'Agent apps')+'  ·  '+rows.length;
      for(const el of map.querySelectorAll('[data-branch]')) el.setAttribute('aria-pressed',String(el.dataset.branch===dept));
      for(const g of map.querySelectorAll('g')) g.classList.toggle('cc-faint',!!dept&&g.dataset.group!==dept);
      people.replaceChildren();
      for(const r of rows){
        const d=office.get(r.department);
        const row=button(r.name,()=>{selected=r;show()});
        row.dataset.person=r.id;
        const name=text('span',r.name);
        name.append(text('small',r.subdepartment));
        row.replaceChildren(glyph(d),name,text('small',d.label),text('span','Cataloged','cc-tag'));
        people.append(row);
      }
      people.scrollTop=0;
      if(!rows.length)people.append(text('p','No matching profiles.'));
      show();
    }
    function show(){
      const r=selected;
      for(const row of people.children)row.setAttribute('aria-current',String(row.dataset.person===r?.id));
      for(const path of map.querySelectorAll('path')) path.classList.toggle('cc-selected',path.dataset.strand===r?.id);
      inspector.replaceChildren();
      if(!r)return;
      const d=office.get(r.department);
      const label=text('div',r.id+'    /    '+d.label,'cc-id');
      inspector.append(label,text('h2',r.name),text('p',r.purpose),text('h4','Execution'),text('p','Unassigned · no tools authorized'),
        button('View library record',()=>go('#lab/library/'+r.id),'book'));
      inspector.scrollTop=0;
    }
    switchTo(roles);
  }
  function files(){
    const page=pane('Project files','Local to this browser. Clearing site data removes these files. Download important versions for safekeeping.');
    const bar=text('div','','cc-filters');
    const area=text('div','','cc-split');
    const list=text('div','','cc-list');
    const info=text('aside','','cc-info');
    const status=text('div','','cc-count');
    status.setAttribute('role','status');
    const input=text('input','','cc-input');
    input.placeholder='New project name';
    input.maxLength=64;
    input.setAttribute('aria-label','New project name');
    const project=field('Project',[],update);
    const upload=text('input','');
    upload.type='file';
    upload.hidden=true;
    upload.setAttribute('aria-label','Choose a project file');
    const add=button('Add file',()=>upload.click(),'plus');
    add.className='cc-primary';
    let records=[],active,filter='';
    const search=searchBox('Find a file',s=>{filter=s;update()});
    bar.append(project,input,search,upload,add);
    area.append(list,info);
    page.append(bar,status,area);
    const size=n=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KB':(n/1048576).toFixed(2)+' MB';
    function update(){
      input.hidden=!!project.value;
      const rows=records.filter(r=>r.project===project.value&&r.name.toLowerCase().includes(filter));
      if(!rows.includes(active))active=rows[0];
      status.textContent=rows.length+' file versions · '+size(rows.reduce((n,r)=>n+r.size,0))+' · 10 MB limit per file';
      list.replaceChildren();
      if(!rows.length)list.append(text('p',filter?'No matching files.':project.value?'Add a file to this project. Files with the same name get a new version.':'Enter a project name and add its first file.'));
      for(const r of rows){
        const b=button(r.name,()=>{active=r;inspect()});
        const label=text('span',r.name);
        label.append(text('small',new Date(r.created).toLocaleString()));
        b.dataset.file=r.id;
        b.replaceChildren(glyph(office.get('documents'),'file'),label,text('small',size(r.size)),text('code','v'+r.version));
        list.append(b);
      }
      inspect();
    }
    function inspect(){
      for (const b of list.querySelectorAll('button')) b.setAttribute('aria-current',String(b.dataset.file===active?.id));
      info.replaceChildren();
      const r=active;
      if(!r){
        info.append(text('h2','Version history'),text('p','Each version has a SHA-256 checksum. Downloads are verified before saving. Files stay separate from chat attachments.'));
        return;
      }
      const download=button('Download',async()=>{
        download.disabled=true;
        try{
          const blob=await ProjectFiles.read(r);
          const link=text('a','');
          link.href=URL.createObjectURL(blob);
          link.download=r.name;
          link.click();
          setTimeout(()=>URL.revokeObjectURL(link.href),30000);
          status.textContent='Checksum verified · download requested';
        }catch{status.textContent='File missing or checksum mismatch. Download stopped.'}
        finally{download.disabled=false}
      },'file');
      const erase=button('Delete version',()=>{
        const confirm=button('Delete permanently',async()=>{
          try{
            if(!await ProjectFiles.remove(r))throw Error();
            await refresh(r.project);
          }catch{status.textContent='Deletion could not be confirmed. Reopen Project files to check.'}
        });
        erase.replaceWith(text('p','Permanently delete version '+r.version+'?'),confirm,button('Cancel',inspect));
      });
      info.append(text('div',r.project+'  /  v'+r.version,'cc-id'),text('h2',r.name),text('p',size(r.size)+' · '+new Date(r.created).toLocaleString()),
        text('h4','SHA-256'),text('code',r.sha256),text('hr',''),download,erase);
      info.scrollTop=0;
    }
    async function refresh(name){
      add.disabled=true;
      try{
        records=await ProjectFiles.list();
        const names=[...new Set(['Workspace',...records.map(r=>r.project)])];
        project.replaceChildren(...names.map(n=>new Option(n,n)),new Option('+ New project',''));
        project.value=names.includes(name)?name:names[0];
        update();
        add.disabled=false;
      }catch{status.textContent='Browser storage unavailable. Check site permissions.'}
    }
    upload.onchange=async()=>{
      const file=upload.files[0],name=project.value||input.value.trim();
      upload.value='';
      if(!file)return;
      if(!name){status.textContent='Enter a project name first.';input.focus();return}
      if(file.size>ProjectFiles.LIMIT){status.textContent='File exceeds 10 MB. Nothing saved.';return}
      add.disabled=true;
      try{
        const r=await ProjectFiles.add(name,file);
        await ProjectFiles.read(r);
        input.value=filter=search.querySelector('input').value='';
        active=undefined;
        await refresh(name);
        if(!add.disabled)status.textContent='Saved and verified · version '+r.version;
      }catch{add.disabled=false;status.textContent='Save could not be verified. Check browser storage and reload before retrying.'}
    };
    refresh('Workspace');
  }
  function updateRoute(){
    const fields=stage.querySelectorAll('.cc-dest-row strong');
    if(!fields.length)return;
    const last=LabSource.attempts().at(-1);
    fields[1].textContent=last?.targetRoomId||'No request';
    fields[1].title=last?.host||'';
    fields[2].textContent=last?.ms!=null?last.ms+' ms':'Unmeasured';
    fields[3].textContent=last?.status||'No record';
  }
  return {library,agents,files,updateRoute};
}

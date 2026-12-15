'use strict';
// The directory describes architecture only. Each row names the input and output
// a future capability would need. IDs stay independent of display names.
/** @typedef {{schemaVersion:number, id:string, name:string, parentId:string|null, kind:string, department:string|null, description:string, capabilityTags:string[], plannedInputs:string[], plannedOutputs:string[], sortOrder:number, icon:string, color:string, label:string}} OfficeRoom */
/** @typedef {{schemaVersion:number, id:string, fromRoomId:string, toRoomId:string, kind:string, purpose:string, dataType:string, capability:string, direction:'forward', classification:'planned'}} PlannedConnection */
const AquaOffice = (() => {
  const kinds = {
    assignment:['Assignment','#07878c',''],
    evidence:['Evidence','#377ac6','7 4'],
    artifact:['Artifact','#8660c9','12 3'],
    verification:['Verification','#b56a12','3 3'],
    knowledge:['Knowledge','#29825b','8 3 2 3'],
    tool:['Tool / API','#526780','12 4 3 4'],
    approval:['Approval','#ae4377','2 5']
  };
  /** @type {OfficeRoom[]} */
  const rooms = [];
  /** @type {PlannedConnection[]} */
  const links = [];
  function add(id,name,label,parent,kind,description,input,output,glyph,color) {
    const room = {
      schemaVersion:1,id,name,label,parentId:parent?.id || null,kind,description,
      department:kind==='Department' ? id : parent?.department || null,
      plannedInputs:[input],plannedOutputs:[output],capabilityTags:[name],
      sortOrder:rooms.length,icon:glyph,color
    };
    rooms.push(room);
    return room;
  }
  const core = add('core','Aqua Core','Aqua Core',null,'Core',
    'The central coordination hub for the digital office. Future assignments and verified results meet here.',
    'Approved request','Verified result','core','#00858a');
  function children(parent,rows) {
    for (const [slug,name,input,output,icon] of rows) {
      const kind = parent.kind==='Department' ? 'Room' : 'Station';
      add(parent.id+'.'+slug,name,name,parent,kind,
        'Planned workspace for '+name.toLowerCase()+'. Turns '+input+' into '+output+'.',
        input,output,icon || parent.icon,parent.color);
    }
  }
  function department(id,name,label,glyph,color,description,rows) {
    const room = add(id,name,label,core,'Department',description,rows[0][2],rows.at(-1)[3],glyph,color);
    children(room,rows);
  }
  department('intelligence','Intelligence & orchestration','Intelligence','intel','#007e86',
    'Organize requests, dependencies and decisions across departments.',[
    ['intent','Intent classification','a request','an intent category'],
    ['plan','Task planning','a project brief','a task plan'],
    ['mode','Mode routing','capability needs','an eligible route'],
    ['breakdown','Task breakdown','a plan','scoped tasks'],
    ['dependencies','Dependency planning','scoped tasks','an ordered task graph'],
    ['synthesis','Result synthesis','verified findings','a combined answer'],
    ['resources','Resource allocation','limits and priorities','a resource plan'],
    ['uncertainty','Escalation & uncertainty','unresolved issues','a decision request']
  ]);
  department('research','Research & discovery','Research','search','#246ac2',
    'Find, compare and validate sources for evidence-backed decisions.',[
    ['web','Open web discovery','a research question','candidate sources','globe'],
    ['sources','Source acquisition','approved references','source snapshots','layers'],
    ['ui','UI research','a design brief','interface evidence','design'],
    ['product','Competitor & product research','a product category','a comparison matrix','columns'],
    ['docs','Technical documentation','a technical question','documentation excerpts','file'],
    ['academic','Academic research','a research topic','relevant papers','book'],
    ['validation','Evidence validation','claims and sources','a credibility assessment','check'],
    ['compare','Source comparison','source snapshots','agreement and conflict notes','flow'],
    ['citations','Citation management','verified evidence','traceable citations','list']
  ]);
  department('design','Product & design','Design','design','#8c53c0',
    'Translate research into accessible interfaces and interaction specifications.',[
    ['ux','User experience','user needs','journey maps'],
    ['systems','UI systems','interface evidence','a design specification'],
    ['interaction','Interaction design','user flows','interaction states'],
    ['motion','Motion design','state changes','motion guidelines'],
    ['responsive','Responsive layouts','device constraints','layout rules'],
    ['access','Accessibility','usability requirements','accessible patterns'],
    ['structure','Information architecture','content inventory','a navigation hierarchy'],
    ['review','Prototype review','a design prototype','reviewed specifications']
  ]);
  department('engineering','Engineering & architecture','Engineering','code','#425dcc',
    'Define software boundaries and integrate approved components into builds.',[
    ['system','System design','requirements','an architecture plan'],
    ['frontend','Frontend','a design specification','interface components'],
    ['backend','Backend','service requirements','service modules'],
    ['contracts','API contracts','integration requirements','request and response schemas'],
    ['components','Component library','UI patterns','reusable components'],
    ['data','Data architecture','information requirements','a data model'],
    ['dependencies','Dependency management','library requirements','a dependency manifest'],
    ['versions','Version control','reviewed changes','a revision'],
    ['build','Build integration','approved components','a versioned build']
  ]);
  department('debug','Debugging & reliability','Debugging','bug','#c05055',
    'Reproduce reported problems, isolate causes and prepare fixes for review.',[
    ['intake','Bug intake','a problem report','a triaged issue'],
    ['reproduce','Reproduction','a triaged issue','a reproducible case'],
    ['diagnostics','Diagnostics','safe logs','a diagnostic report'],
    ['cause','Root cause analysis','a reproducible case','a cause assessment'],
    ['patch','Patch workspace','a confirmed cause','a proposed patch'],
    ['performance','Performance analysis','timing samples','a bottleneck assessment'],
    ['recovery','Failure recovery','a failure record','a recovery plan'],
    ['triage','Regression triage','failed checks','prioritized defects']
  ]);
  department('quality','Quality & evaluation','Quality','check','#a9650c',
    'Check builds and results against requirements and release criteria.',[
    ['unit','Unit checks','component behavior','unit findings'],
    ['integration','Integration checks','a versioned build','integration findings'],
    ['browser','Browser & device checks','a device matrix','compatibility findings'],
    ['visual','Visual regression','reference and candidate views','visual differences'],
    ['access','Accessibility checks','interface states','accessibility findings'],
    ['code','Coding evaluation','a proposed patch','a patch assessment'],
    ['evidence','Evidence review','claims and citations','verified findings'],
    ['baseline','Baseline comparison','release candidates','an acceptance assessment']
  ]);
  department('knowledge','Knowledge & memory','Knowledge','book','#14815b',
    'Organize approved knowledge, provenance and retention decisions.',[
    ['catalog','Document catalog','document metadata','catalog records'],
    ['context','Short-term context','relevant turns','scoped context'],
    ['memory','Approved long-term memories','confirmed facts','memory records'],
    ['index','Retrieval index','authorized content','a searchable index'],
    ['relations','Knowledge relationships','related concepts','typed relationships'],
    ['origin','Provenance','source metadata','an origin record'],
    ['correct','Corrections','a corrected fact','a superseding revision'],
    ['retention','Retention & deletion','retention policies','a retention decision']
  ]);
  department('documents','Documents & data','Documents','file','#127992',
    'Interpret files and structured data while retaining source locations.',[
    ['intake','File intake','selected files','validated file references'],
    ['pdf','PDF extraction','a PDF reference','page content and coverage'],
    ['ocr','OCR','a scanned page','recognized text'],
    ['image','Image analysis','an image','visual observations'],
    ['tables','Spreadsheets & tables','workbook data','structured rows'],
    ['stats','Statistics','sample data','statistical measures'],
    ['math','Mathematical validation','calculations','checked values'],
    ['clean','Structured data cleaning','raw rows','normalized data'],
    ['visual','Data visualization','normalized data','a chart specification']
  ]);
  department('creation','Creation & artifacts','Creation','layers','#a1458b',
    'Shape approved material into versioned deliverables for the user.',[
    ['reports','Reports','verified findings','a report'],
    ['documents','Documents','approved content','a formatted document'],
    ['slides','Presentations','a narrative','a slide deck'],
    ['charts','Charts & diagrams','a chart specification','a rendered chart'],
    ['web','Website prototypes','a design brief','a reviewable prototype'],
    ['graphics','Graphics','visual requirements','graphic assets'],
    ['media','Media editing','approved media','an edited asset'],
    ['export','Export','a verified artifact','a delivery package'],
    ['versions','Artifact versioning','delivery packages','a version history']
  ]);
  department('tools','Integrations & tool platform','Integrations','api','#55687e',
    'Define shared service interfaces and the access needed to use them.',[
    ['registry','Tool registry','tool definitions','a capability catalog'],
    ['models','Model & provider adapters','an eligible route','a response envelope'],
    ['permissions','Connector permissions','a scope request','a permission record'],
    ['files','File-transfer routing','a file reference','a scoped transfer plan'],
    ['search','Public search connectors','a permitted query','public references'],
    ['sandbox','Sandbox interface','an execution specification','an isolation contract'],
    ['discovery','Capability discovery','interface metadata','available capability descriptions']
  ]);
  department('security','Security, privacy & governance','Security','shield','#a54271',
    'Define approval boundaries for sensitive content, tools and destinations.',[
    ['boundaries','Data boundaries','classification rules','permitted data scopes'],
    ['permissions','Permissions','a requested capability','an access decision'],
    ['secrets','Secret handling','a credential policy','a secret reference policy'],
    ['approval','Approval queue','a proposed action','an approval decision'],
    ['output','Output safety','candidate content','a safety assessment'],
    ['egress','Egress review','a destination request','an egress decision'],
    ['audit','Audit & deletion','a deletion request','a removal record'],
    ['sandbox','Sandbox policy','workload requirements','isolation constraints']
  ]);
  department('operations','Operations & continuous improvement','Operations','ops','#397381',
    'Define records, budgets and review criteria for future work.',[
    ['projects','Project records','a project brief','a project record'],
    ['runs','Run records','a work summary','a run record'],
    ['checkpoints','Checkpoints','verified progress','a recovery reference'],
    ['events','Event ledger','ordered events','a redacted timeline'],
    ['budget','Budget & usage','measured usage','budget records'],
    ['health','Health','service measurements','a health summary'],
    ['ideas','Improvement proposals','evaluation findings','a proposed change'],
    ['benchmarks','Benchmark results','comparison data','a benchmark report'],
    ['release','Release review & rollback','a release candidate','a release decision']
  ]);
  const stationGroup = (parentId,rows) => children(rooms.find(room=>room.id===parentId),rows);
  stationGroup('research.ui',[
    ['references','Reference collection','a design question','a reference set','book'],
    ['patterns','Interaction patterns','interface examples','interaction notes','network'],
    ['type','Typography','type samples','a typography assessment','type'],
    ['mobile','Mobile conventions','phone layouts','mobile guidelines','phone'],
    ['evidence','Design evidence','reference observations','a cited design brief','file']
  ]);
  stationGroup('debug.reproduce',[
    ['fixture','Reproduction fixture','case details','a test fixture','core'],
    ['logs','Log review','sanitized diagnostics','failure signals','terminal'],
    ['isolation','Fault isolation','failure signals','a minimal case','focus'],
    ['verify','Patch verification','a proposed change','a reproduction comparison','check']
  ]);
  stationGroup('documents.pdf',[
    ['text','Text layer','page content','text spans','type'],
    ['scan','Scan detection','page images','OCR candidates','fit'],
    ['anchors','Page anchors','text spans','page coordinates','focus'],
    ['coverage','Coverage manifest','page outcomes','coverage notes','list']
  ]);
  stationGroup('creation.export',[
    ['spec','Specification','delivery requirements','a format specification','file'],
    ['render','Render','a format specification','an output file','layers'],
    ['validate','Validate','an output file','validation findings','check'],
    ['package','Package','validated files','a delivery archive','core']
  ]);

  function connect(from,to,kind,purpose,dataType,capability) {
    links.push({schemaVersion:1,id:from+'--'+to,fromRoomId:from,toRoomId:to,
      kind,purpose,dataType,capability,classification:'planned',direction:'forward'});
  }
  for (const room of rooms.slice(1)) {
    connect(room.parentId,room.id,'assignment','Route an approved request to '+room.name+' within its permitted scope.',
      room.kind==='Department'?'Scoped task brief':room.plannedInputs[0],'Scoped assignment');
  }
  connect('intelligence.plan','research.ui','assignment','Scope the design questions that need reference material.','Research brief','Research planning');
  connect('research.ui.evidence','design.systems','evidence','Use cited interface patterns and mobile conventions to inform the design system.','Cited design brief','Evidence review');
  connect('design.systems','engineering.frontend','artifact','Translate reviewed layout and interaction specifications into components.','Design specification','Versioned artifact access');
  connect('engineering.build','quality.integration','artifact','Check a versioned build against its integration requirements.','Build reference','Build verification');
  connect('quality.integration','debug.reproduce','verification','Reproduce a failed integration check in isolation.','Failure report','Regression triage');
  connect('debug.patch','quality.code','verification','Recheck a proposed patch against the original failure.','Patch reference','Independent verification');
  connect('debug.triage','operations.release','verification','Flag unresolved defects before release review.','Defect summary','Release review');
  connect('operations.projects','security.boundaries','approval','Identify the permitted scope for a project.','Project scope','Policy evaluation');
  connect('security.permissions','tools.permissions','approval','Restrict connectors to approved permissions.','Access decision','Scope enforcement');
  connect('security.sandbox','tools.sandbox','approval','Apply the isolation requirements for a workload.','Sandbox policy','Isolation enforcement');
  connect('tools.files','documents.intake','tool','Provide a scoped reference for document intake.','File reference','Authorized file access');
  connect('documents.visual','creation.charts','artifact','Use verified table values to prepare a chart.','Chart specification','Chart rendering');
  connect('creation.versions','knowledge.catalog','knowledge','Index approved deliverables with their version history.','Version metadata','Catalog indexing');
  connect('knowledge.context','intelligence.plan','knowledge','Limit planning context to relevant approved facts.','Scoped context','Context retrieval');
  connect('knowledge.origin','research.validation','knowledge','Check a source against its provenance.','Origin record','Provenance lookup');
  connect('quality.baseline','creation.export','verification','Release accepted artifacts for packaging.','Acceptance record','Release validation');
  connect('creation.export','core','artifact','Return the accepted delivery package to Aqua Core.','Artifact reference','Result delivery');
  connect('research.web','tools.search','tool','Resolve approved public research queries.','Search terms','Public search');
  connect('documents.pdf.scan','documents.ocr','artifact','Refer scanned pages for text recognition.','Page reference','Optical character recognition');
  connect('research.ui.references','research.ui.evidence','evidence','Attach sources to the design brief.','Source list','Citation management');
  connect('research.validation','research.citations','evidence','Preserve the sources of verified claims.','Verified references','Citation formatting');
  connect('engineering.frontend','engineering.build','artifact','Include reviewed components in the build.','Component revision','Build integration');
  connect('creation.export.validate','creation.export.package','verification','Include only accepted outputs in the package.','Validation result','Packaging');
  // Planned dependencies inside the research cluster. No run is implied.
  for(const [from,to,purpose,data] of [
    ['web','sources','Acquire approved discovery results.','Source URLs'],
    ['sources','compare','Compare captured sources.','Source snapshots'],
    ['compare','validation','Resolve conflicting evidence.','Comparison notes'],
    ['academic','validation','Review the basis of a published claim.','Paper references'],
    ['docs','validation','Check technical claims against documentation.','Documentation excerpts'],
    ['product','ui.references','Include relevant product interfaces.','Interface references'],
    ['sources','ui.references','Collect approved examples for interface review.','Reference links'],
    ['ui.references','ui.patterns','Identify recurring interactions in examples.','Reference set'],
    ['ui.references','ui.type','Study text hierarchy in examples.','Type samples'],
    ['ui.references','ui.mobile','Review small-screen conventions.','Phone layouts'],
    ['ui.patterns','ui.mobile','Check interactions on small screens.','Interaction notes'],
    ['ui.mobile','ui.evidence','Include mobile findings in the design brief.','Mobile guidelines'],
    ['ui.type','ui.evidence','Include typography findings in the brief.','Typography assessment'],
    ['ui.patterns','ui.evidence','Document supported interaction patterns.','Interaction notes'],
    ['ui.evidence','citations','Index the sources of design findings.','Design references']
  ])connect('research.'+from,'research.'+to,'evidence',purpose,data,'Evidence review');
  function validate(nodes,edges) {
    const safe = s => typeof s==='string' && s.trim() && !/[<>\u0000-\u001f]/.test(s);
    const byId = new Map(nodes.map(n=>[n.id,n]));
    const ids = new Set();
    for (const item of [...nodes,...edges]) {
      if (!/^[a-z][a-z0-9.-]*$/.test(item.id) || ids.has(item.id) || item.schemaVersion!==1) throw Error('Invalid or duplicate ID');
      ids.add(item.id);
    }
    if (byId.get('core')?.parentId!==null) throw Error('Missing root');
    for (const n of nodes) {
      if (![n.name,n.label,n.description,...n.plannedInputs,...n.plannedOutputs,...n.capabilityTags].every(safe) ||
          !n.plannedInputs.length || !n.plannedOutputs.length || !Number.isFinite(n.sortOrder) ||
          !/^#[a-f0-9]{6}$/i.test(n.color)) throw Error('Invalid room');
      let at=n;
      const seen=new Set();
      while(at.id!=='core') {
        if (seen.has(at.id)) throw Error('Parent cycle');
        seen.add(at.id);
        at=byId.get(at.parentId);
        if (!at) throw Error('Missing parent');
      }
      if (n.id!=='core' && byId.get(n.department)?.kind!=='Department') throw Error('Missing department');
    }
    for (const e of edges) {
      if (!byId.has(e.fromRoomId) || !byId.has(e.toRoomId) || e.fromRoomId===e.toRoomId ||
          !Object.hasOwn(kinds,e.kind) || e.classification!=='planned' || e.direction!=='forward' ||
          ![e.dataType,e.purpose,e.capability].every(safe)) throw Error('Invalid planned connection');
    }
  }
  validate(rooms,links);
  const byId = new Map(rooms.map(room=>[room.id,room]));
  const directory = new Map(rooms.map(room=>[room.id,[]]));
  for (const room of rooms.slice(1)) directory.get(room.parentId).push(room);
  function path(id) {
    const result=[];
    for(let room=byId.get(id);room;room=byId.get(room.parentId)) result.unshift(room);
    return result;
  }
  const index = rooms.map(room=>({room,keywords:[room.name,room.description,room.id].join(' ').toLowerCase()}));
  function search(term) {
    const query=term.trim().toLowerCase();
    const matches=index.filter(item=>item.keywords.includes(query)).map(item=>item.room);
    return matches.sort((a,b)=>Number(b.name.toLowerCase().startsWith(query))-Number(a.name.toLowerCase().startsWith(query)));
  }
  return {rooms,links,kinds,validate,path,search,get:id=>byId.get(id),children:id=>directory.get(id)||[]};
})();

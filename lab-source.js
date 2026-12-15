'use strict';
/** @typedef {{id:string, name:string}} Project */
/** @typedef {{id:string, projectId:string, status:string}} Run */
/** @typedef {{id:string, runId:string, dependencies:string[]}} Operation */
/** @typedef {{id:string, version:number, scope:string}} Artifact */
/** @typedef {{operationId:string, provider:string, model:string, tokens?:number, cost?:number}} UsageEntry */
/** @typedef {{id:string, configured?:boolean, tested?:boolean, available?:boolean, disabled?:boolean}} ProviderConnection */
/** @typedef {{schemaVersion:1, eventId:string, runId:string, projectId:string, operationId:string, sequence:number, occurredAt:string, sourceRoomId:string, targetRoomId:string, eventType:string, status:string, safeSummary:string, artifactReference?:Artifact, measuredCounters?:Record<string,number>}} OfficeEvent */
/** @typedef {{connected:boolean, events:readonly OfficeEvent[], runs:readonly Run[], usage:readonly UsageEntry[], providers:readonly ProviderConnection[]}} OfficeSnapshot */
const LabSource = (() => {
  const empty = Object.freeze([]);
  /** @type {OfficeSnapshot} */
  const snapshot = Object.freeze({connected:false,events:empty,runs:empty,usage:empty,providers:empty});
  // A bounded, tab-local record of actual provider requests. Independent of worker state.
  const attempts=[];
  let serial=0;
  function observe(providerId){
    const provider=AquaProviders.providers.find(p=>p.id===providerId);
    if(!provider)return;
    const started=performance.now();
    const attempt={sequence:++serial,occurredAt:new Date().toISOString(),sourceRoomId:'Chat',
      targetRoomId:provider.name,eventType:'API request',host:new URL(provider.url).hostname,status:'Pending'};
    attempts.push(attempt);
    if(attempts.length>100)attempts.shift();
    function update(){
      attempt.safeSummary=attempt.host+' · '+attempt.status+(attempt.ms==null?'':' · '+attempt.ms+' ms');
      window.dispatchEvent(new Event('aqua-attempt'));
    }
    update();
    return status=>{
      attempt.ms=Math.round(performance.now()-started);
      attempt.status=status;
      update();
    };
  }
  const definitions=[
    ['mode','Chat mode','intel','Surge, Deep or Aqua indicates a routing preference.'],
    ['router','Router','network','Match the chosen mode to compatible capabilities.'],
    ['gate','Policy gate','shield','Check approved destinations, file formats and data boundaries.'],
    ['adapters','Provider adapters','api','Adapter interfaces for GroqCloud, Gemini and OpenRouter.'],
    ['model','Model choice','layers','Use only an eligible model within the selected mode.'],
    ['response','Response','check','Return the permitted content and its completion state.'],
    ['usage','Usage ledger','ops','Record measured usage for each attempt when available.'],
    ['fallback','Error & fallback','reset','Classify provider failures and check whether a permitted retry exists.'],
    ['tools','Authorized tools','code','Limit future tool access to granted capabilities.'],
    ['parser','Document parsing','file','Prepare scoped excerpts and report extraction coverage.']
  ];
  const nodes=definitions.map(([id,name,icon,description],i)=>({
    id,name,label:name,icon,description,color:i<6?'#00767f':'#6351a5'
  }));
  const routes=[
    ['mode','router','assignment','Pass the selected intelligence mode to routing.','Mode identifier'],
    ['router','gate','approval','Validate the eligible destinations and capabilities.','Routing requirements'],
    ['gate','adapters','tool','Constrain adapter choice to permitted providers.','Provider scope'],
    ['adapters','model','tool','Resolve a compatible model in the chosen tier.','Model requirements'],
    ['model','response','artifact','Return accepted output for safe rendering.','Response content'],
    ['model','usage','knowledge','Account for measured provider usage.','Usage fields'],
    ['adapters','fallback','verification','Classify a failed provider attempt.','Redacted failure category'],
    ['fallback','gate','approval','Check authorization again before any retry.','Retry proposal'],
    ['gate','tools','approval','Limit tools to authorized capabilities.','Permission scope'],
    ['parser','gate','artifact','Check permitted file representations.','File metadata']
  ].map(([from,to,kind,purpose,dataType])=>({from,to,link:{id:'api-'+from+'--'+to,
    fromRoomId:from,toRoomId:to,kind,purpose,dataType,capability:nodes.find(n=>n.id===to).name,
    schemaVersion:1,classification:'planned',direction:'forward'}}));
  return {read:()=>snapshot,observe,attempts:()=>attempts.slice(),clear:()=>{attempts.length=0;window.dispatchEvent(new Event('aqua-attempt'))},api:{nodes,routes}};
})();

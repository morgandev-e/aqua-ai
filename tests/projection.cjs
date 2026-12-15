// Synthetic directory stress check only. This file never loads in the application.
const vm=require('node:vm');
const fs=require('node:fs');
const assert=require('node:assert/strict');
const graph=vm.runInNewContext(fs.readFileSync('map.js','utf8')+';OfficeMap');
const catalog=vm.runInNewContext(fs.readFileSync('office.js','utf8')+';AquaOffice');
const root=catalog.get('core');
const departments=catalog.children('core');
const scope=[root,...departments];
for(const size of [1000,5000]) {
  const parents=new Map();
  const links=Array.from({length:size},(_,i)=>{
    const fromRoomId='test.'+i;
    const toRoomId='test.'+((i+1)%size);
    parents.set(fromRoomId,departments[i%departments.length]);
    return {fromRoomId,toRoomId,id:'test-'+i,kind:'assignment',classification:'planned'};
  });
  const synthetic={links,path:id=>[root,parents.get(id),{id}]};
  const times=[];
  for(let i=0;i<110;i++) {
    const start=performance.now();
    const projected=graph.project(synthetic,scope,{});
    const elapsed=performance.now()-start;
    assert.equal(projected.length,size);
    if(i>=10) times.push(elapsed);
  }
  times.sort((a,b)=>a-b);
  console.log(size,'synthetic leaves, projection only, p95',times[94].toFixed(2),'ms');
}

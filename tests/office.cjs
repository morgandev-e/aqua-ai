const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const office = vm.runInNewContext(fs.readFileSync('office.js','utf8')+';AquaOffice');
const {rooms,links,validate} = office;
assert.equal(office.children('core').length,12);
assert.equal(office.path('research.ui.type').length,4);
assert.equal(office.search('typography')[0].name,'Typography');
assert.throws(()=>validate([...rooms,rooms[0]],links));
assert.throws(()=>validate(rooms,[...links,links[0]]));
for(const parentId of ['missing','research.ui']) {
  assert.throws(()=>validate(rooms.map(n=>n.id==='research'?{...n,parentId}:n),links));
}
for(const patch of [{purpose:''},{fromRoomId:'missing'},{classification:'observed'}]) {
  assert.throws(()=>validate(rooms,[{...links[0],...patch}]));
}
console.log(rooms.length,'nodes',rooms.filter(r=>r.kind==='Room').length,'rooms',links.length,'planned connections');

const graph = vm.runInNewContext(fs.readFileSync('map.js','utf8')+';OfficeMap');
const source = vm.runInNewContext(fs.readFileSync('lab-source.js','utf8')+';LabSource');
const snapshot = source.read();
assert.equal(snapshot.connected,false);
for (const key of ['events','usage','runs','providers']) {
  assert.equal(snapshot[key].length,0);
  assert(Object.isFrozen(snapshot[key]));
}
const dimensions=[[320,420],[375,664],[414,748],[896,281],[740,598],[900,730]];
function checkScope(nodes,routes,mode) {
  const ids=new Set(nodes.map(n=>n.id));
  assert.equal(ids.size,nodes.length);
  assert.equal(new Set(routes.map(r=>r.link.id)).size,routes.length);
  for(const {from,to,link} of routes) {
    assert(ids.has(from) && ids.has(to) && from!==to);
    assert.equal(link.classification,'planned');
    assert(office.kinds[link.kind] && link.purpose && link.dataType && link.capability);
  }
  for (const [w,h] of dimensions) {
    const map=graph.layout(nodes,w,h,mode);
    assert.deepEqual(map,graph.layout(nodes,w,h,mode));
    assert.equal(map.size,nodes.length);
    assert.equal(new Set([...map.values()].map(p=>p.x+','+p.y)).size,nodes.length);
    for(const id of ids) {
      const {x,y}=map.get(id);
      assert(x>0 && x<w && y>0 && y<h);
    }
  }
}
checkScope(source.api.nodes,source.api.routes,'api');
for(const parent of rooms) {
  const children=office.children(parent.id);
  if(!children.length)continue;
  const scope=[parent,...children];
  const routes=graph.project(office,scope,{});
  checkScope(scope,routes,'network');
  assert.equal(graph.project(office,scope,{classification:'observed'}).length,0);
  for (const child of children) {
    assert(routes.some(r=>r.from===parent.id && r.to===child.id));
    assert(graph.project(office,scope,{focus:child.id}).every(r=>[r.from,r.to].includes(child.id)));
  }
}
console.log('All branches and API topology validated at six sizes. Runtime disconnected.');


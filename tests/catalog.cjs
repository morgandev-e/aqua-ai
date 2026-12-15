const fs=require('node:fs'),assert=require('node:assert/strict');
const {AquaCatalog:entries,AquaOffice:office}=require('node:vm').runInNewContext(['office.js','catalog/entries.js'].map(f=>fs.readFileSync(__dirname+'/../'+f,'utf8')).join('\n')+';({AquaCatalog,AquaOffice})');
assert.equal(entries.length,352);
assert.equal(new Set(entries.map(r=>r.id)).size,352);
for(const r of entries){
 assert.equal(office.get(r.room)?.department,r.department,r.id);
 assert.equal(office.get(r.room).kind,'Room');
 assert.equal(r.status,'Cataloged');
 assert.equal(r.authorizedTools.length,0);
}
console.log('Verified all rooms, departments and IDs',Object.fromEntries(Object.entries(Object.groupBy(entries,r=>r.library)).map(([k,v])=>[k,v.length])));
const agency=require('node:vm').runInNewContext(fs.readFileSync(__dirname+'/../catalog/agency.js','utf8')+';AgencyProfiles');
assert.equal(agency.length,283);
assert.equal(new Set(agency.map(r=>r.id)).size,283);
assert.equal(new Set(agency.map(r=>r.name)).size,283);
assert.equal(new Set(agency.map(r=>r.division)).size,18);
assert(agency.some(r=>r.name==='Agents Orchestrator'));
for(const p of agency){
 assert.equal(new URL(p.url).hostname,'github.com');
 assert(!('tools' in p||'prompt' in p||'body' in p));
}
console.log('283 distinct Agency Agents profiles across 18 source divisions');

// Client side of inline visuals: spec extraction, validation, CSV and the theme merge. Run: node tests/visuals_js_test.cjs
const assert=require('assert');
const V=require('../visuals.js');
const FENCE='```';
const spec=(o={})=>Object.assign({v:1,type:'bar',title:'T',columns:['A','B'],rows:[['x',1],['y',2]],x:0,y:[1],option:{xAxis:{type:'category'},yAxis:{type:'value'},series:[{type:'bar',encode:{x:0,y:1}}],tooltip:{trigger:'axis'}},sources:[{n:1,title:'S',url:'https://example.org/a'}]},o);
const text=(s,head='Summary here.')=>head+'\n\n'+FENCE+'aqua-visual\n'+JSON.stringify(s)+'\n'+FENCE;

// attach: splits summary and spec
let m=V.attach({role:'assistant',text:text(spec())});
assert.strictEqual(m.text,'Summary here.');assert.strictEqual(m.visual.type,'bar');
// plain answers are untouched
m=V.attach({text:'Just an answer with `code`.'});assert.strictEqual(m.visual,undefined);assert.strictEqual(m.text,'Just an answer with `code`.');
// broken JSON never throws and says so
m=V.attach({text:'Head.\n\n'+FENCE+'aqua-visual\n{not json\n'+FENCE});assert.ok(!m.visual);assert.match(m.text,/could not be read/);
// invalid shapes are rejected
for(const bad of [spec({type:'radar'}),spec({v:2}),spec({rows:[]}),spec({rows:[['x']]}),spec({columns:[]}),spec({rows:new Array(121).fill(['a',1])})]){
  assert.strictEqual(V.check(bad),false);
}
assert.strictEqual(V.check(spec()),true);
assert.strictEqual(V.check(spec({type:'table',option:undefined})),true);
// csv quoting
assert.strictEqual(V.csv(spec({columns:['A','B'],rows:[['x,"y"',1],[null,2]]})),'A,B\n"x,""y""",1\n,2');
// theme merge: data injected, palette applied, nothing executable leaks into the server's option
const c={text:'#fff',muted:'#aaa',line:'#333',surface:'#222',ink:'#0ff',dark:true};
const s=spec();const before=JSON.stringify(s.option);
const opt=V.themed(s,c);
assert.strictEqual(JSON.stringify(s.option),before,'server option must not be mutated');
assert.deepStrictEqual(opt.dataset.source[0],['A','B']);assert.strictEqual(opt.dataset.source.length,3);assert.strictEqual(opt.dataset.sourceHeader,true);
assert.strictEqual(opt.backgroundColor,'transparent');assert.strictEqual(opt.xAxis.axisLabel.color,'#aaa');
assert.strictEqual(opt.tooltip.backgroundColor,'#222');assert.strictEqual(typeof opt.tooltip.valueFormatter,'function');
assert.strictEqual(opt.tooltip.valueFormatter(1234.5),'1,234.5');
assert.strictEqual(opt.tooltip.valueFormatter('<b>x</b>'),'bx/b');  // markup brackets stripped
// unit handling: symbols prefix, words suffix
assert.strictEqual(V.themed(spec({unit:'$'}),c).tooltip.valueFormatter(5),'$5');
assert.strictEqual(V.themed(spec({unit:'people'}),c).tooltip.valueFormatter(5),'5 people');
assert.strictEqual(V.themed(spec({unit:'%'}),c).tooltip.valueFormatter(16.8),'16.8%');
// bar value labels read the value dimension through encode (horizontal and vertical)
const hs=spec({option:{xAxis:{type:'value'},yAxis:{type:'category'},series:[{type:'bar',encode:{x:1,y:0},label:{show:true}}]}});
assert.strictEqual(V.themed(hs,c).series[0].label.formatter({encode:{x:[1],y:[0]},value:['x',1500]}),'1,500');
console.log('visuals js tests ok');

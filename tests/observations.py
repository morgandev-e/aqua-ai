"""Intercept all transport in memory. Only test data reaches the request adapter."""
import sys
from pathlib import Path
__file__=str(Path(__file__).with_name('browser.py'))
sys.argv.insert(1,'map')
exec(Path(__file__).read_text().split("if run=='regression'")[0])
p=page_for(1440,900,'#lab/agents')
p.evaluate("""()=>{
 const orig=Storage.prototype.getItem;
 Storage.prototype.getItem=function(k){return k==='aqua-provider-keys-v1'?JSON.stringify({groq:'synthetic-test-only'}):orig.call(this,k)};
 window.fetch=async()=>new Response(JSON.stringify({choices:[{message:{content:'SAMPLE'}}]}));
 window.testAttempt=()=>AquaProviders.chat({provider:'groq',id:'sample'},[{role:'user',text:'PRIVATE_TEST_TEXT'}],'Surge',LabSource.observe);
}""")
assert p.evaluate('testAttempt()')=='SAMPLE'
assert 'GroqCloud' in p.inner_text('.cc-destination')
assert 'Response received' in p.inner_text('.cc-destination')
p.evaluate("window.fetch=async()=>new Response('',{status:429});testAttempt().catch(()=>null)")
p.click('[data-action=events]')
assert 'Failed' in p.inner_text('.cc-destination')
assert p.locator('#labEvents details').count()==2
assert p.evaluate("""()=>LabSource.attempts().every(e=>e.ms>=0&&e.host==='api.groq.com'&&!/PRIVATE_TEST_TEXT|SAMPLE|synthetic-test-only/.test(JSON.stringify(e)))""")
p.click('text=Clear API history')
assert p.evaluate('LabSource.attempts().length')==0
p.click('.back-chat')
p.evaluate("""()=>{
 const orig=Storage.prototype.setItem;
 Storage.prototype.setItem=function(k,v){if(k==='aqua-settings')throw Error();return orig.call(this,k,v)}
}""")
p.click('#openSidebar')
p.click('#openSettings')
p.locator('.settings-nav-item').filter(has_text='Privacy').click()
p.click('[aria-label="Save new conversations"]')
assert 'Could not save' in p.inner_text('#settingsStatus')
p.click('#settingsClose')
p.fill('#prompt','hello')
p.click('#send')
p.wait_for_function('pending.size===0')
assert p.evaluate("chats[0].temporary && !JSON.parse(localStorage.getItem('aqua-chats')).length")
assert p.evaluate('LabSource.attempts().length')==0
print('Transport timing, failure, log clearing, privacy rejection and temporary chat pass')
done()

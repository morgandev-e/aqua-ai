"""Isolated Chromium checks. Serve only files from the local source tree."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import sys, os, tempfile, json, shutil
root=Path(__file__).resolve().parents[1]
suites='regression directory map interact profile views quality geometry mobile motion'.split()
if len(sys.argv)<2 or sys.argv[1] not in suites:
 raise SystemExit('Choose one suite from '+', '.join(suites))
run=sys.argv[1]
output=Path(sys.argv[2]) if len(sys.argv)>2 else Path(tempfile.mkdtemp())
output.mkdir(parents=True,exist_ok=True)
print('Screenshot directory',output)
url='http://127.0.0.1:38651/'
pw=sync_playwright().start()
browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM',shutil.which('chromium')),args=['--disable-background-networking'])
print(browser.version)
errors=[]
def page_for(width,height,hash='',**options):
 page=browser.new_page(viewport={'width':width,'height':height},has_touch=width<800,is_mobile=width<800,reduced_motion='reduce',**options)
 page.set_default_timeout(3300)
 page.on('pageerror',lambda err:errors.append(str(err)))
 def intercept(route):
  u=route.request.url.split('#')[0]
  if u.startswith(url):
   f=root/u[len(url):]
   if f.is_file() and root in f.resolve().parents:return route.fulfill(path=f)
  errors.append('unexpected request')
  route.abort()
 page.route('**/*',intercept)
 page.goto(url+'index.html'+hash)
 page.wait_for_timeout(120)
 return page
def snap(p,name):
 p.mouse.move(0,0)
 p.wait_for_timeout(210)
 p.screenshot(path=output/(name+'.png'))
def chat(p):
 p.click('#modelBtn')
 p.click('[data-model=Deep]')
 p.fill('#prompt','hello')
 p.click('#send')
 p.wait_for_function("pending.size===0")
 assert p.locator('.assistant-message').count()==1
 p.click('#openSidebar')
 assert p.locator('.history-item').count()==1
 p.click('#openSettings')
 p.click('#settingsClose')
 p.fill('#prompt','Draft')
 p.set_input_files('#fileInput',dict(name='example.txt',mimeType='text/plain',buffer=b'example'))
 p.wait_for_function('files.length===1')
def check_chat(p):
 assert p.input_value('#prompt')=='Draft'
 assert p.inner_text('#modelName')=='Deep'
 assert p.locator('.history-item').count()==p.locator('#attachments .attachment-tile').count()==1
def done():
 browser.close()
 pw.stop()
 assert not errors,errors
 print('pass, no external requests or page errors')
if run=='regression':
 for width,height in [(1440,900),(1280,768)]:
  p=page_for(width,height)
  snap(p,'chat'+str(width))
  chat(p)
  def visit():
   before=p.evaluate("JSON.stringify(localStorage)")
   p.click('#openLab')
   p.wait_for_selector('#lab')
   p.locator('.back-chat:visible').first.click()
   p.wait_for_selector('#prompt')
   assert p.evaluate("JSON.stringify(localStorage)")==before
  visit()
  check_chat(p)
  for mode in ['Surge','Aqua','Deep']:
   p.click('#modelBtn')
   p.click('[data-model='+mode+']')
   visit()
   assert p.inner_text('#modelName')==mode
  check_chat(p)
  p.click('#openSidebar')
  p.click('#openSettings')
  p.locator('.settings-nav-item').filter(has_text='Privacy').click()
  with p.expect_download() as export:
   p.get_by_role('button',name='Export',exact=True).click()
  saved=json.loads(export.value.path().read_text())
  assert len(saved['conversations'])==1 and saved['preferences']['connections']=={}
  p.close()
  print(run,width)
 done()
if run=='directory':
 p=page_for(1440,900,'#lab/network')
 p.click('.lab-tools button')
 p.fill('dialog input','typography')
 p.press('dialog input','Enter')
 p.wait_for_url('**/index.html#lab/network/research.ui.type')
 p.wait_for_function("""document.querySelector('#labDetail h3')?.textContent==='Typography'""")
 assert not p.locator('dialog[open]').count()
 snap(p,'directory')
 done()
if run=='map':
 for width,height in [(1440,900),(1280,768),(1024,720),(960,650),(1920,1080)]:
  p=page_for(width,height,'#lab/network')
  print(width,errors)
  snap(p,'map'+str(width))
 done()
def room_path(p,id):
 p.wait_for_function('id=>location.hash.endsWith("/"+id)',arg=id)
 p.wait_for_timeout(130)
def choose(p,id):
 p.click('[data-node="'+id+'"]')
 p.locator('#labDetail button').filter(has_text='Enter').first.click()
 room_path(p,id)
if run=='interact':
 for width,height in [(1440,900),(1280,768),(1024,720)]:
  p=page_for(width,height,'#lab/network')
  p.evaluate('window.field=document.querySelector(".map-world")')
  box=p.locator('[data-node=research]').bounding_box()
  p.mouse.move(box['x']+20,box['y']+20)
  for i in range(6):
   p.mouse.wheel(0,-120)
   p.wait_for_timeout(65)
  assert p.locator('.rooms').count()
  assert p.url.endswith('/network')
  p.click('[data-dept=research]')
  room_path(p,'research')
  snap(p,'research'+str(width))
  ui=p.locator('[data-node="research.ui"]')
  before=ui.bounding_box()
  ui.click()
  p.wait_for_timeout(140)
  assert before==ui.bounding_box()
  p.get_by_text('Enter room',exact=True).click()
  room_path(p,'research.ui')
  snap(p,'ui'+str(width))
  p.click('[data-node="research.ui.type"]')
  assert 'Typography' in p.inner_text('#labDetail')
  snap(p,'station'+str(width))
  p.click('.map-back')
  room_path(p,'research')
  assert p.evaluate('field===document.querySelector(".map-world")')
  assert p.locator('[data-node]').count()==130
  p.click('[aria-label="Reset view"]')
  room_path(p,'core')
  print('interaction pass',width)
  p.close()
 done()
if run=='profile':
 p=page_for(1440,900,'#lab/network')
 if os.environ.get('AQUA_MOTION')=='1':
  p.emulate_media(reduced_motion='no-preference')
 cdp=p.context.new_cdp_session(p)
 cdp.send('HeapProfiler.collectGarbage')
 def stats():
  cdp.send('HeapProfiler.collectGarbage')
  return [cdp.send('Runtime.getHeapUsage')['usedSize'],cdp.send('Memory.getDOMCounters')]
 print('base',stats())
 for n in range(3):
  p.evaluate("""async()=>{for(let i=0;i<25;i++){
    for(let id of ['research','research.ui','core']){
     location.hash='#lab/network/'+id;
     await new Promise(resolve=>window.addEventListener('hashchange',resolve,{once:true}));
     document.querySelector('[aria-label="Zoom in"]').click()
    }
   }}""")
  p.wait_for_timeout(1100)
  assert not p.evaluate('document.getAnimations().length')
  print('after',25*(n+1),stats())
 print('motion',p.evaluate("""async()=>{
 const view=document.querySelector('.map-viewport');
 const times=[],long=[],response=[];
 const observer=new PerformanceObserver(entries=>long.push(...entries.getEntries().map(e=>e.duration)));
 observer.observe({type:'longtask'});
 let previous=performance.now();
 for(let i=0;i<150;i++){
   const now=await new Promise(requestAnimationFrame);
   if(i>4)times.push(now-previous);
   previous=now;
   const start=performance.now();
   view.dispatchEvent(new KeyboardEvent('keydown',{key:i%2?'ArrowLeft':'ArrowRight'}));
   if(i%5===0)view.dispatchEvent(new KeyboardEvent('keydown',{key:i%10?'=':'-'}));
   response.push(performance.now()-start)
 }
 const percentile=(xs,p)=>xs.sort((a,b)=>a-b)[Math.floor(xs.length*p)];
 observer.disconnect();
 return {p50:percentile(times,.5),p95:percentile(times,.95),handlerP95:percentile(response,.95),long};
 }"""))
 p.locator('.map-viewport').press('Home')
 p.wait_for_timeout(200)
 def centers():
  return p.evaluate('''()=>{
   const n=document.querySelector('[data-node=core]').getBoundingClientRect();
   const path=document.querySelector('.route-line');
   const q=path.getPointAtLength(0).matrixTransform(path.getScreenCTM());
   return [n.x,n.y,q.x,q.y]
  }''')
 before=centers()
 p.mouse.move(650,370)
 p.mouse.down()
 p.mouse.move(750,440, steps=8)
 p.mouse.up()
 p.wait_for_timeout(200)
 after=centers()
 assert all(abs((end-start)-distance)<1 for end,start,distance in zip(after,before,[100,70,100,70])),(before,after)
 p.locator('.map-viewport').press('ArrowRight')
 p.wait_for_timeout(140)
 assert all(abs((end-start)-distance)<1 for end,start,distance in zip(centers(),before,[40,70,40,70]))
 print('Verified identical node and path displacement during drag and keyboard pan')
 done()
if run=='views':
 for width,height in [(1440,900),(1280,768),(1024,720),(960,650),(1920,1080)]:
  p=page_for(width,height,'#lab/network')
  before=p.evaluate("JSON.stringify(localStorage)")
  for name in ['execution','flow']:
   p.click('button[data-view="'+name+'"]')
   p.wait_for_selector('.lab-empty')
   snap(p,name+str(width))
  assert p.locator('.lab-tools button').evaluate('el=>parseFloat(getComputedStyle(el).fontSize)')>=12
  p.click('.lab-tools button')
  p.click('.flow-list button')
  assert 'planned connection' in p.inner_text('#labDetail').lower()
  snap(p,'planned'+str(width))
  p.click('[data-action=events]')
  p.click('#labEvents button')
  p.fill('#labEvents input','x')
  assert 'No events recorded' in p.inner_text('#labEvents')
  snap(p,'console'+str(width))
  p.click('[data-action=events]')
  p.click('[data-section=api]')
  p.wait_for_selector('.api')
  snap(p,'api'+str(width))
  p.click('[data-node=adapters]')
  assert p.inner_text('#labDetail').count('Unknown')==4
  assert p.evaluate("JSON.stringify(localStorage)")==before
  p.locator('.back-chat:visible').first.click()
  p.click('#openSidebar')
  p.click('#openSettings')
  p.locator('.settings-nav-item').filter(has_text='Usage').click()
  assert p.locator('.usage-unknown').count()==13
  snap(p,'usage'+str(width))
  print(width,'views pass')
  p.close()
 done()
if run=='quality':
 p=page_for(1440,900,'#lab/network/unavailable')
 assert 'Room unavailable' in p.inner_text('.map-message')
 p.click('.map-message button')
 room_path(p,'core')
 assert p.locator('#labSlots button:disabled').count()==5
 assert p.locator('.lab-nav [data-section]').count()==5
 assert p.evaluate('document.getAnimations().length')==0
 p.click('.lab-tools button:last-child')
 p.select_option('.filters select >> nth=2','observed')
 p.get_by_text('Done',exact=True).click()
 assert p.locator('[data-link]').count()==0
 assert 'No recorded handoffs' in p.inner_text('.map-message')
 p.click('.map-message button')
 node=p.locator('[data-node=research]')
 node.press('Enter')
 p.wait_for_timeout(100)
 box=node.bounding_box()
 assert p.inner_text('#labDetail h3')=='Research & discovery'
 p.get_by_text('Focus routes',exact=True).click()
 assert p.locator('[data-node]').count()<13
 assert node.bounding_box()==box
 p.click('.exit-focus')
 p.locator('.map-viewport').press('=')
 p.wait_for_function("document.querySelector('.map-controls output').textContent==='125%'")
 p.click('[aria-label="Fit map"]')
 p.wait_for_function("document.querySelector('.map-controls output').textContent==='100%'")
 p.locator('[data-link="research.ui.evidence--design.systems"]').press('Enter')
 assert 'cited interface patterns' in p.inner_text('#labDetail')
 p.keyboard.press('Escape')
 assert p.locator('#labInspector').is_hidden()
 p.click('.lab-top [data-action=inspect]')
 p.click('#labInspector button')
 p.emulate_media(reduced_motion='no-preference')
 choose(p,'research')
 p.wait_for_timeout(570)
 p.click('button[data-view=execution]')
 p.click('button[data-view=network]')
 room_path(p,'research')
 p.set_viewport_size(dict(width=1152,height=720))
 p.wait_for_timeout(300)
 assert p.locator('[data-node="research.ui"]').is_visible()
 choose(p,'research.ui')
 p.locator('.back-chat:visible').first.click()
 p.click('#openLab')
 room_path(p,'research.ui')
 assert p.locator('[data-node="research.ui.type"]').is_visible()
 print('Focus, keyboard, filters, invalid route, resizing, restoration and motion checks passed')
 done()

if run=='geometry':
 p=page_for(1440,900,'#lab/network')
 for w,h in [(1440,900),(1280,768),(1024,720),(960,650),(1920,1080)]:
  p.set_viewport_size(dict(width=w,height=h))
  p.wait_for_timeout(90)
  result=p.evaluate("""async()=>{
  const problems=[];
  const ids=AquaOffice.rooms.filter(n=>AquaOffice.children(n.id).length).map(n=>n.id);
  for(const id of ids){
   await new Promise(ok=>{window.addEventListener('hashchange',ok,{once:true});location.hash='#lab/network/'+id});
   await new Promise(ok=>requestAnimationFrame(()=>requestAnimationFrame(ok)));
   const stage=document.querySelector('#labStage').getBoundingClientRect()
   const labels=[...document.querySelectorAll('.caption')].filter(l=>l.getBoundingClientRect().width && l.parentNode.dataset.kind==='Department' && id==='core')
   const controls=[...document.querySelectorAll('.map-controls,.map-legend,.map-back,.lab-tools,.disc,.caption')]
   for (const label of labels){
    const r=label.getBoundingClientRect();
    if(r.left<stage.left-1 || r.right>stage.right+1 || r.top<stage.top || r.bottom>stage.bottom)problems.push(id+' '+label.innerText+' clip');
    for (const other of controls) {
     if(label===other||label.parentNode===other.parentNode)continue
     const b=other.getBoundingClientRect();
     if(Math.min(b.right,r.right)-Math.max(b.left,r.left)>3 && Math.min(b.bottom,r.bottom)-Math.max(b.top,r.top)>3)problems.push(id+' '+label.innerText+' '+other.className);
    }
   }
  }
  return [problems.length,problems.slice(0,12)]
 }""")
  assert result[0]==0, (w,result)
  print(w,"all network layouts checked")
 done()

if run=='mobile':
 tablet=page_for(1366,1024,'#lab/api',user_agent='Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) Mobile/15E148')
 assert tablet.locator('#lab').is_hidden() and tablet.locator('#openLab').is_hidden()
 tablet.close()
 for w,h in [(320,568),(375,812),(414,896),(896,414),(959,900)]:
  p=page_for(w,h,'#lab/network/research.ui')
  assert p.url.endswith('#chat')
  assert p.locator('#openLab').is_hidden() and p.locator('#lab').is_hidden()
  snap(p,'chat'+str(w))
  if w==414:
   chat(p)
   for route in ['api','flow','execution','network','agents','files','library']:
    p.evaluate("r=>location.hash='#lab/'+r",route)
    p.wait_for_url('**/index.html#chat')
    check_chat(p)
  p.close()
 p=page_for(1440,900)
 p.fill('#prompt','Draft')
 p.click('#openLab')
 p.wait_for_selector('#lab')
 p.set_viewport_size(dict(width=414,height=896))
 p.wait_for_selector('#prompt')
 assert p.input_value('#prompt')=='Draft'
 assert p.locator('#openLab').is_hidden()
 p.set_viewport_size(dict(width=1440,height=900))
 p.wait_for_selector('#openLab')
 assert p.locator('#lab').is_hidden()
 print('Mobile, narrow windows, deep links and resize checks passed')
 done()

if run=='motion':
 p=page_for(1440,900,'#lab/network')
 p.emulate_media(reduced_motion='no-preference')
 p.locator('[data-node="research"]').hover()
 assert not p.locator('.sweep').count()
 p.wait_for_timeout(320)
 p.screenshot(path=output/'highlight.png')
 p.wait_for_timeout(850)
 assert not p.evaluate("document.getAnimations().length")
 p.mouse.move(0,0)
 p.click('[data-action=theme]')
 snap(p,'light')
 p.click('[data-action=theme]')
 p.click('[data-action=wide]')
 assert p.locator('nav.lab-nav').is_hidden()
 p.click('[data-action=wide]')
 p.wait_for_timeout(400)
 p.click('[data-dept=research]')
 p.wait_for_timeout(800)
 assert p.locator('.rooms').count()
 print('Passive paths and camera passed')
 done()

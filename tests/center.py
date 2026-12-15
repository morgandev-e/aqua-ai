"""New Control Center checks using the same offline harness as browser.py."""
import sys
from pathlib import Path
__file__=str(Path(__file__).with_name('browser.py'))
sys.argv.insert(1,'map')
exec(Path(__file__).read_text().split("if run=='regression'")[0])
for width in [960,1440]:
 p=page_for(width,840,'#lab/library')
 assert p.locator('[data-entry]').count()==352
 p.click('[data-group=specialist]')
 assert p.locator('[data-entry]').count()==69
 p.select_option('[aria-label="Department"]','research')
 p.fill('.cc-search input','citation span checker')
 p.click('[data-entry=R02-25]')
 assert 'None granted' in p.inner_text('.cc-info')
 p.click('.cc-info button')
 p.wait_for_selector('.network')
 p.click('[data-section=library]')
 p.click('[data-group=model]')
 assert p.locator('[data-entry]').count()==7
 p.click('[data-group=tool]')
 assert p.locator('[data-entry]').count()==207
 p.click('[data-group=integration]')
 assert p.locator('[data-entry]').count()==69
 snap(p,'libraries'+str(width))
 p.click("[data-section=agents]")
 p.wait_for_selector(".cc-assignment")
 assert p.locator("[data-strand]").count()==61
 snap(p,"agents"+str(width))
 p.locator('[data-strand="R02-25"]').evaluate("n=>n.dispatchEvent(new MouseEvent('click',{bubbles:true}))")
 assert 'Citation span checker' in p.inner_text('.cc-info')
 snap(p,"role-research"+str(width))
 p.click('.cc-hub')
 p.click("[data-branch=research]")
 assert p.locator("[data-person]").count()==10
 p.click("[data-person=R02-25]")
 p.click(".cc-info button")
 p.wait_for_selector("[data-entry=R02-25][aria-current=true]")
 p.click("[data-section=agents]")
 p.click(".cc-top .cc-toggle button:last-child")
 assert p.locator("[data-strand]").count()==8
 p.click('[data-section=files]')
 p.wait_for_selector('[aria-label=Project] option',state='attached')
 p.select_option('[aria-label=Project]','')
 p.fill('.cc-input','Example project')
 for i in [1,2]:
  p.set_input_files('.center-page input[type=file]',dict(name='layout.txt',mimeType='text/plain',buffer=('Sample '+str(i)).encode()))
  p.wait_for_function("i=>document.querySelector('.cc-count').textContent.includes('verified · version '+i)",arg=i)
 p.reload()
 p.select_option('[aria-label=Project]','Example project')
 assert p.locator('[data-file]').count()==2
 snap(p,'files'+str(width))
 with p.expect_download() as save: p.click('.cc-info button:first-of-type')
 assert save.value.path().read_bytes()==b'Sample 2'
 p.get_by_role('button',name='Delete version',exact=True).click()
 p.get_by_role('button',name='Delete permanently').click()
 p.wait_for_function("document.querySelectorAll('[data-file]').length===1")
 p.select_option('[aria-label=Project]','Workspace')
 assert p.locator('[data-file]').count()==0
 p.click('[data-action=theme]')
 p.click('[data-section=agents]')
 p.wait_for_selector('.cc-hub')
 snap(p,'light-agents'+str(width))
 p.click('[data-action=theme]')
 p.click('.cc-collection button:last-child')
 p.wait_for_selector('[data-profile]')
 assert p.locator('[data-profile]').count()==283
 assert p.inner_text('.agency-info h2')=='Agents Orchestrator'
 assert p.locator('[aria-label=Division] option').count()==19
 assert p.evaluate('''[...document.querySelectorAll('[data-profile]')].every(b=>b.scrollHeight<=b.clientHeight+1 && b.scrollWidth<=b.clientWidth+1)''')
 snap(p,'agency'+str(width))
 p.select_option('[aria-label=Division]','Engineering')
 assert p.locator('[data-profile]').count()==66
 p.fill('.cc-search input','Frontend Developer')
 p.locator('[data-profile]').first.click()
 assert p.inner_text('.agency-info h2')=='Frontend Developer'
 assert '/agency/engineering/' in p.url
 p.reload()
 p.wait_for_selector('[data-profile]')
 assert p.inner_text('.agency-info h2')=='Frontend Developer'
 assert p.locator('[data-profile][aria-current=true]').evaluate('e=>e.getBoundingClientRect().bottom<=e.parentNode.getBoundingClientRect().bottom+1')
 assert p.locator('[data-profile]').count()==283
 p.click('.cc-collection button:first-child')
 p.wait_for_selector('.cc-hub')
 p.close()
done()

"""Offline DOM tests: python test_status.py path/to/index.html [--chromium /path/to/chromium]."""
import argparse,json,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
ap=argparse.ArgumentParser();ap.add_argument('html',type=Path);ap.add_argument('--chromium');a=ap.parse_args()
html=a.html.read_text()
tests=[]
with sync_playwright() as pw:
 b=pw.chromium.launch(headless=True,executable_path=a.chromium,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
 for width,height in [(390,844),(1280,720)]:
  ctx=b.new_context(viewport={'width':width,'height':height},service_workers='block')
  ctx.route('**/*',lambda r: r.fulfill(content_type='text/html',body=html) if r.request.url=='https://fixture.invalid/' else r.abort())
  ctx.add_init_script("""window.demo={timeline:[],summary:null};window.setInterval=(cb)=>{window.refreshFixture=cb;return 0};window.fetch=async(path)=>{let v=path==='data/timeline.json'?demo.timeline:path==='data/run-summary.json'?demo.summary:[];if(v==='FAIL')return new Response('',{status:503});return new Response(JSON.stringify(v))};""")
  p=ctx.new_page();p.goto('https://fixture.invalid/');p.wait_for_function("document.querySelector('#lastRefresh').textContent.trim().length>4")
  read=lambda s:p.locator(s).inner_text()
  def check(name,pred): tests.append((width,name,bool(pred)))
  def refresh(t,s):
   p.evaluate("""([timeline,summary])=>{window.demo={timeline,summary};document.querySelector('#lastRefresh').textContent='';window.refreshFixture()}""",[t,s])
   p.wait_for_function("document.querySelector('#lastRefresh').textContent.trim().length>4")
  check('empty status unknown','Last run: unknown' in read('#statusPills'));check('empty no prediction','No runs in the published timeline' in read('#timelineList'))
  summary={'lastRunStatus':'ok','last24hRuns':12,'last24hSuccessRatePct':100,'last24hChangeCount':2,'totalRuns':18}
  refresh('FAIL',summary);check('503 preserves summary','Last run: OK' in read('#statusPills'));check('503 distinguished from empty','Could not load the timeline' in read('#timelineList'));check('503 marks missing timeline','Timeline unavailable' in read('#statusPills'));check('valid KPIs retained',read('#kpiRuns')=='12')
  refresh('FAIL','FAIL');check('missing not called pending','Last run: unknown' in read('#statusPills'));check('prior KPIs cleared',all(read('#'+i)=='—' for i in ['kpiRuns','kpiChanges','kpiRate']))
  refresh({},None);check('wrong shape is unavailable','Could not load the timeline' in read('#timelineList'))
  for status,rate,want in [(None,None,'unknown'),(None,0,'failed'),(None,65,'partial'),(None,99,'OK'),('error',100,'failed')]:
   refresh([{'status':status,'successRatePct':rate,'ts':'20000101T010000Z'}],None);check(f'run {status}/{rate} => {want}',f'Last run: {want}' in read('#statusPills') and 'Timeline unavailable' not in read('#statusPills'))
  ctx.close()
 b.close()
for w,t,ok in tests:print(f'{"PASS" if ok else "FAIL"} {w}px | {t}')
print(f'{sum(v for _,_,v in tests)}/{len(tests)}');sys.exit(not all(v for _,_,v in tests))

"""Reproducible mock dashboard workload. Uses only the isolated preview, no device."""
from argparse import ArgumentParser
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
from statistics import median
import sys
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'tools'))
from web_preview import preview

url = "http://127.0.0.1:48680/perf"
# Use a fixed local clock so connection age and dates do not affect captures.
setup = """async () => {
 clearTimeout(timer)
 const now=Date.UTC(2026,10,20,8)
 Date.now=()=>now
 stamp=lastSaved=now
 rt=42
 for(const [i,r] of history.entries())r.time=now-(i+1)*86400000
 const old=history.slice()
 const ref={...old[0],name:'이전 추출',points:[],temps:[],sensorHz:10}
 for(let i=0;i<900;i++){
  ref.points.push([i/10,6+Math.sin(i/40),1+i%20/10,i/10,7,null,i/10])
  ref.temps.push([i/10,95-(i%19===0?1:0),92,175])
 }
 history=[ref,...old]
 const row=template(false)
 for(let j=0;j<120;j++){
  const id='recipe'+j
  recipes.set(id,{owner,id,b:false,time:now-1000*j,title:'테스트 '+j,d:row})
 }
 const idle={...live,sw:0,steam_elapsed_s:-1,eta:[0,0]}
 const panel=()=>$('liveTraces')._traces
 const cases={}
 const layout=()=>document.body.offsetHeight
 // The time includes styling/layout, excludes asynchronous painting and network I/O.
 function measure(name,n,step){
  const watch=new MutationObserver(()=>{})
  watch.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true})
  const samples=[]
  let changes=0,inserted=0
  for(let j=0;j<n+8;j++){
   const begin=performance.now()
   step(j)
   layout()
   const dt=performance.now()-begin
   const records=watch.takeRecords()
   if(j<8)continue
   changes+=records.length
   for(const r of records)inserted+=r.addedNodes.length
   samples.push(dt)
  }
  watch.disconnect()
  samples.sort((a,b)=>a-b)
  const rnd=n=>Math.round(n*1000)/1000
  cases[name]={updates:n,mean_ms:rnd(samples.reduce((a,b)=>a+b,0)/n),p95_ms:rnd(samples[Math.ceil(.95*n)-1]),mutations:rnd(changes/n),insertions:rnd(inserted/n)}
 }
 function start(){
  run={mode:'espresso',temp:93,name:'테스트',time:now,driveId:9,steamBoot:7,origin_ms:2400,
    sensorHz:10,points:[],temps:[],piEnd:4,drive:[],diagnostics:[]}
  result=null
  live={...idle,act:1,scr:2,ops:2,phase:3,steam_elapsed_s:-1}
  showTab('home')
 }
 function advance(n){
  for(let j=0;j<n;j++){
   const i=run.points.length,t=i/10,p=6+Math.sin(i/10),f=1.5+Math.sin(i/15),g=i/15
   run.points.push([t,p,f,g,7,null,g])
   run.temps.push([t,i%7?95:94,92,175])
   run.drive.push([i*100,'profile',7,null,65,12,p,f,p,f,f,0,0,1])
   run.diagnostics.push([i*100,g,36,0,75,360,3,1,9])
   Object.assign(live,{hist_n:i+1,pressure:p,flow:f,sw:g,weight:g,t_hw:run.temps.at(-1)[1]})
  }
  render()
 }
 function scene(key,bench){
  run=null;result=old[2];live={...idle}
  if(key==='recipes')shelves.E.local=true
  showTab(key==='recipes'?'espresso':key)
  if(bench)measure(key,60,()=>render())
 }
 function compare(){
  start();advance(500)
  panel().ref=ref
  panel().draw()
 }
 window.workload={scene,start,advance,compare,
  scrub:t=>panel().inspect(t),
  runBench(scrubOnly){
   if(scrubOnly){
    compare()
    advance(176)
    layout()
    measure('scrub',1200,j=>panel().inspect(10+(j%128)*.2))
    return cases
   }
   for(const key of ['home','history','brew','recipes','device'])scene(key,true)
   start();advance(32)
   measure('shot',80,()=>advance(2))
   compare()
   measure('compare',80,()=>advance(2))
   measure('scrub',120,j=>panel().inspect(10+j*.2))
   measure('stationary',60,()=>panel().inspect(25))
   // An idle smart result remains visible while the machine preheats.
   result={...run,smart:true,outcome:{target_g:36,target_s:30,stop_ms:65500,
    stop_g:35,settled_g:36,status:'stable'},end:'목표 무게 도달'}
   run=null;live={...idle}
   render()
   measure('result',60,()=>render())
   // Deliberately page through an unusually long local archive.
   const backup={cloud,source,recIndex,archive}
   cloud=Array.from({length:1200},(_,i)=>({seq:1200-i,name:'테스트',duration:27,
    n:1,final:36,machineWeight:true,points:[[26.9,9,1,36]],flags:[0]}))
   source='machine';recIndex=0;selectRecord();showTab('history')
   measure('archive',24,()=>render())
   // Late final weights must update an existing row without a selection
   // change. The ordering and selected button must also survive polling.
   const rows=$('records')
   cloud[0].outcome={status:'pending'}
   render()
   if(!rows.firstElementChild.textContent.includes('안정값 없음'))throw Error('pending row')
   Object.assign(cloud[0].outcome,{status:'stable',settled_g:36.2})
   render()
   if(!rows.firstElementChild.textContent.includes('36.2 g'))throw Error('stable row')
   recIndex=1;selectRecord();render()
   if(rows.children[1].getAttribute('aria-pressed')!=='true')throw Error('selected row')
   ;({cloud,source,recIndex,archive}=backup)
   result=old[2];showTab('home')
   return cases
  }}
 await document.fonts.ready
}"""

scenes = ['home', 'history', 'brew', 'recipes', 'device', 'shot', 'compare', 'scrub']


@contextmanager
def dashboard(engine, html):
    executable = shutil.which("chromium") if engine.name == "chromium" else engine.executable_path
    browser = engine.launch(executable_path=executable)
    try:
        page = browser.new_page(viewport={"width": 820, "height": 1180}, has_touch=True,
                                locale="ko-KR", timezone_id="Asia/Seoul")
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.route('**/*', lambda r: r.fulfill(body=html, content_type='text/html;charset=utf-8')
                   if r.request.url == url else r.abort())
        page.goto(url)
        page.wait_for_function("()=>connected&&info&&db&&br&&profiles&&details.size&&history.length===5&&!busy&&!sideTask")
        yield page
        assert not errors, errors
    finally:
        browser.close()


def exercise(engine, html, destination, scrub_only=False):
    with dashboard(engine, html) as page:
        page.evaluate(setup)
        data = page.evaluate("only=>workload.runBench(only)", scrub_only)
        if destination:
            actions = {'shot': 'start();workload.advance(271)', 'compare': 'compare()', 'scrub': 'scrub(14.3)'}
            for name in scenes:
                if name in actions:
                    page.evaluate(f'()=>{{workload.{actions[name]}}}')
                else:
                    page.evaluate("key=>workload.scene(key,false)", name)
                page.screenshot(path=destination/f'{engine.name}-{name}.png', full_page=True, animations='disabled')
        return data


def check_images(destination, engine):
    from PIL import Image, ImageChops

    for name in scenes:
        path = destination / f'{engine}-{name}.png'
        with Image.open(destination/'baseline'/path.name) as before, Image.open(path) as after:
            assert before.size == after.size, (path, before.size, after.size)
            diff = ImageChops.difference(before.convert('RGB'), after.convert('RGB')).getbbox()
            assert not diff, (path, diff)
    print(f'{engine} {len(scenes)} matching screenshots', flush=True)


def summarize(samples):
    return {name: {field: median(s[name][field] for s in samples) for field in fields}
            for name, fields in samples[0].items()}


def measure(engine, args):
    variants = {'current': args.html.read_text(encoding='utf8') if args.html else preview()}
    if args.against:
        variants['baseline'] = args.against.read_text(encoding='utf8')
    samples = {k: [] for k in variants}
    paths = {k: args.output for k in variants}
    if args.output and args.against:
        paths['baseline'] = args.output / 'baseline'
    for dest in paths.values():
        if dest:
            dest.mkdir(parents=True, exist_ok=True)
    for i in range(args.rounds):
        # Alternate the order to distribute browser start-up and host load.
        for key in (variants if i % 2 else reversed(variants)):
            samples[key].append(exercise(engine, variants[key], None if i else paths[key], args.scrub_only))
    # Assert only reproducible work counts. Absolute timings vary by host.
    if not args.html:
        for row in samples['current']:
            for name, stats in row.items():
                metric = 'insertions' if name in ('shot', 'compare', 'scrub') else 'mutations'
                assert stats[metric] == 0, (engine.name, name, stats)
    for key, values in samples.items():
        result = summarize(values)
        print(engine.name, key, json.dumps(result, indent=1), flush=True)
        if paths[key]:
            (paths[key]/f'{engine.name}.json').write_text(json.dumps(result, indent=2)+'\n')
            if args.rounds > 1:
                (paths[key]/f'{engine.name}-rounds.json').write_text(json.dumps(values, indent=2)+'\n')
    if args.output and args.against:
        check_images(args.output, engine.name)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--html', type=Path, help='Frozen preview to measure instead of the working copy')
    parser.add_argument('--against', type=Path, help='Compare to an earlier frozen web_preview.py HTML')
    parser.add_argument('--rounds', type=int, default=1, help='Report medians of this many independent runs')
    parser.add_argument('--scrub-only', action='store_true', help='Restrict each run to 1,200 cursor moves')
    parser.add_argument('--output', type=Path, help='Save metrics and screenshots. With --against, verify RGB equality')
    parser.add_argument('engines', nargs='*')
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error('--rounds must be at least one')
    with sync_playwright() as pw:
        for engine in args.engines or ['chromium', 'webkit']:
            measure(getattr(pw, engine), args)

"""Replay saved shots in the isolated dashboard, checking the chart, scrubber and export."""
import json
from pathlib import Path
from argparse import ArgumentParser
from dashboard import dashboard, preview, sync_playwright

test = """data=>{
 clearTimeout(timer)
 leaving=true
 const r=data.record
 const original=JSON.stringify(r)
 const box=$('liveTraces')
 run=null;result=r;history=[];cloud=[]
 steamLog=data.steam||[]
 showTraces(box,r)
 const panel=box._traces
 const curves=()=>Array.from(box.querySelectorAll('[data-line],[data-gap]'),
    p=>[p.dataset.line||p.dataset.gap,p.dataset.ref,p.getAttribute('d')])
 const labels=()=>Array.from(box.querySelectorAll('[data-trace] b'),p=>[p.textContent,p.title])
 const paths=curves(),points=[],n=Math.ceil(10*panel.view.duration)
 for(let i=0;i<=n;i++){
  panel.inspect(i/10)
  points.push(labels())
  if(i===n&&panel.cursor!==panel.view.duration)throw Error('last point lost')
 }
 if(JSON.stringify(paths)!==JSON.stringify(curves())||paths.length===0)throw Error('cursor changed the chart')
 panel.inspect(null)
 if(JSON.stringify(r)!==original)throw Error('input mutated')
 const file=exportShot(r)
 for(const k of ['points','drive','diagnostics','temps','outcome','pollDelays']){
  if(k in r&&JSON.stringify(file.record[k])!==JSON.stringify(r[k]))throw Error('export changed '+k)
 }
 for(const w of steamLog){
  if(JSON.stringify(file.steam?.find(item=>item.session===w.session)?.points)!==JSON.stringify(w.points))
   throw Error('steam samples changed')
 }
 return {paths,points,file,labels:labels(),axis:Array.from(box.querySelectorAll('[data-axis] text'),e=>e.textContent)}
}"""


def measure(engine, html, captures):
    with dashboard(engine, html) as page:
        return [page.evaluate(test, shot) for shot in captures]


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--against', type=Path, required=True, help='Frozen web_preview.py HTML')
    parser.add_argument('captures', nargs='+', type=Path, help='Shot JSON files retained locally')
    args = parser.parse_args()
    shots = [json.loads(path.read_text(encoding='utf8')) for path in args.captures]
    with sync_playwright() as pw:
        for engine in [pw.webkit, pw.chromium]:
            base = measure(engine, args.against.read_text(encoding='utf8'), shots)
            current = measure(engine, preview(), shots)
            for i, (before, after) in enumerate(zip(base, current)):
                for key in before:
                    assert before[key] == after[key], (engine.name, i, key)
                print('PASS', engine.name, i+1, len(shots[i]['record']['points']), 'samples,',
                      len(after['paths']), 'paths,', len(after['points']), 'cursor positions, export')

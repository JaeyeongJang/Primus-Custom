"""Exercise both replay sources and a legacy JSON restore without a machine."""
import argparse
import json
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from profile_gestures import move_target
from dashboard_preview import HTML, URL


def exercise(browser, args):
    page = browser.new_page(viewport={"width": 834, "height": 1120}, locale="ko-KR")
    page.set_default_timeout(9000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/*", lambda r: r.fulfill(body=HTML, content_type="text/html;charset=utf-8")
               if r.request.url == URL else r.abort())

    def ready():
        page.wait_for_function("()=>connected && info && profiles && result && !busy && owner && br")
        page.evaluate("""()=>{
          clearTimeout(timer)
          window.writes=0
          const savedPost=post
          post=data=>{window.writes++;return savedPost(data)}
        }""")

    def snap(label):
        if args.out:
            args.out.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=args.out/(browser.browser_type.name+"-"+label+".png"))

    def save(key):
        page.click("#save")
        expect(page.locator("#editor")).to_be_hidden()
        expect(page.locator("#saved")).to_contain_text("내 보관함")
        expect(page.locator("#localTools"+key)).to_be_visible()
        assert page.evaluate("!writes&&!sending&&!Object.keys(jobs).length")

    def choose(source, index):
        page.click("nav [data-tab=history]")
        page.click("[data-source="+source+"]")
        page.click('[data-record="'+str(index)+'"]')
        expect(page.locator("[data-from-shot]")).to_be_visible()

    page.goto(URL)
    ready()
    assert page.evaluate('''async()=>{
      // Read the new paged format even when this browser has no shot.
      for(let i=0;i<16&&!cloud.find(x=>x.seq===2)?.points;i++)await archiveStep()
      const r=cloud.find(x=>x.seq===2)
      return r?.machineWeight&&archiveWeight(r).source==='machine'&&r.points.length===321&&
       r.points.every((p,j)=>p[3]===history[1].points[j][3])&&
       !exportShot(r).weightTrace&&exportShot(r).record.points.at(-1)[3]===r.final
    }''')
    page.evaluate("connected=false;problem='offline';render()")
    choose("local", 0)
    page.click("[data-from-shot]")
    expect(page.locator("#recordBasis")).to_contain_text("프리인퓨전")
    expect(page.locator("#pi0")).to_have_value("0")
    expect(page.locator("#recordCurve [data-measured]")).to_have_count(1)
    snap("editor")
    assert page.evaluate("""()=>{
      const d=draft.base
      return d.k===0 && !d.tg && d.s.length>=2 && d.s.length<=120 && !d.pi[0] &&
       d.s.reduce((s,r)=>s+r[1],0)===28 && d.s.every(([v,t,r])=>v>=0&&v<=d.m&&t>=1&&t<=120&&r===t)
    }""")
    page.select_option("#kind", "1")
    expect(page.locator("#recordBasis")).to_contain_text("유량")
    assert page.evaluate("draft.base.k===1&&draft.base.m<=8&&draft.base.s.every(r=>r[0]<=8)")
    page.fill("#nm", "테스트 추출")
    # Editing a newly traced target must leave the actual sensor trace intact.
    line=page.locator("#recordCurve [data-measured]")
    measured=line.get_attribute("d")
    source=page.evaluate("draft.record.points")
    expected=page.evaluate("draft.timeline.values()")
    move_target(page,0,.8,dx=50)
    expected[0][0]=.8
    assert page.evaluate("draft.timeline.values()")==expected
    assert line.get_attribute("d")==measured and page.evaluate("draft.record.points")==source
    save("E")
    assert page.evaluate("currentRecipe(false).d.s[0][0]===.8 && currentRecipe(false).title==='테스트 추출'")
    choose("local", 3)
    page.click("[data-from-shot]")
    expect(page.locator("#recordCurve .pourColumn")).not_to_have_count(0)
    snap("brewing")
    grams=page.input_value("#r0_0")
    page.fill("#r0_0","75")
    expect(page.locator("#recordCurve .pourColumn").first).to_contain_text("75 g")
    page.fill("#r0_0",grams)
    save("B")
    assert page.evaluate("equal(currentRecipe(true).d,recipeData(true,history[3].plan))")
    # A machine record is the exact native sparse trajectory, with only
    # the final mass in its old format. The browser trace need not exist.
    files = [p.read_bytes() for p in args.trace] or [
        json.dumps(page.evaluate("exportShot(history[1])")).encode()]
    for i, raw in enumerate(files):
        shot = json.loads(raw)["record"]
        seq = 500+i
        page.evaluate("""async ([shot,seq])=>{
          let last=-4,sp=-1
          const points=[],flags=[]
          for(const [j,p] of shot.points.entries()){
           const tgt=Math.round(10*(p[4]??p[5]))
           if(j-last<3&&tgt===sp&&j<shot.points.length-1)continue
           last=j;sp=tgt;points.push([...p.slice(0,3),null,p[4],p[5]])
           flags.push((p[0]<shot.piEnd?128:0)+(p[5]!=null?1:0))
          }
          const item={slot:12,seq,name:shot.name,n:points.length,points,flags,kind:+(shot.points.at(-1)[5]!=null),
              final:shot.points.at(-1)[3],target:36,duration:shot.points.length/10}
          await cacheItem('record:'+seq,item)
          history=[];cloud=[item];olderSlots.length=0;source='machine';recIndex=0;selectRecord();showTab('history')
        }""", [shot, seq])
        expect(page.locator("#record [data-final]")).to_have_count(1)
        bad = json.loads(raw)
        bad["record"]["points"][0][1] += .1
        page.set_input_files("#weightFile", dict(name="other.json", mimeType="application/json",
                                                 buffer=json.dumps(bad).encode()))
        expect(page.locator("#recordNotice")).to_contain_text("일치")
        assert page.evaluate("!archive.localGrams && archive.points.every(p=>p[3]===null)")
        page.set_input_files("#weightFile", dict(name="original.json", mimeType="application/json", buffer=raw))
        expect(page.locator("#record [data-line=weight]")).to_have_count(1)
        assert page.evaluate("""()=>{
          const x=exportShot(archive)
          return !x.record.localGrams&&x.record.points.every(p=>p[3]===null)&&
           equal(importedGrams(archive,x),archive.localGrams)
        }""")
        assert page.evaluate("archive.localGrams") == [p[3] for p in shot["points"]]
        assert page.evaluate("""async()=>{
          const {localGrams,...incoming}=archive
          if(archiveWeight(incoming).source!=='final')return false
          await cacheItem('record:'+incoming.seq,incoming)
          return equal(incoming.localGrams,localGrams)&&archiveWeight(incoming).source==='json'
        }""")
        page.locator("#record .scrubber input").press("End")
        expect(page.locator("#record .scrubber output")).to_contain_text(f'{shot["points"][-1][0]:.1f}초')
        page.locator("#savedTraces").scroll_into_view_if_needed()
        snap("restored-"+str(i))
        page.click("[data-from-shot]")
        page.click(".stageBar:last-child")
        expect(page.locator("#tg")).to_have_value("36")
        snap("profile-"+str(i))
        assert page.evaluate("draft.base.k===archive.kind&&draft.base.tg===36")
        save("E")
        print("PASS", browser.browser_type.name, len(shot["points"]), "original weights, steps",
              page.evaluate("currentRecipe(false).d.s.length"), flush=True)
    page.reload()
    ready()
    choose("machine", 0)
    assert page.evaluate("archiveWeight(archive).source==='json'&&recipeList(true).length===1")
    assert page.evaluate("archive.localGrams") == [p[3] for p in shot["points"]]
    page.set_viewport_size({"width": 320, "height": 680})
    page.click("[data-from-shot]")
    assert page.evaluate("$('editor').scrollWidth<=$('editor').clientWidth+1")
    snap("narrow")
    page.click("#cancel")
    assert page.evaluate("""()=>{
      const r=archive,bad=[{...r,points:r.points.slice(0,2)}, {...r,duration:r.duration+5}]
      return bad.every(v=>{try{recordedSteps(v,0);return false}catch{return true}})&&!writes
    }""")
    # If a weight file disappears or gets replaced between pages, retain
    # the native pressure and flow, never a misleading partial mass trace.
    assert page.evaluate('''async()=>{
      const original=get, item={seq:71,slot:10,n:4,duration:.4,final:2}
      scan=20;cloud=[item];partial.clear()
      try{
       get=async path=>{
        const from=path.endsWith("from=0")?0:2
        return {seq:71,from,points:[from,from+1].map(i=>[10*i,870,250,900,0]),
          ...(!from?{w:[0,140]}:{})}
       }
       await archiveStep()
       if(!partial.get(71)?.machineWeight)return false
       await archiveStep()
       return !item.machineWeight&&item.points.length===4&&archiveWeight(item).source==='final'&&
        item.points.every(p=>p[3]===null&&p[1]===8.7&&p[2]===2.5)
      }finally{get=original}
    }''')
    assert not errors, errors
    print("PASS", browser.browser_type.name, "offline library, reload, brew plan, PI, pressure/flow, no commands")
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engines", nargs="*", default=["chromium","webkit"])
    parser.add_argument("--trace", type=Path, action="append", default=[])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        for name in args.engines:
            engine = getattr(pw, name)
            browser = engine.launch(executable_path=shutil.which("chromium") if name=="chromium" else engine.executable_path)
            try:
                exercise(browser, args)
            finally:
                browser.close()

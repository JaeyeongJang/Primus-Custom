"""Generate a self-contained, local comparison with no device access."""
import base64
from pathlib import Path
import json
from playwright.sync_api import sync_playwright

folder = Path('build/response')
html = r"""<!doctype html><html lang="ko"><meta charset=utf-8>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Primus · 추출 응답 비교</title>
<style>
@font-face{font-family:neo;src:url(data:font/woff2;base64,REGULAR)}
@font-face{font-family:neo;font-weight:700;src:url(data:font/woff2;base64,BOLD)}
*{box-sizing:border-box}body{background:#f6f5ef;color:#18352f;margin:0;font:16px/1.55 neo,sans-serif;word-break:keep-all}
main{max-width:1024px;margin:auto}#summary,.detail{padding:34px 38px 20px}
h1,h2,h3,p{margin:0}h1{font-size:32px;letter-spacing:-1px;margin:5px 0}h2{font-size:23px;margin-bottom:10px}
.brand{font-size:13px;color:#306b57;font-weight:bold;letter-spacing:2px}
p,.grey{color:#52625e;font-size:15px}
.legend,.line{display:flex;align-items:center;gap:23px;flex-wrap:wrap}
.legend{margin:18px 0}.line{justify-content:space-between;gap:5px}
i{display:inline-block;width:30px;border-top:3px solid;vertical-align:middle;margin:0 8px 3px 0}
.old{color:#b45524}.new{color:#007362}.ref{color:#434a5d}
article{margin:12px 0;background:#fff;border-radius:16px;border:1px solid #e3e5dc;padding:14px 21px 10px;break-inside:avoid}
h3{font-size:19px}small{color:#616b69;font-size:14px;font-weight:400}
strong{font-size:14px;padding:4px 9px;border-radius:6px;background:#e3f3ec;color:#10604d;margin-left:8px}
svg{display:block;width:100%;overflow:visible}
button{font:inherit;cursor:pointer;border:none;border-radius:30px;background:#e5e7dc;color:inherit;padding:9px 15px}
button[aria-pressed=true]{background:#194e42;color:white}
nav{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0}
input{width:100%;accent-color:#007362;margin:10px 0}
.controls{position:sticky;top:0;background:#f6f5ef;padding:5px 0;z-index:1}
#panels svg{cursor:crosshair;touch-action:pan-y}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:left;margin:15px 0}
th,td{padding:9px 5px;border-bottom:1px solid #d9dfd7}
@media(max-width:700px){#summary,.detail{padding:15px 10px}article{padding:11px 9px}h1{font-size:24px}h3{font-size:17px}
p,button,body,.grey{font-size:14px}small,strong{font-size:12px}.legend{gap:10px}.line{align-items:baseline}.line>span{font-size:14px}th,td{font-size:12px}}
</style><main>
<section id="summary">
<div class="brand">WPM PRIMUS　/　KD360X　　·　　PC SIMULATION</div>
<h1>추출 모드별 목표값과 화면 표시값</h1>
<p>같은 펌프 모델에서 제어기만 교체해 0.1초마다 비교했어요. 오른쪽 수치는 목표와 표시값의 평균 절대 오차예요.</p>
<div class="legend"><span class="old"><i></i>변경 전</span><span class="new"><i></i>변경 후</span><span class="ref"><i style="border-top-style:dashed"></i>목표값</span><span class="grey">스마트는 각 제어기의 목표를 같은 색 점선으로 표시</span></div>
<div id="cards"></div>
<p>기본 저항 조건의 가상 추출 결과입니다. 가로축은 경과 시간(초)이며 브루잉은 주입 사이의 대기 시간도 포함합니다.</p>
<p>오차 감소율은 응답 시간 단축률과 다릅니다. 실제 머신의 응답과 추출량은 별도 확인이 필요합니다.</p>
</section>
<section class="detail">
<h2>같은 시점의 제어값 비교</h2>
<p>모드를 선택한 뒤 그래프를 누르거나 시간 슬라이더를 움직여 보세요. 펌프 값은 제어기가 보낸 출력 명령입니다.</p>
<nav></nav>
<div class="controls"><div class="line"><b id="stamp"></b><span><b class="old">변경 전</b>　→　<b class="new">변경 후</b></span></div>
<input type="range" aria-label="비교 시각" min="1" id="time" value="100"></div>
<div id="panels"></div>
<h2>별도 시험에서 목표 변화량의 90%에 처음 도달한 시간</h2>
<p>8초에 목표를 한 번 바꿔 이후 8초간 관찰했어요. 처음 도달한 뒤 다시 내려올 수도 있어요. 스마트는 스스로 목표를 정하므로 제외했어요.</p>
<table><thead><tr><th>모드</th><th>목표 변경</th><th>원본값</th><th>표시값</th></tr></thead><tbody id="step"></tbody></table>
<p>유량 원본은 메인보드가 보낸 값입니다. 화면에 표시할 때는 보정과 필터를 거치므로 같은 시점에도 값이 다를 수 있어요.</p>
</section></main>
<script>
const data=DATA, steps=STEPS, $=s=>document.querySelector(s)
const info={smart:['스마트','30초 · 36 g',6],profile:['에스프레소 프로필','Classic Espresso',5],pressure:['패들 압력','수동',5],flow:['패들 유량','수동',6],brew:['브루잉','4회 주입',6]}
let mode='smart'
function graph(m,c,detail=false){
 const d=data[m],a=d.before,b=d.after,maxT=Math.max(a.length,b.length)/10,smart=m==='smart'
 const series=[[a,c,'#ce682d',false],[b,c,'#007d69',false]]
 if(!detail){if(smart)series.push([a,1,'#b45524',true],[b,1,'#007362',true]);else series.push([b,1,'#454c61',true])}
 const peak=Math.max(...series.map(([s,k])=>Math.max(...s.map(r=>r[k]))))
 const top=[1,2,3,4,5,6,8,10,12,16,20,24,32,36,40,50,75,100,300].find(x=>x>=peak)||Math.ceil(peak)
 const small=innerWidth<700,W=small?490:900,X=small?39:38,Y=13,H=detail?148:small?117:106,R=W-21,n=small?4:6
 const x=t=>X+(R-X)*t/maxT,y=v=>Y+H*(1-v/top)
 let s='<svg viewBox="0 0 '+W+' '+(Y+H+30)+'" data-x="'+X+'" data-end="'+R+'"><g font-size="'+(small?15:13)+'" fill="#687571">'
 for(let j=0;j<=2;j++){
 const v=top*j/2
 s+='<path stroke="#dce3e0" d="M'+X+' '+y(v)+' H'+R+'"/><text x="'+(X-10)+'" text-anchor="end" y="'+(y(v)+4)+'">'+v+'</text>'
 }
 for(let j=0;j<=n;j++){
 const t=maxT*j/n
 s+='<text x="'+x(t)+'" text-anchor="middle" y="'+(Y+H+21)+'">'+Number(t.toFixed(1))+'</text>'
 }
 s+='</g>'
 for(const [rows,k,color,dash] of series){
 const pts=rows.map(r=>x(r[0]).toFixed(2)+','+y(r[k]).toFixed(2)).join(' ')
 s+='<polyline fill="none" stroke="'+color+'" stroke-width="'+(dash?1.8:2.4)+'" stroke-linejoin="round" '+(dash?'stroke-dasharray="5 4"':'')+' points="'+pts+'"/>'
 }
 if(detail)s+='<line stroke="#25483e" stroke-dasharray="3 3" y1="'+Y+'" y2="'+(Y+H)+'"/>'
 return s+'</svg>'
}
function overview(){
 $('#cards').innerHTML=Object.entries(info).map(([m,[title,sub,k]])=>{
 const [a,b]=['before','after'].map(v=>data[m][v].reduce((s,r)=>s+Math.abs(r[k]-r[1]),0)/data[m][v].length)
 return '<article><div class="line"><h3>'+title+'　<small>'+sub+'</small></h3><span><b class="old">'+a.toFixed(3)+'</b> → <b class="new">'+b.toFixed(3)+'</b> '+(k===5?'bar':'mL/s')+'<strong>'+((1-b/a)*100).toFixed(1)+'% 감소</strong></span></div>'+graph(m,k)+'</article>'
 }).join('')
}
const display=(k,r)=>!r?'—':r[k].toFixed(k===2||k>=10?0:2)
function cursor(){
 const i=+$('#time').value,d=data[mode]
 $('#stamp').textContent=info[mode][0]+' · '+(i/10).toFixed(1)+'초'
 document.querySelectorAll('#panels article').forEach(el=>{
 const svg=el.querySelector('svg'),line=el.querySelector('line'),k=+el.dataset.k,l=+svg.dataset.x
 const x=l+(+svg.dataset.end-l)*i/$('#time').max
 line.setAttribute('x1',x);line.setAttribute('x2',x)
 el.querySelector('span').innerHTML='<b class="old">'+display(k,d.before[i-1])+'</b> → <b class="new">'+display(k,d.after[i-1])+'</b>'
 })
}
function detail(m){
 mode=m
 const d=data[m],p=info[m][2]===5
 $('#time').max=Math.max(d.before.length,d.after.length)
 $('nav').innerHTML=Object.keys(info).map(id=>'<button aria-pressed="'+(id===m)+'" onclick="detail(\''+id+'\')">'+info[id][0]+'</button>').join('')
 const panels=[[1,p?'목표 압력 · bar':'목표 유량 · mL/s'],[2,'펌프 출력 명령 · %'],[3,'압력 원본 · bar'],[5,'표시 압력 · bar'],[4,'보드 유량 · mL/s'],[8,'제어용 유량 · mL/s'],[6,'표시 유량 · mL/s'],[7,'가상 저울 · g'],[10,'압력 ADC'],[11,'유량계 누적 카운트']]
 if(m==='smart')panels.splice(1,0,[9,'압력 상한 · bar'])
 $('#panels').innerHTML=panels.map(([k,title])=>'<article data-k="'+k+'"><div class="line"><h3>'+title+'</h3><span></span></div>'+graph(m,k,true)+'</article>').join('')
 for(const svg of document.querySelectorAll('#panels svg')){
 function jump(e){
 const rect=svg.getBoundingClientRect(),l=+svg.dataset.x
 $('#time').value=Math.round(((e.clientX-rect.left)*svg.viewBox.baseVal.width/rect.width-l)/(+svg.dataset.end-l)*$('#time').max)
 cursor()
 }
 svg.onpointerdown=jump;svg.onpointermove=e=>{if(e.buttons)jump(e)}
 }
 cursor()
}
for(let i=0;i<steps.length;i+=2){
 const a=steps[i],b=steps[i+1],fmt=k=>a[k]==='N/A'&&b[k]==='N/A'?'둘 다 미도달':a[k]+' → '+b[k]+'초'
 $('#step').innerHTML+='<tr><td>'+info[a[0]][0]+'</td><td>'+a[2]+' → '+a[3]+(info[a[0]][2]===5?' bar':' mL/s')+'</td><td>'+fmt(5)+'</td><td>'+fmt(6)+'</td></tr>'
}
$('#time').oninput=cursor
overview();detail(mode)
matchMedia('(max-width:699px)').onchange=()=>{overview();detail(mode)}
</script></html>"""
import csv
with (folder/'steps.csv').open() as f:
    html = html.replace('STEPS', json.dumps(list(csv.reader(f))[1:]))
html = html.replace('DATA', (folder/'samples.json').read_text())
for key, name in [('REGULAR', 'bRg'), ('BOLD', 'dEb')]:
    html = html.replace(key, base64.b64encode(Path(f'fonts/{name}.woff2').read_bytes()).decode())
(folder/'Primus-Response.html').write_text(html)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
    page = browser.new_page(viewport={'width': 1024, 'height': 1300}, device_scale_factor=1.25)
    page.on('pageerror', lambda e: print(e))
    page.set_content(html)
    page.evaluate('document.fonts.ready')
    assert page.locator('#cards article').count() == 5
    page.locator('#summary').screenshot(path=folder/'Primus-Response.png')
    for w in [1024, 360]:
        page.set_viewport_size({'width': w, 'height': 850})
        for btn in page.locator('nav button').all():
            btn.click()
            page.locator('#time').fill('32')
            assert '3.2초' in page.locator('#stamp').inner_text()
            assert page.locator('#panels article').count() >= 10
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    browser.close()

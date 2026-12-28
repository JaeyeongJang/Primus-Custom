'use strict'
const E=PrimusExchange, $=id=>document.getElementById(id),set=(id,t)=>$(id).textContent=t,show=(id,v)=>$(id).hidden=!v
const embedded=location.pathname==='/a/primus.html', local=location.hostname==='127.0.0.1'&&location.protocol==='http:'
const sample={name:'달콤한 오후의 한 잔',dose:20,temp:92,rows:[[40,0,4,0],[100,30,4,0],[80,75,4,0],[80,120,4,0]]}
let tab='home',plan=sample,mode='brew',source='demo',link='',status=null,offline=false,armed=false,busy=false,flying=false,session=0
let run=null,result=null,dialogFn,currentLog=0,recipeId=null,nextAction=0,sim=[],stopRequested=false
const saved=(key,fn)=>{try{return JSON.parse(localStorage.getItem('primus6.'+key)||'[]').map(fn)}catch{return []}}
const library=saved('recipes',E.plan),records=saved('results',E.read)
function note(msg=''){set('alert',msg);show('alert',!!msg)}
function insist(v,msg){if(!v)throw Error(msg)}
function persist(){
 try{localStorage.setItem('primus6.recipes',JSON.stringify(library));localStorage.setItem('primus6.results',JSON.stringify(records.map(E.encode)))}
 catch{note('브라우저 저장 공간이 부족합니다. 창을 닫기 전에 결과를 복사하세요.')}
}
function time(s){return String(Math.floor(s/60)).padStart(2,'0')+':'+String(s%60).padStart(2,'0')}
function total(p){return p.rows.reduce((n,r)=>n+r[0],0)}
function detail(p){return [p.temp+' °C',p.dose?p.dose+' g 도징':'',total(p)+' g 주입',p.rows.length+'회'].filter(Boolean).join('  ·  ')}
function table(p){return '<table><thead><tr><th>순서</th><th>시작</th><th>주입량</th><th>유량</th></tr></thead><tbody>'+p.rows.map(([g,t,f],i)=>'<tr><td>'+String(i+1).padStart(2,'0')+'</td><td>'+time(t)+'</td><td>'+g+' g</td><td>'+(f===10?'최대':f+' mL/s')+'</td></tr>').join('')+'</tbody></table>'}
function simulate(p){
 const data=[[0,0,0,0]]
 let t=0,w=0
 for(const [g,start,f,up] of p.rows){
   while(t<start*10){data.push([++t*100,0,0,w])}
   const down=g/f>4?2.5:0,n=Math.ceil(10*(g/f+(up+down)/2))
   const rates=Array.from({length:n},(_,i)=>f*Math.min(1,up?(i+1)/(10*up):1,down?(n-i)/(10*down):1))
   const sum=rates.reduce((a,b)=>a+b,0)
   let amount=0
   for(let rate of rates){amount+=rate;data.push([++t*100,Math.round(25*rate),Math.round(100*rate),w+Math.round(g*100*amount/sum)])}
   w+=g*100
 }
 data.push([++t*100,0,0,w])
 return data
}
function button(text,fn,cls='soft'){
 const b=document.createElement('button');b.textContent=text;b.onclick=fn;b.className=cls;return b
}
function dialog(title,content,ok,fn){
 set('title',title);$('content').innerHTML=content;set('warning','');set('ok',ok);dialogFn=fn
 if(!$('dialog').open)$('dialog').showModal()
}
function close(){if(!busy)$('dialog').close()}
$('close').onclick=$('cancel').onclick=close
$('dialog').oncancel=e=>{if(busy)e.preventDefault()}
$('ok').onclick=async()=>{
 if(busy)return
 busy=true;$('ok').disabled=true;set('warning','')
 try{if(await dialogFn()!==false)$('dialog').close()}catch(e){set('warning',e.message)}
 finally{busy=false;$('ok').disabled=false;paint()}
}
function output(code){
 dialog('온도 일지에 붙여넣기','<p class="sub">코드를 복사한 뒤 온도 → 커피 일지 → 커피 기록 → 프리머스 추출 결과 붙여넣기를 열어 주세요. 결과 가져오기 확장이 적용된 온도가 필요합니다.</p><textarea id="out" readonly rows="4" aria-label="결과 코드"></textarea><p role="status" id="copied"></p>','코드 복사',async()=>{
  const success=await E.copy($('out'));set('copied',success?'복사 완료 · 온도 일지에 붙여넣으세요.':'선택된 코드를 직접 복사해 주세요.');return false
 })
 $('out').value=code
}
$('copy').onclick=()=>output(E.encode(result))
$('help').onclick=()=>dialog('두 사이트에서 복사하기','<p>① 온도 레시피 노트에서 공유 → 코드 복사를 누르세요.</p><p>② 레시피 붙여넣기에서 코드를 열고 주입량, 시간, 유량을 확인하세요. 자동으로 전송되거나 추출되지 않습니다.</p><p>③ 가상 추출을 하거나, 연결한 Naoken 머신에서 브루잉 화면을 열고 임시 적용하세요. 에스프레소는 머신에서 직접 시작하면 기록됩니다.</p><p>④ 추출 기록에서 결과 코드를 복사하고 온도 커피 일지의 프리머스 항목에 붙여넣으세요. 마지막 20건이 현재 브라우저에 보관됩니다.</p>','확인',()=>{})
function selectPlan(p){
 insist(!run,'추출 후 변경할 수 있습니다.')
 plan=E.plan(p);mode='brew';armed=false;result=null;sim=simulate(plan)
 switchTab('home');note('레시피를 불러왔습니다. 머신에는 아직 전송되지 않았습니다.')
}
function savePlan(p){
 const old=library.findIndex(x=>JSON.stringify(x)===JSON.stringify(p))
 if(old>=0)library.splice(old,1)
 library.unshift(p);library.splice(50);persist()
}
function review(p,r=null){
 const safe=p.rows.map(([g,t,f,u],i)=>{
  const field=(k,v,min,max,step,lock=false)=>'<input type="number" aria-label="'+(i+1)+'차 '+k+'" required min="'+min+'" max="'+max+'" step="'+step+'" value="'+v+'" '+(lock?'readonly':'')+'>'
  const orig=r?.steps[i]
  return '<tr><td>'+(i+1)+'</td><td>'+field('시작',t,0,600,5,!i)+'</td><td>'+field('물',g,5,500,5)+'</td><td>'+field('유량',f,.5,10,.5)+'</td><td>'+field('램프업',u,0,1000,.5)+'</td></tr>'+(orig?'<tr><td></td><td colspan="4" style="text-align:left" class="old" id="orig'+i+'"></td></tr>':'')
 }).join('')
 dialog('브루잉으로 가져오기','<h3 id="recipeTitle"></h3><p class="sub" id="context"></p><label>물 온도 (70~98 °C)<input id="bt" required type="number" min="70" max="98" step="1" value="'+p.temp+'"></label><p class="sub">시작과 물은 5초·5g 단위로 반올림합니다. 유량은 4 mL/s를 기준으로 제안합니다. 10은 최대 유량입니다. 램프업은 0 또는 2.5초 이상입니다.</p><table><thead><tr><th>차</th><th>시작 s</th><th>물 g</th><th>mL/s</th><th>램프 s</th></tr></thead><tbody>'+safe+'</tbody></table><p id="manual" class="mini"></p>','저장하고 불러오기',()=>{
    for(const el of $('content').querySelectorAll('input'))if(!el.reportValidity())return false
    const a=E.plan({...p,temp:+$('bt').value,rows:[...$('content').querySelectorAll('tbody tr')].filter(tr=>tr.querySelector('input')).map(tr=>{const [t,g,f,u]=Array.from(tr.querySelectorAll('input'),el=>+el.value);return [g,t,f,u]})})
    for(let i=0;i<a.rows.length-1;i++){
      const [g,t,f,u]=a.rows[i]
      insist(t+g/f+(u+(g/f>4?2.5:0))/2<=a.rows[i+1][1],(i+1)+'차 예상 주입이 다음 시작 시각과 겹칩니다. 유량이나 시간을 조절하세요.')
    }
    selectPlan(a);savePlan(a)
 })
 set('recipeTitle',p.name)
 set('context',r?r.type+' · '+r.method+' · 도징 '+r.dose+' g · 원본 '+r.temp+' °C · '+total({rows:r.steps.map(s=>[s.water])})+' g · '+r.duration+'초':detail(p))
 r?.steps.forEach((s,i)=>set('orig'+i,'원본 '+s.time+'초 / '+s.water+' g '+s.note))
 set('manual',[r?.ice?'얼음 '+r.ice+' g':null,r?.dilution?'희석수 '+r.dilution+' g':null,'붓는 동작과 마지막 드로다운은 직접 확인하세요. 머신에는 주입 단계와 물 온도만 적용합니다.'].filter(Boolean).join(' · '))
}
$('import').onclick=()=>dialog('온도 레시피 붙여넣기','<p>온도 레시피 공유 코드나 공유 링크를 아래에 붙여넣으세요. 브루잉 결과 코드로 이전 주입 계획을 다시 열 수도 있습니다.</p><textarea id="paste" rows="6" placeholder="ONDO. … 또는 PRIMUS.1. …" aria-label="공유 코드"></textarea><p class="sub">시간과 물의 양으로 구성된 레시피를 브루잉으로 변환합니다. 추출 그래프만으로 에스프레소 설정을 추정하지 않습니다.</p>','주입 계획 확인',()=>{
 let code=$('paste').value.trim()
 if(code.startsWith(E.tag)){
   const x=E.read(code);insist(x.plan,'이 결과에는 브루잉 설정이 없습니다.');review(x.plan)
 }else{
   const r=E.recipe(code);review(E.convert(r),r)
 }
 return false
})
function recipes(){
 const box=$('recipes');box.replaceChildren()
 for(const [i,p] of [...library,sample].entries()){
  const card=document.createElement('div');card.className='card'
  card.innerHTML='<h3></h3><p class="sub"></p>'+table(p)+'<div class="line" style="margin-top:14px"></div>'
  card.firstChild.textContent=p.name+(i===library.length?' · 예시':'')
  card.querySelector('p').textContent=detail(p)
  const actions=card.lastChild
  actions.append(button('불러오기',()=>{if(!run)selectPlan(p)},'primary'),button('편집',()=>review(p)))
  if(i<library.length)actions.append(button('삭제',()=>{if(confirm('보관함에서 삭제할까요?')){library.splice(i,1);persist();recipes()}},'text edge'))
  box.append(card)
 }
}
function historyView(i=0){
 currentLog=i
 const list=$('records'),review=$('review');list.replaceChildren()
 if(!records.length){review.textContent='아직 기록이 없습니다. 추출을 마치면 여기에 결과가 저장됩니다.';return}
 for(const [j,x] of records.entries()){
  const item=button(x.name,()=>historyView(j),'card item'+(j===i?' on':''))
  const subtitle=document.createElement('span');subtitle.className='sub'
  subtitle.textContent=(x.source==='demo'?'가상':'실기')+' · '+new Date(x.time).toLocaleString('ko-KR')
  item.append(subtitle);list.append(item)
 }
 const x=records[i]
 review.innerHTML='<h2></h2><p class="sub"></p><div class="metrics"></div><div class="plot"></div>'+E.legend()+'<p class="sub">최고 압력과 최대 유량을 표시합니다. 최근 20회까지 이 브라우저에 저장됩니다.</p><div class="line" style="flex-wrap:wrap"></div>'
 review.firstChild.textContent=x.name;review.querySelector('p').textContent=E.description(x)
 metrics(review.querySelector('.metrics'),E.stats(x.samples),true)
 const g=review.querySelector('.plot');g.innerHTML=E.chart(x.samples,g.clientWidth)
 const actions=review.lastChild
 actions.append(button('결과 코드 복사',()=>output(E.encode(x)),'primary'))
 if(x.plan)actions.append(button('이 설정 불러오기',()=>{if(!run)selectPlan(x.plan)}))
 actions.append(button('삭제',()=>{if(confirm('이 기록을 삭제할까요?')){records.splice(i,1);persist();historyView()}},'text edge'))
}
function switchTab(k){
 tab=k;set('heading',{home:'나의 프리머스',library:'레시피 보관함',history:'추출 기록'}[k])
 document.querySelectorAll('.view').forEach(v=>v.hidden=v.id!==k)
 document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.tab===k))
 if(k==='library')recipes()
 if(k==='history')historyView()
 paint(true)
}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>switchTab(b.dataset.tab))
$('choose').onclick=()=>switchTab('library')
$('back').onclick=()=>switchTab('home')
function metrics(box,values,peak=false){
 box.innerHTML=values.map((v,i)=>{
  const [n,u]=v.split(' ')
  return '<div><small>'+['추출 시간',peak?'최고 압력':'압력',peak?'최대 유량':'유량','추출량'][i]+'</small><b>'+n+'</b> <span>'+u+'</span></div>'
 }).join('')
}
function startRecord(info){
 result=null;stopRequested=false;note()
 run={...info,source,time:Date.now(),samples:[]}
}
function finish(outcome){
 if(!run)return
 const raw=run;run=null;armed=false
 try{
  result=E.read(E.encode({...raw,samples:E.series(raw.samples),outcome}))
  records.unshift(result);records.splice(20);persist()
 }catch(e){note('기록 저장 실패 · '+e.message)}
 if(tab==='history')historyView()
 paint(true)
}
let simStart=0
function playDemo(){
 if(run){
  if(run.samples.length===1){run=null;paint();return}
  finish('stopped');return
 }
 startRecord({mode:'brew',plan,name:plan.name,temp:plan.temp})
 simStart=performance.now()
 tick()
}
function tick(){
 if(!run||source!=='demo')return
 const i=Math.min(sim.length-1,Math.floor((performance.now()-simStart)*Number($('speed').value)/100))
 while(run.samples.length<=i)run.samples.push(sim[run.samples.length])
 if(i===sim.length-1)finish('complete');else paint()
}
setInterval(tick,100)
// The device build is served by Naoken itself. The local helper is optional.
let csrf='',sid=''
async function request(path,data,html=false){
 const headers={}
 if(data){headers['Content-Type']='application/json';if(path==='/ctl')headers['X-NK-CSRF']=csrf}
 const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000)
 try{
  const res=await fetch(path,{cache:'no-store',method:data?'POST':'GET',headers,body:data?JSON.stringify(data):undefined,signal:controller.signal,redirect:'error'})
  const body=await res.text()
  if(html&&res.ok)return body
  let x
  try{x=JSON.parse(body)}catch{}
  insist(res.ok&&x&&!x.error&&x.ok!==false,x?.error||x?.msg||(res.status===429?'요청 간격을 확인하세요.':'머신 연결과 PIN, 원격 조작 설정을 확인하세요.'))
  return x
 }finally{clearTimeout(timer)}
}
async function login(){
 const pin=$('pin').value;$('pin').value=''
 if(embedded){
  if(pin){insist(/^\d{6}$/.test(pin),'숫자 6자리를 입력하세요.');await request('/pin?v='+pin,null,true)}
  const home=await request('/',null,true)
  csrf=/csrf:"([0-9a-f]{32})"/i.exec(home)?.[1]
  insist(csrf,'PIN 인증이 필요합니다. LCD의 PIN을 확인하세요.')
  link=location.hostname
 }else{
  const ip=$('ip').value.trim()
  ;({sid}=await request('/session',{ip,pin}))
  link=ip
 }
}
async function readDevice(from=0){
 if(!embedded)return request('/read',{sid,from})
 const live=await request('/live?from='+from)
 return {live,brew:live.scr===3?await request('/brew'):null}
}
function brewPlan(br){
 const p=br.ps[br.cur]
 return E.plan({name:br.tn||'브루잉 '+(br.cur+1),dose:null,temp:p.t,rows:Array.from({length:p.n},(_,i)=>[p.g[i],p.s[i],p.f[i],p.ri[i]])})
}
function same(br,p){
 if(!br||br.cur!==3)return false
 const a=brewPlan(br)
 return a.temp===p.temp&&JSON.stringify(a.rows)===JSON.stringify(p.rows)
}
function toHex(name){
 const enc=new TextEncoder();let bytes=''
 for(const c of name){const b=enc.encode(c);if(bytes.length+b.length*2>64)break
 bytes+=Array.from(b,v=>v.toString(16).padStart(2,'0')).join('')}
 return bytes
}
function tempCmd(p){
 const a=E.plan(p)
 return {cmd:'btmp',bt:a.temp,nh:toHex(a.name),bp:a.rows.map(([g,t,f,u])=>[g,t,f,u,g/f>4?2.5:0].join(',')).join(';')}
}
async function command(c){
 const x=embedded?await request('/ctl',c):await request('/action',{sid,command:c,expected:c.cmd==='bgo'?tempCmd(plan):undefined})
 insist(x.ok===true&&x.cmd===c.cmd,'응답을 확인하지 못했습니다. 머신에서 직접 확인하세요.')
 nextAction=Date.now()+800
}
function addPoint(t,p,f,w){
 if(!run||![t,p,f,w].every(Number.isFinite))return
 const point=[Math.round(t*1000),Math.round(p*100),Math.round(f*100),Math.round(w*100)]
 if(point[0]>(run.samples.at(-1)?.[0]??-1))run.samples.push(point)
}
function consume({live:l,brew:b}){
 insist(l&&Number.isInteger(l.act)&&Number.isInteger(l.scr)&&typeof l.pressure==='number'&&(l.scr!==3||b),'지원되는 Naoken 응답이 아닙니다.')
 status={live:l,brew:b,at:Date.now()}
 if(armed&&!same(b,plan))armed=false
 if(b?.st===1){
  if(!run){
    let used=null
    try{used=armed&&same(b,plan)?plan:brewPlan(b)}catch{}
    startRecord({mode:'brew',plan:used,name:used?.name||'브루잉',temp:b.ps[b.cur]?.t??null})
  }
  addPoint(b.el,l.pressure,b.pour?l.flow:0,b.got)
 }else if(run?.mode==='brew'){
   const last=run.samples.at(-1)
   if(last&&b&&[2,3].includes(b.st)&&Math.round(b.got*100)!==last[3])last[3]=Math.round(b.got*100)
   finish(b?.st===2?'complete':b?.st===3?'stopped':'ended')
 }else{
   const shot=l.act===1&&l.scr===2
   if(shot&&!run)startRecord({mode:'espresso',name:l.prof||'에스프레소',temp:l.bt??null})
   if(run?.mode==='espresso'){
     const a=l.pts
     if(a&&a.from===run.samples.length&&a.n){
       for(let k=0;k<a.n;k++)run.samples.push([(a.from+k)*100,a.p[k],a.f[k],a.w[k]])
     }else if(!l.hist_n&&shot)addPoint(l.brew_s,l.pressure,l.flow,l.weight)
     if(!shot&&(!a?.n||run.samples.length>=l.hist_n))finish(stopRequested?'stopped':'ended')
   }
 }
}
async function poll(){
 if(source==='demo'||busy||offline||flying)return
 flying=true
 const gen=session
 try{
  const x=await readDevice(run?.mode==='espresso'?run.samples.length:0)
  if(session===gen&&!busy)consume(x)
 }catch(e){
  if(session===gen){offline=true;armed=false;note('수신이 끊겼습니다. 머신에서 직접 상태를 확인하고 필요하면 정지하세요. '+e.message)}
 }finally{flying=false;paint()}
}
setInterval(poll,400)
function online(){
 return !offline&&status&&Date.now()-status.at<2500
}
function checkBrew(x,start){
 const {live:l,brew:b}=x
 insist(l.scr===3&&b,'먼저 머신 LCD에서 브루잉 화면을 열어 주세요.')
 insist(l.ctl&&b.ctl&&!l.act&&!l.err&&!l.mo&&!l.slp&&b.st!==1,'대기 상태와 원격 조작 허용을 확인하세요.')
 if(start){
  insist(same(b,plan),'임시 프로필이 바뀌었습니다. 다시 적용하세요.')
  insist(l.rdy&&l.link_ok&&!l.paddle_mode,l.nw||'예열, 패들, 저울과 연결을 확인하세요.')
 }
}
$('connect').onclick=()=>{
 if(source==='machine'){
  if(run&&!offline)return note('추출 중에는 머신 연결을 변경할 수 없습니다.')
  dialog('로컬 연결','<p id="address"></p><p>연결을 종료해도 머신은 정지하지 않습니다. 가상 머신으로 돌아갑니다.</p>','연결 종료',async()=>{
   session++
   if(!embedded)await request('/disconnect',{sid}).catch(()=>{})
   if(run)finish('ended')
   sid=csrf=link='';source='demo';status=null;offline=false;selectPlan(plan);note()
  });set('address',link);return
 }
 if(!embedded&&!local){
  dialog('가상 머신 체험판','<p>실제 프리머스와 연결하려면 배포 패키지의 로컬 서버를 실행하거나, 전용 페이지를 포함한 Naoken의 로컬 주소에서 열어 주세요.</p>','확인',()=>{});return
 }
 dialog('Naoken 연결','<p>같은 공유기에서 웹 연결을 켜세요. PIN은 내부망 HTTP로 전달됩니다. 신뢰하는 네트워크에서만 이용하세요.</p>'+(embedded?'':'<label>머신 IPv4 주소<input id="ip" placeholder="예) 172.30.1.5"></label>')+'<label>웹 PIN<input id="pin" autocomplete="off" inputmode="numeric" maxlength="6" type="password" placeholder="'+(embedded?'이미 로그인했다면 비워 두세요':'LCD의 6자리 숫자')+'"></label>','로컬 연결',async()=>{
   await login()
   const x=await readDevice()
   session++;source='machine';armed=offline=false;result=null;note()
   try{consume(x)}catch(e){source='demo';throw e}
   switchTab('home')
 })
}
$('play').onclick=async()=>{
 if(source==='demo')return playDemo()
 if(run){
  const stop=run.mode==='brew'?'bstop':'stop'
  busy=true;paint()
  try{await command({cmd:stop});stopRequested=true;note('정지 응답을 받았습니다. 머신 정지를 확인하세요.')}
  catch(e){note(e.message+' 머신에서 직접 정지하세요.')}
  finally{busy=false;paint()}
  return
 }
 const start=armed
 dialog(start?'실제 브루잉 시작':'임시 프로필 적용','<p id="target"></p>'+table(plan)+(start?'<p>뜨거운 물이 나옵니다. 연결 장애 시 머신에서 직접 정지하세요.</p><label class="line"><input id="attend" type="checkbox">머신 옆에서 컵과 추출 준비를 확인했습니다.</label>':'<p>머신의 임시 설정만 교체합니다. 기존 프리셋은 유지되며 추출은 별도로 시작합니다.</p>'),start?'실제 추출 시작':'머신에 적용',async()=>{
   insist(!run&&online()&&source==='machine','상태를 다시 확인하세요.')
   if(start)insist($('attend').checked&&armed,'준비 상태와 임시 적용 여부를 확인하세요.')
   const x=await readDevice()
   checkBrew(x,start)
   try{
     await command(start?{cmd:'bgo',confirm:1}:tempCmd(plan))
     const after=await readDevice()
     if(!start)insist(same(after.brew,plan),'머신 재조회 값이 다릅니다. 적용 내용을 확인하세요.')
     armed=true;consume(after)
     if(start&&!run){armed=false;note('명령 후 상태를 확인할 수 없습니다. 머신을 확인하세요.')}
     else if(!start)note('임시 적용을 확인했습니다. 준비가 끝나면 실제 추출 시작을 눌러 주세요.')
   }catch(e){armed=false;$('dialog').close();note('명령을 다시 보내지 마세요. 머신을 직접 확인하세요. '+e.message)}
 })
 set('target',link+' · '+plan.name+' · '+detail(plan))
}
function paint(force=false){
 if(!plan)return
 const demo=source==='demo',b=status?.brew,l=status?.live,last=run?.samples.at(-1)
 const recording=!!run
 set('connect',demo?'가상 머신':offline?'연결 끊김':link)
 $('connect').classList.toggle('real',!demo)
 $('connect').disabled=busy||recording&&!offline
 $('import').disabled=$('choose').disabled=recording||busy
 show('other',recording&&tab!=='home')
 if(recording)set('otherStatus',(demo?'가상':'실기')+' 추출 중 · '+((last?.[0]||0)/1000).toFixed(1)+'초')
 if(tab!=='home')return
 const espresso=run?.mode==='espresso'
 const name=run?.name||plan.name
 set('name',name)
 set('rtype',espresso?'에스프레소':'브루잉')
 set('desc',espresso?'머신에서 추출 중 · '+run.temp+' °C':detail(run?.plan||plan))
 const key=JSON.stringify([espresso,plan,run?.plan])
 if(force||recipeId!==key){
  recipeId=key
  $('details').innerHTML=espresso?'<p class="mini">현재 머신의 에스프레소 프로필을 기록합니다. 종료 시 압력, 유량, 추출량이 저장됩니다.</p>':table(run?.plan||plan)
 }
 const now=(last?.[0]||0)/1000
 let idx=-1
 if(!espresso&&recording)(run.plan||plan).rows.forEach((r,i)=>{if(now>=r[1])idx=i})
 document.querySelectorAll('#details tbody tr').forEach((r,i)=>r.classList.toggle('now',i===idx))
 const preview=!run&&!result,values=run?.samples||result?.samples||(demo?sim:[])
 const lastPt=run?.samples.at(-1)||result?.samples.at(-1)||[0,0,0,0]
 set('graphTitle',recording?'실시간 추출':result?'최근 추출 결과':demo?'예상 주입 곡선':'실기 모니터')
 set('phase',offline?'수신 중단':recording?espresso?'추출 중':(idx+1)+'차 주입':result?result.outcome==='stopped'?'수동 종료':'기록 완료':demo?'시뮬레이션':armed?'임시 적용 완료':'연결됨')
 const data=preview&&!demo&&l?[0,l.pressure*100,l.flow*100,(l.sw??l.weight)*100]:lastPt
 metrics($('metrics'),data.map((x,i)=>(x/(i?100:1000)).toFixed(1)+[' s',' bar',' mL/s',' g'][i]))
 const g=$('plot')
 g.innerHTML=E.chart(E.series(values),g.clientWidth,g.clientWidth<490?200:250,demo?sim.at(-1)?.[0]:0)
 $('copy').disabled=!result
 show('speed',demo);$('speed').disabled=recording
 const allowed=online()&&l?.ctl
 $('play').disabled=busy||(!demo&&(!allowed||(recording?espresso&&l?.paddle_mode:!b||l?.act||l?.err||l?.mo||l?.slp||!b?.ctl||Date.now()<nextAction||armed&&!l?.rdy)))
 $('play').className=recording?'primary stop':'primary'
 set('play',recording?'■ 추출 정지':demo?'▶ 가상 추출 시작':armed?'실제 추출 시작':'머신에 임시 적용')
 set('hint',demo?'가상 머신입니다. 실제 머신에 전송하지 않습니다.':offline?'머신에서 직접 상태를 확인하세요.':recording?'현장에서 지켜보고 필요하면 머신에서 정지하세요.':!l?.ctl?'머신에서 원격 조작을 허용하세요.':!b?'머신에서 브루잉 화면을 열거나 에스프레소를 시작하세요.':armed?(l.nw||'현장에서만 시작하세요.'):'저장된 프리셋을 덮어쓰지 않습니다.')
 set('foot',result?result.name+' · '+E.description(result):demo?'시뮬레이션 · '+$('speed').value+'배속':offline?'마지막 수신값':'Naoken · 로컬 수신')
}
$('legend').innerHTML=E.legend()
$('speed').onchange=()=>paint()
window.onresize=()=>{if(tab==='history')historyView(currentLog);else paint()}
window.onbeforeunload=e=>{if(run){e.preventDefault();e.returnValue=''}}
sim=simulate(plan);paint(true)

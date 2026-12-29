'use strict'
/*session.js*/
/*latency.js*/
/*offline.js*/
const $=id=>document.getElementById(id)
const text=(id,v)=>{if($(id).textContent!==String(v))$(id).textContent=v}
const html=(id,v)=>{if($(id)._view!==v){$(id).innerHTML=v;$(id)._view=v}}
const esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const num=Number.isFinite
const fmt=(v,u='',d=1)=>num(v)?v.toFixed(d)+u:'—'
const on=v=>v==null?'—':v?'켜짐':'꺼짐'
const pad=v=>String(v).padStart(2,'0')
const clock=v=>num(v)?pad(Math.floor(v/60))+':'+pad(Math.floor(v%60)):'—'
const row=(k,v)=>'<div class="row"><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>'
const rows=a=>a.map(([k,v])=>row(k,v)).join('')
const metric=(k,v,u='',d=1)=>'<div class="metric"><small>'+esc(k)+'</small><strong>'+fmt(v,'',d)+(num(v)?'<em>'+u+'</em>':'')+'</strong></div>'
const badge=s=>'<span class="pill">'+esc(s)+'</span>'
const head=(s,v)=>'<div class="flex"><h2>'+esc(s)+'</h2>'+badge(v)+'</div>'
const table=(labels,body,active=-1)=>'<table><thead><tr>'+labels.map(l=>'<th>'+esc(l)+'</th>').join('')+'</tr></thead><tbody>'+body.map((r,j)=>'<tr class="'+(j===active?'now':'')+'">'+r.map(v=>'<td>'+esc(v)+'</td>').join('')+'</tr>').join('')+'</tbody></table>'
const states=['보드 연결 대기','대기 중','예열 중','준비 완료','보일러 급수','배수 중','진단 중','종료 대기','보정 중','업데이트 중','서비스 모드']
const acts=['대기','추출','물 흘리기','온수','스팀','세척','물통 채우기']
const phases=['대기','프리인퓨전','불림','본 추출','추출 종료']
const screens=['기타','홈','추출 · 결과','브루잉']
const models=['미등록','BOOKOO','TIMEMORE DOT','Acaia','Felicita','HIROIA JIMMY','MAVO Lumicurve']
const scaleStages=['꺼짐','검색 중','연결 중','서비스 확인','인증 중','무게 대기','무게 수신 중']
const scaleErrors={0:'없음',3:'연결 실패',4:'통신 오류',5:'모델 확인',6:'단위 확인',7:'시간 초과',8:'저장 오류',10:'인증 실패',11:'g 모드 확인'}
const faultNames=['메인보드 연결','AC 전원','보일러 센서','그룹 센서','스팀 센서','보일러 가열','그룹 가열','스팀 가열','보일러 온도 미상승','그룹 온도 미상승','스팀 온도 미상승','물통 · 유량','급수 실패','과열','보일러 수위 · 과열','과압','유입량 보호']
const keys=['home','espresso','brew','history','device']
let tab='home',live=null,br=null,info=null,profiles=null,selected=null,preset=null,detail=null
let source='local',recIndex=0,cloud=[],archive=null,scan=0,invalid=0,stamp=0,rt=0,fw='',lastUptime=0
let run=null,result=null,history=[],notice='',failed='',busy=false,missed=0,deferredReads=0
let due={brew:0,prof:0,info:0,detail:0,slot:0}
const storage='primus08.shots'
try{const saved=JSON.parse(localStorage.getItem(storage)||'[]');if(Array.isArray(saved))history=saved.filter(x=>x&&Array.isArray(x.points)).slice(0,20)}catch{}
const scaleName=()=>info?.registered||info?.scale_kind||models[info?.model||0]
const scaleStatus=()=>num(live?.sw)?'연결됨':info?.scale_link===2?'무게 대기':scaleStages[info?.scale_stage]||'미연결'
const battery=()=>info?.scale_link===2&&num(info.battery)&&info.battery>=0&&info.battery<=100?info.battery+'%':'—'
const brewName=(i,b=br)=>i===3?(b?.tn||'임시 프리셋'):'프리셋 '+(i+1)
const pList=()=>profiles?[...profiles.list,...(profiles.tn?[{i:profiles.cur,n:profiles.tn,temp:true}]:[])]:[]
const unit=k=>k?'mL/s':'bar'
const series=[
 ['압력 · bar','#b15d36'],['유량 · mL/s','#347994'],['누적량 · g','#638039'],
 ['목표 · bar','#824b79'],['목표 · mL/s','#8266a4'],['저울 · g','#228477']
]
// [seconds, pressure, indicated flow, accumulated weight, pressure target, flow target, BLE weight]
function chart(points,width,{duration=0,grid=[],compact=false}={}){
 const w=Math.max(220,Math.floor(width||300)),h=compact?152:w<490?218:268
 const left=28,right=w-34,top=12,bottom=h-27
 const visible=series.map((_,j)=>j+1).filter(k=>points.some(p=>num(p[k])))
 let high=compact?3:12,grams=40
 for(const p of points)for(const k of visible)if(num(p[k])){
  if(k===3||k===6)grams=Math.max(grams,p[k]);else high=Math.max(high,p[k])
 }
 high=Math.ceil(high/4)*4;grams=Math.ceil(grams/20)*20
 const end=Math.max(points.at(-1)?.[0]||0,duration)
 const span=compact?Math.max(end,1):Math.ceil(Math.max(end,30)/(end>90?30:10))*(end>90?30:10)
 const x=t=>left+t/span*(right-left),y=(v,max)=>bottom-Math.max(0,v)/max*(bottom-top)
 const label=(a,b,t,align='middle')=>`<text x="${a}" y="${b}" text-anchor="${align}" fill="#758177" font-size="11">${esc(t)}</text>`
 let svg=`<svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="시간별 추출 곡선">`
 for(let j=0;j<=4;j++){
  const yy=y(j,4)
  svg+=`<path d="M${left} ${yy} H${right}" stroke="#dfe3db" stroke-dasharray="4 4"/>`+label(left-6,yy+4,j*high/4,'end')
  if(!compact)svg+=label(right+5,yy+4,grams*j/4,'start')
 }
 for(let j=0;j<=5;j++){
  const t=j*span/5
  svg+=label(x(t),bottom+19,span>=120?clock(t):Number(t.toFixed(1))+'s')
 }
 for(const t of grid)if(t>0&&t<span)svg+=`<path d="M${x(t)} ${top} V${bottom}" stroke="#b6bead" stroke-dasharray="3 4"/>`
 for(const k of visible){
  let d='',prev=-1
  for(const p of points){
   if(!num(p[k])){prev=-1;continue}
   d+=(prev<0||(!compact&&p[0]-prev>2)?'M':'L')+x(p[0]).toFixed(2)+' '+y(p[k],k===3||k===6?grams:high).toFixed(2)
   prev=p[0]
  }
  svg+=`<path d="${d}" fill="none" stroke="${series[k-1][1]}" stroke-width="${k>3?1.6:2.1}" stroke-linejoin="round" ${k>=4?'stroke-dasharray="5 4"':''}/>`
 }
 if(!points.length)svg+=label(w/2,h/2-8,'머신에서 추출을 시작하면 표시됩니다')
 const legend=visible.map(k=>'<span style="color:'+series[k-1][1]+'">'+series[k-1][0]+'</span>').join('')
 return [svg+'</svg>',legend]
}
function graph(points,width,options){
 const [g,l]=chart(points,width,options)
 return g+'<div class="legend">'+l+'</div>'
}
function begin(mode,l,b){
 run={mode,time:Date.now(),name:mode==='brew'?brewName(b.cur,b):l.paddle_mode?'패들 추출':l.prof||'에스프레소',
  temp:mode==='brew'?b.ps[b.cur].t:l.bt,points:[],shot:l.shot,partial:mode==='brew'&&b.el>1,plan:mode==='brew'?b.ps[b.cur]:null}
 result=null;showTab('home');$('monitor').scrollIntoView({block:'start'})
}
function finish(reason,partial=false){
 if(!run)return
 run.end=reason||'추출 종료';run.partial=run.partial||partial
 if(run.points.length){
  result=run
  history=[run,...history].slice(0,20)
  try{localStorage.setItem(storage,JSON.stringify(history))}catch{notice='브라우저 저장 공간이 부족해 이번 결과는 현재 화면에서만 볼 수 있습니다.'}
  if(source==='local')recIndex=0
  resetArchive()
 }
 run=null
}
function append(a){
 if(!a||!run||a.from!==run.points.length||!Number.isInteger(a.n)||a.n<0||a.n>200)return false
 const fields=['p','f','w','sp','spk']
 if(fields.some(k=>!Array.isArray(a[k])||a[k].length!==a.n||!a[k].every(num)))return false
 for(let j=0;j<a.n;j++){
  const flow=a.spk[j]&1
  run.points.push([(a.from+j)/10,a.p[j]/100,a.f[j]/100,a.w[j]/100,flow?null:a.sp[j]/100,flow?a.sp[j]/100:null])
 }
 return true
}
async function consume(l,b){
 const brewing=b?.st===1
 const espresso=l.act===1&&l.scr!==3&&!brewing
 if(run?.mode==='brew'){
  if(brewing&&b.el+0.5<(run.points.at(-1)?.[0]||0))finish('새 브루잉',true)
  else if(!brewing){
   if(b&&b.st>=2&&run.points.length){
    const p=run.points.at(-1)
    if(b.el>p[0])run.points.push([b.el,l.pressure,l.flow,b.got,null,null,b.sw])
    else p[3]=b.got
   }
   finish(b?.end||'브루잉 종료',!b||b.st<2)
  }
 }
 if(run?.mode==='espresso'&&(brewing||l.scr===3||l.hist_n<run.points.length||(espresso&&l.shot!==run.shot)))finish('이전 추출',true)
 if(brewing){
  if(!run)begin('brew',l,b)
  const last=run.points.at(-1)
  if(last&&b.el-last[0]>2)run.partial=true
  if(!last||b.el>last[0])run.points.push([b.el,l.pressure,l.flow,b.got,null,b.pour?l.setpoint:null,b.sw])
  return
 }
 if(!run&&(espresso||(l.scr===2&&l.hist_n>0&&result?.completedShot!==l.shot)))begin('espresso',l)
 if(run?.mode!=='espresso')return
 // Naoken increments the shot counter at stop. Keep its last 10 Hz samples.
 append(l.pts)
 for(let n=0;n<5&&run.points.length<l.hist_n;n++){
  const part=await get('/shot?from='+run.points.length)
  if(part.shot!==l.shot||!part.n||!append(part))break
 }
 if(!espresso&&run.points.length>=l.hist_n){
  run.completedShot=l.shot
  finish(l.stop_reason)
  due.prof=0
 }
}
function home(){
 const l=live,x=info
 const power=l.mo?'머신 꺼짐':run?(run.mode==='brew'?'브루잉 중':'에스프레소 추출 중'):l.act?acts[l.act]:states[l.state]
 text('state',power||l.state_name)
 text('lcd','LCD · '+screens[l.scr])
 text('reason',l.nw||'가열 '+on(l.heat)+' · 스팀 '+on(l.steam))
 html('temps',[['보일러','hw'],['그룹','gp'],['스팀','st']].map(([k,v])=>metric(k,l['t_'+v],'°C').replace('</strong>','</strong><small>목표 '+fmt(l['tgt_'+v],'°C',0)+'</small>')).join(''))
 html('scale',head('블루투스 저울',scaleStatus())+'<p class="big" id="grams">'+fmt(l.sw)+'<em> g</em></p>'+rows([
  ['등록 기기',scaleName()],['배터리',battery()],['측정 방식',l.so?'시간 기준':l.scale?'저울 연동':num(l.sw)?'무게 수신 중':'대기']
 ]))
 html('selection',head('머신에서 선택한 설정',l.pm?'유량 패들':'압력 패들')+rows([['에스프레소',l.prof],['목표 온도',fmt(l.bt,' °C',0)],['브루잉',br?brewName(br.cur)+' · '+br.ps[br.cur].t+' °C':'—'],['가열 / 스팀',on(l.heat)+' / '+on(l.steam)]]))
 const current=run||result,p=current?.points.at(-1)
 text('title',run?'실시간 추출':result?'최근 추출 결과':'실기 모니터')
 text('phase',run?(run.mode==='brew'?(br.pour?'주입 중':'주입 대기'):phases[l.phase]||'추출 중'):result?'종료':'대기')
 text('caption',current?[current.name,fmt(current.temp,' °C',0),current.end,current.partial?'일부 구간만 수신':null].filter(Boolean).join(' · '):'실제 추출이 시작되면 그래프가 자동으로 그려집니다.')
 const b=run?.mode==='brew'
 const duration=p?.[0]??0
 html('metrics',metric('경과 시간',duration,'s')+metric('압력',p?p[1]:l.pressure,'bar',2)+metric('유량',p?p[2]:l.flow,'mL/s',2)+metric(current?.mode==='brew'?'누적 주입량':'추출량',p?p[3]:l.weight,'g'))
 const [svg,legend]=chart(current?.points||[],$('plot').clientWidth,{grid:current?.plan?.s||[]})
 html('plot',svg);html('legend',legend)
 html('monitorFoot','<span>'+esc(b?(br.i+1)+'차 · 남은 양 '+fmt(br.left?.[br.i],' g'):(current?.points.length||0)+'개 측정점')+'</span><span>현재 저울 '+fmt(l.sw,' g')+' · '+battery()+'</span>')
}
function button(action,i,title,desc,active){
 return '<button data-'+action+'="'+i+'" class="'+(active?'active':'')+'"><b>'+esc(title)+'</b><small>'+esc(desc)+'</small></button>'
}
function espressoTab(){
 if(!profiles)return
 text('ecount','저장 '+profiles.list.length+'개 · 머신 선택 '+(profiles.tn||profiles.list.find(p=>p.i===profiles.cur)?.n||live?.prof)+(connected?' · 목록을 눌러 미리본 뒤 머신에 적용하세요.':' · 마지막 동기화 기준'))
 html('profiles',pList().map(p=>button('profile',p.i,project(false,p.i,p).n,[jobs['e'+p.i]?'수정본':'',profiles.cur===p.i?(connected?'● 적용 중':'마지막 선택'):'',p.temp?'임시':p.b?'기본':'사용자',p.fl?'유량':'압력',project(false,p.i,p).tg?project(false,p.i,p).tg+' g':''].filter(Boolean).join(' · '),selected===p.i)).join(''))
 const d=detail
 if(!d||d.i!==selected)return html('detail',selected==null?'저장된 프로필이 없습니다.':connected?'선택한 프로필을 읽는 중입니다.':'상세 정보가 아직 저장되지 않았습니다.')
 const pi=d.pi||[],kind=d.k??d.gf
 const pts=d.g.map((v,i)=>[d.gt*i/d.g.length,null,null,null,d.gf?null:v,d.gf?v:null])
 const pre=pi[0]?fmt(pi[1]?pi[3]:pi[2],' '+unit(pi[1]))+' · '+(pi[0]===1?pi[4]+' s':pi[5]+' mL')+' · 대기 '+pi[6]+' s':'꺼짐'
 const steps=(d.s||[]).map(([v,t,r,c,hi,e],i)=>[pad(i+1),v,t+' s',r+' s',c?e+['',' g',' bar',' mL/s'][c]:'—'])
 html('detail',head(d.n,d.i===profiles.cur?'머신 선택':'미리보기')+'<p class="sub">목표 곡선'+(jobs['e'+d.i]?' (동기화 전 머신 기준)':'')+' · '+fmt(d.gt,' s')+'</p>'+
  graph(pts,Math.max(220,$('detail').clientWidth-44),{duration:d.gt,grid:d.gb||[],compact:true})+
  rows([['추출 목표',d.tg?fmt(d.tg,' g'):'꺼짐'],['프리인퓨전',pre],['제어 방식',kind?'유량':'압력'],['최대 설정',fmt(d.m??pList().find(p=>p.i===d.i)?.mx,' '+unit(kind))],...(d.sc!=null?[['저울',on(d.sc)],['최대 추출량',fmt(d.w,' g',0)]]:[])])+
  (steps.length?'<h3>단계별 설정</h3>'+table(['단계',unit(kind),'시간','램프','종료값'],steps):'<p class="sub">이 프로필은 머신에서 목표 곡선만 제공합니다.</p>'))
}
function brewTab(){
 if(!br)return
 const p=project(true,preset,br.ps[preset]),active=preset===br.cur
 html('presets',br.ps.map((v,i)=>button('preset',i,brewName(i),[jobs['b'+i]?'수정본':'',br.cur===i?(connected?'● 적용 중':'마지막 선택'):'',project(true,i,v).n+'회',project(true,i,v).t+' °C'].filter(Boolean).join(' · '),preset===i)).join(''))
 if(!p)return
 const amount=p.g.reduce((a,b)=>a+b,0)
 const data=p.g.map((g,i)=>[pad(i+1),clock(p.s[i]),g,p.f[i]===10?'최대':p.f[i],p.ri[i]+' / '+p.ro[i]])
 html('preset',head(brewName(preset),active?'머신 선택':'미리보기')+
  '<p class="summary">'+amount+' g · '+p.t+' °C · '+p.n+'회 주입</p>'+
  table(['순서','시작','g','mL/s','램프 ↑ / ↓ (s)'],data,active&&br.st===1?br.i:-1)+
  (connected&&active?rows([['상태',['설정','진행 중','완료','중단'][br.st]],['진행 시간',fmt(br.el,' s')],['주입량',fmt(br.got,' g')],['현재 저울',fmt(br.sw,' g')],['그룹 온도',fmt(br.tc,' °C')],...(br.st===1?[['주입별 남은 양',br.left.join(' / ')+' g']]:[]),...(br.end?[['종료 이유',br.end]]:[])]):'')+
  '<p class="sub">웹에서 프리셋을 열어도 머신의 선택은 바뀌지 않습니다.</p>')
}
function resetArchive(){
 generation++;scan=0;invalid=0;due.slot=0;partial.clear()
 cloud=cloud.filter(r=>r.points);selectRecord()
}
function selectRecord(){
 if(source!=='machine')return
 if(recIndex>=cloud.length)recIndex=0
 archive=cloud[recIndex]?.points?cloud[recIndex]:null
}
function historyTab(){
 document.querySelectorAll('[data-source]').forEach(e=>e.classList.toggle('active',e.dataset.source===source))
 const machine=source==='machine',list=machine?cloud:history
 const loading=machine&&connected&&scan<20,waiting=machine&&connected&&(run||live?.act||live?.scr!==1)
 text('histMsg',machine?(waiting?'머신이 유휴 상태이고 LCD가 홈일 때 조회할 수 있습니다.':loading?'머신 저장 슬롯 확인 중 · '+scan+'/20':'머신 저장 '+cloud.length+'건 · '+(connected?'최근 순':'오프라인 저장본')+(invalid?' · 읽기 오류 '+invalid+'건':'')):'이 브라우저에서 수신한 최근 20건 · 시간은 접속 기기 기준입니다.')
 html('records',list.map((r,j)=>button('record',j,r.name,machine?'#'+r.seq+' · '+fmt(r.duration,' s')+' · '+(r.final?fmt(r.final,' g'):'무게 없음'):new Date(r.time).toLocaleString('ko-KR')+' · '+(r.mode==='brew'?'브루잉':'에스프레소'),recIndex===j)).join(''))
 const r=machine?archive:history[recIndex]
 if(!r)return html('record',loading||cloud.length&&machine?connected?'기록을 읽는 중입니다.':'이 기록은 아직 다운로드가 끝나지 않았습니다.':'표시할 추출 기록이 없습니다.')
 const p=r.points.at(-1),incomplete=machine&&r.points.length<r.n
 const extra=machine?[['목표 무게',r.target?fmt(r.target,' g'):'—'],['첫 방울',r.drop_ms?fmt(r.drop_ms/1000,' s',2):'—'],['초기 / 이후 유속',[r.r1,r.r2].map(v=>v?fmt(v/1000,' g/s',2):'—').join(' / ')]]:[['온도 설정',fmt(r.temp,' °C',0)],['종료',r.end]]
 html('record',head(r.name,machine?'머신 기록':r.mode==='brew'?'브루잉':'에스프레소')+
  '<p class="sub">'+(incomplete?'불러오는 중 · ':'')+r.points.length+'개 측정점'+(r.partial?' · 일부 구간만 수신':'')+'</p>'+
  graph(r.points,Math.max(220,$('record').clientWidth-44),{grid:r.plan?.s||[]})+
  rows([['시간',fmt(machine?r.duration:p?.[0],' s')],['최종 무게',fmt(machine?r.final||null:p?.[3],' g')],...extra])+
  (machine?'<p class="sub">머신 저장 기록에는 시간별 무게가 없습니다.</p>':'')+
  '<button class="soft" style="margin-top:18px" data-save="json" '+(incomplete?'disabled':'')+'>측정 데이터 저장</button>')
}
function smartTargets(x){
 const goals=x.sm_goals??3
 return [goals&1?fmt(x.sm_s,' s'):'',goals&2?fmt(x.sm_g,' g'):''].filter(Boolean).join(' / ')||'직접 정지'
}
function device(){
 const x=info||{},l=live,latency=liveTiming.stats()
 const card=(k,a)=>'<article><h2>'+k+'</h2>'+rows(a)+'</article>'
 const schedule=(l.sc||'0').split(';')
 const timings=schedule.slice(1).map((s,i)=>{
  const [d,h,m,t,f]=s.split(',').map(Number)
  const day=[...'월화수목금토일'].filter((v,j)=>d&(1<<j)).join('')
  return [day+' '+pad(h)+':'+pad(m),!(f&4)?'비활성':f&2?'가열 끄기':t+' °C · 스팀 '+on(f&1)]
 })
 html('deviceCards',[
  card('연결 상태',[['펌웨어',fw],['로컬 주소',location.host],['최근 20회 중앙값 / 최대',latency.range],['최대 지연 시 LCD 대기 / 처리',latency.peak],['Wi-Fi 신호',x.wifi_dbm<0?x.wifi_dbm+' dBm':'—'],['메인보드',l.link_ok?'정상':'끊김'],['접속 기기',x.viewers],['가동 시간',clock(l.uptime_ms/1000)],['응답 번호',l.seq],['웹 권한','프로필 편집'],['오류 코드',l.err],['보드 오류 / 미확인', (x.mb_err??'—')+' / '+(x.err_unacked??'—')]]),
  card('블루투스 저울',[['등록 이름',x.registered||'미등록'],['등록 모델',models[x.model]||'—'],['연결 종류',x.scale_kind||'—'],['상태',scaleStatus()],['배터리',battery()],['실시간 무게',fmt(l.sw,' g')],['마지막 수신',fmt(x.age_ms,' ms 전',0)],['수신 횟수',x.frames],['영점 처리',x.tare_pending||x.taring?'진행 중':'대기'],['자동 영점',on(x.tare_start)],['저울 오류',scaleErrors[x.scale_error]??x.scale_error]]),
  card('추출 상태',[['LCD',screens[l.scr]],['동작',acts[l.act]],['추출 단계',phases[l.phase]],['프리인퓨전',fmt(l.preinf_s,' s')],['추출 시간',fmt(l.brew_s,' s')],['목표값',fmt(l.setpoint,' '+unit(l.sp_kind))],['통과 물량',fmt(l.shot_ml,' mL')],['추출량',fmt(l.weight,' g')],['종료 이유',l.stop_reason||'—'],['추출 가능',l.rdy?'가능':l.nw||'대기']]),
  card('가열과 급수',[['가열 / 스팀',on(l.heat)+' / '+on(l.steam)],['히터 기준',fmt(l.hb,' °C')],['예열',fmt(l.preheat_pct,'%',0)],['급수',fmt(l.fill_pct,'%',0)],['수위 값',l.level],['보일러 출력',fmt(x.duty_hw,' %')],['그룹 출력',fmt(x.duty_gp,' %')],['스팀 출력',fmt(x.duty_st,' %')],['추정 전류',fmt(x.amps,' A')],['펌프 출력값',x.pump_out]]),
  card('설정',[['패들 모드',l.pm?'유량':'압력'],['패들 위치',fmt(x.paddle*100,' %')],['최대 압력',fmt(l.mp,' bar')],['최대 유량',l.mf===10?'최대':fmt(l.mf,' mL/s')],['펌프 반응',['낮음','보통','높음'][x.pump_react]??x.pump_react],['스팀 세기',x.steam_power],['물 흘리기',fmt(x.flush_s,' s')],['온수',x.hot_water_ml===0?'수동':fmt(x.hot_water_ml,' mL',0)],['무게 정지',x.ws_predict?'예측 정지':'목표 도달'],['스마트 목표',smartTargets(x)]]),
  card('사용량 · 세척',[['추출 및 주입 횟수',l.shot],['스팀 횟수',x.stat_steams],['물 사용량',fmt(x.stat_water_ml,' mL')],['커피 세척',x.stat_cleans],['스팀 세척',x.stat_steam_cleans],['세척 이후 사용량',fmt(x.water_l,' L',2)],['세척 알림 기준',fmt(x.clean_alarm_l,' L',0)],['남은 세척 시간',fmt(x.clean_left_s,' s')],['압력 ADC 읽기 실패',l.adc_bad_total]]) ,
  card('화면 · 예약',[['밝기',fmt(x.brightness,' %',0)],['절전',['해제','시계','화면 꺼짐'][l.slp]],['자동 꺼짐',x.auto_off_min===0?'꺼짐':fmt(x.auto_off_min,'분',0)],['자동 꺼짐 대상',x.auto_off_heat?'가열':'머신'],['시각 동기화',schedule[0]==='1'?'완료':'대기'],...timings,...(!timings.length?[['예약','없음']]:[])]),
  card('센서 · 메모리',[['압력 ADC',x.p_adc],['압력 ADC 평균',x.p_adc_avg],['패들 ADC',x.pad_adc],['내부 RAM 여유',fmt(x.heap/1024,' KiB')],['최소 여유',fmt(x.heapMin/1024,' KiB')],['PSRAM 여유',fmt(x.psram/1048576,' MiB',2)],['가열 허용',on(x.allow_heat)],['급수 계통 허용',on(x.allow_hydraulics)]])
 ].join(''))
 if($('raw').parentElement.open)text('raw',JSON.stringify({live:l,info,brew:br,profiles,detail},null,2))
}
function render(){
 syncView()
 refreshControls()
 if(!connected&&(tab==='home'||tab==='device'))return
 const problem=[connected&&!live.link_ok?'메인보드 통신 끊김':'',connected?lErrors(live.err):'',notice,connected?failed:''].filter(Boolean).join(' · ')
 $('warning').hidden=!problem;text('warning',problem)
 $('openShot').hidden=!connected||!run||tab==='home'
 text('footer',connected?fw+' · 프로필과 저울 · '+rt+' ms':'Primus Local')
 ;({home,espresso:espressoTab,brew:brewTab,history:historyTab,device})[tab]()
}
function lErrors(err){return err?'오류 '+err+' · '+faultNames.filter((v,j)=>err&(1<<j)).join(', '):''}
function showTab(k){
 tab=k
 for(const name of keys)$(name).hidden=name!==tab
 $('monitor').hidden=tab!=='home'
 document.querySelectorAll('[data-tab]').forEach(e=>{e.classList.toggle('active',e.dataset.tab===k);e.setAttribute('aria-current',e.dataset.tab===k?'page':'false')})
 if(k==='espresso')due.prof=due.detail=0
 if(k==='brew')due.brew=0
 if(k==='device')due.info=0
 render();window.scrollTo(0,0)
}
document.addEventListener('click',e=>{
 const el=e.target.closest('button')
 if(!el)return
 const d=el.dataset
 if(d.tab)showTab(d.tab)
 if(el.id==='jump'){showTab('home');$('monitor').scrollIntoView()}
 if(d.profile!=null){selected=+d.profile;selectDetail();due.detail=0}
 if(d.preset!=null)preset=+d.preset
 if(d.source){source=d.source;recIndex=0;selectRecord()}
 if(d.record!=null){recIndex=+d.record;selectRecord();due.slot=0}
 if(d.refresh==='history')resetArchive()
 if(d.refresh==='prof'){due.prof=due.detail=0}
 if(d.refresh==='brew'){due.brew=0}
 if(d.refresh==='info')due.info=0
 if(d.save){
  const r=source==='machine'?archive:history[recIndex]
  if(!r)return
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify({columns:['s','bar','ml_s','g','target_bar','target_ml_s','scale_g'],record:r})],{type:'application/json'}))
  a.download='primus-'+(r.time||r.seq)+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
 }
 render()
})
async function get(path,measure=false){
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),3200)
 try{
  const result=measure?await liveTiming.request(path,ctl.signal):null
  const r=result?result.response:await fetch(path,{signal:ctl.signal,credentials:'same-origin',redirect:'error',cache:'no-store'})
  if(r.status===403)throw Error('auth')
  if(!r.ok)throw Error('HTTP '+r.status)
  return result?{data:JSON.parse(result.body),sample:result.sample}:await r.json()
 }finally{clearTimeout(timer)}
}
async function side(key){
 const time=Date.now()
 if(key==='info'){info=await get('/info');due.info=Date.now()+(rt>=500?3500:1600)}
 if(key==='brew'){
  due.brew=time+5000
  const b=await get('/brew')
  if(!b.ps?.[b.cur])throw Error('brew')
  if(preset==null||!b.ps[preset]||br?.cur!==b.cur)preset=b.cur
  br=b
  await cacheItem('brew',{ps:b.ps,cur:b.cur,st:0,tn:b.tn})
 }
 if(key==='prof'){
  due.prof=time+5500
  const p=await get('/prof')
  if(!Array.isArray(p.list))throw Error('prof')
  const follow=selected==null||selected===profiles?.cur
  profiles=p
  if(follow||!pList().some(v=>v.i===selected))selected=p.cur
  if(!pList().some(v=>v.i===selected))selected=p.list[0]?.i??null
  if(selected!==detail?.i){selectDetail();due.detail=0}
  await cacheItem('profiles',p)
 }
 if(key==='detail'||key==='background'){
  due.detail=time+6500
  const id=key==='detail'?selected:missingProfile(),d=await get('/prof?i='+id)
  if(d.i!==id||!Array.isArray(d.g)){due.prof=0;throw Error('profile')}
  await saveDetail(d)
 }
 if(key==='upload')await upload()
 if(key==='slot'){due.slot=time+100;await archiveStep()}
}
function nextRead(){
 const t=Date.now()
 if(document.hidden||sending)return
 if(run)return due.info<=t&&rt<500?'info':undefined
 if(tab==='espresso'&&selected!=null&&due.detail<=t)return 'detail'
 if(tab==='espresso'&&due.prof<=t)return 'prof'
 if(tab==='brew'&&due.brew<=t)return 'brew'
 if(due.info<=t)return 'info'
 if(due.brew<=t)return 'brew'
 if(due.prof<=t)return 'prof'
 if(live.scr!==1||live.act||live.mo||live.err||!live.link_ok)return
 if(!locked()&&!$('editor').open&&t>=cooldown&&t>=retryAt&&nextJob())return 'upload'
 if(missingProfile()!=null&&t>=prefetchAt)return 'background'
 if(t>=rescanAt){resetArchive();rescanAt=t+120000;checked.clear()}
 if(due.slot<=t&&(scan<20||cloud.some(x=>!x.points)))return 'slot'
}
async function poll(){
 if(busy||(document.hidden&&!run))return
 busy=true;clearTimeout(timer)
 const start=performance.now()
 try{
  if(!connected)await session()
  const from=run?.mode==='espresso'?run.points.length:live?.hist_n||0
  const {data:l,sample}=await get('/live?from='+from,true)
  if(!num(l.pressure)||!num(l.flow)||!Number.isInteger(l.scr)||!Number.isInteger(l.hist_n))throw Error('format')
  rt=liveTiming.record(sample)
  if(l.uptime_ms<lastUptime){
   finish('머신 재시작',true);result=null;connected=false
   await session()
  }
  lastUptime=l.uptime_ms
  if(!live||live.prof!==l.prof)due.prof=0
  live=l
  const received=Date.now()
  if(l.scr===3||run?.mode==='brew')await side('brew')
  await consume(l,l.scr===3||run?.mode==='brew'?br:null)
  stamp=received;missed=0;connected=true;problem=''
  render()
  // Leave room for the next sample after a slow response. Keep explicit
  // reads and pending writes available even on a consistently slow link.
  const key=nextRead()
  if(key){
   if(rt>=500&&(key==='slot'||key==='background')&&deferredReads<3){
    deferredReads++
    return
   }
   deferredReads=0
   try{await side(key);failed='';render()}
   catch(e){if(['auth','different'].includes(e.message))throw e;prefetchAt=retryAt=Date.now()+5000;failed='일부 정보를 읽지 못했습니다. 다시 조회합니다.';render()}
  }
 }catch(e){
  missed++;problem=e.message;disconnect()
 }finally{
  busy=false
  const gap=missed?Math.min(8000,missed*1200):run?340:live?.scr===1&&!live.act&&(scan<20||missingProfile()!=null||cloud.some(r=>!r.points))?220:480
  timer=setTimeout(poll,Math.max(60,gap-(performance.now()-start)))
 }
}
window.addEventListener('resize',render)
$('raw').parentElement.ontoggle=render

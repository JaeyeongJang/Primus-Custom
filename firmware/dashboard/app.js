'use strict'
/*session.js*/
/*latency.js*/
/*offline.js*/
const $=id=>document.getElementById(id)
// Keep the page stationary even when a mobile browser pans to a focused field.
// Reserve the original scrollbar space so the dashboard never shifts sideways.
let modalScroll=null
function lockPageScroll(){
 if(modalScroll)return
 const root=document.documentElement
 modalScroll={left:window.scrollX,top:Math.max(0,window.scrollY)}
 root.style.setProperty('--page-gutter',(window.innerWidth-document.body.offsetWidth)+'px')
 root.style.setProperty('--page-top',-modalScroll.top+'px')
 root.classList.add('modalOpen')
}
function showDialog(dialog){
 lockPageScroll()
 try{dialog.showModal();updateSiteButton()}finally{if(!dialog.open)restorePageScroll()}
}
function confirmDialog(message){
 lockPageScroll()
 try{return window.confirm(message)}finally{restorePageScroll()}
}
function restorePageScroll(){
 if(!modalScroll||document.querySelector('dialog[open]'))return
 const root=document.documentElement
 root.classList.remove('modalOpen')
 root.style.removeProperty('--page-gutter')
 root.style.removeProperty('--page-top')
 window.scrollTo(modalScroll)
 modalScroll=null
 updateSiteButton()
}
// Scroll indicators do not take extra room when they appear.
document.addEventListener('scroll',e=>{
 const el=e.target===document?document.documentElement:e.target
 if(!el.matches?.('html,.list,.scroll,.pourWindow,dialog,pre'))return
 el.classList.add('scrolling')
 clearTimeout(el._scrollEnd)
 el._scrollEnd=setTimeout(()=>el.classList.remove('scrolling'),700)
},true)
// The native close event is asynchronous. Unlock immediately when saving so
// the caller can scroll to the confirmation. Escape uses the event instead.
function closeDialog(dialog){
 dialog.close()
 restorePageScroll()
}
document.addEventListener('close',restorePageScroll,true)
// Reflected attributes trigger DOM work even when their value stays the same.
// Compare with the actual node so a local click or dialog is never ignored.
function setText(el,value){
 const str=String(value??'')
 const leaf=el.firstChild
 if(leaf?.nodeType===3&&!leaf.nextSibling){
  if(leaf.data!==str)leaf.data=str
 }else if(el.textContent!==str)el.textContent=str
}
const text=(id,v)=>setText($(id),v)
const setHidden=(el,value)=>{if(el.hidden!==!!value)el.hidden=!!value}
const setDisabled=(el,value)=>{if(el.disabled!==!!value)el.disabled=!!value}
const setAttr=(el,name,value)=>{if(el.getAttribute(name)!==String(value))el.setAttribute(name,value)}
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
const paths={
 play:'M6 4L20 12 6 20Z',
 flush:'M5 4h14M3 8h18M7 11l-2 4m12-4 2 4m-7-4c-1 2-3 4-3 6a3 3 0 0 0 6 0c0-2-2-4-3-6Z',
 hot:'M8 3c-2 2 2 3 0 5m4-5c-2 2 2 3 0 5m4-5c-2 2 2 3 0 5M5 11h14l-2 10H7zM6 15q3-2 6 0t6 0',
 cup:'M3 8h14v6a6 6 0 0 1-6 6H9a6 6 0 0 1-6-6zM17 9h2a3 3 0 0 1 0 6h-2M7 3v2m4-2v2m4-2v2',
 filter:'M3 4h18L14 15h-4zM5 8h13M8 16h8M12 19v2',
 heat:'M9 13V5a3 3 0 0 1 6 0v8a5 5 0 1 1-6 0ZM12 9v8m-1 0a1 1 0 1 0 2 0 1 1 0 1 0-2 0',
 steam:'M6 4c-5 6 5 8 0 15M12 4c-5 6 5 8 0 15M18 4c-5 6 5 8 0 15',
 group:'M4 4h11v5H4zM6 9v3h7V9m0 1h8M7 16v2m5-2v2',
 stop:'M6 5h12q1 0 1 1v12q0 1-1 1H6q-1 0-1-1V6q0-1 1-1Z',
 history:'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l4 2',
 tare:'M7 4h10m-5 0v3m-7 0h14l3 13H2zM9 15h6',
 plus:'M12 4v16M4 12h16',close:'m6 6 12 12M6 18 18 6',check:'m4 12 5 5L20 6',
 refresh:'M20 7a9 9 0 1 0 1 8m-1-12v6h-6',
 edit:'m4 15 12-12 5 5L9 20l-6 1zM13 6l5 5',
 copy:'M8 8h13v13H8zM4 16H3V3h13v1',send:'m3 10 18-7-7 18-3-8zM11 13 21 3',
 trash:'M3 6h18M6 6l1 15h10l1-15M9 6V3h6v3m-5 4v7m4-7v7',
 search:'M18 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 0 1 15 0Zm-2 6 5 5',
 next:'m9 5 7 7-7 7'
}
const icon=name=>'<svg class="ui-icon" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>'
const states=['보드 연결 대기','대기 중','예열 중','준비 완료','보일러 급수','배수 중','진단 중','종료 대기','보정 중','업데이트 중','서비스 모드']
const acts=['대기','추출','물 흘리기','온수','스팀','세척','물통 채우기']
const phases=['대기','프리인퓨전','불림','본 추출','추출 종료']
const screens=['기타','홈','추출 · 결과','브루잉']
const lcdName=l=>l.start_op==='smart'&&l.scr!==2?'스마트 추출':screens[l.scr]
const models=['미등록','BOOKOO','TIMEMORE DOT','Acaia','Felicita','HIROIA JIMMY','MAVO Lumicurve']
const scaleStages=['꺼짐','검색 중','연결 중','서비스 확인','인증 중','무게 대기','무게 수신 중']
const scaleErrors={0:'없음',3:'연결 실패',4:'통신 오류',5:'모델 확인',6:'단위 확인',7:'시간 초과',8:'저장 오류',10:'인증 실패',11:'g 모드 확인'}
const faultNames=['메인보드 연결','AC 전원','보일러 센서','그룹 센서','스팀 센서','보일러 가열','그룹 가열','스팀 가열','보일러 온도 미상승','그룹 온도 미상승','스팀 온도 미상승','물통 · 유량','급수 실패','과열','보일러 수위 · 과열','과압','유입량 보호']
const keys=['home','espresso','brew','history','device']
let tab='home',live=null,br=null,info=null,profiles=null,selected=null,preset=null,detail=null
let source='local',recIndex=0,cloud=[],archive=null,scan=0,invalid=0,stamp=0,rt=0,fw='',lastUptime=0
let run=null,result=null,history=[],notice='',failed='',busy=false,missed=0,deferredReads=0
let lastBrew=0,awaitingTare=false
let due={brew:0,prof:0,info:0,detail:0,slot:0}
// The LCD has one HTTP worker and two TLS client slots. Never race a
// background read against a command or include time in our queue in RTT.
// Motion bypasses this queue. While a WSS feed is open, one optional
// HTTP read can be outstanding without holding the next sample hostage.
let activeLive,sideTask,urgent=false
function prioritizeMotion(){
 urgent=true
 if(activeRead?.optional)activeRead.abort()
}
let wire=Promise.resolve(),leaving=false,installStarted=false,activeRead
const exchange=operation=>{
 const request=wire.then(()=>{
  if(leaving)throw Error('페이지를 닫아 요청을 중단했습니다.')
  return operation()
 })
 wire=request.catch(()=>{})
 return request
}
const storage='primus08.shots',curvePreferences=storage+'.curves'
const scaleName=()=>info?.registered||info?.scale_kind||models[info?.model||0]
const scaleStatus=()=>live?.zero_wait?'영점 조정 중':num(live?.sw)?'연결됨':info?.scale_link===2?'무게 대기':scaleStages[info?.scale_stage]||'미연결'
function scaleBattery(){
 if(!connected)return '<span class="scaleBattery unknown">-</span>'
 const n=info?.battery,linked=info?.scale_link===2
 if(!linked||!Number.isInteger(n)||n<0||n>100)
  return '<span class="scaleBattery unknown">'+(!info?'확인 중':linked?'미수신':'미연결')+'</span>'
 return '<span class="scaleBattery'+(n<=20?' low':'')+'"><i aria-hidden="true"><i style="width:'+n+'%"></i></i>'+n+'%</span>'
}
const batteryRow=()=>'<div class="row batteryRow"><span>배터리 잔량</span>'+scaleBattery()+'</div>'
const brewName=(i,b=br)=>i===3?(b?.tn||'임시 프리셋'):'프리셋 '+(i+1)
const pList=()=>profiles?[...profiles.list,...(profiles.tn?[{i:profiles.cur,n:profiles.tn,temp:true}]:[])]:[]
const unit=k=>k?'mL/s':'bar'
// Each shot has pressure/flow samples and a separate, slower temperature series.
function begin(mode,l,b){
 if($('wideTraces').open)closeDialog($('wideTraces'))
 run={mode,firmware:fw||null,steamBoot:l.wand?.boot,time:Date.now(),name:mode==='brew'?brewName(b.cur,b):l.paddle_mode?'패들 추출':l.prof||'에스프레소',
  temp:mode==='brew'?b.ps[b.cur].t:l.bt,points:[],temps:[],shot:l.shot,partial:mode==='brew'&&b.el>1,plan:mode==='brew'?b.ps[b.cur]:null}
 result=null;showTab('home')
 if($('autoFocusShot').checked&&(mode==='brew'?b.st===1:l.act===1))setShotFocus(true)
 else $('monitor').scrollIntoView({block:'start'})
}
// If a suspended tab wakes on the final poll, fetch the rest of the
// controller ring before committing. Never combine different sessions.
async function finishDrive(r,l){
 captureDrive(r,l.drive)
 for(let i=0;i<25&&r.driveNext<r.driveTotal;i++){
  if(urgent||motionPending)return false
  const before=r.driveNext
  try{
   const tail=await get('/live?from='+l.hist_n+driveQuery(r))
   captureDrive(r,tail.drive,true)
  }catch{break}
  if(r.driveNext===before)break
 }
 if(r.driveNext<r.driveTotal)r.drivePartial=true
 return true
}
// Complete the existing browser record on an ordinary live poll. No
// secondary timer, polling request, or extra shot when the scale settles.
function updateRunoff(l,sample,received){
 if(result?.outcome?.status!=='pending')return
 // /live reports ACT_STEAM (4) when the shot stops but the wand stays on.
 if(l.shot!==result.completedShot||(l.act&&l.act!==4)||l.zero_wait||l.drive?.id!==result.driveId)
  result.outcome.status='interrupted'
 else{
  recordPoll(result,l,sample,received)
  if(!captureFinish(result,l.drive)||result.outcome.status==='pending')return
 }
 saveHistory()
 const box=$('record')
 if(box._record===result)box._record=null
}
function finish(reason,partial=false){
 if(!run)return
 if(run.driveNext<run.driveTotal)run.drivePartial=true
 run.end=reason||'추출 종료';run.partial=run.partial||partial
 if(run.points.length){
  result=run
  if(run.steamBoot&&run.driveId&&!run.partial)run.steamUsed=steamForShot(run).some(showSteamCurve)?'yes':'no'
  predictTail(run)
  rememberShot(run)
  saveHistory()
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
  const point=[(a.from+j)/10,a.p[j]/100,a.f[j]/100,a.w[j]/100,flow?null:a.sp[j]/100,flow?a.sp[j]/100:null]
  const sample=a.smart?.[j]
  if(Array.isArray(sample)&&sample.length===3&&sample.every(Number.isInteger)){
   const [pump,cap,stage]=sample
   if(pump>=0&&pump<=100&&cap>=10&&cap<=90&&stage>=1&&stage<=4){
    run.smart=true
    run.name='스마트 추출'
    point.push(null,pump,cap/10,['','before_drop','after_drop','pressure_limit','low_flow_hold'][stage])
   }
  }
  const sensors=a.sensors?.[j]
  if(Array.isArray(sensors)&&sensors.length===4&&sensors.every(Number.isInteger)&&
     sensors.slice(0,3).every(v=>v>=0&&v<=255)&&sensors[3]>=-32768&&sensors[3]<=32767){
   const [hw,gp,st,g]=sensors
   run.sensorHz=10
   run.temps.push([point[0],hw||null,gp||null,st||null])
   point[6]=g===-32768?null:g/10
  }
  run.points.push(point)
 }
 return true
}
// Use existing /info samples only. Their timestamp and /live uptime
// share the machine clock. Never log a device address, name or PIN.
const lastPoll=new WeakMap()
function recordPoll(r,l,sample,received){
 if(!sample)return
 captureLink(r,sample)
 const prev=lastPoll.get(r)
 lastPoll.set(r,{received,uptime:l.uptime_ms})
 const gap=prev?Math.round(received-prev.received):null
 const elapsed=Number.isInteger(l.uptime_ms)&&Number.isInteger(l.drive?.origin_ms)?
  (l.uptime_ms-l.drive.origin_ms)>>>0:null
 const signalAge=Number.isInteger(info?.signal_ms)&&Number.isInteger(l.uptime_ms)?
  (l.uptime_ms-info.signal_ms)>>>0:null
 if(elapsed!=null&&signalAge!=null&&signalAge<=10000){
  const samples=r.linkSamples??=[],ms=elapsed-signalAge
  if(samples.length<120&&samples.at(-1)?.ms!==ms)
   samples.push({ms,wifi_dbm:info.wifi_dbm<0?info.wifi_dbm:null,scale_stage:info.scale_stage,
    scale_error:info.scale_error,scale_age_ms:info.age_ms??null,scale_frames:info.frames??null,
    scale_links:info.links??null,tare_pending:info.tare_pending??null})
 }
 if(!missed&&!sample.retried&&sample.ms<1000&&gap<1000)return
 const events=r.pollDelays??=[]
 if(events.length>=60)return
 events.push({at_s:r.mode==='brew'?br?.el:Math.max(0,l.hist_n-1)/10,
  elapsed_ms:elapsed,gap_ms:gap,machine_gap_ms:Number.isInteger(prev?.uptime)&&Number.isInteger(l.uptime_ms)?
   (l.uptime_ms-prev.uptime)>>>0:null,response_ms:sample.ms,lcd_wait_ms:sample.wait,work_ms:sample.work,
  transport:sample.transport,retry:sample.retried,failed_polls:missed,hidden:document.hidden})
}
async function consume(l,b,sample,received){
 // The native controller can report ACT_BREW and temporary samples while
 // waiting for the scale. Its 10 Hz buffer and clock restart at pump start.
 if(l.zero_wait){
  if(run)finish('이전 추출',true)
  if(!awaitingTare){
   awaitingTare=true
   if($('wideTraces').open)closeDialog($('wideTraces'))
   showTab('home')
  }
  return
 }
 const brewing=b?.st===1
 const espresso=l.act===1&&l.scr!==3&&!brewing
 if(awaitingTare){
  // Cancel, timeout or dropped scale before the pump started. Ignore
  // transient points even if the LCD keeps showing the stopped shot.
  if(!brewing&&!espresso&&l.scr===2&&!l.brew_s&&!l.preinf_s)return
  awaitingTare=false
 }
 if(run?.mode==='brew'){
  if(brewing&&b.el+0.5<(run.points.at(-1)?.[0]||0))finish('새 브루잉',true)
  else if(!brewing){
   if(b&&b.st>=2&&run.points.length){
    const p=run.points.at(-1)
    if(b.el>p[0])run.points.push([b.el,l.pressure,l.flow,b.got,null,null,b.sw])
    else p[3]=b.got
   }
   if(!await finishDrive(run,l))return
   finish(b?.end||'브루잉 종료',!b||b.st<2)
  }
 }
 if(run?.mode==='espresso'&&(brewing||l.scr===3||l.hist_n<run.points.length||(espresso&&l.shot!==run.shot)))finish('이전 추출',true)
 if(brewing){
  if(!run)begin('brew',l,b)
  recordPoll(run,l,sample,received)
  captureContext(run,l)
  captureDrive(run,l.drive)
  const last=run.points.at(-1)
  if(last&&b.el-last[0]>2)run.partial=true
  if(!last||b.el>last[0]){
   run.points.push([b.el,l.pressure,l.flow,b.got,null,b.pour?l.setpoint:null,b.sw])
   captureTemperature(run,l,b.el)
  }
  return
 }
 if(!run&&espresso)begin('espresso',l)
 if(!run&&l.scr===2&&l.hist_n>0&&result?.completedShot!==l.shot){
  if(await resumeShot(l))return
  begin('espresso',l)
 }
 if(run?.mode!=='espresso')return
 recordPoll(run,l,sample,received)
 // Naoken increments the shot counter at stop. Keep its last 10 Hz samples.
 captureContext(run,l)
 captureDrive(run,l.drive)
 append(l.pts)
 // Yield catch-up to the next live sample when a command needs readback.
 for(let n=0;n<5&&!urgent&&!motionPending&&run.points.length<l.hist_n;n++){
  const part=await get('/shot?from='+run.points.length)
  if(part.shot!==l.shot||!part.n||!append(part))break
 }
 captureEspresso(run,l,espresso)
 if(!espresso&&run.points.length>=l.hist_n){
  if(!await finishDrive(run,l))return
  run.completedShot=l.shot
  finish(l.stop_reason)
  due.prof=0
 }
}
// MS_PREHEAT ends when both boiler and group are ready. preheat_pct
// includes steam, which the espresso readiness gate does not wait for.
function lcdCountdown(seconds){
 return !Number.isInteger(seconds)||!seconds?'':seconds<0?'계산 중':clock(seconds)+' 남음'
}
const preheatETA=(()=>{
 let samples=[],target,estimate=''
 return l=>{
  // Existing cached clients and older firmware may have no LCD estimate.
  if(Array.isArray(l?.eta)){
   samples=[];estimate=''
   return lcdCountdown(l.eta[0])
  }
  const valid=l?.state===2&&l.heat&&l.link_ok&&!l.mo&&!l.err&&!l.act&&!l.zero_wait&&
   [l.hb,l.t_hw,l.t_gp,l.uptime_ms].every(num)&&l.hb>0&&l.t_hw>0&&l.t_gp>0
  if(!valid){samples=[];return estimate=''}
  const t=l.uptime_ms/1000,last=samples.at(-1)
  if(!last||target!==l.hb||t<last[0]||t-last[0]>6){
   target=l.hb;samples=[];estimate='예상 시간 계산 중'
  }else if(t-last[0]<1)return estimate
  samples.push([t,l.t_hw,l.t_gp])
  while(t-samples[0][0]>45)samples.shift()
  const dt=t-samples[0][0]
  if(dt<8)return estimate
  const remaining=(index,goal)=>{
   const gap=goal-samples.at(-1)[index]
   if(gap<=0)return 0
   const rise=samples.at(-1)[index]-samples[0][index]
   return rise>=.3?gap*dt/rise:Infinity
  }
  const seconds=Math.max(remaining(1,Math.min(99,target+6)),remaining(2,target))
  if(seconds>3600)return estimate='예상 시간 계산 중'
  const rounded=Math.max(5,Math.ceil(seconds/5)*5)
  return estimate='약 '+(rounded>=60?Math.floor(rounded/60)+'분 ':'')+(rounded%60?rounded%60+'초 ':'')+'남음'
 }
})()
// Keep the metric labels, icons and units mounted across live samples.
// The node before <em> is always the formatted value, including a missing reading.
function updateMetrics(id,values){
 const box=$(id)
 if(!box.firstElementChild){
  box.innerHTML=values.map(([title,,,,symbol])=>
   '<div class="metric"><small>'+(symbol?icon(symbol):'')+esc(title)+'</small><strong>—</strong>'+
   (symbol?'<small></small>':'')+'</div>').join('')
 }
 values.forEach(([title,value,unit,digits,symbol,note],i)=>{
  const item=box.children[i],number=item.children[1]
  // Titles and units come only from the fixed dashboard vocabulary.
  if(symbol)setText(item.lastElementChild,note)
  else setText(item.firstElementChild,title)
  const v=connected?fmt(value,'',digits):symbol?'--':'-'
  if(number.firstChild.data!==v)number.firstChild.data=v
  if(num(value)||!connected){
   const suffix=number.lastElementChild||number.appendChild(document.createElement('em'))
   setText(suffix,unit)
  }else number.lastElementChild?.remove()
 })
}
function home(){
 const offline=!connected,l=connected?live:{}
 const steamTime=dose?.kind!=='purge'&&Number.isInteger(l.steam_elapsed_s)&&l.steam_elapsed_s>=0?clock(l.steam_elapsed_s):''
 const power=l.mo?'머신 꺼짐':l.zero_wait?'자동 영점 조정 중':run?(run.mode==='brew'?'브루잉 중':'에스프레소 추출 중'):l.act?acts[l.act]:states[l.state]
 text('state',offline?(problem?'오프라인':'연결 확인 중'):power||l.state_name)
 text('lcd','LCD · '+(offline?'-':lcdName(l)))
 text('reason',offline?'가열 - · 스팀 -':l.nw||'가열 '+on(l.heat)+' · 스팀 '+on(l.steam))
 updateMetrics('temps',[['보일러','hw','heat'],['그룹헤드','gp','group'],['스팀','st','steam']].map(([k,v,i])=>
  [k,l['t_'+v],'°C',1,i,offline?'목표 --°C':i==='steam'&&steamTime?'사용 중 '+steamTime:i==='steam'&&l.eta?.[1]?'예열 '+lcdCountdown(l.eta[1]):l['tgt_'+v]?'목표 '+fmt(l['tgt_'+v],'°C',0):'목표 꺼짐']))
 html('scale',head('블루투스 저울',offline?'-':scaleStatus())+'<div class="scaleValue"><p class="big" id="grams">—<em>g</em></p><div>'+esc(offline?'-':scaleName())+
  '<small>'+(offline?'-':l.so?'시간 기준':l.scale?'저울 연동':num(l.sw)?'무게 수신 중':'대기')+'</small></div></div>'+batteryRow())
 const grams=$('grams').firstChild,reading=offline?'-':fmt(l.sw)
 if(grams.data!==reading)grams.data=reading
 html('selection',head('선택한 프로필',offline?'-':l.pm?'유량 패들':'압력 패들')+rows([['에스프레소',offline?'-':l.prof],['목표 온도',offline?'-- °C':fmt(l.bt,' °C',0)],['브루잉',offline?'-':br?brewName(br.cur)+' · '+br.ps[br.cur].t+' °C':'—'],['가열 / 스팀',offline?'-':on(l.heat)+' / '+on(l.steam)]]))
 const current=offline||l.zero_wait?null:run||result
 const analysis=current&&!run?analysisPanel(current):''
 // The scale's gross cup weight is not extracted coffee.
 const p=l.zero_wait?[0,0,0,0]:current?.points.at(-1)
 text('title',l.zero_wait?'추출 준비':!current?'실시간 모니터':run?'실시간 추출':'최근 추출 결과')
 text('phase',offline?'연결 대기':l.zero_wait?'영점 조정 중':run?(run.mode==='brew'?(br.pour?'주입 중':'주입 대기'):phases[l.phase]||'추출 중'):result?'종료':'대기')
 text('caption',offline?'목표 온도 -- °C':l.zero_wait?'컵을 그대로 두세요. 영점 확인 후 추출이 시작됩니다.':current?[analysis?'온도 설정 '+fmt(current.temp,' °C',0):current.name,analysis?'':fmt(current.temp,' °C',0),analysis?'':current.end,current.outcome?.status==='pending'?'최종 무게 측정 중 · 컵을 그대로 두세요':null,current.partial?'일부 구간만 수신':null].filter(Boolean).join(' · '):
  l.start_op==='brew'?brewName(l.brief?.cur??br?.cur??0):[l.start_op==='smart'?'스마트 추출':l.prof,fmt(l.bt,' °C',0)].filter(Boolean).join(' · '))
 const b=connected&&run?.mode==='brew'
 const duration=current?.outcome?.stop_ms/1000||p?.[0]||0
 setHidden($('metrics'),!!(analysis&&current.outcome))
 if(!$('metrics').hidden)updateMetrics('metrics',[
  ['경과 시간',duration,'s',1],['압력',p?p[1]:l.pressure,'bar',2],['유량',p?p[2]:l.flow,'mL/s',2],
  [current?.mode==='brew'?'누적 주입량':num(stableWeight(current?.outcome))?'최종 무게':current?.outcome?'정지 시 무게':'추출량',
   current?.outcome?shotWeight(current):p?p[3]:l.weight,'g',1]])
 html('liveAnalysis',analysis)
 showTraces($('liveTraces'),current)
 liveReview(current,p)
 const wandView=$('liveSteam'),latest=connected&&steamLog.find(showSteamCurve)
 const sameShot=latest&&current?.steamBoot===latest.boot&&latest.driveIds.includes(current.driveId)
 const recent=latest?.points&&latest.boot===l.wand?.boot&&((l.uptime_ms-latest.start_ms)>>>0)-latest.points.at(-1)[0]<30000
 // A cooling wand from the previous shot can still send samples after the next
 // extraction begins. Only show a standalone panel if it belongs to this run.
 const newer=!latest||!current||latest?.boot!==current.steamBoot||(Number.isInteger(current.origin_ms)?
  ((latest.start_ms-current.origin_ms)|0)>0:latest.time>current.time)
 const solo=latest&&!run&&!l.zero_wait&&!latest.driveIds.length&&newer&&(steamOpen(latest)||recent)
 const legacy=sameShot&&!Number.isInteger(current.origin_ms)
 const anchor=solo?$('title').parentElement:$('monitorFoot')
 if(wandView.nextElementSibling!==anchor)anchor.before(wandView)
 drawSteam(wandView,legacy||solo?latest:null)
 html('monitorFoot',(steamTime?'<span>스팀 '+steamTime+'</span>':'')+
  '<span id="sampleCount"></span><span id="grossWeight"></span><span class="footBattery">저울 배터리 '+scaleBattery()+'</span>')
 text('sampleCount',offline?'측정점 -':b?(br.i+1)+'차 · 남은 양 '+fmt(br.left?.[br.i],' g'):current?current.points.length+'개 측정점':'추출 대기 중')
 text('grossWeight','현재 저울 '+(offline?'- g':fmt(l.sw,' g')))
}
function originTag(machine){
 return machine?'<span class="origin machine">머신</span>':'<span class="origin local">브라우저</span>'
}
function button(action,i,title,desc,active,indicator=''){
 const tag=action==='record'?originTag(source==='machine'):''
 return '<button data-'+action+'="'+esc(i)+'" class="'+(active?'active':'')+'" aria-pressed="'+active+'"><span><b>'+tag+esc(title)+'</b><small>'+esc(desc)+'</small>'+indicator+'</span>'+icon('next')+'</button>'
}
function listView(id,markup,scope,selected,query=''){
 const el=$(id)
 const changed=el._scope!==scope||el._query!==query
 if(!changed&&el._view===markup)return
 const top=el.scrollTop
 el._positions??=new Map()
 if(changed&&el._scope&&!el._query)el._positions.set(el._scope,{top,id:el._selected})
 const restore=!query&&el._positions.get(scope)
 const moved=selected!==el._selected
 const focus=el.contains(document.activeElement)?document.activeElement.outerHTML:null
 html(id,markup)
 el._scope=scope;el._query=query;el._selected=selected
 if(focus)Array.from(el.children).find(row=>row.outerHTML===focus)?.focus({preventScroll:true})
 if(changed&&restore&&restore.id===selected)el.scrollTop=restore.top
 else if(!changed&&!moved)el.scrollTop=top
 else{
  const active=el.querySelector('.active')
  if(changed)el.scrollTop=0
  if(!active)return
  // Scroll the list only. Never pan the document on a machine update.
  const list=el.getBoundingClientRect(),row=active.getBoundingClientRect()
  if(row.top<list.top||row.bottom>list.bottom)
   el.scrollTop+=row.top-list.top-Math.floor((el.clientHeight-row.height)/2/(row.height+8))*(row.height+8)
 }
}
function shortDate(time){
 const d=new Date(time)
 if(!num(d.getTime()))return '시간 미상'
 const year=d.getFullYear()===new Date().getFullYear()?'':d.getFullYear()+'.'
 return year+pad(d.getMonth()+1)+'.'+pad(d.getDate())+' '+pad(d.getHours())+':'+pad(d.getMinutes())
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
// A poll can change the live telemetry without changing any row of a
// paged archive. Compare just the displayed fields, including a late
// settled weight. Never keep the records' sample arrays alive here.
function recordList(view,machine){
 const list=view.map(v=>v.r)
 const state=view.map(({i,r})=>i+':'+ondo.status(r)+(isPinned(r)?'*':'')).join(',')
 const el=$('records'),prev=el._rows
 const year=machine?0:new Date().getFullYear()
 if(el._status===state&&el._scope===source&&el._selected===recIndex&&el._year===year&&
    prev?.length===list.length&&list.every((r,i)=>{
     const p=prev[i]
     return p.name===r.name&&(machine?
      p.seq===r.seq&&p.duration===r.duration&&p.final===r.final&&
      p.hasOutcome===!!r.outcome&&p.stable===stableWeight(r.outcome):
      p.time===r.time&&p.mode===r.mode)
    }))return
 const rows=list.map(r=>machine?
  {name:r.name,seq:r.seq,duration:r.duration,final:r.final,hasOutcome:!!r.outcome,stable:stableWeight(r.outcome)}:
  {name:r.name,time:r.time,mode:r.mode})
 const markup=rows.map((r,j)=>{
  const weight=r.hasOutcome?(num(r.stable)?fmt(r.stable,' g'):'안정값 없음'):r.final?fmt(r.final,' g'):'무게 없음'
  const label=machine?'#'+r.seq+' · '+fmt(r.duration,' s')+' · '+weight:
   shortDate(r.time)+' · '+(r.mode==='brew'?'브루잉':'에스프레소')
  const i=view[j].i
  return button('record',i,(isPinned(list[j])?'★ ':'')+r.name,label,recIndex===i,syncBadge(list[j]))
 }).join('')
 listView('records',markup,source,recIndex)
 el._status=state;el._rows=rows;el._year=year
}
function historyTab(){
 steamHistory()
 document.querySelectorAll('[data-source]').forEach(e=>{
  const active=e.dataset.source===source
  e.classList.toggle('active',active);setAttr(e,'aria-pressed',String(active))
 })
 const machine=source==='machine',list=machine?cloud:history
 const loading=machine&&connected&&scan<20,waiting=machine&&connected&&(run||live?.act||live?.scr!==1)
 text('recordCount',list.length+(machine?olderSlots.length:0))
 setHidden($('moreRecords'),!machine||!olderSlots.length)
 text('histMsg',machine?(waiting?'머신이 유휴 상태이고 LCD가 홈일 때 조회할 수 있습니다.':loading?'머신 저장 슬롯 확인 중 · '+scan+'/20':'머신 저장 '+cloud.length+'건 · '+(connected?'최근 순':'오프라인 저장본')+(invalid?' · 읽기 오류 '+invalid+'건':'')):'이 브라우저에서 수신한 최근 20건 · 시간은 접속 기기 기준입니다.')
 const view=visibleShots(list,machine)
 if(!view.some(v=>v.i===recIndex)){recIndex=view[0]?.i??0;selectRecord()}
 recordList(view,machine)
 const r=!view.length?null:recIndex<0?pins.get(pinModes[-recIndex-1]):machine?archive:history[recIndex]
 if(!$('clearFilters').hidden)text('recordCount',view.length)
 if($('wideTraces').open&&$('record')._record!==r)closeDialog($('wideTraces'))
 if(!r)$('record')._record=null
 if(!view.length&&!$('clearFilters').hidden)return html('record',empty('일치하는 기록이 없어요.','다른 조건을 선택하거나 필터를 초기화하세요.','history'))
 if(!r)return html('record',loading||cloud.length&&machine?connected?'기록을 읽는 중입니다.':'이 기록은 아직 다운로드가 끝나지 않았습니다.':empty('아직 추출 기록이 없어요.','연결한 상태에서 추출하면 그래프가 여기에 저장됩니다.','history'))
 const box=$('record')
 if(!graphReady(r,box))return
 const massSource=machine&&archiveWeight(r).source
 if(box._record===r&&box._view===box._recordView&&box._massSource===massSource){
  updateSendButton(r)
  showShotSteam(r)
  return showTraces($('savedTraces'),r)
 }
 const p=r.points.at(-1),incomplete=machine&&r.points.length<r.n
 const measured=r.outcome?stableWeight(r.outcome):machine?r.final||null:p?.[3]
 const extra=[]
 if(machine){
  if(!r.outcome)extra.push(['목표 무게',r.target?fmt(r.target,' g'):'—'])
  if(!isSmart(r))extra.push(['첫 방울',r.drop_ms?fmt(r.drop_ms/1000,' s',2):'—'])
  if(r.r1||r.r2)extra.push(['초기 / 이후 유속',[r.r1,r.r2].map(v=>v?fmt(v/1000,' g/s',2):'—').join(' / ')])
 }else{
  if(r.connection)extra.push(['제어 기록 미수신 / 복구',r.connection.missing+' / '+r.connection.recovered+'개'])
  extra.push(['온도 설정',fmt(r.temp,' °C',0)])
  if(!isSmart(r))extra.push(['종료',r.end])
 }
 html('record',recordHeader(r)+
  '<p class="sub">'+(machine?'':new Date(r.time).toLocaleString('ko-KR')+' · ')+(incomplete?'불러오는 중 · ':'')+r.points.length+'개 측정점'+(r.partial?' · 일부 구간만 수신':'')+(r.drivePartial?' · 진단 기록 일부 누락':r.drive?.length?' · 제어 기록 '+r.drive.length+'개':'')+'</p>'+
  (incomplete?'':analysisPanel(r))+'<div id="savedTraces" class="traces"></div><div id="shotSteam" hidden></div>'+
  rows([['시간',fmt(r.outcome?.stop_ms/1000||(machine?r.duration:p?.[0]),' s',r.outcome?2:1)],['최종 무게',fmt(measured,' g')],...finishRows(r),...extra])+
  (incomplete?'':reportHTML(r))+recordActions(r,incomplete))
 if($('pinShot'))$('pinShot').onclick=()=>togglePin(r)
 updateSendButton(r)
 for(const id of ['renameRecord','deleteRecord']){
  const btn=$(id)
  if(btn)btn.onclick=()=>manageRecord(r,id==='deleteRecord')
 }
 if($('ondoSend'))$('ondoSend').onclick=()=>ondo.send(r)
 if($('weightFile'))$('weightFile').onchange=e=>restoreWeight(r,e.target)
 box._record=r;box._recordView=box._view;box._massSource=massSource;showShotSteam(r)
 showTraces($('savedTraces'),r)
}
function smartTargets(x){
 const goals=x.sm_goals??3
 return [goals&1?fmt(x.sm_s,' s'):'',goals&2?fmt(x.sm_g,' g'):''].filter(Boolean).join(' / ')||'직접 정지'
}
const updates=[]
let previousUpdate=0,ageTimer
function markUpdate(){
 const now=performance.now()
 if(previousUpdate&&!document.hidden){
  updates.push(Math.round(now-previousUpdate))
  if(updates.length>20)updates.shift()
 }
 previousUpdate=now
}
function resetUpdates(){
 previousUpdate=0;updates.length=0
 clearTimeout(ageTimer)
}
function showAge(){
 clearTimeout(ageTimer)
 if(!connected||document.hidden||tab!=='device'||!$('deviceCards').firstElementChild?.open||!$('lastLiveAge'))return
 const age=Math.max(0,Date.now()-stamp)
 text('lastLiveAge',age<1000?'방금':fmt(age/1000,'초 전'))
 ageTimer=setTimeout(showAge,500)
}
function device(){
 const x=connected&&info||{},l=connected?live:{}
 // Keep the disclosure and its focus intact while telemetry updates.
 const grid=$('deviceCards')
 let index=0
 function card(k,a){
  let panel=grid.children[index++]
  if(!panel){
   panel=document.createElement('details')
   panel.innerHTML='<summary>'+esc(k)+'</summary><div></div>'
   panel.lastElementChild.id='deviceSection'+index
   panel.ontoggle=()=>{if(panel.open&&tab==='device')device()}
   grid.append(panel)
  }
  if(!panel.open){if(!connected)html(panel.lastElementChild.id,'');return}
  html(panel.lastElementChild.id,a().map(v=>typeof v==='function'?v():row(v[0],connected?v[1]:'-')).join(''))
 }
 const schedule=(l.sc||'0').split(';')
 function timings(){return schedule.length===1?[['예약','없음']]:schedule.slice(1).map(s=>{
  const [d,h,m,t,f]=s.split(',').map(Number)
  const day=[...'월화수목금토일'].filter((v,j)=>d&(1<<j)).join('')
  return [day+' '+pad(h)+':'+pad(m),!(f&4)?'비활성':f&2?'가열 끄기':t+' °C · 스팀 '+on(f&1)]
 })}
 card('연결 상태',()=>{
  const timing=liveTiming.stats()
  return [
   ['펌웨어',x.local_version||fw],['웹 버전','__PL_VERSION__'],['로컬 주소',location.host],['실시간 통신',liveTiming.mode()||'—'],
   !connected?['최근 상태 수신','-']:()=>'<div class="row"><span>최근 상태 수신</span><b id="lastLiveAge">방금</b></div>',
   ...linkRows(),
   ['응답 시간 20회 중앙값 / 최대',timing.range],
   ['갱신 간격 20회 중앙값 / 최대',liveTiming.range(updates)],
   ['최대 지연 시 LCD 대기 / 처리',timing.peak],['Wi-Fi 신호',x.wifi_dbm<0?x.wifi_dbm+' dBm':'—'],['메인보드',l.link_ok?'정상':'끊김'],['접속 기기',x.viewers],['가동 시간',clock(l.uptime_ms/1000)],['응답 번호',l.seq],
   ['웹 권한',hasControl()?(l.ticket?'머신 제어 · 프로필 · 저울':'프로필과 저울'):'읽기 전용'],
   ['이 브라우저',l.client?(l.paused?'일시 중지':'허용됨')+' · '+l.client:l.pair?'승인 대기 · '+l.pair:'미등록'],
   ['오류 코드',l.err],['보드 오류 / 미확인', (x.mb_err??'—')+' / '+(x.err_unacked??'—')]]
 })
 showAge()
 card('블루투스 저울',()=>[['등록 이름',x.registered||'미등록'],['등록 모델',models[x.model]||'—'],['연결 종류',x.scale_kind||'—'],['상태',scaleStatus()],batteryRow,['실시간 무게',fmt(l.sw,' g')],['마지막 수신',fmt(x.age_ms,' ms 전',0)],['수신 횟수',x.frames],['영점 처리',l.zero_wait||x.tare_pending||x.taring?'진행 중':'대기'],['자동 영점',on(l.tare_start??x.tare_start)],['저울 오류',scaleErrors[x.scale_error]??x.scale_error]])
 card('추출 상태',()=>[['LCD',lcdName(l)],['동작',acts[l.act]],['추출 단계',phases[l.phase]],['프리인퓨전',fmt(l.preinf_s,' s')],['추출 시간',fmt(l.brew_s,' s')],['목표값',fmt(l.setpoint,' '+unit(l.sp_kind))],['통과 물량',fmt(l.shot_ml,' mL')],['추출량',fmt(l.weight,' g')],['종료 이유',l.stop_reason||'—'],['추출 가능',l.rdy?'가능':l.nw||'대기']])
 card('가열과 급수',()=>[['가열 / 스팀',on(l.heat)+' / '+on(l.steam)],['히터 기준',fmt(l.hb,' °C')],['예열',fmt(l.preheat_pct,'%',0)],['급수',fmt(l.fill_pct,'%',0)],['수위 값',l.level],['보일러 출력',fmt(x.duty_hw,' %')],['그룹 출력',fmt(x.duty_gp,' %')],['스팀 출력',fmt(x.duty_st,' %')],['추정 전류',fmt(x.amps,' A')],['펌프 출력값',x.pump_out]])
 card('설정',()=>[['패들 모드',l.pm?'유량':'압력'],['패들 위치',fmt(x.paddle*100,' %')],['최대 압력',fmt(l.mp,' bar')],['최대 유량',l.mf===10?'최대':fmt(l.mf,' mL/s')],['펌프 반응',['낮음','보통','높음'][x.pump_react]??x.pump_react],['스팀 세기',x.steam_power],['물 흘리기',fmt(x.flush_s,' s')],['온수',x.hot_water_ml===0?'수동':fmt(x.hot_water_ml,' mL',0)],['무게 정지',x.ws_predict?'예측 정지':'목표 도달'],['스마트 목표',smartTargets(x)]])
 card('사용량 · 세척',()=>[['추출 및 주입 횟수',l.shot],['스팀 횟수',x.stat_steams],['물 사용량',fmt(x.stat_water_ml,' mL')],['커피 세척',x.stat_cleans],['스팀 세척',x.stat_steam_cleans],['세척 이후 사용량',fmt(x.water_l,' L',2)],['세척 알림 기준',fmt(x.clean_alarm_l,' L',0)],['남은 세척 시간',fmt(x.clean_left_s,' s')],['압력 ADC 읽기 실패',l.adc_bad_total]])
 card('화면 · 예약',()=>[['밝기',fmt(x.brightness,' %',0)],['절전',['해제','시계','화면 꺼짐'][l.slp]],['자동 꺼짐',x.auto_off_min===0?'꺼짐':fmt(x.auto_off_min,'분',0)],['자동 꺼짐 대상',x.auto_off_heat?'가열':'머신'],['시각 동기화',schedule[0]==='1'?'완료':'대기'],...timings()])
 card('센서 · 메모리',()=>[['무게 기록 저장',x.mass_retry?x.mass_retry+'건 재시도 중':x.mass_pending?x.mass_pending+'건 대기':x.mass_pending===0?'대기 없음':'—'],['압력 ADC',x.p_adc],['압력 ADC 평균',x.p_adc_avg],['패들 ADC',x.pad_adc],['내부 RAM 여유',fmt(x.heap/1024,' KiB')],['최소 여유',fmt(x.heapMin/1024,' KiB')],['PSRAM 여유',fmt(x.psram/1048576,' MiB',2)],['가열 허용',on(x.allow_heat)],['급수 계통 허용',on(x.allow_hydraulics)]])
 if(!connected)text('raw','-')
 else if($('raw').parentElement.open)text('raw',JSON.stringify({live:l,info,brew:br,profiles,detail},null,2))
}
// Explain the existing reload lock on the ready banner only. Recheck it
// on transitions and again before navigation, including between live polls.
function updateSiteButton(activity){
 const button=$('applySite')
 if(button.hidden)return
 const {active,shot,steam,aux}=activity||machineActivity()
 const brewing=run?.mode==='brew'||live?.scr===3
 const reason=shot||run?(brewing?'브루잉':'추출')+(steam?'·스팀':'')+' 종료 후':
  steam?'스팀 종료 후':aux?motionNames[aux]+' 종료 후':active||guards.size?'머신 동작 종료 후':
  motionPending?'머신 응답 확인 후':sending?'저장·전송 완료 후':
  result?.outcome?.status==='pending'?'최종 무게 확인 후':
  document.querySelector('dialog[open]')?'창을 닫은 후':''
 setDisabled(button,!!reason)
 if(button._ready)text('siteMessage',button._ready+(reason?' · '+reason+' 적용 가능':''))
}
function render(){
 syncView()
 const problem=[connected&&!live.link_ok?'메인보드 통신 끊김':'',connected?lErrors(live.err):'',info?.mass_retry?'무게 기록 저장 재시도 중 · 전원을 유지하세요':'',notice,connected?failed:''].filter(Boolean).join(' · ')
 setHidden($('warning'),!problem||!connected&&['home','device'].includes(tab));text('warning',problem)
 text('footer',connected?fw+' · '+rt+' ms':'Primus Local')
 ;({home,espresso:()=>profileTab(false),brew:()=>profileTab(true),history:historyTab,device})[tab]()
 refreshControls()
}
function lErrors(err){return err?'오류 '+err+' · '+faultNames.filter((v,j)=>err&(1<<j)).join(', '):''}
function showTab(k){
 if(k!=='home')setShotFocus(false)
 if(k!==tab)text('saved','')
 tab=k
 for(const name of keys)$(name).hidden=name!==tab
 $('monitor').hidden=tab!=='home'
 document.querySelectorAll('[data-tab]').forEach(e=>{e.classList.toggle('active',e.dataset.tab===k);e.setAttribute('aria-current',e.dataset.tab===k?'page':'false')})
 if(k==='espresso'&&!shelves.E.local){if(!profiles)due.prof=0;if(!detail)due.detail=0}
 if(k==='brew'&&!shelves.B.local&&(!br||Date.now()-lastBrew>3000))due.brew=0
 if(k==='device')due.info=0
 render();window.scrollTo(0,0)
}
document.addEventListener('click',e=>{
 const el=e.target.closest('button')
 if(!el)return
 if(el.closest('.traceContent'))return
 const d=el.dataset
 if(d.tab||d.open||el.hasAttribute('data-home'))return showTab(d.tab||d.open||'home')
 if(d.recipe){
  const k=family(tab==='brew')
  shelves[k].id=d.recipe;text('msg'+k,'');text('saved','')
 }
 if(el.id==='jump'){showTab('home');$('monitor').scrollIntoView()}
 if(d.profile!=null){selected=+d.profile;selectDetail();due.detail=0;text('msgE','');text('saved','')}
 if(d.preset!=null){preset=+d.preset;text('msgB','');text('saved','')}
 if(d.source){source=d.source;recIndex=0;selectRecord()}
 if(d.record!=null){recIndex=+d.record;selectRecord();due.slot=0}
 if(d.refresh==='history')resetArchive()
 if(d.refresh==='prof'){due.prof=due.detail=0}
 if(d.refresh==='brew'){due.brew=0}
 if(d.refresh==='info')due.info=0
 if(connected&&(d.refresh||d.profile!=null))wake()
 if(d.loadWeight!=null)return $('weightFile')?.click()
 if(d.fromShot!=null)return recipeFromRecord($('record')._record)
 if(d.save==='steam'){
  const r=el.closest('.wandPanel')?._source
  if(r&&!r.driveIds.length)saveJSON(steamExport([r]),'steam-'+r.time)
  return
 }
 if(d.save==='json'){
  const r=$('record')._record
  if(r)saveJSON(exportShot(r),r.time||r.seq)
  return
 }
 render()
 if((d.recipe||d.profile!=null||d.preset!=null||d.record!=null)&&matchMedia('(max-width:900px)').matches){
  $(d.record!=null?'record':'sheet'+family(tab==='brew')).scrollIntoView({block:'start'})
 }
})
function get(path,measure=false,optional=false){
 if(measure&&liveTiming.ready())return readJSON(path,true,false)
 return exchange(()=>readJSON(path,measure,optional))
}
async function readJSON(path,measure,optional){
 if(optional&&(motionPending||urgent||document.hidden))throw new DOMException('Preempted','AbortError')
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),3200)
 ctl.optional=optional
 if(measure)activeLive=ctl
 else activeRead=ctl
 try{
  const result=measure?await liveTiming.request(path,ctl.signal):null
  const r=result?result.response:await fetch(path,{signal:ctl.signal,credentials:'same-origin',redirect:'error',cache:'no-store'})
  if(ctl.signal.aborted)throw new DOMException('Aborted','AbortError')
  if(r.status===403)throw Error('auth')
  if(!r.ok)throw Error('HTTP '+r.status)
  return result?{data:result.data??JSON.parse(result.body),sample:result.sample}:await r.json()
 }finally{clearTimeout(timer);if(measure)activeLive=null;else activeRead=null}
}
// The generated query and field order share one schema. Older machines
// ignore the query and send the original object. Do not retain stale fields.
const infoFields='__PL_INFO_FIELDS__'.split(' ')
const infoPath='/info?pack=__PL_INFO_TAG__'
function decodeInfo(data){
 if(!('values' in data))return data
 const v=data.values
 if(!Array.isArray(v)||v.length!==infoFields.length||v.some(x=>x!==null&&!num(x)))throw Error('info format')
 delete data.values
 infoFields.forEach((name,i)=>data[name]=v[i])
 return data
}
async function side(key,optional=false){
 const read=path=>get(path,false,optional)
 const time=Date.now()
 if(key==='info'){
  const value=decodeInfo(await read(infoPath))
  if(value.slots&&(!equal(info?.slots,value.slots)||!equal(info?.slot_rev,value.slot_rev)))resetArchive()
  info=value
  if(!run&&!machineActivity().active)window.checkPrimusUpdate?.(info.local_version)
  if(info.settings_v1)await cacheItem('settings_v1',info.settings_v1)
  skipKnownSlots()
  due.info=Date.now()+(rt>=500?4000:tab==='device'?1600:2400)
 }
 if(key==='brew'){
  due.brew=time+(tab==='brew'?6000:12000)
  const b=await read('/brew')
  if(!b.ps?.[b.cur])throw Error('brew')
  if(preset==null||!b.ps[preset]||br?.cur!==b.cur)preset=b.cur
  br=b;lastBrew=Date.now()
  await cacheItem('brew',{ps:b.ps,cur:b.cur,st:0,tn:b.tn})
 }
 if(key==='prof'){
  due.prof=time+(tab==='espresso'?6500:15000)
  const p=await read('/prof')
  if(!Array.isArray(p.list))throw Error('prof')
  const follow=selected==null||selected===profiles?.cur
  profiles=p
  if(follow||!pList().some(v=>v.i===selected))selected=p.cur
  if(!pList().some(v=>v.i===selected))selected=p.list[0]?.i??null
  if(selected!==detail?.i){selectDetail();due.detail=0}
  await cacheItem('profiles',p)
 }
 if(key==='detail'||key==='background'){
  if(key==='detail')due.detail=time+9000
  const id=key==='detail'?selected:missingProfile(),d=await read('/prof?i='+id)
  if(d.i!==id||!Array.isArray(d.g)){due.prof=0;throw Error('profile')}
  await saveDetail(d)
 }
 if(key==='upload')await upload()
 if(key==='slot'){due.slot=time+100;await archiveStep()}
}
// Only a known preset can use the compact sample. An edited preset, a
// missing cache or an older LCD requires the ordinary full /brew response.
async function liveBrew(l){
 const b=l.brief,p=br?.ps?.[b?.cur]
 if(l.scr===3&&p&&b.rev&&p.rev===b.rev&&Array.isArray(b.left)&&b.left.length===p.g.length&&
  [b.st,b.i,b.el,b.got,...b.left].every(num)){
  const changed=br.cur!==b.cur
  if(changed||preset==null)preset=b.cur
  br={...br,...b,sw:l.sw,so:l.so,tc:l.t_gp}
  lastBrew=Date.now()
  due.brew=lastBrew+6000
  if(changed)await cacheItem('brew',{ps:br.ps,cur:b.cur,st:0,tn:br.tn})
 }else if(run?.mode==='brew'||l.scr===3&&(b||l.act||!br||Date.now()-lastBrew>=850)){
  await side('brew')
 }
}
function nextRead(){
 const t=Date.now()
 if(document.hidden||leaving||sending||motionPending||urgent||sideTask||t<cooldown)return
 if(controlCheck&&!controlCheck.done&&!controlCheck.uncertain)return
 if(live.zero_wait||dose)return
 // During a pour, steam or runoff, reserve the channel for control,
 // live cursors and periodic signal diagnostics. Resume the archive later.
 if(run||live.act||(live.ops&2)||result?.outcome?.status==='pending')
  return due.info<=t&&rt<500?'info':undefined
 if(tab==='espresso'&&!shelves.E.local&&selected!=null&&due.detail<=t&&!$('editor').open)return 'detail'
 if(tab==='espresso'&&due.prof<=t)return 'prof'
 if(tab==='brew'&&due.brew<=t)return 'brew'
 if(due.info<=t)return 'info'
 if(due.brew<=t)return 'brew'
 if(due.prof<=t)return 'prof'
 if(live.scr!==1||live.act||live.mo||live.err||!live.link_ok)return
 if($('editor').open||$('transfer').open)return
 if(!locked()&&t>=cooldown&&t>=retryAt&&nextJob())return 'upload'
 if(tab==='history'&&source==='machine'&&due.slot<=t&&(scan<20||cloud.some(x=>!x.points)))return 'slot'
 if(missingProfile()!=null&&t>=prefetchAt)return 'background'
 if(t>=rescanAt){resetArchive();rescanAt=t+120000;checked.clear()}
 if(due.slot<=t&&(scan<20||cloud.some(x=>!x.points)))return 'slot'
}
async function pollSide(key){
 try{await side(key,key!=='upload');failed='';render()}
 catch(e){
  if(e.name==='AbortError'){due[key]=0;return}
  if(['auth','different'].includes(e.message)){
   problem=e.message;activeLive?.abort();disconnect()
   return
  }
  prefetchAt=retryAt=Date.now()+5000
  failed='일부 정보를 읽지 못했습니다. 다시 조회합니다.';render()
 }
}
async function poll(){
 if(busy||leaving||(document.hidden&&!run))return
 // A short quiet interval lets the browser settle navigation after a
 // verified write. A long-running tare still receives live samples.
 if(!urgent&&!run&&!dose&&!(live?.ops&2)&&(sending||Date.now()<cooldown)&&Date.now()-stamp<700){
  clearTimeout(timer);timer=setTimeout(poll,200);return
 }
 busy=true;urgent=false;clearTimeout(timer)
 const start=performance.now()
 try{
  if(!connected)await session()
  if(leaving)return
  const from=run?.mode==='espresso'?run.points.length:live?.zero_wait?0:live?.hist_n||0
  // A fresh tab on any idle screen other than the result page must not
  // keep pulling the previous shot. A new controller ID restarts at zero.
  const idle=live&&live.scr!==2&&!live.act&&!live.drive?.running&&live.drive
  const cursor=run||(idle?{driveId:idle.id,driveNext:idle.total}:result)
  const tail=result?.outcome?.status==='pending'?'&tail='+result.driveId:''
  const seenDose=doseRevision,serial=++controlPoll
  const {data:l,sample}=await get('/live?from='+from+driveQuery(cursor)+tail+'&wi='+wandNext+'&wb='+wandBoot,true)
  if(!num(l.pressure)||!num(l.flow)||!Number.isInteger(l.scr)||!Number.isInteger(l.hist_n))throw Error('format')
  const received=performance.now()
  sample.reconnected=!linkSince&&!!dashboardLink.samples.length
  if(!linkSince)linkSince=Date.now()
  observeLink(dashboardLink,sample,sample.reconnected)
  rt=liveTiming.record(sample)
  // A delayed reply must not renew a stale permission or start ticket.
  // Use the earliest possible sampling time for motion controls.
  const sampled=Date.now()-rt
  const boot=live?.wand?.boot
  if(boot&&l.wand?.boot?l.wand.boot!==boot:l.uptime_ms<lastUptime){
   awaitingTare=false
   if(result?.outcome?.status==='pending'){result.outcome.status='interrupted';saveHistory()}
   finish('머신 재시작',true);result=null;connected=false
   await session()
  }
  captureSteam(l)
  updateRunoff(l,sample,received)
  lastUptime=l.uptime_ms
  if(!live||live.prof!==l.prof)due.prof=0
  if(live&&live.scr!==l.scr)due.brew=0
  if(l.zero_wait&&!live?.zero_wait){text('tareMsg','');text('autoTareMsg','')}
  if(live&&l.ctl!==live.ctl)due.info=0
  const changed=!live||l.act!==live.act||l.start_op!==live.start_op||l.plan!==live.plan||l.ops!==live.ops||l.ctl!==live.ctl||
   l.client!==live.client||l.pair!==live.pair||l.zero_wait!==live.zero_wait||
   l.heat!==live.heat||l.steam!==live.steam||l.brief?.st!==live.brief?.st
  live=l
  if(seenDose===doseRevision){setDose(l.aux,l.water_aux);checkController(serial,start)}
  text('eta',preheatETA(l))
  // A locally started shot can already have several pages of samples.
  // Show its controls before downloading that history or the preset.
  if(connected&&changed){stamp=sampled;machineControls()}
  await liveBrew(l)
  await consume(l,l.scr===3||run?.mode==='brew'?br:null,sample,received)
  checkpoint()
  stamp=sampled;missed=0;connected=true;problem='';markUpdate()
  render()
  // Leave room for the next sample after a slow response. Keep explicit
  // reads and pending writes available even on a consistently slow link.
  startInstall()
  const key=nextRead()
  if(key){
   if(rt>=500&&(key==='slot'||key==='background')&&deferredReads<3){
    deferredReads++
    return
   }
   deferredReads=0
   if(liveTiming.ready()&&key!=='upload'){
    sideTask=pollSide(key).finally(()=>{sideTask=null})
   }else await pollSide(key)
  }
 }catch(e){
  if(!leaving){
   missed++;dashboardLink.failed_polls++
   const stats=shotLinks.get(run)
   if(stats){stats.failed_polls++;recordCoverage(run)}
   problem=e.message;disconnect();startInstall()
  }
 }finally{
  busy=false
  if(connected&&!leaving&&!motionPending&&!sending&&!pairing)liveTiming.warm()
  const active=run||dose||live?.zero_wait||live?.act||(controlCheck&&!controlCheck.done)
  const loading=live?.scr===1&&(scan<20||missingProfile()!=null||cloud.some(r=>!r.points))
  const gap=missed?liveTiming.delay(missed):active?(rt<170?200:340):loading?220:480
  if(!leaving)timer=setTimeout(poll,urgent?10:Math.max(rt>=500?130:70,gap-(performance.now()-start)))
 }
}
window.addEventListener('resize',render)
$('raw').parentElement.ontoggle=render

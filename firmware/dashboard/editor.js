let csrf='',sending=false,cooldown=0,draft
let tarePending=false,tareUntil=0
const probeHelp=$('ack').textContent
const probes=document.querySelectorAll('[data-probe]')
const hasControl=()=>live?.ticket&&live.ctl!=null?!!live.ctl:!!info?.edit
function locked(tare=false){
 if(!csrf||!connected||!live||Date.now()-stamp>2600)return '연결과 로그인을 확인해 주세요.'
 if(!hasControl())return live.client?'LCD의 웹 연결에서 원격 조작을 켜세요.':'홈에서 조작을 요청한 뒤 LCD의 허용된 기기에서 승인하세요.'
 if(!info)return '머신 정보를 확인하고 있어요.'
 const page=live.scr===1||tare&&(live.scr===2||live.start_op==='smart'||live.start_op==='brew'&&live.brief&&live.brief.st!==1)
 if(!live.link_ok||!page||(live.act&&!(tare&&[2,3,4].includes(live.act)))||live.err||live.slp||live.mo||run)return '머신이 정상 대기 상태이고 LCD가 홈이어야 합니다.'
 return ''
}
function selectionLock(){
 return locked()||(![2,3].includes(live.state)?'예열 또는 준비 상태에서 사용할 수 있습니다.':'')
}
// Only heater changes require a timed hold. Never queue a start or retry a command.
const machineKeys=[...document.querySelectorAll('[data-motion],[data-stop]')]
const cancelMotion=new WeakMap()
const isExtractionStart=op=>op==='shot'||op==='smart'||op==='brew'
const lcdStart=()=>connected&&isExtractionStart(live?.start_op)?live.start_op:'shot'
const operationBits={shot:1,smart:4096,brew:8192,brewoff:2048,stop:2,steam:4,purge:8,soff:16,flush:32,hot:64,heat:128,sheat:256,hoff:512,shoff:1024}
const motionNames={shot:'추출',smart:'스마트 추출',brew:'브루잉',brewoff:'추출 정지',stop:'전체 정지',steam:'스팀',soff:'스팀 정지',purge:'짧은 스팀',flush:'물흘리기',hot:'온수',heat:'보일러 예열 켜기',sheat:'스팀 예열 켜기',hoff:'보일러 예열 끄기',shoff:'스팀 예열 끄기'}
let motionPending='',motionSequence=0,motionExpiry
const doseFields={purge:'purgeTime',flush:'flushTime',hot:'hotDose'}
// The steam valve and the water circuit each have their own stop ID.
// Keep the single-dose field for older firmware. During overlap aux is
// the purge and water_aux is the independently timed water operation.
let dose=null,purgeDose=null,waterDose=null,doseRevision=0,doseTimer
function doseFor(key){
 return key==='purge'?purgeDose:waterDose?.kind===key?waterDose:null
}
function setDose(value,other){
 clearTimeout(doseTimer)
 const previous=[purgeDose,waterDose]
 purgeDose=waterDose=null
 for(const v of [value,other]){
  if(!v||!Object.hasOwn(doseFields,v.kind)||!/^[0-9a-f]{8}$/.test(v.id)||
     ![v.ms,v.limit,v.ml,v.target].every(n=>Number.isFinite(n)&&n>=0))continue
  const sample=v===previous[0]||v===previous[1]?v:{...v,at:performance.now()}
  if(v.kind==='purge')purgeDose=sample
  else waterDose=sample
 }
 dose=purgeDose||waterDose
 for(const prev of previous){
  if(!prev||doseFor(prev.kind)?.id===prev.id)continue
  const button=$(doseFields[prev.kind]).parentElement
  cancelMotion.get(button)?.()
  button.style.removeProperty('--progress')
 }
 if(dose)paintDose()
}
// Interpolate only elapsed time, briefly, between machine samples. The meter,
// the end of dispensing and all cutoffs remain controller-owned.
function paintDose(){
 const values=[],now=performance.now()
 let ticking=false
 for(const item of [purgeDose,waterDose]){
  if(!item)continue
  const {kind,ms,limit,ml,target}=item,age=now-item.at
  const elapsed=ms+Math.min(age,500)
  const seconds=n=>(kind==='purge'||limit%1000?Math.floor(n/100)/10:Math.floor(n/1000))+'초'
  const value=kind==='hot'?(target?ml+'/'+target+' mL':ml+' mL · '+seconds(elapsed)):
   limit?seconds(Math.min(elapsed,limit))+'/'+seconds(limit):seconds(elapsed)
  const f=target?ml/target:limit?elapsed/limit:0
  const id=doseFields[kind]
  text(id,value)
  $(id).parentElement.style.setProperty('--progress',Math.min(1,f).toFixed(3))
  values.push(value+(kind==='hot'&&target?' · '+seconds(elapsed):''))
  if(age<500)ticking=true
 }
 if(!run&&connected&&Date.now()-stamp<2500)text('stopValues',values.join(' · '))
 if(!document.hidden&&ticking)doseTimer=setTimeout(paintDose,100)
}
// Status and permission are separate: a local button or paddle can run the
// machine while all remote operations are disabled. Never infer a command
// from a status change. Only user input calls operate().
function motionAccess(){
 return !!(connected&&csrf&&!leaving&&live?.ticket&&hasControl())
}
// The model is only a label to help identify the request on the LCD.
// Authorization is bound to a separate Secure, HttpOnly cookie.
function deviceModel(){
 const ua=navigator.userAgent
 if(/iPad/.test(ua)||/Macintosh/.test(ua)&&navigator.maxTouchPoints>1)return 1
 if(/iPhone|iPod/.test(ua))return 2
 if(/Android/.test(ua))return 3
 if(/Windows/.test(ua))return 4
 if(/Macintosh/.test(ua))return 5
 return /Linux/.test(ua)?6:7
}
let pairing=false,pairTimer
function mayRequest(){
 return connected&&!leaving&&csrf&&live?.client===0&&!live.pair&&!hasControl()&&Date.now()-stamp<2500
}
$('pairButton').onclick=async()=>{
 if(!mayRequest()||pairing)return
 pairing=true
 $('pairButton').disabled=true
 text('motionResult','')
 try{
  const a=await exchange(()=>writeOnce({pl:24,cmd:'pair',v:deviceModel()}))
  if(a.code!=='pending')throw Error('기기 승인 요청을 확인해 주세요.')
  // The freshly issued device cookie is only sent at upgrade time.
  liveTiming.close()
  // Display the code only once /live confirms receipt of the new cookie.
  pairTimer=setTimeout(()=>{
   pairing=false
   if(connected&&!live?.pair&&!live?.client)text('motionResult','승인 번호를 확인할 수 없습니다. 쿠키 설정을 확인해 주세요.')
   machineControls()
  },5000)
  wake()
 }catch(e){pairing=false;text('motionResult',e.message)}
 machineControls()
}
const channelWait={pump:0,wand:0}
const motionChannel=op=>['steam','purge','soff','endpurge'].includes(op)?'wand':
 ['shot','smart','brew','brewoff','hot','flush','endhot','endflush'].includes(op)?'pump':''
function motionAvailable(op){
 if(!motionAccess())return false
 if(stopUnverified()&&controlCheck.op==='stop'&&op!=='stop')return false
 if(op.startsWith('end')&&doseFor(op.slice(3)))return motionPending!=='stop'&&motionPending!==op
 if(op==='brewoff')return motionPending!=='stop'&&motionPending!==op&&!!(live.ops&operationBits.brewoff)
 if(op==='stop'||op==='soff')return motionPending!=='stop'&&(op==='stop'||motionPending!=='soff'&&!!(live.ops&16))
 if(!boardCurrent(live)||live.err||controlCheck&&!controlCheck.done)return false
 return !document.hidden&&tab==='home'&&Date.now()-stamp<2500&&!sending&&
  !motionPending&&Date.now()>=cooldown&&Date.now()>=(channelWait[motionChannel(op)]||0)&&
  !(isExtractionStart(op)&&(tarePending||op!==lcdStart()))&&!!(live.ops&operationBits[op])
}
function machineActivity(){
 const brew=live?.scr===3?(live.brief??br):null
 // During the gap between two pours ACT_BREW can be idle. The preset
 // clock still runs. The steam valve has a separate clock even during a shot.
 const brewing=brew?.st===1
 const shot=!!(live?.zero_wait||live?.act===1||brewing)
 const water=waterDose?.kind||(live?.act===2?'flush':live?.act===3?'hot':'')
 const aux=dose?.kind||water
 const steam=!!(aux==='purge'||live?.act===4||live?.ops&16||
  num(live?.steam_elapsed_s)&&live.steam_elapsed_s>=0)
 const active=!!(shot||steam||aux||live?.ops&2)
 const elapsed=brewing?brew.el:live?.hist_n>0?(live.hist_n-1)/10:live?.brew_s
 const label=live?.zero_wait?'영점 조정 중':brewing?'브루잉 중':'추출 중'
 const state=shot&&steam?'추출 · 스팀 중':shot?label:water&&steam?
  motionNames[water]+' · '+(purgeDose?'짧은 스팀':'스팀')+' 중':aux?motionNames[aux]+' 중':steam?'스팀 중':''
 return {active,shot,steam,water,aux,elapsed,label,state}
}
// The home controls stop each operation directly. Keep the dock available
// when those controls are hidden or a stop still needs verification.
const sideStopScreen=matchMedia('(min-width:700px)')
// Only stop commands can appear here. Keep the same controls and permission
// checks in the modal top layer, even when a saved graph is being viewed.
function stopDock(activity,access,fresh){
 const dock=$('stopDock'),wide=$('wideTraces')
 const parent=wide.open?wide:document.body
 if(dock.parentNode!==parent)parent.append(dock)
 const {steam,shot,state}=activity
 const active=activity.active||!!run
 const alert=!!$('stopAlert').textContent
 const controls=tab==='home'&&!wide.open&&(!document.body.classList.contains('shotFocus')||sideStopScreen.matches)
 const fallback=!controls||!access||fresh<=0||(!shot&&!steam&&!dose)||activity.water&&!waterDose
 const show=alert||fallback&&(stopUnverified()||active&&(access||!connected))
 setHidden(dock,!show)
 document.documentElement.classList.toggle('withStop',show)
 if(!show){
  if(!active)text('stopAlert','')
  return
 }
 const point=shot&&!live.zero_wait?run?.points.at(-1):null
 setHidden(dock.querySelector('[data-stop=soff]'),!steam||!shot)
 text('stopState',!access||fresh<=0||$('stopAlert').textContent?'머신에서 직접 정지':
  stopUnverified()?(motionPending?'정지 요청 중':'정지 확인 중'):
  state||'상태 확인 중')
 if(!dose||point||!access||fresh<=0)text('stopValues',!access||fresh<=0?'상태 미확인':point?fmt(point[0],' s')+(num(point[3])?' · '+fmt(point[3],' g'):''):
  steam&&live.steam_elapsed_s>=0?clock(live.steam_elapsed_s):'')
}
$('wideTraces').addEventListener('close',()=>machineControls())
function machineControls(){
 const enabled=motionAccess(),activity=machineActivity()
 updateSiteButton(activity)
 const {shot,steam,aux}=activity
 const fresh=2500-(Date.now()-stamp)
 const known=connected&&fresh>0
 controlStatus(activity,enabled,known)
 stopDock(activity,enabled,fresh)
 clearTimeout(motionExpiry)
 if(known)motionExpiry=setTimeout(machineControls,fresh+1)
 const fullSteam=steam&&aux!=='purge'
 if(pairing&&(live?.pair||live?.client)){clearTimeout(pairTimer);pairing=false}
 const request=mayRequest()
 setHidden($('pairButton'),!request)
 setDisabled($('pairButton'),!request||!!pairing)
 setHidden($('motionState'),!!request)
 setHidden($('pairNotice'),!known||!live?.pair)
 text('pairCode',known&&live?.pair?String(live.pair):'')
 text('shotTime',known&&shot&&!live.zero_wait?clock(activity.elapsed):'')
 text('steamTime',known&&fullSteam&&live.steam_elapsed_s>=0?clock(live.steam_elapsed_s):'')
 if(dose?.kind!=='purge')text('purgeTime',!connected?'-':num(live?.purge_ds)?(live.purge_ds/10).toFixed(1)+'초':'')
 if(!doseFor('flush'))text('flushTime',!connected?'-':aux==='flush'?'':num(info?.flush_s)?info.flush_s+'초':'')
 if(!doseFor('hot'))text('hotDose',!connected?'-':aux==='hot'?'':num(info?.hot_water_ml)?info.hot_water_ml?info.hot_water_ml+' mL':'수동':'')
 for(const [id,on] of [['heatHint',live?.heat],['steamHint',live?.steam]]){
  const b=$(id).closest('button'),known=connected&&fresh>0&&on!=null
  text(id,known?(on?'ON':'OFF'):'—')
  b.classList.toggle('heated',known&&!!on)
  setAttr(b,'aria-pressed',known?String(!!on):'mixed')
 }
 text('motionState',motionPending?(motionNames[motionPending]||'정지')+' 요청 중':!connected?'연결 대기':fresh<=0?'상태 확인 중':
  !boardCurrent(live)?'메인보드 확인 중':live.pair?'승인 대기':!enabled?(live.paused&&live.client?'조작 일시 중지':'읽기 전용'):
  activity.state?activity.state:
  !live.heat?'가열 꺼짐':live.state===2?'예열 중':live.ops&operationBits[lcdStart()]?motionNames[lcdStart()]+' 준비':live.ops&4?'스팀 준비':'대기')
 for(const b of machineKeys){
  const key=b.dataset.motion||b.dataset.stop
  const ending=!!doseFor(key)
  const stopShot=key==='shot'&&shot
  const op=stopShot?(live.ops&operationBits.brewoff?'brewoff':'stop'):
   ending?'end'+key:key==='soff'&&purgeDose?'endpurge':key==='steam'&&fullSteam?'soff':key==='heat'&&live?.heat?'hoff':
   key==='sheat'&&live?.steam?'shoff':key==='shot'?lcdStart():key
  const stopping=enabled&&(stopShot||ending||key==='steam'&&op==='soff'&&!!(live.ops&16))
  const running=stopping||known&&(key==='shot'?shot:key==='steam'?fullSteam:ending||aux===key)
  if(b.dataset.motion&&(key==='shot'||key==='steam'||key in doseFields)){
   const title=key==='shot'&&running?
    (stopping?(op==='stop'?'전체 정지':live.scr===3?'브루잉 정지':'추출 정지'):activity.label):
    motionNames[key==='shot'?lcdStart():key]+(stopping?' 정지':running?' 중':'')
   const label=b.querySelector('span')
   if(label.textContent!==title)label.textContent=title
   if(stopping!==b.classList.contains('stopping'))
    b.querySelector('path').setAttribute('d',paths[stopping?'stop':b.dataset.icon])
   b.classList.toggle('stopping',stopping)
   b.classList.toggle('doseActive',running&&ending)
  }
  b.classList.toggle('running',running)
  const disabled=running&&!stopping||!motionAvailable(op)||!!b.dataset.stop&&(b.hidden||$('stopDock').hidden)
  if(disabled||op!==b.dataset.op)cancelMotion.get(b)?.()
  if(b.dataset.op!==op)b.dataset.op=op
  setDisabled(b,disabled)
 }
}
// Never persist a guard. Background telemetry, reconnects and local
// controls cannot acquire one. The controller owns the 5 s deadline.
const guards=new Map()
let guardEpoch=0
async function guardMessage(g,end){
 const ctl=new AbortController(),limit=setTimeout(()=>ctl.abort(),1700)
 try{
  const response=await fetch('/ctl',{method:'POST',redirect:'error',keepalive:end,signal:ctl.signal,
   headers:{'Content-Type':'application/json','X-NK-CSRF':g.csrf},
   body:JSON.stringify({pl:27,cmd:end?'release':'keep',v:g.water,rev:g.id})})
  return response.ok&&(await response.json()).ok
 }catch{return false}finally{clearTimeout(limit)}
}
function clearGuard(water,release=false){
 const g=guards.get(water)
 if(!g)return
 guards.delete(water)
 clearTimeout(g.timer)
 if(release)guardMessage(g,true)
}
function releaseGuard(){
 guardEpoch++
 clearGuard(0,true);clearGuard(1,true)
}
function startGuard(op,id,epoch){
 if(!/^[0-9a-f]{8}$/.test(id))return
 const g={id,csrf,water:Number(op==='flush'||op==='hot')}
 if(epoch!==guardEpoch||document.hidden||leaving||!motionAccess())return void guardMessage(g,true)
 clearGuard(g.water)
 guards.set(g.water,g)
 async function maintain(){
  if(guards.get(g.water)!==g)return
  if(document.hidden||leaving||!motionAccess()||Date.now()-stamp>2500)return releaseGuard()
  const ok=await guardMessage(g,false)
  if(guards.get(g.water)!==g)return
  if(!ok)return clearGuard(g.water,true)
  g.timer=setTimeout(maintain,1400)
 }
 g.timer=setTimeout(maintain,1400)
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)releaseGuard()})
window.addEventListener('pagehide',releaseGuard)
window.addEventListener('offline',releaseGuard)
async function operate(op){
 if(!motionAvailable(op))return
 const ending=op.startsWith('end')
 const stop=isStopping(op),seq=++motionSequence
 const epoch=guardEpoch
 const rev=ending?doseFor(op.slice(3)).id:stop?'00000000':live.ticket
 motionPending=op
 prioritizeMotion()
 beginControlCheck(op)
 machineControls()
 text('motionResult','')
 try{
  const a=await writeOnce({pl:23,cmd:op,v:0,rev})
  if(a.code==='accepted'&&a.guard)startGuard(op,a.guard,epoch)
  if(a.code==='accepted'&&stop&&op!=='brewoff'){
   if(op==='stop'){guardEpoch++;clearGuard(0);clearGuard(1)}
   else clearGuard(Number(motionChannel(op)==='pump'))
  }
  if(seq===motionSequence){
   controlReceipt(a.code==='accepted',a.code,a.aux?.id,a.applied_ms)
   if(a.code==='accepted'&&(a.aux||ending||op==='stop'||op==='soff'&&dose?.kind==='purge')){
    doseRevision++
    if(op==='stop')setDose(null)
    else setDose(a.aux,motionChannel(op)==='pump'?purgeDose:waterDose)
    // Keep the same tap target reachable if the dock just covered it.
    if(a.aux&&dose)requestAnimationFrame(()=>{
     if(doseFor(op)?.id!==a.aux.id||tab!=='home'||modalScroll)return
     const rect=$(doseFields[op]).parentElement.getBoundingClientRect()
     const edge=$('stopDock').hidden?innerHeight:$('stopDock').getBoundingClientRect().top
     if(rect.top>0&&rect.top<innerHeight&&rect.bottom>edge)window.scrollBy(0,rect.bottom-edge+10)
    })
   }
   text('motionResult',a.code==='accepted'?'':'머신 상태를 확인하세요.')
  }
 }catch(e){
  if(seq===motionSequence)controlReceipt(false,e.code)
  if(seq===motionSequence&&ending&&e.code==='changed'){
   text('motionResult','이미 끝났거나 다른 동작으로 바뀌었습니다.')
   return
  }
  if(seq===motionSequence)text('motionResult',stop?manualStop:e.code==='busy'?'머신 상태가 바뀌었어요. LCD와 연결을 확인하세요.':e.message)
 }finally{
  if(seq===motionSequence){
   motionPending=''
   if(motionChannel(op))channelWait[motionChannel(op)]=Date.now()+750
   else cooldown=Date.now()+750
   machineControls();setTimeout(machineControls,770)
   urgent=true;clearTimeout(timer);timer=setTimeout(poll,10)
  }
 }
}
function bindPreheat(b){
 let pending=null
 function cancel(){
  if(!pending)return
  clearTimeout(pending.timer)
  pending=null
  b.classList.remove('holding')
 }
 function begin(){
  if(pending||!motionAvailable(b.dataset.op))return
  const op=b.dataset.op
  b.classList.add('holding')
  pending={timer:setTimeout(()=>{
   cancel()
   operate(op)
  },500)}
 }
 cancelMotion.set(b,cancel)
 b.onpointerdown=e=>{
  if(e.button!==0||!e.isPrimary){cancel();return}
  b.setPointerCapture(e.pointerId)
  begin()
 }
 b.onpointermove=e=>{
  if(pending&&!b.contains(document.elementFromPoint(e.clientX,e.clientY)))cancel()
 }
 b.onpointerup=b.onpointercancel=b.onlostpointercapture=b.onblur=cancel
 b.oncontextmenu=e=>e.preventDefault()
 b.onkeydown=e=>{
  if(e.key==='Enter'||e.key===' '){e.preventDefault();if(!e.repeat)begin()}
  if(e.key==='Escape')cancel()
 }
 b.onkeyup=e=>{if(e.key==='Enter'||e.key===' ')cancel()}
 window.addEventListener('blur',cancel)
 document.addEventListener('visibilitychange',cancel)
}
for(const b of machineKeys){
 if(b.classList.contains('preheat')){bindPreheat(b);continue}
 // Retain the initial action so a status change under the finger or a held
 // space key cannot convert a dose stop into a new start.
 let tap=null,space=null
 const cancel=()=>{tap=space=null}
 const intent=()=>({op:b.dataset.op,doseId:doseFor(b.dataset.op.slice(3))?.id,profile:live?.prof,plan:live?.plan,duration:live?.purge_ds})
 function commit(start){
  if(!start||start.op!==b.dataset.op)return
  if(start.op.startsWith('end')&&start.doseId!==doseFor(start.op.slice(3))?.id)return
  if(isExtractionStart(start.op)&&(start.profile!==live?.prof||start.plan!==live?.plan))return
  if(start.op==='purge'&&start.duration!==live?.purge_ds)return
  operate(start.op)
 }
 cancelMotion.set(b,cancel)
 b.onpointerdown=e=>{
  if(e.button!==0||!e.isPrimary||!motionAvailable(b.dataset.op)){cancel();return}
  tap={...intent(),x:e.clientX,y:e.clientY}
 }
 b.onpointermove=e=>{
  if(tap&&Math.hypot(e.clientX-tap.x,e.clientY-tap.y)>12)cancel()
 }
 b.onpointercancel=b.onblur=cancel
 b.oncontextmenu=e=>{cancel();e.preventDefault()}
 b.onkeydown=e=>{
  if(e.key==='Escape')cancel()
  if(e.key===' '){
   e.preventDefault()
   if(!e.repeat&&motionAvailable(b.dataset.op))space=intent()
  }else if(e.repeat)e.preventDefault()
 }
 b.onkeyup=e=>{
  if(e.key!==' ')return
  e.preventDefault()
  const start=space;cancel();commit(start)
 }
 b.onclick=e=>{
  const start=tap;cancel()
  if(e.detail)commit(start)
  else operate(b.dataset.op) // Enter and assistive technology.
 }
 window.addEventListener('blur',cancel)
 document.addEventListener('visibilitychange',cancel)
}
function refreshControls(){
 machineControls()
 const reason=locked(),blocked=!!reason||sending||Date.now()<cooldown,wait=selectionLock(),transferWait=transferLock()
 text('permission',reason||'머신 화면을 터치한 뒤에는 3초간 기다려 주세요.')
 const scaleWait=locked(true)||![2,3].includes(live.state)||!boardCurrent(live)||(!num(live.sw)||info.scale_link!==2||info.scale_off?'저울 연결과 무게 수신을 확인하세요.':
   info.tare_pending||info.taring?'영점 처리 중입니다.':'')
 const auto=connected&&(live?.tare_start??info?.tare_start)
 const available=live?.tare_start!=null
 setDisabled($('autoTare'),blocked||!!wait||!available||!!live?.zero_wait)
 setAttr($('autoTare'),'aria-checked',String(!!auto))
 $('autoHint').classList.toggle('active',connected&&!!live?.zero_wait)
 text('autoHint',!connected?'-':live?.zero_wait?'컵 무게가 안정되면 저울을 0 g으로 맞춥니다.':
  live?.paddle_mode&&run?'패들로 시작한 추출은 영점 대기 없이 진행합니다.':
  auto==null?'머신 설정 확인 중':!available?'머신의 저울 설정에서 변경하세요.':
  live?.so||info?.scale_off?'저울 사용이 꺼져 있습니다. 머신에서 저울을 켜 주세요.':
  !num(live?.sw)?'저울을 연결하고 컵을 올려 주세요.':
  auto&&details.get(profiles?.cur)?.sc===0?'선택한 에스프레소 프로필은 저울 사용이 꺼져 있습니다.':
  auto?'컵을 올리고 시작하세요. 버튼 추출과 브루잉 첫 주입 전에 영점을 맞춥니다.':'자동 영점이 꺼져 있습니다. 추출 전에 수동으로 맞춰 주세요.')
 setDisabled($('tare'),sending||tarePending||Date.now()<Math.max(cooldown,tareUntil)||!!scaleWait||!!live?.zero_wait)
 for(const k of ['E','B']){
  const b=k==='B',slot=b?preset:selected,cur=b?br?.cur:profiles?.cur,view=shelves[k]
  const valid=b?slot>=0&&slot<3&&br?.ps[slot]:profiles?.list.some(p=>p.i===slot)&&detail?.i===slot
  const queued=jobs[jobKey(b,slot)],canStore=dbAvailable()&&!sending
  setDisabled($('apply'+k),blocked||!!wait||!valid||cur===slot||!!queued)
  setDisabled($('new'+k),!canStore)
  setDisabled($('copy'+k),!canStore||!valid||(!b&&!detail?.s?.length))
  setDisabled($('edit'+k),sending||!valid||(!b&&!!detail.t))
  for(const id of ['change','remove','clone'])setDisabled($(id+k),!canStore)
  setDisabled($('send'+k),blocked||!!transferWait||!currentRecipe(b)||!(b?br:profiles))
  text('hint'+k,!dbAvailable()?'처음에는 머신에 로그인하고 브라우저 저장 공간을 허용하세요.':
   view.local?(!currentRecipe(b)?'':transferWait||'머신에 보내도 추출은 자동으로 시작되지 않습니다.'):
   !valid?'':queued?'미전송 수정본이 있습니다.':wait||(cur===slot?'현재 머신에 적용 중입니다.':'프로필을 적용해도 추출은 자동으로 시작되지 않습니다.'))
 }
 for(const b of probes)setDisabled(b,blocked)
 const library=draft?.library,local=draft&&!library&&queueMode(draft)
 setDisabled($('save'),library?sending||!dbAvailable():local?sending:blocked)
 text('save',library?'보관함에 저장':local?'이 기기에 저장 · 자동 동기화':'머신에 저장')
 text('hint',library?'이 브라우저에만 저장합니다. 머신에는 따로 전송할 수 있습니다.':
  local?'연결 및 원격 조작 허용 후 머신 홈에서 자동 저장됩니다.':reason||'머신에 저장합니다. 추출은 시작되지 않습니다.')
 setDisabled($('cancel'),sending)
 if(transfer){
  setDisabled($('cancelSend'),sending);setDisabled($('targetSlot'),sending)
  setDisabled($('sendNow'),blocked||!!transferWait||!transfer.target||!dbAvailable())
  text('sendHint',transferWait||'선택 후 머신에서 직접 추출을 시작하세요.')
 }
}
async function command(out,task){
 if(sending||locked()||Date.now()<cooldown)return
 sending=true;refreshControls();text(out,'머신 응답 대기 중…')
 try{await task()}catch(e){text(out,e.message||'연결을 확인하세요.')}
 finally{sending=false;cooldown=Date.now()+850;refreshControls();setTimeout(refreshControls,860)}
}
function post(data){return exchange(()=>writeOnce(data))}
async function writeOnce(data){
 if(!connected||!csrf||leaving)throw Error('머신 연결을 확인해 주세요.')
 const body=JSON.stringify({pl:9,...data})
 if(data.pl!==23&&data.pl!==24){
  const reason=locked(data.pl===12&&data.cmd==='tare')
  if(reason)throw Error(reason)
  if(data.cmd==='tare'&&(live.zero_wait||!boardCurrent(live)))throw Error('저울과 머신 상태를 확인하세요.')
 }
 if(body.length>4096)throw Error('단계 데이터가 너무 큽니다.')
 const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),4500)
 let a
 try{
  const r=await fetch('/ctl',{method:'POST',redirect:'error',signal:abort.signal,headers:{'Content-Type':'application/json','X-NK-CSRF':csrf},body})
  a=await r.json()
  if(!r.ok||!a.ok)throw Error('refused')
 }catch{
  if(a)throw Object.assign(Error(a.code==='busy'?'머신 홈에서 3초 이상 기다려 주세요.':(a.msg||'요청 거절')+' · '+(a.code||'')),{code:a.code})
  throw Error('응답 미확인 · 자동 재전송하지 않습니다. 머신에서 확인하세요.')
 }finally{clearTimeout(timer)}
 if(a.cmd!==data.cmd)throw Error('응답 불일치 · 머신에서 확인하세요.')
 return a
}
for(const b of probes)b.onclick=()=>command('ack',async()=>{
 const key=b.dataset.probe,v=100+crypto.getRandomValues(new Uint16Array(1))[0]%900
 const a=await post({cmd:'probe',key,v})
 if(a.v!==v||a.msg!==key||a.code!=='rx')throw Error('시험 번호 불일치')
 text('ack',b.textContent+' 신호 수신 확인 · WEB TEST '+v+' · 실제 작동 없음')
})
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const field=(label,id,v,min,max,step=1)=>'<label>'+label+'<input required type="number" inputmode="decimal" id="'+id+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+esc(v)+'"></label>'
const choice=(label,id,v,items)=>'<label>'+label+'<select id="'+id+'">'+items.map((t,i)=>'<option value="'+i+'" '+(i===v?'selected':'')+'>'+t+'</option>').join('')+'</select></label>'
const val=id=>Number($(id).value)
const stepLimit=()=>draft.b?13:120
function addPour(row){
 const list=$('steps'),n=list.children.length,id='r'+n+'_'
 if(n>=stepLimit())return
 const [x,t,r,c]=row||[40,n?Math.min(600,val('r'+(n-1)+'_1')+30):0,4,0]
 const contents=field('주입량 g',id+0,x,5,500,5)+field('시작 시각 s',id+1,t,0,n?600:0,5)+
  field('유량 mL/s',id+2,r,.5,10,.5)+field('램프업 s',id+3,c,0,600,.5)
 list.insertAdjacentHTML('beforeend','<fieldset><legend></legend><button type="button" class="dropStep">'+icon('trash')+'삭제</button><div class="inputs brewFields">'+contents+'</div></fieldset>')
 if(!n)$(id+1).readOnly=true
}
function labelPours(){
 const list=$('steps'),n=list.children.length
 $('add').disabled=n>=stepLimit()
 Array.from(list.children).forEach((row,j)=>{
  const label=j?j+'차 주입':'적심'
  row.querySelector('legend').textContent=label
  const remove=row.querySelector('.dropStep')
  remove.setAttribute('aria-label',label+' 삭제')
  remove.disabled=n===1
  const inputs=row.querySelectorAll('input,select')
  inputs.forEach((input,i)=>input.id='r'+j+'_'+i)
  if(!j){
   inputs[1].value=0;inputs[1].max=0;inputs[1].readOnly=true
  }
 })
 text('stepCount',n+' / '+stepLimit())
}
function showPours(d){
 d.g.forEach((g,j)=>addPour([g,d.s[j],d.f[j],d.ri[j]]))
 labelPours()
 $('add').onclick=()=>{
  addPour();labelPours()
  if(draft.record)reviewPours()
  $('steps').lastElementChild.scrollIntoView({block:'center'})
 }
 $('steps').onclick=e=>{
  const button=e.target.closest('.dropStep')
  if(!button||sending||$('steps').children.length<=1)return
  const row=button.closest('fieldset'),next=row.nextElementSibling||row.previousElementSibling
  row.remove();labelPours()
  if(draft.record)reviewPours()
  next.tabIndex=-1;next.focus({preventScroll:true})
 }
}
function stageOptions(){
 const k=draft.base.k
 text('limitLabel',draft.timeline.span+'초 · 최대 '+val('top')+' '+unit(k)+(val('useScale')?'':' · 저울 꺼짐'))
}
function changeStageMode(){
 if(draft.record)changeRecordKind(val('kind'))
 const k=val('kind'),hi=k?8:12
 draft.base={...draft.base,k,mhi:hi}
 const top=$('top')
 top.parentElement.firstChild.nodeValue='최대 '+unit(k)
 top.max=hi
 // Match mk_pmax_default on a pristine template. Never rewrite a saved
 // recipe or a target that the user has already adjusted.
 if(draft.fresh&&!draft.editedSteps){
  top.value=k?6:9
  draft.timeline.rows.forEach(({v},j)=>v[0]=Math.min(draft.base.s[j][0],val('top')))
 }
 if(Number(top.value)>hi)top.value=hi
 draft.timeline.bind()
 draft.timeline.draw()
 stageOptions()
}
function openEdit(b){
 const i=b?preset:selected,d=b?project(true,i,br.ps[i]):detail
 showEditor({b,i,base:d,previous:jobs[jobKey(b,i)],title:b?brewName(i):d.n})
}
function showEditor(data){
 $('editForm').style.height=''
 draft=data
 const {b,base:d,library,title,previous}=draft,p=d.pi
 text('editTitle',draft.record?'기록으로 프로필 만들기':library?(b?'브루잉':'에스프레소')+' 프로필 '+(draft.item?'수정':'추가'):title+' 수정')
 text('saved','')
 text('feedback',previous&&jobState(previous)==='review'?
  '이전 수정본의 목표는 '+previous.req.tg+' g입니다. 마지막 단계의 종료 조건을 확인해 주세요.':'')
 const editable=b||(!d.b&&d.s)
 const name=(library||(!b&&!d.b))?'<label'+(b?' class="wide"':'')+'>프로필 이름<input id="nm" required autocomplete="off" maxlength="'+(b?32:24)+'" placeholder="예) '+(b?'과테말라 핸드드립':'오늘의 에스프레소')+'" value="'+esc(library?title:d.n)+'"></label>':''
 let s=''
 if(b){
  s='<div class="inputs">'+name+field('목표 온도 °C','bt',d.t,70,98)+'</div>'+
   (draft.record?'<div id="recordCurve"></div><p class="sub" id="recordBasis">추출 당시 저장한 주입 계획입니다.</p>':'')+
   '<div class="stepsBar"><h3>주입 순서 <span class="sub" id="stepCount"></span></h3><small>최소 1개</small></div>'+
   '<p class="sub">적심은 0초에 시작합니다. 유량은 0.5~9 mL/s이고 10을 입력하면 최대 유량을 사용합니다.</p>'+
   '<div id="steps"></div><button type="button" id="add" class="soft">'+icon('plus')+'주입 추가</button>'
 }else{
  if(editable){
   s='<div class="profileMeta">'+name+(library?choice('제어 방식','kind',d.k,['압력','유량']):'')+'</div>'+
    timelineMarkup(d)+'<details id="stageOptions"><summary>추출 설정 <span id="limitLabel" class="sub"></span></summary><div class="inputs profileLimits">'+
    adjustField('추출 시간 s','profileTime',1,1,120,.5)+field('최대 '+unit(d.k),'top',d.m,d.mlo,d.mhi,.5)+choice('저울','useScale',d.sc,['사용 안 함','사용'])+
    field('최대 무게 g','wmax',d.w,10,100)+'</div></details>'
  }
  s+='<details '+(p[0]||!editable?'open':'')+'><summary>프리인퓨전 <span id="piLabel" class="sub"></span></summary><div class="inputs">'+
   choice('종료 기준','pi0',p[0],['꺼짐','시간','부피'])+choice('방식','pi1',p[1],['압력','유량'])+
   field('압력 bar','pi2',p[2],0,6,.1)+field('유량 mL/s','pi3',p[3],0,6,.1)+field('시간 s','pi4',p[4],0,30)+field('부피 mL','pi5',p[5],0,60)+field('대기 s','pi6',p[6],0,30)+'</div></details>'
  if(!editable)s+='<p class="sub">기본 프로필의 단계는 보관함에 복사한 뒤 수정할 수 있습니다.</p>'
 }
 $('fields').innerHTML=s
 if(b)showPours(d)
 else{
  $('pi0').onchange=()=>text('piLabel',['꺼짐','시간','부피'][val('pi0')])
  $('pi0').onchange()
  if(editable){
   draft.timeline=new StageTimeline()
   stageOptions()
   if($('kind'))$('kind').onchange=changeStageMode
  }
 }
 refreshControls();showDialog($('editor'));$('editor').scrollTop=0
 if(b&&draft.record)reviewPours()
 draft.timeline?.draw()
}
$('editE').onclick=()=>openEdit(false)
$('editB').onclick=()=>openEdit(true)
$('cancel').onclick=()=>closeDialog($('editor'))
$('editor').oncancel=e=>{if(sending)e.preventDefault()}
function encodedName(name){
 const bytes=new TextEncoder().encode(name)
 if(!bytes.length||bytes.length>32||[...name].length>24||/[\x00-\x1f\x7f]/.test(name))
  throw Error('이름은 한글 10자 또는 영문 24자 이내로 입력하세요. 혼합 시 최대 32바이트입니다.')
 return Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')
}
let errorId=0
function fieldMessage(input,commit){
 input.setCustomValidity('')
 if(!input.willValidate)return ''
 if(input.id==='nm'){
  const title=input.value.trim()
  if(!title)return commit?'프로필 이름을 입력하세요.':''
  if(!draft.b)try{encodedName(title)}catch(e){return e.message}
  if(draft.library&&recipeList(draft.b).some(r=>r.id!==draft.item?.id&&r.title===title))
   return '내 보관함에 같은 이름이 있습니다.'
 }
 if(draft.b&&/^r\d+_2$/.test(input.id)&&input.valueAsNumber===9.5)
  return '9.5 mL/s는 지원되지 않습니다. 9 또는 10(최대)을 선택하세요.'
 if(!commit&&!input.value)return ''
 if(!input.validity.valid){
  if(input.validity.badInput||input.validity.valueMissing)return '값을 입력하세요.'
  if(input.type==='number')return input.min+'~'+input.max+' 범위에서 '+input.step+' 단위로 입력하세요.'
  return input.validationMessage
 }
 return ''
}
function markField(input,message){
 input.setCustomValidity(message)
 let note=input.nextElementSibling
 if(!message){
  input.removeAttribute('aria-invalid')
  input.removeAttribute('aria-describedby')
  note?.remove()
  return
 }
 if(!note){
  note=document.createElement('small')
  note.className='fieldError';note.id='error'+(++errorId)
  input.after(note)
 }
 input.setAttribute('aria-invalid','true')
 input.setAttribute('aria-describedby',note.id)
 note.textContent=message
}
function revealField(input,message){
 const dlg=$('editor'),details=input.closest('details')
 if(details)details.open=true
 markField(input,message)
 text('feedback','표시한 항목을 확인하세요.')
 input.focus({preventScroll:true})
 centerField(dlg,input)
}
function centerField(dlg,input){
 // Move only the editor, keeping the field between its sticky controls.
 const top=dlg.querySelector('.dialogHeading').getBoundingClientRect().bottom
 const bottom=dlg.querySelector('.dialogFoot').getBoundingClientRect().top
 const box=input.parentElement.getBoundingClientRect()
 dlg.scrollTop+=box.top-top-Math.max(0,(bottom-top-box.height)/2)
}
window.addEventListener('resize',()=>{
 const field=document.activeElement
 if($('editor').open){
  draft?.timeline?.draw()
  if(draft?.b&&draft.record)reviewPours()
 }
 if($('editor').open&&field.matches('#fields [aria-invalid=true]'))centerField($('editor'),field)
})
function rejectField(id,message){
 if(draft.timeline&&!$(id)){
  const step=id.match(/^r(\d+)_/)
  if(step||id==='tg')draft.timeline.focusRow(step?+step[1]:draft.timeline.rows.length-1)
 }
 revealField($(id),message)
 throw Error('표시한 항목을 확인하세요.')
}
function clearFieldWarning(){
 if($('feedback').textContent==='표시한 항목을 확인하세요.'&&!$('fields').querySelector('[aria-invalid=true]'))text('feedback','')
}
$('fields').oninput=e=>{
 const field=e.target
 if(!field.matches('input,select')||e.isComposing)return
 markField(field,fieldMessage(field,false))
 if(draft.timeline){
  draft.timeline.update(field)
  if(field.closest('#stageOptions'))stageOptions()
 }else if(draft.b&&draft.record&&field.closest('#steps'))reviewPours()
 clearFieldWarning()
}
$('fields').oncompositionend=e=>markField(e.target,fieldMessage(e.target,false))
$('editForm').noValidate=true
function sameProfile(a,b){
 if(!a||!b)return false
 // A website update may add a revision to an already queued machine edit.
 const {rev:x,...left}=a,{rev:y,...right}=b
 return (!x||!y||x===y)&&equal(left,right)
}
function changes({b,i,base:d,library}){
 const req={cmd:b?'bset':'pset',v:i},expected={}
 if(d.rev)req.rev=d.rev
 const timeline=draft.timeline
 let rows=timeline?.values()||Array.from($('steps')?.children||[],row=>Array.from(row.querySelectorAll('input,select'),e=>Number(e.value)))
 // Preserve the exact step program of a legacy slot when merely renaming,
 // copying it or editing its pre-infusion. Never mutate the stored arrays.
 const legacy=timeline?.legacy&&timeline.kind===draft.base.k&&equal(rows,timeline.legacy)
 if(legacy)rows=draft.base.s.map(row=>row.slice())
 if($('steps')&&!rows.length)throw Error('한 단계 이상 입력하세요.')
 if(b){
  rows.forEach(([g,t,f,r],j)=>{
   if(j&&t<=rows[j-1][1])rejectField('r'+j+'_1',j+'차 주입 시작 시각은 앞 주입보다 늦어야 합니다.')
   if(f===9.5)rejectField('r'+j+'_2','9.5 mL/s는 지원되지 않습니다. 9 또는 10(최대)을 선택하세요.')
   if(r&&(r<2.5||r>g/f-(g/f>4?2.5:0)))rejectField('r'+j+'_3','램프업 시간을 확인하세요. 사용하지 않으면 0을 입력하세요.')
  })
  req.bt=val('bt');req.bp=rows.map(r=>r.join(',')).join(';')
  expected.t=req.bt;expected.n=rows.length;expected.ro=rows.map(([g,,f])=>g/f>4?2.5:0)
  ;['g','s','f','ri'].forEach((key,j)=>expected[key]=rows.map(r=>r[j]))
 }else{
  const p=d.pi.map((_,j)=>val('pi'+j))
  if(library||!equal(p,d.pi)){
   if(p[0]&&p[p[1]+2]<.5)rejectField('pi'+(p[1]+2),'0.5 이상 입력하세요.')
   if(p[0]&&!p[p[0]+3])rejectField('pi'+(p[0]+3),'프리인퓨전 종료 기준은 1 이상이어야 합니다.')
   p[2]=Math.max(.5,p[2]);p[3]=Math.max(.5,p[3]);p[4]||=1;p[5]||=1
   expected.pi=p;req.pi=p.join(',')
  }
  if(library||(!d.b&&$('nm').value.trim()!==d.n)){
   expected.n=$('nm').value.trim();req.nh=encodedName(expected.n)
  }
  if(rows.length){
   const m=val('top'),sc=val('useScale'),w=val('wmax')
   for(const row of rows)if(!row[3])row[4]=row[5]=0
   if(library||!equal(rows,d.s)||m!==d.m||sc!==d.sc||w!==d.w||(!legacy&&!d.linear)){
    rows.forEach(([x,t,r,c,,e],j)=>{
     if(x>m)rejectField('r'+j+'_0','추출 설정의 최댓값은 '+m+' '+unit(d.k)+'입니다.')
     if(t<1||(!legacy&&r<1)||r>t)rejectField('r'+j+'_1','막대 사이를 1초 이상 띄우세요.')
     if(c===1&&!sc)rejectField('useScale',(j+1)+'단계에서 무게로 종료하려면 저울을 사용하세요.')
     if(c===1&&(e<.5||e>w||!Number.isInteger(e*2)))rejectField(j===rows.length-1?'tg':'r'+j+'_5','0.5~'+w+' g 범위에서 0.5 g 단위로 입력하세요.')
    })
    if(!legacy)req.linear=expected.linear=1
    Object.assign(req,{m,sc,w,k:d.k,s:rows.map(r=>r.join(',')).join(';')})
    const last=rows[rows.length-1]
    Object.assign(expected,{m,sc,w,k:d.k,s:rows,tg:sc&&last[3]===1?last[5]:0})
   }
  }
 }
 const matches=data=>Object.keys(expected).every(k=>equal(expected[k],data?.[k]))
 if(!library&&matches(d))throw Error('변경된 값이 없습니다.')
 return {req,matches,expected}
}
$('editForm').onsubmit=e=>{
 e.preventDefault()
 if(sending||$('save').disabled)return
 draft.timeline?.commitTimes()
 for(const field of $('fields').querySelectorAll('input,select')){
  const error=fieldMessage(field,true)
  if(error)return revealField(field,error)
  if(field.hasAttribute('aria-invalid'))markField(field,'')
 }
 if(draft.timeline&&!draft.timeline.validate())return
 if(draft.library)return saveRecipe(draft)
 const {i,b,title,base}=draft
 if(queueMode(draft))return enqueue(draft)
 command('feedback',async()=>{
  const {req,matches}=changes(draft)
  if(!confirmDialog(title+'의 기존 설정을 머신에 덮어쓸까요? 추출은 시작되지 않습니다.'))return text('feedback','저장을 취소했습니다.')
  const read=async()=>b?(await get('/brew')).ps[i]:await get('/prof?i='+i)
  if(!sameProfile(await read(),base))throw Error('머신의 설정이 바뀌었습니다. 닫고 다시 읽어 주세요.')
  await post(req)
  due.prof=due.detail=due.brew=0
  let result
  try{result=await read()}catch{throw Error('저장 응답 수신 · 재조회 실패. 다시 읽어 확인하세요.')}
  if(!b&&result)await saveDetail(result)
  if(b&&result){br.ps[i]=result;await cacheItem('brew',{ps:br.ps,cur:br.cur,st:0,tn:br.tn})}
  render()
  closeDialog($('editor'))
  const message=matches(result)?'저장 후 머신에서 다시 읽어 확인했습니다.':'저장 응답과 요청값이 다릅니다. 머신의 보정값을 확인하세요.'
  text('saved',title+' · '+message);$('saved').scrollIntoView({block:'center'})
 })
}

// Acknowledgement, then a separate read. Never repeat a POST after an uncertain result.
$('autoTare').onclick=()=>command('autoTareMsg',async()=>{
 if(live?.tare_start==null||selectionLock()||live.zero_wait)return
 const value=live.tare_start?0:1
 const reply=await post({pl:12,cmd:'atare',v:value})
 const fresh=await get('/info')
 if(reply.code!=='saved'||reply.v!==value||Number(fresh.tare_start)!==value)
  throw Error('자동 영점 설정을 확인하지 못했습니다. 머신에서 확인하세요.')
 info=fresh
 // A live response received before the readback may still be on screen.
 live.tare_start=value
 text('autoTareMsg','머신에서 자동 영점 '+on(value)+' 확인')
 render()
})
$('tare').onclick=async()=>{
 if(tarePending||$('tare').disabled||locked(true)||live.zero_wait||!boardCurrent(live))return
 tarePending=true;refreshControls();text('tareMsg','머신 응답 대기 중…')
 try{await manualTare()}catch(e){text('tareMsg',e.message||'연결을 확인하세요.')}
 finally{tarePending=false;refreshControls()}
}
async function manualTare(){
 const before=await get('/info')
 if(before.scale_link!==2||!num(before.frames)||before.age_ms>500||before.tare_pending||before.taring)
  throw Error('저울에서 새 무게를 받을 때까지 기다려 주세요.')
 const reply=await post({pl:12,cmd:'tare',v:0})
 if(reply.code!=='sent'||reply.v!==0)throw Error('영점 요청 응답을 확인할 수 없습니다.')
 tareUntil=Date.now()+3000
 setTimeout(refreshControls,3010)
 text('tareMsg','요청 접수 · 저울의 새 측정값을 기다리고 있습니다.')
 due.info=0
 for(let i=0;i<6;i++){
  await new Promise(resolve=>setTimeout(resolve,450))
  let s
  try{s=await get('/info')}catch{break}
  if(s.scale_link!==2||s.links!==before.links)break
  if(s.tare_ms && s.tare_ms!==before.tare_ms && s.frames!==before.frames &&
    s.age_ms<=500 && num(s.tare_g) && Math.abs(s.tare_g)<=0.1){
   text('tareMsg','영점 조절 후 '+fmt(s.tare_g,' g')+' 수신 확인')
   return
  }
 }
 throw Error('요청 접수 · 0 g 수신 미확인. 저울 표시를 확인해 주세요.')
}
function applySelection(b){
 const out=b?'msgB':'msgE',i=b?preset:selected
 const item=b?br?.ps[i]:detail
 if(!item||(!b&&item.i!==i))return
 const name=b?brewName(i):item.n
 command(out,async()=>{
  if(!confirmDialog('머신에 “'+name+'”을 적용할까요? 추출은 시작되지 않습니다.'))return text(out,'선택을 취소했습니다.')
  const before=await get(b?'/brew':'/prof?i='+i)
  if(!equal(item,b?before.ps[i]:before)||i!==(b?preset:selected))
   throw Error('선택이나 설정이 바뀌었습니다. 다시 읽어 주세요.')
  const reply=await post({pl:12,cmd:b?'preset':'pick',v:i,rev:item.rev})
  due.prof=due.brew=due.detail=0
  if(reply.v!==i||reply.code!=='selected')throw Error('선택 응답이 다릅니다. 머신에서 확인하세요.')
  let after
  try{after=await get(b?'/brew':'/prof')}catch{throw Error('요청 접수 · 머신 선택을 다시 읽지 못했습니다.')}
  if(after.cur!==i||(!b&&!after.list.some(p=>p.i===i&&p.n===name)))
   throw Error('요청과 머신 선택이 다릅니다. 머신에서 확인하세요.')
  if(b)br=after
  else profiles=after
  render()
  text(out,name+' · 머신 선택 확인')
 })
}
$('applyE').onclick=()=>applySelection(false)
$('applyB').onclick=()=>applySelection(true)

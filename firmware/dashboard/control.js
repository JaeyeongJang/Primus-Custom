// A POST receipt confirms dispatch only. A separate, newer controller
// snapshot is required for confirmation. The observer never sends a command.
let controlPoll=0,controlCheck=null,controlTimer
const isStopping=op=>op==='stop'||op==='soff'||op==='brewoff'||op.startsWith('end')
const checkName=op=>op.startsWith('end')?motionNames[op.slice(3)]+' 정지':motionNames[op]
const stopUnverified=()=>controlCheck?.stop&&!controlCheck.done
const manualStop='정지 미확인 · 즉시 머신에서 직접 정지하세요.'
// Carry only the kind of outstanding warning within this tab. No request
// body, ticket or machine identifier is stored. Restoring never calls /ctl.
const stopNoticeKey=storage+'.stop-notice'
const stopNotices=['stop','soff','endpurge','endflush','endhot','brewoff']
try{
 const op=stopNotices[Number(sessionStorage.getItem(stopNoticeKey))-1]
 if(op)controlCheck={op,stop:true,name:checkName(op),restored:true,after:0,uncertain:true,
  receipt:'이전 화면에서 요청',state:'다시 확인 중'}
}catch{}
window.addEventListener('pagehide',()=>{
 try{
  if(stopUnverified())sessionStorage.setItem(stopNoticeKey,String(stopNotices.indexOf(controlCheck.op)+1))
  else sessionStorage.removeItem(stopNoticeKey)
 }catch{}
})
function beginControlCheck(op){
 clearTimeout(controlTimer)
 const c=controlCheck={op,stop:isStopping(op),name:checkName(op),start:performance.now(),
  boot:live.wand?.boot,uptime:live.uptime_ms,id:doseFor(op.slice(3))?.id,after:Infinity,receipt:'요청 중',state:'요청 중'}
 controlTimer=setTimeout(()=>{
  if(c!==controlCheck||c.done)return
  c.uncertain=true
  machineControls()
 },2500)
}
function controlReceipt(accepted,code,id,applied){
 const c=controlCheck
 c.receipt=accepted?'접수됨':code?'거절됨':'응답 미확인'
 c.ack=accepted
 if(accepted&&Number.isInteger(applied))c.applied=applied
 c.id=id||c.id
 // Ignore a GET already queued/in flight when the POST finished.
 c.after=controlPoll
 c.state=accepted?'접수 · 확인 중':'상태 미확인'
 if(!accepted){
  c.uncertain=true
  if(!c.stop&&code){c.done=true;c.state='요청 거절'}
 }
}
// Before 0.24 only LCD uptime is available. Newer machines also report
// the timestamp of the most recent main-board frame processed by the LCD.
function boardCurrent(l){
 return l?.link_ok&&(l.board_ms===undefined||Number.isInteger(l.board_ms)&&
  Number.isInteger(l.uptime_ms)&&((l.uptime_ms-l.board_ms)>>>0)<500)
}
const laterTick=(now,then)=>Number.isInteger(now)&&((now-then)|0)>0
function checkController(serial,started){
 const c=controlCheck
 if(!c||c.done||serial<=c.after||!boardCurrent(live)||!Number.isInteger(live.act)||
    !Number.isInteger(live.ops)||performance.now()-started>=2500)return
 if(c.restored&&!num(c.uptime)){
  // The old page's command clock is gone. Take a fresh baseline, then
  // require a later main-board sample on this page before clearing.
  c.boot=live.wand?.boot;c.uptime=live.uptime_ms
  return
 }
 const reboot=c.boot!=null&&live.wand?.boot!==c.boot
 if(c.boot!=null&&!live.wand?.boot)return
 if(!reboot){
  if(num(c.uptime)&&!laterTick(live.uptime_ms,c.uptime))return
  if((num(c.applied)||num(live.board_ms))&&!laterTick(live.board_ms,c.applied??c.uptime))return
 }
 const a=machineActivity(),op=c.op
 const steamEnd=op==='soff'||op==='endpurge'
 const pumpIdle=live.pump_cmd===0||live.pump_cmd===undefined&&!num(c.applied)
 const stopped=op==='stop'?!a.active&&!live.act&&!live.drive?.running&&pumpIdle:
  op==='brewoff'?!a.shot&&!live.drive?.running&&pumpIdle:
  steamEnd?!a.steam:!waterDose&&live.act!==2&&live.act!==3&&pumpIdle
 const heat={heat:['heat',1],hoff:['heat',0],sheat:['steam',1],shoff:['steam',0]}[op]
 const startedDose=!!doseFor(op)&&doseFor(op).id===c.id
 const seen=c.stop?stopped:heat?Number(live[heat[0]])===heat[1]:
  isExtractionStart(op)?a.shot&&!live.zero_wait&&(op==='brew'?live.scr===3&&live.brief?.st===1:
   live.scr!==3&&(op!=='smart'||live.start_op==='smart')):op==='steam'?a.steam&&a.aux!=='purge':startedDose
 if(c.stop&&!seen){
  c.uncertain=true
  return
 }
 if(!c.stop&&!seen&&!reboot){
  if(isExtractionStart(op)&&live.zero_wait){c.state='영점 조정 중';return}
  // A very short dose can finish between polls. Do not claim its start.
  if(op in doseFields&&c.ack&&!doseFor(op))c.state='접수 · 현재 종료'
  else if(performance.now()-c.start<2500)return
  else c.state='작동 미확인'
 }else if(reboot)c.state='재시작 · '+(c.stop?'정지 상태':'동작 확인 필요')
 else c.state=c.restored?'현재 정지 상태':c.stop?'정지 확인':heat?'변경 확인':'시작 확인'
 c.done=true
 c.uncertain=!seen
 c.confirmed=seen&&!reboot
 if(!c.restored)c.elapsed=Math.round(performance.now()-c.start)
 clearTimeout(controlTimer)
 if(c.stop){
  text('stopAlert','');text('motionResult','')
  try{sessionStorage.removeItem(stopNoticeKey)}catch{}
 }
}
function controlStatus(a,access,known){
 const c=controlCheck,l=live
 const fresh=known&&boardCurrent(l)
 const warning=c&&!c.done&&(!fresh||!access||c.uncertain)
 const alert=warning&&c.stop
 text('stopAlert',alert?manualStop:'')
 const permission=!known?'확인 중':access?'허용됨':l.pair?'승인 대기':l.paused&&l.client?'일시 중지':'읽기 전용'
 const status=!known?'연결 확인 중':!fresh?'메인보드 연결 끊김':l.err?'머신 오류':
  a.state||l.mo&&'전원 꺼짐'||l.slp&&'화면 대기'||l.state===2&&'예열 중'||l.ops&1&&'추출 준비'||acts[l.act]||'대기'
 const name=c?.op==='stop'?'전체':c?.stop?c.name.slice(0,-3):c?.name
 const check=warning?'상태 미확인':c?.state
 const summary=$('controlSummary')
 text('controlSummary',alert?'정지 미확인':!known||!fresh?status:
  c?.done&&a.active&&c.op==='stop'?status:c?(c.done?'최근 ':'')+name+' · '+check:access?'조작 허용':permission)
 summary.classList.toggle('unverified',!!(warning||!fresh||c?.uncertain))
 if(!$('controlDetails').open)return
 const ready=(bit,active)=>!fresh?'확인 중':active?'작동 중':!access?'조작 제한':l.ops&bit?'준비됨':'대기'
 const data=[['이 기기',permission],['머신 상태',status],
  [motionNames[lcdStart()],ready(operationBits[lcdStart()],a.shot)],['스팀 분사',ready(4,a.steam)],
  ['물흘리기',ready(32,a.water==='flush')],['온수',ready(64,a.water==='hot')],
  ['보일러 예열',fresh?on(l.heat):'—'],['스팀 예열',fresh?on(l.steam):'—']]
 if(c)data.push(['최근 요청',c.name],['머신 응답',c.receipt],
  ['제어기 확인',check+(c.confirmed&&num(c.elapsed)?' · '+c.elapsed+' ms':'')])
 html('controlRows',rows(connected?data:data.map(([name])=>[name,'-'])))
 text('controlReason',alert?manualStop:!fresh?'머신에서 현재 상태를 확인하세요.':
  !access?l.pair?'LCD에서 기기 승인을 기다리고 있어요.':l.client?'LCD에서 원격 조작 허용 여부를 확인하세요.':'LCD에서 이 기기를 승인하세요.':
  l.err?lErrors(l.err):l.slp?'LCD를 켜 주세요.':!a.active&&l.scr!==1&&l.scr!==2&&!l.start_op?'LCD에서 추출할 모드를 선택하세요.':
  !a.active&&!l.heat?'보일러 예열이 꺼져 있습니다.':l.state===2?'예열 중입니다.':
  !a.active&&!(l.ops&operationBits[lcdStart()])?l.nw||'LCD의 추출 준비 상태를 확인하세요.':'')
}
$('controlDetails').ontoggle=()=>machineControls()

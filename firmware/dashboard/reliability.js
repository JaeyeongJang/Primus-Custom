// One foreground page. Never restore a lock or a guard from a machine command.
const screenMode=$('screenMode')
let screenLock,requestingLock=false,lockRetry=0
try{screenMode.value=localStorage.getItem('primus.screen')||'active'}catch{}
if(!screenMode.value)screenMode.value='active'
function wantsScreen(){
 if(document.hidden||leaving||screenMode.value==='off')return false
 if(screenMode.value==='always')return true
 const {shot,steam}=machineActivity()
 return connected&&(shot||steam)
}
async function updateScreen(){
 const want=wantsScreen()
 if(!want&&screenLock){
  const old=screenLock
  screenLock=null
  old.release().catch(()=>{})
 }
 text('screenStatus',!navigator.wakeLock?'이 브라우저에서는 지원하지 않습니다.':
  !want?'화면 유지 대기':screenLock?'화면 유지 중':Date.now()<lockRetry?'화면 유지 권한을 확인하세요.':'화면 유지 요청 중')
 if(!want||!navigator.wakeLock||screenLock||requestingLock||Date.now()<lockRetry)return
 requestingLock=true
 try{
  const lock=await navigator.wakeLock.request('screen')
  if(!wantsScreen())await lock.release()
  else{
   screenLock=lock
   lock.addEventListener('release',()=>{
    if(screenLock!==lock)return
    screenLock=null
    lockRetry=Date.now()+5000
    setTimeout(updateScreen,5100)
   },{once:true})
   text('screenStatus','화면 유지 중')
  }
 }catch{lockRetry=Date.now()+30000;text('screenStatus','화면 유지 권한을 확인하세요.')}
 finally{requestingLock=false}
}
screenMode.onchange=()=>{
 try{localStorage.setItem('primus.screen',screenMode.value)}catch{}
 lockRetry=0;updateScreen()
}
document.addEventListener('visibilitychange',()=>{lockRetry=0;updateScreen()})
window.addEventListener('pageshow',()=>{lockRetry=0;updateScreen()})

// A bounded rolling window for the device card. Per-shot counters have
// their own time base so browsing before extraction cannot bias a shot.
function newLink(){
 return {samples:[],fallbacks:0,reconnects:0,failed_polls:0,recovered:0,missing:0}
}
const dashboardLink=newLink()
let linkSince=0
const linkWindows=new WeakMap()
function observeLink(stats,sample,reconnected){
 linkWindows.delete(stats.samples)
 if(stats.samples.length===200)stats.samples.shift()
 stats.samples.push(sample.ms)
 stats.transport=sample.transport
 if(sample.fallback)stats.fallbacks++
 if(reconnected)stats.reconnects++
}
function linkSummary(stats){
 const {samples,...summary}=stats
 // Coverage, failure counters and connection age can change without
 // another measurement. Sort once per new sample, not once per caller.
 let window=linkWindows.get(samples)
 if(!window){
  const n=samples.length,ordered=samples.slice().sort((a,b)=>a-b)
  window={window:n,mean_ms:n?Math.round(samples.reduce((x,y)=>x+y,0)/n):null,
   p95_ms:ordered[Math.ceil(.95*n)-1]??null,peak_ms:ordered.at(-1)??null}
  linkWindows.set(samples,window)
 }
 return {...summary,...window,connected_s:linkSince?Math.floor((Date.now()-linkSince)/1000):0}
}
const shotLinks=new WeakMap()
function captureLink(r,sample){
 if(!sample)return
 let stats=shotLinks.get(r)
 if(!stats){stats=newLink();shotLinks.set(r,stats)}
 if(num(sample.ms))stats.max_response_ms=Math.max(stats.max_response_ms||0,sample.ms)
 observeLink(stats,sample,sample.reconnected)
 r.connection=linkSummary(stats)
}
// Count controller rows, never infer missing samples from network latency.
// Rows delivered after a failed poll or via a catch-up page are backfilled.
function recordCoverage(r,recovered=0){
 const stats=shotLinks.get(r)
 if(!stats)return
 const missing=Math.max(0,(r.driveTotal||0)-(r.drive?.length||0))
 dashboardLink.missing+=missing-stats.missing
 dashboardLink.recovered+=recovered
 stats.missing=missing
 stats.recovered+=recovered
 r.connection=linkSummary(stats)
}
function linkRows(){
 const a=linkSummary(dashboardLink)
 return [['평균 / 95% 응답',a.window?a.mean_ms+' / '+a.p95_ms+' ms':'—'],
  [connected?'최대 응답 · 최근 '+a.window+'회':'최대 응답',fmt(a.peak_ms,' ms',0)],
  ['재연결 / HTTPS 대체',a.reconnects+' / '+a.fallbacks+'회'],
  ['조회 실패',a.failed_polls+'회'],['제어 기록 미수신 / 복구',a.missing+' / '+a.recovered+'개'],
  ['연결 유지',clock(a.connected_s)]]
}

// Save a detached copy, never merge an older DB value into the running
// controller cursor. A completed shot with the same identity supersedes it.
const checkpoints=new WeakMap()
function checkpoint(force=false){
 if(typeof structuredClone!=='function'||!db||!owner||!run?.points.length||!shotId(run)||erasing)return
 const stamp=checkpoints.get(run)
 if(stamp&&!force&&Date.now()-stamp.at<3000)return
 // Late controller rows and BLE samples can arrive without a new pressure
 // point. Save those too, without duplicating a visibilitychange/pagehide pair.
 const tail=run.points.at(-1)
 const key=graphStamp(run)+'/'+tail[3]+'/'+tail[6]
 if(stamp?.key===key)return
 // A random tag per running shot distinguishes writers after reloads
 // without persisting a browser identifier. Always clone before async I/O.
 const writer=stamp?.writer||crypto.getRandomValues(new Uint32Array(4)).join('-')
 checkpoints.set(run,{at:Date.now(),key,writer})
 const copy=structuredClone(run)
 checkpointWriters.set(copy,writer)
 copy.partial=true
 copy.end='기록 중단 · 임시 저장'
 copy.checkpoint=true
 storeGraphs('shot',[copy])
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)checkpoint(true)})
window.addEventListener('pagehide',()=>checkpoint(true))

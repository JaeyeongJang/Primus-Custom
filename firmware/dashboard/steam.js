// Steam and extraction have independent clocks. The controller caches the
// valve edges too, so a short purge between two HTTP polls remains visible.
const wandKey=storage+'.steam',steamColumns=['elapsed_ms','temperature_c','target_c','heater_pct','power_level','phase','drive_id']
const steamPhases=['','running','recovering','ready','timeout','interrupted']
const steamLabels={running:'스팀 사용 중',recovering:'온도 회복 중',ready:'기록 완료',timeout:'회복 시간 초과',interrupted:'측정 중단'}
// Use valve-open time only. Recovery and HTTP latency must never promote a purge.
const steamThresholdMs=3000
function steamUsage(w){
 if(w.purge)return 'short'
 if(num(w.duration_ms))return w.duration_ms>=steamThresholdMs?'steam':'short'
 if(!w.points)return graphHeads.get(w)?.usage||'unknown'
 const last=w.points.at(-1)
 if(last[5]==='running'&&last[0]>=steamThresholdMs)return 'steam'
 return w.status==='running'?'pending':'unknown'
}
const showSteamCurve=w=>steamUsage(w)==='steam'
const steamUsageLabel=w=>({short:'짧은 분사',pending:'분사 확인 중',unknown:'시간 미확인'})[steamUsage(w)]||
 (w.driveIds.length?'추출 + 스팀':'스팀 단독')
let steamLog=[],wandBoot=0,wandNext=0,wandSaved=0,selectedSteam='',wandError=''
const steamKey=r=>r.boot+'-'+r.session
const steamOpen=r=>r?.status==='running'||r?.status==='recovering'
// A burst of purges must not evict milk steaming from a retained shot.
// Keep the two unlinked histories bounded independently. A running shot
// can still be absent from the committed directory in another tab.
function retainedSteam(rows,shots=history){
 const drives=new Set([...shots,run].filter(r=>r?.driveId&&r.steamBoot).map(r=>r.steamBoot+'-'+r.driveId))
 let short=0,solo=0
 return rows.filter(w=>w.driveIds.some(id=>drives.has(w.boot+'-'+id))||
  (steamUsage(w)==='short'?++short:++solo)<=20)
}
function captureSteam(l){
 const w=l.wand
 if(!w||!Number.isInteger(w.boot)||!Number.isInteger(w.from)||!Number.isInteger(w.total)||
    !Array.isArray(w.rows)||w.rows.length>20||w.from<0||w.from+w.rows.length>w.total)return
 if(!w.ok){wandError='머신의 스팀 기록 메모리를 사용할 수 없습니다.';return}
 if(wandBoot!==w.boot){
  if(steamOpen(steamLog[0])){steamLog[0].status='interrupted';steamLog[0].partial=true;saveSteam()}
  wandBoot=w.boot;wandNext=0
 }
 let changed=false
 for(let i=0;i<w.rows.length;i++){
  const row=w.rows[i],pos=w.from+i
  if(pos<wandNext||!Array.isArray(row)||row.length!==9||!row.every(Number.isInteger))continue
  const [session,start,ms,temp,goal,duty,level,raw,drive]=row
  const state=raw>=8?raw-8:raw
  if(!steamPhases[state]||ms<0||ms>240000||duty<0||duty>1000)continue
  const key=w.boot+'-'+session
  let r=steamLog.find(a=>steamKey(a)===key)
  if(r&&!r.points)continue
  if(!r){
   if(steamOpen(steamLog[0])){steamLog[0].partial=true;steamLog[0].status='interrupted'}
   r={session,boot:w.boot,start_ms:start,time:Date.now()-((l.uptime_ms-start)>>>0),
      points:[],partial:!!ms,duration_ms:null,min_c:null,recovery_ms:null,driveIds:[]}
   steamLog.unshift(r)
  }
  if(pos<=r.lastIndex)continue
  if(r.points.length&&pos!==r.lastIndex+1)r.partial=true
  if(state!==1&&r.duration_ms===null&&r.points.at(-1)?.[5]==='running')r.duration_ms=ms
  if(state===3&&r.points.length&&r.duration_ms!==null)r.recovery_ms=ms-r.duration_ms
  if(state===1&&drive&&!r.driveIds.includes(drive))r.driveIds.push(drive)
  if(temp>=0&&(state===1||ms===r.duration_ms))r.min_c=Math.min(r.min_c??temp,temp)
  if(temp<0)r.partial=true
  if(raw>=8)r.purge=true
  r.points.push([ms,temp<0?null:temp,goal||null,duty/10,level,steamPhases[state],drive||null])
  r.status=steamPhases[state];r.lastIndex=pos;changed=true
 }
 if(changed&&steamLog.length>20)steamLog=retainedSteam(steamLog)
 wandNext=Math.max(wandNext,w.from+w.rows.length)
 if(changed&&(!steamOpen(steamLog[0])||Date.now()-wandSaved>1000))saveSteam()
}
function steamForShot(r){
 if(!r?.steamBoot||!r.driveId)return []
 return steamLog.filter(w=>w.boot===r.steamBoot&&w.driveIds.includes(r.driveId)).reverse()
}
function steamExport(records){
 return {steamColumns,steam:records.map(({lastIndex,...r})=>({...r,usage:steamUsage(r)}))}
}
function saveJSON(data,name){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(data)],{type:'application/json'}))
 a.download='primus-'+name+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
// Use the same plot and controls as a shot. Keep raw milliseconds for export.
// An older shot without a controller timestamp retains a separate steam clock.
const steamPanels=new WeakMap()
function steamSeries(r){
 if(!r)return null
 const solo=r.mode==='wand'
 if(!solo&&!Number.isInteger(r.origin_ms))return null
 const old=steamPanels.get(r)
 if(old&&old.cursor===wandNext&&old.boot===wandBoot&&old.drive===r.driveId&&old.origin===r.origin_ms)return old
 const sessions=solo?[r.source]:steamForShot(r).filter(w=>w.points&&showSteamCurve(w))
 if(!sessions.length)return null
 const revision=sessions.map(w=>[w.session,w.points.length,w.status].join('/')).join(',')
 const points=[],spans=[]
 for(const w of sessions){
  // Signed difference also works across the 32-bit millis rollover.
  const seconds=ms=>(((w.start_ms-r.origin_ms)|0)+ms)*(r.previewRate||1)/1000
  if(points.length)points.push([seconds(w.points[0][0]),null,null,null])
  const first=points.length
  for(const [ms,temp,goal,duty] of w.points)points.push([seconds(ms),temp,goal,duty])
  // A late reader can miss early temperature samples. The valve clock
  // still gives the real start, even if it precedes the extraction.
  spans.push({source:w,first,opened:seconds(0),start:points[first][0],stop:num(w.duration_ms)?seconds(w.duration_ms):null,
    last:points.at(-1)[0]})
 }
 const data={cursor:wandNext,boot:wandBoot,drive:r.driveId,origin:r.origin_ms,revision,points,spans,active:steamOpen(sessions.at(-1))}
 steamPanels.set(r,data)
 return data
}
// Prefer the valve log during steaming and recovery. Keep the regular
// temperature readings before, between and after sessions on the same line.
function steamTemperature(r,data=steamSeries(r)){
 if(!data)return r?.temps
 const base=r.temps||[]
 if(data.temperature&&data.base===base&&data.count===base.length)return data.temperature
 const merged=[]
 let i=0
 for(const {source,first,start,last} of data.spans){
  while(i<base.length&&base[i][0]<start)merged.push(base[i++])
  while(i<base.length&&base[i][0]<=last)i++
  for(let j=first;j<first+source.points.length;j++){
   const [t,value]=data.points[j]
   merged.push([t,null,null,value])
  }
 }
 data.base=base;data.count=base.length
 return data.temperature=merged.concat(base.slice(i))
}
const steamElapsed=w=>w.duration_ms??(w.status==='running'?w.points.at(-1)[0]:NaN)
function steamSummary(w,solo){
 const last=w.points.at(-1)
 const elapsed=steamElapsed(w)
 const recovery=num(w.recovery_ms)?fmt(w.recovery_ms/1000,'초'):w.status==='timeout'?'60초 초과':w.status==='recovering'?'측정 중':'—'
 const status=esc(steamLabels[w.status])+(w.partial?' · 일부 수신':'')
 const note=steamUsageLabel(w)
 if(solo)return head('스팀 모니터',status)+'<p class="sub">'+note+' · '+new Date(w.time).toLocaleString('ko-KR')+'</p>'+
  '<div class="metrics steamStats"><div class="metric"><small>스팀 시간</small><strong>'+clock(elapsed/1000)+'</strong></div>'+
   metric('스팀 세기',last[4],'단',0)+metric('최저 온도',w.min_c,'°C',0)+metric('회복 시간',w.recovery_ms==null?null:w.recovery_ms/1000,'s')+'</div>'
 return '<div class="steamFoot"><span>'+status+' · '+clock(elapsed/1000)+' · '+last[4]+'단</span>'+
  '<span>최저 '+fmt(w.min_c,'°C',0)+' · 175°C 회복 '+recovery+'</span></div>'
}
function drawSteam(el,r){
 setHidden(el,!r)
 if(!r){
  if(el._source){
   if(el.querySelector('.traces')?._traces?.content.parentElement===$('wideView'))closeDialog($('wideTraces'))
   el.replaceChildren();el._source=null;el._steamRecord=null
  }
  return
 }
 if(el._source!==r){
  if(el.querySelector('.traces')?._traces?.content.parentElement===$('wideView'))closeDialog($('wideTraces'))
  el._source=r
  el._steamRecord={mode:'wand',name:'스팀',source:r,time:r.time,origin_ms:r.start_ms,points:r.points}
  el.innerHTML='<div class="steamHead"></div><div class="traces" id="'+el.id+'Traces"></div><div class="steamSave"></div>'
 }
 const top=el.firstElementChild,markup=steamSummary(r,true)
 if(top._html!==markup){top.innerHTML=markup;top._html=markup}
 const plot=el.children[1]
 setHidden(plot,!showSteamCurve(r))
 if(!plot.hidden)showTraces(plot,el._steamRecord)
 const footer=el.lastElementChild
 const message=plot.hidden?'3초 이상 분사하면 처음부터 그래프로 표시됩니다':r.status==='timeout'?'175°C 회복에 60초 이상 소요':r.status==='recovering'?'175°C까지 회복 중':'회복 기준 175°C'
 const actions='<small>'+esc(wandError||message)+'</small>'+(r.driveIds.length?'':measurementButton('steam'))
 if(footer._html!==actions){footer.innerHTML=actions;footer._html=actions}
}
function showShotSteam(r){
 const panel=$('shotSteam')
 if(!panel)return
 const sessions=Number.isInteger(r.origin_ms)?[]:steamForShot(r).filter(showSteamCurve)
 setHidden(panel,!sessions.length)
 const key=sessions.map(steamKey).join()
 if(key!==panel._sessions){
  panel._sessions=key
  panel.innerHTML=sessions.map((_,i)=>'<div class="wandPanel" id="shotSteam'+i+'"></div>').join('')
 }
 sessions.forEach((w,i)=>drawSteam($('shotSteam'+i),w))
}
function steamHistory(){
 setHidden($('steamArchive'),!steamLog.length)
 if(!steamLog.length)return
 const list=$('steamList'),r=steamLog.find(a=>steamKey(a)===selectedSteam)||steamLog.find(showSteamCurve)||steamLog[0]
 html('steamList',steamLog.map(a=>'<option value="'+steamKey(a)+'">'+shortDate(a.time)+' · '+steamUsageLabel(a)+'</option>').join(''))
 list.title=new Date(r.time).toLocaleString('ko-KR')
 list.value=steamKey(r)
 const panel=$('savedSteam')
 if(!r.points){panel._source=null;panel.hidden=false}
 if(graphReady(r,panel))drawSteam(panel,r)
}
$('steamList').onchange=e=>{selectedSteam=e.target.value;steamHistory()}

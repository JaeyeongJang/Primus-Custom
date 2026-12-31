// Older controllers and brewing send only the current temperature in /live.
function captureTemperature(r,l,t){
 if(!l.link_ok||!num(t)||t<0||r.temps.at(-1)?.[0]>=t)return
 const temp=[l.t_hw,l.t_gp,l.t_st].map(v=>num(v)?v:null)
 if(temp.some(num))r.temps.push([t,...temp])
}
const lastInfusionPoint=new WeakMap()
function captureEspresso(r,l,running){
 const t=(l.hist_n-1)/10
 if(running&&t>=0&&!r.sensorHz){
  captureTemperature(r,l,t)
  const point=r.points[l.hist_n-1]
  if(point&&l.link_ok&&num(l.sw))point[6]=l.sw
 }
 // PI counts the fill and soak points. Until the first main point exists,
 // the machine can still be in PI or have stopped without extracting.
 if(Number.isInteger(l.pi_n)&&l.pi_n>=0&&l.pi_n<=l.hist_n&&l.hist_n>0){
  r.piSamples=l.pi_n
  if(l.pi_n>0&&l.pi_n<l.hist_n)r.piEnd=l.pi_n/10
 }else if(running&&!num(r.piEnd)){
  // Older firmware has no pi_n. Only infer a boundary if we saw both phases.
  if(l.phase===1||l.phase===2)lastInfusionPoint.set(r,t)
  if(l.phase===3&&lastInfusionPoint.has(r)&&t>lastInfusionPoint.get(r)){
   const start=num(l.brew_s)?Math.round((t-l.brew_s)*10)/10:t
   r.piEnd=Math.round(Math.min(t,Math.max(.1,lastInfusionPoint.get(r)+.1,start))*10)/10
   r.piApprox=true
  }
 }
}
// A smart low-pressure hold is not itself a pre-infusion.
// Only measured PI flags/counts can establish that the phase was skipped.
function infusionNote(r,running,phase){
 if(!r||r.mode==='brew'||!r.points.length||infusionEnd(r)!=null)return ''
 const active=running&&(phase===1||phase===2)
 if(active)return '프리인퓨전 진행 중'
 if(r.piSamples>0||r.flags?.[0]&128)return running?'프리인퓨전 진행 중':'프리인퓨전 중 종료'
 if(r.piSamples===0||r.flags?.length===r.points.length&&!r.flags.some(v=>v&128))return '프리인퓨전 미실시'
 return r.smart||(r.originalName??r.name)==='스마트 추출'?'프리인퓨전 정보 없음':''
}
function infusionEnd(r){
 if(!r||r.mode==='brew')return null
 if(num(r.piEnd)&&r.piEnd>0)return r.piEnd
 // Native history preserves MK_SPK_PI (0x80) on each pre-infusion point.
 if(r.flags?.[0]&128){
  const i=r.flags.findIndex(v=>!(v&128))
  if(i>0)return r.points[i]?.[0]??null
 }
 return null
}
// Each sample comes from one controller tick. Units on the wire are ms
// and thousandths, -1 means unavailable. Keep the existing point columns.
const driveColumns=['ms','mode','target_bar','target_ml_s','pump_cmd_pct','pressure_adc',
 'pressure_raw_bar','flow_count','flow_board_ml_s','flow_control_ml_s',
 'pressure_display_bar','flow_display_ml_s','pressure_stale','board_link']
const driveModes=['idle','smart','profile','paddle_pressure','paddle_flow','brew']
// Rows are aligned by the controller clock. A negative sentinel becomes
// null, never an invented zero. Keep old drive rows readable by 0.22.
const diagnosticColumns=['ms','net_g','scale_age_ms','paddle_pct','pulse_age_ms',
 'target_g','phase','profile_step','pressure_cap_bar']
const runoffStates=['no_scale','pending','stable','unstable','scale_lost','cup_moved','interrupted']
const scaleIssues=[null,'missing_sample','link_changed','tare_changed','stale_sample','invalid_weight','weight_mismatch']
function scaleDiagnostic(a){
 if(!Array.isArray(a)||a.length!==7||!a.every(Number.isInteger))return
 const [why,at,stop,last,peak,missed,ahead]=a
 if(why<0||why>=scaleIssues.length||stop< -1||last< -1||Math.min(at,peak,missed,ahead)<0)return
 return {issue:scaleIssues[why],issue_ms:why?at:null,stop_age_ms:stop<0?null:stop,
  last_age_ms:last<0?null:last,peak_age_ms:peak,missed_reads:missed,clock_ahead_ms:ahead}
}
function scaleIssueText(o){
 if(o?.status!=='scale_lost')return ''
 return ({missing_sample:'저울값 수신 중단',link_changed:'저울 재연결',tare_changed:'영점 조절 감지',
  stale_sample:'저울값 갱신 지연',invalid_weight:'저울값 오류',weight_mismatch:'정지 시 무게 불일치'})[o.scale_diag?.issue]||'저울 측정 중단 · 원인 미기록'
}
const phaseNames=['idle','fill','soak','main','done']
function captureDetail(r,d,i,ms){
 const a=d.detail?.[i]
 if(!Array.isArray(a)||a.length!==8||!a.every(Number.isInteger))return
 const [g,age,paddle,pulse,goal,phase,step,cap]=a
 ;(r.diagnostics??=[]).push([ms,g===-32768?null:g/10,age<0?null:age,
  paddle<0?null:paddle/10,pulse<0?null:pulse,goal>0?goal/10:null,
  phaseNames[phase]??null,step||null,cap>0?cap/10:null])
}
const driveMismatch=(r,d)=>r.driveId&&r.driveId!==d.id||
 Number.isInteger(r.origin_ms)&&Number.isInteger(d.origin_ms)&&r.origin_ms!==d.origin_ms
function captureFinish(r,d){
 if(r.mode!=='espresso'||!d?.id||!r.driveId||driveMismatch(r,d)||d.running)return false
 const next=readFinish(d)
 if(!next||r.outcome&&r.outcome.stop_ms!==next.stop_ms)return false
 r.outcome=next
 return true
}
function readFinish(d){
 if(!Array.isArray(d.finish)||d.finish.length!==7||!d.finish.every(Number.isInteger))return null
 const [seconds,goal,stop,net,comp,state,settled]=d.finish
 if(stop<=0||seconds<0||goal<0||!runoffStates[state])return null
 const tail=d.tail||[]
 if(!Array.isArray(tail)||tail.length>40||!tail.every((a,i)=>Array.isArray(a)&&a.length===2&&
    a.every(Number.isInteger)&&a[0]>0&&a[0]<=4000&&(!i||a[0]>tail[i-1][0])))return false
 return {target_s:seconds||null,target_g:goal>0?goal/10:null,stop_ms:stop,
  stop_g:net===-32768?null:net/10,predicted_extra_g:comp===-32768?null:comp/100,
  status:runoffStates[state],settled_g:state===2&&settled!==-32768?settled/10:null,
  scale_diag:scaleDiagnostic(d.scale_diag),runoff:tail.map(([ms,g])=>[ms,g/10])}
}
const stableWeight=o=>o?.status==='stable'&&num(o.settled_g)?o.settled_g:null
const shotWeight=r=>r?.outcome ? stableWeight(r.outcome)??r.outcome.stop_g : r?.points?.at(-1)?.[3]
function finishRows(r){
 const o=r.outcome
 if(!o)return []
 if(isSmart(r))return num(o.stop_g)?[['정지 시 무게',fmt(o.stop_g,' g')]]:[]
 const status={pending:'측정 중',no_scale:'저울값 없음',scale_lost:scaleIssueText(o),
  cup_moved:'무게 급변',interrupted:'측정 중단',unstable:'무게 미안정'}
 const out=[]
 if(o.target_s)out.push(['목표 시간',fmt(o.target_s,' s',0)])
 if(o.target_g)out.push(['목표 무게',fmt(o.target_g,' g')])
 if(num(o.stop_g))out.push(['정지 시 무게',fmt(o.stop_g,' g')])
 if(num(o.predicted_extra_g))out.push(['정지 후 예상 추가량',fmt(o.predicted_extra_g,' g',2)])
 if(num(stableWeight(o))&&num(o.stop_g))out.push(['정지 후 실제 변화',fmt(o.settled_g-o.stop_g,' g')])
 else out.push(['정지 후 저울',status[o.status]||'확인 불가'])
 return out
}
function driveQuery(r){
 return '&drive='+(r?.driveId||0)+'&di='+(r?.driveNext||0)
}
function captureDrive(r,d,catchup=false){
 if(!d||!r||!!d.brew!==(r.mode==='brew'))return
 // The brewing screen can start its countdown before the first pour.
 // Until a fresh session exists the ring still belongs to the last brew.
 if(d.brew&&!r.driveId&&d.running===0)return
 if(!d.ok){r.drivePartial=true;return}
 if(!d.id||!Number.isInteger(d.from)||!Number.isInteger(d.total)||!Array.isArray(d.rows)||
    d.from<0||d.from+d.rows.length>d.total||d.rows.length>48)return
 if(driveMismatch(r,d)){r.drivePartial=true;return}
 if(!r.drive){r.drive=[];r.driveId=d.id;r.driveNext=0}
 if(Number.isInteger(d.origin_ms)){
  r.origin_ms=d.origin_ms
  if(d.previewRate===4)r.previewRate=4
 }
 const before=r.drive.length,backlog=Math.max(0,(r.driveTotal||0)-r.driveNext)
 if(d.from>r.driveNext)r.drivePartial=true
 for(let i=0;i<d.rows.length;i++){
  const a=d.rows[i]
  if(d.from+i<r.driveNext)continue
  if(!Array.isArray(a)||a.length!==driveColumns.length||!a.every(Number.isInteger)||
     !driveModes[a[1]]||a[4]<0||a[4]>100){r.drivePartial=true;continue}
  const row=a.slice()
  row[1]=driveModes[a[1]]
  for(const k of [2,3,6,8,9,10,11])row[k]=a[k]<0?null:a[k]/1000
  r.drive.push(row)
  captureDetail(r,d,i,row[0])
 }
 r.driveNext=Math.max(r.driveNext,d.from+d.rows.length)
 r.driveTotal=d.total
 const added=r.drive.length-before
 recordCoverage(r,catchup||missed?added:Math.min(added,backlog))
 captureFinish(r,d)
}
function exportShot(r){
 const columns=['s','bar','ml_s','g','target_bar','target_ml_s','scale_g']
 if(r.smart&&r.points.some(p=>p.length>=10))columns.push('pump_cmd_pct','pressure_cap_bar','smart_stage')
 const steam=steamForShot(r)
 // Preserve the original sparse machine points. A separately attributed
 // 10 Hz browser trace can be reattached after switching browsers.
 const {localGrams,...record}=r
 const mass=r.seq!=null&&archiveWeight(r)
 const linked=mass?.source==='combined'?
  {recoveredWeight:{source:'browser',columns:['s','g'],points:mass.samples.flatMap((p,i)=>
   r.points[i][3]==null&&num(p[3])?[[p[0],p[3]]]:[])}}:
  mass?.linked&&mass.source!=='machine'?{weightTrace:{hz:10,grams:mass.samples.map(p=>p[3])}}:{}
 return {columns,...shotExportInfo(r),...linked,...(steam.length?steamExport(steam):{}),...(r.drive?{driveColumns}:{}),
  ...(r.diagnostics?{diagnosticColumns}:{}),...(r.outcome?{runoffColumns:['ms_after_stop','net_g']} :{}),
  temperatureColumns:['s','boiler_c','grouphead_c','steam_c'],
  record:{...record,temps:r.temps||[],piEnd:infusionEnd(r)}}
}

// Older slots only retain the final mass. Require a unique match of
// every stored time, pressure, display flow and setpoint before joining.
let weightCache=new WeakMap(),weightSource
const validGram=g=>num(g)&&g>=0&&g<=600
function archiveMatches(r,h){
 const a=h?.points
 if(h?.mode!=='espresso'||h.partial||r.points.length<10||!(r.final>0)||!Array.isArray(a)||
    !a.length||a.length>6000||!num(a.at(-1)?.[0])||Math.abs(a.at(-1)[0]-(r.duration||r.points.at(-1)[0]))>.11||
    !validGram(a.at(-1)[3])||Math.abs(a.at(-1)[3]-r.final)>1)return false
 return r.points.every(row=>{
  const p=a[Math.round(row[0]*10)]
  return Array.isArray(p)&&[0,1,2,4,5].every(k=>p[k]===row[k])
 })&&a.every((p,i)=>Array.isArray(p)&&p[0]===i/10&&validGram(p[3]))&&a.some(p=>p[3]>0)
}
function archiveWeight(r){
 if(weightSource!==history){weightCache=new WeakMap();weightSource=history}
 const cached=weightCache.get(r)
 if(cached)return cached
 let samples,source
 if(r.machineWeight){
  samples=r.points;source='machine'
  if(samples.some(p=>p[3]==null)){
   const matches=history.filter(h=>archiveMatches(r,h))
   if(matches.length===1&&matches[0].sensorHz===10){
    const data=matches[0].points
    samples=samples.map(p=>{
     const q=data[Math.round(p[0]*10)]
     // A calculated mass can continue even when the scale is offline.
     if(p[3]!=null||!num(q[6]))return p
     source='combined'
     return [...p.slice(0,3),q[3],...p.slice(4)]
    })
   }
  }
 }else if(r.localGrams){
  samples=r.localGrams.map((g,i)=>[i/10,null,null,g]);source='json'
 }else{
  const matches=history.filter(h=>archiveMatches(r,h))
  if(matches.length===1){
   samples=matches[0].points;source='browser'
  }else{
   samples=r.final>0?[[r.duration||r.points.at(-1)?.[0],null,null,r.final]]:[]
   source='final'
  }
 }
 const value={linked:source!=='final',source,samples}
 weightCache.set(r,value)
 return value
}
// Use the same plotting area for each series, even when no lines are visible.
function graphFrame(large=false){
 const top=34,bottom=top+(large?264:216)
 return {top,bottom,height:bottom+26}
}
// Both profile previews and recorded samples use the same numbered scale.
// A plan has no moving indicator. Its ticks describe the target only.
function valueScale({key,color,unit,range,x,rail,top,bottom,meter,labelEvery=1}){
 const span=range[1]-range[0]
 // Pressure and flow use one label per unit. Bound the work for outliers
 // in old recordings. Other units get one midpoint per grid interval.
 const perUnit=unit==='bar'||unit==='mL/s'||key==='idle'
 const divisions=perUnit?Math.min(span,20):8
 const badge=unit==='mL/s'?31:unit==='bar'?24:22
 const side=x<rail?-1:1
 let svg=`<g class="valueScale${divisions>16?' dense':''}" fill="${color}" color="${color}">`
 if(unit)svg+=`<g class="axisUnit"><rect x="${x-badge/2}" y="${top-32}" width="${badge}" height="19" rx="5"/><text x="${x}" y="${top-19}">${unit}</text></g>`
 let ticks=''
 for(let j=0;j<=divisions;j++){
  const y=bottom-(bottom-top)*j/divisions,tick=range[0]+span*j/divisions
  const minor=j*4%divisions!==0
  ticks+=`M0 ${y}h${side*3}`
  // A fractional midpoint keeps its tick, never a rounded duplicate label.
  if(minor&&!Number.isInteger(tick))continue
  if(j!==divisions&&(j%labelEvery||divisions-j<labelEvery))continue
  svg+=`<g data-axis="${key}"><text x="${x}" y="${y+4}">${tick}</text></g>`
 }
 svg+=`<g transform="translate(${rail} 0)" stroke="currentColor" stroke-linecap="round">
   <path d="M0 ${top}V${bottom}" stroke-width="2" opacity=".20"/>
   <path class="axisTicks" d="${ticks}" stroke-width="1.4" opacity=".55"/>`
 if(meter!=null)svg+=`<g data-meter="${meter}" data-series="${key}" visibility="hidden">
   <line y1="${bottom}" stroke-width="2"/><circle r="3.4" stroke="var(--paper)" stroke-width="1.2"/></g>`
 return svg+'</g></g>'
}
function timeTick(x,bottom,label,color='var(--secondary)'){
 return `<g class="timeTick" fill="${color}"><path d="M${x} ${bottom}v3" stroke="${color}" stroke-width="1.4" opacity=".55" stroke-linecap="round"/><text x="${x}" y="${bottom+19}" text-anchor="middle">${esc(label)}</text></g>`
}
const showTraces=(()=>{
 const defs=[
  ['pressure','압력','bar','#a85833',1,0,2],
  ['flow','유량','mL/s','#327895',2,2,2],
  ['weight','추출량','g','#5e762f',3,1,1],
  ['targetPressure','목표 압력','bar','#844978',4,0,1],
  ['targetFlow','목표 유량','mL/s','#7557a6',5,2,1],
  ['scale','저울','g','#24786e',6,1,1],
  ['boiler','보일러','°C','#a95923',1,0,1],
  ['group','그룹헤드','°C','#187a72',2,0,1],
  ['steam','스팀','°C','#86508a',3,1,1],
  ['wandTarget','스팀 목표','°C','#78513c',2,1,0],
  ['wandPower','히터 출력','%','#327895',3,2,1]
 ].map(([key,name,unit,color,col,axis,digits],i)=>({key,name,unit,color,col,axis,digits,
    temp:i>=6,wand:i>=9,target:i===3||i===4||key==='wandTarget'}))
 // Steam-only sessions have no group boiler, so use the two outer axes.
 const soloDefs=defs.slice(-3).map(d=>({...d,wand:true,axis:d.axis-1,
   ...(d.key==='steam'?{key:'wandTemp',name:'스팀 온도',col:1}:{})}))
 // Keep visibility by extraction type, across Home, History and reloads.
 const visibility={espresso:new Set(),brew:new Set(),wand:new Set()}
 try{
  const saved=JSON.parse(localStorage.getItem(curvePreferences))
  for(const k of Object.keys(visibility))if(Array.isArray(saved?.[k]))
   visibility[k]=new Set(saved[k].filter(key=>(k==='wand'?soloDefs:defs).some(d=>d.key===key)))
 }catch{}
 function remember(){
  try{localStorage.setItem(curvePreferences,JSON.stringify({espresso:[...visibility.espresso],brew:[...visibility.brew],wand:[...visibility.wand]}))}catch{}
 }
 const clamp=(n,min,max)=>Math.max(min,Math.min(max,n))
 const shotEnd=r=>{
  if(r?.mode==='wand')return 0
  const last=r?.points?.at(-1)?.[0]||graphHeads.get(r)?.last||0
  // The slot duration includes the final 100 ms tick. Pin to a real
  // sample, or the separately stored endpoint for a final-only slot.
  if(r?.seq!=null&&r.points?.length)return Math.max(last,archiveWeight(r).samples.at(-1)?.[0]||0)
  return Math.max(last,r?.duration||0)
 }
 const end=r=>Math.max(shotEnd(r),steamSeries(r)?.points.at(-1)?.[0]||0)
 const kind=r=>r?.mode==='wand'?'wand':r?.mode==='brew'?'brew':'espresso'
 const title=r=>r.seq!=null?'머신 #'+r.seq:new Date(r.time).toLocaleString('ko-KR',{
  month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false})
 const columns=({r,steam},d)=>d.wand?steam?.points:d.key==='steam'?steamTemperature(r,steam):d.temp?r?.temps:d.key==='weight'&&r?.seq!=null?archiveWeight(r).samples:r?.points
 const maxGap=2
 const stepSize=n=>[.1,.2,.5,1,2,5,10,15,20,30,45,60,90,120,180,240,300,600,900,1800].find(v=>v>=n)||Math.ceil(n/60)*60
 const seconds=t=>Number(t.toFixed(1))+'s'
 const lineKey=(color,dash=false)=>'<i class="lineKey'+(dash?' dashed':'')+'" style="color:'+color+'"></i>'
 const timeLabel=t=>fmt(t,'초')

 // Binary search on the source time axis. Never stretch a shorter shot to
 // match its reference, or carry the last reading past a dropout or stop.
 function lowerBound(a,t){
  let lo=0,hi=a.length
  while(lo<hi){
   const i=(lo+hi)>>1
   if(a[i][0]<t)lo=i+1
   else hi=i
  }
  return lo
 }
 function nearest(source,t){
  const {points:a,def:d,track}=source
  const {r,steam}=track
  if(!a?.length||!num(t)||t>source.until+.001)return null
  if(d.wand&&!steam?.spans.some(s=>t>=s.start-.001&&t<=s.last+.001))return null
  if(t<0&&t<a[0][0]-.001)return null
  const i=lowerBound(a,t)
  const slow=d.wand||d.key==='steam'||r.mode==='brew'||(!r.sensorHz&&(d.temp||d.key==='scale'))
  const limit=slow ? .75 : r.flags?.length ? .25 : .051
  let best=null,dist=limit+.00001
  // The raw BLE column can be sparse even when the pressure trace is dense.
  for(const delta of [1,-1]){
   for(let j=delta>0?i:i-1;j>=0&&j<a.length;j+=delta){
    const diff=Math.abs(t-a[j][0])
    if(diff>dist)break
    if(num(a[j][d.col])){best=a[j];dist=diff;break}
    if(d.key!=='scale'||r.sensorHz)break
   }
  }
  return best
 }
 // Like the SVG paths, only cache the immutable prefix. The last BLE
 // reading or final pour can change even if the array length stays fixed.
 const ranges=new WeakMap()
 function extent(a,col){
  if(!a?.length)return null
  let data=ranges.get(a)
  if(!data)ranges.set(a,data=[])
  let saved=data[col]
  const n=a.length-1
  if(!saved||saved.n>n||saved.tail!==a[saved.n-1])saved=data[col]={n:0,lo:Infinity,hi:-Infinity}
  for(;saved.n<n;saved.n++){
   const x=a[saved.n][col]
   if(num(x)){saved.lo=Math.min(saved.lo,x);saved.hi=Math.max(saved.hi,x)}
  }
  saved.tail=a[n-1]
  const x=a[n][col]
  if(num(x))return [Math.min(saved.lo,x),Math.max(saved.hi,x)]
  return saved.lo===Infinity?null:[saved.lo,saved.hi]
 }
 // Resolve a series once for both the plot and the cursor. The visible
 // legend may still include a column missing from one comparison shot.
 function sourceFor(track,def,idx){
  const points=columns(track,def)
  const wand=def.wand||def.key==='steam'
  return {def,track,points,ref:!!idx,range:extent(points,def.col),
    until:wand?track.end:track.stop,target:wand?points?.at(-1)?.[0]:track.stop}
 }
 // The two temperature axes keep boiler/group detail visible even with the
 // steam boiler on. The current and comparison shots always share each axis.
 function axisRange(lines,axis,temp){
  let lo=Infinity,hi=-Infinity
  for(const {def,range} of lines)if(def.axis===axis){
   lo=Math.min(lo,range[0]);hi=Math.max(hi,range[1])
  }
  if(!isFinite(lo))return !temp&&!axis&&!lines.length?[0,12]:null
  if(!temp){
   const start=Math.min(0,Math.floor(lo))
   const size=Math.max([3,10,2][axis],(hi-start)/4)
   const step=size<=4?Math.ceil(size):stepSize(size)
   return [start,start+4*step]
  }
  if(lines.some(l=>l.def.axis===axis&&l.def.key==='wandPower'))return [0,100]
  const step=stepSize(Math.max(.5,(hi-lo)*.36))
  const start=Math.floor(((lo+hi)/2-2*step)/step+.5)*step
  return [start,start+4*step]
 }
 // Samples arrive in order. Retain only the immutable path prefix and
 // recalculate the last point (BLE or the final pour can still change it).
 const prefixes=new WeakMap()
 function paths(line,view,y,scales,dynamic){
  const {def:d,points:a,ref}=line,{x,from,to}=view
  const record=view.records[+ref]
  const sparse=record.mode==='espresso'&&!record.sensorHz&&!record.seq&&
    (d.key==='scale'||d.temp&&!d.wand)
  let path='',last=null,tip=null,bridges=''
  const first=Math.max(0,lowerBound(a,from)-1),stop=Math.min(a.length,lowerBound(a,to)+1)
  let byColumn=prefixes.get(a)
  if(!byColumn)prefixes.set(a,byColumn=new Map())
  const scale=[from,to,view.width,view.left,view.right,view.large,scales[d.axis],y(0,d.axis),y(1,d.axis),first].join('/')
  const saved=byColumn.get(d.key)
  let begin=first
  if(saved&&saved.scale===scale&&saved.count<=stop-1&&saved.tail===a[saved.count-1]){
   begin=saved.count;path=saved.path;last=saved.last;tip=saved.tip;bridges=saved.bridges
  }
  for(let j=begin;j<stop;j++){
   if(j===stop-1)byColumn.set(d.key,{scale,count:j,tail:a[j-1],path,last,tip,bridges})
   const p=a[j],t=p[0],v=p[d.col]
   if(!num(v)){if(d.key!=='scale'||record.sensorHz)last=null;continue}
   const xy=x(t).toFixed(1)+' '+y(v,d.axis).toFixed(1)
   // A legacy /live pause is visible as a faint guide only. Never add
   // inferred rows to the cursor, measurements, analysis or export.
   if(sparse&&last!=null&&tip&&t-last>maxGap&&t-last<=4)
    bridges+='M'+tip+'L'+xy
   path+=((last==null||t-last>maxGap)?'M':'L')+xy
   last=t
   if(t<=to&&t>=from)tip=xy
  }
  if(!path)return ''
  const dash=ref?(d.target?'4 4 1 4':'6 4'):d.target?'2 4':d.key==='scale'?'1 6':''
  if(d.key==='weight'&&a.length===1&&view.records[+ref]?.seq!=null){
   if(!tip)return ''
   const [cx,cy]=tip.split(' ')
   return `<circle data-final="${+ref}" cx="${cx}" cy="${cy}" r="4" fill="${ref?'#fffefa':d.color}" stroke="${d.color}"/>`
  }
  let guide=''
  if(bridges){
   dynamic.push({d:bridges})
   guide=`<path data-gap="${d.key}" data-moving stroke="${d.color}" stroke-width="1.5" stroke-dasharray="5 4" opacity=".48" fill="none"/>`
  }
  dynamic.push({d:path})
  const showTip=tip&&!ref&&!d.target
  if(showTip){
   const [cx,cy]=tip.split(' ')
   dynamic.push({cx,cy})
  }
  return guide+`<path data-line="${d.key}" data-ref="${+ref}" data-moving stroke="${d.color}" stroke-width="${ref||d.target?1.6:d.key==='weight'?3:d.key==='scale'?2.7:2.1}" ${dash?'stroke-dasharray="'+dash+'"':''} opacity="${ref ? .72 : 1}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>`+
   (showTip?'<circle data-moving r="2.8" fill="'+d.color+'" stroke="#fffefa" stroke-width="1"/>':'')
 }
 function graphSVG(view,temp,lines,uid){
  const {width,from,to,x,left,right,records,span}=view
  const {top,bottom,height}=graphFrame(view.large&&width>570)
  // Pressure and flow have distinct scales and units. Boiler and group
  // intentionally share a Celsius scale so their difference stays meaningful.
  const scales=[0,1,2].map(i=>axisRange(lines,i,temp))
  const axes=scales.map((range,axis)=>{
   if(!range)return null
   const group=(temp==='wand'?soloDefs:defs).filter(d=>d.axis===axis&&lines.some(l=>l.def===d))
   const primary=group.find(d=>lines.some(l=>!l.ref&&l.def===d))||group[0]
   const pairGap=width<350?33:37
   const rail=axis===1?right+7:left-7-(axis===0&&scales[2]?pairGap:0)
   // Leave room for 3-digit temperatures with a half-degree tick.
   const x=axis===1?rail+22:axis===2&&scales[0]?rail-pairGap/2:rail-Math.min(22,rail/2)
   return {range,x,rail,axis,primary}
  }).filter(Boolean)
  const y=(v,i)=>{
   const range=scales[i]
   return bottom-(v-range[0])/(range[1]-range[0])*(bottom-top)
  }
  const label=(a,b,t,align='middle')=>`<text x="${a}" y="${b}" text-anchor="${align}">${esc(t)}</text>`
  const clip='clip-'+uid
  let svg=`<svg class="traceSvg" height="${height}" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none" role="img" aria-label="${temp==='wand'?'시간별 스팀 온도와 히터 출력':temp?'시간별 온도':'시간별 추출'} 그래프">
   <defs><clipPath id="${clip}"><rect x="${left-1}" y="${top-3}" width="${right-left+2}" height="${bottom-top+6}"/></clipPath></defs>`
  const solo=temp==='wand',dynamic=[]
  const steamSpans=temp?view.tracks[0].steam?.spans||[]:[]
  const pi=solo?null:infusionEnd(records[0])
  if(num(pi)&&pi>from)svg+=`<rect x="${x(0)}" y="${top}" width="${x(Math.min(pi,to))-x(0)}" height="${bottom-top}" fill="#f5ede2" fill-opacity=".65"/>`
  // Tint valve-open time only. Recovery readings extend the curve
  // beyond the stop line. Update just the width during live steaming.
  for(const {opened,stop,last} of steamSpans){
   svg+=`<rect data-wand-active data-moving x="${x(opened)}" y="${top}" height="${bottom-top}" fill="#b78ad8" fill-opacity=".13"/>`
   dynamic.push({width:Math.max(0,x(stop??last)-x(opened))})
  }
  for(let j=0;j<=4;j++){
   const yy=bottom-j*(bottom-top)/4
   svg+=`<path d="M${left} ${yy}H${right}" stroke="#e2dfd5" ${j?'stroke-dasharray="4 4"':''}/>`
  }
  for(const {range,x,rail,axis,primary:d} of axes)
   svg+=valueScale({key:d?.key||'idle',color:d?.color||'var(--secondary)',unit:d?.unit,
     range,x,rail,top,bottom,meter:d&&axis})
  const tick=stepSize(span/Math.max(2,Math.min(8,Math.floor((right-left)/52))))
  svg+='<g class="timeTicks">'
  for(let j=Math.ceil((from-.0001)/tick);j*tick<=to+.0001;j++){
   const t=j*tick
   svg+=timeTick(x(t),bottom,t>=0&&to>=120&&tick>=1?clock(t):seconds(t))
  }
  svg+=`</g><g clip-path="url(#${clip})">`
  if(from<0)svg+='<path d="M'+x(0)+' '+top+'V'+bottom+'" stroke="#938d81" stroke-dasharray="3 3"/>'
  for(const {opened,stop} of steamSpans){
   svg+=`<path data-wand-start="${opened}" d="M${x(opened)} ${top}V${bottom}" stroke="#86508a" stroke-width="1.1" stroke-dasharray="5 4"><title>스팀 시작 ${timeLabel(opened)}</title></path>`
   if(num(stop))svg+=`<path data-wand-stop="${stop}" d="M${x(stop)} ${top}V${bottom}" stroke="#86508a" stroke-width="1.1" stroke-dasharray="5 4"><title>스팀 종료 ${timeLabel(stop)}</title></path>`
  }
  if(!solo)for(const t of records[0]?.plan?.s||[])if(t>from&&t<to)
   svg+=`<path d="M${x(t)} ${top}V${bottom}" stroke="#d0cabc" stroke-dasharray="3 4"/>`
  for(const line of lines)svg+=paths(line,view,y,scales,dynamic)
  if(!solo)for(let i=0;i<records.length;i++){
   const edge=infusionEnd(records[i])
   if(num(edge)&&edge>=from&&edge<=to){
    const xx=x(edge),color=i?'#515c73':'#966030'
    svg+=`<g data-edge="${i}" data-time="${edge}"><title>${i?'비교 · ':''}프리인퓨전 종료 ${timeLabel(edge)}</title><path d="M${xx} ${top}V${bottom}" stroke="${color}" stroke-width="1.1" stroke-dasharray="${i?'2 3':'6 3'}"/><circle cx="${xx}" cy="${i?bottom:top}" r="3" fill="${color}"/></g>`
   }
  }
  svg+='</g>'
  // Label the actual last reading, never the goal or a projected value.
  const weight=lines.find(l=>!l.ref&&l.def.key==='weight')
  if(weight){
   const p=weight.points.at(-1)
   if(num(p?.[3])&&p[0]>=from&&p[0]<=to){
    const xx=x(p[0]),yy=y(p[3],1),atRight=right-xx<68
    dynamic.push({cx:xx,cy:yy},{x:xx+(atRight?-7:7),y:yy<top+16?yy+16:yy-7,'text-anchor':atRight?'end':'start',text:fmt(p[3],' g')})
    svg+='<g class="massReading" fill="'+weight.def.color+'"><circle data-moving r="3.4"/><text data-moving></text></g>'
   }
  }
  if(!lines.length){
   const msg=!records[0]?.points.length?'추출이 시작되면 여기에 표시됩니다':'표시할 항목을 선택하세요'
   svg+=`<rect x="${width/2-95}" y="${height/2-21}" width="190" height="27" rx="6" fill="#fffefa"/>`+label(width/2,height/2-4,msg)
  }
  return {svg:svg+'</svg>',height,top,bottom,y,dynamic}
 }
 // Loading/merging history can replace the arrays without changing their
 // length. A late BLE reading or final pour can also update the last row.
 function trackChanged(t){
  const r=t.r,tail=r?.points?.at(-1)
  return t.points!==r?.points||t.temps!==r?.temps||t.count!==r?.points?.length||
   t.tempCount!==r?.temps?.length||t.mass!==tail?.[3]||t.scale!==tail?.[6]||
   t.hz!==r?.sensorHz||t.steam?.revision!==steamSeries(r)?.revision||
   (r?.seq!=null&&t.archive!==archiveWeight(r))
 }
 function makeView(r,compare,width,large){
  const records=compare?[r,compare]:[r]
  const tracks=records.map(r=>{
   const steam=steamSeries(r),stop=shotEnd(r),tail=r?.points?.at(-1)
   return {r,steam,stop,end:Math.max(stop,steam?.points.at(-1)?.[0]||0),
    points:r?.points,temps:r?.temps,count:r?.points?.length,tempCount:r?.temps?.length,
    mass:tail?.[3],scale:tail?.[6],hz:r?.sensorHz,archive:r?.seq!=null?archiveWeight(r):null}
  })
  const duration=Math.max(...tracks.map(track=>track.end))
  const step=duration>180?30:duration>60?10:duration>15?5:1
  const from=Math.min(0,...tracks.map(track=>Math.floor(track.steam?.spans[0]?.opened||0)))
  const to=Math.max(r===run||!duration?30:5,Math.ceil(duration/step)*step)
  const span=to-from
  // Align time coordinates across the two graphs, even when a line is hidden.
  const narrow=width<350
  const left=r?.mode==='wand'?51:tracks.some(track=>track.steam)?(narrow?84:88):narrow?69:76
  const right=width-(narrow?48:51)
  return {records,tracks,width,span,duration,from,to,left,right,large,
    x:t=>left+(t-from)*(right-left)/span}
 }
 const curveLabel=(d,r)=>d.key!=='weight'?d.name:kind(r)==='brew'?'주입량':
  r?.seq!=null&&!archiveWeight(r).linked?'최종 무게':'추출 무게'
 const groupHTML=(temp,home)=>`
   <section class="curveBlock" data-plot="${temp==='wand'?'steam':temp?'temperature':'extraction'}">
    <div class="curveHead"><h3>${temp==='wand'?'스팀 곡선':temp?'온도 변화':'추출 곡선'}</h3></div>
    <div class="traceArea" ${home?'id="'+(temp?'temperaturePlot':'plot')+'"':''} tabindex="0" role="slider" aria-label="${temp==='wand'?'스팀':temp?'온도':'추출'} 그래프 시점 선택" aria-valuemin="0">
     <div class="drawing"></div><div class="tracePin" hidden></div>
    </div>
    <div class="traceLegend" ${home?'id="'+(temp?'temperatureLegend':'legend')+'"':''}></div>
   </section>`
 const graphButton=(key,label,body)=>`<button type="button" data-tool="${key}" aria-label="${label}" title="${label}">${body}</button>`
 const wide=$('wideTraces')
 $('wideClose').onclick=()=>closeDialog(wide)
 class Panel{
  constructor(owner,solo){
   this.owner=owner
   this.off=new Set()
   this.cursor=null
   this.ref=null
   this.content=document.createElement('div')
   this.content.className='traceContent'
   this.content.innerHTML=`<div class="traceTools">
     <label class="comparePicker"><svg aria-hidden="true" viewBox="0 0 20 20"><path d="M2 13l6-8 4 6 6-4M2 7l5 3 5-5 6 9"/></svg><select aria-label="비교할 추출 기록" data-compare></select></label>
      ${graphButton('wide','그래프 크게 보기','<svg aria-hidden="true" viewBox="0 0 20 20"><path d="M3 8V3h5m4 0h5v5m0 4v5h-5m-4 0H3v-5"/></svg>')}
    </div>
    <div class="shotKeys" hidden></div>
    <div class="piKeys" hidden></div>
    ${solo?groupHTML('wand',false):groupHTML(false,owner.id==='liveTraces')+groupHTML(true,owner.id==='liveTraces')}
    <div class="steamSummary" hidden></div>
    <p class="missingTemp" hidden></p>
    <div class="scrubber"><output></output><input type="range" aria-label="그래프 시점 이동" min="0" step="0.1" value="0"></div>
    <div class="traceHelp"><span>그래프를 눌러 시점을 확인하세요.</span><button type="button" data-tool="all">모두 켜기</button></div>`
   owner.replaceChildren(this.content)
   this.find=sel=>this.content.querySelector(sel)
   this.picker=this.find('[data-compare]')
   this.picker.onchange=async()=>{
    const ref=this.options.get(this.picker.value)||null,rows=neededGraphs(ref)
    if(rows.length){
     const ready=await loadGraphs(rows)
     if(this.options.get(this.picker.value)!==ref)return
     if(!ready){this.picker.value='';this.ref=null;this.draw();return}
    }
    this.ref=ref
    this.cursor=null;this.draw()
   }
   this.scrub=this.find('.scrubber input')
   this.scrub.oninput=()=>this.inspect(+this.scrub.value)
   // Tapping the already rightmost thumb doesn't fire input on Safari.
   this.scrub.onpointerup=()=>{
    if(+this.scrub.value===+this.scrub.max)this.inspect(this.view.duration)
   }
   this.scrub.onkeydown=e=>{
    if(e.key==='End'){e.preventDefault();this.inspect(this.view.duration)}
    else if(e.key==='Escape'){e.preventDefault();this.inspect(null)}
   }
   this.content.onclick=e=>{
    const button=e.target.closest('button')
    if(!button)return
    const {tool,trace,edge}=button.dataset
    if(tool==='wide')this.expand()
    if(tool==='uncompare'){this.picker.value='';this.picker.onchange()}
    if(tool==='all'){this.off.clear();remember();this.draw()}
    if(edge!=null)this.inspect(+edge,true)
    if(trace){
     if(this.off.has(trace))this.off.delete(trace)
     else this.off.add(trace)
     remember();this.draw()
    }
   }
   this.blocks=Array.from(this.content.querySelectorAll('.curveBlock'),(el,i)=>{
    const area=el.querySelector('.traceArea')
    const block={el,area,temp:solo?'wand':i===1,draw:el.querySelector('.drawing'),legend:el.querySelector('.traceLegend'),
     pin:el.querySelector('.tracePin')}
    this.listen(area)
    return block
   })
  }
  listen(area){
   let pointer=null
   const at=e=>{
    const {from,span,left,right,width}=this.view
    const rect=area.getBoundingClientRect()
    const px=(e.clientX-rect.left)*width/rect.width
    this.inspect(from+span*(px-left)/(right-left))
   }
   area.onpointerdown=e=>{
    if(!e.isPrimary||e.button!==0||!this.view.duration)return
    pointer=e.pointerId;area.setPointerCapture(pointer);at(e)
   }
   area.onpointermove=e=>{if(pointer===e.pointerId)at(e)}
   area.onlostpointercapture=area.onpointercancel=()=>{pointer=null}
   area.onkeydown=e=>{
    const n=this.cursor??this.view.from,step=e.shiftKey?1:.1
    switch(e.key){
     case 'ArrowLeft': case 'ArrowDown':this.inspect(n-step);break
     case 'ArrowRight': case 'ArrowUp':this.inspect(n+step);break
     case 'Home':this.inspect(this.view.from);break
     case 'End':this.inspect(this.view.duration);break
     case 'Escape':if(this.cursor==null)return;this.inspect(null);break
     default:return
    }
    e.preventDefault()
   }
  }
  expand(){
   if(wide.open||!this.r)return
   const open=this.find('[data-tool=wide]')
   this.owner.style.minHeight=this.owner.offsetHeight+'px'
   $('wideView').append(this.content)
   text('wideTitle',this.r.mode==='wand'?'스팀 분석':this.r.name+' · 추출 분석')
   open.hidden=true
   wide.onclose=()=>{
    this.owner.append(this.content)
    this.owner.style.minHeight=''
    open.hidden=false
    if(this.owner.isConnected){this.draw();open.focus({preventScroll:true})}
   }
   showDialog(wide)
   machineControls()
   this.draw()
  }
  setRecord(r){
   const changed=this.r!==r
   this.off=visibility[kind(r)]
   if(changed){
    if(r&&this.ref&&kind(r)!==kind(this.ref))this.ref=null
    this.r=r;this.cursor=null
   }
   // Keep a reference by identity while background history pages arrive.
   // Avoid rebuilding an open native picker on every live tick.
   const options=r?.mode==='wand'?[]:[...history,...cloud].filter(v=>v!==r&&(v.points?.length||graphHeads.get(v)?.n)&&kind(v)===kind(r))
   const pin=referenceFor(r)
   if(pin){
    for(let i=options.length-1;i>=0;i--)if(sameShotKey(options[i],pin))options.splice(i,1)
    options.unshift(pin)
   }
   const pinChanged=this.pin!==pin
   if(this.owner.id==='liveTraces'&&pin&&(changed||pinChanged))this.ref=pin
   this.pin=pin
   const listChanged=changed||pinChanged||options.length!==this.choices?.length||options.some((v,j)=>v!==this.choices[j]||v.name!==this.choiceNames[j])
   if(listChanged){
    this.choiceNames=options.map(v=>v.name)
    this.choices=options
    this.options=new Map(options.map((row,j)=>[String(j),row]))
    const name=options.length?'이전 기록과 비교':'비교할 기록 없음'
    this.picker.innerHTML='<option value="">'+name+'</option>'+options.map((v,j)=>
     '<option value="'+j+'">'+esc((v===pin?'★ 기준 · ':'')+v.name+' · '+title(v)+' · '+timeLabel(end(v)))+'</option>').join('')
    this.picker.disabled=!options.length
    const i=options.indexOf(this.ref)
    if(i<0)this.ref=null
    this.picker.value=i<0?'':String(i)
   }
   const signature=[this.content.clientWidth,r===run,r?.piEnd,r?.piSamples,
    r===run?live?.phase:0,r?.end,...this.off].join('|')
   if(listChanged||signature!==this.signature||this.view.tracks.some(trackChanged))this.draw()
   this.signature=signature
  }
  draw(){
   const r=this.r,ref=r&&this.ref,large=this.content.parentElement===$('wideView')
   this.owner._comparison=ref
   const width=Math.max(200,this.content.clientWidth)
   const v=this.view=makeView(r,ref,width,large)
   const hasData=!!r?.points.length
   const solo=r?.mode==='wand',series=v.tracks[0].steam
   this.content.classList.toggle('steamSolo',solo)
   setHidden(this.find('.comparePicker'),solo)
   setHidden(this.find('.traceTools'),!hasData)
   const summary=this.find('.steamSummary')
   setHidden(summary,solo||!series)
   htmlEl(summary,summary.hidden?'':series.spans.map(w=>steamSummary(w.source,false)).join(''))
   const key=this.find('.shotKeys')
   setHidden(key,!ref)
   if(ref)htmlEl(key,'<span>'+lineKey('#584a39')+(r===run?'실시간':'기준')+' · '+esc(r.name)+'</span><span>'+lineKey('#584a39',true)+'비교 · '+esc(ref.name)+'</span>'+
    '<button type="button" data-tool="uncompare" aria-label="비교 해제">비교 해제</button>')
   const pi=this.find('.piKeys'),tags=[]
   v.records.forEach((row,i)=>{
    const edge=infusionEnd(row)
    const prefix=ref?i?'비교 ':r===run?'실시간 ':'기준 ':''
    if(!num(edge)){
     const note=infusionNote(row,row===run,live?.phase)
     if(note)tags.push(`<span class="${i?'ref':''}">${prefix}${note}</span>`)
    }else{
     const label=prefix+'프리인퓨전 종료 '+(row.piApprox?'약 ':'')+timeLabel(edge)
     tags.push(`<button type="button" data-edge="${edge}" class="${i?'ref':''}">${label}</button>`)
    }
    if(!i&&!solo&&series)for(const j of series.spans.keys()){
     const title=series.spans.length>1?(j+1)+'차 스팀':'스팀'
     tags.push(`<span class="wandDuration">${prefix}${title}<b></b></span>`)
    }
   })
   setHidden(pi,!tags.length);htmlEl(pi,tags.join(''))
   // Keep the buttons focused while the live duration changes. Use the
   // valve clock directly, even for accelerated brewing previews.
   if(!solo&&series)pi.querySelectorAll('.wandDuration b').forEach((el,j)=>{
    const label=timeLabel(steamElapsed(series.spans[j].source)/1000)
    if(el.textContent!==label)el.textContent=label
   })
   const missing=this.find('.missingTemp')
   setAttr(this.scrub,'aria-label',solo?'스팀 그래프 시점 이동':'그래프 시점 이동')
   const gaps=v.records.map((row,i)=>row?.temps?.length?'':ref?i?'비교':'기준':'이')
   setHidden(missing,solo||!hasData||!gaps.some(Boolean))
   if(!missing.hidden)setText(missing,r===run&&!r.temps?.length?'온도 수신 대기 중':gaps.filter(Boolean).join(' · ')+' 기록에는 시간별 온도가 없습니다.')
   for(const block of this.blocks){
    const {temp,el,draw,area,legend}=block
    const sources=[],available=[],lines=[]
    for(const def of solo?soloDefs:defs){
     if(def.temp!==!!temp)continue
     const pair=v.tracks.map((track,i)=>sourceFor(track,def,i))
     if(!pair.some(s=>s.range))continue
     sources.push(pair)
     available.push(def)
    }
    block.sources=sources
    setHidden(el,!!temp&&!available.length)
    block.visible=available
    if(el.hidden){
     htmlEl(draw,'');htmlEl(legend,'')
     block.geometry=block.moving=block.meters=block.ticks=block.buttons=null
     if(block.pin.firstChild)block.pin.replaceChildren()
     continue
    }
    for(let i=v.records.length-1;i>=0;i--){
     for(const pair of sources){
      const line=pair[i]
      if(line.range&&!this.off.has(line.def.key))lines.push(line)
     }
    }
    block.geometry=graphSVG(v,temp,lines,this.owner.id+(temp==='wand'?'-s':temp?'-t':'-p'))
    // Keep the axis, clip paths, comparison series and touch target in
    // place until their structure or scales really change.
    if(draw._view!==block.geometry.svg){
     htmlEl(draw,block.geometry.svg)
     block.moving=draw.querySelectorAll('[data-moving]')
     block.meters=draw.querySelectorAll('[data-meter]')
     block.ticks=draw.querySelectorAll('.timeTicks text')
    }
    block.geometry.dynamic.forEach((values,j)=>{
     const node=block.moving[j],old=node._values
     for(const key in values)if(values[key]!==old?.[key]){
      if(key==='text')setText(node,values[key])
      else node.setAttribute(key,values[key])
     }
     node._values=values
    })
    setAttr(area,'aria-valuemin',v.from)
    setAttr(area,'aria-valuemax',v.duration.toFixed(1))
    setAttr(area,'tabindex',hasData?0:-1)
    const markup=available.map(d=>`<button type="button" data-trace="${d.key}" aria-pressed="true" style="--tone:${d.color}">
     <span>${lineKey(d.color,d.target||d.key==='scale')}${curveLabel(d,r)}</span><b></b><small></small></button>`).join('')
    htmlEl(legend,markup)
    block.buttons=[...legend.children]
    block.buttons.forEach((btn,j)=>setAttr(btn,'aria-pressed',String(!this.off.has(available[j].key))))
   }
   setDisabled(this.find('[data-tool=all]'),!this.blocks.some(b=>b.visible.some(d=>this.off.has(d.key))))
   setAttr(this.scrub,'min',v.from)
   // A steam valve edge or brew sample may fall between 100 ms ticks.
   setAttr(this.scrub,'max',Math.ceil(v.duration*10)/10)
   setHidden(this.find('.traceHelp'),!hasData)
   setText(this.find('.traceHelp span'),this.find('[data-gap]')?
    '옅은 점선은 측정값이 없는 구간을 이은 선입니다.':'그래프를 눌러 시점을 확인하세요.')
   setHidden(this.find('.scrubber'),!hasData)
   this.renderCursor()
  }
  inspect(t,exact=false){
   const {duration}=this.view
   this.atEnd=t!=null&&!exact&&t>=duration
   const next=t==null?null:this.atEnd?duration:clamp(exact?t:Math.round(t*10)/10,this.view.from,duration)
   // Several pointer events can map to a single 100 ms sample.
   if(next===this.cursor)return
   this.cursor=next
   this.renderCursor()
  }
  renderCursor(){
   const v=this.view,ref=v.records[1],chosen=this.cursor!=null,running=this.r===run||v.tracks[0].steam?.active
   // When following the machine, compare at its current time, not at the
   // saved shot's end. When reviewing two completed shots show both finals.
   // A selected endpoint stays visible and follows new samples. An
   // untouched live graph still follows silently, and Escape clears a pin.
   if(chosen&&this.atEnd)this.cursor=v.duration
   const t=this.cursor??(running?v.tracks[0].end:v.duration)
   const focusLabel=chosen?timeLabel(t):running?'실시간 '+timeLabel(t):ref?'각 종료값':'마지막 값'
   setText(this.find('.scrubber output'),focusLabel)
   this.scrub.value=t===v.duration?this.scrub.max:t
   setAttr(this.scrub,'aria-valuetext',timeLabel(t))
   this.content.classList.toggle('comparing',!!ref)
   for(const block of this.blocks){
    if(block.el.hidden)continue
    const {area,pin,buttons,geometry:g,visible}=block
    if(chosen&&!pin.firstElementChild)pin.append(document.createElement('strong'))
    let markers=0
    const readings=[],levels={}
    setAttr(area,'aria-valuenow',t.toFixed(1))
    buttons.forEach((btn,i)=>{
     const d=visible[i]
     block.sources[i].forEach((source,idx)=>{
      const row=source.track.r
      const sample=nearest(source,chosen||idx&&running?t:source.target)
      const value=sample?.[d.col]
      const str=fmt(value,' '+d.unit,d.digits)
      const label=idx?btn.lastElementChild:btn.children[1]
      const valueLabel=idx?'비교 '+str:str
      setText(label,valueLabel)
      setAttr(label,'title',sample?'측정 '+timeLabel(sample[0]):'해당 시점에 측정값 없음')
      if(!this.off.has(d.key)&&sample){
       if(!idx)levels[d.key]=value
       readings.push((idx?'비교 ':'')+curveLabel(d,row)+' '+str)
       if(chosen){
        // Keep existing markers while scrubbing. Reuse a node after a
        // missing sample only after updating its source and its color.
        const marker=pin.children[++markers]||pin.appendChild(document.createElement('i'))
        marker.classList.toggle('ref',!!idx)
        if(marker._tone!==d.color){
         marker.style.setProperty('--tone',d.color)
         marker._tone=d.color
        }
        const top=(g.y(value,d.axis)-g.top)/(g.bottom-g.top)*100
        if(marker._top!==top){marker.style.top=top+'%';marker._top=top}
       }
      }
     })
    })
    setAttr(area,'aria-valuetext',[focusLabel,...readings].join(', '))
    // Use the exact same sample as the legend. Never show a comparison
    // reading in a gap, or rebuild the plot while scrubbing.
    for(const meter of block.meters){
     const value=levels[meter.dataset.series]
     const pos=num(value)?g.y(value,+meter.dataset.meter).toFixed(1):null
     if(meter._pos===pos)continue
     meter._pos=pos
     setAttr(meter,'visibility',pos===null?'hidden':'visible')
     if(pos!==null){
      meter.firstElementChild.setAttribute('y2',pos)
      meter.lastElementChild.setAttribute('cy',pos)
     }
    }
    // Keep the cursor badge from obscuring half a time label on phones.
    const x=v.x(t)
    for(const tick of block.ticks){
     const near=chosen&&Math.abs(Number(tick.getAttribute('x'))-x)<42
     if(near!==!!tick._near){tick.style.visibility=near?'hidden':'';tick._near=near}
    }
    setHidden(pin,!chosen)
    if(chosen){
     pin.style.left=x/v.width*100+'%'
     pin.style.top=g.top/g.height*100+'%'
     pin.style.height=(g.bottom-g.top)/g.height*100+'%'
     while(pin.childElementCount>markers+1)pin.lastElementChild.remove()
     setText(pin.firstElementChild,focusLabel)
    }
   }
  }
 }
 function htmlEl(el,markup){
  if(el._view!==markup){el.innerHTML=markup;el._view=markup}
 }
 return (owner,r)=>{
  const panel=owner._traces??=new Panel(owner,r?.mode==='wand')
  panel.setRecord(r)
 }
})()

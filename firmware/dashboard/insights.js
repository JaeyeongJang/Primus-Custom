// Local-only review. No machine writes or additions to the ONDO payload.
const reviewCache=new WeakMap()
function shotStats(r){
 const pts=r.points||[],o=r.outcome,last=pts.at(-1)?.[0]
 const stamp=[pts.length,last,pts.at(-1)?.[3],r.duration,r.piEnd,r.temps?.length,o?.status,o?.stop_ms,o?.stop_g,o?.settled_g,r.drop_ms,r.final].join('/')
 const old=reviewCache.get(r)
 if(old?.stamp===stamp)return old.stats
 const duration=o?.stop_ms>0?o.stop_ms/1000:r.duration||last
 const stats={duration_s:duration??null,final_g:o?stableWeight(o):r.seq!=null?r.final||null:pts.at(-1)?.[3]??null,
  first_drop_s:r.drop_ms>0?r.drop_ms/1000:null,runoff_g:difference(stableWeight(o),o?.stop_g,2),
  peak_bar:null,first_pressure_target_s:null,first_pressure_target_bar:null,gaps:[]}
 let lo=Infinity,hi=-Infinity
 for(const [t,c] of r.temps||[])if(num(c)&&c>0&&t<=duration){lo=Math.min(lo,c);hi=Math.max(hi,c)}
 stats.boiler_span_c=hi>=lo?hi-lo:null
 const sums={},times={}
 function add(k,val,dt){
  sums[k]=(sums[k]||0)+val*dt
  times[k]=(times[k]||0)+dt
 }
 // Without the controller drop event, show a separate, explicitly
 // labelled scale threshold. A flow estimate is not a scale reading.
 if(r.mode!=='brew'&&stats.first_drop_s==null){
  const base=pts.find(p=>num(p[6]))
  if(base&&base[0]<=1&&Math.abs(base[6])<=.3){
   const hit=pts.find((p,i)=>p[0]<=duration&&p[6]>=.5&&pts[i+1]?.[6]>=.5&&
    pts[i+1][0]-p[0]<=.6&&pts[i+1][0]<=duration)
   if(hit)stats.scale_half_g_s=hit[0]
  }
 }
 const start=infusionEnd(r)||0
 for(let i=0;i<pts.length;i++){
  const p=pts[i],q=pts[i-1],t=p[0]
  if(t>duration)break
  if(num(p[1]))stats.peak_bar=Math.max(stats.peak_bar??p[1],p[1])
  if(t>=start&&p[4]>=1&&num(p[1])&&stats.first_pressure_target_s==null&&Math.abs(p[1]-p[4])<=.3){
   stats.first_pressure_target_s=t;stats.first_pressure_target_bar=p[4]
  }
  if(!q)continue
  const dt=t-q[0]
  if(dt<=0)continue
  if(dt>2){
   if(stats.gaps.length<20)stats.gaps.push([q[0],t])
   continue
  }
  for(const j of [1,2]){
   if(!num(p[j])||!num(q[j]))continue
   const value=(p[j]+q[j])/2
   if(p[j+3]>0&&q[j+3]>0)add(j===1?'pressure_mae_bar':'flow_mae_ml_s',
    (Math.abs(p[j]-p[j+3])+Math.abs(q[j]-q[j+3]))/2,dt)
   if(j===2)add('mean_ml_s',value,dt)
   const dtEnd=t-Math.max(q[0],duration-1.5)
   if(dtEnd>0)add(j===1?'tail_bar':'tail_ml_s',value,dtEnd)
   if(j===2&&duration-start>=6){
    const mid=start+(duration-start)/3,end=start+2*(duration-start)/3
    const a=Math.min(t,end)-Math.max(q[0],mid),b=t-Math.max(q[0],end)
    if(a>0)add('middle',value,a)
    if(b>0)add('late',value,b)
   }
  }
 }
 for(const k of ['mean_ml_s','pressure_mae_bar','flow_mae_ml_s','tail_bar','tail_ml_s'])
  stats[k]=times[k]>=(k.startsWith('tail') ? .7 : .1)?+(sums[k]/times[k]).toFixed(3):null
 const middle=sums.middle/times.middle
 stats.late_flow_change_pct=middle>.1&&times.middle>(duration-start)*.25&&times.late>(duration-start)*.25?
  Math.round((sums.late/times.late/middle-1)*100):null
 reviewCache.set(r,{stamp,stats})
 return stats
}
function methodsFor(r){
 const h=graphHeads.get(r)
 if(!r.points&&h?.methods)return h.methods
 const flags=shotMethods(r)
 if(!flags.length&&isSmart(r))return ['smart']
 if(!flags.length&&r.points?.length&&(r.originalName??r.name)==='패들 추출')
  return [recordKind(r)?'paddle_flow':'paddle_pressure']
 if(!flags.length&&(r.profile_revisions?.length||r.seq!=null&&r.name&&r.name!=='패들 추출'))return ['profile']
 return flags
}
function tailExample(r){
 const o=r.outcome
 if(r.mode!=='espresso'||r.checkpoint||r.partial||r.drivePartial||r.driveTotal>r.drive?.length||!num(stableWeight(o))||
   !num(o.stop_g)||o.stop_g<3||o.scale_diag?.issue||!(o.stop_ms>=5000))return null
 const a=shotStats(r)
 if(!num(a.tail_bar)||!num(a.tail_ml_s)||a.runoff_g<0||a.runoff_g>6||a.gaps.length)return null
 return {bar:a.tail_bar,flow:a.tail_ml_s,g:a.runoff_g,method:methodsFor(r).at(-1)}
}
// Freeze the estimate at pump stop, before observing this shot's runoff.
// Restrict the training data to earlier local, settled, comparable shots.
function predictTail(r){
 if(r.mode!=='espresso'||r.partial||r.drivePartial||!num(r.outcome?.stop_g)||r.outcome.stop_g<3||
   !(r.outcome.stop_ms>=5000)||r.outcome.scale_diag?.issue||r.driveTotal>r.drive?.length||r.tailForecast||r.outcome.status!=='pending')return
 const a=shotStats(r),method=methodsFor(r).at(-1)
 if(!num(a.tail_bar)||!num(a.tail_ml_s)||!method||a.gaps.length)return
 const samples=[]
 for(const prev of history){
  if(prev.time>=r.time||prev===r||shotId(r)&&shotId(r)===shotId(prev))continue
  const x=prev.points?tailExample(prev):graphHeads.get(prev)?.tail
  if(!x||x.method!==method)continue
  const distance=Math.hypot((a.tail_bar-x.bar)/2,a.tail_ml_s-x.flow)
  if(distance<=2)samples.push({g:x.g,w:1/(1+distance*distance)})
 }
 const prior=samples.slice(0,8)
 const estimate=prior.length>=3?+(prior.reduce((n,x)=>n+x.w*x.g,0)/prior.reduce((n,x)=>n+x.w,0)).toFixed(2):null
 r.tailForecast={v:1,count:prior.length,estimated_g:estimate}
}
function tailReport(r){
 const a=shotStats(r),f=r.tailForecast
 const predicted=f?.estimated_g
 return {training_count:f?.count??null,estimated_g:predicted??null,observed_g:a.runoff_g,
  error_g:difference(a.runoff_g,predicted),controller_estimated_g:r.outcome?.predicted_extra_g??null}
}
function qualityReport(r){
 const c=r.connection,o=r.outcome,expected=r.driveTotal,actual=r.drive?.length||0
 const delays=Array.isArray(r.pollDelays)?r.pollDelays:[]
 const longest=delays.reduce((best,event)=>event?.gap_ms>(best?.gap_ms||0)?event:best,null)
 const stale=r.diagnostics?.find(d=>d[2]>=1000)
 const sensorGap=r.drive?.find(d=>d[12]===1||d[13]===0)
 return {expected:expected??null,received:expected>0?actual:null,
  coverage_pct:expected>0?Math.min(100,Math.floor(1000*actual/expected)/10):null,
  missed:expected>0?Math.max(0,expected-actual):c?.missing??null,recovered:c?.recovered??null,
  peak_ms:c?.max_response_ms??c?.peak_ms??null,reconnects:c?.reconnects??null,failed:c?.failed_polls??null,
  max_poll_gap_ms:longest?.gap_ms??null,gap_at_s:longest?.at_s??null,
  scale_stale_at_s:stale?stale[0]/1000:null,sensor_issue_at_s:sensorGap?sensorGap[0]/1000:null,
  scale_issue:o?.scale_diag?.issue??null,issue_ms:o?.scale_diag?.issue_ms??null,gaps:shotStats(r).gaps}
}
// End screens are refreshed on every live poll, even after the graph
// stops changing. Keep the generated report until its inputs change.
const reportCache=new WeakMap()
function reportHTML(r){
 if(!r?.points?.length)return ''
 const a=shotStats(r),ref=referenceFor(r),prev=reportCache.get(r)
 const stamp=[ref?.name,r.partial,r.drivePartial,r.driveTotal,r.drive?.length,r.diagnostics?.length,
  r.pollDelays?.length,r.outcome?.scale_diag?.issue,r.tailForecast?.estimated_g].join('|')
 if(prev?.a===a&&prev.ref===ref&&prev.stamp===stamp&&prev.connection===r.connection)return prev.html
 const html=reviewDetails(r,a,ref)
 reportCache.set(r,{a,ref,stamp,connection:r.connection,html})
 return html
}
function reviewDetails(r,a,ref){
 const f=tailReport(r),q=qualityReport(r)
 const brew=r.mode==='brew',machine=r.seq!=null
 const notes=[]
 if(num(a.first_pressure_target_s))notes.push(['첫 목표 도달 (±0.3 bar)',fmt(a.first_pressure_target_s,'초')+' · '+fmt(a.first_pressure_target_bar,' bar')])
 if(!brew)notes.push(num(a.scale_half_g_s)?['저울 0.5 g 도달',fmt(a.scale_half_g_s,'초')]:['첫 방울',fmt(a.first_drop_s,'초')],['최고 압력',fmt(a.peak_bar,' bar',2)])
 if(num(a.pressure_mae_bar))notes.push(['압력 평균 절대 오차',fmt(a.pressure_mae_bar,' bar',2)])
 if(num(a.flow_mae_ml_s))notes.push(['유량 평균 절대 오차',fmt(a.flow_mae_ml_s,' mL/s',2)])
 notes.push(['평균 유량',fmt(a.mean_ml_s,' mL/s',2)])
 if(!brew)notes.push(['중반 대비 후반 유량',signed(a.late_flow_change_pct,'%',0)])
 if(num(a.boiler_span_c))notes.push(['보일러 최고·최저 온도 차이',fmt(a.boiler_span_c,' °C')])
 if(r.outcome&&!brew){
  notes.push(['정지 후 무게 변화',fmt(f.observed_g,' g',2)])
  if(num(f.controller_estimated_g))notes.push(['머신 예상 잔여량',fmt(f.controller_estimated_g,' g',2)],['머신 예측 오차',signed(difference(f.observed_g,f.controller_estimated_g),'g',2)])
  if(r.tailForecast)notes.push(['비교 예측 · 펌프 제어 미적용',num(f.estimated_g)?fmt(f.estimated_g,' g',2)+' · 이전 '+f.training_count+'건':'유사 기록 '+f.training_count+' / 3건'],
   ['실제 변화 − 비교 예측',signed(f.error_g,'g',2)])
 }
 const partial=r.partial||r.drivePartial||q.gaps.length||q.missed>0
 let tip=partial?'누락 구간이 있어 측정된 구간만 분석했어요.':!brew&&a.late_flow_change_pct>=30?
  '후반 유량이 중반보다 빨라졌어요. 목표 곡선과 패들 조작 구간을 함께 확인하세요.':
  a.pressure_mae_bar>=1?'목표와 실제 압력 차이가 평균 1 bar 이상이에요. 압력 상승 구간을 확인하세요.':''
 const diff=ref&&comparisonHTML(a,ref,brew)
 const quality=[]
 if(q.expected>0)quality.push(['제어 기록 수신율',fmt(q.coverage_pct,'%',1)+' · '+q.received+' / '+q.expected],['미수신 · 복구',q.missed+'개 · '+fmt(q.recovered,'개',0)])
 if(r.connection)quality.push(['최대 응답 지연',fmt(q.peak_ms,' ms',0)],['재연결 · 조회 실패',fmt(q.reconnects,'회',0)+' · '+fmt(q.failed,'회',0)])
 if(q.max_poll_gap_ms>=1000)quality.push(['가장 긴 수신 간격',fmt(q.max_poll_gap_ms/1000,'초',2)+' · '+fmt(q.gap_at_s,'초 지점')])
 if(num(q.scale_stale_at_s))quality.push(['저울값 1초 이상 지연',fmt(q.scale_stale_at_s,'초 지점')])
 if(num(q.sensor_issue_at_s))quality.push(['압력 센서 지연 또는 보드 연결 이상',fmt(q.sensor_issue_at_s,'초 지점')])
 if(q.gaps.length)quality.push(['측정 간격 2초 초과',q.gaps.map(([a,b])=>fmt(a)+'–'+fmt(b,'초')).join(', ')])
 if(r.outcome?.status==='scale_lost')quality.push(['저울 이상',scaleIssueText(r.outcome)+(num(q.issue_ms)?' · 정지 후 '+fmt(q.issue_ms/1000,'초',2):'')])
 const label=brew?'브루잉':isSmart(r)?'스마트':methodsFor(r).some(x=>x.startsWith('paddle'))?'패들':'에스프레소'
 return '<div class="shotReports">'+(diff||'')+'<details><summary>'+label+' 추출 분석 · '+fmt(a.mean_ml_s,' mL/s',2)+'</summary>'+rows(notes)+(tip?'<p>'+tip+'</p>':'')+'</details>'+
  '<details><summary>기록 품질 · '+(partial?'일부 누락':q.expected>0?fmt(q.coverage_pct,'%',1):'수신율 미상')+'</summary>'+
  rows(quality)+(!quality.length?'<p>'+(machine?'머신 원본에는 브라우저 연결 진단이 없습니다.':'이 기록에 연결 진단이 없습니다.')+'</p>':'')+'</details></div>'
}

const pins=new Map(),pinModes=['espresso','brew']
const pinMode=r=>r.mode==='brew'?'brew':'espresso'
const sameShotKey=(a,b)=>!!a&&!!b&&ondo.recordKey(a)===ondo.recordKey(b)
const isPinned=r=>sameShotKey(r,pins.get(pinMode(r)))
function referenceFor(r){
 if(!r||r.mode==='wand'||isPinned(r))return null
 return pins.get(pinMode(r))||null
}
function restorePins(items){
 pins.clear()
 for(const mode of pinModes){
  const saved=items.get('baseline:'+mode)
  if(owner&&saved?.owner===owner&&validGraph(saved.shot,'shot')&&saved.shot.points.length&&pinMode(saved.shot)===mode)
   pins.set(mode,saved.shot)
 }
}
function pinButton(r){
 if(!r.points?.length||r.points.length<r.n||r.checkpoint||r.outcome?.status==='pending')return ''
 const active=isPinned(r),label=active?'기준 해제':'기준으로 지정'
 return '<button id="pinShot" aria-pressed="'+active+'" aria-label="'+label+'" title="'+label+'">'+
  (active?'★ 기준 추출':'☆ 기준 지정')+'</button>'
}
async function togglePin(r){
 const mode=pinMode(r),key='baseline:'+mode,on=!isPinned(r)
 try{
  if(!dbAvailable()||erasing)throw Error()
  const shot=on?structuredClone(r):null
  await transaction((s,t)=>{
   s.get('owner').onsuccess=e=>{if(e.target.result!==owner)t.abort()}
   if(on)s.put({owner,shot},key)
   else s.delete(key)
  })
  if(on)pins.set(mode,shot)
  else pins.delete(mode)
  $('record')._record=null
  render()
  text('saved',(mode==='brew'?'브루잉':'에스프레소')+' 기준 추출을 '+(on?'저장했어요.':'해제했어요.'))
 }catch{text('saved','기준 추출을 저장하지 못했어요. 브라우저 저장 공간을 확인하세요.')}
}
function editPin(s,entry,change,id){
 change.shotKey=id
 const key='baseline:'+pinMode(entry)
 s.get(key).onsuccess=e=>{
  const saved=e.target.result
  if(saved?.owner!==owner||ondo.recordKey(saved.shot)!==id)return
  if(!change.name)return s.delete(key)
  saved.shot.originalName??=saved.shot.name
  saved.shot.name=change.name
  s.put(saved,key)
 }
}
function comparisonHTML(a,ref,brew){
 // Keep the table arithmetic consistent with the precision of each row.
 const delta=(x,y,d)=>num(x)&&num(y)?difference(+x.toFixed(d),+y.toFixed(d),d):null
 const base=shotStats(ref)
 const fields=[['duration_s','시간','s'],['final_g',brew?'주입량':'무게','g'],['mean_ml_s','평균 유량','mL/s',2]]
 if(!brew)fields.push(['first_drop_s','첫 방울','s'],['peak_bar','최고 압력','bar',2],['runoff_g','잔여량','g',2])
 return '<details open><summary>★ 기준 비교 · '+esc(ref.name)+'</summary><table><thead><tr><th>항목</th><th>기준</th><th>이번</th><th>차이</th></tr></thead><tbody>'+
  fields.filter(([k])=>num(a[k])||num(base[k])).map(([k,label,u,d=1])=>'<tr><th>'+label+' ('+u+')</th><td>'+fmt(base[k],'',d)+'</td><td>'+fmt(a[k],'',d)+'</td><td>'+signed(delta(a[k],base[k],d),'',d)+'</td></tr>').join('')+'</tbody></table></details>'
}
const statusLabels={sent:'✓ 전송 완료',pending:'◷ 전송 대기',retry:'↻ 재시도 예정',blocked:'! 확인 필요',unknown:'전송 미확인'}
function syncBadge(r){
 const state=ondo.status(r)
 return state==='unknown'?'':'<span class="shotStatus '+state+'">'+statusLabels[state]+'</span>'
}
function updateSendButton(r){
 if(!$('ondoSend')||!r)return
 const state=ondo.status(r)
 setDisabled($('ondoSend'),state!=='unknown')
 text('ondoSend',state==='unknown'?'ondocoffee에 보내기':statusLabels[state])
}
const filterIds=['findShot','methodFilter','dateFilter','steamFilter','syncFilter']
$('findShot').insertAdjacentHTML('beforebegin',icon('search'))
let starsOnly=false
function changeFilter(){
 recIndex=0;selectRecord();render()
}
for(const id of filterIds)$(id).addEventListener('input',changeFilter)
function setStars(value){
 starsOnly=value
 setAttr($('onlyStar'),'aria-pressed',String(value))
 text('onlyStar',(value?'★':'☆')+' 기준 추출만')
 changeFilter()
}
$('onlyStar').onclick=()=>setStars(!starsOnly)
$('clearFilters').onclick=()=>{
 for(const id of filterIds)$(id).value=''
 setStars(false)
}
function localDay(ms){
 if(!num(ms))return ''
 const d=new Date(ms)
 return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
}
let loadingIndex=false
const indexedGraphs=new WeakSet()
function visibleShots(list,machine){
 const [query,method,date,steam,state]=filterIds.map(id=>$(id).value.trim().toLowerCase())
 const filtered=!!(query||method||date||steam||state||starsOnly)
 setHidden($('clearFilters'),!filtered)
 const rows=list.map((r,i)=>({r,i}))
 if(starsOnly)pinModes.forEach((mode,j)=>{
  const r=pins.get(mode)
  if(r&&(r.seq!=null)===machine&&!list.some(v=>sameShotKey(r,v)))rows.push({r,i:-1-j})
 })
 if(!filtered)return rows
 // Upgrade old headers on demand. Never read the entire history on startup.
 if((method||query)&&!loadingIndex){
  const old=history.filter(r=>!r.points&&!graphHeads.get(r)?.methods&&!indexedGraphs.has(r))
  if(old.length){
   loadingIndex=true
   old.forEach(r=>indexedGraphs.add(r))
   loadGraphs(old).then(()=>{loadingIndex=false;render()})
  }
 }
 return rows.filter(({r})=>{
  if(starsOnly&&!isPinned(r)||state&&(ondo.status(r)||'unknown')!==state)return false
  const linked=machine&&r.shot_session?history.find(v=>sameShotKey(r,v)):null
  const sample=linked||r
  if(query&&![r.name,sample.name,sample.originalName,graphHeads.get(sample)?.originalName,r.seq].some(s=>String(s??'').toLowerCase().includes(query)))return false
  if(date&&localDay(sample.time)!==date)return false
  if(method){
   const tags=methodsFor(sample)
   if(method==='unknown'?tags.length:!tags.includes(method))return false
  }
  if(steam){
   const usage=steamForShot(sample).some(showSteamCurve)?'yes':sample.steamUsed??graphHeads.get(sample)?.steamUsed
   if((usage||'unknown')!==steam)return false
  }
  return true
 })
}

const focusKey='primus.autoFocusShot'
try{$('autoFocusShot').checked=localStorage.getItem(focusKey)==='1'}catch{}
$('autoFocusShot').onchange=()=>{
 try{localStorage.setItem(focusKey,$('autoFocusShot').checked?'1':'0')}catch{text('saved','이 브라우저에서 자동 전환 설정을 저장하지 못했어요.')}
}
function setShotFocus(on){
 document.body.classList.toggle('shotFocus',on)
 setAttr($('focusShot'),'aria-pressed',String(on))
 text('focusShot',on?'기본 화면':'추출 화면')
 $(on?'focusShot':'tabs').after($('status'))
 if(on)window.scrollTo(0,0)
}
$('focusShot').onclick=()=>setShotFocus(!document.body.classList.contains('shotFocus'))
function liveReview(current,p,offline){
 if(offline&&document.body.classList.contains('shotFocus'))setShotFocus(false)
 setDisabled($('focusShot'),offline)
 const ref=$('liveTraces')._comparison,items=[]
 if(run&&p&&ref?.points?.length){
  const a=ref.points
  let lo=0,hi=a.length-1
  while(lo<hi){
   const mid=(lo+hi)>>1
   if(a[mid][0]<p[0])lo=mid+1
   else hi=mid
  }
  const q=lo&&p[0]-a[lo-1][0]<a[lo][0]-p[0]?a[lo-1]:a[lo]
  if(Math.abs(p[0]-q[0])<=.5){
   items.push((isPinned(ref)?'★ 기준':'비교')+' 대비')
   for(const [i,u] of [[3,'g'],[1,'bar'],[2,'mL/s']]){
    if(num(p[i])&&num(q[i]))items.push(signed(difference(p[i],q[i]),u))
   }
  }
 }
 setHidden($('pace'),!items.length)
 text('pace',items.join(' · '))
 html('liveReport',current&&!run?reportHTML(current):'')
}

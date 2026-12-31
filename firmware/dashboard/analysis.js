// All comparisons use the controller's goals for this extraction. A saved
// setting, the last plotted point and the gross BLE reading are not outcomes.
const weightStates={pending:'저울 안정 대기 중',no_scale:'저울 측정값 없음',
 cup_moved:'컵 이동 또는 무게 급변',interrupted:'정지 후 측정 중단',unstable:'4초 후에도 무게 미안정'}
function captureContext(r,l){
 const d=l.drive
 if(!d||driveMismatch(r,d)||!!d.brew!==(r.mode==='brew'))return
 if(d.local)r.local_version=d.local
 if(d.smart){r.smart=true;r.name='스마트 추출'}
 if(d.drop_ms>0&&Number.isInteger(d.drop_ms))r.drop_ms=d.drop_ms
 const b=r.mode==='brew',p=b?l.brief:d.profile
 if(!p||!Number.isInteger(p.cur)||!/^[0-9a-f]{8}$/.test(p.rev))return
 const changes=r.profile_revisions??=[],last=changes.at(-1)
 if(!last||last.slot!==p.cur||last.revision!==p.rev){
  const ms=Number.isInteger(l.uptime_ms)&&Number.isInteger(d.origin_ms)?(l.uptime_ms-d.origin_ms)>>>0:null
  changes.push({observed_ms:ms,slot:p.cur,revision:p.rev,name:b?r.name:l.prof})
 }
}
function shotMethods(r){
 const tags=[]
 for(const [,mode] of r.drive||[])if(mode!=='idle'&&mode!==tags.at(-1)&&driveModes.includes(mode))tags.push(mode)
 if(!tags.length&&r.mode==='brew')tags.push('brew')
 if(r.smart&&!tags.includes('smart'))tags.unshift('smart')
 return tags
}
function isSmart(r){
 return r?.mode!=='brew'&&!!(r?.smart||r?.drive?.some(a=>a[1]==='smart')||
  (r?.originalName??r?.name)==='스마트 추출'&&!r.drive?.some(a=>a[1]!=='idle'))
}
const difference=(a,b,digits=2)=>num(a)&&num(b)?Number((a-b).toFixed(digits)):null
function smartAnalysis(r){
 if(!isSmart(r))return null
 const o=r.outcome
 const time=o?.stop_ms>0&&num(o.stop_ms)?o.stop_ms/1000:null
 const stable=stableWeight(o)
 const stop=num(o?.stop_g)?o.stop_g:null
 const seconds=num(o?.target_s)&&o.target_s>0?o.target_s:null
 const grams=num(o?.target_g)&&o.target_g>0?o.target_g:null
 const extra=difference(stable,stop,1)
 return {target_s:seconds,stop_s:time,time_error_s:difference(time,seconds,3),
  target_g:grams,settled_g:stable,weight_error_g:difference(stable,grams,1),
  stop_g:stop,runoff_g:extra,predicted_extra_g:num(o?.predicted_extra_g)?o.predicted_extra_g:null,
  prediction_error_g:difference(extra,o?.predicted_extra_g),
  weight_status:num(stable)?'stable':o?.status==='stable'?'missing':o?.status||'unknown',
  first_drop_s:r.drop_ms>0?r.drop_ms/1000:null,pi_end_s:infusionEnd(r),
  stop_reason:r.end&&r.end!=='추출 종료'?r.end:null}
}
function signed(v,unit,d=1){
 if(!num(v))return '—'
 const rounded=Number(v.toFixed(d))
 return (rounded>0?'+':'')+rounded.toFixed(d)+' '+unit
}
function analysisPanel(r){
 const a=smartAnalysis(r)
 if(!a)return ''
 const status=scaleIssueText(r.outcome)||weightStates[a.weight_status]||'안정 무게 기록 없음'
 const goal=(v,u,d)=>v?'목표 '+fmt(v,' '+u,d):r.outcome?'목표 꺼짐':'목표 정보 없음'
 const score=(title,value,unit,d,delta,base,precision=d)=>'<div><span>'+title+'</span><strong>'+fmt(value,'',d)+
  (num(value)?'<em>'+unit+'</em>':'')+'</strong><small>'+base+'</small>'+
  '<b>'+(num(delta)?signed(delta,unit,precision):'—')+'</b></div>'
 const predicted=a.predicted_extra_g
 const reason=a.stop_reason||'종료 사유 기록 없음'
 const review=smartReview(r,a)
 const notes=[]
 if(num(review.peak_bar))notes.push('최대 압력 '+fmt(review.peak_bar,' bar',1))
 if(num(review.mean_ml_s))notes.push('평균 유량 '+fmt(review.mean_ml_s,' mL/s',2))
 if(review.pressure_limit_s)notes.push('압력 제한 '+fmt(review.pressure_limit_s,' s'))
 if(review.low_flow_s)notes.push('저유량 유지 '+fmt(review.low_flow_s,' s'))
 if(!num(a.settled_g))notes.push(status)
 if(r.drivePartial||r.partial)notes.push('일부 구간 누락')
 if(r.drive?.some(v=>v[1]?.startsWith('paddle_')))notes.push('추출 중 패들 전환')
 if(a.first_drop_s)notes.push('첫 방울 '+fmt(a.first_drop_s,' s',1))
 if(num(a.stop_g))notes.push('정지 시 '+fmt(a.stop_g,' g'))
 const heading='<section class="smartAnalysis" aria-label="스마트 추출 결과">'+
  '<div class="flex"><h3>스마트 추출 결과</h3><b>'+esc(reason)+'</b></div>'
 // Keep the chart's dedicated pre-infusion marker. A legacy capture has
 // no stop clock or stable value, so its last graph point stays separate.
 if(!r.outcome)return heading+'<p>'+esc(['목표 정보 없음',...notes].join(' · '))+'</p></section>'
 return heading+'<div class="outcomeGrid">'+score('펌프 정지',a.stop_s,'s',2,a.time_error_s,goal(a.target_s,'s',0))+
  score('안정 무게',a.settled_g,'g',1,a.weight_error_g,goal(a.target_g,'g',1))+
  score('정지 후 변화',a.runoff_g,'g',1,a.prediction_error_g,num(predicted)?'예상 '+fmt(predicted,' g',2):'예상값 없음',2)+
  '</div>'+
  (notes.length?'<p>'+esc(notes.join(' · '))+'</p>':'')+'<p><strong>'+esc(review.advice)+'</strong></p></section>'
}
// /history contains a compact, optional result only for newly recorded
// smart shots. It never borrows targets from the current machine settings.
function archiveAnalysis(r,page){
 const m=page.smart_result
 if(!m||!r.seq||!Array.isArray(m.finish))return
 const outcome=readFinish(m)
 if(!outcome)return
 r.smart=true
 r.outcome=outcome
 r.end=typeof m.end==='string'?m.end:''
 if(typeof m.local==='string')r.local_version=m.local
 if(m.drop_ms>0)r.drop_ms=m.drop_ms
}
function shotExportInfo(r){
 const analysis=smartAnalysis(r)
 const methods=shotMethods(r)
 return {source:r.seq==null?'browser':'machine',firmware:r.firmware||null,local_version:r.local_version||null,
  methods,extraction_analysis:shotStats(r),quality:qualityReport(r),runoff_review:tailReport(r),profile_revisions:r.profile_revisions||[],
  ...(analysis?{smart_analysis:analysis,smart_review:smartReview(r,analysis)}:{})}
}

// Integrate flow against actual sample times (machine archives can be sparse).
// Treat pressure limiting and low flow as evidence, not a grind measurement.
function smartReview(r,a){
 const rows=r.points||[]
 let peak=null,integral=0,span=0,capped=0,held=0,stages=0
 for(let i=0;i<rows.length;i++){
  const p=rows[i],q=rows[i-1]
  if(num(p[1]))peak=Math.max(peak??p[1],p[1])
  if(!q)continue
  const dt=p[0]-q[0]
  if(dt<=0||dt>1||!num(p[2])||!num(q[2]))continue
  integral+=dt*(q[2]+p[2])/2
  span+=dt
  if(q[9])stages+=dt
  if(q[9]==='pressure_limit')capped+=dt
  if(q[9]==='low_flow_hold')held+=dt
 }
 const mean=span?integral/span:null
 const limited=capped>=2||held>=2
 const mixed=r.drive?.some(p=>p[1]?.startsWith('paddle_'))
 const complete=!mixed&&!r.partial&&!r.drivePartial&&a.stop_s>0&&span>=a.stop_s*.9&&
  !r.drive?.some(p=>p[12]||p[13]===0)
 let advice=''
 if(mixed)advice='패들로 전환한 구간이 있어 분쇄도 판단을 보류했어요.'
 else if(a.weight_status==='pending')advice='저울이 안정되면 결과를 확인할 수 있어요.'
 else if(!complete||!num(a.settled_g))advice='측정이 충분하지 않아 분쇄도 판단을 보류했어요.'
 else if(!a.target_s||!a.target_g)advice='시간과 무게 목표가 모두 있을 때 분쇄도를 분석해요.'
 else if(Math.abs(a.time_error_s)<=1.5&&Math.abs(a.weight_error_g)<=1)
  advice='두 목표에 근접했어요. 현재 분쇄도를 유지해 보세요.'
 else if(stages<span*.8)advice='압력 제한 기록이 충분하지 않아 분쇄도 판단을 보류했어요.'
 else if(a.weight_error_g< -2&&a.time_error_s>=-1.5&&limited&&mean<2&&peak>=6)
  advice='압력에 비해 유량이 적었어요. 도징과 퍽 상태가 같다면 조금 더 굵게 갈아 보세요.'
 else if(a.time_error_s< -3&&a.weight_error_g>=-1&&mean>2&&peak<8&&!limited)
  advice='유량이 높고 목표 무게에 일찍 도달했어요. 채널링을 확인한 뒤 조금 더 가늘게 갈아 보세요.'
 else if(Math.abs(a.prediction_error_g)>1)advice='정지 후 무게 변화가 예상과 달랐어요. 컵과 저울의 안정 상태를 확인해 주세요.'
 else advice='같은 도징과 분쇄도로 한 번 더 추출해 비교해 보세요.'
 return {peak_bar:peak,mean_ml_s:num(mean)?+mean.toFixed(2):null,
  pressure_limit_s:stages?+capped.toFixed(1):null,low_flow_s:stages?+held.toFixed(1):null,advice}
}

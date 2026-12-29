// All comparisons use the controller's goals for this extraction. A saved
// setting, the last plotted point and the gross BLE reading are not outcomes.
const weightStates={pending:'저울 안정 대기 중',no_scale:'저울 측정값 없음',scale_lost:'저울 수신 중단 또는 영점 변경',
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
  r?.name==='스마트 추출'&&!r.drive?.some(a=>a[1]!=='idle'))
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
 const status=weightStates[a.weight_status]||'안정 무게 기록 없음'
 const goal=(v,u,d)=>v?'목표 '+fmt(v,' '+u,d):r.outcome?'목표 꺼짐':'목표 정보 없음'
 const score=(title,value,unit,d,delta,base,precision=d)=>'<div><span>'+title+'</span><strong>'+fmt(value,'',d)+
  (num(value)?'<em>'+unit+'</em>':'')+'</strong><small>'+base+'</small>'+
  '<b>'+(num(delta)?signed(delta,unit,precision):'—')+'</b></div>'
 const predicted=a.predicted_extra_g
 const reason=a.stop_reason||'종료 사유 기록 없음'
 const notes=[]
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
  (notes.length?'<p>'+esc(notes.join(' · '))+'</p>':'')+'</section>'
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
  methods,profile_revisions:r.profile_revisions||[],
  ...(analysis?{smart_analysis:analysis}:{})}
}

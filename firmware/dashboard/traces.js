// Temperatures and BLE readings arrive with /live, at a lower rate than the
// shot buffer. Keep their own timestamps. Do not interpolate missing samples.
function captureTemperature(r,l,t){
 if(!l.link_ok||!num(t)||t<0||r.temps.at(-1)?.[0]>=t)return
 const temp=[l.t_hw,l.t_gp,l.t_st].map(v=>num(v)?v:null)
 if(temp.some(num))r.temps.push([t,...temp])
}
const lastInfusionPoint=new WeakMap()
function captureEspresso(r,l,running){
 const t=(l.hist_n-1)/10
 if(running&&t>=0){
  captureTemperature(r,l,t)
  const point=r.points[l.hist_n-1]
  if(point&&l.link_ok&&num(l.sw))point[6]=l.sw
 }
 // PI counts the fill and soak points. Until the first main point exists,
 // the machine can still be in PI or have stopped without extracting.
 if(Number.isInteger(l.pi_n)){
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
function driveQuery(r){
 return '&drive='+(r?.driveId||0)+'&di='+(r?.driveNext||0)
}
function captureDrive(r,d){
 if(!d||!r||!!d.brew!==(r.mode==='brew'))return
 // The brewing screen can start its countdown before the first pour.
 // Until a fresh session exists the ring still belongs to the last brew.
 if(d.brew&&!r.driveId&&d.running===0)return
 if(!d.ok){r.drivePartial=true;return}
 if(!d.id||!Number.isInteger(d.from)||!Number.isInteger(d.total)||!Array.isArray(d.rows)||
    d.from<0||d.from+d.rows.length>d.total||d.rows.length>48)return
 if(r.driveId&&r.driveId!==d.id){r.drivePartial=true;return}
 if(!r.drive){r.drive=[];r.driveId=d.id;r.driveNext=0}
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
 }
 r.driveNext=Math.max(r.driveNext,d.from+d.rows.length)
 r.driveTotal=d.total
}
function exportShot(r){
 const columns=['s','bar','ml_s','g','target_bar','target_ml_s','scale_g']
 if(r.smart)columns.push('pump_cmd_pct','pressure_cap_bar','smart_stage')
 return {columns,...(r.drive?{driveColumns}:{}),
  temperatureColumns:['s','boiler_c','grouphead_c','steam_c'],
  record:{...r,temps:r.temps||[],piEnd:infusionEnd(r)}}
}

const showTraces=(()=>{
 const defs=[
  ['pressure','압력','bar','#b15d36',1,0,2],
  ['flow','유량','mL/s','#327895',2,2,2],
  ['weight','추출량','g','#678234',3,1,1],
  ['targetPressure','목표 압력','bar','#844978',4,0,1],
  ['targetFlow','목표 유량','mL/s','#7557a6',5,2,1],
  ['scale','저울','g','#24786e',6,1,1],
  ['boiler','보일러','°C','#c56829',1,0,1],
  ['group','그룹헤드','°C','#187a72',2,0,1],
  ['steam','스팀','°C','#86508a',3,1,1]
 ].map(([key,name,unit,color,col,axis,digits],i)=>({key,name,unit,color,col,axis,digits,
    temp:i>=6,target:i===3||i===4}))
 // Keep visibility by extraction type, across Home, History and reloads.
 const visibility={espresso:new Set(),brew:new Set()}
 try{
  const saved=JSON.parse(localStorage.getItem(curvePreferences))
  for(const k of Object.keys(visibility))if(Array.isArray(saved?.[k]))
   visibility[k]=new Set(saved[k].filter(key=>defs.some(d=>d.key===key)))
 }catch{}
 function remember(){
  try{localStorage.setItem(curvePreferences,JSON.stringify({espresso:[...visibility.espresso],brew:[...visibility.brew]}))}catch{}
 }
 const clamp=(n,min,max)=>Math.max(min,Math.min(max,n))
 const end=r=>r?.points.at(-1)?.[0]||0
 const kind=r=>r?.mode==='brew'?'brew':'espresso'
 const title=r=>r.seq!=null?'머신 #'+r.seq:new Date(r.time).toLocaleString('ko-KR',{
  month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false})
 const columns=(r,d)=>d.temp?r?.temps:r?.points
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
 function nearest(r,d,t){
  const a=columns(r,d)
  if(!a?.length||t>end(r)+.001)return null
  const i=lowerBound(a,t)
  const slow=d.temp||r.mode==='brew'||d.key==='scale'
  const limit=slow ? .75 : r.flags?.length ? .25 : .051
  let best=null,dist=limit+.00001
  // The raw BLE column can be sparse even when the pressure trace is dense.
  for(const delta of [1,-1]){
   for(let j=delta>0?i:i-1;j>=0&&j<a.length;j+=delta){
    const diff=Math.abs(t-a[j][0])
    if(diff>dist)break
    if(num(a[j][d.col])){best=a[j];dist=diff;break}
    if(d.key!=='scale')break
   }
  }
  return best
 }
 // The two temperature axes keep boiler/group detail visible even with the
 // steam boiler on. The current and comparison shots always share each axis.
 function axisRange(lines,axis,temp){
  let lo=Infinity,hi=-Infinity
  for(const {def,points} of lines){
   if(def.axis!==axis)continue
   for(const row of points){
    const v=row[def.col]
    if(num(v)){lo=Math.min(lo,v);hi=Math.max(hi,v)}
   }
  }
  if(!isFinite(lo))return !temp&&!axis&&!lines.length?[0,12]:null
  if(!temp){
   const start=Math.min(0,Math.floor(lo))
   const size=Math.max([3,10,2][axis],(hi-start)/4)
   const step=size<=3?Math.ceil(size):stepSize(size)
   return [start,start+4*step]
  }
  const step=stepSize(Math.max(.5,(hi-lo)*.36))
  const start=Math.floor(((lo+hi)/2-2*step)/step+.5)*step
  return [start,start+4*step]
 }
 function paths(line,view,y){
  const {def:d,points:a,ref}=line,{x,from,to}=view
  let path='',last=null,tip=null
  const first=Math.max(0,lowerBound(a,from)-1),stop=Math.min(a.length,lowerBound(a,to)+1)
  for(let j=first;j<stop;j++){
   const p=a[j],t=p[0],v=p[d.col]
   if(!num(v)){if(d.key!=='scale')last=null;continue}
   const xy=x(t).toFixed(1)+' '+y(v,d.axis).toFixed(1)
   path+=((last==null||t-last>maxGap)?'M':'L')+xy
   last=t
   if(t<=to&&t>=from)tip=xy
  }
  if(!path)return ''
  const dash=ref?(d.target?'4 4 1 4':'6 4'):d.target?'2 4':''
  return `<path data-line="${d.key}" data-ref="${+ref}" d="${path}" stroke="${d.color}" stroke-width="${ref||d.target?1.6:2.1}" ${dash?'stroke-dasharray="'+dash+'"':''} opacity="${ref ? .72 : 1}" fill="none" stroke-linejoin="round" stroke-linecap="round"/>`+
   (tip&&!ref&&!d.target?'<circle cx="'+tip.split(' ')[0]+'" cy="'+tip.split(' ')[1]+'" r="2.8" fill="'+d.color+'" stroke="#fffefa" stroke-width="1"/>':'')
 }
 function graphSVG(view,temp,lines,uid){
  const {width,from,to,x,left,right,records,span}=view
  const tall=view.large&&width>570
  const height=temp?(tall?220:164):tall?304:width<470?204:230
  const top=12,bottom=height-26
  // Pressure and flow have distinct scales and units. Boiler and group
  // intentionally share a Celsius scale so their difference stays meaningful.
  const scales=[0,1,2].map(i=>axisRange(lines,i,temp))
  const axes=scales.map((range,axis)=>{
   if(!range)return null
   const group=defs.filter(d=>d.temp===temp&&d.axis===axis&&lines.some(l=>l.def===d))
   const primary=group[0]
   const x=axis===1?right+6:left-7-(axis===0&&scales[2]?(width<350?27:31):0)
   return {range,group,x,axis,primary}
  }).filter(Boolean)
  const y=(v,i)=>{
   const range=scales[i]
   return bottom-(v-range[0])/(range[1]-range[0])*(bottom-top)
  }
  const label=(a,b,t,align='middle')=>`<text x="${a}" y="${b}" text-anchor="${align}">${esc(t)}</text>`
  const clip='clip-'+uid
  let svg=`<svg class="traceSvg" viewBox="0 0 ${width} ${height}" role="img" aria-label="${temp?'시간별 온도':'시간별 추출'} 그래프">
   <defs><clipPath id="${clip}"><rect x="${left-1}" y="${top-3}" width="${right-left+2}" height="${bottom-top+6}"/></clipPath></defs>`
  const pi=infusionEnd(records[0])
  if(num(pi)&&pi>from)svg+=`<rect x="${left}" y="${top}" width="${x(Math.min(pi,to))-left}" height="${bottom-top}" fill="#f5ede2"/>`
  for(let j=0;j<=4;j++){
   const yy=bottom-j*(bottom-top)/4
   svg+=`<path d="M${left} ${yy}H${right}" stroke="#e2dfd5" ${j?'stroke-dasharray="4 4"':''}/>`
   for(const {range,x,axis,primary} of axes){
    const tick=range[0]+j*(range[1]-range[0])/4
    svg+=`<g data-axis="${primary?.key||'idle'}" fill="${primary?.color||'currentColor'}">`+
     label(x,yy+4,Number(tick.toFixed(2)),axis===1?'start':'end')+'</g>'
   }
  }
  const tick=stepSize(span/Math.max(2,Math.min(8,Math.floor((right-left)/52))))
  svg+='<g class="timeTicks">'
  for(let j=Math.ceil((from-.0001)/tick);j*tick<=to+.0001;j++){
   const t=j*tick
   svg+=label(x(t),bottom+19,to>=120&&tick>=1?clock(t):seconds(t))
  }
  svg+=`</g><g clip-path="url(#${clip})">`
  for(const t of records[0]?.plan?.s||[])if(t>from&&t<to)
   svg+=`<path d="M${x(t)} ${top}V${bottom}" stroke="#d0cabc" stroke-dasharray="3 4"/>`
  for(const line of lines)svg+=paths(line,view,y)
  for(let i=0;i<records.length;i++){
   const edge=infusionEnd(records[i])
   if(num(edge)&&edge>=from&&edge<=to){
    const xx=x(edge),color=i?'#515c73':'#966030'
    svg+=`<g data-edge="${i}" data-time="${edge}"><title>${i?'비교 · ':''}프리인퓨전 종료 ${timeLabel(edge)}</title><path d="M${xx} ${top}V${bottom}" stroke="${color}" stroke-width="1.5" stroke-dasharray="${i?'2 3':'6 3'}"/><circle cx="${xx}" cy="${i?bottom:top}" r="3" fill="${color}"/></g>`
   }
  }
  svg+='</g>'
  if(!lines.length){
   const msg=!records[0]?.points.length?'추출이 시작되면 여기에 표시됩니다':'표시할 항목을 선택하세요'
   svg+=`<rect x="${width/2-95}" y="${height/2-21}" width="190" height="27" rx="6" fill="#fffefa"/>`+label(width/2,height/2-4,msg)
  }
  return {svg:svg+'</svg>',height,top,bottom,y,axes}
 }
 function makeView(r,compare,zoom,center,width,large){
  const records=compare?[r,compare]:[r]
  const duration=Math.max(...records.map(end))
  const step=duration>180?30:duration>60?10:duration>15?5:1
  const full=Math.max(r===run||!duration?30:5,Math.ceil(duration/step)*step)
  const span=full/zoom
  const from=clamp(center-span/2,0,full-span),to=from+span
  const left=width<350?55:64,right=width-(width<350?32:38)
  return {records,width,full,span,duration,from,to,left,right,large,
    x:t=>left+(t-from)*(right-left)/span}
 }
 const curveLabel=(d,r)=>d.key==='weight'&&kind(r)==='brew'?'주입량':d.name
 const groupHTML=(temp,home)=>`
   <section class="curveBlock" data-plot="${temp?'temperature':'extraction'}">
    <div class="curveHead"><h3>${temp?'온도 변화':'추출 곡선'}</h3><small class="axisNote"></small></div>
    <div class="traceArea" ${home?'id="'+(temp?'temperaturePlot':'plot')+'"':''} tabindex="0" role="slider" aria-label="${temp?'온도':'추출'} 그래프 시점 선택" aria-valuemin="0">
     <div class="drawing"></div><div class="tracePin" hidden></div>
    </div>
    <div class="traceLegend" ${home?'id="'+(temp?'temperatureLegend':'legend')+'"':''}></div>
   </section>`
 const zoomButton=(key,label,body)=>`<button type="button" data-tool="${key}" aria-label="${label}" title="${label}">${body}</button>`
 const wide=$('wideTraces')
 $('wideClose').onclick=()=>wide.close()
 class Panel{
  constructor(owner){
   this.owner=owner
   this.off=new Set()
   this.zoom=1
   this.cursor=null
   this.ref=null
   this.content=document.createElement('div')
   this.content.className='traceContent'
   this.content.innerHTML=`<div class="traceTools">
     <label class="comparePicker"><svg aria-hidden="true" viewBox="0 0 20 20"><path d="M2 13l6-8 4 6 6-4M2 7l5 3 5-5 6 9"/></svg><select aria-label="비교할 추출 기록" data-compare></select></label>
     <div class="zoomGroup">
      ${zoomButton('less','축소','−')}<output class="zoomText">1×</output>${zoomButton('more','확대','+')}
      ${zoomButton('fit','전체 구간으로 초기화','전체')}
      ${zoomButton('wide','그래프 크게 보기','<svg aria-hidden="true" viewBox="0 0 20 20"><path d="M3 8V3h5m4 0h5v5m0 4v5h-5m-4 0H3v-5"/></svg>')}
     </div>
    </div>
    <div class="shotKeys" hidden></div>
    <div class="piKeys" hidden></div>
    ${groupHTML(false,owner.id==='liveTraces')}
    ${groupHTML(true,owner.id==='liveTraces')}
    <p class="missingTemp" hidden></p>
    <div class="scrubber"><output></output><input type="range" aria-label="두 그래프의 시점 이동" min="0" step="0.1" value="0">
     ${zoomButton('clear','시점 선택 해제','해제')}</div>
    <div class="traceHelp">그래프를 눌러 시점을 확인하고 범례로 곡선을 켜고 끄세요.<button type="button" data-tool="all">모두 켜기</button></div>`
   owner.replaceChildren(this.content)
   this.find=sel=>this.content.querySelector(sel)
   this.picker=this.find('[data-compare]')
   this.picker.onchange=()=>{
    this.ref=this.options.get(this.picker.value)||null
    this.reset()
   }
   this.scrub=this.find('.scrubber input')
   this.scrub.oninput=()=>this.inspect(+this.scrub.value,true)
   this.content.onclick=e=>{
    const button=e.target.closest('button')
    if(!button)return
    const {tool,trace,edge}=button.dataset
    if(tool==='wide')this.expand()
    if(tool==='fit')this.reset()
    if(tool==='uncompare'){this.picker.value='';this.picker.onchange()}
    if(tool==='clear')this.inspect(null)
    if(tool==='all'){this.off.clear();remember();this.draw()}
    if(tool==='less'||tool==='more')this.magnify(tool==='more'?2:.5)
    if(edge!=null)this.inspect(+edge,true)
    if(trace){
     if(this.off.has(trace))this.off.delete(trace)
     else this.off.add(trace)
     remember();this.draw()
    }
   }
   this.blocks=Array.from(this.content.querySelectorAll('.curveBlock'),(el,i)=>{
    const area=el.querySelector('.traceArea')
    const block={el,area,temp:i===1,draw:el.querySelector('.drawing'),legend:el.querySelector('.traceLegend'),
     pin:el.querySelector('.tracePin'),note:el.querySelector('.axisNote')}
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
     case 'ArrowLeft': case 'ArrowDown':this.inspect(n-step,true);break
     case 'ArrowRight': case 'ArrowUp':this.inspect(n+step,true);break
     case 'Home':this.inspect(0,true);break
     case 'End':this.inspect(this.view.duration,true);break
     case 'Escape':if(this.cursor==null)return;this.inspect(null);break
     case '+': case '=':this.magnify(2);break
     case '-':this.magnify(.5);break
     default:return
    }
    e.preventDefault()
   }
  }
  reset(){
   this.zoom=1;this.center=null;this.cursor=null
   this.draw()
  }
  magnify(ratio){
   this.zoom=clamp(this.zoom*ratio,1,8)
   const {from,span,duration}=this.view
   this.center=this.cursor??Math.min(duration,from+span/2)
   this.draw()
  }
  expand(){
   if(wide.open||!this.r)return
   const open=this.find('[data-tool=wide]')
   this.owner.style.minHeight=this.owner.offsetHeight+'px'
   $('wideView').append(this.content)
   text('wideTitle',this.r.name+' · 추출 분석')
   open.hidden=true
   wide.onclose=()=>{
    this.owner.append(this.content)
    this.owner.style.minHeight=''
    open.hidden=false
    if(this.owner.isConnected){this.draw();open.focus({preventScroll:true})}
   }
   wide.showModal()
   this.draw()
  }
  setRecord(r){
   const changed=this.r!==r
   this.off=visibility[kind(r)]
   if(changed){
    if(r&&this.ref&&kind(r)!==kind(this.ref))this.ref=null
    this.r=r;this.zoom=1;this.cursor=this.center=null
   }
   // Keep a reference by identity while background history pages arrive.
   // Avoid rebuilding an open native picker on every live tick.
   const options=[...history,...cloud].filter(v=>v!==r&&v.points?.length&&kind(v)===kind(r))
   const listChanged=changed||options.length!==this.choices?.length||options.some((v,j)=>v!==this.choices[j])
   if(listChanged){
    this.choices=options
    this.options=new Map(options.map((row,j)=>[String(j),row]))
    const name=options.length?'이전 기록과 비교':'비교할 기록 없음'
    this.picker.innerHTML='<option value="">'+name+'</option>'+options.map((v,j)=>
     '<option value="'+j+'">'+esc(v.name+' · '+title(v)+' · '+timeLabel(end(v)))+'</option>').join('')
    this.picker.disabled=!options.length
    const i=options.indexOf(this.ref)
    if(i<0)this.ref=null
    this.picker.value=i<0?'':String(i)
   }
   const signature=[this.content.clientWidth,r?.points.length,r?.temps?.length,r===run,r?.piEnd,r?.end,...this.off].join('|')
   if(listChanged||signature!==this.signature)this.draw()
   this.signature=signature
  }
  draw(){
   const r=this.r,ref=r&&this.ref,large=this.content.parentElement===$('wideView')
   const width=Math.max(200,this.content.clientWidth)
   const follow=r&&r===run&&this.zoom>1&&this.cursor==null
   const v=this.view=makeView(r,ref,this.zoom,follow?end(r):this.center??0,width,large)
   const hasData=!!r?.points.length
   this.find('.traceTools').hidden=!hasData
   this.find('[data-tool=less]').disabled=this.zoom===1
   this.find('[data-tool=more]').disabled=this.zoom===8||v.duration<=0
   this.find('[data-tool=fit]').disabled=this.zoom===1&&this.cursor==null
   this.find('.zoomText').textContent=this.zoom+'×'
   const key=this.find('.shotKeys')
   key.hidden=!ref
   if(ref)htmlEl(key,'<span>'+lineKey('#584a39')+(r===run?'실시간':'기준')+' · '+esc(r.name)+'</span><span>'+lineKey('#584a39',true)+'비교 · '+esc(ref.name)+'</span>'+
    '<button type="button" data-tool="uncompare" aria-label="비교 해제">비교 해제</button>')
   const pi=this.find('.piKeys'),tags=[]
   if(r&&r===run&&kind(r)==='espresso'&&[1,2].includes(live?.phase)&&!infusionEnd(r))tags.push('<span>프리인퓨전 진행 중</span>')
   v.records.forEach((row,i)=>{
    const edge=infusionEnd(row)
    if(!num(edge))return
    const label=(ref?i?'비교 ':r===run?'실시간 ':'기준 ':'')+'프리인퓨전 종료 '+(row.piApprox?'약 ':'')+timeLabel(edge)
    tags.push(`<button type="button" data-edge="${edge}" class="${i?'ref':''}">${label}</button>`)
   })
   pi.hidden=!tags.length;htmlEl(pi,tags.join(''))
   const missing=this.find('.missingTemp')
   const gaps=v.records.map((row,i)=>row?.temps?.length?'':ref?i?'비교':'기준':'이')
   missing.hidden=!hasData||!gaps.some(Boolean)
   if(!missing.hidden)missing.textContent=r===run&&!r.temps?.length?'온도 수신 대기 중':gaps.filter(Boolean).join(' · ')+' 기록에는 시간별 온도가 없습니다.'
   for(const block of this.blocks){
    const {temp,el,draw,area,note,legend}=block
    const available=defs.filter(d=>d.temp===temp&&v.records.some(row=>columns(row,d)?.some(p=>num(p[d.col]))))
    el.hidden=temp&&!available.length
    block.visible=available
    if(el.hidden)continue
    const lines=[]
    for(let i=v.records.length-1;i>=0;i--){
     for(const d of available){
      const points=columns(v.records[i],d)
      if(this.off.has(d.key)||!points?.some(p=>num(p[d.col])))continue
      lines.push({def:d,points,ref:!!i})
     }
    }
    block.geometry=graphSVG(v,temp,lines,this.owner.id+(temp?'-t':'-p'))
    const axisLabel=(d,text)=>`<span style="color:${d.color}">${text}</span>`
    const axisNotes=block.geometry.axes.filter(a=>a.primary).map(({axis,primary:d,group})=>{
     const unit=temp?group.map(k=>axisLabel(k,k.name)).join(' · ')+' '+axisLabel(d,'°C'):axisLabel(d,d.unit)
     return [axis,(axis===1?'':axisLabel(d,'← '))+unit+(axis===1?axisLabel(d,' →'):'')]
    })
    htmlEl(note,[0,2,1].map(i=>axisNotes.find(a=>a[0]===i)?.[1]).filter(Boolean).join('　'))
    htmlEl(draw,block.geometry.svg)
    block.ticks=draw.querySelectorAll('.timeTicks text')
    area.setAttribute('aria-valuemax',v.duration.toFixed(1))
    area.tabIndex=hasData?0:-1
    const markup=available.map(d=>`<button type="button" data-trace="${d.key}" aria-pressed="true" style="--tone:${d.color}">
     <span>${lineKey(d.color,d.target)}${curveLabel(d,r)}</span><b></b><small></small></button>`).join('')
    htmlEl(legend,markup)
    block.buttons=[...legend.children]
    block.buttons.forEach((btn,j)=>btn.setAttribute('aria-pressed',String(!this.off.has(available[j].key))))
   }
   this.find('[data-tool=all]').hidden=!this.blocks.some(b=>b.visible.some(d=>this.off.has(d.key)))
   this.scrub.max=v.duration.toFixed(1)
   this.find('.traceHelp').hidden=!hasData
   this.find('.scrubber').hidden=!hasData
   this.renderCursor()
  }
  inspect(t,pan=false){
   const {duration,from,to}=this.view
   if(this.zoom>1&&this.cursor==null)this.center=from+this.view.span/2
   this.cursor=t==null?null:clamp(Math.round(t*10)/10,0,duration)
   if(this.cursor==null&&this.zoom>1&&this.r===run)return this.draw()
   if(pan&&this.zoom>1&&this.cursor!=null&&(this.cursor<from||this.cursor>to)){
    this.center=this.cursor;this.draw()
   }else this.renderCursor()
  }
  renderCursor(){
   const v=this.view,ref=v.records[1],chosen=this.cursor!=null,running=this.r===run
   // When following the machine, compare at its current time, not at the
   // saved shot's end. When reviewing two completed shots show both finals.
   const t=this.cursor??(running?end(this.r):v.duration)
   const aligned=chosen||running
   const focusLabel=chosen?timeLabel(t):running?'실시간 '+timeLabel(t):ref?'각 종료값':'마지막 값'
   this.find('.scrubber output').textContent=focusLabel
   this.find('[data-tool=clear]').disabled=!chosen
   this.find('[data-tool=fit]').disabled=this.zoom===1&&!chosen
   this.scrub.value=t
   this.scrub.setAttribute('aria-valuetext',timeLabel(t))
   this.content.classList.toggle('comparing',!!ref)
   for(const block of this.blocks){
    if(block.el.hidden)continue
    const {area,pin,buttons,geometry:g,visible}=block
    const markers=[],readings=[]
    area.setAttribute('aria-valuenow',t.toFixed(1))
    buttons.forEach((btn,i)=>{
     const d=visible[i]
     v.records.forEach((row,idx)=>{
      const sample=nearest(row,d,aligned?t:end(row))
      const value=sample?.[d.col]
      const str=fmt(value,' '+d.unit,d.digits)
      const label=idx?btn.lastElementChild:btn.children[1]
      label.textContent=idx?'비교 '+str:str
      label.title=sample?'측정 '+timeLabel(sample[0]):'해당 시점에 측정값 없음'
      if(!this.off.has(d.key)&&sample){
       readings.push((idx?'비교 ':'')+curveLabel(d,this.r)+' '+str)
       if(chosen)markers.push(`<i class="${idx?'ref':''}" style="top:${(g.y(value,d.axis)-g.top)/(g.bottom-g.top)*100}%;--tone:${d.color}"></i>`)
      }
     })
    })
    area.setAttribute('aria-valuetext',[focusLabel,...readings].join(', '))
    // Keep the cursor badge from obscuring half a time label on phones.
    for(const tick of block.ticks){
     const near=chosen&&Math.abs(Number(tick.getAttribute('x'))-v.x(t))<42
     tick.style.visibility=near?'hidden':''
    }
    pin.hidden=!chosen
    if(chosen){
     pin.style.left=v.x(t)/v.width*100+'%'
     pin.style.top=g.top/g.height*100+'%'
     pin.style.height=(g.bottom-g.top)/g.height*100+'%'
     pin.innerHTML='<strong>'+timeLabel(t)+'</strong>'+markers.join('')
    }
   }
  }
 }
 function htmlEl(el,markup){
  if(el._view!==markup){el.innerHTML=markup;el._view=markup}
 }
 return (owner,r)=>{
  const panel=owner._traces??=new Panel(owner)
  panel.setRecord(r)
 }
})()

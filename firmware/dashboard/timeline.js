// A bar marks the absolute time the target is reached. Keep its identity
// and time separate from durations, which are only needed on the wire.
function stageTimes(rows){return rows.map(row=>row.end)}
function fitStages(rows,span){
 // Only shift neighbours that would otherwise fall outside the graph or
 // violate the controller's one-second minimum between successive targets.
 for(let i=rows.length-1;i>=0;i--){
  rows[i].end=Math.min(rows[i].end,span)
  span=rows[i].end-1
 }
}
// Keep the bar on its exact time even if its numbered grip needs extra
// space. Short steps use two rows, and the panel can reach any dense group.
function stageHeads(xs,left,right,active){
 const gap=xs.reduce((min,x,i)=>i?Math.min(min,x-xs[i-1]):min,30)
 const lanes=gap<20?2:1,size=Math.min(26,Math.max(18,Math.floor(gap)-2))
 const heads=xs.map((x,i)=>({x,y:lanes===1?17:i%2?31:10,size}))
 for(let start=0;start<lanes;start++){
  const lane=heads.filter((h,i)=>i%lanes===start)
  let x=left-2+size/2
  for(const h of lane){
   h.x=Math.max(x,h.x)
   x=h.x+size+2
  }
  x=right+3
  for(let j=lane.length-1;j>=0;j--){
   const h=lane[j]
   h.x=Math.min(x,h.x)
   x=h.x-size-2
  }
 }
 // A long profile can exceed even two rows. Always
 // reserve space for the selected number and omit overlapping labels.
 if(heads.some((h,j)=>Math.abs(h.x-xs[j])>22)){
  const last=[-100,-100],spacing=size+(xs.length>=100?6:2)
  heads.forEach((h,j)=>{
   h.x=xs[j]
   if(j!==active&&(h.x-last[j%lanes]<spacing||
      h.y===heads[active].y&&Math.abs(h.x-xs[active])<spacing))h.size=0
   else last[j%lanes]=h.x
  })
 }
 return heads
}
function moveStage(snapshot,selected,seconds,span){
 // Always start from the press snapshot, not previously rounded drag frames.
 const origin=snapshot.find(s=>s.row===selected).end
 const time=Math.max(1,Math.min(span,Math.round(seconds*2)/2))
 const rows=[]
 for(const {row,end} of snapshot)if(row!==selected){
  row.end=end
  rows.push(row)
 }
 let at=rows.findIndex(row=>row.end>time||(time<origin&&row.end===time))
 if(at<0)at=rows.length
 selected.end=Math.max(at+1,Math.min(span-(rows.length-at),time))
 rows.splice(at,0,selected)
 for(let i=at-1;i>=0;i--)rows[i].end=Math.min(rows[i].end,rows[i+1].end-1)
 for(let i=at+1;i<rows.length;i++)rows[i].end=Math.max(rows[i].end,rows[i-1].end+1)
 return rows
}

// Keep the arrows outside the label so taps never open the number keypad.
function adjustField(label,id,...args){
 const arrow=dir=>'<button type="button" data-nudge="'+dir+'">'+icon('next')+'</button>'
 return '<div class="stageAdjust" id="'+id+'Adjust">'+arrow(-1)+field(label,id,...args)+arrow(1)+'</div>'
}
// A just-enabled arrow can receive touchend without a synthesized click
// after a graph drag. Consume one completed tap, leaving mouse, keyboard
// and assistive activation on the native click path. Edit buttons only.
function bindNudge(button,adjust){
 let tap=null
 button.onclick=adjust
 button.ontouchstart=e=>{tap=!button.disabled&&e.touches.length===1?e.touches[0]:null}
 button.ontouchcancel=()=>{tap=null}
 const within=t=>t&&tap&&t.identifier===tap.identifier&&Math.hypot(t.clientX-tap.clientX,t.clientY-tap.clientY)<=10
 button.ontouchmove=e=>{if(e.touches.length!==1||!within(e.touches[0]))tap=null}
 button.addEventListener('touchend',e=>{
  if(!e.cancelable)return
  const t=e.changedTouches[0]
  const ok=!e.touches.length&&within(t)
  tap=null
  e.preventDefault()
  if(!ok||button.disabled||!button.contains(document.elementFromPoint(t.clientX,t.clientY)))return
  // Commit any pending typed time before stepping, as clicking would.
  if(document.activeElement?.matches('input,select'))document.activeElement.blur()
  button.click()
 },{passive:false})
}
function timelineMarkup(d){
 const controls=adjustField('목표 '+unit(d.k),'stageValue',0,0,d.mhi,.1)+
  adjustField('막대 시각 s','stageTime',1,1,120,.5)+
  choice('종료 조건','stageStop',0,['없음','무게 g','압력 bar','유량 mL/s'])+
  choice('방향','stageDirection',0,['이하','이상'])+field('종료값','stageLimit',0,0,100,.1)
 return '<section class="timeline" aria-label="추출 단계 편집">'+
  '<div class="stepsBar"><h3>추출 단계 <span class="sub" id="stepCount"></span></h3>'+
   '<button type="button" id="add" class="soft">'+icon('plus')+'단계 추가</button></div>'+
  '<div id="recordCurve"><div id="stepPlot" role="group" aria-label="단계별 목표와 도달 시각" aria-describedby="stepHelp">'+
   '<svg id="stepGrid" aria-hidden="true"></svg><svg id="stepCurve" aria-hidden="true"></svg><div id="stepBars"></div>'+
   '<span id="stepReadout" aria-hidden="true" hidden></span></div>'+
   '<div class="stageCaption">'+(draft.record?'<div class="legend"><span class="measuredKey">실측</span><span class="plannedKey">목표</span></div>':'')+
   '<span id="holdHint"></span><span id="stepHelp">막대는 좌우로, 점은 위아래로 끌어 조절하세요.</span></div></div>'+
  '<div id="steps"><fieldset id="stagePanel"><legend>선택한 단계</legend>'+
    '<div class="stageToolbar"><button type="button" id="previousStage" aria-label="이전 단계">'+icon('next')+'</button>'+
     '<strong id="stageNumber"></strong><button type="button" id="nextStage" aria-label="다음 단계">'+icon('next')+'</button>'+
     '<output id="stageRange"></output>'+
     '<button type="button" class="dropStep">'+icon('trash')+'삭제</button></div>'+
    '<div class="inputs">'+controls+'</div></fieldset></div>'+
   '<p class="sub" id="stageNote" role="status"></p>'+
  (draft.record?'<p class="sub" id="recordBasis"></p>':'')+'</section>'
}

class StageTimeline{
 constructor(){
  this.plot=$('stepPlot')
  this.bars=$('stepBars')
  this.readout=$('stepReadout')
  this.controls=[$('stageValue'),$('stageTime'),null,$('stageStop'),$('stageDirection'),$('stageLimit')]
  this.duration=$('profileTime')
  this.adjusters=[this.controls[0],this.controls[1],this.duration].map(input=>{
   const box=input.closest('.stageAdjust')
   const [less,more]=box.querySelectorAll('button')
   for(const button of [less,more])bindNudge(button,()=>{
    if(sending||this.drag||button.disabled)return
    if(button===less)input.stepDown()
    else input.stepUp()
    // Reuse the typed-input path, including validation and time commit.
    input.dispatchEvent(new Event('input',{bubbles:true}))
    input.dispatchEvent(new Event('change',{bubbles:true}))
   })
   return {input,less,more}
  })
  for(const input of [this.duration,this.controls[1]]){
   input.onchange=()=>this.commitTimes()
   input.onkeydown=e=>{
    if(e.key==='Enter'){e.preventDefault();input.blur()}
   }
  }
  this.remove=$('stagePanel').querySelector('.dropStep')
  this.remove.onclick=()=>this.drop()
  $('add').onclick=()=>this.add()
  $('previousStage').onclick=()=>this.select(this.rows[this.index-1])
  $('nextStage').onclick=()=>this.select(this.rows[this.index+1])
  this.bars.onpointerdown=e=>this.press(e)
  this.bars.onpointermove=e=>this.move(e)
  this.bars.onpointerup=e=>this.release(e)
  this.bars.onpointercancel=this.bars.onlostpointercapture=e=>this.release(e,true)
  this.bars.onclick=e=>{
   // A pointer has already selected the nearest grip on press. Keep
   // keyboard and assistive-technology activation on the button itself.
   if(e.detail)return
   const row=this.rowAt(e)
   if(row&&row!==this.current)this.select(row)
  }
  this.bars.onkeydown=e=>this.key(e)
  this.reset(draft.base.s)
 }
 get index(){return this.rows.indexOf(this.current)}
 syncAdjusters(){
  // Fine adjustments leave adjacent bars in place. Drag or type to reorder.
  const i=this.index
  for(const {input,less,more} of this.adjusters){
   let min=Number(input.min),max=Number(input.max)
   if(input===this.controls[0])max=this.targetMax
   if(input===this.controls[1]){
    if(i)min=this.rows[i-1].end+1
    if(this.rows[i+1])max=this.rows[i+1].end-1
   }
   const v=input.valueAsNumber
   setDisabled(less,!(v>min))
   setDisabled(more,!(v<max))
  }
 }
 newRow(values,end){
  const button=document.createElement('button')
  button.type='button'
  button.className='stageBar'
  button.setAttribute('aria-controls','stagePanel')
  button.setAttribute('aria-describedby','stepHelp')
  button.setAttribute('aria-keyshortcuts','ArrowLeft ArrowRight ArrowUp ArrowDown Home End')
  button.innerHTML='<span></span><i class="stageDot" aria-hidden="true"></i>'
  this.bars.append(button)
  return {v:values.slice(),button,end}
 }
 reset(data){
  this.bars.replaceChildren()
  // The last stage includes a possible hold. Its travel time, not the
  // padded duration, locates the final bar after a save and machine readback.
  let elapsed=0
  this.rows=data.map((v,i)=>{
   const [,seconds,travel]=v
   const gap=i===data.length-1&&travel>=1&&travel<=seconds?travel:seconds
   const row=this.newRow(v,elapsed+gap)
   elapsed+=seconds
   return row
  })
  this.span=Math.min(120,elapsed)
  fitStages(this.rows,this.span)
  this.duration.min=this.rows.length
  this.duration.value=this.span
  // An old recipe can be copied or renamed without rewriting its timing.
  this.legacy=!draft.fresh&&!draft.record&&!draft.base.linear?this.values():null
  this.kind=draft.base.k
  const changed=this.legacy&&(!equal(data,this.legacy)||data.some(v=>!v[0]||v[3]>1))
  text('stageNote',changed?(elapsed>120?'미리보기는 최대 120초입니다. ':'')+'단계를 수정해 저장하면 막대 사이가 직선으로 연결됩니다.':'')
  this.measured=draft.record?.points.map(p=>[p[0],p[1+draft.base.k]])||[]
  this.peak=Math.ceil(Math.max(0,...this.measured.map(p=>p[1])))
  this.frameKey=''
  this.select(this.rows[0])
 }
 select(row){
  if(!row||sending||this.drag)return
  this.current=row
  this.bind()
  this.draw()
 }
 bind(){
  const n=this.rows.length,i=this.index,last=i===n-1,c=this.current.v[3],k=draft.base.k
  this.duration.min=n
  this.controls[1].max=this.span
  for(const [j,input] of this.controls.entries()){
   if(!input)continue
   input.id=last&&c===1&&j===5?'tg':'r'+i+'_'+j
   input.value=j===1?this.current.pending??this.current.end:this.current.v[j]??''
   markField(input,'')
  }
  const [value,,,,direction,limit]=this.controls
  value.parentElement.firstChild.nodeValue='목표 '+unit(k)
  value.max=draft.base.mhi
  for(const {input,less,more} of this.adjusters){
   const name=input===value?(k?'목표 유량':'목표 압력'):input===this.duration?'추출 시간':'막대 시각'
   const step=input.step+' '+(input===value?unit(k):'초')
   less.setAttribute('aria-label',name+' '+step+' 줄이기')
   more.setAttribute('aria-label',name+' '+step+' 늘리기')
  }
  limit.parentElement.firstChild.nodeValue=last&&c===1?'목표 무게 g':['종료값','종료 무게 g','종료 압력 bar','종료 유량 mL/s'][c]
  limit.disabled=!c
  limit.step=c===1?.5:.1
  limit.min=[0,.5,.5,.1][c];limit.max=[100,100,12,8][c]
  direction.disabled=c<2
  for(const opt of direction.options)opt.textContent=c<2?(c?'도달':'—'):(+opt.value?'이상':'이하')
  $('previousStage').disabled=!i
  $('nextStage').disabled=last
  this.remove.disabled=n===1
  this.remove.setAttribute('aria-label',(i+1)+'단계 삭제')
  $('add').disabled=n>=Math.min(stepLimit(),Math.floor(this.span))
  text('stageNumber',(i+1)+'단계')
  for(const field of this.controls){
   if(!field)continue
   const msg=fieldMessage(field,false)
   if(msg)markField(field,msg)
  }
 }
 // Wait for a complete number. Entering "30" should not first squeeze
 // every bar into three seconds when the user types the first digit.
 commitTimes(){
  const input=this.controls[1],row=this.current
  if(row.pending!=null&&!fieldMessage(input,true)){
   this.place(this.snapshot(),input.valueAsNumber)
   this.orderButtons()
   draft.editedSteps=true
  }
  if(!fieldMessage(this.duration,true)&&this.duration.valueAsNumber!==this.span){
   this.span=this.duration.valueAsNumber
   fitStages(this.rows,this.span)
   this.bind()
   this.draw()
   stageOptions()
   draft.editedSteps=true
  }
 }
 update(field){
  const i=this.controls.indexOf(field)
  if(i===1||field===this.duration||field.id==='top')this.syncAdjusters()
  if(i===1){
   this.current.pending=field.value
   return
  }
  if(i>=0){
   this.current.v[i]=field.value===''?null:Number(field.value)
   if(i===3){
    if(this.current.v[3]&&!this.current.v[5])this.current.v[5]=null
    this.bind()
   }
   draft.editedSteps=true
   this.draw()
  }
  if(['top','wmax','useScale'].includes(field.id))draft.editedSteps=true
 }
 add(){
  if(sending||this.drag||this.rows.length>=Math.min(stepLimit(),Math.floor(this.span)))return
  const target=this.rows.at(-1)?.v[0]??2
  const row=this.newRow([Math.min(target,draft.base.mhi),0,0,0,0,0],this.span)
  this.rows.push(row)
  fitStages(this.rows,this.span)
  draft.editedSteps=true
  this.select(row)
 }
 drop(){
  if(sending||this.drag||this.rows.length<=1)return
  const i=this.index
  this.current.button.remove()
  this.rows.splice(i,1)
  draft.editedSteps=true
  this.select(this.rows[Math.min(i,this.rows.length-1)])
 }
 values(){
  // Travel linearly for the whole gap. Only the last step can have
  // extra time, holding its target until the fixed extraction limit.
  return this.rows.map(({v,end},i)=>{
   const start=i?this.rows[i-1].end:0
   return [v[0],(i===this.rows.length-1?this.span:end)-start,end-start,v[3],v[4],v[5]]
  })
 }
 // Only one fieldset exists, so also validate rows that aren't selected.
 validate(){
  for(const [i,row] of this.rows.entries()){
   const [v,,,c,,e]=row.v
   const ranges=[[v,0,draft.base.mhi,.1],[row.pending??row.end,1,this.span,.5]]
   if(c)ranges[5]=[e,[0,.5,.5,.1][c],[100,100,12,8][c],c===1?.5:.1]
   for(const j of Object.keys(ranges)){
    const [x,min,max,step]=ranges[j]
    if(!num(x)||x<min||x>max||Math.abs(x/step-Math.round(x/step))>1e-6){
     this.focusRow(i)
     const input=this.controls[j]
     revealField(input,fieldMessage(input,true)||'값을 확인하세요.')
     return false
    }
   }
  }
  return !this.drag
 }
 focusRow(index){
  this.current=this.rows[index]
  this.bind();this.draw()
 }
 rowAt(e){
  const bar=e.target.closest('.stageBar')
  return bar&&this.rows.find(r=>r.button===bar)
 }
 snapshot(){
  return this.rows.map(row=>({row,end:row.end}))
 }
 place(snapshot,time){
  const previous=this.index
  delete this.current.pending
  this.rows=moveStage(snapshot,this.current,time,this.span)
  // Keep the shared panel in place during the drag. Rebind only if the
  // step's index changed (its end condition may now be the shot goal).
  if(previous!==this.index)this.bind()
  else{
   const field=this.controls[1]
   field.value=this.current.end
   if(field.hasAttribute('aria-invalid'))markField(field,'')
  }
  clearFieldWarning()
  this.draw()
 }
 get targetMax(){
  const top=$('top')
  return Math.min(draft.base.mhi,top.validity.valid?top.valueAsNumber:draft.base.m)
 }
 target(value){
  return Math.max(0,Math.min(this.targetMax,Math.round(value*10)/10))
 }
 // The editor has a sticky title and footer. Only sample their positions
 // at the ends of a gesture so dragging never forces a layout per move.
 visiblePlot(){
  const panel=$('editor'),y=this.plot.getBoundingClientRect().top
  return {top:panel.querySelector('.dialogHeading').getBoundingClientRect().bottom-y,
   bottom:panel.querySelector('.dialogFoot').getBoundingClientRect().top-y}
 }
 revealPoint(){
  const {top,bottom}=this.visiblePlot(),h=this.plot.clientHeight
  const y=this.current.y
  if(y>=top+12&&y<=bottom-12)return
  // After release, uncover a hidden dot without moving the page behind
  // the dialog. On a short screen centre the dot instead of the plot.
  $('editor').scrollTop+=bottom-top<h+8?y-(top+bottom)/2:y<top+12?-4-top:h+4-bottom
 }
 setTarget(value){
  const field=this.controls[0]
  this.current.v[0]=value
  field.value=value??''
  markField(field,fieldMessage(field,false))
  clearFieldWarning()
  this.draw(true)
 }
 press(e){
  const hit=this.rowAt(e)
  if(!hit||sending||this.drag||e.button!==0||!e.isPrimary)return
  let row=hit,point=e.target.classList.contains('stageDot')
  // In a dense graph a painted circle can cross the next bar's hit
  // box. Choose by distance to the visible centres, not DOM order.
  if(e.target!==hit.firstChild){
   const box=this.plot.getBoundingClientRect(),x=e.clientX-box.left,y=e.clientY-box.top
   let nearest=e.pointerType==='touch'?12:8
   for(const r of this.rows){
    const distance=Math.hypot(r.x-x,r.y-y)
    if(distance<nearest){row=r;nearest=distance;point=true}
   }
  }
  if(row!==hit){e.preventDefault();row.button.focus({preventScroll:true})}
  // Validation notes and the last hold line can appear or disappear.
  // Keep the plot under the pointer while the dialog would re-centre.
  const form=$('editForm')
  form.style.height=form.getBoundingClientRect().height+'px'
  this.commitTimes()
  this.select(row)
  // Capture on the stable button, but lock the axis to the original grip.
  // Use the travel delta so a finger landing off-centre never jumps the dot.
  row.button.setPointerCapture(e.pointerId)
  this.drag={id:e.pointerId,point,view:this.visiblePlot(),origin:point?e.clientY:e.clientX,
   scale:point?-this.unitsPerPixel:this.span/this.axisWidth,
   anchor:point?Math.max(0,Math.min(this.axisMax,row.v[0]??0)):row.end,
   start:point?row.v[0]:row.end,saved:point?null:this.snapshot(),
   edited:draft.editedSteps,pending:row.pending}
 }
 applyDrag(d,value){
  if(d.point)this.setTarget(value)
  else this.place(d.saved,value)
 }
 move(e){
  const d=this.drag
  if(!d||d.id!==e.pointerId)return
  const delta=(d.point?e.clientY:e.clientX)-d.origin
  const threshold=d.point&&e.pointerType==='mouse'?1:3
  if(!d.moved&&Math.abs(delta)<threshold)return
  d.moved=true
  const raw=d.anchor+delta*d.scale
  const next=d.point?this.target(raw):Math.max(1,Math.min(this.span,Math.round(raw*2)/2))
  if(next===d.next)return
  d.next=next
  this.plot.dataset.drag=d.point?'value':'time'
  if(!d.frame)d.frame=requestAnimationFrame(()=>{
   d.frame=null
   if(this.drag===d)this.applyDrag(d,d.next)
  })
 }
 release(e,cancel=false){
  const d=this.drag
  if(!d||e.pointerId!==d.id)return
  if(!cancel)this.move(e)
  this.drag=null
  cancelAnimationFrame(d.frame)
  delete this.plot.dataset.drag
  $('editForm').style.height=''
  if(!d.moved)return
  this.applyDrag(d,cancel?d.start:d.next)
  if(cancel&&d.pending!=null){this.current.pending=d.pending;this.bind()}
  draft.editedSteps=d.edited||(!cancel&&d.start!==d.next)
  if(!d.point)this.orderButtons()
  else if(!cancel)this.revealPoint()
 }
 orderButtons(){
  // Keep tab order chronological, but never detach a captured pointer.
  for(const [i,row] of this.rows.entries())if(this.bars.children[i]!==row.button)
   this.bars.insertBefore(row.button,this.bars.children[i])
 }
 key(e){
  const row=this.rowAt(e)
  if(!row||sending||this.drag||!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(e.key))return
  e.preventDefault()
  this.select(row)
  if(e.key==='ArrowUp'||e.key==='ArrowDown'){
   const delta=(e.key==='ArrowUp'?1:-1)*(e.shiftKey?1:.1)
   this.setTarget(this.target((row.v[0]??0)+delta))
   this.revealPoint()
   draft.editedSteps=true
   return
  }
  const saved=this.snapshot(),t=saved[this.index].end
  let target=t+(e.key==='ArrowLeft'?-1:1)*(e.shiftKey?5:.5)
  if(e.key==='Home')target=1
  if(e.key==='End')target=this.span
  this.place(saved,target)
  draft.editedSteps=true
  this.orderButtons()
  row.button.focus({preventScroll:true})
 }
 draw(valueOnly=false){
  this.syncAdjusters()
  const w=this.plot.clientWidth,h=this.plot.clientHeight
  if(!w||!h)return
  const ends=stageTimes(this.rows),i=this.index,total=ends.at(-1)
  const k=draft.base.k,measured=this.measured,top=42,bottom=h-27,left=34,right=w-22
  const limit=this.axisMax=Math.max(k?8:12,this.peak)
  this.unitsPerPixel=limit/(bottom-top)
  const span=this.span,width=this.axisWidth=right-left
  const x=t=>left+width*t/span,y=v=>bottom-(bottom-top)*Math.min(limit,Math.max(0,v||0))/limit
  const tone=k?'#327895':'#a85833'
  const key=[k,w,h,span,limit].join('/')
  const label=(xx,yy,t,color='var(--secondary)')=>'<text x="'+xx+'" y="'+yy+'" text-anchor="middle" fill="'+color+'">'+t+'</text>'
  if(key!==this.frameKey){
   valueOnly=false
   this.frameKey=key
   this.plot.parentElement.style.setProperty('--series',tone)
   let grid=label(16,20,unit(k),tone)
   const inc=Math.max(1,Math.ceil(limit*(w<640?10:12)/(bottom-top)))
   for(let n=0;n<=limit;n++){
    const major=n%inc===0||n===limit
    if(major&&(n===limit||limit-n>=inc))grid+=label(16,y(n)+4,n,tone)
    grid+='<path d="M'+(left-3)+' '+y(n)+'H'+(n%(limit>10?3:2)===0||n===limit?right:left)+'" stroke="'+(n?'var(--line)':'#bcb9ae')+'"/>'
   }
   this.tick=[.5,1,2,5,10,15,20,30,60,120].find(t=>t*width/span>=47)||Math.ceil(span/4)
   if(measured.length){
    const path=measured.filter(p=>p[0]<=span).map(([t,v])=>x(t).toFixed(1)+' '+y(v).toFixed(1)).join('L')
    if(path)grid+='<path data-measured d="M'+path+'" fill="none" stroke="#746e63" stroke-width="1.8" stroke-dasharray="4 3"/>'
   }
   $('stepGrid').innerHTML=grid
  }
  const start=i?ends[i-1]:0
  text('stepCount',this.rows.length+'개 · '+span+'초')
  const last=this.rows.at(-1).v[0]
  text('holdHint',total<span&&num(last)?total+'–'+span+'초 · '+last+' '+unit(k)+' 유지':'')
  text('stageRange',start+' – '+ends[i]+'초')
  const [points]=curve({s:this.values()})
  const path=points.map(([t,v])=>x(t).toFixed(1)+' '+y(v).toFixed(1)).join('L')
  let chart='<rect x="'+x(start)+'" y="'+top+'" width="'+(x(ends[i])-x(start))+'" height="'+(bottom-top)+'" fill="'+tone+'" opacity=".07"/>'+
   '<path d="M'+path+'" fill="none" stroke="'+tone+'" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'
  this.readout.hidden=!this.drag?.moved
  if(!this.readout.hidden){
   const value=this.current.v[0]??0,xx=x(ends[i]),yy=y(value),flip=xx>w/2
   const detail=this.drag.point?(value===this.targetMax?'최대 ':'')+value.toFixed(1)+' '+unit(k):ends[i]+'초'
   text('stepReadout',detail)
   this.readout.style.left=(xx+(flip?-22:22))+'px'
   this.readout.style.transform=flip?'translateX(-100%)':''
   const view=this.drag.view
   this.readout.style.top=Math.max(0,Math.min(h-26,view.bottom-30,Math.max(top-3,yy-43,view.top+4)))+'px'
   if(this.drag.point)chart+='<path d="M'+left+' '+yy+'H'+right+'" stroke="'+tone+'" stroke-dasharray="3 4" opacity=".6"/>'
  }
  // The axis and its labels stay fixed as the bars move.
  for(let n=0;x(n)<=right-42;n+=this.tick)chart+=label(x(n),h-7,n+'s')
  chart+=label(right,h-7,span+'s',tone)
  const heads=stageHeads(ends.map(x),left,right,i)
  for(const [j,row] of this.rows.entries()){
   const {button,v}=row,xx=x(ends[j]),active=j===i
   const head=heads[j]
   if(head.size)chart+='<path d="M'+head.x+' '+head.y+'L'+xx+' '+top+'" stroke="'+(active?tone:'#bbb5ad')+'" stroke-width="'+(active?3:2)+'"/>'
   // Moving a dot never changes any other grip or hit box.
   if(valueOnly&&!active)continue
   const before=j?(xx-x(ends[j-1]))/2:22,after=j+1<ends.length?(x(ends[j+1])-xx)/2:22
   const a=Math.min(22,before),b=Math.min(22,after)
   row.x=xx;row.y=y(v[0])
   button.classList.toggle('packed',Math.min(a,b)<5)
   button.dataset.step=j
   button.setAttribute('aria-pressed',String(active))
   button.setAttribute('aria-label',(j+1)+'단계, '+ends[j]+'초, 목표 '+(v[0]??'미입력')+' '+unit(k))
   button.style.left=(xx-a)+'px'
   button.style.width=(a+b)+'px'
   button.style.setProperty('--mark',a+'px')
   button.style.setProperty('--dot',row.y+'px')
   button.style.setProperty('--dot-width',2*Math.min(a,b)+'px')
   const grip=button.firstChild
   grip.style.left=(a+head.x-xx)+'px'
   grip.style.top=head.y+'px'
   grip.style.width=(head.size+(j>=99?4:0))+'px'
   grip.style.height=head.size+'px'
   grip.style.fontSize=head.size>=24?'12px':'10px'
   const number=head.size?String(j+1):''
   if(grip.textContent!==number)grip.textContent=number
  }
  $('stepCurve').innerHTML=chart
  if(draft.record)describeRecordSteps(draft.record,k,this.peak)
 }
}

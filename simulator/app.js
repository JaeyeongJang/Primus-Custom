const $=id=>document.getElementById(id), all=q=>Array.from(document.querySelectorAll(q))
const lcd=$('lcd'),ctx=lcd.getContext('2d',{alpha:false}),chart=$('chart'),g=chart.getContext('2d')
const store=new Map(),binary=Uint8Array.from(atob($('module').textContent.trim()),x=>x.charCodeAt(0))
let m,s,ready=false,paused=false,speed=1,prev=0,hold=0,pointer=null,connected=true,timer,frameId,wasActive=false,ending=0,dirtyPlot=true,points=[],started=0,duration=0,shot='',message='',lastPlot=0,prevScreen='',weightTop=40
const f=n=>Number(n||0).toFixed(1)
function say(msg){$('toast').textContent=msg;clearTimeout(timer);timer=setTimeout(()=>$('toast').textContent='',2600)}
let next=true,press=null
function paint(){
 const size=next?960:480
 if(lcd.width!==size)lcd.width=lcd.height=size
 if(next)face.draw()
 else ctx.putImageData(new ImageData(m.frame(),480,480),0,0)
}
const tabs=all('[data-design]')
tabs.forEach((b,i)=>{
 b.onclick=()=>{
  cancelTouch();face.reset()
  next=b.dataset.design==='next'
  document.documentElement.dataset.skin=b.dataset.design
  tabs.forEach(t=>t.setAttribute('aria-selected',t===b))
  if(ready){m.c.design(+next);paint();show();plot()}
 }
 b.onkeydown=e=>{
  if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){
   e.preventDefault()
   const t=tabs[e.key==='Home'?0:e.key==='End'?1:1-i]
   t.focus();t.click()
  }
 }
})
tabs[1].click()
function plot(){
 const w=chart.clientWidth,h=chart.clientHeight,d=Math.min(devicePixelRatio||1,3)
 if(!w||!h)return
 chart.width=Math.ceil(w*d);chart.height=Math.ceil(h*d);g.scale(d,d)
 g.lineWidth=1;g.font='700 12px NanumSquareNeo';g.textBaseline='middle'
 const axis=next?'#6d6056':'#646d67'
 const left=25,right=w-10-Math.ceil(g.measureText(weightTop+'g').width),top=14,bottom=h-24,span=Math.max(30,Math.ceil(duration/15)*15)
 const step=Math.max(1,Math.floor(points.length/(w*2)))
 const x=t=>left+t*(right-left)/span,y=(v,max)=>bottom-Math.max(0,Math.min(1,v/max))*(bottom-top)
 for(let i=0;i<=4;i++){
  let yy=y(i,4)
  g.setLineDash(i?[3,5]:[]);g.strokeStyle=next?'#e6ddd0':'#dedfd7';g.beginPath();g.moveTo(left,yy);g.lineTo(right,yy);g.stroke()
  g.fillStyle=axis;g.textAlign='right';g.fillText(i*3,left-7,yy)
  g.textAlign='left';g.fillStyle=next?'#8c4d4b':'#618459';g.fillText(i*weightTop/4+'g',right+6,yy)
 }
 g.fillStyle=axis;g.textAlign='center'
 const ticks=w<350?3:5
 for(let i=0;i<=ticks;i++)g.fillText(Math.round(span*i/ticks)+'s',x(span*i/ticks),h-7)
 g.setLineDash([]);g.lineWidth=2.2;g.lineJoin='round';g.lineCap='round'
 if(!points.length)return
 ;(next?['#837322','#bd6332','#8c4d4b']:['#c86638','#3387a0','#53834a']).forEach((color,i)=>{
  const max=i===2?weightTop:12
  g.strokeStyle=color;g.beginPath()
  for(let j=0;j<points.length;j+=step){
   const p=points[j]
   if(p[i+1]===null)continue
   g.lineTo(x(p[0]),y(p[i+1],max))
  }
  g.stroke()
  const last=points.at(-1)
  if(last[i+1]!==null){
   g.beginPath();g.arc(x(last[0]),y(last[i+1],max),3,0,Math.PI*2);g.fillStyle=color;g.fill()
  }
 })
}
function weight(){return connected&&!s[20]?s[6]:null}
function sample(final=false){
 duration=Math.max(0,s[0]-started)
 if(!final&&points.length&&duration-points.at(-1)[0]<.095)return
 const w=weight()
 if(w>weightTop)weightTop=Math.ceil(w/40)*40
 points.push([duration,s[4],s[5],w,+$('paddle').value,s[7],s[8],s[9],s[10],s[11]])
 dirtyPlot=true
}
function track(){
 const brew=s[2]===1, pour=s[27]===1&&m.screen()==='Brewing'
 const active=brew||pour
 if(active&&!wasActive){
  points=[];weightTop=40;started=s[0];ending=0;message=''
  shot=s[25]||pour?'브루잉':m.c.smartMask()>=0?'스마트 추출':s[12]?'패들 수동 추출':m.profile()
 }
 if(active){
  if(s[12])shot='패들 수동 추출'
  sample()
 }else if(wasActive){
  sample(true);ending=s[0]
  message=(s[27]===3?'브루잉 정지':m.reason()||'추출 완료')+'  ·  '+f(duration)+'초'+(weight()!=null?'  ·  '+f(weight())+' g':'')
 }
 wasActive=active
}
$('simDevice').onclick=()=>{
 if(!ready||paused||!m.c.number(136,0))return
 if(!m.c.requestDevice())say('가상 기기 연결을 확인하세요.')
 paint();show()
}
function show(){
 const scene=m.screen(),active=s[2],manual=+s[12]&&active===1
 let label=['준비 완료','추출 중','플러싱','온수 출수','스팀 사용','세척 중','물 채움'][active]
 if(s[1]!==3&&!active)label=['시작 중','대기','예열 중','준비 완료','물 채움','배수','진단','종료 중','보정','업데이트','서비스'][s[1]]||'대기'
 if(!s[23]&&!active)label='가열 꺼짐'
 if(s[27]===1&&scene==='Brewing')label=active===1?'주입 중':'다음 주입 대기'
 if(s[14])label=active===1?'추출 + 스팀':'스팀 사용'
 if(s[3])label='오류 '+s[3]
 $('status').textContent=paused?'일시 정지':label
 $('status').classList.toggle('run',!!active||!!s[3])
 $('padMode').textContent=s[16]?'유량 · '+f(s[18])+' mL/s':'압력 · '+s[17]+' bar'
 $('profile').textContent=wasActive?shot:points.length?'최근 추출 · '+shot:'선택한 프로필 · '+m.profile()
 $('time').textContent=f(duration)
 $('bar').textContent=f(s[4]);$('flow').textContent=f(s[5]);$('grams').textContent=weight()==null?'—':f(weight())
 $('summary').textContent=manual?'패들 제어 중  ·  목표 '+f(s[10])+(s[11]?' mL/s':' bar'):wasActive?'가상 추출을 기록하고 있어요.':message||'패들을 오른쪽으로 밀면 수동 추출이 시작돼요.'
 $('csv').disabled=points.length<2
 $('steam').setAttribute('aria-pressed',!!s[14])
 const off=next&&!!s[20]
 $('scale').setAttribute('aria-pressed',!off&&connected)
 $('scale').disabled=off
 $('scaleSlash').style.display=off?'':'none'
 $('scale').querySelector('span').textContent=off?'저울 꺼짐':connected?'저울 연결됨':'저울 연결'
 $('tare').disabled=off||!connected
 const device=$('simDevice')
 device.hidden=!m.c.number(136,0)
 if(!device.hidden){
  const code=m.c.number(137,0),full=m.c.number(135,0)>=5
  device.classList.toggle('pending',!!code)
  device.disabled=paused||full||!!code
  const label=code?'가상 기기 승인 번호 · '+code:full?'등록된 기기 5 / 5':'가상 기기에서 조작 요청'
  if(device.textContent!==label)device.textContent=label
 }
 $('hint').textContent=paused?'재생을 눌러 시뮬레이션을 이어가세요.':active===1?manual?'패들을 닫으면 수동 추출이 멈춰요.':'추출 중 패들을 열면 수동 제어로 전환돼요.':+$('paddle').value>0?'다시 추출하려면 먼저 패들을 닫아 주세요.':scene==='Home'?'LCD 하단의 ▶를 누르면 선택한 프로필로 추출해요.':'LCD의 뒤로가기 버튼으로 이전 화면에 돌아가세요.'
 if(next&&!paused){
  const tip=face.hint()
  if(tip)$('hint').textContent=tip
 }
 if(s[21]>0)lcd.style.filter='brightness('+Math.max(.18,s[21]*.01)+')'
 if(scene!==prevScreen){lcd.dataset.screen=scene;prevScreen=scene}
 if(dirtyPlot){plot();dirtyPlot=false}
}
function tick(t){
 if(!ready)return
 try{
  if(!paused&&!document.hidden){
   const elapsed=Math.max(0,Math.min(100,t-prev))
   hold+=elapsed*(pointer!==null?1:speed)
   let changed=0
   while(hold>=10){
    const step=Math.min(50,10*Math.floor(hold/10))
    changed|=m.c.advance(step);hold-=step;s=m.state();track()
   }
   if(changed||next&&(press||face.animating()))paint()
   if(s[22]){boot(false);return}
   if(t-lastPlot>=80){show();lastPlot=t}
  }
  prev=t;frameId=requestAnimationFrame(tick)
 }catch(e){fail(e)}
}
function fail(e){
 console.error(e);ready=false
 $('boot').textContent='실행이 중단됐어요. 다시 시작을 눌러 주세요.'
}
function setPaddle(v){
 const el=$('paddle');el.value=v;el.style.setProperty('--pos',el.value+'%');$('padval').textContent=el.value+'%'
 if(ready)m.c.control(0,+el.value)
}
function pause(on){
 paused=on;$('pause').textContent=paused?'▶':'Ⅱ';$('pause').setAttribute('aria-label',paused?'재생':'일시 정지')
 prev=performance.now();if(ready)show()
}
function setSpeed(v){
 speed=v
 for(const b of all('[data-speed]'))b.setAttribute('aria-pressed',+b.dataset.speed===v)
}
// Visual playback only. Do not advance the virtual pump or heaters while
// the panel is showing the introductory sequence.
async function playStartup(){
 if(lcd.width!==960)lcd.width=lcd.height=960
 const start=performance.now()
 while(next){
  const progress=Math.min(1,(performance.now()-start)/2800)
  face.startup(progress)
  if(progress===1)break
  await new Promise(requestAnimationFrame)
 }
}
async function boot(clear,cold=false,preview=false){
 cancelAnimationFrame(frameId)
 if(ready&&!clear)m.c.control(5,0)
 ready=false
 if(clear)store.clear()
 face.restore()
 face.reset();pointer=press=null;hold=duration=ending=0;points=[];message='';wasActive=false;dirtyPlot=true;weightTop=40
 connected=true;setPaddle(0);setSpeed(1);pause(false)
 $('resistance').value=100;$('dragValue').textContent='보통'
 $('boot').textContent='머신 준비 중'
 try{
  m=await machine(binary,store,undefined,cold)
  m.c.advance(6100);m.c.design(+next);s=m.state()
  $('boot').textContent=''
  if(next&&preview){
   $('reset').disabled=true
   try{await playStartup()}finally{$('reset').disabled=false}
   m.c.design(+next)
  }
  ready=true;paint();show()
  prev=performance.now();frameId=requestAnimationFrame(tick)
 }catch(e){fail(e)}
}
function touch(e,down){
 const r=lcd.getBoundingClientRect()
 const pos=(v,d)=>Math.min(479,Math.max(0,Math.floor(480*v/d)))
 const x=pos(e.clientX-r.left,r.width),y=pos(e.clientY-r.top,r.height)
 if(!press)press=next?face.hit(x,y):{x,y,dx:0,dy:0}
 if(!press.ignore&&Math.hypot(x-press.x,y-press.y)>6)press.moved=true
 if(press.action){
  if(down)m.c.activity()
  press.u=x;press.v=y
  if(down)face.move(press);else face.release(press)
 }else if(press.rim){
  // Keep the initial quadrant and track the same angle even a little inside
  // the dial. LVGL handles previews, snapping, cancellation and committing.
  const a=Math.atan2(y-240,x-240)
  const radius=Math.hypot(x-240,y-240)<135?100:225
  m.c.tap(Math.round(240+radius*Math.cos(a)),Math.round(240+radius*Math.sin(a)),down)
  if(down)paint()
 }else if(!press.ignore)m.c.tap(pos(x+press.dx,480),pos(y+press.dy,480),down)
 if(!down){press=null;if(next){s=m.state();paint()}}
}
lcd.onpointerdown=e=>{
 if(!ready||pointer!==null||e.button!==0)return
 if(paused){say('재생을 눌러 주세요.');return}
 e.preventDefault();lcd.setPointerCapture(e.pointerId);pointer=e.pointerId;touch(e,1)
}
lcd.onpointermove=e=>{if(ready&&pointer===e.pointerId)touch(e,1)}
lcd.onpointerup=e=>{if(ready&&pointer===e.pointerId){touch(e,1);touch(e,0);pointer=null}}
function cancelTouch(){
 if(ready&&pointer!==null){
  if(!press?.action&&!press?.ignore){m.c.tap(240,240,2);m.c.tap(240,240,0)}
  pointer=press=null;if(next)paint()
 }
}
lcd.onlostpointercapture=lcd.onpointercancel=cancelTouch
lcd.addEventListener('wheel',e=>{
 if(!ready||paused||pointer!==null||m.str(m.c.view())!=='List'||!m.c.number(25,0))return
 e.preventDefault()
 m.c.wheel(Math.round(e.deltaY*(e.deltaMode===1?20:e.deltaMode===2?208:480/lcd.clientHeight)))
 paint()
},{passive:false})
lcd.oncontextmenu=e=>e.preventDefault()
document.onvisibilitychange=()=>{cancelTouch();prev=performance.now()}
$('paddle').oninput=e=>setPaddle(e.target.value)
$('zero').onclick=()=>setPaddle(0)
$('resistance').oninput=e=>{
 const v=+e.target.value
 $('dragValue').textContent=v<60?'매우 낮음':v<90?'낮음':v<=110?'보통':v<=140?'높음':'매우 높음'
 if(ready)m.c.control(4,v)
}
$('pause').onclick=()=>pause(!paused)
all('[data-speed]').forEach(b=>b.onclick=()=>{setSpeed(+b.dataset.speed);pause(false)})
all('[data-go]').forEach(b=>b.onclick=()=>{
 if(!ready)return
 if(paused){say('재생을 눌러 주세요.');return}
 if(!m.c.shortcut(+b.dataset.go))say('패들을 닫고 LCD 홈 화면에서 선택해 주세요.')
})
$('steam').onclick=()=>{
 if(!ready||paused)return
 if(!s[24]&&!s[14]){say('LCD에서 스팀 예열을 먼저 켜 주세요.');return}
 m.c.control(1,0)
}
$('tare').onclick=()=>{if(ready){m.c.control(2,0);say('가상 저울을 0 g으로 맞췄어요.')}}
$('scale').onclick=()=>{if(ready){connected=!connected;m.c.control(3,+connected);show();paint()}}
for(const [btn,id] of [['guide','help'],['reset','restart']]){
 const modal=$(id)
 $(btn).onclick=()=>{modal.dataset.paused=+paused;pause(true);modal.showModal()}
 modal.onclose=()=>{if(ready)pause(!!+modal.dataset.paused)}
}
$('clear').onclick=()=>{$('restart').close();boot(true)}
$('cold').onclick=()=>{$('restart').close();boot(true,true)}
$('reboot').onclick=()=>{$('restart').close();boot(false,false,true)}
$('csv').onclick=()=>{
 const content='time_s,pressure_bar,flow_ml_s,weight_g,paddle_pct,boiler_c,group_c,steam_c,setpoint,flow_mode\n'+points.map(r=>r.map(v=>v===null?'':+v.toFixed(3)).join(',')).join('\n')
 const url=URL.createObjectURL(new Blob([content],{type:'text/csv'})),a=document.createElement('a')
 a.href=url;a.download='Primus-simulation-'+Date.now()+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)
}
window.onresize=plot
// Canvas does not repaint when a font finishes loading. Wait for every
// bundled weight before measuring or drawing the first frame.
Promise.all(Array.from(document.fonts,face=>face.load())).then(()=>{
 plot()
 boot(true,location.hash==='#cold',true)
}).catch(fail)

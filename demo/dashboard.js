// Only included by tools/web_preview.py. All fetches terminate in memory;
// connect-src 'none' also prevents network traffic in this standalone file.
;(()=>{
 const el=id=>document.getElementById(id)
 // A local HTML viewer can deny an opaque file origin access to IndexedDB.
 // Keep only the demonstration in RAM in that case, and make this visible.
 window.usePreviewMemory=()=>{
  db=new Map()
  el('demo').querySelector('b').textContent='미리보기 · 임시 저장'
  transaction=async work=>{
   const next=new Map(db),requests=[]
   let aborted=false
   work({
    get(key){const req={};requests.push(()=>req.onsuccess({target:{result:next.get(key)}}));return req},
    put(value,key){next.set(key,value)},
    add(value,key){if(next.has(key))aborted=true;else next.set(key,value)},
    delete(key){next.delete(key)},
    clear(){next.clear()}
   },{abort(){aborted=true}})
   for(const read of requests)read()
   if(aborted)throw Error('체험용 저장본이 변경되었습니다.')
   db=next
  }
 }
 const profile=(name,i,b=1,m=9)=>{
  const base={i,n:name,b,k:0,m,mlo:1,mhi:12,sc:1,w:50,tg:36,pi:[1,0,2,1.2,4,5,1],
    s:[[2.5,5,3,0,0,0],[m,8,3,0,0,0],[m-1,8,5,0,0,0],[5,7,6,1,1,36]]}
  return {...base,rev:(i+1).toString(16).padStart(8,'0')}
 }
 const brew=(t,g,s,f)=>({t,g,s,f,n:g.length,ri:g.map(()=>0),ro:g.map(()=>2.5),rev:'00000001'})
 const espresso=[profile('Classic Espresso',0),profile('E61 Curve',1,1,8),profile('Ramp Down',2,1,7),
  profile('S Shot',3),profile('Lever Machine',4,1,8),profile('Turbo Shot',5,1,6),
  profile('에티오피아 구지',6,0),profile('콜롬비아 디카페인',7,0,8)]
 const brewing=[brew(92,[45,80,80,95],[0,35,70,105],[4,4.5,4.5,4.5]),brew(93,[50,100,100],[0,30,70],[4,5,5]),brew(91,[35,65,70,70,60],[0,30,60,90,120],[3.5,4,4,4,4])]
 const state={selected:6,preset:0,espresso,brewing,autoTare:1,client:4821}
 try{Object.assign(state,JSON.parse(localStorage.getItem('primus-preview-machine')||'{}'))}catch{}
 const persist=()=>{try{localStorage.setItem('primus-preview-machine',JSON.stringify(state))}catch{}}
 // The standalone preview has no actual LCD or credentials. Its simulated
 // list is never bundled into the machine's HTTPS assets.
 let pendingCode=0,expires=0
 const devices=el('demoDevices'),change=el('demoChange')
 function deviceList(){
  if(Date.now()>=expires)pendingCode=0
  const code=state.client||pendingCode
  el('demoAccess').classList.toggle('waiting',!!pendingCode)
  el('demoAccess').textContent=pendingCode?'가상 LCD · 승인 대기':'가상 LCD · 허용된 기기'
  el('demoDeviceRow').hidden=!code
  el('demoDeviceName').textContent='이 브라우저 · '+code
  change.textContent=state.client?'삭제':'허용'
  change.classList.toggle('bad',!!state.client)
  el('demoGuide').textContent=state.client?'삭제하면 이 브라우저에서는 머신 상태만 확인할 수 있어요.':
   pendingCode?'웹에 표시된 승인 번호와 같은지 확인하고 허용하세요.':
   '등록된 기기가 없습니다. 창을 닫고 홈의 머신 제어에서 조작 요청을 누르세요.'
 }
 el('demoAccess').onclick=()=>{deviceList();showDialog(devices)}
 el('demoClose').onclick=()=>closeDialog(devices)
 change.onclick=()=>{
  deviceList()
  if(!state.client&&!pendingCode)return
  state.client=pendingCode
  pendingCode=0
  persist();deviceList();closeDialog(devices);wake()
 }
 const emptyCup=126.4
 let cup=true,zeroTimer
 let online=true,seq=0,frames=40,weight=emptyCup,tare=0,shot=42,active='',started=0,brewMode=false
 const uptime=Date.now()
 const activeE=()=>state.espresso.find(x=>x.i===state.selected)
 const activeB=()=>state.brewing[state.preset]
 const rev=()=>Math.random().toString(16).slice(2,10).padEnd(8,'0')
 const json=v=>new Response(JSON.stringify(v),{headers:{'Content-Type':'application/json'}})
 const desc=()=>({cur:state.selected,full:+(state.espresso.length>=26),list:state.espresso.map(({i,n,b,k,tg,m})=>({i,n,b,tg,fl:k,mx:m}))})
 const range=(n,f)=>Array.from({length:n},(_,i)=>f(i))
 const tenth=v=>Math.round(v*10)/10
 const hundredth=v=>Math.round(v*100)/100
 function temperatures(t,i=0,base=93){
  // A small group dip, a delayed boiler recovery and an independent steam cycle.
  const dip=Math.exp(-(((t-9-i*1.5)/5)**2))
  const boiler=base+.35-1.55*dip+.23*Math.sin(t*.45+i)+.12*Math.sin(t*.9)
  const group=base-.35-1.12*Math.exp(-(((t-13-i*1.3)/7)**2))+.16*Math.sin(t*.37)
  const steam=174.6+1.6*Math.sin(t*.33+.2*i)-.45*Math.sin(t*.69+i)-.6*i
  return [tenth(t),tenth(boiler),tenth(group),tenth(steam)]
 }
 function sample(i,k,duration,pi){
  const t=i/10,u=(t-pi)*22/(duration-pi)
  const wet=t<pi,level=9-k*.65
  const set=wet?2.8+.2*k:u<4?2.8+(level-2.8)*u/4:level-Math.max(0,u-10)*(.32-k*.05)
  const pressure=set*(1-Math.exp(-t*1.45))-.14*Math.sin(i*.045+k)-.04*Math.cos(t*2)
  const flow=wet?Math.min(1.85*t,Math.max(.48,3.7-(t-2)*.79)):Math.min(2.35+k*.15,.54+.16*u)-.33*Math.max(0,u-16)/6
  const mass=(36-k)*Math.pow(Math.max(0,t-4.3)/(duration-4.3),1.13)
  return [t,hundredth(Math.max(0,pressure)),hundredth(flow+.044*Math.sin(i*.31)),hundredth(mass),hundredth(set),null]
 }
 // These stored examples and the live simulator use separate traces.
 const duration=p=>p.s.reduce((s,row)=>s+row[1],0)
 function target(p,time){
  let prev=0
  for(const [value,seconds,ramp] of p.s){
   if(time<seconds)return ramp&&time<ramp?prev+(value-prev)*time/ramp:value
   time-=seconds;prev=value
  }
  return prev
 }
 function detail(p){
  const gt=duration(p)
  const gb=p.s.slice(0,-1).map((_,i)=>p.s.slice(0,i+1).reduce((s,row)=>s+row[1],0))
  const g=range(60,i=>target(p,gt*i/60))
  return {...p,gt,gf:p.k,g,gb}
 }
 function simulate(p){
  const [enabled,method,bar,rate,time,ml,wait]=p.pi
  // Use simulated inflow for a volume exit; include the entire soak.
  const wetRate=method?rate:Math.sqrt(bar)*1.8
  wetEnd=enabled?tenth(enabled===1?time:Math.min(60,ml/wetRate)):0
  piEnd=enabled?tenth(wetEnd+wait):0
  const count=Math.min(1200,Math.round((duration(p)+piEnd)*10)),points=[]
  let pres=0,flow=0,mass=0
  for(let i=0;i<=count;i++){
   const t=i/10,infusing=t<piEnd,wet=t<wetEnd,flowMode=infusing?wet&&method:p.k
   const set=infusing?(wet?(flowMode?rate:bar):0):target(p,t-piEnd)
   pres+=.22*((flowMode?Math.min(12,set*3.5):set)-pres)
   flow+=.3*((infusing?(wet?wetRate:0):p.k?set:Math.sqrt(pres)*(.54+.12*Math.sin(t*.32)))-flow)
   if(t>piEnd+1.4)mass+=flow/10
   if(p.tg&&mass>=p.tg)mass=p.tg
   points.push([t,pres,flow,mass,set,+flowMode])
   if(p.tg&&mass>=p.tg)break
  }
  return points
 }
 let trace=[],endAt=0,frozen=0,wetEnd=0,piEnd=0
 const records=['에티오피아 구지','Classic Espresso','스마트 추출']
 const shots=records.map((name,i)=>{
  const seconds=[28,32,24][i],pi=[6,4,0][i]
  return {name,time:Date.now()-1000*(180+i*86400),mode:'espresso',temp:93-i,end:'목표 무게 도달',
   ...(i<2?{profile_revisions:[{observed_ms:0,slot:i,revision:'00000001',name}]}:{}),
   ...(i===2?{smart:true,firmware:'Primus 미리보기',preview:true,end:'예측 정지',drop_ms:4700,
    outcome:{target_s:25,target_g:36,stop_ms:24000,stop_g:34,predicted_extra_g:1.85,
     settled_g:36.2,status:'stable',runoff:[[200,34.8],[600,35.5],[1200,36],[3100,36.2],[3900,36.2]]}}:{}),
   piEnd:pi||null,piSamples:pi*10,points:range(seconds*10+1,j=>sample(j,i,seconds,pi)),
   temps:range(seconds*2+1,j=>temperatures(j/2,i,93-i))}
 })
 function brewExample(p,i){
  const seconds=Math.ceil(p.s.at(-1)+p.g.at(-1)/p.f.at(-1))
  return {name:'프리셋 '+(i+1),time:Date.now()-(3+i)*86400000,mode:'brew',temp:p.t,plan:p,end:'주입 완료',
   temps:range(seconds*2+1,j=>temperatures(j/2,i,p.t)),points:range(seconds*2+1,j=>{
    const t=j/2,k=p.s.filter(a=>a<=t).length-1
    const got=p.g.reduce((sum,g,n)=>sum+Math.min(g,Math.max(0,t-p.s[n])*p.f[n]),0)
    const set=(t-p.s[k])*p.f[k]<p.g[k]?p.f[k]:0
    return [t,0,set,hundredth(got),null,set||null,hundredth(got)]
   })}
 }
 const examples=[...shots,...brewing.slice(0,2).map(brewExample)]
 window.restorePreview=async()=>{
  if(!history.length&&!removedShots.length){
   history=examples
   await saveHistory()
  }else if(history.length)await loadGraphs(neededGraphs(history[0]))
  if(history[0]?.points)result=history[0]
  el('demoReview').disabled=false
  if(el('demo').hasAttribute('data-review')){
   result=shots[2]
   el('controlDetails').open=true
  }
 }
 el('demoReview').onclick=()=>{
  if(active||run||!online)return
  result=shots[2]
  el('controlDetails').open=true
  showTab('home')
 }
 const info=()=>({edit:+!!state.client,recipe_api:1,scale_link:2,scale_kind:'BOOKOO',model:1,registered:'BOOKOO Mini',battery:86,scale_stage:6,scale_error:0,links:1,
  viewers:1,wifi_dbm:-48,age_ms:24,frames:++frames,tare_g:0,tare_ms:tare,tare_start:state.autoTare,slots:[3,2,1,...Array(17).fill(0)],
  mb_err:0,err_unacked:0,stat_steams:21,stat_cleans:3,stat_steam_cleans:13,stat_water_ml:3240,water_l:3.24,clean_alarm_l:25,clean_left_s:0,
  steam_power:5,brightness:80,auto_off_min:30,auto_off_heat:1,flush_s:4,hot_water_ml:150,pump_react:1,sm_goals:3,sm_s:30,sm_g:36,
  duty_hw:24,duty_st:14,duty_gp:22,amps:4,pump_out:0,paddle:0,heap:95536,heapMin:86232,psram:4952273,allow_heat:1,allow_hydraulics:1})
 const zeroing=()=>active==='running'&&Date.now()<started
 let lcdMode='shot',shotMode='shot'
 const startBit=()=>({shot:1,smart:4096,brew:8192})[lcdMode]
 function start(mode=tab==='brew'?'brew':lcdMode){
  if(!online||active==='ended')return
  if(zeroing()){
   clearTimeout(zeroTimer)
   active='';el('demoShot').textContent='추출 시연';el('demoLcd').disabled=el('demoReview').disabled=el('demoHeat').disabled=el('demoCup').disabled=false
   wake();return
  }
  if(active==='running'){finishDemo();wake();return}
  shotMode=mode
  brewMode=mode==='brew'
  if(brewMode){
   const p=activeB()
   endAt=Math.max(...p.g.map((g,i)=>p.s[i]+g/p.f[i]))
  }else{
   // Smart preview uses an example trace, never real controller feedback.
   trace=simulate(mode==='smart'?profile('스마트 추출',0):activeE())
   endAt=trace.at(-1)[0]
  }
  // Simulate a steady cup, one tare, then the machine's clock reset. The
  // scale reports gross mass if automatic zero is disabled. Shot mass is net.
  el('demoLcd').disabled=el('demoReview').disabled=el('demoHeat').disabled=el('demoCup').disabled=true
  const wait=state.autoTare&&(brewMode||activeE().sc)
  demoDrive++
  started=Date.now()+(wait?1600:0)
  active='running'
  if(wait)zeroTimer=setTimeout(()=>{
   if(weight!==0){weight=0;tare=++frames}
   wake()
  },900)
  el('demoShot').textContent='시연 종료'
  wake()
 }
 function finishDemo(){
  if(!brewMode)shot++
  frozen=elapsed()
  active='ended'
  el('demoShot').disabled=true
  setTimeout(()=>{
   weight+=brewMode?brewData().got:trace[Math.floor(frozen*10)]?.[3]||0
   active=''
   el('demoLcd').disabled=el('demoReview').disabled=el('demoHeat').disabled=el('demoCup').disabled=!online
   el('demoShot').disabled=!online
   el('demoShot').textContent=tab==='brew'?'브루잉 시연':'추출 시연'
   wake()
  },2200)
 }
 function elapsed(){
  if(active==='ended')return frozen
  return active?Math.min(Math.max(0,Date.now()-started)/1000*(brewMode?4:1),endAt):0
 }
 function pointData(from,count){
  const rows=trace.slice(from,from+count),raw={from,n:rows.length}
  ;['p','f','w','sp'].forEach((key,k)=>raw[key]=rows.map(p=>Math.round(p[k+1]*100)))
  raw.spk=rows.map(p=>p[5])
  if(shotMode==='smart')raw.smart=rows.map(p=>[Math.round(p[1]*6),90,p[3]>0?2:1])
  return raw
 }
 let warmStart=0,boilerOn=true,steamOn=true,boilerStart=0,steamStart=0
 let water=0,waterTimer=0,waterStartMs=0,waterId=0
 function waterEnd(){
  clearTimeout(waterTimer)
  water=0
  el('demoFlush').textContent='물흘리기 시연'
  el('demoHot').textContent='온수 시연'
  wake()
 }
 function waterStart(hot){
  water=hot?3:2
  waterStartMs=Date.now()
  waterId++
  el(hot?'demoHot':'demoFlush').textContent=hot?'온수 종료':'물흘리기 종료'
  const cfg=info()
  waterTimer=setTimeout(waterEnd,hot?(cfg.hot_water_ml||400)*100:cfg.flush_s*1000)
 }
 // These are local machine inputs, independent of the dashboard POST path.
 for(const hot of [false,true])el(hot?'demoHot':'demoFlush').onclick=()=>{
  if(!online)return
  if(water===(hot?3:2))return waterEnd()
  if(machineOps()&(hot?64:32)){waterStart(hot);wake()}
 }
 function doseData(purge){
  if(purge?!(timed&&wandTimer&&!closedAt):!water)return
  const hot=water===3,ms=Date.now()-(purge?openAt:waterStartMs)
  return {kind:purge?'purge':hot?'hot':'flush',id:(purge?session:waterId).toString(16).padStart(8,'0'),
   ms,limit:purge?purgeDs*100:hot?0:info().flush_s*1000,
   ml:hot?Math.floor(ms/100):0,target:hot?info().hot_water_ml:0}
 }
 function warmState(l){
  const now=Date.now()
  if(!boilerOn)Object.assign(l,{state:2,t_hw:26,t_gp:26,tgt_hw:0,preheat_pct:0})
  else if(boilerStart){
   const f=Math.min(1,(now-boilerStart)/6000)
   if(f===1)boilerStart=0
   else Object.assign(l,{state:2,t_hw:26+f*73,t_gp:26+f*67,tgt_hw:99,preheat_pct:f*100})
  }
  if(!steamOn)Object.assign(l,{t_st:26,tgt_st:0})
  else if(steamStart){
   const f=Math.min(1,(now-steamStart)/9000)
   if(f===1)steamStart=0
   else Object.assign(l,{t_st:26+f*149,tgt_st:175})
  }
  l.heat=+boilerOn;l.steam=+steamOn
  if(water){l.act=water;l.flow=water===2?4:10}
 }
 function heatDemo(){
  if(!warmStart)return {}
  const seconds=(Date.now()-warmStart)/1000
  if(seconds>=60){warmStart=0;el('demoHeat').textContent='예열 시연';return {}}
  return {state:2,rdy:0,t_hw:Math.min(99,63+.72*seconds),t_gp:69+.4*seconds,tgt_hw:99,preheat_pct:Math.floor(seconds*100/60)}
 }
 // Synthetic temperature dip and recovery. Use the same paged stream as /live.
 const boot=Date.now()>>>0,steamRows=[]
 let demoDrive=0,session=0,openAt=0,closedAt=0,wandTimer=0,timed=false
 const purgeDs=15
 function machineOps(){
  const steaming=wandTimer&&!closedAt
  let bits=(active==='running'?(2|2048):0)|(steaming?18:0)
  if(water)bits|=2
  if(!steaming&&!active&&!water){
   if(!boilerOn)return 128
   bits|=512|(steamOn?1024:256)
  }
  if(!warmStart&&!boilerStart&&boilerOn){
   if(!steaming&&steamOn&&!steamStart&&!zeroing())bits|=12
   if(!active&&!water)bits|=startBit()|32|64
  }
  return bits
 }
 function sampleWand(end=false){
  const now=Date.now(),ms=steamRows.at(-1)?.[0]===session?now-openAt:0
  if(end||ms>=119975&&!closedAt)closedAt=now
  const off=closedAt?(now-closedAt)/1000:0
  const temp=Math.min(175,175-Math.min(19,Math.floor(((closedAt||now)-openAt)/650))+Math.floor(3*off))
  const state=closedAt?(temp>=175?3:2):1
  const drive=state===1&&active==='running'&&!zeroing()?demoDrive:0
  steamRows.push([session,1450000+openAt-uptime,ms,temp,state===1?190:175,
   Math.min(1000,Math.round((state===1?690:260)+(175-temp)*25+85*Math.sin(ms/850))),5,state+(timed?8:0),drive])
  if(closedAt)el('demoSteam').textContent='스팀 시연'
  if(state===3){clearInterval(wandTimer);wandTimer=0}
 }
 el('demoSteam').onclick=()=>toggleWand(false)
 function toggleWand(short){
  if(!online||!steamOn||steamStart||boilerStart)return
  if(wandTimer&&!closedAt)sampleWand(true)
  else{
   if(wandTimer){clearInterval(wandTimer);sampleWand();steamRows.at(-1)[7]=5}
   session++;openAt=Date.now();closedAt=0;timed=short
   const id=session
   if(timed)setTimeout(()=>{if(id===session&&!closedAt){sampleWand(true);wake()}},purgeDs*100)
   el('demoSteam').textContent='스팀 종료'
   sampleWand();wandTimer=setInterval(sampleWand,250)
  }
  wake()
 }
 function steamData(l,q){
  const from=+q.get('wb')===boot?+q.get('wi'):0
  warmState(l)
  const purge=doseData(true),waterRun=doseData(false)
  l.aux=purge||waterRun
  if(purge&&waterRun)l.water_aux=waterRun
  l.board_ms=l.uptime_ms;l.pump_cmd=l.act===1?35:0
  if(pendingCode&&Date.now()>=expires)deviceList()
  l.client=state.client;l.pair=pendingCode||undefined
  l.ctl=+!!state.client;l.ops=l.ctl?machineOps():0;l.rdy=!!(machineOps()&startBit());l.ticket='00000001';l.purge_ds=purgeDs
  const mode=active?shotMode:lcdMode
  if(mode!=='shot'){
   l.start_op=mode
   l.plan=mode==='smart'?1:state.preset+2
   if(!active)l.scr=mode==='smart'?0:3
   if(mode==='brew'&&!l.brief)l.brief={...brewData(),ps:undefined,rev:activeB().rev}
  }
  l.wand={boot,from,total:steamRows.length,ok:1,rows:steamRows.slice(from,from+20)}
  if(active)l.drive={id:demoDrive,origin_ms:1450000+started-uptime,previewRate:brewMode?4:1,from:0,total:0,ok:1,rows:[],brew:+brewMode,running:+(active==='running')}
  if(active&&!brewMode)l.drive.profile={cur:state.selected,rev:activeE().rev}
  if(wandTimer){
   const point=steamRows.at(-1)
   l.t_st=point[3];l.tgt_st=point[4]
   if(!closedAt){
    l.steam_elapsed_s=Math.floor(point[2]/1000)
    if(!l.act)l.act=4
   }
  }
  return l
 }
 function liveData(from){
  const time=elapsed()
  if(active==='running'&&time>=endAt)finishDemo()
  const isShot=!!active&&!brewMode,going=active==='running',brew=brewMode&&active?brewData():null
  const n=isShot?Math.min(trace.length,1+Math.floor(time*10)):0,p=trace[n-1]
  if(from>n)from=0
  const last=weight+(isShot?p[3]:brew?brew.got:0)
  const set=!zeroing()&&brew?.pour?activeB().f[brew.i]:0
  const [,hw,gp,st]=temperatures(time,0,brew?activeB().t:93)
  const phase=going&&!zeroing()?(brew?3:time<wetEnd?1:time<piEnd?2:3):0
  return {seq:++seq,zero_wait:+zeroing(),tare_start:state.autoTare,heat:1,steam:1,so:0,scale:isShot?activeE().sc:1,sw:last,state:3,link_ok:1,phase,act:going?1:0,scr:active?brewMode?3:2:1,
   brief:brew?{...brew,ps:undefined,rev:brew.ps[brew.cur].rev}:undefined,
   bt:93,prof:activeE().n,rdy:!going,slp:0,err:0,sc:'1;31,7,30,93,5',t_hw:hw,t_gp:gp,t_st:st,tgt_hw:93,tgt_gp:93,tgt_st:175,
   hist_n:n,pi_n:isShot?Math.min(n,Math.round(piEnd*10)):0,shot,pts:pointData(from,Math.min(n-from,40)),pressure:going&&!zeroing()&&isShot?p[1]:0,flow:going&&!zeroing()?(isShot?p[2]:set):0,weight:isShot?p[3]:0,setpoint:set,
   brew_s:going?Math.max(0,time-(isShot?piEnd:0)):0,stop_reason:active==='ended'?'시연 종료':'',mp:9,mf:8,level:98,hb:93,preheat_pct:100,fill_pct:100,
   uptime_ms:1450000+Date.now()-uptime,pm:0,adc_bad_total:0,...heatDemo()}
 }
 function brewData(){
  const p=activeB(),st=brewMode&&active?active==='running'?1:2:0,t=st?elapsed():0
  const left=p.g.map((g,j)=>Math.max(0,g-Math.max(0,t-p.s[j])*p.f[j]))
  const got=p.g.reduce((a,g,j)=>a+g-left[j],0)
  const i=p.s.filter(s=>s<=t).length-1
  return {cur:state.preset,ps:state.brewing,st,i,el:t,pour:st===1&&!zeroing()&&left[i]>0,got,sw:weight+got,left,tc:temperatures(t,0,p.t)[2],end:st===2?'시연 종료':''}
 }
 function command(req){
  const {cmd,v}=req
  const ok=(code='ok',msg='')=>json({cmd,v,ok:true,code,msg,applied_ms:code==='accepted'?1450000+Date.now()-uptime:undefined,aux:['purge','flush','hot'].includes(cmd)?doseData(cmd==='purge'):undefined})
  const bad=()=>json({ok:false,code:'conflict',msg:'가상 머신의 프로필을 확인하세요.'})
  if(req.pl===24&&cmd==='pair'&&!state.client&&!pendingCode){
   pendingCode=1000+Math.floor(Math.random()*9000)
   expires=Date.now()+120000
   deviceList()
   return ok('pending')
  }
  if(!state.client)return json({ok:false,code:'off'})
  if(req.pl===23){
   const bits=machineOps()
   if(cmd.startsWith('end')){
    const dose=doseData(cmd==='endpurge')
    if(!dose||cmd!=='end'+dose.kind||req.rev!==dose.id)return json({ok:false,code:'changed'})
    if(dose.kind==='purge')sampleWand(true)
    else waterEnd()
   }else if(cmd==='brewoff'){
    if(active==='running')start()
   }else if(cmd==='stop'||cmd==='soff'){
    if(wandTimer&&!closedAt)sampleWand(true)
    if(cmd==='stop'&&water)waterEnd()
    if(cmd==='stop'&&active==='running')start()
   }else if(cmd===lcdMode&&(bits&startBit()))start(cmd)
   else if(cmd==='flush'&&(bits&32))waterStart(false)
   else if(cmd==='hot'&&(bits&64))waterStart(true)
   else if(cmd==='heat'&&(bits&128)){boilerOn=true;boilerStart=Date.now()}
   else if(cmd==='sheat'&&(bits&256)){steamOn=true;steamStart=Date.now()}
   else if(cmd==='hoff'&&(bits&512)){
    boilerOn=steamOn=false
    warmStart=boilerStart=steamStart=0
    el('demoHeat').textContent='예열 시연'
   }else if(cmd==='shoff'&&(bits&1024)){steamOn=false;steamStart=0}
   else if((cmd==='steam'||cmd==='purge')&&(bits&4))toggleWand(cmd==='purge')
   else return bad()
   wake();return ok('accepted')
  }
  if(active||cmd!=='tare'&&(water||wandTimer&&!closedAt))return bad()
  if(cmd==='probe')return ok('rx',req.key)
  if(cmd==='tare'){weight=0;tare=++frames;return ok('sent')}
  const b=['preset','bsend','bset'].includes(cmd)
  if(cmd==='atare'&&(v===0||v===1))state.autoTare=v
  else if(['preset','pick'].includes(cmd)){
   const prev=b?state.brewing[v]:state.espresso.find(p=>p.i===v)
   if(!prev||req.rev&&prev.rev!==req.rev)return bad()
   state[b?'preset':'selected']=v
  }
  else if(b){
   const prev=state.brewing[v]
   if(!prev||req.rev&&prev.rev!==req.rev)return bad()
   const p=req.bp.split(';').map(s=>s.split(',').map(Number))
   const col=i=>p.map(r=>r[i])
   state.brewing[v]={t:req.bt,n:p.length,g:col(0),s:col(1),f:col(2),ri:col(3),ro:p.map(([g,,f])=>g/f>4?2.5:0),rev:rev()}
   if(cmd==='bsend')state.preset=v
  }else{
   let d=state.espresso.find(p=>p.i===v)
   if(cmd==='padd'){
    if(d)return bad()
    d=profile('',v,0);state.espresso.push(d)
   }
   if(!d||req.rev&&d.rev!==req.rev)return bad()
   if(req.nh)d.n=new TextDecoder().decode(new Uint8Array(req.nh.match(/../g).map(x=>parseInt(x,16))))
   if(req.pi)d.pi=req.pi.split(',').map(Number)
   if(req.s){
    for(const k of ['m','sc','w','k'])d[k]=req[k]
    d.mhi=d.k?8:12
    if(req.linear)d.linear=1;else delete d.linear
    d.s=req.s.split(';').map(r=>r.split(',').map(Number))
    d.tg=d.sc&&d.s.at(-1)[3]===1?d.s.at(-1)[5]:0
   }
   d.rev=rev()
   if(cmd!=='pset')state.selected=v
  }
  persist()
  return ok(cmd==='atare'?'saved':req.pl===12?'selected':'ok')
 }
 window.fetch=async(url,init={})=>{
  const {pathname:path,searchParams:q}=new URL(url,'https://preview.invalid/')
  await new Promise(resolve=>setTimeout(resolve,32))
  if(init.signal?.aborted||!online)throw Error('가상 머신 연결 끊김')
  const from=Number(q.get('from'))
  switch(path){
   case '/session':return json({dev:'0000000000000001',fw:'Primus 미리보기',csrf:'x'.repeat(32)})
   case '/info':return json(info())
   case '/live':return json(steamData(liveData(from),q))
   case '/brew':return json(brewData())
   case '/prof':return json(q.has('i')?detail(state.espresso.find(p=>p.i===Number(q.get('i')))):desc())
   case '/history':{
    const slot=Number(q.get('slot')),r=shots[slot]
    if(!r)return json({empty:true})
    const data={slot,seq:3-slot,n:r.points.length,duration:r.points.at(-1)[0],name:r.name,final:r.points.at(-1)[3],target:36,drop_ms:4900}
    if(q.has('from')){
     if(!from&&r.smart)data.smart_result={end:r.end,drop_ms:r.drop_ms,finish:[25,360,24000,340,185,2,362]}
     const rows=r.points.slice(from,from+160)
     data.from=from
     data.points=rows.map(([t,p,f,,sp])=>[t,p,f,sp].map(n=>Math.round(n*100)).concat(t<r.piEnd?128:0))
     // Include both legacy slots and the newer machine weight format.
     if(slot===1)data.w=rows.map(p=>Math.round(p[3]*100))
    }
    return json(data)
   }
   case '/shot':return json({shot,...pointData(from,200)})
   case '/ctl':return command(JSON.parse(init.body))
   default:throw Error('미리보기 전용')
  }
 }
 el('demoHeat').onclick=()=>{
  if(active||water||!online)return
  boilerOn=steamOn=true;boilerStart=steamStart=0
  warmStart=warmStart?0:Date.now()
  el('demoHeat').textContent=warmStart?'예열 종료':'예열 시연'
  wake()
 }
 el('demoLcd').onclick=()=>{
  if(active)return
  lcdMode={shot:'smart',smart:'brew',brew:'shot'}[lcdMode]
  el('demoLcd').textContent='LCD · '+(lcdMode==='smart'?'스마트 추출':lcdMode==='brew'?'브루잉':'홈')
  wake()
 }
 el('demoShot').onclick=()=>{
  if(water||!boilerOn||boilerStart)return
  warmStart=0;el('demoHeat').textContent='예열 시연';start()
 }
 el('demoCup').onclick=()=>{
  if(active||!online)return
  cup=!cup;weight=cup?emptyCup:0
  el('demoCup').textContent=cup?'컵 내리기':'빈 컵 올리기'
  wake()
 }
 el('demoOnline').onclick=()=>{
  online=!online
  el('demoLcd').disabled=el('demoReview').disabled=el('demoHeat').disabled=el('demoCup').disabled=!online||!!active
  el('demoShot').disabled=!online||active==='ended'
  el('demoOnline').textContent=online?'연결 끊기':'다시 연결'
  window.dispatchEvent(new Event(online?'online':'offline'))
 }
 window.addEventListener('DOMContentLoaded',()=>{
  const select=()=>{el('demoShot').textContent=active==='running'?'시연 종료':tab==='brew'?'브루잉 시연':'추출 시연'}
  document.addEventListener('click',select)
 })
})()

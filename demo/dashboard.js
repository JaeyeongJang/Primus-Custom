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
 const state={selected:6,preset:0,espresso,brewing,autoTare:1}
 try{Object.assign(state,JSON.parse(localStorage.getItem('primus-preview-machine')||'{}'))}catch{}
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
  const steam=148.6+1.6*Math.sin(t*.33+.2*i)-.45*Math.sin(t*.69+i)-.6*i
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
 const records=['에티오피아 구지','Classic Espresso','콜롬비아 디카페인']
 const shots=records.map((name,i)=>{
  const seconds=[28,32,24][i],pi=[6,4,0][i]
  return {name,time:Date.now()-1000*(180+i*86400),mode:'espresso',temp:93-i,end:'목표 무게 도달',
   piEnd:pi||null,points:range(seconds*10+1,j=>sample(j,i,seconds,pi)),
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
 try{if(!localStorage.getItem('primus-preview-shots'))localStorage.setItem('primus-preview-shots',JSON.stringify(examples))}catch{}
 const info=()=>({edit:1,recipe_api:1,scale_link:2,scale_kind:'BOOKOO',model:1,registered:'BOOKOO Mini',battery:86,scale_stage:6,scale_error:0,links:1,
  viewers:1,wifi_dbm:-48,age_ms:24,frames:++frames,tare_g:0,tare_ms:tare,tare_start:state.autoTare,slots:[3,2,1,...Array(17).fill(0)],
  mb_err:0,err_unacked:0,stat_steams:21,stat_cleans:3,stat_steam_cleans:13,stat_water_ml:3240,water_l:3.24,clean_alarm_l:25,clean_left_s:0,
  steam_power:5,brightness:80,auto_off_min:30,auto_off_heat:1,flush_s:4,hot_water_ml:150,pump_react:1,sm_goals:3,sm_s:30,sm_g:36,
  duty_hw:24,duty_st:14,duty_gp:22,amps:4,pump_out:0,paddle:0,heap:95536,heapMin:86232,psram:4952273,allow_heat:1,allow_hydraulics:1})
 const zeroing=()=>active==='running'&&Date.now()<started
 function start(){
  if(!online||active==='ended')return
  if(zeroing()){
   clearTimeout(zeroTimer)
   active='';el('demoCup').disabled=false
   wake();return
  }
  if(active==='running'){finishDemo();wake();return}
  brewMode=tab==='brew'
  if(brewMode){
   const p=activeB()
   endAt=Math.max(...p.g.map((g,i)=>p.s[i]+g/p.f[i]))
  }else{
   trace=simulate(activeE())
   endAt=trace.at(-1)[0]
  }
  // Simulate a steady cup, one tare, then the machine's clock reset. The
  // scale reports gross mass if automatic zero is disabled. Shot mass is net.
  el('demoCup').disabled=true
  const wait=state.autoTare&&(brewMode||activeE().sc)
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
   el('demoCup').disabled=!online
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
  return raw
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
   bt:93,prof:activeE().n,rdy:!going,slp:0,err:0,sc:'1;31,7,30,93,5',t_hw:hw,t_gp:gp,t_st:st,tgt_hw:93,tgt_gp:93,tgt_st:150,
   hist_n:n,pi_n:isShot?Math.min(n,Math.round(piEnd*10)):0,shot,pts:pointData(from,Math.min(n-from,40)),pressure:going&&!zeroing()&&isShot?p[1]:0,flow:going&&!zeroing()?(isShot?p[2]:set):0,weight:isShot?p[3]:0,setpoint:set,
   brew_s:going?Math.max(0,time-(isShot?piEnd:0)):0,stop_reason:active==='ended'?'시연 종료':'',mp:9,mf:8,level:98,hb:93,preheat_pct:100,fill_pct:100,
   uptime_ms:1450000+Date.now()-uptime,pm:0,adc_bad_total:0}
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
  const ok=(code='ok',msg='')=>json({cmd,v,ok:true,code,msg})
  const bad=()=>json({ok:false,code:'conflict',msg:'가상 머신의 프로필을 확인하세요.'})
  if(active)return bad()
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
    d.s=req.s.split(';').map(r=>r.split(',').map(Number))
    d.tg=d.sc&&d.s.at(-1)[3]===1?d.s.at(-1)[5]:0
   }
   d.rev=rev()
   if(cmd!=='pset')state.selected=v
  }
  try{localStorage.setItem('primus-preview-machine',JSON.stringify(state))}catch{}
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
   case '/live':return json(liveData(from))
   case '/brew':return json(brewData())
   case '/prof':return json(q.has('i')?detail(state.espresso.find(p=>p.i===Number(q.get('i')))):desc())
   case '/history':{
    const slot=Number(q.get('slot')),r=shots[slot]
    if(!r)return json({empty:true})
    const data={slot,seq:3-slot,n:r.points.length,duration:r.points.at(-1)[0],name:r.name,final:r.points.at(-1)[3],target:36,drop_ms:4900}
    if(q.has('from'))Object.assign(data,{from,points:r.points.slice(from,from+160).map(([t,p,f,,sp])=>[t,p,f,sp].map(n=>Math.round(n*100)).concat(t<r.piEnd?128:0))})
    return json(data)
   }
   case '/shot':return json({shot,...pointData(from,200)})
   case '/ctl':return command(JSON.parse(init.body))
   default:throw Error('미리보기 전용')
  }
 }
 el('demoShot').onclick=start
 el('demoCup').onclick=()=>{
  if(active||!online)return
  cup=!cup;weight=cup?emptyCup:0
  el('demoCup').textContent=cup?'컵 내리기':'빈 컵 올리기'
  wake()
 }
 el('demoOnline').onclick=()=>{
  online=!online
  el('demoCup').disabled=!online||!!active
  el('demoShot').disabled=!online||active==='ended'
  el('demoOnline').textContent=online?'연결 끊기':'다시 연결'
  window.dispatchEvent(new Event(online?'online':'offline'))
 }
 window.addEventListener('DOMContentLoaded',()=>{
  // Keep older local trials accessible and include thermal examples on upgrade.
  if(!history.some(r=>r.temps?.length))history=[...examples,...history].slice(0,20)
  result=history[0]
  const select=()=>{el('demoShot').textContent=active==='running'?'시연 종료':tab==='brew'?'브루잉 시연':'추출 시연'}
  document.addEventListener('click',select)
 })
})()

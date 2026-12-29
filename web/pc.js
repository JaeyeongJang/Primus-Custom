// Loaded only by server.py for the older HTTP-only firmware. The standalone
// demo and on-device PWA have no access to these endpoints or controls.
'use strict'
if(location.hostname==='127.0.0.1'&&location.protocol==='http:'){
 let sid='',link='',status=null,armed=false,offline=false,stopRequested=false
 let flying=false,session=0,nextAction=0,pollTimer
 const helper={
  disarm(){armed=false},
  onStart(){stopRequested=false},
  view(recording,espresso){
   const l=status?.live,b=status?.brew
   const allowed=online()&&l?.ctl
   return {
    name:offline?'연결 끊김':link,offline,
    values:l?[0,l.pressure*100,l.flow*100,(l.sw??l.weight)*100]:null,
    phase:armed?'임시 적용 완료':'연결됨',
    disabled:!allowed||(recording?espresso&&l?.paddle_mode:!b||l?.act||l?.err||l?.mo||l?.slp||!b?.ctl||Date.now()<nextAction||armed&&!l?.rdy),
    button:armed?'실제 추출 시작':'머신에 임시 적용',
    hint:offline?'머신에서 직접 상태를 확인하세요.':recording?'현장에서 지켜보고 필요하면 머신에서 정지하세요.':
     !l?.ctl?'머신에서 원격 조작을 허용하세요.':!b?'머신에서 브루잉 화면을 열거나 에스프레소를 시작하세요.':
     armed?(l.nw||'현장에서만 시작하세요.'):'저장된 프리셋을 덮어쓰지 않습니다.',
    foot:offline?'마지막 수신값':'Naoken · 로컬 수신'
   }
  }
 }
 async function request(path,data){
  const headers={'Content-Type':'application/json'}
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),5000)
  try{
   const res=await fetch(path,{cache:'no-store',method:'POST',headers,body:JSON.stringify(data),signal:controller.signal,redirect:'error'})
   const body=await res.text()
   let x
   try{x=JSON.parse(body)}catch{}
   insist(res.ok&&x&&!x.error&&x.ok!==false,x?.error||x?.msg||(res.status===429?'요청 간격을 확인하세요.':'머신 연결과 PIN, 원격 조작 설정을 확인하세요.'))
   return x
  }finally{clearTimeout(timer)}
 }
 async function login(){
  const pin=$('pin').value;$('pin').value=''
  const ip=$('ip').value.trim()
  const session=await request('/session',{ip,pin})
  sid=session.sid;link=ip
 }
 function readDevice(from=0){return request('/read',{sid,from})}
 function brewPlan(br){
  const p=br.ps[br.cur]
  return E.plan({name:br.tn||'브루잉 '+(br.cur+1),dose:null,temp:p.t,rows:Array.from({length:p.n},(_,i)=>[p.g[i],p.s[i],p.f[i],p.ri[i]])})
 }
 function same(br,p){
  if(!br||br.cur!==3)return false
  const a=brewPlan(br)
  return a.temp===p.temp&&JSON.stringify(a.rows)===JSON.stringify(p.rows)
 }
 function toHex(name){
  const enc=new TextEncoder();let bytes=''
  for(const c of name){const b=enc.encode(c);if(bytes.length+b.length*2>64)break
  bytes+=Array.from(b,v=>v.toString(16).padStart(2,'0')).join('')}
  return bytes
 }
 function tempCmd(p){
  const a=E.plan(p)
  return {cmd:'btmp',bt:a.temp,nh:toHex(a.name),bp:a.rows.map(([g,t,f,u])=>[g,t,f,u,g/f>4?2.5:0].join(',')).join(';')}
 }
 async function command(c){
  const x=await request('/action',{sid,command:c,expected:c.cmd==='bgo'?tempCmd(plan):undefined})
  insist(x.ok===true&&x.cmd===c.cmd,'응답을 확인하지 못했습니다. 머신에서 직접 확인하세요.')
  nextAction=Date.now()+800
 }
 function addPoint(t,p,f,w){
  if(!run||![t,p,f,w].every(Number.isFinite))return
  const point=[Math.round(t*1000),Math.round(p*100),Math.round(f*100),Math.round(w*100)]
  if(point[0]>(run.samples.at(-1)?.[0]??-1))run.samples.push(point)
 }
 function consume({live:l,brew:b}){
  insist(l&&Number.isInteger(l.act)&&Number.isInteger(l.scr)&&typeof l.pressure==='number'&&(l.scr!==3||b),'지원되는 Naoken 응답이 아닙니다.')
  status={live:l,brew:b,at:Date.now()}
  if(armed&&!same(b,plan))armed=false
  if(b?.st===1){
   if(!run){
     let used=null
     try{used=armed&&same(b,plan)?plan:brewPlan(b)}catch{}
     startRecord({mode:'brew',plan:used,name:used?.name||'브루잉',temp:b.ps[b.cur]?.t??null})
   }
   addPoint(b.el,l.pressure,b.pour?l.flow:0,b.got)
  }else if(run?.mode==='brew'){
    const last=run.samples.at(-1)
    if(last&&b&&[2,3].includes(b.st)&&Math.round(b.got*100)!==last[3])last[3]=Math.round(b.got*100)
    finish(b?.st===2?'complete':b?.st===3?'stopped':'ended')
  }else{
    const shot=l.act===1&&l.scr===2
    if(shot&&!run)startRecord({mode:'espresso',name:l.prof||'에스프레소',temp:l.bt??null})
    if(run?.mode==='espresso'){
      const a=l.pts
      if(a&&a.from===run.samples.length&&a.n){
        for(let k=0;k<a.n;k++)run.samples.push([(a.from+k)*100,a.p[k],a.f[k],a.w[k]])
      }else if(!l.hist_n&&shot)addPoint(l.brew_s,l.pressure,l.flow,l.weight)
      if(!shot&&(!a?.n||run.samples.length>=l.hist_n))finish(stopRequested?'stopped':'ended')
    }
  }
 }
 async function poll(){
  if(!machine||busy||offline||flying)return
  flying=true
  const gen=session
  try{
   const x=await readDevice(run?.mode==='espresso'?run.samples.length:0)
   if(session===gen&&!busy)consume(x)
  }catch(e){
   if(session===gen){offline=true;armed=false;note('수신이 끊겼습니다. 머신에서 직접 상태를 확인하고 필요하면 정지하세요. '+e.message)}
  }finally{flying=false;paint()}
 }
 function online(){
  return !offline&&status&&Date.now()-status.at<2500
 }
 function checkBrew(x,start){
  const {live:l,brew:b}=x
  insist(l.scr===3&&b,'먼저 머신 LCD에서 브루잉 화면을 열어 주세요.')
  insist(l.ctl&&b.ctl&&!l.act&&!l.err&&!l.mo&&!l.slp&&b.st!==1,'대기 상태와 원격 조작 허용을 확인하세요.')
  if(start){
   insist(same(b,plan),'임시 프로필이 바뀌었습니다. 다시 적용하세요.')
   insist(l.rdy&&l.link_ok&&!l.paddle_mode,l.nw||'예열, 패들, 저울과 연결을 확인하세요.')
  }
 }
 $('connect').onclick=()=>{
  if(machine===helper){
   if(run&&!offline)return note('추출 중에는 머신 연결을 변경할 수 없습니다.')
   dialog('로컬 연결','<p id="address"></p><p>연결을 종료해도 머신은 정지하지 않습니다. 가상 머신으로 돌아갑니다.</p>','연결 종료',async()=>{
    session++
    clearInterval(pollTimer)
    await request('/disconnect',{sid}).catch(()=>{})
    if(run)finish('ended')
    sid=link='';machine=null;status=null;offline=false;selectPlan(plan);note()
   });set('address',link);return
  }
  dialog('Naoken 연결','<p>같은 공유기에서 웹 연결을 켜세요. PIN은 내부망 HTTP로 전달됩니다. 신뢰하는 네트워크에서만 이용하세요.</p><label>머신 IPv4 주소<input id="ip" placeholder="예) 172.30.1.5"></label><label>웹 PIN<input id="pin" autocomplete="off" inputmode="numeric" maxlength="6" type="password" placeholder="LCD의 6자리 숫자"></label>','로컬 연결',async()=>{
    await login()
    const x=await readDevice()
    session++;machine=helper;armed=offline=false;result=null;note()
    try{consume(x)}catch(e){machine=null;throw e}
    pollTimer=setInterval(poll,400)
    switchTab('home')
  })
 }
 $('play').onclick=async()=>{
  if(!machine)return playDemo()
  if(run){
   const stop=run.mode==='brew'?'bstop':'stop'
   busy=true;paint()
   try{await command({cmd:stop});stopRequested=true;note('정지 응답을 받았습니다. 머신 정지를 확인하세요.')}
   catch(e){note(e.message+' 머신에서 직접 정지하세요.')}
   finally{busy=false;paint()}
   return
  }
  const start=armed
  dialog(start?'실제 브루잉 시작':'임시 프로필 적용','<p id="target"></p>'+table(plan)+(start?'<p>뜨거운 물이 나옵니다. 연결 장애 시 머신에서 직접 정지하세요.</p><label class="line"><input id="attend" type="checkbox">머신 옆에서 컵과 추출 준비를 확인했습니다.</label>':'<p>머신의 임시 설정만 교체합니다. 기존 프리셋은 유지되며 추출은 별도로 시작합니다.</p>'),start?'실제 추출 시작':'머신에 적용',async()=>{
    insist(!run&&online()&&machine===helper,'상태를 다시 확인하세요.')
    if(start)insist($('attend').checked&&armed,'준비 상태와 임시 적용 여부를 확인하세요.')
    const x=await readDevice()
    checkBrew(x,start)
    try{
      await command(start?{cmd:'bgo',confirm:1}:tempCmd(plan))
      const after=await readDevice()
      if(!start)insist(same(after.brew,plan),'머신 재조회 값이 다릅니다. 적용 내용을 확인하세요.')
      armed=true;consume(after)
      if(start&&!run){armed=false;note('명령 후 상태를 확인할 수 없습니다. 머신을 확인하세요.')}
      else if(!start)note('임시 적용을 확인했습니다. 준비가 끝나면 실제 추출 시작을 눌러 주세요.')
    }catch(e){armed=false;$('dialog').close();note('명령을 다시 보내지 마세요. 머신을 직접 확인하세요. '+e.message)}
  })
  set('target',link+' · '+plan.name+' · '+detail(plan))
 }
}

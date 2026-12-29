let csrf='',sending=false,cooldown=0,draft
const probes=document.querySelectorAll('[data-probe]')
function locked(){
 if(!csrf||!connected||!live||Date.now()-stamp>2600)return '연결과 로그인을 확인해 주세요.'
 if(!info?.edit)return '머신 설정 → 웹 연결 → 원격 조작 허용을 켠 뒤 홈으로 돌아오세요.'
 if(!live.link_ok||live.scr!==1||live.act||live.err||live.slp||live.mo||run)return '머신이 정상 대기 상태이고 LCD가 홈이어야 합니다.'
 return ''
}
function selectionLock(){
 return locked()||(![2,3].includes(live.state)?'예열 또는 준비 상태에서 사용할 수 있습니다.':'')
}
function refreshControls(){
 const reason=locked(),blocked=!!reason||sending||Date.now()<cooldown,wait=selectionLock(),transferWait=transferLock()
 text('permission',reason||'머신 화면을 터치한 뒤에는 3초간 기다려 주세요.')
 const scaleWait=wait||(!num(live.sw)||info.scale_link!==2||info.scale_off?'저울 연결과 무게 수신을 확인하세요.':
   info.tare_pending||info.taring?'영점 처리 중입니다.':'')
 const auto=live?.tare_start??info?.tare_start
 const available=live?.tare_start!=null
 $('autoTare').disabled=blocked||!!wait||!available||!!live?.zero_wait
 $('autoTare').setAttribute('aria-checked',String(!!auto))
 $('autoHint').classList.toggle('active',!!live?.zero_wait)
 text('autoHint',live?.zero_wait?'컵 무게가 안정되면 저울을 0 g으로 맞춥니다.':
  live?.paddle_mode&&run?'패들로 시작한 추출은 영점 대기 없이 진행합니다.':
  auto==null?'머신 설정 확인 중':!available?'머신의 저울 설정에서 변경하세요.':
  live?.so||info?.scale_off?'저울 사용이 꺼져 있습니다. 머신에서 저울을 켜 주세요.':
  !num(live?.sw)?'저울을 연결하고 컵을 올려 주세요.':
  auto&&details.get(profiles?.cur)?.sc===0?'선택한 에스프레소 프로필은 저울 사용이 꺼져 있습니다.':
  auto?'컵을 올리고 시작하세요. 버튼 추출과 브루잉 첫 주입 전에 영점을 맞춥니다.':'자동 영점이 꺼져 있습니다. 추출 전에 수동으로 맞춰 주세요.')
 $('tare').disabled=blocked||!!scaleWait||!!live?.zero_wait
 text('tareHint',live?.zero_wait?'영점 확인 후 펌프가 시작됩니다.':run?'추출 중에는 영점 조절을 할 수 없습니다.':scaleWait||'빈 잔을 올리고 무게가 안정되면 눌러 주세요.')
 for(const k of ['E','B']){
  const b=k==='B',slot=b?preset:selected,cur=b?br?.cur:profiles?.cur,view=shelves[k]
  const valid=b?slot>=0&&slot<3&&br?.ps[slot]:profiles?.list.some(p=>p.i===slot)&&detail?.i===slot
  const queued=jobs[jobKey(b,slot)],canStore=dbAvailable()&&!sending
  $('apply'+k).disabled=blocked||!!wait||!valid||cur===slot||!!queued
  $('new'+k).disabled=!canStore
  $('copy'+k).disabled=!canStore||!valid||(!b&&!detail?.s?.length)
  $('edit'+k).disabled=sending||!valid||(!b&&!!detail.t)
  for(const id of ['change','remove','clone'])$(id+k).disabled=!canStore
  $('send'+k).disabled=blocked||!!transferWait||!currentRecipe(b)||!(b?br:profiles)
  text('hint'+k,!dbAvailable()?'처음에는 머신에 로그인하고 브라우저 저장 공간을 허용하세요.':
   view.local?(!currentRecipe(b)?'':transferWait||'머신에 보내도 추출은 자동으로 시작되지 않습니다.'):
   !valid?'':queued?'미전송 수정본이 있습니다.':wait||(cur===slot?'현재 머신에 적용 중입니다.':'프로필을 적용해도 추출은 자동으로 시작되지 않습니다.'))
 }
 for(const b of probes)b.disabled=blocked
 const library=draft?.library,local=draft&&!library&&queueMode(draft)
 $('save').disabled=library?sending||!dbAvailable():local?sending:blocked
 text('save',library?'보관함에 저장':local?'이 기기에 저장 · 자동 동기화':'머신에 저장')
 text('hint',library?'이 브라우저에만 저장합니다. 머신에는 따로 전송할 수 있습니다.':
  local?'연결 및 원격 조작 허용 후 머신 홈에서 자동 저장됩니다.':reason||'머신에 저장합니다. 추출은 시작되지 않습니다.')
 $('cancel').disabled=sending
 if(transfer){
  $('cancelSend').disabled=$('targetSlot').disabled=sending
  $('sendNow').disabled=blocked||!!transferWait||!transfer.target||!dbAvailable()
  text('sendHint',transferWait||'선택 후 머신에서 직접 추출을 시작하세요.')
 }
}
async function command(out,task){
 if(sending||locked()||Date.now()<cooldown)return
 sending=true;refreshControls();text(out,'머신 응답 대기 중…')
 try{await task()}catch(e){text(out,e.message||'연결을 확인하세요.')}
 finally{sending=false;cooldown=Date.now()+850;refreshControls();setTimeout(refreshControls,860)}
}
function post(data){return exchange(()=>writeOnce(data))}
async function writeOnce(data){
 const body=JSON.stringify({pl:9,...data})
 if(locked())throw Error(locked())
 if(body.length>4096)throw Error('단계 데이터가 너무 큽니다.')
 const abort=new AbortController(),timer=setTimeout(()=>abort.abort(),4500)
 let a
 try{
  const r=await fetch('/ctl',{method:'POST',redirect:'error',signal:abort.signal,headers:{'Content-Type':'application/json','X-NK-CSRF':csrf},body})
  a=await r.json()
  if(!r.ok||!a.ok)throw Error('refused')
 }catch{
  if(a)throw Object.assign(Error(a.code==='busy'?'머신 홈에서 3초 이상 기다려 주세요.':(a.msg||'요청 거절')+' · '+(a.code||'')),{code:a.code})
  throw Error('응답 미확인 · 자동 재전송하지 않습니다. 머신에서 확인하세요.')
 }finally{clearTimeout(timer)}
 if(a.cmd!==data.cmd)throw Error('응답 불일치 · 머신에서 확인하세요.')
 return a
}
for(const b of probes)b.onclick=()=>command('ack',async()=>{
 const key=b.dataset.probe,v=100+crypto.getRandomValues(new Uint16Array(1))[0]%900
 const a=await post({cmd:'probe',key,v})
 if(a.v!==v||a.msg!==key||a.code!=='rx')throw Error('시험 번호 불일치')
 text('ack',b.textContent+' 신호 수신 확인 · WEB TEST '+v+' · 실제 작동 없음')
})
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
const field=(label,id,v,min,max,step=1)=>'<label>'+label+'<input required type="number" inputmode="decimal" id="'+id+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+esc(v)+'"></label>'
const choice=(label,id,v,items)=>'<label>'+label+'<select id="'+id+'">'+items.map((t,i)=>'<option value="'+i+'" '+(i===v?'selected':'')+'>'+t+'</option>').join('')+'</select></label>'
const val=id=>Number($(id).value)
const stepLimit=()=>draft.b?13:120
function addRow(row){
 const list=$('steps'),n=list.children.length,b=draft.b,id='r'+n+'_'
 if(n>=stepLimit())return
 const [x,t,r,c,h,e]=row||(b?[40,n?Math.min(600,val('r'+(n-1)+'_1')+30):0,4,0]:[2,5,0,0,0,0])
 const contents=b?
  field('주입량 g',id+0,x,5,500,5)+field('시작 시각 s',id+1,t,0,n?600:0,5)+field('유량 mL/s',id+2,r,.5,10,.5)+field('램프업 s',id+3,c,0,600,.5):
  field('목표 '+unit(draft.base.k),id+0,x,0,draft.base.mhi,.1)+field('시간 s',id+1,t,1,120,.5)+field('램프 s',id+2,r,0,120,.5)+
  choice('종료 조건',id+3,c,['없음','무게 g','압력 bar','유량 mL/s'])+choice('방향',id+4,h,['이하','이상'])+field('종료값',id+5,e,0,100,.1)
 list.insertAdjacentHTML('beforeend','<fieldset><legend>'+(b?n?n+'차 주입':'적심':(n+1)+'단계')+'</legend><div class="inputs'+(b?' brewFields':'')+'">'+contents+'</div></fieldset>')
 if(b&&!n)$(id+1).readOnly=true
}
function labelGoal(){
 const list=$('steps')
 if(!list)return
 const n=list.children.length
 $('add').disabled=n>=stepLimit()
 $('drop').disabled=n<=1
 text('stepCount',n+' / '+stepLimit())
 if(draft.b)return
 for(const [j,row] of Array.from(list.children).entries()){
  const c=val('r'+j+'_3'),last=j===n-1&&c===1
  const input=row.querySelector('label:last-child input')
  input.id=last?'tg':'r'+j+'_5'
  input.parentElement.firstChild.nodeValue=last?'목표 무게 g':(['종료값','종료 무게 g','종료 압력 bar','종료 유량 mL/s'][c])
  input.disabled=!c
  input.step=c===1?.5:.1
  input.min=[0,.5,.5,.1][c];input.max=[100,100,12,8][c]
  const direction=$('r'+j+'_4')
  direction.disabled=c<2
  for(const opt of direction.options)opt.textContent=c<2?(c?'도달':'—'):(+opt.value?'이상':'이하')
 }
}
function openEdit(b){
 const i=b?preset:selected,d=b?project(true,i,br.ps[i]):detail
 showEditor({b,i,base:d,previous:jobs[jobKey(b,i)],title:b?brewName(i):d.n})
}
function showEditor(data){
 draft=data
 const {b,base:d,library,title,previous}=draft,p=d.pi
 text('editTitle',library?(b?'브루잉':'에스프레소')+' 프로필 '+(draft.item?'수정':'추가'):title+' 수정')
 text('saved','')
 text('feedback',previous&&jobState(previous)==='review'?
  '이전 수정본의 목표는 '+previous.req.tg+' g입니다. 마지막 단계의 종료 조건을 확인해 주세요.':'')
 const editable=b||(!d.b&&d.s)
 const name=(library||(!b&&!d.b))?'<label class="wide">프로필 이름<input id="nm" required autocomplete="off" maxlength="'+(b?32:24)+'" placeholder="예) '+(b?'과테말라 핸드드립':'오늘의 에스프레소')+'" value="'+esc(library?title:d.n)+'"></label>':''
 let s='<div class="inputs">'+name
 if(b)s+=field('목표 온도 °C','bt',d.t,70,98)
 else if(editable){
  if(library)s+=choice('제어 방식','kind',d.k,['압력','유량'])
  s+=field('최대 '+unit(d.k),'top',d.m,d.mlo,d.mhi,.5)+choice('저울','useScale',d.sc,['사용 안 함','사용'])+field('최대 무게 g','wmax',d.w,10,100)
 }
 s+='</div>'
 if(!b)s+='<details '+(p[0]||!editable?'open':'')+'><summary>프리인퓨전 <span id="piLabel" class="sub"></span></summary><div class="inputs">'+
  choice('종료 기준','pi0',p[0],['꺼짐','시간','부피'])+choice('방식','pi1',p[1],['압력','유량'])+
  field('압력 bar','pi2',p[2],0,6,.1)+field('유량 mL/s','pi3',p[3],0,6,.1)+field('시간 s','pi4',p[4],0,30)+field('부피 mL','pi5',p[5],0,60)+field('대기 s','pi6',p[6],0,30)+'</div></details>'
 $('fields').innerHTML=s+(editable?
  '<div class="stepsBar"><h3>'+(b?'주입 순서':'추출 단계')+' <span class="sub" id="stepCount"></span></h3><button type="button" id="drop">마지막 삭제</button></div><p class="sub">'+
  (b?'적심은 0초에 시작합니다. 유량은 0.5~9 mL/s이고 10을 입력하면 최대 유량을 사용합니다.':'단계 시간은 1~120초입니다. 마지막 단계의 종료 조건을 무게로 설정하면 목표 무게로 사용합니다.')+
  '</p><div id="steps"></div><button type="button" id="add" class="soft">'+icon('plus')+(b?'주입 추가':'단계 추가')+'</button>':
  '<p class="sub">기본 프로필의 단계는 보관함에 복사한 뒤 수정할 수 있습니다.</p>')
 if(!b){
  $('pi0').onchange=()=>text('piLabel',['꺼짐','시간','부피'][val('pi0')])
  $('pi0').onchange()
 }
 if($('steps')){
  const rows=b?d.g.map((g,j)=>[g,d.s[j],d.f[j],d.ri[j]]):d.s
  rows.forEach(addRow)
  labelGoal()
  $('steps').onchange=labelGoal
  $('add').onclick=()=>{
   addRow();labelGoal()
   $('steps').lastElementChild.scrollIntoView({block:'center'})
  }
  $('drop').onclick=()=>{if($('steps').children.length>1)$('steps').lastElementChild.remove();labelGoal()}
  if($('kind'))$('kind').onchange=()=>{
   const k=val('kind'),hi=k?8:12
   draft.base={...draft.base,k,mhi:hi}
   const top=$('top')
   top.parentElement.firstChild.nodeValue='최대 '+unit(k)
   top.max=hi
   if(Number(top.value)>hi)top.value=hi
   for(let j=0;j<$('steps').children.length;j++){
    const input=$('r'+j+'_0')
    input.parentElement.firstChild.nodeValue='목표 '+unit(k)
    input.max=hi
   }
  }
 }
 refreshControls();$('editor').showModal();$('editor').scrollTop=0
}
$('editE').onclick=()=>openEdit(false)
$('editB').onclick=()=>openEdit(true)
$('cancel').onclick=()=>$('editor').close()
$('editor').oncancel=e=>{if(sending)e.preventDefault()}
function encodedName(name){
 const bytes=new TextEncoder().encode(name)
 if(!bytes.length||bytes.length>32||[...name].length>24||/[\x00-\x1f\x7f]/.test(name))
  throw Error('이름은 한글 10자 또는 영문 24자 이내로 입력하세요. 혼합 시 최대 32바이트입니다.')
 return Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')
}
function sameProfile(a,b){
 if(!a||!b)return false
 // A website update may add a revision to an already queued machine edit.
 const {rev:x,...left}=a,{rev:y,...right}=b
 return (!x||!y||x===y)&&equal(left,right)
}
function changes({b,i,base:d,library}){
 const req={cmd:b?'bset':'pset',v:i},expected={}
 if(d.rev)req.rev=d.rev
 const rows=Array.from($('steps')?.children||[],row=>Array.from(row.querySelectorAll('input,select'),e=>Number(e.value)))
 if(b){
  rows.forEach(([g,t,f,r],j)=>{
   if(j&&t<=rows[j-1][1])throw Error(j+'차 주입 시작 시각은 앞 주입보다 늦어야 합니다.')
   if(f===9.5)throw Error('9.5 mL/s는 지원되지 않습니다. 9 또는 10(최대)을 선택하세요.')
   if(r&&(r<2.5||r>g/f-(g/f>4?2.5:0)))throw Error((j?j+'차 주입':'적심')+'의 램프업 시간을 확인하세요. 사용하지 않으면 0을 입력하세요.')
  })
  req.bt=val('bt');req.bp=rows.map(r=>r.join(',')).join(';')
  expected.t=req.bt;expected.n=rows.length;expected.ro=rows.map(([g,,f])=>g/f>4?2.5:0)
  ;['g','s','f','ri'].forEach((key,j)=>expected[key]=rows.map(r=>r[j]))
 }else{
  const p=d.pi.map((_,j)=>val('pi'+j))
  if(library||!equal(p,d.pi)){
   if(p[0]&&(p[p[1]+2]<.5||!p[p[0]+3]))throw Error('프리인퓨전 설정값을 확인하세요.')
   p[2]=Math.max(.5,p[2]);p[3]=Math.max(.5,p[3]);p[4]||=1;p[5]||=1
   expected.pi=p;req.pi=p.join(',')
  }
  if(library||(!d.b&&$('nm').value.trim()!==d.n)){
   expected.n=$('nm').value.trim();req.nh=encodedName(expected.n)
  }
  if(rows.length){
   const m=val('top'),sc=val('useScale'),w=val('wmax')
   for(const row of rows)if(!row[3])row[4]=row[5]=0
   if(library||!equal(rows,d.s)||m!==d.m||sc!==d.sc||w!==d.w){
    rows.forEach(([x,t,r,c,,e],j)=>{
     if(x>m)throw Error((j+1)+'단계 목표가 설정한 최대값을 넘습니다.')
     if(t<1||r>t)throw Error((j+1)+'단계 시간, 램프 또는 종료 조건을 확인하세요.')
     if(c===1&&(!sc||e<.5||e>w||!Number.isInteger(e*2)))throw Error((j+1)+'단계 종료 무게와 저울 사용 설정을 확인하세요.')
    })
    Object.assign(req,{m,sc,w,k:d.k,s:rows.map(r=>r.join(',')).join(';')})
    const last=rows[rows.length-1]
    Object.assign(expected,{m,sc,w,k:d.k,s:rows,tg:sc&&last[3]===1?last[5]:0})
   }
  }
 }
 const matches=data=>Object.keys(expected).every(k=>equal(expected[k],data?.[k]))
 if(!library&&matches(d))throw Error('변경된 값이 없습니다.')
 return {req,matches,expected}
}
$('editForm').onsubmit=e=>{
 e.preventDefault()
 if(draft.library)return saveRecipe(draft)
 const {i,b,title,base}=draft
 if(queueMode(draft))return enqueue(draft)
 command('feedback',async()=>{
  const {req,matches}=changes(draft)
  if(!confirm(title+'의 기존 설정을 머신에 덮어쓸까요? 추출은 시작되지 않습니다.'))return text('feedback','저장을 취소했습니다.')
  const read=async()=>b?(await get('/brew')).ps[i]:await get('/prof?i='+i)
  if(!sameProfile(await read(),base))throw Error('머신의 설정이 바뀌었습니다. 닫고 다시 읽어 주세요.')
  await post(req)
  due.prof=due.detail=due.brew=0
  let result
  try{result=await read()}catch{throw Error('저장 응답 수신 · 재조회 실패. 다시 읽어 확인하세요.')}
  if(!b&&result)await saveDetail(result)
  if(b&&result){br.ps[i]=result;await cacheItem('brew',{ps:br.ps,cur:br.cur,st:0,tn:br.tn})}
  render()
  $('editor').close()
  const message=matches(result)?'저장 후 머신에서 다시 읽어 확인했습니다.':'저장 응답과 요청값이 다릅니다. 머신의 보정값을 확인하세요.'
  text('saved',title+' · '+message);$('saved').scrollIntoView({block:'center'})
 })
}

// Acknowledgement, then a separate read. Never repeat a POST after an uncertain result.
$('autoTare').onclick=()=>command('tareMsg',async()=>{
 if(live?.tare_start==null||selectionLock()||live.zero_wait)return
 const value=live.tare_start?0:1
 const reply=await post({pl:12,cmd:'atare',v:value})
 const fresh=await get('/info')
 if(reply.code!=='saved'||reply.v!==value||Number(fresh.tare_start)!==value)
  throw Error('자동 영점 설정을 확인하지 못했습니다. 머신에서 확인하세요.')
 info=fresh
 // A live response received before the readback may still be on screen.
 live.tare_start=value
 text('tareMsg','머신에서 자동 영점 '+on(value)+' 확인')
 render()
})
$('tare').onclick=()=>command('tareMsg',async()=>{
 const before=await get('/info')
 if(before.scale_link!==2||!num(before.frames)||before.age_ms>500||before.tare_pending||before.taring)
  throw Error('저울에서 새 무게를 받을 때까지 기다려 주세요.')
 const reply=await post({pl:12,cmd:'tare',v:0})
 if(reply.code!=='sent'||reply.v!==0)throw Error('영점 요청 응답을 확인할 수 없습니다.')
 text('tareMsg','요청 접수 · 저울의 새 측정값을 기다리고 있습니다.')
 due.info=0
 for(let i=0;i<6;i++){
  await new Promise(resolve=>setTimeout(resolve,450))
  let s
  try{s=await get('/info')}catch{break}
  if(s.scale_link!==2||s.links!==before.links)break
  if(s.tare_ms && s.tare_ms!==before.tare_ms && s.frames!==before.frames &&
    s.age_ms<=500 && num(s.tare_g) && Math.abs(s.tare_g)<=0.1){
   text('tareMsg','영점 조절 후 '+fmt(s.tare_g,' g')+' 수신 확인')
   return
  }
 }
 throw Error('요청 접수 · 0 g 수신 미확인. 저울 표시를 확인해 주세요.')
})
function applySelection(b){
 const out=b?'msgB':'msgE',i=b?preset:selected
 const item=b?br?.ps[i]:detail
 if(!item||(!b&&item.i!==i))return
 const name=b?brewName(i):item.n
 command(out,async()=>{
  if(!confirm('머신에 “'+name+'”을 적용할까요? 추출은 시작되지 않습니다.'))return text(out,'선택을 취소했습니다.')
  const before=await get(b?'/brew':'/prof?i='+i)
  if(!equal(item,b?before.ps[i]:before)||i!==(b?preset:selected))
   throw Error('선택이나 설정이 바뀌었습니다. 다시 읽어 주세요.')
  const reply=await post({pl:12,cmd:b?'preset':'pick',v:i,rev:item.rev})
  due.prof=due.brew=due.detail=0
  if(reply.v!==i||reply.code!=='selected')throw Error('선택 응답이 다릅니다. 머신에서 확인하세요.')
  let after
  try{after=await get(b?'/brew':'/prof')}catch{throw Error('요청 접수 · 머신 선택을 다시 읽지 못했습니다.')}
  if(after.cur!==i||(!b&&!after.list.some(p=>p.i===i&&p.n===name)))
   throw Error('요청과 머신 선택이 다릅니다. 머신에서 확인하세요.')
  if(b)br=after
  else profiles=after
  render()
  text(out,name+' · 머신 선택 확인')
 })
}
$('applyE').onclick=()=>applySelection(false)
$('applyB').onclick=()=>applySelection(true)

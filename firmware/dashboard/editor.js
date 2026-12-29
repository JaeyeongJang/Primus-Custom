let csrf='',sending=false,cooldown=0,draft
const probes=document.querySelectorAll('[data-probe]')
function locked(){
 if(!csrf||!connected||!live||Date.now()-stamp>2600)return '연결과 로그인을 확인해 주세요.'
 if(!info?.edit)return '머신 설정 → 웹 연결 → 원격 조작 허용을 켠 뒤 홈으로 돌아오세요.'
 if(!live.link_ok||live.scr!==1||live.act||live.err||live.slp||live.mo||run)return '머신이 정상 대기 상태이고 LCD가 홈이어야 합니다.'
 return ''
}
function refreshControls(){
 const reason=locked(),blocked=!!reason||sending||Date.now()<cooldown
 for(const id of ['permission','hint'])text(id,reason||'허용됨 · 머신 화면을 터치한 뒤에는 3초간 기다려 주세요.')
 const wait=reason||(![2,3].includes(live.state)?'예열 또는 준비 상태에서 사용할 수 있습니다.':'')
 const scaleWait=wait||(!num(live.sw)||info.scale_link!==2||info.scale_off?'저울 연결과 무게 수신을 확인하세요.':
   info.tare_pending||info.taring?'영점 처리 중입니다.':'')
 $('tare').disabled=blocked||!!scaleWait
 text('tareHint',scaleWait||'빈 잔을 올리고 무게가 안정되면 눌러 주세요.')
 for(const k of ['E','B']){
  const b=k==='B',slot=b?preset:selected,cur=b?br?.cur:profiles?.cur
  const valid=b?slot>=0&&slot<3&&br?.ps[slot]:profiles?.list.some(p=>p.i===slot)&&detail?.i===slot
  $('apply'+k).disabled=blocked||!!wait||!valid||cur===slot||!!jobs[k.toLowerCase()+slot]
  text('hint'+k,wait||(cur===slot?'현재 머신에 적용 중입니다.':valid?'선택만 바뀌며 추출은 시작되지 않습니다.':'저장된 항목을 선택하세요.'))
 }
 for(const b of probes)b.disabled=blocked
 const local=draft&&queueMode(draft)
 $('save').disabled=local?sending:blocked
 text('save',local?'이 기기에 저장 · 자동 동기화':'머신에 저장')
 if(local)text('hint','연결 및 원격 조작 허용 후 머신 홈에서 자동 저장됩니다.')
 $('cancel').disabled=sending
 $('editE').disabled=sending||!detail||detail.i!==selected||!!detail.t
 $('editB').disabled=sending||!br?.ps[preset]||preset>2
}
async function command(out,task){
 if(sending||locked()||Date.now()<cooldown)return
 sending=true;refreshControls();text(out,'머신 응답 대기 중…')
 try{await task()}catch(e){text(out,e.message||'연결을 확인하세요.')}
 finally{sending=false;cooldown=Date.now()+850;refreshControls();setTimeout(refreshControls,860)}
}
async function post(data){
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
const field=(label,id,v,min,max,step=1)=>'<label>'+label+'<input required type="number" id="'+id+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+v+'"></label>'
const choice=(label,id,v,items)=>'<label>'+label+'<select id="'+id+'">'+items.map((t,i)=>'<option value="'+i+'" '+(i===v?'selected':'')+'>'+t+'</option>').join('')+'</select></label>'
const val=id=>Number($(id).value)
function addRow(row){
 const n=$('steps').children.length,b=draft.b,id='r'+n+'_'
 if(n>=(b?13:120))return
 const [x,t,r,c,h,e]=row||(b?[40,n?Math.min(600,val('r'+(n-1)+'_1')+30):0,4,0]:[2,5,0,0,0,0])
 const contents=b?
  field('주입량 g',id+0,x,5,500,5)+field('시작 s',id+1,t,0,n?600:0,5)+field('유량 mL/s',id+2,r,.5,10,.5)+field('상승 s',id+3,c,0,600,.5):
  field(unit(draft.base.k),id+0,x,0,draft.base.mhi,.1)+field('시간 s',id+1,t,0,120,.5)+field('램프 s',id+2,r,0,120,.5)+
  choice('종료 조건',id+3,c,['없음','무게 g','압력 bar','유량 mL/s'])+choice('방향',id+4,h,['이하','이상'])+field('종료값',id+5,e,0,100,.1)
 $('steps').insertAdjacentHTML('beforeend','<fieldset><legend>'+(n+1)+(b?'차 주입':'단계')+'</legend><div class="inputs">'+contents+'</div></fieldset>')
}
// A profile stops by weight only when its last step uses that condition.
// Give that same input the goal label. There is no second manual target to save.
function labelGoal(){
 const list=$('steps')
 if(draft.b||!list)return
 for(const [j,row] of Array.from(list.children).entries()){
  const last=row===list.lastElementChild&&val('r'+j+'_3')===1
  const input=row.querySelector('label:last-child input')
  input.id=last?'tg':'r'+j+'_5'
  input.parentElement.firstChild.nodeValue=last?'목표 무게 g':'종료값'
  input.step=last ? .5 : .1
  input.min=last ? .5 : 0
 }
}
function openEdit(b){
 const i=b?preset:selected,d=b?project(true,i,br.ps[i]):detail
 draft={b,i,base:d,previous:jobs[jobKey(b,i)],title:b?brewName(i):d.n}
 text('editTitle',draft.title+' 수정');text('saved','')
 const previous=draft.previous
 text('feedback',previous&&jobState(previous)==='review'?
  '이전 수정본의 목표는 '+previous.req.tg+' g입니다. 마지막 단계의 종료 조건을 확인해 주세요.':'')
 const p=d.pi
 let s=b?field('목표 온도 °C','bt',d.t,70,98):
  (d.b?'':'<label>이름<input required id="nm" maxlength="32" value="'+esc(d.n)+'"></label>')
 if(!b){
  s+='</div><h3>프리인퓨전</h3><div class="inputs">'+choice('종료','pi0',p[0],['꺼짐','시간','부피'])+choice('방식','pi1',p[1],['압력','유량'])+
   field('압력 bar','pi2',p[2],0,6,.1)+field('유량 mL/s','pi3',p[3],0,6,.1)+field('시간 s','pi4',p[4],0,30)+field('부피 mL','pi5',p[5],0,60)+field('대기 s','pi6',p[6],0,30)
  if(!d.b&&d.s)s+=field('최대 '+unit(d.k),'top',d.m,d.mlo,d.mhi,.5)+choice('저울','useScale',d.sc,['끔','켬'])+field('최대 무게 g','wmax',d.w,10,100)
 }
 $('fields').innerHTML='<div class="inputs">'+s+'</div>'+(b||(!d.b&&d.s)?
  '<p class="sub">'+(b?'유량 10은 최대입니다. 하강 램프는 머신에서 결정합니다.':'시간이 0이면 종료 조건이 필요합니다. 목표 무게는 마지막 단계의 종료 조건을 무게로 선택해 설정하세요.')+'</p><div id="steps"></div><button type="button" id="add">＋ 단계 추가</button> <button type="button" id="drop">마지막 삭제</button>':'<p class="sub">단계는 수정할 수 없습니다.</p>')
 if($('steps')){
  const data=b?d.g.map((g,j)=>[g,d.s[j],d.f[j],d.ri[j]]):d.s
  data.forEach(addRow)
  labelGoal()
  $('steps').onchange=labelGoal
  $('add').onclick=()=>{addRow();labelGoal()}
  $('drop').onclick=()=>{if($('steps').children.length>1)$('steps').lastElementChild.remove();labelGoal()}
 }
 refreshControls();$('editor').showModal();$('editor').scrollTop=0
}
$('editE').onclick=()=>openEdit(false)
$('editB').onclick=()=>openEdit(true)
$('cancel').onclick=()=>$('editor').close()
$('editor').oncancel=e=>{if(sending)e.preventDefault()}
function changes({b,i,base:d}){
 const req={cmd:b?'bset':'pset',v:i},expected={}
 const rows=Array.from($('steps')?.children||[],row=>Array.from(row.querySelectorAll('input,select'),e=>Number(e.value)))
 if(b){
  rows.forEach(([g,t,f,r],j)=>{
   if((j&&t<=rows[j-1][1])||f===9.5||(r&&(r<2.5||r>g/f-(g/f>4?2.5:0))))throw Error((j+1)+'차 시작 시각, 유량 또는 상승 램프를 확인하세요.')
  })
  req.bt=val('bt');req.bp=rows.map(r=>r.join(',')).join(';')
  expected.t=req.bt;expected.ro=rows.map(([g,,f])=>g/f>4?2.5:0)
  ;['g','s','f','ri'].forEach((key,j)=>expected[key]=rows.map(r=>r[j]))
 }else{
  const p=d.pi.map((_,j)=>val('pi'+j))
  if(!equal(p,d.pi)){
   if(p[0]&&(!p[p[1]+2]||!p[p[0]+3]))throw Error('프리인퓨전 설정값을 확인하세요.')
   p[2]=Math.max(.5,p[2]);p[3]=Math.max(.5,p[3]);p[4]||=1;p[5]||=1
   expected.pi=p;req.pi=p.join(',')
  }
  if(!d.b&&$('nm').value.trim()!==d.n){
   expected.n=$('nm').value.trim()
   const bytes=new TextEncoder().encode(expected.n)
   if(!bytes.length||bytes.length>32)throw Error('이름은 UTF-8 기준 1~32바이트입니다.')
   req.nh=Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')
  }
  if(rows.length){
   const m=val('top'),sc=val('useScale'),w=val('wmax')
   if(!equal(rows,d.s)||m!==d.m||sc!==d.sc||w!==d.w){
    rows.forEach(([x,t,r,c,,e],j)=>{
     if(x>m||(t&&r>t)||(!t&&!c)||(c===1&&(!sc||e<.5||e>w||!Number.isInteger(e*2))))throw Error((j+1)+'단계 목표, 램프 또는 종료 조건을 확인하세요.')
    })
    Object.assign(req,{m,sc,w,k:d.k,s:rows.map(r=>r.join(',')).join(';')})
    const last=rows[rows.length-1]
    Object.assign(expected,{m,sc,w,s:rows,tg:sc&&last[3]===1?last[5]:0})
   }
  }
 }
 const matches=data=>Object.keys(expected).every(k=>equal(expected[k],data?.[k]))
 if(matches(d))throw Error('변경된 값이 없습니다.')
 return {req,matches,expected}
}
$('editForm').onsubmit=e=>{
 e.preventDefault()
 const {i,b,title,base}=draft
 if(queueMode(draft))return enqueue(draft)
 command('feedback',async()=>{
  const {req,matches}=changes(draft)
  if(!confirm(title+'의 기존 설정을 머신에 덮어쓸까요? 추출은 시작되지 않습니다.'))return text('feedback','저장을 취소했습니다.')
  const read=async()=>b?(await get('/brew')).ps[i]:await get('/prof?i='+i)
  if(!equal(await read(),base))throw Error('머신의 설정이 바뀌었습니다. 닫고 다시 읽어 주세요.')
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
  const reply=await post({pl:12,cmd:b?'preset':'pick',v:i})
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

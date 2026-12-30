// Public shell in Cache Storage, private machine data in this origin's IndexedDB.
// Never persist the live state, PIN, session, CSRF, or a machine action.
let installError=''
let db,owner='',connected=false,problem='',timer,storageError='',ready=false
let generation=0,rescanAt=0,prefetchAt=0,retryAt=0,lastSaved=0
const details=new Map(),checked=new Set(),partial=new Map(),jobs=Object.create(null)
let channel
const jobKey=(b,i)=>(b?'b':'e')+i
const project=(b,i,value)=>{
 const job=jobs[jobKey(b,i)]
 return job?{...job.base,...job.expected,...(b?{n:job.expected.g.length}:{})}:value
}
const queueMode=d=>!!(db&&owner&&(locked()||d.previous||jobs[jobKey(d.b,d.i)]))
// A pre-upgrade 'tg' request changed the manual target. Hold it for review
// without modifying the stored draft or blocking newer, independent edits.
const jobState=j=>!j.b&&j.req?.tg!=null?'review':j.state
const nextJob=()=>Object.values(jobs).find(j=>['waiting','checking'].includes(jobState(j)))
const missingProfile=()=>profiles?.list.find(p=>!checked.has(p.i))?.i
function selectDetail(){detail=project(false,selected,details.get(selected))||null}
function storeError(){storageError='기기 저장 실패 · 브라우저의 저장 공간과 권한을 확인하세요.'}
function transaction(work,mode='readwrite'){
 return new Promise((resolve,reject)=>{
  const t=db.transaction('data',mode)
  t.oncomplete=()=>resolve()
  t.onabort=()=>reject(Error('저장 실패 · 새로고침하고 저장 공간을 확인하세요.'))
  work(t.objectStore('data'),t)
 })
}
const olderSlots=[],cachedItems=new Map()
async function readOlderSlots(){
 const keys=olderSlots.slice(0,20)
 if(!keys.length)return
 const rows=[]
 await transaction(s=>{
  for(const key of keys)s.get(key).onsuccess=e=>{
   const r=e.target.result
   if(r?.points&&!cloud.some(c=>c.seq===r.seq))rows.push(r)
  }
 },'readonly')
 olderSlots.splice(0,keys.length)
 cloud.push(...rows)
 cloud.sort((a,b)=>b.seq-a.seq)
}
$('moreRecords').onclick=async()=>{
 const btn=$('moreRecords')
 btn.disabled=true
 try{
  const list=$('records'),top=list.scrollTop,bottom=list.scrollHeight-list.clientHeight
  await readOlderSlots()
  render()
  list.scrollTop=Math.max(top,bottom)
 }catch{storeError();render()}
 finally{btn.disabled=false}
}
async function restore(){
 db=await new Promise((resolve,reject)=>{
  const r=indexedDB.open('primus-local',1)
  r.onupgradeneeded=()=>r.result.createObjectStore('data')
  r.onerror=()=>reject(r.error)
  r.onsuccess=()=>resolve(r.result)
 })
 const items=cachedItems
 await transaction(s=>{
  // Fetch keys in a single IndexedDB task. The graph bodies and archive
  // pages stay lazy even if this origin contains thousands of old shots.
  s.getAllKeys().onsuccess=e=>{
   for(const key of e.target.result){
    if(typeof key!=='string')continue
    if(key.startsWith('record:'))olderSlots.push(key)
    else if(!key.startsWith('graph:')&&!key.startsWith('ondo:job:'))s.get(key).onsuccess=e=>items.set(key,e.target.result)
   }
  }
 },'readonly')
 owner=items.get('owner')||''
 if(!owner)return
 if(items.has('restored-pi'))showFixedPI(items.get('restored-pi'))
 if(validSettings(items.get('restored-settings')))showRestoredSettings(items.get('restored-settings'))
 lastSaved=items.get('time')||0
 profiles=items.get('profiles');selected=profiles?.cur
 br=items.get('brew');preset=br?.cur
 for(const [k,v] of items){
  if(k.startsWith('profile:'))details.set(v.i,v)
  if(k.startsWith('recipe:')&&v.owner===owner)recipes.set(v.id,v)
  if(k.startsWith('job:')&&v.owner===owner)jobs[k.slice(4)]=v
 }
 olderSlots.sort((a,b)=>Number(b.slice(7))-Number(a.slice(7)))
 await readOlderSlots()
 selectRecord();selectDetail()
}
const snapshots=new Map()
async function cacheItem(key,value){
 if(!db||!owner)return
 try{
  // Archives are written once after the last page. Only compare small
  // configuration snapshots, without decoding and re-encoding the last one.
  const archive=key.startsWith('record:')
  const snapshot=archive?null:JSON.stringify(value)
  if(!archive&&snapshots.get(key)===snapshot)return
  const time=Date.now()
  await transaction((s,t)=>{
   s.get('owner').onsuccess=e=>{
    if(e.target.result!==owner)return t.abort()
    const put=()=>{s.put(value,key);s.put(time,'time')}
    // Another tab may have attached a JSON curve while this tab was
    // downloading pages. Preserve it only for the exact same legacy shot.
    if(!archive||value.machineWeight||value.localGrams)return put()
    s.get(key).onsuccess=read=>{
     const stored=read.target.result
     if(stored?.localGrams&&sameSlot(stored,value)){
      value.localGrams=stored.localGrams
      weightCache.delete(value)
     }
     put()
    }
   }
  })
  lastSaved=time
  if(archive)ondo.saved(value)
  if(!archive)snapshots.set(key,snapshot)
 }catch{storeError()}
}
async function saveDetail(d){
 checked.add(d.i);details.set(d.i,d)
 if(d.i===selected)selectDetail()
 if(!d.t)await cacheItem('profile:'+d.i,d)
}
// A durable compare-and-swap before POST prevents two tabs claiming one edit.
// After a crash "checking" only reads back. It never sends a second POST.
async function changeJob(key,previous,value){
 await transaction((s,t)=>{
  s.get('owner').onsuccess=e=>{if(e.target.result!==owner)t.abort()}
  s.get('job:'+key).onsuccess=e=>{
   if(!equal(e.target.result,previous))return t.abort()
   if(value)s.put(value,'job:'+key)
   else s.delete('job:'+key)
  }
 })
 channel?.postMessage(key)
 if(value)jobs[key]=value
 else delete jobs[key]
 selectDetail()
}
async function enqueue(d){
 if(sending)return
 const {b,i,title,previous}=d,key=jobKey(b,i)
 try{
  const base=previous?.base||d.base
  const {req,expected}=changes({...d,base})
  if(JSON.stringify({pl:9,...req}).length>4096)throw Error('단계 데이터가 너무 큽니다.')
  if(!confirmDialog(title+' 수정본을 이 기기에 저장할까요? 연결되고 원격 조작이 허용되면 자동으로 머신에 저장합니다.'))return
  sending=true;refreshControls()
  navigator.storage?.persist?.().catch(()=>{})
  await changeJob(key,previous,{owner,b,i,title,base,expected,req,state:'waiting'})
  closeDialog($('editor'));text('saved',title+' · 이 기기에 저장했습니다.')
  retryAt=0;render()
 }catch(e){text('feedback',e.message)}
 finally{sending=false;refreshControls()}
}
function readIdentity(){return exchange(fetchIdentity)}
async function fetchIdentity(){
 const ctl=new AbortController(),timeout=setTimeout(()=>ctl.abort(),4000)
 try{
  const r=await fetch('/session',{signal:ctl.signal,cache:'no-store',redirect:'error'})
  if(!r.ok)throw Error('HTTP '+r.status)
  const identity=parseSession(await r.text())
  if(!identity)throw Error('login')
  const {dev}=identity
  if(owner&&owner!==dev)throw Error('different')
  if(!owner&&dev&&db){
   try{
    await transaction(s=>s.add(dev,'owner'));owner=dev
   }catch{
    await transaction(s=>{s.get('owner').onsuccess=e=>owner=e.target.result},'readonly')
    if(owner!==dev)throw Error('different')
   }
  }
  if(!connected||csrf!==identity.csrf)liveTiming.configure(identity.wss)
  fw=identity.fw;csrf=identity.csrf
  return dev
 }finally{clearTimeout(timeout)}
}
async function session(){
 await readIdentity()
 info=null;checked.clear();resetArchive();rescanAt=Date.now()+120000
 due.info=due.prof=due.detail=due.brew=0
}
function disconnect(){
 releaseGuard()
 linkSince=0
 activeLive?.abort()
 liveTiming.configure(0)
 if(activeRead?.optional)activeRead.abort()
 resetUpdates();setDose(null)
 preheatETA(null);text('eta','')
 if(tab==='home'&&$('wideTraces').open)closeDialog($('wideTraces'))
 connected=false;csrf='';info=null
 render()
}
async function upload(){
 const job=nextJob(),{b,i,base,req,expected,title}=job,key=jobKey(b,i)
 if(document.hidden)return
 if(!owner||job.owner!==owner||!Number.isInteger(i)||i<0||req.v!==i||
    req.cmd!==(b?'bset':'pset')||Object.keys(req).some(k=>!(b?['cmd','v','rev','bt','bp']:['cmd','v','rev','pi','nh','m','sc','w','k','s','linear']).includes(k)))return
 const matches=v=>v&&Object.keys(expected).every(k=>equal(expected[k],v[k]))
 const read=async()=>{
  if(b){await side('brew');return br.ps[i]}
  const v=await get('/prof?i='+i)
  if(v.i!==i||!Array.isArray(v.g))return null
  await saveDetail(v);return v
 }
 sending=true;refreshControls();retryAt=Date.now()+2000
 let current=job
 const state=async state=>{
  const updated={...current,state}
  await changeJob(key,current,updated);current=updated
 }
 try{
  if(await readIdentity()!==job.owner)throw Error('different')
  let value=await read()
  if(!matches(value)){
   if(!sameProfile(value,base))return await state('conflict')
   if(job.state==='checking')return await state('uncertain')
   if(locked()||document.hidden)return
   await state('checking')
   try{await post(req)}
   catch(e){
    if(e.code==='busy')await state('waiting')
    else if(e.code==='conflict')await state('conflict')
    else if(e.code)await state('rejected')
    return
   }
   value=await read()
   if(!matches(value))return await state('uncertain')
  }
  await changeJob(key,current,undefined)
  due.prof=due.detail=due.brew=0
  text('saved',title+' · 동기화 후 머신에서 확인했습니다.')
 }finally{sending=false;cooldown=Date.now()+850;refreshControls()}
}
$('pending').onclick=async e=>{
 const {discard,retry}=e.target.dataset,key=discard||retry,job=jobs[key]
 if(!job||sending||retry&&!['rejected','uncertain'].includes(jobState(job)))return
 if(!confirmDialog(job.title+(discard?' 수정본을 이 기기에서 삭제할까요?':' 저장을 다시 시도할까요? 머신의 원본이 바뀌면 중단합니다.')))return
 try{
  await changeJob(key,job,discard?undefined:{...job,state:'waiting'})
  retryAt=0;due.prof=due.brew=due.detail=0;render()
 }catch(e){text('saved',e.message)}
}
function skipKnownSlots(){
 const slots=info?.slots
 if(!Array.isArray(slots)||slots.length!==20||!slots.every(n=>Number.isInteger(n)&&n>=0))return
 const rev=info.slot_rev
 while(scan<20&&(!slots[scan]||cloud.some(r=>r.slot===scan&&r.seq===slots[scan]&&r.points&&
  (!rev||r.revision===rev[scan]))))scan++
}
async function archiveStep(){
 skipKnownSlots()
 const token=generation
 if(scan<20){
  const item=await get('/history?slot='+scan,false,true)
  if(token!==generation||item.err==='busy')return
  if(item.err)invalid++
  else if(!item.empty){
   const old=cloud.find(r=>r.seq===item.seq)
   if(!old||old.revision!==item.revision||old.n!==item.n||old.duration!==item.duration||old.final!==item.final||old.slot!==item.slot){
    cloud=cloud.filter(r=>r.seq!==item.seq)
    cloud.push({...item,name:item.name||'패들 추출'})
    cloud.sort((a,b)=>b.seq-a.seq)
   }
  }
  scan++;skipKnownSlots();selectRecord();return
 }
 const target=source==='machine'&&cloud[recIndex]
 const item=target&&!target.points?target:cloud.find(v=>!v.points)
 if(!item)return
 const r=partial.get(item.seq)||{...item,points:[],flags:[]},from=r.points.length
 const page=await get('/history?slot='+item.slot+'&from='+from,false,true)
 if(token!==generation||page.err==='busy')return
 if(page.err==='settling'){due.slot=Date.now()+1100;return}
 if(page.seq!==item.seq||page.revision!==item.revision||page.from!==from||!Array.isArray(page.points)||from+page.points.length>item.n||(!page.points.length&&from<item.n)){
  resetArchive();due.slot=Date.now()+3000;return
 }
 // A legacy history page has no w array. Never attach partially
 // received weights if pages from a slot do not agree.
 const weighed=Array.isArray(page.w)&&page.w.length===page.points.length&&
  page.w.every(g=>g===null||Number.isInteger(g)&&g>=0&&g<=60000)
 if(!from){
  archiveAnalysis(r,page)
  if(Array.isArray(page.shot_session)&&page.shot_session.length===3)r.shot_session=page.shot_session
 }
 if(!from&&weighed)r.machineWeight=true
 if(r.machineWeight&&!weighed){
  for(const p of r.points)p[3]=null
  delete r.machineWeight
 }
 for(const [i,[t,p,f,sp,flag]] of page.points.entries()){
  const g=r.machineWeight&&page.w[i]!=null?page.w[i]/100:null
  r.points.push([t/100,p/100,f/100,g,flag&1?null:sp/100,flag&1?sp/100:null])
  r.flags.push(flag)
 }
 if(r.points.length<item.n){partial.set(item.seq,r);return}
 partial.delete(item.seq);Object.assign(item,r);selectRecord()
 await cacheItem('record:'+item.seq,item)
}
function comparison(j){
 if(!['conflict','uncertain','review'].includes(jobState(j)))return ''
 const actual=j.b?br?.ps[j.i]:details.get(j.i)
 if(!actual)return '<p>머신에 이 항목이 없습니다.</p>'
 const labels=j.b?{t:'목표 온도',g:'주입량',s:'시작 시각',f:'유량',ri:'상승',ro:'하강'}:
  {n:'이름',tg:'목표 무게',pi:'프리인퓨전',s:'단계',m:'최대값',w:'최대 무게',sc:'저울'}
 const local={...j.base,...j.expected}
 const display=v=>Array.isArray(v)?v.map(row=>Array.isArray(row)?row.join(' / '):row).join(' · '):v
 const diff=Object.entries(labels).filter(([k])=>!equal(local[k],actual[k]))
 return diff.length?'<details><summary>차이 보기</summary>'+table(['설정','기기 수정본','머신'],diff.map(([k,label])=>[label,display(local[k]),display(actual[k])]))+'</details>':''
}
function syncView(){
 ondo.refresh()
 updateScreen()
 const count=Object.keys(jobs).length,offline=!connected,connecting=offline&&!problem
 const machineTab=['home','device'].includes(tab)
 setHidden($('library'),connected||!machineTab)
 for(const name of ['home','device'])setHidden($(name),offline||name!==tab)
 setHidden($('monitor'),offline||tab!=='home')
 setHidden($('openShot'),offline||!run||tab==='home')
 for(const el of document.querySelectorAll('[data-refresh]'))setDisabled(el,offline)
 $('status').classList.toggle('bad',offline&&!connecting)
 text('status',connected?'연결됨 · '+rt+' ms':connecting?'연결 확인 중':'오프라인')
 setHidden($('offline'),connected||!problem)
 html('offline',(problem==='login'?'PIN 로그인이 필요합니다.':problem==='different'?'다른 머신이 감지되어 동기화를 중지했습니다.':'머신에 자동으로 다시 연결합니다.')+' <a href="/a/check.html">연결 확인</a>')
 if(offline){
  setHidden($('warning'),true)
  text('footer','Primus Local')
 }
 const records=cloud.filter(r=>r.points).length
 const total=profiles?.list.length||0,n=profiles?.list.filter(p=>details.has(p.i)).length||0
 const inProgress=connected&&(!profiles||!br||scan<20||missingProfile()!=null||records<cloud.length)
 const standalone=navigator.standalone||matchMedia('(display-mode: standalone)').matches
 const guide=installError||(!connected?'':inProgress&&live?.scr!==1?'머신 LCD를 홈으로 돌려놓으면 남은 프로필과 그래프를 가져옵니다.':
  ready&&owner&&!inProgress&&!storageError&&!standalone&&location.hostname.endsWith('.local')?
   'Safari에서 이 대시보드를 즐겨찾기에 추가하세요. 홈 화면에 추가했다면 머신이 켜져 있을 때 앱에서도 동기화를 마치세요.':'')
 setHidden($('setupGuide'),!guide)
 text('setupGuide',guide)
 text('syncState',storageError||(count?'수정본 '+count+'개 대기':inProgress?'머신에서 가져오는 중':connecting?'연결 확인 중':offline?'이 기기의 저장본':ready&&owner?'오프라인 사용 가능':installError?'오프라인 준비 미완료':!ready?'오프라인 화면 저장 중':'로컬 연결'))
 text('syncDetail','에스프레소 '+n+'/'+total+' · 브루잉 '+Math.min(3,br?.ps.length||0)+' · 머신 기록 '+records+'건'+(connected&&scan<20?' ('+scan+'/20 슬롯)':'')+' · 실시간 기록 '+history.length+'건')
 if(!connected)text('libraryMsg',connecting?'머신 연결을 확인하고 있습니다. 저장한 프로필과 추출 기록은 지금도 볼 수 있습니다.':!owner&&!history.length?'저장된 기록이 없습니다. 처음에는 머신을 켜고 연결 확인에서 PIN을 입력한 뒤 대시보드를 열어 주세요.':(lastSaved?'최근 저장 '+new Date(lastSaved).toLocaleString('ko-KR')+' · ':'')+'저장한 그래프를 살펴보거나 프로필을 수정하세요. 머신 조작은 연결할 때까지 잠깁니다.')
 const states={review:'이전 버전의 목표 무게가 포함된 수정본입니다. 프로필 편집에서 마지막 단계의 종료 조건과 무게를 확인한 뒤 저장하세요. 자동 전송은 멈췄습니다.',
  waiting:connected?locked()||'저장 순서를 기다리는 중입니다.':'연결되면 설정을 비교한 뒤 전송합니다.',checking:'전송 여부를 머신에서 다시 확인합니다.',uncertain:'저장 결과를 확인할 수 없습니다. 자동 재전송을 중단했습니다.',rejected:'머신에서 저장을 거절했습니다. 설정을 확인하세요.',conflict:'머신에서도 변경됐습니다. 자동 저장을 멈췄습니다. 수정본을 삭제하면 머신 값을 사용합니다.'}
 setHidden($('pending'),!count)
 html('pending',Object.entries(jobs).map(([k,j])=>'<article><b>'+esc(j.title)+'</b><p>'+esc(states[jobState(j)])+'</p>'+comparison(j)+
 (['rejected','uncertain'].includes(jobState(j))?'<button data-retry="'+esc(k)+'">다시 시도</button>':'')+
 '<button data-discard="'+esc(k)+'">수정본 삭제</button></article>').join(''))
 for(const btn of $('pending').querySelectorAll('button'))setDisabled(btn,sending)
 setDisabled($('syncNow'),sending)
 setDisabled($('eraseLocal'),sending)
}
function startInstall(){
 if(!installStarted&&!leaving){installStarted=true;install()}
}
async function install(){
 $('retryInstall').hidden=true
 installError=''
 text('installMsg','오프라인 화면 저장 확인 중…')
 syncView()
 try{
  await prepareOffline()
  ready=true
  text('installMsg','화면 저장 완료 · 대시보드를 즐겨찾기에 추가하면 머신을 끈 뒤에도 동기화된 기록과 프로필을 볼 수 있습니다.')
 }catch(e){
  ready=false
  const unsupported=e.message==='unsupported'
  installError=unsupported?'오프라인으로 다시 열려면 신뢰된 HTTPS 또는 PC의 로컬 실행 주소를 사용하세요.':
   '오프라인 화면 저장을 확인하지 못했습니다. 머신을 연결하고 다시 시도하세요.'
  $('retryInstall').hidden=unsupported
  text('installMsg',installError)
 }
 syncView()
}
$('retryInstall').onclick=install
$('eraseLocal').onclick=async()=>{
 if(sending||!confirmDialog('이 브라우저의 보관함, 기록, 프로필과 미전송 수정본을 모두 지울까요? 머신 기록은 유지됩니다.'))return
 try{
  sending=true;erasing=true;clearTimeout(timer)
  ondo.stop()
  if(db)await transaction(s=>s.clear())
  steamLog=[];localStorage.removeItem(wandKey)
  localStorage.removeItem(storage)
  localStorage.removeItem(curvePreferences)
  location.replace('/a/check.html')
 }catch{sending=false;erasing=false;storeError();render()}
}
function wake(){
 if(!busy){clearTimeout(timer);poll()}
}
$('syncNow').onclick=()=>{
 checked.clear();resetArchive();due.prof=due.info=due.brew=due.detail=retryAt=prefetchAt=0
 wake()
}
;(async()=>{
 try{await restore()}catch{db=null;storeError()}
 await restoreGraphs(cachedItems)
 ondo.restore(cachedItems)
 cachedItems.clear()
 if(cloud.length&&!history.length){source='machine';selectRecord()}
 if(db&&window.BroadcastChannel){
  channel=new BroadcastChannel('primus-profile-updates')
  channel.onmessage=async({data:key})=>{
   if(key==='ondo-link'){ondo.reload();return}
   if(/^recipe:[0-9a-f]{24}$/.test(key)){
    try{
     await transaction(s=>{s.get(key).onsuccess=e=>{
      const v=e.target.result
      if(v?.owner===owner)recipes.set(v.id,v)
      else recipes.delete(key.slice(7))
     }},'readonly')
     render()
    }catch{storeError()}
    return
   }
   if(!/^[eb]\d+$/.test(key))return
   try{
    await transaction(s=>{
     s.get('job:'+key).onsuccess=e=>{
      const v=e.target.result
      if(v?.owner===owner)jobs[key]=v
      else delete jobs[key]
     }
    },'readonly')
    selectDetail();due.detail=due.brew=0;render()
   }catch{storeError()}
  }
 }
 showTab('home')
 window.addEventListener('online',()=>{missed=0;urgent=true;wake()})
 window.addEventListener('pagehide',()=>{leaving=true;clearTimeout(timer);activeRead?.abort();activeLive?.abort()})
 window.addEventListener('pageshow',e=>{
  if(e.persisted){leaving=false;connected=false;csrf='';refreshControls()}
  wake()
 })
 window.addEventListener('offline',()=>{problem='network';disconnect()})
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){previousUpdate=0;wake()}else{clearTimeout(ageTimer);if(!run)clearTimeout(timer)}})
 setInterval(()=>{if(connected&&Date.now()-stamp>5500){problem='timeout';disconnect()}},1000)
 wake()
})()

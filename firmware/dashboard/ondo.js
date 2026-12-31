// Optional extraction sync. No machine request, command or credential
// belongs in this protocol. The relay resolves the UID from the grant.
const ondo=(()=>{
 const api='__PL_ONDO_API__'
 const key='ondo:link:'+api,prefix='ondo:job:'+api
 const range=()=>IDBKeyRange.bound(prefix,prefix+'\uffff')
 const supported=location.protocol==='https:'&&/^primus-[0-9a-f]{8}\.local$/.test(location.host)
 let link=null,count=0,working=false,request,tick,failures=0,notice='',paused=false
 let wantPull=false,forcePull=false,pullRetry,pullFailures=0
 const validBrowserKey=id=>typeof id==='string'&&id.length<=96&&/^(?:(?:espresso|brew)-\d+-\d+-\d+|local-\d+)$/.test(id)
 const permissionHint=g=>'ondocoffee 계정 설정에서 브라우저 '+g.id.slice(-6)+'의 편집을 허용한 뒤 머신 정보에서 다시 시도하세요.'
 const address=location.origin
 $('ondoAddress').value=supported?address:'머신 HTTPS 주소에서 열어 주세요.'
 $('ondoAddress').onclick=()=> $('ondoAddress').select()
 $('ondoCopy').disabled=!supported
 $('ondoCopy').onclick=async()=>{
  try{await navigator.clipboard.writeText(address);say('주소를 복사했습니다.')}
  catch{$('ondoAddress').select();say('선택한 주소를 복사하세요.')}
 }
 const linked=()=>!!(supported&&link&&link.owner===owner&&dbAvailable()&&!erasing)
 const idle=()=>!document.hidden&&!leaving&&!erasing&&!sending&&!motionPending&&!guards.size&&!run&&
  !machineActivity().active&&result?.outcome?.status!=='pending'
 const canPair=()=>supported&&dbAvailable()&&connected&&info&&live&&Date.now()-stamp<5500&&idle()&&
  (Array.isArray(info.slot_rev)||scan===20&&!invalid)
 const say=msg=>{notice=msg;refresh()}
 // Key-only view of the outbox. Receipts belong to one grant and source.
 let pending=new Set(),receipts=new Set(),redraw=false
 const attempts=new Map()
 function status(r){
  if(!linked())return 'unknown'
  const id=recordKey(r),upload=(r.seq==null?'browser:':'machine:')+id,edit='update:'+id
  const jobs=[upload,edit].filter(k=>pending.has(k))
  if(jobs.some(k=>paused||k===edit&&link.editsPaused||attempts.get(k)==='blocked'))return 'blocked'
  if(jobs.some(k=>attempts.get(k)==='retry'))return 'retry'
  if(jobs.length)return 'pending'
  return receipts.has(upload)?'sent':'unknown'
 }
 function redrawHistory(){
  if(tab!=='history'||redraw)return
  redraw=true
  queueMicrotask(()=>{redraw=false;if(tab==='history')historyTab()})
 }
 function refresh(){
  const on=linked(),held=on&&link.editsPaused
  const message=held&&!paused?permissionHint(link):notice
  setHidden($('recordSync'),!(on&&message&&count))
  if(on&&message&&count)text('recordSync','ondocoffee · '+message)
  if(!$('ondo').open)return
  setHidden($('ondoPair'),!!link);setHidden($('ondoLinked'),!link)
  setDisabled($('ondoCode'),!connected||working)
  setDisabled($('ondoConnect'),!!(working||link||!canPair()))
  setDisabled($('ondoRetry'),working||!on)
  text('ondoRetry',count||paused||held?'다시 시도':'변경 확인')
  setDisabled($('ondoRemove'),working&&!request)
  text('ondoState',!supported?'머신의 로컬 HTTPS 주소에서 연결할 수 있어요.':
   link&&!on?'머신 확인 필요':on?link.account+' · 브라우저 '+link.id.slice(-6)+' · '+(paused?'연결 확인 필요':held?'편집 승인 필요':working?'전송 중':'자동 동기화')+
    ' · 대기 '+count+'건'+(link.last?' · 최근 전송 '+new Date(link.last).toLocaleString('ko-KR'):''):
    working?'계정 확인 중':canPair()?'연결 안 됨':'머신 연결과 기록 확인을 마친 뒤 대기 상태에서 연결하세요.')
  text('ondoNotice',message)
 }
 $('ondo').ontoggle=refresh
 function stop(){
  clearTimeout(pullRetry);wantPull=forcePull=false;pullFailures=0
  clearTimeout(tick);request?.abort();link=null;count=failures=0;paused=false
  pending.clear();receipts.clear();attempts.clear();redrawHistory()
  $('record')._record=null
 }
 function schedule(ms=1200){
  clearTimeout(tick)
  if(linked()&&(count||wantPull)&&!paused&&!document.hidden&&!leaving)
   tick=setTimeout(drain,ms)
 }
 async function data(){
  let grant,keys
  await transaction(s=>{
   s.get(key).onsuccess=e=>grant=e.target.result
   s.getAllKeys(range()).onsuccess=e=>keys=e.target.result
  },'readonly')
  if(grant?.owner===owner&&(!link||grant.id===link.id)){
   pending=new Set(keys.map(k=>k.slice(prefix.length)))
   receipts=new Set(grant.receipts||[])
   for(const k of attempts.keys())if(!pending.has(k))attempts.delete(k)
   redrawHistory()
  }
  return {grant,n:keys.length}
 }
 async function reload(){
  if(!db||!supported)return
  try{
   const {grant,n}=await data()
   if(!grant||grant.owner!==owner||link&&grant.id!==link.id)stop()
   link=grant?.owner===owner?grant:null;count=n
   if(link)receipts=new Set(grant.receipts||[])
   redrawHistory()
   paused=!!link?.paused
   refresh();requestSync()
  }catch{say('연동 저장소를 읽지 못했습니다.')}
 }
 function restore(items){
  if(supported&&items.get(key)?.owner===owner&&owner)reload()
 }
 function requestBody(route,body){
  // Check the exact wire bytes, including retries saved by older versions.
  const json=JSON.stringify(body)
  if(route==='edit-shot'||route==='sync-shots'){
   if(new TextEncoder().encode(json).byteLength>4096)throw Object.assign(Error(),{status:413})
   if(route==='sync-shots'&&!body.keys.every(validBrowserKey))throw Object.assign(Error(),{status:400})
   if(route==='edit-shot'&&(!validBrowserKey(body.shotKey)||
     !(body.op==='delete'||body.op==='rename'&&validRecordName(body.name))))throw Object.assign(Error(),{status:400})
  }
  if(route==='shots'&&(typeof body.shotKey!=='string'||body.shotKey.length>96))throw Object.assign(Error(),{status:400})
  return json
 }
 // Redirects must never carry an upload token to another destination.
 async function postToOndo(route,body,grant){
  const json=requestBody(route,body)
  const ctl=request=new AbortController(),timeout=setTimeout(()=>ctl.abort(),15000)
  try{
   const headers={'Content-Type':'application/json'}
   if(grant)headers.Authorization='Bearer '+grant.token
   const response=await fetch(api+route,{method:'POST',mode:'cors',redirect:'error',credentials:'omit',
    referrerPolicy:'no-referrer',cache:'no-store',headers,body:json,signal:ctl.signal})
   if(!response.ok)throw Object.assign(Error(),{status:response.status})
   return await response.json()
  }finally{clearTimeout(timeout);if(request===ctl)request=null}
 }
 $('ondoConnect').onclick=async()=>{
  if(link||working||!canPair())return
  const code=$('ondoCode').value.trim()
  if(!/^[A-Za-z0-9_-]{22,128}$/.test(code))return say('ondocoffee에서 발급한 일회용 코드를 붙여넣으세요.')
  $('ondoCode').value=''
  const device=owner
  working=true;say('')
  try{
   const g=await postToOndo('pair',{version:1,code,origin:address})
   if(g?.version!==1||g.origin!==address||typeof g.token!=='string'||!/^[a-zA-Z0-9_-]{43,256}$/.test(g.token)||
      typeof g.linkId!=='string'||!/^[a-zA-Z0-9_-]{16,80}$/.test(g.linkId)||
      typeof g.account!=='string'||!g.account.trim()||g.account.length>80||/[\u0000-\u001f\u202a-\u202e]/.test(g.account))
    throw Error()
   if(owner!==device||!canPair()||!confirmDialog(g.account+' 계정에 이 머신의 새 추출 기록을 자동으로 보낼까요?\n프로필 이름, 추출 결과, 온도와 스팀 그래프가 포함됩니다. 편집을 허용하면 이 브라우저에 남은 기록의 이름 변경과 삭제도 양쪽에 반영됩니다.'))return
   const baseline=Array.from({length:20},(_,i)=>info.slot_rev?.[i]??cloud.find(r=>r.slot===i)?.revision??0)
   const next={owner:device,id:g.linkId,account:g.account,token:g.token,since:Date.now(),baseline,
    boot:live.wand?.boot,drive:live.drive?.id||0}
   await transaction((s,t)=>{
    s.get('owner').onsuccess=e=>{if(e.target.result!==device||!canPair())return t.abort()
     s.add(next,key)}
   })
   link=next;paused=false;count=0;failures=0
   $('record')._record=null;channel?.postMessage('ondo-link');say('계정을 연결했습니다.');requestSync()
  }catch(e){
   say(e.status===404?'ondocoffee 연동 API를 확인하세요.':e.status>=400&&e.status<500?
    '주소를 확인하고 새 코드를 발급해 주세요.':'연결하지 못했습니다. 인터넷과 ondocoffee 설정을 확인하세요.')
  }finally{working=false;refresh()}
 }
 $('ondoRemove').onclick=async()=>{
  if(!link||!confirmDialog('이 브라우저의 연결과 대기 중인 전송·이름 변경·삭제 요청을 모두 지울까요? 로컬 기록과 이미 전송한 기록은 유지됩니다.'))return
  const old=link
  stop();working=true
  try{
   await transaction((s,t)=>{
    s.get(key).onsuccess=e=>{if(e.target.result?.id!==old.id)return t.abort()
     s.delete(key);s.delete(range())}
   })
   channel?.postMessage('ondo-link')
   try{
    const answer=await postToOndo('unlink',{version:1},old)
    if(answer?.revoked!==true)throw Error()
    say('연결을 해제했습니다.')
   }catch{say('이 브라우저에서 해제했습니다. ondocoffee 계정 설정에서도 연결을 해제하세요.')}
  }catch{await reload();say('연결 해제를 완료하지 못했습니다.')}
  finally{working=false;refresh()}
 }
 // Build a new, bounded schema. Never spread a local archive, POST object,
 // service response or imported JSON into an external payload.
 const finite=n=>num(n)?n:null
 const curve=(values,width)=>(values||[]).map(row=>Array.from({length:width},(_,i)=>finite(row[i])))
 // Apply the same allowlist to new jobs and persisted retries. Local exports
 // may include raw sensors, pump commands, controller flags and link timing.
 function shotFields(b){
  return {version:1,shotKey:b.shotKey,source:b.source,mode:b.mode,
   methods:b.methods.filter(v=>v!=='idle'&&driveModes.includes(v)),
   profile:typeof b.profile==='string'?b.profile.slice(0,160):'',
   startedAtMs:finite(b.startedAtMs),durationS:finite(b.durationS),weightG:finite(b.weightG),
   weightSource:b.weightSource,targetG:finite(b.targetG),targetS:finite(b.targetS),
   temperatureC:finite(b.temperatureC),smart:!!b.smart,piEndS:finite(b.piEndS),partial:!!b.partial,
   points:curve(b.points,7),temperatures:curve(b.temperatures,4),
   recoveredGrams:b.recoveredGrams?.map(finite)??null,
   steam:b.steam.map(w=>({offsetMs:finite(w.offsetMs),durationMs:finite(w.durationMs),points:curve(w.points,5)}))}
 }
 function recordKey(r){
  const machine=r.seq!=null,mode=r.mode==='brew'?'brew':'espresso'
  const [steamBoot,driveId,origin_ms]=Array.isArray(r.shot_session)?r.shot_session:[]
  const session=machine?shotId({mode,steamBoot,driveId,origin_ms}):shotId(r)
  return session||(machine?'slot-'+r.slot+'-'+r.seq+'-'+(r.revision||0):'local-'+r.time)
 }
 function payload(r){
  const machine=r.seq!=null,o=r.outcome,mode=r.mode==='brew'?'brew':'espresso'
  const source=machine?'machine':'browser',shotKey=recordKey(r)
  const mass=machine?archiveWeight(r):null
  const actual=stableWeight(o)
  const weight=actual??(machine?(r.final>0?r.final:null):o?.stop_g??r.points.at(-1)?.[3])
  const duration=finite(o?.stop_ms/1000)??(machine?r.duration:r.points.at(-1)?.[0])
  return shotFields({shotKey,source,mode,methods:shotMethods(r),profile:r.name,
   startedAtMs:machine?null:r.time,durationS:duration,weightG:weight,
   weightSource:actual!=null?'settled':machine?'archive':num(o?.stop_g)?'stop':mode==='brew'?'poured':'display',
   targetG:o?.target_g??r.target,targetS:o?.target_s,temperatureC:r.temp,
   smart:isSmart(r),piEndS:infusionEnd(r),partial:r.partial,
   points:mass?.source==='combined'?mass.samples:r.points,temperatures:r.temps,
   recoveredGrams:mass?.linked&&['json','browser'].includes(mass.source)?mass.samples.map(p=>p[3]):null,
   steam:machine?[]:steamForShot(r).filter(w=>w.points&&showSteamCurve(w)).map(w=>({
    offsetMs:(w.start_ms-r.origin_ms)|0,durationMs:w.duration_ms,points:w.points}))})
 }
 const editTarget=()=>linked()?{id:link.id,account:link.account}:null
 const revision=()=>crypto.getRandomValues(new Uint32Array(4)).join('-')
 // Commit the edit with the local record. Never move a queued edit to a
 // different account, even if the user reconnects while the dialog is open.
 function queueEdit(s,t,target,shotKey,name){
  s.get(key).onsuccess=e=>{
   const grant=e.target.result
   if((grant?.id||null)!==(target?.id||null))return t.abort()
   if(!target)return
   if(!linked()||link.id!==target.id||!validBrowserKey(shotKey))return t.abort()
   const body={version:1,shotKey,op:name?'rename':'delete'}
   if(name){
    body.name=name
    if(grant.sync?.revisions?.[shotKey])body.base=grant.sync.revisions[shotKey]
   }
   else for(const source of ['browser','machine'])s.delete(prefix+source+':'+shotKey)
   // Sort after pending uploads. Renames coalesce, deletes supersede both.
   s.put({edit:true,body,id:target.id,revision:revision()},prefix+'update:'+shotKey)
  }
 }
 async function editsChanged(){
  try{
   const state=await data()
   if(linked()&&link.id===state.grant?.id){count=state.n;refresh();schedule(50)}
  }catch{say('전송 대기열을 확인하세요.')}
 }
 // One durable job per source and extraction. Replacement and acknowledgement
 // compare the exact revision so a late scale or steam sample cannot be lost.
 async function enqueueRecord(r,manual){
  const grant=link
  if(!linked()||!r?.points?.length||r.checkpoint||r.outcome?.status==='pending')return false
  if(!manual){
   if(r.seq!=null){
    if(!r.revision||grant.baseline[r.slot]===r.revision)return false
    const [boot,id]=r.shot_session||[]
    if(boot&&boot===grant.boot&&id<=grant.drive)return false
   }else if(!num(r.time)||r.time<grant.since||
    (r.steamBoot&&r.steamBoot===grant.boot&&r.driveId<=grant.drive))return false
  }
  if(!manual&&removedShots.includes(recordKey(r)))return false
  const body=payload(r)
  if(new Blob([JSON.stringify(body)]).size>768*1024)throw Error('large')
  const k=prefix+body.source+':'+body.shotKey
  const job={body,id:grant.id,revision:revision()}
  await transaction((s,t)=>{
   s.get(key).onsuccess=e=>{
    if(e.target.result?.id!==grant.id||link?.id!==grant.id)return t.abort()
    s.put(job,k)
   }
  })
  if(link?.id!==grant.id)return false
  const state=await data()
  if(state.grant?.id!==grant.id||link?.id!==grant.id)return false
  count=state.n;refresh();schedule()
  return true
 }
 function saved(r){
  if(!linked())return
  enqueueRecord(r,false).catch(e=>say(e.message==='large'?'전송 한도를 넘었습니다. 측정 데이터를 파일로 저장하세요.':
   '전송 대기열에 저장하지 못했습니다. 추출 기록에서 다시 보내세요.'))
 }
 async function send(r){
  const dest=$('recordNotice')
  if(!linked()||!confirmDialog(link.account+' 계정에 이 추출 기록을 보낼까요?'))return
  try{dest.textContent=await enqueueRecord(r,true)?'전송 대기에 추가했습니다.':'추출 완료 후 다시 시도하세요.'}
  catch(e){dest.textContent=e.message==='large'?'전송 한도를 넘었습니다.':'대기열을 저장하지 못했습니다.'}
 }
 // Only compare identities in this browser's retained directory. Never list
 // cloud records, download curves or treat a missing row as a deletion.
 function requestSync(force=false){
  if(!linked()||document.hidden||leaving)return
  clearTimeout(pullRetry)
  wantPull=!link.editsPaused
  if(force===true&&wantPull)forcePull=true
  schedule(150)
 }
 async function pull(grant,force){
  let prior,retained=[]
  await transaction((s,t)=>{
   s.get(key).onsuccess=e=>{
    const current=e.target.result
    if(current?.id!==grant.id||current.owner!==owner||current.paused)return t.abort()
    if(current.editsPaused)grant.editsPaused=true
    prior=current.sync
   }
   s.get('recent:shot').onsuccess=e=>{retained=e.target.result||[]}
  },'readonly')
  if(link!==grant||!linked()||grant.editsPaused)return
  const keys=[...new Set(retained.slice(0,20).map(recordKey))]
   .filter(validBrowserKey).sort()
  if(!keys.length)return
  const tag=!force&&prior?.keys?.join()===keys.join()?prior.tag:undefined
  const reply=await postToOndo('sync-shots',{version:1,keys,tag},grant)
  if(link!==grant||!linked())return
  const token=v=>typeof v==='string'&&/^[\w-]{1,80}$/.test(v)
  if(reply?.version!==1||!token(reply.tag)||!Array.isArray(reply.changes)||reply.changes.length>keys.length)throw Error()
  const changes=new Map()
  for(const c of reply.changes){
   if(!keys.includes(c?.shotKey)||changes.has(c.shotKey))throw Error()
   if(c.op!=='delete'&&(c.op!=='rename'||!validRecordName(c.name)||!(c.rev===''||token(c.rev))))throw Error()
   changes.set(c.shotKey,c)
  }
  if(tag===reply.tag&&!changes.size)return
  const sync={keys,tag:reply.tag,revisions:{}},applied=[]
  let conflict=false
  // A tab can finish a shot, edit a title or switch accounts during fetch.
  // Recheck the grant and the stored directory under the same write lock.
  await transaction((s,t)=>{
   s.get('owner').onsuccess=e=>{if(e.target.result!==grant.owner)return t.abort()}
   s.get(key).onsuccess=e=>{
    const current=e.target.result
    if(link!==grant||current?.id!==grant.id||current.paused||current.editsPaused||current.owner!==owner)return t.abort()
    if(current.sync?.tag!==prior?.tag)return t.abort()
    let removed=[]
    s.get('recent:removed').onsuccess=e=>{removed=e.target.result||[]}
    s.get('recent:shot').onsuccess=e=>{
     const list=e.target.result||[]
     for(const entry of list.slice()){
      const id=recordKey(entry),c=changes.get(id)
      if(!c)continue
      if(c.rev)sync.revisions[id]=c.rev
      const jobKey=prefix+'update:'+id
      s.get(jobKey).onsuccess=e=>{
       const pending=e.target.result
       if(c.op==='delete'){
        for(const source of ['browser','machine'])s.delete(prefix+source+':'+id)
        s.delete(jobKey)
       }else{
        if(pending){
         if(pending.body.op==='delete'||(pending.body.base||'')===c.rev)return
         s.delete(jobKey)
         if(entry.name!==c.name)conflict=true
        }
        if(entry.name===c.name)return
       }
       const change={key:entry.key,name:c.op==='rename'?c.name:null}
       writeRecordEdit(s,t,list,entry,change,removed)
       applied.push(change)
      }
     }
     const receipts=(current.receipts||[]).filter(k=>changes.get(k.split(':')[1])?.op!=='delete')
     s.put({...current,sync,receipts},key)
    }
   }
  })
  if(link!==grant)return
  if(applied.length){
   applyRecordEdits(applied)
   channel?.postMessage({recordEdits:applied})
   text('saved',conflict?'두 곳에서 이름을 변경해 ondocoffee에 저장된 이름을 적용했습니다.':
    'ondocoffee에서 추출 기록 '+applied.length+'건의 변경을 반영했습니다.')
  }
  count=(await data()).n
 }
 async function drain(){
  if(!linked()||working||paused||!count&&!wantPull)return
  if(!idle()&&!(wantPull&&!connected&&!document.hidden&&!leaving))return schedule(3500)
  const grant=link
  const pulling=wantPull,forced=forcePull
  let job,k,delay=650
  working=true;refresh()
  try{
   if(pulling){
    wantPull=forcePull=false
    await pull(grant,forced)
    if(link===grant){pullFailures=0;say('')}
    return
   }
   const blockedUploads=new Set()
   await transaction(s=>{
    s.get(key).onsuccess=e=>{
     if(e.target.result?.id!==grant.id||e.target.result.paused)return
     if(e.target.result.editsPaused)grant.editsPaused=true
     s.openCursor(range()).onsuccess=e=>{
      const c=e.target.result
      if(!c)return
      if(c.value.id!==grant.id||grant.editsPaused&&c.value.edit)return c.continue()
      if(c.value.blocked){
       attempts.set(c.key.slice(prefix.length),'blocked')
       // Both upload prefixes sort before update:. A blocked upload
       // holds only its own rename, even after a page reload.
       if(!c.value.edit)blockedUploads.add(c.value.body.shotKey)
       return c.continue()
      }
      if(c.value.edit&&c.value.body.op==='rename'&&blockedUploads.has(c.value.body.shotKey))return c.continue()
      job=c.value;k=c.key
     }
    }
   },'readonly')
   if(link!==grant)return
   if(!job){
    count=(await data()).n
    if(count){
     say('일부 기록을 보낼 수 없습니다. 연동 설정을 확인한 뒤 다시 시도하세요.')
     delay=0
    }
    return
   }
   if(!idle())return
   const b=job.body
   let deleted=false
   if(job.edit){
    const body={version:1,op:b.op,shotKey:b.shotKey}
    if(b.op==='rename'){
     body.name=b.name
     if(b.base)body.base=b.base
    }
    const ack=await postToOndo('edit-shot',body,grant)
    if(ack?.edited!==true||ack.shotKey!==b.shotKey||ack.op!==b.op)throw Error()
   }else{
    const ack=await postToOndo('shots',shotFields(b),grant)
    if(!(ack?.saved===true||ack?.deleted===true)||ack.shotKey!==b.shotKey||ack.source!==b.source)throw Error()
    if(ack.deleted===true){
     deleted=true
     wantPull=forcePull=!grant.editsPaused
     text('saved','ondocoffee에서 삭제한 기록은 다시 전송하지 않습니다.')
    }
   }
   if(link!==grant)return
   const last=Date.now()
   await transaction(s=>{
    s.get(key).onsuccess=e=>{
     const current=e.target.result
     if(current?.id!==grant.id)return
     if(deleted){
      // A tombstone acknowledges no upload. Never release a pending rename.
      const update=prefix+'update:'+b.shotKey
      s.get(update).onsuccess=e=>{
       const pending=e.target.result
       if(pending?.id===grant.id&&pending.body.op==='rename')s.delete(update)
      }
     }
     let receipts=current.receipts||[]
     if(deleted||b.op==='delete')receipts=receipts.filter(v=>!v.endsWith(':'+b.shotKey))
     else if(!job.edit){
      const id=k.slice(prefix.length)
      receipts=[id,...receipts.filter(v=>v!==id)].slice(0,128)
     }
     s.put({...current,last,receipts},key)
     s.get(k).onsuccess=e=>{if(e.target.result?.revision===job.revision)s.delete(k)}
    }
   })
   const state=await data()
   if(link!==grant)return
   count=state.n;grant.last=last;failures=0;say('')
  }catch(e){
   if(link!==grant)return
   delay=Math.min(300000,5000*2**Math.min(6,failures++))
   if(job&&k){
    attempts.set(k.slice(prefix.length),[400,401,403,409,412,413,422].includes(e.status)?'blocked':'retry')
    redrawHistory()
   }
   if(e.status===401||e.status===403){
    paused=true;say('권한이 만료됐습니다. 연결을 해제하고 새 코드로 연결하세요.')
    await transaction(s=>{s.get(key).onsuccess=e=>{
     if(e.target.result?.id===grant.id)s.put({...e.target.result,paused:true},key)
    }}).catch(()=>{})
   }else if(e.status===412&&(pulling||job?.edit)){
    // Permission applies to the whole link, but never suspends uploads.
    clearTimeout(pullRetry);wantPull=forcePull=false
    grant.editsPaused=true
    await transaction(s=>{s.get(key).onsuccess=e=>{
     if(e.target.result?.id===grant.id)s.put({...e.target.result,editsPaused:true},key)
    }}).catch(()=>say('편집 보류 상태를 저장하지 못했습니다.'))
    delay=650
   }else if(pulling){
    // An older relay or an offline network must not block queued uploads.
    delay=650
    if([400,413].includes(e.status))say('변경 확인 요청을 보낼 수 없습니다. 기록을 확인하세요.')
    else{
     say('ondocoffee 변경 사항을 확인하지 못했습니다. 자동으로 다시 시도합니다.')
     clearTimeout(pullRetry)
     forcePull=forcePull||forced
     pullRetry=setTimeout(requestSync,Math.min(300000,5000*2**Math.min(6,pullFailures++)))
    }
   }else if(job?.edit&&e.status===409){
    // Do not loop on an edit to a record that has since aged out. The
    // account revision wins, but only a still-retained key can be pulled.
    await transaction(s=>{
     // Keep recovery unconditional even if the tab closes before the pull.
     s.get(key).onsuccess=e=>{
      const current=e.target.result
      if(current?.id===grant.id&&current.sync)s.put({...current,sync:{...current.sync,tag:undefined}},key)
     }
     s.get(k).onsuccess=e=>{
      if(e.target.result?.revision===job.revision)s.put({...job,blocked:'conflict'},k)
     }
    })
    wantPull=forcePull=true
    delay=150
   }else if(job&&[400,413,422].includes(e.status)){
    await transaction(s=>{s.get(k).onsuccess=e=>{
     if(e.target.result?.revision===job.revision)s.put({...job,blocked:true},k)
    }}).catch(()=>{})
    say('전송할 수 없는 기록을 보관하고 다음 기록을 확인합니다.')
   }else say('전송 대기 중 · 연결이 복구되면 자동으로 다시 시도합니다.')
  }finally{
   working=false;refresh()
   if(delay||wantPull)schedule(delay)
  }
 }
 $('ondoRetry').onclick=async()=>{
  if(!linked()||working)return
  const id=link.id
  try{
   await transaction(s=>{
    s.get(key).onsuccess=e=>{
     if(e.target.result?.id!==id)return
     s.put({...e.target.result,paused:false,editsPaused:false},key)
     s.openCursor(range()).onsuccess=e=>{
      const c=e.target.result
      if(!c)return
      if(c.value.id===id&&c.value.blocked)c.update({...c.value,blocked:false})
      c.continue()
     }
    }
   })
   if(link?.id!==id)return
   attempts.clear();redrawHistory()
   link.editsPaused=paused=false;failures=pullFailures=0;say('');requestSync(true)
  }catch{say('전송 대기열을 확인하세요.')}
 }
 window.addEventListener('online',requestSync)
 window.addEventListener('pageshow',()=>setTimeout(requestSync,0))
 document.addEventListener('visibilitychange',requestSync)
 return {restore,reload,refresh,linked,stop,saved,send,editTarget,queueEdit,editsChanged,recordKey,status}
})()

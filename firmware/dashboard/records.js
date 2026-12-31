// Graph data is separate from profile sync and its outbox. Keep a small
// directory for each clock. Read samples only for a visible graph or export.
const graphHeads=new WeakMap(),loadedGraphs=new WeakMap(),unsavedGraphs=new Map()
let graphReadError=false,erasing=false
const graphStamp=r=>[r.points.length,r.temps?.length,r.drive?.length,r.diagnostics?.length,
 r.lastIndex,r.status,r.partial,r.profile_revisions?.length,r.outcome?.status,
 r.outcome?.settled_g,r.outcome?.runoff?.length,r.checkpoint].join('/')
// A temporary writer tag lives only on the directory entry of an
// unmerged checkpoint. It never enters the shot data, JSON or a request.
const checkpointWriters=new WeakMap()
function extendsCheckpoint(r,h){
 return h.writer&&h.writer===checkpointWriters.get(r)&&r.checkpoint&&shotId(r)===shotId(h)&&
  r.points.length>=h.n&&(r.temps?.length||0)>=(h.temps||0)&&
  (r.drive?.length||0)>=(h.drive||0)&&(r.diagnostics?.length||0)>=(h.diag||0)
}
const graphType=r=>r.session==null?'shot':'steam'
// The LCD counter increments at *stop*. Only this controller identity
// survives a reload, a second tab and the transition to the result screen.
function shotId(r){
 if(!['espresso','brew'].includes(r?.mode)||![r.steamBoot,r.driveId,r.origin_ms].every(
   x=>Number.isInteger(x)&&x>=0&&x<=0xffffffff)||!r.steamBoot||!r.driveId)return ''
 return [r.mode,r.steamBoot,r.driveId,r.origin_ms].join('-')
}
const sameDrive=(a,b)=>a.mode===b.mode&&a.driveId===b.driveId&&a.steamBoot===b.steamBoot
// Controller rows are ordered, but a forced stop can share the exact
// millisecond of a pump sample. Keep the longer run at each timestamp
// in controller order, without doubling shared rows across tabs.
function mergeSamples(a,b){
 const out=[]
 let i=0,j=0
 while(i<a.length&&j<b.length){
  const t=a[i][0],u=b[j][0]
  if(t<u){out.push(a[i++]);continue}
  if(t>u){out.push(b[j++]);continue}
  const ai=i++,bj=j++
  while(i<a.length&&a[i][0]===t)i++
  while(j<b.length&&b[j][0]===t)j++
  if(i-ai>=j-bj){for(let k=ai;k<i;k++)out.push(a[k])}
  else for(let k=bj;k<j;k++)out.push(b[k])
 }
 return out.concat(a.slice(i),b.slice(j))
}
// Do not synthesize temperature, mass or a stable tail. Preserve observed
// samples from BOTH writers, with the complete 10 Hz trace as the base.
function mergeShot(a,b){
 if(!shotId(a)||shotId(a)!==shotId(b))return b
 const [main,other]=!!a.checkpoint!==!!b.checkpoint?(a.checkpoint?[b,a]:[a,b]):
  a.points.length>b.points.length||
  a.points.length===b.points.length&&(!a.partial||b.partial)?[a,b]:[b,a]
 const r={...other,...main,time:Math.min(a.time,b.time)}
 if(a.originalName!=null){r.originalName=a.originalName;r.name=a.name}
 if(!main.checkpoint){
  delete r.checkpoint
  if(other.checkpoint){r.partial=!!main.partial;r.end=main.end}
 }
 r.points=r.mode==='brew'?mergeSamples(main.points,other.points):main.points.map((p,i)=>{
  const q=other.points[i]
  if(!q||q[0]!==p[0])return p
  const v=q.length>p.length?q.slice():p.slice()
  if(num(p[6])||num(q[6]))v[6]=num(p[6])?p[6]:q[6]
  return v
 })
 for(const key of ['temps','drive','diagnostics']){
  if(!a[key]||!b[key])continue
  r[key]=mergeSamples(main[key],other[key])
 }
 if(r.drive){
  for(const k of ['driveNext','driveTotal'])r[k]=Math.max(a[k]||0,b[k]||0)
  r.drivePartial=r.drive.length<r.driveTotal||!!(a.drivePartial&&b.drivePartial)
 }
 if(a.profile_revisions&&b.profile_revisions){
  const changes=[...a.profile_revisions,...b.profile_revisions].sort((u,v)=>u.observed_ms-v.observed_ms)
  r.profile_revisions=changes.filter((p,i)=>!i||p.slot!==changes[i-1].slot||p.revision!==changes[i-1].revision)
 }
 if(a.outcome&&b.outcome){
  const rank=o=>o.status==='stable'&&num(o.settled_g)?4:
   o.status==='pending'?1:o.status==='interrupted'?2:3
  const x=a.outcome,y=b.outcome
  r.outcome=rank(x)>rank(y)||rank(x)===rank(y)&&(x.runoff?.length||0)>=(y.runoff?.length||0)?x:y
  // An offline read marks an unfinished result interrupted. Only the
  // matching live controller can resume it after reconnecting.
  if(x.status==='interrupted'&&y.status==='pending'&&b===result&&
     live?.wand?.boot===b.steamBoot&&live.drive?.id===b.driveId&&live.drive.origin_ms===b.origin_ms)
   r.outcome=y
  if(x.stop_ms===y.stop_ms&&x.runoff&&y.runoff)
   r.outcome={...r.outcome,runoff:x.runoff.length>y.runoff.length?x.runoff:y.runoff}
 }
 return r
}
// A second tab may join an open steam cycle after the controller ring
// advances. Only splice real, overlapping samples from this very session.
function restoreSteamPrefix(r,old){
 if(!old||old.start_ms!==r.start_ms||steamKey(old)!==steamKey(r)||old.lastIndex>r.lastIndex)return
 const first=r.points[0],at=old.points.findIndex(p=>p[0]===first[0]&&p[5]===first[5])
 if(at<=0)return
 const joined=old.points.slice(0,at).concat(r.points)
 const complete=!old.partial&&joined.length===old.points.length+r.lastIndex-old.lastIndex
 r.points=joined
 r.time=Math.min(old.time,r.time)
 r.driveIds=[...new Set([...old.driveIds,...r.driveIds])]
 r.purge=old.purge||r.purge
 r.partial=!complete||joined.some(p=>!num(p[1]))
 if(num(old.min_c))r.min_c=Math.min(old.min_c,r.min_c??old.min_c)
 if(num(old.duration_ms))r.duration_ms=old.duration_ms
 if(r.status==='ready'&&num(r.duration_ms))r.recovery_ms=joined.at(-1)[0]-r.duration_ms
}
function rememberShot(r){
 const id=shotId(r)
 if(id&&removedShots.includes(id))return
 const old=id&&history.find(v=>shotId(v)===id)
 if(old?.points)Object.assign(r,mergeShot(old,r))
 history=[r,...history.filter(v=>!id||shotId(v)!==id)].slice(0,20)
}
// On an idle result screen reuse a complete trace before requesting any
// more pages. 0.23's directory lacked origin_ms, so verify the actual body.
async function resumeShot(l){
 const d=l.drive,id=shotId({mode:'espresso',steamBoot:l.wand?.boot,driveId:d?.id,origin_ms:d?.origin_ms})
 if(!id||d.running)return false
 if(removedShots.includes(id))return true
 const candidates=history.filter(r=>r.mode==='espresso'&&r.steamBoot===l.wand.boot&&r.driveId===d.id)
 if(!candidates.length||!await loadGraphs(candidates.flatMap(neededGraphs)))return false
 const r=candidates.find(v=>shotId(v)===id)
 if(!r||r.partial||r.points.length!==l.hist_n||r.driveNext<d.total||r.drivePartial)return false
 result=r
 result.completedShot=l.shot
 if(!r.outcome||['pending','interrupted'].includes(r.outcome.status)){
  if(captureFinish(r,d))saveHistory()
 }
 return true
}
function graphHeader(r,type,key){
 const {name,time,mode,driveId,steamBoot,session,boot,driveIds,start_ms,lastIndex,status,duration_ms,partial}=r
 return {key,time,name,mode,driveId,steamBoot,origin_ms:r.origin_ms,session,boot,driveIds,start_ms,lastIndex,status,duration_ms,partial,
  methods:type==='shot'&&!r.checkpoint?methodsFor(r):undefined,originalName:r.originalName,steamUsed:r.steamUsed,
  tail:type==='shot'?tailExample(r):undefined,
  usage:type==='steam'?steamUsage(r):undefined,purge:r.purge,last:r.points.at(-1)?.[0],final:r.points.at(-1)?.[3],
  n:r.points.length,temps:r.temps?.length,drive:r.drive?.length,diag:r.diagnostics?.length,
  stamp:graphStamp(r)}
}
function validGraph(r,type){
 return r&&Array.isArray(r.points)&&(type==='shot'||(
  Number.isInteger(r.boot)&&Number.isInteger(r.session)&&r.points.length&&Array.isArray(r.driveIds)&&
  r.points.every(p=>Array.isArray(p)&&p.length===7&&num(p[0]))))
}
function sameCounts(h,r,type){
 return validGraph(r,type)&&r.points.length===h.n&&r.temps?.length===h.temps&&
  r.drive?.length===h.drive&&r.diagnostics?.length===h.diag
}
function interruptGraph(r){
 // A reloaded page must never finish an old shot from a new device session.
 if(r.outcome?.status==='pending')r.outcome.status='interrupted'
 if(steamOpen(r))r.status='interrupted'
}
function graphNotice(){
 const missing=unsavedGraphs.size
 $('recordAlert').hidden=!(missing||graphReadError)
 text('recordIssue',missing?'저장하지 못한 기록 '+missing+'건이 있어요. 창을 닫기 전에 JSON을 저장하세요.':
  '기록을 읽지 못했습니다. 저장 공간과 브라우저 권한을 확인하세요.')
 $('backupGraphs').hidden=!missing
 $('retryGraphs').hidden=!missing||!db
}
$('backupGraphs').onclick=()=>{
 const rows=[...unsavedGraphs.values()]
 saveJSON({shots:rows.filter(r=>graphType(r)==='shot').map(exportShot),
  ...steamExport(rows.filter(r=>graphType(r)==='steam'))},'unsaved-'+Date.now())
}
$('retryGraphs').onclick=async()=>{
 $('retryGraphs').disabled=true
 try{
  const rows=[...unsavedGraphs.values()]
  for(const type of ['shot','steam'])await storeGraphs(type,rows.filter(r=>graphType(r)===type))
 }finally{$('retryGraphs').disabled=false}
}
async function storeGraphs(type,rows,legacy){
 if(erasing)return
 const entries=[]
 for(const r of rows){
  if(!r.points||type==='shot'&&removedShots.includes(ondo.recordKey(r)))continue
  const prev=graphHeads.get(r)
  const stamp=graphStamp(r)
  if(prev?.stamp===stamp&&!unsavedGraphs.has(prev.key))continue
  const id=type==='steam'?steamKey(r):legacy?'old-'+entries.length:shotId(r)||
   r.time+'-'+crypto.getRandomValues(new Uint32Array(1))[0]
  const h={key:prev?.key||'graph:'+type+':'+id,stamp}
  entries.push([r,h])
  graphHeads.set(r,h)
 }
 if(!entries.length)return
 const dir='recent:'+type
 try{
  if(!db)throw Error()
  // Read, merge, prune and commit in one transaction, also across tabs.
  // A quota failure aborts the entire change, leaving prior records intact.
  await transaction((s,t)=>{
   s.get('owner').onsuccess=e=>{
    if((e.target.result||'')!==owner)return t.abort()
    let removed=[]
    if(type==='shot'&&!legacy)s.get('recent:removed').onsuccess=e=>{removed=e.target.result||[]}
    s.get(dir).onsuccess=e=>{
     const stored=e.target.result||[]
     if(legacy&&stored.length)return t.abort()
     const items=new Map(stored.map(h=>[h.key,h]))
     // IndexedDB serializes writers. Read matching bodies while this lock
     // is held, even if the other tab finished after this tab's last poll.
     let pending=0,shots=[]
     const previous=new Map()
     const fetchOld=(key,accept)=>{
      pending++
      s.get(key).onsuccess=e=>{accept(e.target.result);if(!--pending)commit()}
     }
     if(type==='steam'){
      fetchOld('recent:shot',v=>shots=v||[])
      for(const [r,h] of entries){
       const old=items.get(h.key)
       if(old&&old.lastIndex<=r.lastIndex&&r.points[0]?.[0]>0)
        fetchOld(h.key,v=>{if(validGraph(v,'steam'))previous.set(h.key,v)})
      }
     }
     else if(!legacy)for(const h of stored){
      // Only the same uninterrupted writer has all of its prior samples.
      // Re-read on a final save, reload, foreign write or any merged entry.
      if(entries.some(([r,next])=>shotId(r)&&sameDrive(r,h)&&
         (next.key!==h.key||!extendsCheckpoint(r,h))))
       fetchOld(h.key,v=>{if(validGraph(v,'shot'))previous.set(h.key,v)})
     }
     function commit(){
      for(const [r,h] of entries){
       if(type==='shot'&&removed.includes(ondo.recordKey(r))){h.removed=true;continue}
       if(type==='steam')restoreSteamPrefix(r,previous.get(h.key))
       const id=type==='shot'&&shotId(r)
       let writer=checkpointWriters.get(r)
       if(id)for(const [key,old] of previous){
        if(shotId(old)!==id)continue
        writer=null
        Object.assign(r,mergeShot(old,r))
        if(key!==h.key){items.delete(key);s.delete(key)}
       }
       // Steam or a final scale sample may have arrived while waiting
       // for the lock. Write counts and data from the very same tick.
       Object.assign(h,graphHeader(r,type,h.key))
       if(writer)h.writer=writer
       if(items.get(h.key)?.lastIndex>h.lastIndex)continue
       s.put(r,h.key)
       items.set(h.key,h)
      }
      const sorted=[...items.values()].sort((a,b)=>b.time-a.time)
      const latest=type==='steam'?retainedSteam(sorted,[...shots,...history]):sorted.slice(0,20)
      const keep=new Set(latest.map(h=>h.key))
      for(const h of sorted)if(!keep.has(h.key))s.delete(h.key)
      s.put(latest,dir)
      if(legacy){
       s.get(dir).onsuccess=e=>{if(e.target.result?.length!==entries.length)t.abort()}
       for(const [,h] of entries)s.get(h.key).onsuccess=e=>{
        if(!sameCounts(h,e.target.result,type))t.abort()
       }
      }
     }
     if(!pending)commit()
    }
   }
  })
  for(const [r,h] of entries)if(graphHeads.get(r)===h)unsavedGraphs.delete(h.key)
  if(!legacy&&ondo.linked()){
   for(const [r,h] of entries){
    if(h.removed)continue
    if(type==='shot')ondo.saved(r)
    else if(!steamOpen(r))for(const shot of history)
     if(shot.points&&shot.steamBoot===r.boot&&r.driveIds.includes(shot.driveId))ondo.saved(shot)
   }
  }
  if(legacy){
   // Delete only the exact legacy value we verified, after commit.
   try{if(localStorage.getItem(legacy.key)===legacy.raw)localStorage.removeItem(legacy.key)}catch{}
  }
 }catch{
  if(!erasing)for(const [r,h] of entries)if(graphHeads.get(r)===h)unsavedGraphs.set(h.key,r)
 }
 graphNotice()
 if(db&&unsavedGraphs.size&&!retryGraphsTimer&&graphRetries<4){
  retryGraphsTimer=setTimeout(()=>{
   retryGraphsTimer=0
   if(!erasing&&unsavedGraphs.size)$('retryGraphs').click()
  },2000*2**graphRetries++)
 }
 if(!unsavedGraphs.size)graphRetries=0
}
let retryGraphsTimer=0,graphRetries=0
function saveHistory(){return storeGraphs('shot',history)}
function saveSteam(){
 wandSaved=Date.now()
 return storeGraphs('steam',steamLog)
}
window.addEventListener('pagehide',saveSteam)
function readGraph(r){
 if(r.points)return Promise.resolve()
 if(loadedGraphs.has(r))return loadedGraphs.get(r)
 const h=graphHeads.get(r)
 const read=transaction(s=>{
  s.get(h.key).onsuccess=e=>{
   const data=e.target.result
   const type=graphType(r)
   if(sameCounts(h,data,type)||validGraph(data,type)&&(type==='steam'?data.lastIndex>=h.lastIndex:
      shotId(r)&&shotId(r)===shotId(data)&&data.points.length>=h.n)){
    Object.assign(r,data)
    interruptGraph(r)
    h.stamp=graphStamp(r)
   }
  }
 },'readonly').then(()=>{if(!r.points)throw Error()}).finally(()=>loadedGraphs.delete(r))
 loadedGraphs.set(r,read)
 return read
}
// Machine archives may show a weight trace only after matching every
// pressure and flow sample. Skip unrelated shots using the summary first.
function neededGraphs(r){
 if(!r)return []
 if(r.seq!=null)return (r.machineWeight&&!r.points?.some(p=>p[3]==null))||r.localGrams?[]:history.filter(v=>{
  const h=graphHeads.get(v)
  return !v.points&&h&&v.mode==='espresso'&&!v.partial&&Math.abs(h.last-r.duration)<=.11&&
   num(h.final)&&Math.abs(h.final-r.final)<=1
 })
 return [r,...steamForShot(r)].filter(v=>!v.points&&graphHeads.has(v))
}
async function loadGraphs(rows){
 try{
  await Promise.all(rows.map(readGraph))
  weightCache=new WeakMap()
  return true
 }catch{graphReadError=true;graphNotice();return false}
}
function graphReady(r,container){
 const rows=neededGraphs(r)
 if(!rows.length){container._reading=null;return true}
 if(container._reading!==r){
  container._reading=r
  container._view=null
  html(container.id,'기록을 읽는 중입니다.')
  loadGraphs(rows).then(ok=>{
   if(container._reading!==r)return
   if(ok){container._reading=null;container._view=null;render()}
   else html(container.id,'기록을 읽지 못했습니다.')
  })
 }
 return false
}
async function restoreGraphs(items){
 restorePins(items)
 removedShots=items.get('recent:removed')||[]
 async function list(type,key){
  const headers=items.get('recent:'+type)
  if(headers?.length)return headers.map(h=>{
   const {name,time,mode,driveId,steamBoot,boot,session,driveIds,start_ms,duration_ms,status,partial,lastIndex}=h
   const row={name,time,mode,driveId,steamBoot,origin_ms:h.origin_ms,boot,session,driveIds,start_ms,duration_ms,status,partial,lastIndex,purge:h.purge}
   graphHeads.set(row,h)
   return row
  })
  let raw
  try{
   raw=localStorage.getItem(key)
   if(!raw)return []
   const saved=JSON.parse(raw)
   if(!Array.isArray(saved))throw Error()
   const rows=saved.filter(r=>validGraph(r,type)).slice(0,20)
   rows.forEach(interruptGraph)
   if(rows.length&&rows.length===saved.length&&db)await storeGraphs(type,rows,{key,raw})
   if(rows.length!==saved.length){graphReadError=true;graphNotice()}
   return rows
  }catch{if(raw){graphReadError=true;graphNotice()}return []}
 }
 history=await list('shot',storage)
 // Upgrade duplicate 0.23 entries only after checking both full identities.
 // Other entries stay lazy. A failed commit leaves every old body intact.
 const possible=history.filter(r=>r.driveId&&r.steamBoot&&history.some(v=>v!==r&&sameDrive(v,r)))
 if(possible.length&&await loadGraphs(possible)){
  const found=new Map(),merged=new Set()
  history=history.filter(r=>{
   const id=shotId(r)
   if(!id)return true
   if(!found.has(id)){found.set(id,r);return true}
   const kept=found.get(id)
   Object.assign(kept,mergeShot(kept,r))
   graphHeads.delete(kept);merged.add(kept)
   return false
  })
  if(merged.size)await storeGraphs('shot',[...merged])
 }
 steamLog=await list('steam',wandKey)
 const latest=steamLog[0]
 if(latest){
  await loadGraphs([...new Set([latest,steamLog.find(showSteamCurve)].filter(Boolean))])
  if(latest.points&&Number.isInteger(latest.lastIndex)){
   wandBoot=latest.boot;wandNext=latest.lastIndex+1
  }
 }
}

// Never send the imported file to the machine. Retain only its measured
// net grams, alongside the matching, immutable local copy of this slot.
function sameSlot(a,b){
 return a&&b&&['seq','slot','n','duration','final'].every(k=>a[k]===b[k])&&
  equal(a.points,b.points)&&equal(a.flags,b.flags)
}
function importedGrams(r,file){
 const h=file?.record,g=file?.weightTrace?.grams
 if(file?.weightTrace?.hz===10&&Array.isArray(g)&&g.length>=10&&g.length<=6000&&
    sameSlot(h,r)&&Math.abs((g.length-1)/10-r.duration)<=.11&&g.every(validGram)&&
    Math.abs(g.at(-1)-r.final)<=1&&g.some(v=>v>0))return g
 if(Array.isArray(file?.columns)&&equal(file.columns.slice(0,6),['s','bar','ml_s','g','target_bar','target_ml_s'])&&
    archiveMatches(r,h))return h.points.map(p=>p[3])
}
async function restoreWeight(r,input){
 const file=input.files?.[0],notice=$('recordNotice'),device=owner
 if(!file||!r||archiveWeight(r).linked)return
 input.value=''
 const same=()=>archive===r&&source==='machine'&&device===owner&&!erasing&&notice.isConnected
 try{
  if(!dbAvailable())throw Error('브라우저 저장 공간과 연결한 머신을 확인하세요.')
  if(file.size>5*1024*1024)throw Error('5 MB 이하의 추출 기록 JSON을 선택하세요.')
  let data
  try{data=JSON.parse((await file.text()).replace(/^\uFEFF/,''))}
  catch{throw Error('측정 데이터로 저장한 JSON 파일을 선택하세요.')}
  if(!same())return
  const localGrams=importedGrams(r,data)
  if(!localGrams)throw Error('이 추출과 일치하는 무게 곡선이 없습니다. 같은 추출의 브라우저 JSON을 선택하세요.')
  const key='record:'+r.seq
  await transaction((s,t)=>{
   s.get('owner').onsuccess=e=>{if(e.target.result!==device)t.abort()}
   s.get(key).onsuccess=e=>{
    const current=e.target.result
    if(!same()||!sameSlot(current,r)||current.machineWeight||current.localGrams||archiveWeight(r).linked)return t.abort()
    s.put({...current,localGrams},key)
   }
  })
  r.localGrams=localGrams
  weightCache.delete(r)
  if(same()){$('record')._record=null;render()}
 }catch(e){if(same())notice.textContent=e.message}
}
function measurementButton(kind,disabled=false){
 return '<button type="button" class="soft" data-save="'+kind+'"'+(disabled?' disabled':'')+'>측정 데이터 저장</button>'
}
// Keep deleted identities for the last LCD slots, so a reload on the result
// screen or a late scale/checkpoint write cannot recreate the browser copy.
let removedShots=[]
const validRecordName=name=>typeof name==='string'&&name.length>0&&name.length<=80&&
 name===name.trim()&&!/[\x00-\x1f\x7f\u202a-\u202e]/.test(name)
// Update existing rows only. Browser eviction never goes through this path.
function writeRecordEdit(s,t,list,entry,change,removed){
 const {key,name}=change,id=ondo.recordKey(entry)
 editPin(s,entry,change,id)
 if(name){
  entry.name=name
  s.get(key).onsuccess=e=>{
   const data=e.target.result
   if(!validGraph(data,'shot')||ondo.recordKey(data)!==id)return t.abort()
   data.originalName??=data.name
   data.name=name
   s.put(data,key)
  }
 }else{
  s.delete(key)
  list.splice(list.indexOf(entry),1)
  const i=removed.indexOf(id)
  if(i>=0)removed.splice(i,1)
  removed.unshift(id);removed.splice(40)
  change.removed=removed
  s.put(removed,'recent:removed')
 }
 s.put(list,'recent:shot')
}
function applyRecordEdits(changes){
 const selected=history[recIndex]
 for(const {key,name,removed,shotKey} of changes){
  for(const [mode,pin] of pins)if(ondo.recordKey(pin)===shotKey){
   if(!name)pins.delete(mode)
   else{pin.originalName??=pin.name;pin.name=name}
  }
  const r=history.find(v=>graphHeads.get(v)?.key===key)
  if(removed)removedShots=removed
  if(!r)continue
  if(name){
   r.originalName??=r.name
   r.name=graphHeads.get(r).name=name
  }else{
   history=history.filter(v=>v!==r)
   if(result===r)result=null
   unsavedGraphs.delete(key)
  }
 }
 if(source==='local')recIndex=history.includes(selected)?history.indexOf(selected):Math.max(0,Math.min(recIndex,history.length-1))
 graphNotice()
 $('record')._record=null
 render()
}
async function editRecord(r,target,name){
 const h=graphHeads.get(r)
 if(!h||!dbAvailable()||erasing||!history.includes(r)||unsavedGraphs.has(h.key))throw Error()
 const key=h.key,id=ondo.recordKey(r),change={key,name}
 await transaction((s,t)=>{
  let removed=[]
  s.get('owner').onsuccess=e=>{if(e.target.result!==owner)return t.abort()}
  if(!name)s.get('recent:removed').onsuccess=e=>{removed=e.target.result||[]}
  s.get('recent:shot').onsuccess=e=>{
   const list=e.target.result||[],entry=list.find(v=>v.key===key)
   if(!entry||entry.name!==r.name||ondo.recordKey(entry)!==id)return t.abort()
   writeRecordEdit(s,t,list,entry,change,removed)
   ondo.queueEdit(s,t,target,id,name)
  }
 })
 applyRecordEdits([change])
 channel?.postMessage({recordEdits:[change]})
 if(target)ondo.editsChanged()
 text('saved',(name?'이름을 변경했습니다.':'이 브라우저에서 삭제했습니다.')+(target?' ondocoffee 동기화 요청을 저장했습니다.':''))
}
function manageRecord(r,remove){
 const target=ondo.editTarget()
 const dialog=$('recordEditor'),input=$('recordName'),save=$('saveRecord')
 const where=target?'이 브라우저와 ondocoffee의 '+target.account+' 계정':'이 브라우저'
 const failure='저장하지 못했습니다. 연결 계정과 기록을 확인하고 다시 시도하세요.'
 if(remove){
  if(!confirmDialog('“'+r.name+'” 기록을 '+where+'에서 삭제할까요?\n'+
    (target?'같은 추출의 두 출처가 ondocoffee에서 함께 삭제됩니다. ':'')+'머신 원본과 커피 일지의 요약은 유지됩니다.'))return
  editRecord(r,target,null).catch(()=>text('saved',failure))
  return
 }
 const original=r.name
 input.value=original
 text('recordScope',where+'에 적용됩니다.')
 text('recordError','')
 save.disabled=false
 $('recordForm').onsubmit=async e=>{
  e.preventDefault()
  const name=input.value.trim()
  if(!validRecordName(name))return text('recordError','이름을 1~80자로 입력하세요.')
  if(original!==r.name||!history.includes(r))return text('recordError','기록이 변경됐습니다. 창을 닫고 다시 확인하세요.')
  if(name===r.name)return closeDialog(dialog)
  save.disabled=true
  try{await editRecord(r,target,name);closeDialog(dialog)}
  catch{text('recordError',failure);save.disabled=false}
 }
 showDialog(dialog);input.select()
}
$('cancelRecord').onclick=()=>closeDialog($('recordEditor'))
$('recordEditor').onclose=()=>{$('recordForm').onsubmit=null}
function recordHeader(r){
 if(r.seq!=null||recIndex<0)return '<div class="flex recordTop">'+originTag(r.seq!=null)+pinButton(r)+'</div><h2>'+esc(r.name)+'</h2>'
 return '<div class="flex recordTop">'+badge(r.mode==='brew'?'브루잉':'에스프레소')+originTag(false)+pinButton(r)+
  '<div class="recordEdits"><button type="button" id="renameRecord" aria-label="이름 변경" title="이름 변경">'+icon('edit')+'이름 변경</button>'+
  '<button type="button" id="deleteRecord" class="remove" aria-label="기록 삭제" title="기록 삭제">'+icon('trash')+'기록 삭제</button></div></div>'+
  '<h2>'+esc(r.name)+'</h2>'
}
function recordActions(r,incomplete){
 const mass=r.seq!=null&&archiveWeight(r)
 const canImport=!incomplete&&mass?.source==='final'&&r.final>0&&r.points.length>=10
 let note=''
 if(mass)note=mass.source==='combined'?'같은 추출의 브라우저 기록으로 무게 누락 구간을 채웠습니다.':mass.source==='machine'?'머신에 저장된 추출 무게 곡선입니다.':
  mass.source==='browser'?'같은 추출의 브라우저 기록에서 무게 곡선을 불러왔습니다.':
  mass.source==='json'?'이 브라우저에 저장한 JSON의 무게 곡선입니다.':
  canImport?'최종 무게만 남아 있어요. 같은 추출의 브라우저 JSON에서 무게 곡선을 불러올 수 있습니다.':
  r.final>0?'이 기록에는 최종 무게만 남아 있습니다.':'이 기록에는 저울 측정값이 없습니다.'
 return (note?'<p class="sub">'+note+'</p>':'')+
  '<div class="detailActions"><button type="button" class="action" data-from-shot '+(incomplete?'disabled':'')+'>'+icon('plus')+'프로필로 만들기</button>'+
  measurementButton('json',incomplete)+
  (ondo.linked()&&recIndex>=0&&!incomplete?'<button class="soft" type="button" id="ondoSend">ondocoffee에 보내기</button>':'')+
  (canImport?'<button type="button" class="soft" data-load-weight>무게 곡선 불러오기</button><input id="weightFile" type="file" hidden accept=".json,application/json">':'')+
  '</div><p id="recordNotice" role="status"></p>'
}

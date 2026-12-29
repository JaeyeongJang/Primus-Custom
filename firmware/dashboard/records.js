// Graph data is separate from profile sync and its outbox. Keep a small
// directory for each clock. Read samples only for a visible graph or export.
const graphHeads=new WeakMap(),loadedGraphs=new WeakMap(),unsavedGraphs=new Map()
let graphReadError=false,erasing=false
const graphStamp=r=>[r.points.length,r.lastIndex,r.status,r.partial,r.outcome?.status,
 r.outcome?.settled_g,r.outcome?.runoff?.length].join('/')
const graphType=r=>r.session==null?'shot':'steam'
function graphHeader(r,type,key){
 const {name,time,mode,driveId,steamBoot,session,boot,driveIds,start_ms,lastIndex,status,duration_ms,partial}=r
 return {key,time,name,mode,driveId,steamBoot,session,boot,driveIds,start_ms,lastIndex,status,duration_ms,partial,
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
  if(!r.points)continue
  const prev=graphHeads.get(r)
  if(prev?.stamp===graphStamp(r)&&!unsavedGraphs.has(prev.key))continue
  const id=type==='steam'?steamKey(r):legacy?'old-'+entries.length:
   r.time+'-'+crypto.getRandomValues(new Uint32Array(1))[0]
  const h={key:prev?.key||'graph:'+type+':'+id,stamp:graphStamp(r)}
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
    s.get(dir).onsuccess=e=>{
     const stored=e.target.result||[]
     if(legacy&&stored.length)return t.abort()
     const items=new Map(stored.map(h=>[h.key,h]))
     for(const [r,h] of entries){
      // Steam or a final scale sample may have arrived while waiting
      // for the lock. Write counts and data from the very same tick.
      Object.assign(h,graphHeader(r,type,h.key))
      if(items.get(h.key)?.lastIndex>h.lastIndex)continue
      s.put(r,h.key)
      items.set(h.key,h)
     }
     const latest=[...items.values()].sort((a,b)=>b.time-a.time)
     for(const h of latest.splice(20))s.delete(h.key)
     s.put(latest,dir)
     if(legacy){
      s.get(dir).onsuccess=e=>{if(e.target.result?.length!==entries.length)t.abort()}
      for(const [,h] of entries)s.get(h.key).onsuccess=e=>{
       if(!sameCounts(h,e.target.result,type))t.abort()
      }
     }
    }
   }
  })
  for(const [r,h] of entries)if(graphHeads.get(r)===h)unsavedGraphs.delete(h.key)
  if(legacy){
   // Delete only the exact legacy value we verified, after commit.
   try{if(localStorage.getItem(legacy.key)===legacy.raw)localStorage.removeItem(legacy.key)}catch{}
  }
 }catch{
  if(!erasing)for(const [r,h] of entries)if(graphHeads.get(r)===h)unsavedGraphs.set(h.key,r)
 }
 graphNotice()
}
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
   if(sameCounts(h,data,type)||type==='steam'&&validGraph(data,type)&&data.lastIndex>=h.lastIndex){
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
 if(r.seq!=null)return history.filter(v=>{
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
 async function list(type,key){
  const headers=items.get('recent:'+type)
  if(headers?.length)return headers.map(h=>{
   const {name,time,mode,driveId,steamBoot,boot,session,driveIds,start_ms,duration_ms,status,partial,lastIndex}=h
   const row={name,time,mode,driveId,steamBoot,boot,session,driveIds,start_ms,duration_ms,status,partial,lastIndex,purge:h.purge}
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
 steamLog=await list('steam',wandKey)
 const latest=steamLog[0]
 if(latest){
  await loadGraphs([...new Set([latest,steamLog.find(showSteamCurve)].filter(Boolean))])
  if(latest.points&&Number.isInteger(latest.lastIndex)){
   wandBoot=latest.boot;wandNext=latest.lastIndex+1
  }
 }
}

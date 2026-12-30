// One cursor in flight. Each answer contains a complete snapshot and only
// the unseen rows. Dropping a socket never advances a cursor or replays a POST.
const liveTiming=(()=>{
 const columns='state state_name act phase link_ok t_hw t_gp t_st tgt_hw tgt_gp tgt_st pressure flow weight scale setpoint sp_kind brew_s preinf_s shot_ml paddle_mode err stop_reason sw so lg level fill_pct preheat_pct hist_n shot adc_bad_total uptime_ms seq prof slp mo pi_n steam_elapsed_s tare_start zero_wait scr rm ctl rdy bt hb heat steam pm mp mf nw sc'.split(' ')
 function unpack(data){
  const v=data.v
  if(!Array.isArray(v)||v.length!==columns.length)throw Error('live format')
  delete data.v
  columns.forEach((k,i)=>data[k]=v[i])
  if(![data.pressure,data.flow].every(Number.isFinite)||
     ![data.scr,data.hist_n,data.uptime_ms].every(Number.isInteger))throw Error('live fields')
  return data
 }
 const recent=[]
 let enabled=false,socket,opening,pending,failures=0,retryAt=0,stableSince=0
 function backoff(){
  const delay=Math.min(60000,3000*2**Math.min(failures++,5))
  retryAt=performance.now()+delay*(.85+Math.random()*.15)
 }
 function drop(s,failed=false){
  if(!s||s!==socket)return
  socket=null
  clearTimeout(opening)
  s.onopen=s.onmessage=s.onerror=s.onclose=null
  s.close()
  if(failed)backoff()
  pending?.finish(null)
 }
 function configure(version){
  drop(socket)
  enabled=version===1&&location.protocol==='https:'&&typeof WebSocket==='function'
 }
 // Keep the first screen independent of the upgrade and its TLS handshake.
 function warm(){
  if(!enabled||socket||document.hidden||performance.now()<retryAt)return
  let s
  try{s=new WebSocket('wss://'+location.host+'/stream')}catch{backoff();return}
  socket=s;stableSince=0
  opening=setTimeout(()=>drop(s,true),2400)
  s.onopen=()=>{if(s===socket)clearTimeout(opening)}
  s.onerror=s.onclose=()=>drop(s,true)
  s.onmessage=event=>{
   if(s!==socket)return
   if(!pending)return drop(s,true)
   try{
    const [status,wait,work,data]=JSON.parse(event.data)
    if(![200,403,503].includes(status)||![wait,work].every(Number.isInteger))throw Error()
    if(status===200){
     unpack(data)
     // A second viewer can evict us from either TLS slot. A single good
     // reply between evictions must not reset the reconnect backoff.
     if(!stableSince)stableSince=performance.now()
     if(performance.now()-stableSince>15000)failures=retryAt=0
    }
    pending.finish({response:{status,ok:status===200},data,wait,work,transport:'WSS',busy:status===503})
    if(status===403)configure(0)
    else if(document.hidden)drop(s)
   }catch{drop(s,true)}
  }
 }
 function frame(url,signal){
  const s=socket
  if(s?.readyState!==1||pending||signal.aborted)return null
  return new Promise(resolve=>{
   const cancel=()=>drop(s)
   const timer=setTimeout(()=>drop(s,true),1100)
   pending={finish(result){
    clearTimeout(timer)
    signal.removeEventListener('abort',cancel)
    pending=null
    resolve(result)
   }}
   signal.addEventListener('abort',cancel,{once:true})
   try{s.send(url.split('?')[1]||'-')}catch{drop(s,true)}
  })
 }
 async function https(url,signal){
  // A v1 machine accepts the stream's compact snapshot over HTTPS too.
  // The first read and fallback keep the exact same cursor as a WS frame.
  const compact=enabled
  const path=compact?'/live?pack=1'+(url.includes('?')?'&'+url.split('?')[1]:''):url
  const response=await fetch(path,{signal,credentials:'same-origin',redirect:'error',cache:'no-store'})
  const body=await response.text()
  const parts=/lcd;dur=(\d+),\s*app;dur=(\d+)/.exec(response.headers.get('Server-Timing')||'')
  const data=compact&&response.ok?JSON.parse(body):null
  if(data?.v)unpack(data)
  return {response,body,data,transport:'HTTPS',wait:parts?Number(parts[1]):null,work:parts?Number(parts[2]):null,
   busy:response.status===503&&response.headers.get('X-Primus-Busy')==='lcd'}
 }
 async function request(url,signal){
  if(!/^\/live(?:\?from=\d+(?:&drive=\d+&di=\d+(?:&tail=\d+)?(?:&wi=\d+&wb=\d+)?)?)?$/.test(url))throw Error('live path')
  const start=performance.now()
  let retried=false
  const stream=frame(url,signal)
  let reply=stream&&await stream
  const fallback=!!stream&&!reply
  if(signal.aborted)throw new DOMException('Aborted','AbortError')
  if(!reply){
   retried=!!stream
   reply=await https(url,signal)
  }
  // At most one retry, only for a failed stream or explicit LCD contention.
  if(!retried&&reply.busy){
   retried=true
   await new Promise(resolve=>setTimeout(resolve,80))
   if(signal.aborted)throw new DOMException('Aborted','AbortError')
   reply=await https(url,signal)
  }
  const {wait,work,transport}=reply
  return {...reply,sample:{ms:Math.round(performance.now()-start),retried,fallback,wait,work,transport}}
 }
 window.addEventListener('pagehide',()=>configure(0))
 window.addEventListener('online',()=>{retryAt=0})
 window.addEventListener('offline',()=>drop(socket))
 document.addEventListener('visibilitychange',()=>{if(document.hidden&&!pending)drop(socket)})
 function record(sample){
  recent.push(sample)
  if(recent.length>20)recent.shift()
  return sample.ms
 }
 function range(samples){
  if(!samples.length)return '—'
  const values=[...samples].sort((a,b)=>a-b)
  const mid=values.length/2
  return Math.round((values[Math.floor(mid)]+values[Math.ceil(mid)-1])/2)+' / '+values.at(-1)+' ms'
 }
 function stats(){
  if(!recent.length)return {range:'—',peak:'—'}
  const top=recent.reduce((a,b)=>b.ms>=a.ms?b:a)
  const parts=top.wait===null?'—':top.wait+' / '+top.work+' ms'
  return {range:range(recent.map(r=>r.ms)),peak:(top.retried?'재요청 후 ':'')+parts}
 }
 function delay(n){return Math.round(Math.min(8000,400*2**Math.min(5,n-1))*(.85+.15*Math.random()))}
 return {configure,warm,delay,ready:()=>socket?.readyState===1,close:()=>drop(socket),mode:()=>recent.at(-1)?.transport,request,record,stats,range,reset(){recent.length=0}}
})()

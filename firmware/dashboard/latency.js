// Only /live is retried, once, on the explicit LCD lock timeout. Never
// retry a command or PIN. Include the wait and retry in the displayed RTT.
const liveTiming=(()=>{
 const recent=[]
 async function request(url,signal){
  if(!/^\/live(?:\?from=\d+(?:&drive=\d+&di=\d+)?)?$/.test(url))throw Error('live path')
  const start=performance.now()
  let retried=false
  const options={signal,credentials:'same-origin',redirect:'error',cache:'no-store'}
  let response=await fetch(url,options)
  if(response.status===503&&response.headers.get('X-Primus-Busy')==='lcd'){
   await response.text()
   retried=true
   await new Promise(resolve=>setTimeout(resolve,80))
   response=await fetch(url,options)
  }
  const body=await response.text()
  const ms=Math.round(performance.now()-start)
  const timing=response.headers.get('Server-Timing')||''
  const parts=/lcd;dur=(\d+),\s*app;dur=(\d+)/.exec(timing)
  const sample={ms,retried,wait:parts?Number(parts[1]):null,work:parts?Number(parts[2]):null}
  return {response,body,sample}
 }
 function record(sample){
  recent.push(sample)
  if(recent.length>20)recent.shift()
  return sample.ms
 }
 function stats(){
  if(!recent.length)return {range:'—',peak:'—'}
  const sorted=recent.slice().sort((a,b)=>a.ms-b.ms)
  const top=sorted[sorted.length-1],mid=sorted.length/2
  const median=Math.round((sorted[Math.floor(mid)].ms+sorted[Math.ceil(mid)-1].ms)/2)
  const parts=top.wait===null?'—':top.wait+' / '+top.work+' ms'
  return {range:median+' / '+top.ms+' ms',peak:(top.retried?'재요청 후 ':'')+parts}
 }
 return {request,record,stats,reset(){recent.length=0}}
})()

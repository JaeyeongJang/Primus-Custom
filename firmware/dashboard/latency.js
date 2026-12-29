// Only /live is retried, once, on the explicit LCD lock timeout. Never
// retry a command or PIN. Include the wait and retry in the displayed RTT.
const liveTiming=(()=>{
 const recent=[]
 async function request(url,signal){
  if(!/^\/live(?:\?from=\d+(?:&drive=\d+&di=\d+(?:&tail=\d+)?(?:&wi=\d+&wb=\d+)?)?)?$/.test(url))throw Error('live path')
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
 return {request,record,stats,range,reset(){recent.length=0}}
})()

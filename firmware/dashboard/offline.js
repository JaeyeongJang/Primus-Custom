// Both the QR page and dashboard can be a user's first or bookmarked visit.
// Never hold up rendering IndexedDB records for a network update or install.
async function prepareOffline(){
 const sw=navigator.serviceWorker
 if(!isSecureContext||!sw||!window.caches){
  document.documentElement.classList.add('neo')
  throw Error('unsupported')
 }
 let timer,port
 async function verify(){
  let reg=await sw.getRegistration('/a/')
  if(!reg?.active){
   reg=await sw.register('/a/sw.js',{scope:'/a/',updateViaCache:'none'})
   // ready alone may never settle if the first install failed.
   const worker=reg.installing||reg.waiting||reg.active
   if(!worker)throw Error('install')
   await new Promise((resolve,reject)=>{
    const check=()=>{
     if(worker.state==='activated')resolve()
     else if(worker.state==='redundant')reject(Error('install'))
    }
    worker.addEventListener('statechange',check)
    check()
   })
  }
  // An active registration can survive eviction of the cached pages.
  const channel=new MessageChannel()
  port=channel.port1
  const result=new Promise((resolve,reject)=>{
   port.onmessage=e=>e.data===true?resolve():reject(Error('cache'))
  })
  reg.active.postMessage('verify-shell',[channel.port2])
  return result
 }
 try{
  await Promise.race([verify(),new Promise((_,reject)=>{
   timer=setTimeout(()=>reject(Error('timeout')),20000)
  })])
 }finally{clearTimeout(timer);port?.close();document.documentElement.classList.add('neo')}
}

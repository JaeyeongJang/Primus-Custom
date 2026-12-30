// Take this once, synchronously before any session, data binding, PIN
// interaction or editor setup. The worker only accepts the exact bytes of
// one of its two build-time public HTML files. Never reconstruct on retry.
let initialShell=''
try{
 if(isSecureContext&&navigator.serviceWorker&&!navigator.serviceWorker.controller){
  initialShell='<!doctype html>\n'+document.documentElement.outerHTML
   .replace('<html lang="ko"><head>','<html lang="ko">\n<head>')
   .replace(/ (hidden|disabled|required|data-home)=""/g,' $1')
   .replace(/<\/body><\/html>$/,'\n</body>\n</html>\n')
 }
}catch{} // The browser may deny storage access. Keep the online UI usable.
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
   if(initialShell&&reg.installing)worker.postMessage({type:'initial-shell',body:initialShell})
   initialShell=''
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
 }finally{initialShell='';clearTimeout(timer);port?.close();document.documentElement.classList.add('neo')}
}

// An installed worker may be older than the firmware even when verify-shell
// succeeds. Check the actual active worker, not a cached version label.
if(document.getElementById('applySite')&&isSecureContext&&navigator.serviceWorker){
 const sw=navigator.serviceWorker,version=document.getElementById('siteUpdate').dataset.version
 const panel=document.getElementById('siteUpdate'),apply=document.getElementById('applySite')
 const message=document.getElementById('siteMessage')
 let retry=0,busy=false,target=''
 function inspect(){
  if(!sw.controller)return
  const channel=new MessageChannel()
  channel.port1.onmessage=({data})=>{
   channel.port1.close()
   if(!/^\d+\.\d+$/.test(data)||data===version||target&&data!==target)return
   panel.hidden=apply.hidden=false
   apply._ready='웹 '+data+' 준비 완료 · 현재 '+version
   updateSiteButton()
  }
  sw.controller.postMessage('shell-version',[channel.port2])
  setTimeout(()=>channel.port1.close(),3000)
 }
 sw.addEventListener('controllerchange',inspect)
 window.checkPrimusUpdate=async value=>{
  if(!/^\d+\.\d+$/.test(value)||busy||document.hidden)return
  if(target!==value){target=value;retry=0;panel.hidden=apply.hidden=true}
  if(value===version||!apply.hidden||Date.now()<retry)return
  busy=true;retry=Date.now()+60000
  panel.hidden=false
  message.textContent='웹 '+version+' · 머신 '+value+' · 새 화면 확인 중'
  try{
   const reg=await sw.getRegistration('/a/')
   if(!reg)throw Error()
   inspect()
   if(!reg.installing)await reg.update()
   inspect()
  }catch{message.textContent='웹 '+version+' · 다시 연결되면 새 화면을 확인합니다.'}
  finally{busy=false}
 }
 apply.onclick=()=>{updateSiteButton();if(!apply.hidden&&!apply.disabled)location.reload()}
}

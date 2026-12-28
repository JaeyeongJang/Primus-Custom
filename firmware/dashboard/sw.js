// Only public, versioned-at-build-time UI assets. Never intercept sessions,
// measurements, credentials, commands or API calls (even on network failure).
const prefix='primus-ui-', cache=prefix+'__REVISION__'
const files=['primus.html','check.html','app.webmanifest','icon-192.png','icon-512.png']
const urls=files.map(path=>new URL(path,self.registration.scope).href)
self.addEventListener('install',e=>e.waitUntil((async()=>{
 const c=await caches.open(cache)
 // Serial fetches respect the LCD's limited open sockets.
 for(const url of urls){
  const r=await fetch(url,{cache:'no-store',credentials:'omit',redirect:'error'})
  if(!r.ok)throw Error('Missing app asset')
  await c.put(url,r)
 }
})()))
self.addEventListener('activate',e=>e.waitUntil((async()=>{
 for(const k of await caches.keys())if(k.startsWith(prefix)&&k!==cache)await caches.delete(k)
 await self.clients.claim()
})()))
self.addEventListener('fetch',e=>{
 const req=e.request
 if(req.method!=='GET'||!urls.includes(req.url))return
 e.respondWith(caches.open(cache).then(async c=>(await c.match(req))||fetch(req)))
})

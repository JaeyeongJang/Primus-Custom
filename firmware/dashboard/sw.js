// Public shell only. Keep session, PIN, measurements and commands network-only.
const prefix='primus-ui-', cache=prefix+'__REVISION__'
const files=['primus.html','check.html','app.webmanifest','apple-touch-icon-152x152.png','apple-touch-icon-167x167.png','apple-touch-icon.png','icon-192.png','icon-512.png','regular.woff2','bold.woff2']
const urls=files.map(path=>new URL(path,self.location.href).href)
const fingerprints=__FINGERPRINTS__
const copies=new Map()
async function acceptCopy(body){
 if(typeof body!=='string'||body.length>512000)return
 const bytes=new TextEncoder().encode(body)
 const digest=await crypto.subtle.digest('SHA-256',bytes)
 const hash=btoa(String.fromCharCode(...new Uint8Array(digest)))
 const i=files.findIndex(name=>name.endsWith('.html')&&fingerprints[name]===hash)
 if(i>=0)copies.set(urls[i],bytes)
}
async function download(c,url,serve=false){
 // Return the same response to this client even if a newer worker takes
 // over and retires our cache between put() and a second match().
 async function store(r){
  await c.put(url,serve?r.clone():r)
  if(serve)return r
 }
 const bytes=copies.get(url)
 if(bytes){
  copies.delete(url)
  return store(new Response(bytes,{headers:{'Content-Type':'text/html; charset=utf-8',
   'X-Frame-Options':'DENY','X-Content-Type-Options':'nosniff','Cache-Control':'no-store'}}))
 }
 const ctl=new AbortController(),timer=setTimeout(()=>ctl.abort(),5000)
 try{
  const name=files[urls.indexOf(url)]
  const request={credentials:'omit',redirect:'error',signal:ctl.signal,integrity:'sha256-'+fingerprints[name]}
  // Reuse only same-build public assets. A stale browser cache entry must
  // never replace a newer font or image when the URL is unchanged.
  let r
  if(/\.(png|woff2)$/.test(name)){
   try{r=await fetch(url,{...request,cache:'force-cache'})}catch{}
  }
  if(!r)r=await fetch(url,{...request,cache:'reload'})
  if(!r.ok)throw Error('Missing app asset')
  return await store(r)
 }finally{clearTimeout(timer)}
}
async function fill(){
 const c=await caches.open(cache)
 // Serial fetches respect the LCD's limited open sockets.
 for(const url of [urls[2],urls[0],urls[1],...urls.slice(3)]){
  if(await c.match(url))continue
  try{await download(c,url)}
  catch{
   if(/\.(png|woff2)$/.test(url))continue // An unavailable icon or font must not block a bookmark.
   await download(c,url)
  }
 }
}
// Swap the complete public shell for the next navigation. Never reload an
// open editor or a live graph, and never proxy authenticated API requests.
self.addEventListener('install',e=>e.waitUntil((async()=>{
 try{await fill()}
 catch(error){await caches.delete(cache);throw error}
 await self.skipWaiting()
})()))
self.addEventListener('activate',e=>e.waitUntil((async()=>{
 await self.clients.claim()
 for(const k of await caches.keys())if(k.startsWith(prefix)&&k!==cache)await caches.delete(k)
})()))
self.addEventListener('message',e=>{
 if(e.data?.type==='initial-shell'&&self.registration.installing){
  e.waitUntil(acceptCopy(e.data.body))
  return
 }
 if(e.data==='shell-version'){
  e.ports[0]?.postMessage('__PL_VERSION__')
  return
 }
 if(e.data!=='verify-shell'||!e.ports[0])return
 e.waitUntil(fill().then(()=>e.ports[0].postMessage(true),()=>e.ports[0].postMessage(false)))
})
self.addEventListener('fetch',e=>{
 const req=e.request
 if(req.method!=='GET')return
 const u=new URL(req.url)
 if(u.origin!==self.location.origin)return
 let key=req.url
 if(req.mode==='navigate'){
  // Old bookmarks may include a firmware version. Never store query strings.
  if(u.pathname==='/a/')key=urls[0]
  else if(['/a/primus.html','/a/check.html'].includes(u.pathname))key=u.origin+u.pathname
 }
 if(!urls.includes(key))return
 e.respondWith((async()=>{
  const c=await caches.open(cache)
  const page=await c.match(key)
  if(page)return page
  try{return await download(c,key,true)}
  catch(error){
   // A bookmark can outlive just its cached PIN page.
   if(req.mode==='navigate'&&key===urls[1]&&await c.match(urls[0]))
    return Response.redirect(urls[0],302)
   throw error
  }
 })().catch(()=>fetch(req)))
})

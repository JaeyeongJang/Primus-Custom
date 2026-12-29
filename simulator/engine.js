// No filesystem, clock, network, or device APIs are exposed to the module.
async function machine(binary,store,log=()=>{},cold=false){
 let c
 const textDecoder=new TextDecoder()
 const bytes=()=>new Uint8Array(c.memory.buffer)
 function str(p){
   if(!p)return ''
   const mem=bytes(),end=mem.indexOf(0,p)
   return textDecoder.decode(mem.subarray(p,end))
 }
 const sim={
   log:p=>log(str(p)),
   read(p,d,n){let a=store.get(str(p));if(a?.length!==n)return 0;bytes().set(a,d);return 1},
   write(p,d,n){let k=str(p);if(!k)store.clear();else if(n)store.set(k,bytes().slice(d,d+n));else store.delete(k);return 1}
 }
 const wasi_snapshot_preview1={
   environ_get:()=>0,
   environ_sizes_get(a,b){const v=new DataView(c.memory.buffer);v.setUint32(a,0,true);v.setUint32(b,0,true);return 0},
   fd_close:()=>8,fd_fdstat_get:()=>8,fd_seek:()=>8,fd_write:()=>8,
   proc_exit:n=>{throw Error('WASI '+n)}
 }
 const mod=await WebAssembly.instantiate(binary,{sim,wasi_snapshot_preview1})
 c=mod.instance.exports
 c._initialize()
 const fb=c.start(Math.floor(Date.now()/1000)-new Date().getTimezoneOffset()*60,+cold)
 return {c,str,frame:()=>new Uint8ClampedArray(c.memory.buffer,fb,480*480*4),
   state:()=>{const p=c.state();return Array.from(new Float32Array(c.memory.buffer,p,32))},
   screen:()=>str(c.screen()),profile:()=>str(c.profile()),reason:()=>str(c.reason())}
}

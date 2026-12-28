// The only shared interface between the two sites. No network calls.
(function(global){
'use strict'
const tag='PRIMUS.1.', maxLength=180000
const check=(v,m='코드에 올바르지 않은 값이 있습니다.')=>{if(!v)throw Error(m)}
function number(v,lo,hi,step=0){
 check(Number.isFinite(v)&&v>=lo&&v<=hi&&(!step||Math.abs(Math.round(v/step)-v/step)<1e-6))
 return v
}
function str(v,n){check(typeof v==='string'&&v.length<=n);return v}
function unpack(code,prefix,limit){
 const text=code.trim()
 check(text.startsWith(prefix)&&text.length<=limit,'코드 종류나 길이를 확인하세요. '+prefix+' 로 시작해야 합니다.')
 try{
  return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(Uint8Array.from(atob(text.slice(prefix.length)),c=>c.charCodeAt(0))))
 }catch{throw Error('코드가 손상됐습니다. 처음부터 끝까지 복사하세요.')}
}
function pack(r){
 let bin=''
 for(const b of new TextEncoder().encode(JSON.stringify(r)))bin+=String.fromCharCode(b)
 return tag+btoa(bin)
}
function recipe(text){
 let code=text.trim()
 if(/^https?:\/\//i.test(code))code=new URLSearchParams(new URL(code).hash.slice(1)).get('recipe')||''
 const r=unpack(code,'ONDO.',25000)
 check(r&&Array.isArray(r.steps)&&r.steps.length&&r.steps.length<=20,'온도 푸어링 레시피를 선택하세요.')
 const name=str(r.name,60).trim();check(name&&['HOT','ICE'].includes(r.type??'HOT'))
 const source={name,type:r.type??'HOT',method:str(r.method,80),duration:number(r.duration,1,3600,1),dose:number(r.dose,1,200),temp:number(r.temp,0.01,100),
   ice:r.iceEnabled?number(r.ice,0,5000):0,dilution:r.dilutionEnabled?number(r.dilution,0,5000):0,
   steps:r.steps.map((s,i)=>{
    check(i?s.time>r.steps[i-1].time:s.time===0,'첫 주입은 0초, 이후 시작 시각은 오름차순이어야 합니다.')
    return {time:number(s.time,0,r.duration-1,1),water:number(s.water,0.001,2000),note:str(s.note??'',150)}
   })}
 return source
}
function convert(r){
 check(r.steps.length<=13,'프리머스는 최대 13회 주입할 수 있어요. 온도에서 단계를 줄여 주세요.')
 const rows=r.steps.map((s,i)=>{
  const t=Math.round(s.time/5)*5,g=Math.round(s.water/5)*5
  const next=i+1<r.steps.length?Math.round(r.steps[i+1].time/5)*5:r.duration
  const f=Math.max(4,Math.min(9,Math.ceil(g/Math.max(1,next-t)*2)/2))
  return [g,t,f,0]
 })
 return {name:r.name,dose:r.dose,temp:Math.round(r.temp),rows}
}
function plan(p){
 check(p&&str(p.name,60).trim()&&Array.isArray(p.rows)&&p.rows.length>=1&&p.rows.length<=13)
 const rows=p.rows.map((r,i)=>{
  check(Array.isArray(r)&&r.length===4)
  const [g,t,f,up]=r
  check(i?t>p.rows[i-1][1]:t===0,'첫 주입은 0초, 이후 시작 시각은 앞 단계보다 늦어야 해요.')
  number(g,5,500,5);number(t,0,600,5);number(f,.5,10,.5);check(f!==9.5,'유량은 0.5~9 또는 최대(10)만 가능합니다.')
  number(up,0,1000,.5)
  check(!up||up>=2.5&&up<=Math.floor(g/f*2)/2-(g/f>4?2.5:0),'램프업 범위를 확인하세요.')
  return [g,t,f,up]
 })
 return {name:p.name,dose:p.dose==null?null:number(p.dose,1,200),temp:number(p.temp,70,98,1),rows}
}
function read(code){
 const x=unpack(code,tag,maxLength)
 check(x&&['brew','espresso'].includes(x.mode)&&['machine','demo'].includes(x.source)&&str(x.name,80).trim())
 check(Array.isArray(x.samples)&&x.samples.length>=2&&x.samples.length<=4000,'그래프에 필요한 측정값이 부족하거나 너무 많습니다.')
 let last=-1
 for(const row of x.samples){
  check(Array.isArray(row)&&row.length===4)
  const [t,p,f,w]=row
  number(t,0,8640000,1);check(t>last,'시간 순서가 잘못되었습니다.');last=t
  number(p,-1000,5000,1);number(f,-1000,20000,1);number(w,-200000,2000000,1)
 }
 check(x.outcome==='complete'||x.outcome==='stopped'||x.outcome==='ended')
 const result={mode:x.mode,source:x.source,name:x.name,samples:x.samples,time:number(x.time,0,8640000000000000,1),
   temp:x.temp==null?null:number(x.temp,0,150),outcome:x.outcome}
 if(x.plan){check(x.mode==='brew');result.plan=plan(x.plan)}
 return result
}
function encode(x){
 const result=pack(x)
 return pack(read(result))
}
function series(samples){
 if(samples.length<=1800)return samples
 return Array.from({length:1800},(_,i)=>samples[Math.round(i*(samples.length-1)/1799)])
}
const colors=['#9c5735','#3e7e96','#778849']
function chart(data,w=700,h=248,duration=0){
 const width=Math.max(280,Math.round(w)||700),left=31,right=width-46,base=h-26,top=16
 const last=Math.max(duration,data.at(-1)?.[0]||0,1)
 let max=12,grams=40
 for(const r of data){max=Math.max(max,4*Math.ceil(Math.max(r[1],r[2])/400));grams=Math.max(grams,20*Math.ceil(r[3]/2000))}
 const X=t=>left+(right-left)*t/last,Y=(v,k)=>base-(base-top)*Math.max(0,v)/100/(k===3?grams:max)
 const label=(x,y,value)=>'<text x="'+x+'" y="'+y+'" font-size="11" fill="#817d74" text-anchor="middle">'+value+'</text>'
 let svg='<svg width="100%" viewBox="0 0 '+width+' '+h+'" role="img" aria-label="압력, 유량과 추출량의 시간별 변화">'
 for(let i=0;i<=4;i++){
   const y=base-(base-top)*i/4
   svg+='<path d="M'+left+' '+y+'H'+right+'" stroke="#e3dfd6" stroke-dasharray="3 4"/>'+label(13,y+4,max*i/4)+label(right+25,y+4,grams*i/4+'g')+label(X(last*i/4),h-5,+(last*i/4000).toFixed(1)+'s')
 }
 for(let k=1;k<=3;k++){
  const coords=data.map(r=>X(r[0]).toFixed(2)+','+Y(r[k],k).toFixed(2)).join(' ')
  svg+='<polyline points="'+coords+'" stroke-width="2.3" stroke-linejoin="round" fill="none" stroke="'+colors[k-1]+'"/>'
 }
 return svg+'</svg>'
}
function stats(d){
 const end=d.at(-1)||[0,0,0,0]
 return [(end[0]/1000).toFixed(1)+' s',(d.reduce((max,r)=>Math.max(r[1],max),0)/100).toFixed(1)+' bar',(d.reduce((max,r)=>Math.max(r[2],max),0)/100).toFixed(1)+' mL/s',(end[3]/100).toFixed(1)+' g']
}
function legend(){
 return ['압력 (bar)','유량 (mL/s)','추출량 (g)'].map((n,i)=>'<span style="color:'+colors[i]+';font-size:12px;margin-right:12px">━ '+n+'</span>').join(' ')
}
function description(x){
 return [x.source==='demo'?'가상 추출':'실기 기록',x.mode==='espresso'?'에스프레소':'브루잉',x.outcome==='stopped'?'수동 종료':'',x.temp==null?'':x.temp+' °C',x.plan?.dose?x.plan.dose+' g 도징':''].filter(Boolean).join(' · ')
}
async function copy(field){
 field.focus();field.select();field.setSelectionRange(0,field.value.length)
 try{if(navigator.clipboard?.writeText){await navigator.clipboard.writeText(field.value);return true}}catch{}
 try{return document.execCommand('copy')}catch{return false}
}
global.PrimusExchange={recipe,convert,plan,encode,read,series,chart,legend,stats,copy,description,tag,maxLength}
})(globalThis)

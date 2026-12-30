// Make a new, editable library draft from one immutable record. Never
// fetch today's profile by name: it may have changed since this shot.
function recordKind(r){
 if(r.kind===0||r.kind===1)return r.kind
 let count=0
 const pi=infusionEnd(r)||0
 for(const p of r.points)if(p[0]>=pi)count+=Number(num(p[5]))-Number(num(p[4]))
 return count>0?1:0
}
function recordedSteps(r,k){
 const a=r.points,col=k+1,limit=k?8:12
 if(!Array.isArray(a)||a.length<4||a.length>6000||a.some((p,i)=>!Array.isArray(p)||
   !num(p[0])||!num(p[col])||p[0]<0||p[col]<0||p[col]>600||
   (i?p[0]<=a[i-1][0]||p[0]-a[i-1][0]>2:p[0]>.3)))
  throw Error('연속된 '+(k?'유량':'압력')+' 측정값이 부족해 프로필을 만들 수 없습니다.')
 const last=a.at(-1)[0],end=r.seq!=null?r.duration:last+.1
 if(!num(end)||end<1||end>=120.25||Math.abs(end-last)>.5)
  throw Error('추출의 시작과 끝이 모두 기록된 1~120초 기록을 선택하세요.')
 // Sample the measured trajectory on the editor's half-second grid.
 // Average a short window to reject jitter and interpolate sparse slots.
 const total=Math.round(end*2),v=[]
 let j=0
 for(let i=0;i<=total;i++){
  const t=Math.min(last,i/2)
  while(j+1<a.length&&a[j+1][0]<=t)j++
  const p=a[j],q=a[j+1]
  let sum=0,n=0
  for(let l=Math.max(0,j-2);l<a.length&&a[l][0]<=t+.15;l++)
   if(a[l][0]>=t-.15){sum+=a[l][col];n++}
  const y=n?sum/n:q?p[col]+(q[col]-p[col])*(t-p[0])/(q[0]-p[0]):p[col]
  v.push(Math.min(limit,Math.round(y*10)/10))
 }
 // Split at the largest deviation from the same straight lines the
 // editor and the machine will use. Each interval is at least one second.
 function fit(start,stop){
  const target=v[stop],initial=start?v[start]:0
  let error=0,cut=start
  for(let i=start+1;i<stop;i++){
   const y=initial+(target-initial)*(i-start)/(stop-start)
   const e=Math.abs(y-v[i])
   if(e>error){error=e;cut=i}
  }
  return {start,stop,error,cut}
 }
 const spans=[fit(0,total)]
 while(spans.length<120){
  let idx=-1,max=k ? .15 : .25
  spans.forEach((s,i)=>{
   if(s.stop-s.start>=4&&s.error>max){idx=i;max=s.error}
  })
  if(idx<0)break
  const {start,stop,cut}=spans[idx],middle=Math.max(start+2,Math.min(stop-2,cut))
  spans.splice(idx,1,fit(start,middle),fit(middle,stop))
 }
 const s=spans.map(({start,stop})=>{
  const t=(stop-start)/2
  return [v[stop],t,t,0,0,0]
 })
 const peak=Math.max(...s.map(row=>row[0]))
 if(peak<.1)throw Error('추출 중 측정된 '+(k?'유량':'압력')+'이 너무 낮습니다.')
 // Only an explicit recorded goal is a stop condition. Never substitute
 // the observed yield or today's setting for a disabled or unknown goal.
 const goal=r.seq!=null?r.target:r.outcome?.target_g
 const tg=num(goal)&&goal>=.5&&goal<=100?Math.round(goal*2)/2:0
 if(tg)s.at(-1).splice(3,3,1,0,tg)
 const sc=Number(!!tg||r.final>0||a.some(p=>p[3]>0))
 const w=Math.min(100,Math.max(40,Math.ceil(tg),Math.ceil(r.final||shotWeight(r)||0)))
 return recipeData(false,{k,m:Math.max(1,Math.ceil(peak*2)/2),s,sc,w,pi:template(false).pi})
}
function recordedBrew(r){
 const p=r.plan
 if(!p||!p.g?.length||p.g.length>13||!num(p.t)||
    !['g','s','f','ri'].every(key=>Array.isArray(p[key])&&p[key].length===p.g.length&&p[key].every(num)))
  throw Error('이 브루잉 기록에는 주입 계획이 저장되어 있지 않습니다.')
 return recipeData(true,p)
}
function recipeFromRecord(r){
 if(!r||sending)return
 try{
  if(!dbAvailable())throw Error('머신에 한 번 로그인하고 브라우저 저장 공간을 허용하세요.')
  const b=r.mode==='brew'
  const base=b?recordedBrew(r):recordedSteps(r,recordKind(r))
  let name=[...(r.name||(b?'브루잉':'에스프레소')).replace(/[\x00-\x1f\x7f]/g,'').trim()]
  const bytes=new TextEncoder()
  while(name.length>(b?29:21)||(!b&&bytes.encode(name.join('')).length>25))name.pop()
  const title=suggestedName((name.join('').trim()+' 기록').trim(),b)
  text('recordNotice','')
  showEditor({library:true,b,base,title,record:r})
 }catch(e){text('recordNotice',e.message)}
}
function reviewPours(){
 const view=$('recordCurve')
 if(!view||!draft?.record||!$('editor').open)return
 const g=[],s=[]
 for(const row of $('steps').children){
  const [amount,time]=row.querySelectorAll('input')
  if(!amount.validity.valid||!time.validity.valid){
   view.textContent='주입량과 시작 시각을 확인하세요.'
   return
  }
  g.push(amount.valueAsNumber);s.push(time.valueAsNumber)
 }
 const left=view.querySelector('.pourWindow')?.scrollLeft||0
 view.innerHTML=pourChart({g,s},-1)
 const window=view.querySelector('.pourWindow')
 window.scrollLeft=left
 pourRange(window)
 text('recordBasis','추출 당시의 주입 계획을 가져왔습니다. 현재 '+g.length+'회 · '+quantity({g})+' g')
}
function describeRecordSteps(r,k,peak){
 const d=draft.base
 const note=['실측 '+kindLabel(d)+' 기준']
 if(infusionEnd(r)||r.piSamples>0||r.flags?.[0]&128)note.push('프리인퓨전 구간은 단계에 포함했습니다.')
 if(r.smart||(r.originalName??r.name)==='스마트 추출')note.push('스마트 보정은 적용되지 않습니다.')
 if(peak>d.mhi)note.push('프로필 상한은 '+d.mhi+' '+unit(k)+'입니다.')
 if(r.partial)note.push('수신된 구간만 반영했습니다.')
 text('recordBasis',note.join(' · '))
}
function changeRecordKind(k){
 const old=draft.base.k
 try{
  const d=recordedSteps(draft.record,k)
  if(draft.editedSteps&&!confirmDialog('수정한 단계를 기록의 '+kindLabel(d)+' 곡선으로 다시 만들까요?')){
   $('kind').value=old;return
  }
  draft.base=d;draft.editedSteps=false;text('feedback','')
  draft.timeline.reset(d.s)
  $('top').value=d.m
  $('useScale').value=d.sc
  $('wmax').value=d.w
 }catch(e){
  $('kind').value=old;text('feedback',e.message)
 }
}

// Local, named recipes are separate from machine snapshots and the edit queue.
// Only an explicit transfer can select a recipe on the machine.
// Entries are replaced as a whole, including edits, imports, and sync
// from other tabs. A live poll does not change either shelf.
class RecipeStore extends Map{
 set(id,item){this.index=null;return super.set(id,item)}
 delete(id){this.index=null;return super.delete(id)}
 clear(){this.index=null;super.clear()}
 list(b){
  if(!this.index){
   this.index={E:[],B:[]}
   for(const item of this.values())this.index[family(item.b)].push(item)
   for(const list of Object.values(this.index))list.sort((a,b)=>b.time-a.time)
  }
  return this.index[family(b)]
 }
}
const recipes=new RecipeStore()
const shelves={E:{local:false,id:null},B:{local:false,id:null}}
const recipeList=b=>recipes.list(b)
const family=b=>b?'B':'E'
const currentRecipe=b=>recipes.get(shelves[family(b)].id)
const transferLock=()=>selectionLock()||(info?.recipe_api===1?'':'보관함 전송을 지원하는 머신 펌웨어가 필요합니다.')
const dbAvailable=()=>!!(owner&&db&&problem!=='different')
const quantity=d=>d.g.reduce((sum,v)=>sum+v,0)
const kindLabel=d=>d.k?'유량':'압력'
const summarize=(b,d)=>b?quantity(d)+' g · '+d.t+' °C · '+d.g.length+'회 주입':
 kindLabel(d)+' · '+d.s.length+'단계 · '+d.m+' '+unit(d.k)+(d.tg?' · '+d.tg+' g':'')
const empty=(title,desc='',ico='cup')=>'<div class="empty">'+icon(ico)+'<b>'+esc(title)+'</b>'+esc(desc)+'</div>'
let transfer=null
function profilePage(b){
 const k=family(b),tab=b?'brew':'espresso',label=b?'브루잉':'에스프레소',kind=label+(b?' 프리셋':' 프로필')
 const view=shelves[k]
 $(tab).innerHTML=`
 <div class="heading flex">
  <h1>${label}<span class="count" id="count${k}"></span></h1>
  <div class="tools">
   <button class="soft" aria-label="머신에서 다시 읽기" data-icon="refresh" data-refresh="${b?'brew':'prof'}"><span>다시 읽기</span></button>
   <button class="action" id="new${k}" data-icon="plus">프로필 추가</button>
  </div>
 </div>
 <div class="split">
  <div>
   <div class="seg"><button id="machine${k}">머신</button><button id="mine${k}">내 보관함</button></div>
   <label class="search">${icon('search')}<input type="search" id="find${k}" aria-label="${label} 프로필 검색" placeholder="프로필 이름 검색" autocomplete="off"></label>
   <p class="sub listNote" id="${b?'bcount':'ecount'}"></p>
   <div class="list" id="${b?'presets':'profiles'}"></div>
  </div>
  <article class="detailBox" id="sheet${k}">
   <div id="${b?'preset':'detail'}">저장된 프로필을 확인하고 있습니다.</div>
   <div class="detailActions" id="machineTools${k}">
    <button class="soft" id="edit${k}" data-icon="edit" aria-label="${kind} 수정" disabled>수정</button>
    <button class="soft" id="copy${k}" data-icon="copy" disabled>보관함에 복사</button>
    <button class="action" id="apply${k}" aria-label="${kind} 적용" data-icon="check" disabled>머신에 적용</button>
   </div>
   <div class="detailActions" id="localTools${k}" hidden>
    <button class="soft" id="change${k}" data-icon="edit">수정</button>
    <button class="soft" id="clone${k}" data-icon="copy">복제</button>
    <button class="soft remove" id="remove${k}" data-icon="trash">삭제</button>
    <button class="action" id="send${k}" data-icon="send">머신으로 보내기</button>
   </div>
   <p role="status" id="msg${k}"></p>
   <p class="sub" id="hint${k}"></p>
   <div id="stepsInfo${k}"></div>
  </article>
 </div>`
 $('find'+k).oninput=()=>{profileTab(b);refreshControls()}
 for(const local of [true,false])$((local?'mine':'machine')+k).onclick=()=>{
  view.local=local;$('find'+k).value=''
  text('msg'+k,'');text('saved','')
  render()
 }
 $('new'+k).onclick=()=>startRecipe(b)
 $('copy'+k).onclick=()=>startRecipe(b,b?project(b,preset,br?.ps[preset]):detail)
 $('change'+k).onclick=()=>startRecipe(b,null,currentRecipe(b))
 $('clone'+k).onclick=()=>startRecipe(b,currentRecipe(b).d)
 $('remove'+k).onclick=()=>removeRecipe(currentRecipe(b))
 $('send'+k).onclick=()=>openTransfer(currentRecipe(b))
}
profilePage(false);profilePage(true)
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)))

function profileTab(b){
 const k=family(b),view=shelves[k],local=view.local,web=recipeList(b),active=b?br?.cur:profiles?.cur
 const machine=b?(br?.ps||[]).map((p,i)=>({i,n:brewName(i)})):pList()
 const query=$('find'+k).value.trim().toLowerCase()
 const reuse=local&&view.rows?.web===web&&view.rows.query===query
 const items=reuse?view.rows.items:(local?web:machine).map(item=>{
  if(local)return {id:item.id,title:item.title,desc:summarize(b,item.d)}
  const i=item.i,v=project(b,i,b?br.ps[i]:item)
  const desc=[jobs[jobKey(b,i)]?'수정본':'',active===i?(connected?'적용 중':'마지막 선택'):'',
   ...(b?[v.n+'회',v.t+' °C',quantity(v)+' g']:[item.temp?'임시':item.b?'기본':'사용자',v.fl?'유량':'압력',v.tg?v.tg+' g':''])]
  return {id:i,title:b?item.n:v.n,desc:desc.filter(Boolean).join(' · ')}
 }).filter(item=>item.title.toLowerCase().includes(query))
 text('machine'+k,'머신 · '+machine.length)
 text('mine'+k,'내 보관함 · '+web.length)
 text('count'+k,items.length)
 for(const [id,selected] of [['mine',local],['machine',!local]]){
  const el=$(id+k)
  el.classList.toggle('active',selected);setAttr(el,'aria-pressed',String(selected))
 }
 text(b?'bcount':'ecount',local?'이 브라우저에 저장됩니다. 전송할 프로필을 선택하세요.':
  !connected?'마지막으로 동기화한 머신 설정입니다.':
  b?'머신에 저장할 수 있는 프리셋은 3개입니다.':'머신에 '+machine.length+'/26개 저장됨 · 기본 프로필 포함')
 if(local&&!query&&!items.some(r=>r.id===view.id))view.id=items[0]?.id
 const id=local?view.id:b?preset:selected
 const list=b?'presets':'profiles'
 if(!reuse||id!==view.rows.id){
  view.rows=local?{web,items,query,id}:null
  listView(list,items.map(item=>button(local?'recipe':b?'preset':'profile',item.id,item.title,item.desc,item.id===id)).join('')||
   (query?empty('검색 결과가 없습니다.','다른 이름으로 검색해 보세요.','search'):''),local?'local':'machine',id,query)
 }
 setHidden($('sheet'+k),!!query&&!items.length)
 const d=local?currentRecipe(b)?.d:b?project(b,preset,br?.ps[preset]):detail
 const visible=!query||items.some(item=>item.id===id)
 const good=visible&&d&&(b||local||d.i===selected)
 setHidden($('hint'+k),!good)
 setHidden($('stepsInfo'+k),!good)
 setHidden($('machineTools'+k),local||!good)
 setHidden($('localTools'+k),!local||!good)
 const target=b?'preset':'detail'
 if(!visible)return html(target,items.length?empty('목록에서 프로필을 선택하세요.','','search'):'')
 if(!good)return html(target,local?empty('보관함이 비어 있어요.','프로필을 추가하거나 머신에서 복사해 보세요.',b?'filter':'cup'):
  empty(connected?'프로필을 읽고 있어요.':'동기화한 프로필이 없어요.',connected?'':'머신에 연결하면 상세 정보를 가져옵니다.',b?'filter':'cup'))
 const title=local?currentRecipe(b).title:b?brewName(preset):d.n
 const label=local?'내 보관함':id===active?(connected?'머신 선택':'마지막 선택'):'미리보기'
 const width=$(target).clientWidth
 const cache=$(target)._recipe
 if(cache&&cache.d===d&&cache.width===width&&cache.label===label&&cache.title===title&&
    cache.html===$(target)._view&&(!b||local||id!==active||!connected))return
 const [summary,steps]=b?brewDetail(d,!local&&id===active&&connected):espressoDetail(d,width)
 const chart=$(target).querySelector('.pourWindow')
 const left=cache?.title===title?chart?.scrollLeft:0
 html(target,head(title,label)+summary)
 if(b){
  const view=$(target).querySelector('.pourWindow')
  if(view!==chart){
   if(left)view.scrollLeft=left
   const now=view.querySelector('[aria-current]')
   if(now)view.scrollLeft=now.offsetLeft-(view.clientWidth-now.clientWidth)/2
   view.onscroll=()=>pourRange(view)
  }
  if(view!==chart||cache?.width!==width)pourRange(view)
 }
 html('stepsInfo'+k,steps)
 $(target)._recipe={d,width,title,label,html:$(target)._view}
}
function espressoDetail(d,width){
 const pi=d.pi||[],kind=d.k??d.gf
 const [pts,duration,grid]=curve(d)
 const pre=pi[0]?fmt(pi[1]?pi[3]:pi[2],' '+unit(pi[1]))+' · '+(pi[0]===1?pi[4]+' s':pi[5]+' mL')+' · 대기 '+pi[6]+' s':'꺼짐'
 let start=0
 const steps=(d.s||[]).map(([v,t,r,c,hi,e],i)=>{
  const time=start+r
  start+=t
  return [pad(i+1),t?time+' s':'조건',v,c?(c===1?'':hi?'≥ ':'≤ ')+e+['',' g',' bar',' mL/s'][c]:'—']
 })
 return ['<p class="sub">'+(kind?'유량':'압력')+' 제어 · '+(d.s?.some(row=>!row[1])?'조건에 따라 종료':fmt(duration,' s'))+(d.tg?' · 목표 '+fmt(d.tg,' g'):'')+'</p>'+
  profileGraph(pts,width,duration,grid,kind),
  rows([['추출 목표',d.tg?fmt(d.tg,' g'):'꺼짐'],['프리인퓨전',pre],['최대 '+kindLabel(d),fmt(d.m??pList().find(p=>p.i===d.i)?.mx,' '+unit(kind))],...(d.sc!=null?[['저울',d.sc?'사용 · 최대 '+fmt(d.w,' g',0):'사용 안 함']]:[])])+
  (steps.length?'<h3>단계별 설정</h3><div class="scroll">'+table(['단계','도달 시각',unit(kind),'종료값'],steps)+'</div>':'<p class="sub">머신에서 제공한 목표 곡선입니다.</p>')]
}
// Prefer exact linear targets through the last hold. Older machine profiles
// continue using their own samples.
// A zero-duration condition has no known end time, so stop the preview there.
// A profile is a single planned target. Unlike a recording, long straight
// sections between sparse control points have no missing measurements.
function profileGraph(points,width,duration,grid,flow){
 const w=Math.max(220,Math.floor(width||300)),left=flow?40:35,right=w-25
 const {top,bottom,height}=graphFrame()
 const high=Math.ceil(Math.max(3,...points.map(p=>p[1]))/4)*4
 const span=Math.max(1,duration)
 const x=t=>left+t/span*(right-left),y=v=>bottom-Math.max(0,v)/high*(bottom-top)
 const color=flow?'#327895':'#a85833'
 const label=(a,b,t)=>`<text x="${a}" y="${b}" text-anchor="middle" fill="#746e63" font-size="11">${esc(t)}</text>`
 let svg=`<svg class="chart" height="${height}" viewBox="0 0 ${w} ${height}" preserveAspectRatio="none" role="img" aria-label="시간별 목표 ${flow?'유량':'압력'}">`
 svg+=valueScale({key:flow?'targetFlow':'targetPressure',unit:unit(flow),color,
  x:(left-7)/2,rail:left-7,range:[0,high],top,bottom})
 for(let j=0;j<=4;j++){
  const yy=y(j*high/4)
  svg+=`<path d="M${left} ${yy} H${right}" stroke="#e1ded3" stroke-dasharray="4 4"/>`
 }
 const tick=[.2,.5,1,2,5,10,15,20,30,60,90,120,180,300,600,900,1800].find(s=>s>=span/(w<320?4:6))||Math.ceil(span/5)
 for(let j=0;j*tick<=span;j++){
  const t=j*tick
  svg+=label(x(t),bottom+19,span>=120?clock(t):Number(t.toFixed(1))+'s')
 }
 for(const t of grid)if(t>0&&t<span)svg+=`<path d="M${x(t)} ${top} V${bottom}" stroke="#cbc5b8" stroke-dasharray="3 4"/>`
 const line=points.map(([t,v])=>x(t).toFixed(2)+' '+y(v).toFixed(2)).join('L')
 if(line)svg+=`<path d="M${line}" fill="none" stroke="${color}" stroke-width="2.1" stroke-linejoin="round"/>`
 return svg+`</svg><div class="legend"><span style="color:${color}">목표 · ${unit(flow)}</span></div>`
}
function curve(d){
 if(d.g&&(!d.linear||!d.s)&&!jobs['e'+d.i])return [d.g.map((v,i)=>[d.gt*i/d.g.length,v]),d.gt,d.gb||[]]
 const pts=[],grid=[]
 let t=0,prev=0
 const point=v=>pts.push([t,v])
 for(const [v,seconds,ramp] of d.s){
  if(t)grid.push(t)
  point(ramp?prev:v)
  if(!seconds)break
  if(ramp){t+=ramp;point(v);if(ramp<seconds)grid.push(t)}
  t+=seconds-ramp;point(v);prev=v
 }
 return [pts,t,grid]
}
// Each column has the same grams scale. Labels remain readable on phones,
// including 13-pour recipes, without squeezing the time values.
function pourChart(p,current){
 const peak=Math.max(...p.g,1)
 const bars=p.g.map((g,i)=>{
  const label=i?i+'차':'적심'
  return '<div class="pourColumn"'+(i===current?' aria-current="step"':'')+'>'+
   '<div class="pourPlot"><b>'+Number(g)+' g</b><i style="height:'+Math.round(100*g/peak)+'%"></i></div>'+
   '<strong>'+label+'</strong><time>'+clock(p.s[i])+'</time></div>'
 }).join('')
 return '<figure class="pourChart"><figcaption>주입량과 시작 시각'+
  (current>=0?'<span>'+(current?current+'차':'적심')+' 주입 중</span>':'')+
  '</figcaption><div class="pourWindow" tabindex="0" aria-label="주입 순서별 무게와 시작 시각"><div class="pourColumns">'+bars+'</div></div>'+
  '<div class="pourRange" hidden><button type="button" aria-label="이전 주입 보기">'+icon('next')+'</button><span></span>'+
  '<button type="button" aria-label="다음 주입 보기">'+icon('next')+'</button></div></figure>'
}
function pourRange(view){
 const controls=view.nextElementSibling
 setHidden(controls,view.scrollWidth<=view.clientWidth+1)
 if(controls.hidden)return
 const columns=view.firstElementChild.children,count=columns.length
 const step=columns[0].offsetWidth,x=view.scrollLeft,w=view.clientWidth
 const first=Math.max(0,Math.ceil((x-1)/step)),last=Math.min(count,Math.floor((x+w+1)/step))
 const [back,label,next]=controls.children
 const range=(first+1)+'–'+last+' / '+count+'회 주입'
 if(label.textContent!==range)label.textContent=range
 setDisabled(back,x<1)
 setDisabled(next,x+w>=view.scrollWidth-1)
 if(!back.onclick){
  const move=dir=>{
   const n=Math.max(1,Math.floor(view.clientWidth/step)-1)
   view.scrollBy({left:dir*n*step,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'auto':'smooth'})
  }
  back.onclick=()=>move(-1)
  next.onclick=()=>move(1)
 }
}
function brewDetail(p,active){
 const data=p.g.map((g,i)=>[i?i+'차':'적심',clock(p.s[i]),g,p.f[i]===10?'최대':p.f[i],p.ri[i]+' / '+p.ro[i]])
 return ['<p class="summary">'+quantity(p)+' g · '+p.t+' °C · '+p.n+'회 주입</p>'+
  pourChart(p,active&&br.st===1?br.i:-1),
  '<h3>주입 순서</h3>'+table(['순서','시작','g','mL/s','램프 ↑ / ↓ (s)'],data,active&&br.st===1?br.i:-1)+
  (active?rows([['상태',['설정','진행 중','완료','중단'][br.st]],['진행 시간',fmt(br.el,' s')],['주입량',fmt(br.got,' g')],['현재 저울',fmt(br.sw,' g')],['그룹헤드',fmt(br.tc,' °C')],...(br.st===1?[['주입별 남은 양',br.left.join(' / ')+' g']]:[]),...(br.end?[['종료 이유',br.end]]:[])]):'')]
}

function template(b){
 // Start with one endpoint at the end of the 30-second extraction.
 if(!b)return {k:0,m:9,sc:1,w:40,pi:[0,0,2,1.2,4,5,0],s:[[9,30,30,0,0,0]]}
 return {t:92,g:[40,100,80,80],s:[0,30,75,120],f:[4,4,4,4],ri:[0,0,0,0]}
}
function recipeData(b,d){
 if(b)return {n:d.g.length,t:d.t,g:d.g,s:d.s,f:d.f,ri:d.ri,ro:d.g.map((g,j)=>g/d.f[j]>4?2.5:0)}
 const tail=d.s.at(-1)
 return {k:d.k,m:d.m,mlo:1,mhi:d.k?8:12,w:d.w,sc:d.sc,pi:d.pi,s:d.s,...(d.linear?{linear:1}:{}),tg:d.sc&&tail[3]===1?tail[5]:0}
}
function suggestedName(name,b,avoidMachine=true){
 const existing=new Set(recipeList(b).map(r=>r.title))
 if(!b&&avoidMachine)for(const p of pList())existing.add(p.n)
 if(!existing.has(name))return name
 for(let n=2;;n++){
  const suffix=' '+n
  let start=[...name]
  while(start.length+suffix.length>(b?32:24)||(!b&&new TextEncoder().encode(start.join('')+suffix).length>32))start.pop()
  const title=start.join('').trimEnd()+suffix
  if(!existing.has(title))return title
 }
}
function startRecipe(b,copy,item){
 if(!dbAvailable()||sending)return
 const title=item?item.title:copy?suggestedName((copy===currentRecipe(b)?.d?currentRecipe(b).title:b?brewName(preset):copy.n)||'프로필',b):''
 showEditor({library:true,b,title,item,fresh:!item&&!copy,base:recipeData(b,item?.d||copy||template(b))})
}
// Compare the exact stored object before replacing or removing it in another
// tab. Never put a command, a selected machine slot or credentials in a recipe.
async function writeRecipe(item,value){
 if(!dbAvailable())throw Error('이 기기의 저장 권한을 확인하세요.')
 const id=item?.id||Array.from(crypto.getRandomValues(new Uint32Array(3)),n=>n.toString(16).padStart(8,'0')).join('')
 const key='recipe:'+id
 const entry=value&&{...value,id,owner,time:Date.now()}
 await transaction((s,t)=>{
  s.get('owner').onsuccess=e=>{if(e.target.result!==owner)t.abort()}
  s.get(key).onsuccess=e=>{
   if(!equal(e.target.result,item))return t.abort()
   if(entry)s.put(entry,key)
   else s.delete(key)
  }
 })
 if(entry)recipes.set(id,entry)
 else recipes.delete(id)
 channel?.postMessage(key)
 return entry
}
async function saveRecipe(data){
 if(sending)return
 const {b,item}=data,k=family(b)
 try{
  const title=$('nm').value.trim()
  if(!title)throw Error('프로필 이름을 입력하세요.')
  if(recipeList(b).some(v=>v.id!==item?.id&&v.title===title))throw Error('내 보관함에 같은 이름이 있습니다. 다른 이름을 입력하세요.')
  const {expected}=changes(data)
  const d=recipeData(b,expected)
  checkSize(transferRequest({b,d,title},{i:25,rev:'ffffffff'}))
  sending=true;refreshControls()
  const result=await writeRecipe(item,{b,title,d})
  Object.assign(shelves[k],{local:true,id:result.id})
  $('find'+k).value='';text('msg'+k,'')
  closeDialog($('editor'))
  if(data.record)showTab(b?'brew':'espresso')
  text('saved',title+' · 내 보관함에 저장했습니다.')
  render()
  $(b?'presets':'profiles').scrollTop=0
  $('saved').scrollIntoView({block:'nearest'})
 }catch(e){text('feedback',e.message)}
 finally{sending=false;refreshControls()}
}
async function removeRecipe(item){
 if(!item||sending||!confirmDialog('내 보관함에서 “'+item.title+'”을 삭제할까요? 머신에 저장한 프로필은 유지됩니다.'))return
 const k=family(item.b)
 try{
  sending=true;refreshControls()
  await writeRecipe(item,undefined)
  $('find'+k).value='';text('msg'+k,'')
  text('saved',item.title+' · 보관함에서 삭제했습니다.');render()
 }catch(e){text('msg'+k,e.message)}
 finally{sending=false;refreshControls()}
}
function checkSize(req){
 if(JSON.stringify({pl:9,...req}).length>4096)throw Error('머신으로 보내기에는 데이터가 너무 큽니다. 단계 수를 줄여 주세요.')
}
function transferRequest({b,d,title},{i,rev}){
 if(b){
  const bp=d.g.map((g,j)=>[g,d.s[j],d.f[j],d.ri[j]].join(',')).join(';')
  return {cmd:'bsend',v:i,rev,bt:d.t,bp}
 }
 return {cmd:rev?'psend':'padd',v:i,rev,nh:encodedName(title),pi:d.pi.join(','),
  k:d.k,m:d.m,sc:d.sc,w:d.w,linear:d.linear,s:d.s.map(r=>r.join(',')).join(';')}
}
function recipeMatches({b,d,title},value){
 return value&&(b||value.n===title)&&equal(d,recipeData(b,value))
}
function nextSlot(p){
 if(!p||p.full)return null
 for(let i=6;i<26;i++)if(!p.list.some(row=>row.i===i))return i
 return null
}

function openTransfer(item){
 if(!item||sending||transferLock())return
 const {b,title,d}=item
 const duplicate=!b&&profiles.list.find(p=>p.n===title)
 const free=b||duplicate?null:nextSlot(profiles)
 const options=b?br.ps.slice(0,3).map((p,i)=>[i,brewName(i)+' · '+summarize(true,p)]):
  profiles.list.filter(p=>!p.b&&(!duplicate||p.i===duplicate.i)).map(p=>[p.i,p.n+' 교체'])
 if(free!==null)options.unshift([free,'빈자리에 새 프로필 추가'])
 transfer={item,free}
 html('transferInfo','<h3>'+esc(title)+'</h3><p class="sub">'+summarize(b,d)+'</p>')
 const select=$('targetSlot')
 select.innerHTML='<option value="">저장할 '+(b?'프리셋':'위치')+' 선택</option>'+
  options.map(([i,name])=>'<option value="'+i+'" '+(jobs[jobKey(b,i)]?'disabled':'')+'>'+esc(name)+(jobs[jobKey(b,i)]?' · 수정본 대기':'')+'</option>').join('')
 if(free!==null)select.value=String(free)
 if(duplicate&&!duplicate.b&&!jobs[jobKey(false,duplicate.i)])select.value=String(duplicate.i)
 text('sendResult','')
 showDialog($('transfer'))
 resolveTarget()
 if(duplicate?.b)text('sendResult','기본 프로필과 같은 이름입니다. 보관함에서 이름을 바꿔 주세요.')
}
async function resolveTarget(){
 const operation=transfer
 if(!operation)return
 const {free,item}=operation,{b}=item,value=$('targetSlot').value,i=Number(value)
 operation.target=null;refreshControls()
 text('sendResult','')
 if(!value){
  html('replaceInfo',b?'머신에는 프리셋이 3개 있습니다. 교체할 위치를 선택하세요. 기존 주입 설정은 먼저 내 보관함에 백업합니다.':
   '머신에서 교체할 사용자 프로필을 선택하세요. 기존 프로필은 먼저 내 보관함에 백업합니다.')
  return
 }
 if(i===free){
  operation.target={i}
  html('replaceInfo','<b>기존 프로필은 그대로 유지됩니다.</b>머신의 빈자리에 추가하고 에스프레소 프로필로 선택합니다.')
  refreshControls()
  return
 }
 html('replaceInfo','머신의 설정을 확인하고 있습니다.')
 try{
  const base=b?br.ps[i]:details.get(i)||await get('/prof?i='+i)
  if(transfer!==operation||$('targetSlot').value!==value)return
  if(!base?.rev||!b&&(base.b||base.i!==i||!base.s))throw Error('교체 가능한 최신 프로필을 다시 불러와 주세요.')
  if(jobs[jobKey(b,i)])throw Error('이 위치에 동기화하지 않은 수정본이 있습니다.')
  const same=recipeMatches(item,base),label=b?brewName(i):base.n
  operation.target={i,base,rev:base.rev,label,same}
  html('replaceInfo','<b>'+esc(label)+' · '+summarize(b,base)+'</b>'+
   (same?'같은 설정이 저장되어 있어 선택만 확인합니다.':
    '이 설정을 내 보관함에 백업한 뒤 교체합니다.'+(b?' 머신에서 이름은 '+esc(label)+'로 유지됩니다.':'')))
 }catch(e){
  html('replaceInfo','')
  text('sendResult',e.message)
 }
 refreshControls()
}
$('targetSlot').onchange=resolveTarget
$('cancelSend').onclick=()=>closeDialog($('transfer'))
$('transfer').oncancel=e=>{if(sending)e.preventDefault()}
$('transfer').onclose=()=>{transfer=null}
async function backupTarget(item,target){
 const {b}=item,{base,label}=target
 const d=recipeData(b,base)
 if(recipeList(b).some(r=>equal(r.d,d)&&(b||r.title===label)))return
 const title=suggestedName(label+(b?' 백업':''),b,false)
 await writeRecipe(undefined,{b,title,d})
}
$('sendForm').onsubmit=e=>{
 e.preventDefault()
 const operation=transfer
 if(!operation?.target||transferLock())return
 const {item,target}=operation,{b,title}=item,{i,base,rev,label,same}=target
 command('sendResult',async()=>{
  if(!equal(recipes.get(item.id),item)||item.owner!==owner)throw Error('보관함이 바뀌었습니다. 다시 열어 주세요.')
  if(jobs[jobKey(b,i)])throw Error('이 위치의 미전송 수정본을 먼저 확인하세요.')
  if(base&&!same&&!confirmDialog('머신의 “'+label+'”을 백업하고 “'+title+'” 설정으로 교체한 뒤 선택할까요?'))return text('sendResult','전송을 취소했습니다.')
  const read=async()=>b?await get('/brew'):await get('/prof')
  const before=await read()
  const previous=base&&(b?before.ps[i]:await get('/prof?i='+i))
  if(base?!sameProfile(previous,base):(nextSlot(before)!==i||before.list.some(p=>p.n===title))){
   operation.target=null
   throw Error('머신의 설정이 바뀌었습니다. 닫고 다시 읽어 주세요.')
  }
  const req=transferRequest(item,target)
  checkSize(req)
  if(base&&!same)await backupTarget(item,target)
  const wait=transferLock()
  if(wait||document.hidden||!equal(recipes.get(item.id),item)||jobs[jobKey(b,i)])throw Error(wait||'전송을 중단했습니다. 설정을 다시 확인해 주세요.')
  // Do not repeat a write if the acknowledgement or the readback is lost.
  operation.target=null
  if(!same||before.cur!==i){
   const a=await post(same?{pl:12,cmd:b?'preset':'pick',v:i,rev}:req)
   if(a.v!==i||a.code!==(same?'selected':'ok'))throw Error('전송 결과가 다릅니다. 머신을 확인하세요.')
  }
  due.prof=due.brew=due.detail=0
  let after,received
  try{
   after=await read()
   received=b?after.ps[i]:await get('/prof?i='+i)
  }catch{throw Error('선택 확인에 실패했습니다. 다시 보내기 전에 머신을 확인하세요.')}
  if(b){
   br=after;preset=i
   await cacheItem('brew',{ps:br.ps,cur:br.cur,st:0,tn:br.tn})
  }else{
   profiles=after;selected=i
   await cacheItem('profiles',profiles);await saveDetail(received)
  }
  if(after.cur!==i||!recipeMatches(item,received))throw Error('저장값 또는 선택이 다릅니다. 머신의 프로필을 확인하세요.')
  const k=family(b)
  shelves[k].local=false;$('find'+k).value=''
  text('msg'+k,'')
  closeDialog($('transfer'))
  text('saved',title+' · '+(b?brewName(i)+'에 ':'')+'저장된 설정과 선택을 확인했습니다. '+(b?'머신에서 브루잉 모드를 열고':'머신에서')+' 추출을 시작하세요.')
  render()
  const list=$(b?'presets':'profiles'),entry=list.querySelector('.active')
  if(entry)list.scrollTop+=entry.getBoundingClientRect().top-list.getBoundingClientRect().top
  $('saved').scrollIntoView({block:'nearest'})
 })
}

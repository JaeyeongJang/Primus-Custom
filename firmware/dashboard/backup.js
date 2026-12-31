// A backup is a set of values, never a copy of the database or outbox.
// Profiles, including pending edits, become library entries on import.
const settingsLabels=['테마','시작 화면','홈 온도 표시','밝기','스마트 목표','목표 시간','목표 무게','짧은 스팀','자동 영점',
 '물흘리기','온수','세척 알림','자동 꺼짐','가열만 끄기','화면 끄기','예측 정지','펌프 반응','스팀 단계','패들 모드',
 '최대 압력','최대 유량','보일러 온도','추출 무게']
function validSettings(v){
 const lo=[0,0,1,10,0,15,20,5,0,1,0,10,0,0,0,0,0,1,0,1,10,70,0]
 const hi=[7,2,7,100,3,60,160,30,1,20,300,150,120,1,1,1,2,7,1,12,90,98,200]
 return Array.isArray(v)&&v.length===lo.length&&v.every((n,i)=>Number.isInteger(n)&&n>=lo[i]&&n<=hi[i])&&
  !(v[3]%5||v[10]%10)&&[10,25,50,75,100,150].includes(v[11])&&[0,10,20,30,60,120].includes(v[12])
}
function settingText(v,i){
 if(i===1)return 'ABC'[v]
 if(i===2)return ['보일러','그룹헤드','스팀'].filter((_,k)=>v&(1<<k)).join('·')
 if(i===4)return ['해제','시간','무게','시간 + 무게'][v]
 if([8,13,14,15].includes(i))return on(v)
 if(i===18)return v?'유량':'압력'
 if(i===12&&!v)return '해제'
 if(i===10&&!v)return '수동'
 if(i===22&&!v)return '꺼짐'
 const units=['','','','%','','초','g','초','','초','mL','L','분','','','','','단','','bar','mL/s','°C','g']
 return v/([6,22].includes(i)?2:[7,20].includes(i)?10:1)+units[i]
}
function backupIdle(){
 return dbAvailable()&&!run&&!sending&&!motionPending&&!guards.size&&!erasing&&!unsavedGraphs.size&&
  !machineActivity().active&&result?.outcome?.status!=='pending'
}
function ensureBackupIdle(){
 if(!backupIdle())throw Error('머신 동작과 기록 저장을 마친 뒤 다시 시도하세요.')
}
const backupStatus=msg=>text('backupStatus',msg)
async function exportBackup(){
 ensureBackupIdle()
 const records=[],shots=[],steam=[],library=[]
 let settings=null
 await transaction((s,t)=>{
  s.get('owner').onsuccess=e=>{if(e.target.result!==owner)t.abort()}
  s.openCursor().onsuccess=e=>{
   const c=e.target.result
   if(!c)return
   const k=c.key
   if(k.startsWith('ondo:')){c.continue();return}
   const r=c.value
   if(k==='settings_v1')settings=r
   if(k.startsWith('recipe:'))library.push({title:r.title,b:r.b,d:r.d})
   if(k.startsWith('record:'))records.push(r)
   if(k.startsWith('graph:shot:'))shots.push(r)
   if(k.startsWith('graph:steam:'))steam.push(r)
   c.continue()
  }
 },'readonly')
 const add=(b,d,title)=>{
  if(d&&d.s?.length)library.push({title,b,d:recipeData(b,d)})
 }
 const fixed=[]
 for(const p of profiles?.list||[]){
  const d=details.get(p.i)
  if(d?.b&&!d.s?.length){
   const pi=project(false,p.i,d).pi
   fixed.push({i:p.i,name:p.n,pi})
  }else add(false,d,p.n)
 }
 br?.ps?.slice(0,3).forEach((p,i)=>add(true,p,brewName(i)))
 for(const j of Object.values(jobs))add(j.b,{...j.base,...j.expected},j.title)
 return {format:'primus-local-1',device:owner,created:Date.now(),web:'__PL_VERSION__',
  fixed,settings,screen:screenMode.value,library,records,shots,steam}
}
function requireBackup(ok){
 if(!ok)throw Error('백업 형식이나 측정값이 올바르지 않습니다.')
}
function validateRecipe({title,b,d}){
 const vector=(v,n)=>Array.isArray(v)&&v.length===n&&v.every(x=>num(x)&&x>=0&&x<10000)
 requireBackup(typeof title==='string'&&title.trim()&&title.length<=128&&typeof b==='boolean'&&d&&Array.isArray(d.s)&&d.s.length)
 if(b)requireBackup(d.s.length<=13&&[d.g,d.s,d.f,d.ri].every(v=>vector(v,d.s.length))&&
  d.f.every(f=>f>0)&&Number.isInteger(d.t)&&d.t>=70&&d.t<=98)
 else requireBackup(d.s.length<=64&&d.s.every(v=>vector(v,6))&&vector(d.pi,7)&&[0,1].includes(d.k)&&
  [0,1].includes(d.sc)&&num(d.w)&&num(d.m)&&d.m>0&&d.m<=12&&(!d.linear||d.linear===1))
 return {title,b,d:recipeData(b,d)}
}
function validateRecord(r,type){
 requireBackup(r&&typeof r==='object'&&validGraph(r,type==='machine'?'shot':type)&&r.points.length>0&&r.points.length<=20000)
 const series=(rows,n)=>Array.isArray(rows)&&rows.length<=20000&&rows.every((p,i)=>Array.isArray(p)&&
  p.length>=n&&p.length<=20&&num(p[0])&&p[0]>=0&&p[0]<=1e7&&(!i||p[0]>=rows[i-1][0]))
 requireBackup(series(r.points,type==='steam'?7:type==='shot'?4:6)&&r.points.every(p=>p.slice(1,type==='steam'?5:6).every(x=>x==null||num(x))))
 if(type==='steam'){
  requireBackup(r.driveIds.every(Number.isInteger)&&num(r.time)&&Number.isInteger(r.lastIndex)&&steamPhases.includes(r.status))
  return
 }
 requireBackup(typeof r.name==='string'&&r.name.length<=160)
 if(type==='machine'){
  requireBackup(Number.isInteger(r.seq)&&r.seq>0&&Number.isInteger(r.slot)&&r.slot>=0&&r.slot<20&&
   r.n===r.points.length&&Array.isArray(r.flags)&&r.flags.length===r.n&&r.flags.every(Number.isInteger))
 }else requireBackup(num(r.time)&&['espresso','brew'].includes(r.mode)&&r.seq==null&&r.session==null)
 for(const k of ['temps','drive','diagnostics'])if(r[k]!=null)requireBackup(series(r[k],2))
 if(r.drive)requireBackup(r.drive.every(p=>driveModes.includes(p[1])))
 if(r.localGrams)requireBackup(Array.isArray(r.localGrams)&&r.localGrams.every(validGram))
 if(r.outcome)requireBackup(runoffStates.includes(r.outcome.status)&&(!r.outcome.runoff||series(r.outcome.runoff,2)))
 if(r.plan)validateRecipe({title:r.name,b:true,d:r.plan})
}
function checkBackup(data){
 requireBackup(data?.format==='primus-local-1'&&['library','records','shots','steam'].every(k=>Array.isArray(data[k])))
 if(data.device!==owner)throw Error('현재 연결한 머신의 백업을 선택하세요.')
 requireBackup(Array.isArray(data.fixed)&&data.fixed.length<=26&&data.fixed.every(r=>
  Number.isInteger(r.i)&&r.i>=0&&r.i<26&&typeof r.name==='string'&&Array.isArray(r.pi)&&
  r.pi.length===7&&r.pi.every(x=>num(x)&&x>=0&&x<=60)))
 requireBackup(data.settings==null||validSettings(data.settings))
 requireBackup(data.shots.length<=20&&data.library.length<=2000&&data.steam.length<=2000)
 data.library=data.library.map(validateRecipe)
 for(const [key,type] of [['records','machine'],['shots','shot'],['steam','steam']])
  data[key].forEach(r=>validateRecord(r,type))
 return data
}
function backupSummary(data){
 return '프로필 '+data.library.length+'개 · 머신 기록 '+data.records.length+'건 · 추출 '+data.shots.length+'건 · 스팀 '+data.steam.length+'건'+
  (data.settings?' · 머신 설정 포함':' · 머신 설정 없음')
}
$('backupDownload').onclick=async()=>{
 try{
  const data=checkBackup(await exportBackup())
  const incomplete=profiles?.list.some(p=>!details.has(p.i))||!br||connected&&(scan<20||cloud.some(r=>!r.points))
  if(incomplete&&!confirmDialog('동기화 중입니다. 이 기기에 저장된 데이터만 백업할까요?'))return
  saveJSON(data,'backup-'+Date.now())
  backupStatus(backupSummary(data))
 }catch(e){backupStatus(e.message)}
}
let restoredSettings=null
function showRestoredSettings(v){
 restoredSettings=v
 $('sendSettings').hidden=!v
 $('settingPreview').hidden=!v
 if(v)html('settingValues',rows(v.map((n,i)=>[settingsLabels[i],settingText(n,i)])))
}
// Atomic insert-only transaction. No imported string can select a storage
// key, permission, active preset, command, revision token or sync job.
async function importBackup(data){
 ensureBackupIdle()
 const next=[...recipes.values()],added=[],archives=[],heads={shot:[],steam:[]}
 const id=()=>Array.from(crypto.getRandomValues(new Uint32Array(3)),n=>n.toString(16).padStart(8,'0')).join('')
 for(const item of data.library){
  const {b,d}=item
  if(next.some(r=>r.b===b&&(r.title===item.title||r.title.startsWith(item.title+' '))&&equal(r.d,d)))continue
  let title=item.title,n=1
  while(next.some(r=>r.b===b&&r.title===title))title=item.title+' '+(++n)
  const recipe={title,b,d,owner,time:Date.now(),id:id()}
  next.push(recipe);added.push(recipe)
 }
 let skipped=0
 await transaction((s,t)=>{
  s.get('owner').onsuccess=e=>{if(e.target.result!==owner||!backupIdle())t.abort()}
  for(const item of added)s.add(item,'recipe:'+item.id)
  if(data.settings)s.put(data.settings,'restored-settings')
  else s.delete('restored-settings')
  s.put(data.fixed,'restored-pi')
  const seen=new Set()
  for(const r of data.records){
   const key='record:'+r.seq
   if(seen.has(key))continue
   seen.add(key)
   s.get(key).onsuccess=e=>{
    if(e.target.result){skipped++;return}
    s.add(r,key);archives.push(r)
   }
  }
  for(const type of ['shot','steam']){
   const key='recent:'+type
   s.get(key).onsuccess=e=>{
    const list=e.target.result||[]
    for(const r of type==='shot'?data.shots:data.steam){
     if(list.some(h=>type==='steam'?steamKey(h)===steamKey(r):shotId(r)?shotId(r)===shotId(h):r.time===h.time&&r.name===h.name)){
      skipped++;continue
     }
     if(type==='shot'&&list.length>=20){skipped++;continue}
     interruptGraph(r)
     const body='graph:'+type+':'+(type==='steam'?steamKey(r):shotId(r)||id())
     const h=graphHeader(r,type,body)
     list.push(h);heads[type].push([h,r]);s.add(r,body)
    }
    s.put(list.sort((a,b)=>b.time-a.time),key)
   }
  }
 })
 for(const item of added){recipes.set(item.id,item);channel?.postMessage('recipe:'+item.id)}
 for(const r of archives)if(!cloud.some(x=>x.seq===r.seq))cloud.push(r)
 cloud.sort((a,b)=>b.seq-a.seq)
 for(const type of ['shot','steam']){
  const list=type==='shot'?history:steamLog
  for(const [h,r] of heads[type]){graphHeads.set(r,h);list.push(r)}
  list.sort((a,b)=>b.time-a.time)
 }
 weightCache=new WeakMap()
 showFixedPI(data.fixed)
 showRestoredSettings(data.settings)
 if(['always','active','off'].includes(data.screen)){screenMode.value=data.screen;screenMode.onchange()}
 selectRecord();render()
 backupStatus('복원 완료 · 보관함 '+added.length+'개 · 기록 '+(archives.length+heads.shot.length+heads.steam.length)+'건 추가 · 중복 또는 보관 한도 '+skipped+'건 제외')
}
$('backupChoose').onclick=()=>$('backupInput').click()
$('backupInput').onchange=async e=>{
 const file=e.target.files[0]
 e.target.value=''
 if(!file)return
 try{
  ensureBackupIdle()
  if(file.size>64*1024*1024)throw Error('64 MB 이하의 백업 파일을 선택하세요.')
  const data=checkBackup(JSON.parse(await file.text(),(k,v)=>{
   requireBackup(!['__proto__','constructor','prototype','cmd','csrf','ticket','cookie','pin','owner','req'].includes(k)&&
    (typeof v!=='string'||v.length<=512&&!v.includes('<')))
   return v
  }))
  if(!confirmDialog(backupSummary(data)+'\n기존 항목은 유지하고 프로필은 내 보관함에 추가합니다. 브라우저 추출은 최대 20건까지 복원합니다. 머신 설정은 따로 적용할 수 있어요.'))return
  await importBackup(data)
 }catch(e){backupStatus(e.message)}
}
$('sendSettings').onclick=async()=>{
 try{
  ensureBackupIdle()
  const wait=selectionLock()
  if(wait)throw Error(wait)
  if(live.heat||live.steam)throw Error('보일러와 스팀 예열을 끈 뒤 적용하세요.')
  if(!info?.settings_rev||!validSettings(restoredSettings))throw Error('설정 복원을 지원하는 머신에 연결하세요.')
  const rev=info.settings_rev,v=restoredSettings
  const diff=v.flatMap((n,i)=>info.settings_v1[i]===n?[]:[settingsLabels[i]+'  '+settingText(info.settings_v1[i],i)+' → '+settingText(n,i)])
  if(!diff.length)return backupStatus('이미 같은 설정입니다.')
  if(!confirmDialog('다음 설정을 머신에 적용할까요?\n'+diff.join('\n')))return
  if(document.hidden||selectionLock()||!backupIdle())throw Error('연결과 머신 상태를 다시 확인하세요.')
  sending=true;refreshControls()
  const a=await post({pl:27,cmd:'settings',v,rev})
  due.info=0
  if(a.code!=='saved'||!equal((await get('/info')).settings_v1,v))throw Error('설정 확인 실패 · 머신 화면을 확인하세요.')
  backupStatus('머신에서 복원한 설정을 확인했습니다.')
 }catch(e){backupStatus(e.message)}
 finally{sending=false;refreshControls()}
}

// Built-in espresso curves are immutable. Review each restored pre-infusion
// in the regular profile editor, with its existing validation and conflict checks.
function showFixedPI(list){
 $('fixedPI').replaceChildren()
 for(const {i,name,pi} of list){
  const btn=document.createElement('button')
  btn.className='soft'
  btn.textContent=name+' · 프리인퓨전'
  btn.onclick=()=>{
   const d=details.get(i)
   if(!d?.b||d.n!==name||jobs[jobKey(false,i)]||!backupIdle())
    return backupStatus('기본 프로필 동기화와 대기 중인 수정을 먼저 확인하세요.')
   showEditor({b:false,i,base:d,title:name})
   pi.forEach((n,k)=>$('pi'+k).value=n)
   $('pi0').onchange();refreshControls()
  }
  $('fixedPI').append(btn)
 }
}

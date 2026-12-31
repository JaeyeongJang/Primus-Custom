// The browser draws in panel coordinates. Native gestures, state and
// persistence belong to the same controller in both views.
const face=(()=>{
 // The typed fields are defined by view_num and view_word in view.inc.
 const n=(k,i=0)=>m.c.number(k,i),w=(k,i=0)=>m.str(m.c.word(k,i))
 const rad=Math.PI/180,clamp=v=>Math.min(1,Math.max(0,v))
 const palettes=[
  ['모노','#141619','#ecf1f5'],['포레스트','#0b1c14','#b3f390'],
  ['와인','#24121c','#ff98b6'],['크림','#fff6e6','#9e4b23'],
  ['네이비','#0a1730','#8ebcff'],['라일락','#1b142b','#cba5ff'],
  ['캐러멜','#1b1410','#ffc283'],['올리브','#191e10','#d2ed7d']
 ]
 const symbols={
  search:'M17 17L22 22M2 10a8 8 0 1 0 16 0a8 8 0 1 0-16 0',
  home:'M2 11L12 2L22 11M5 9V21H10V15H14V21H19V9',
  play:'M6 4Q6 1 9 3L22 11Q24 12 22 13L9 21Q6 23 6 20Z',
  pause:'M8 5V19M16 5V19',repeat:'M20 10A8 8 0 1 0 19 16M20 4V10H14',
  stop:'M7 4H17Q20 4 20 7V17Q20 20 17 20H7Q4 20 4 17V7Q4 4 7 4',
  heat:'M9 14V5a3 3 0 0 1 6 0V14a5 5 0 1 1-6 0M12 10V18',
  steam:'M5 21C0 14 10 11 5 3M12 21C7 14 17 11 12 3M19 21C14 14 24 11 19 3',
  pressure:'M3 18A10 10 0 1 1 21 18H3ZM11 14L16 8M5 9l2 1M12 5v1',
  flow:'M2 7q5-4 10 0t10 0M2 13q5-4 10 0t10 0M2 19q5-4 10 0t10 0',
  weight:'M9 8a3 3 0 1 1 6 0M6 8H18L21 20H3Z',
  scale:'M2 6H22M6 10H18L21 19H3ZM10 14H14',
  hotWater:'M8 3c-2 2 2 3 0 5m4-5c-2 2 2 3 0 5m4-5c-2 2 2 3 0 5M5 11h14l-2 10H7zM6 15q3-2 6 0t6 0',
  cup:'M3 9H17V15Q17 21 10 21Q3 21 3 15ZM17 10H19A3 3 0 0 1 19 16H17M6 5V3M10 5V3M14 5V3',
  flush:'M3 6H21M6 3H18M6 10L5 13M18 10L19 13M4 17L3 20M20 17L21 20M12 11Q6 18 10 20Q12 22 14 20Q18 18 12 11Z',
  settings:'M3 7H12M18 7H21M3 17H6M12 17H21M12 7a3 3 0 1 0 6 0a3 3 0 1 0-6 0M6 17a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
  back:'M20 12H4M12 4L4 12L12 20',check:'M4 12L10 18L21 6',next:'M9 5L16 12L9 19',prev:'M15 5L8 12L15 19',
  shift:'M8 21V13H3L12 3L21 13H16V21Z',
  erase:'M9 4H21V20H9L2 12ZM11 9L17 15M11 15L17 9',
  more:'M5 9L12 16L19 9',plus:'M12 4V20M4 12H20',minus:'M4 12H20',
  edit:'M4 15L17 2L22 7L9 20L3 21ZM14 5L19 10',
  time:'M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0M12 6V12L16 14',
  lock:'M5 10H19V21H5ZM8 10V7a4 4 0 0 1 8 0V10M12 14V17',
  trash:'M3 6H21M6 6L7 21H17L18 6M10 3H14M10 10V17M14 10V17',
  power:'M12 2V12M7 5a9 9 0 1 0 10 0',drop:'M12 2Q-2 18 12 22Q26 18 12 2Z',
  wifi:'M2 8Q12-1 22 8M5 12Q12 6 19 12M9 16Q12 13 15 16M12 20h.1',
  theme:'M12 2a10 10 0 0 0 0 20C19 22 10 14 17 14Q22 14 22 10Q21 3 12 2M7 10h.5M11 6h.5M16 8h.5'
 }
 const icons=Object.fromEntries(Object.entries(symbols).map(([k,v])=>[k,new Path2D(v)]))
 let mode,bg,ink,sub,dim,card,edge,accent,hot,pressureColor,gold,light
 function icon(key,x,y,size=24,color=ink){
  ctx.save();ctx.translate(x-size/2,y-size/2);ctx.scale(size/24,size/24)
  ctx.strokeStyle=ctx.fillStyle=color;ctx.lineWidth=key==='hotWater'?1.7:1.9
  if(key==='play'||key==='stop')ctx.fill(icons[key]);else ctx.stroke(icons[key])
  ctx.restore()
 }
 // Measure and draw using the same embedded face. Canvas maxWidth can
 // horizontally condense Hangul, so fit the type size instead.
 function font(size,weight=700){
  ctx.font=weight+' '+size+'px NanumSquareNeo'
 }
 function text(str,x,y,size=18,color=ink,max=370,align='center',weight){
  if(str==null||str===''||max<=0)return
  const faceWeight=weight??(size>=23?800:color===sub&&size>=16?400:700)
  font(size,faceWeight)
  const width=ctx.measureText(str).width
  if(width>max){
   size=Math.floor(size*max/width*10)/10
   font(size,faceWeight)
  }
  ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillStyle=color
  ctx.fillText(String(str),x,y+size*.045)
 }
 function value(x,y,str,unit,col,size=43,max=140,numberColor=ink){
  const weight=size>=27?900:800
  const gap=unit?5:0
  let u=Math.max(12,Math.ceil(size*.43))
  font(u)
  let uw=unit?ctx.measureText(unit).width:0
  font(size,weight)
  let width=ctx.measureText(str).width
  if(width+gap+uw>max){
   const ratio=(max-gap)/(width+uw)
   u=Math.max(12,Math.floor(u*ratio))
   font(u);uw=unit?ctx.measureText(unit).width:0
   size=Math.floor(size*(max-gap-uw)/width*10)/10
   font(size,weight);width=ctx.measureText(str).width
  }
  const left=x-(width+gap+uw)/2
  text(str,left,y,size,numberColor,width+1,'left',weight)
  if(unit)text(unit,left+width+gap,y+size*.14,u,col,uw+1,'left',700)
 }
 function box(x,y,width,height,r,c,border){
  ctx.beginPath();ctx.roundRect(x-width/2,y-height/2,width,height,r);ctx.fillStyle=c;ctx.fill()
  if(border){ctx.strokeStyle=border;ctx.lineWidth=1.3;ctx.stroke()}
 }
 function dot(x,y,r,c){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=c;ctx.fill()}
 function line(x,y,u,v,c,width=1){
  ctx.strokeStyle=c;ctx.lineWidth=width;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke()
 }
 function arc(r,a,b,c,width){
  ctx.strokeStyle=c;ctx.lineWidth=width;ctx.beginPath();ctx.arc(240,240,r,a*rad,b*rad,b<a);ctx.stroke()
 }
 // Marks share the angular coordinate system used by the four rim controls.
 function gauge(from,to,count,major,level,color,actual){
  const angle=t=>from+(to-from)*t,p=clamp(level??0)
  arc(224,from,to,dim,1.5)
  if(p)arc(224,from,angle(p),color,2.5)
  for(let i=0;i<=count;i++){
   const a=angle(i/count)*rad,big=i%major===0
   const r=big?226:229
   const x=d=>240+d*Math.cos(a),y=d=>240+d*Math.sin(a)
   const tick=level!=null&&i/count<=p?color:big?(light?'#9d8269':'#8e7460'):dim
   line(x(r),y(r),x(231),y(231),tick,big?1.55:1)
  }
  if(level!=null)dot(240+224*Math.cos(angle(p)*rad),240+224*Math.sin(angle(p)*rad),3,color)
  if(actual!=null){
   arc(217,from,to,dim,2)
   if(actual>0)arc(217,from,angle(actual),color,2.5)
  }
 }
 // Off retains the saved setting without the live temperature arc.
 const mutedSetting=()=>light?'#826d60':'#b49e8e'
 function steamGauge(level){
  gauge(356,274,7,1,level/7,s[24]?hot:mutedSetting(),s[24]?n(8):null)
 }
 function cap(key,x,y,r=31,accent=null){
  const down=press&&!press.ignore&&Math.hypot(press.x-x,press.y-y)<r+4
  const c=accent||card
  box(x,y,2*r,2*r,r,c,down?ink:accent||edge)
  icon(key,x-(key==='play'?1:0),y,r*(accent ? .9 : .8),accent===dim?sub:accent?bg:ink)
  if(down)dot(x,y,r-2,ink+'24')
 }
 function navigation(){
  if(mode==='List'){
   if(n(20))return {}
   if(!['WaterSteam','Scale','Extraction','Schedule','Cleaning','System','WiFi','Update','ScaleReg'].includes(m.screen()))return null
   return {key:w(40),extra:w(41),dim:n(81)}
  }
  if(mode==='ScheduleEdit')return {key:'check',extra:n(86)<4?'plus':''}
  if(mode==='AutoOff'||mode==='Info')return {key:'check'}
  if(['Themes','Preinfusion','App'].includes(mode)||mode==='Number'&&n(102))return {}
  return null
 }
 function navKeys(nav=navigation()){
  cap('back',159,383);cap('home',240,395,38,accent)
  if(nav.key)cap(nav.key,321,383,31,nav.dim?dim:null)
  if(nav.extra)cap(nav.extra,117,mode==='ScheduleEdit'?103:72,19)
 }
 function back(){if(navigation())navKeys();else cap('back',240,400,35)}
 function keys(key='play',brew=false,flush=true,enabled=true,homeRow=false){
  if(homeRow)cap(s[2]===3?'stop':'hotWater',159,383,31,s[2]===3?hot:null)
  else cap('back',159,brew?405:383)
  cap(key,240,brew?417:395,38,enabled?key==='stop'?hot:accent:dim)
  if(flush)cap(s[2]===2?'stop':'flush',321,brew?405:383,31,s[2]===2?hot:null)
 }
 function header(label,subtitle){
  text(label,240,subtitle?57:65,26,ink,266,'center',800)
  if(subtitle)text(subtitle,240,90,16,sub,320)
 }
 const menuTabsWidth=280,profileTabs=['즐겨찾기','프로필','히스토리']
 function tabs(x,y,width,labels,sel,color=accent){
  box(x,y,width+6,46,23,card,edge)
  const d=width/labels.length
  labels.forEach((l,i)=>{
   const cx=x+d*(i-(labels.length-1)/2)
   if(sel===i)box(cx,y,d,40,20,color)
   text(l,cx,y,17,sel===i?bg:sub,d-12)
  })
 }
 const sensors=['보일러','그룹','스팀']
 function sensorStrip(y){
  const ids=[0,1,2].filter(i=>n(1)&(1<<i))
  const step=ids.length===3?101:109
  box(240,y,step*ids.length+9,37,19,card)
  ids.forEach((i,j)=>{
   const x=240+step*(j-(ids.length-1)/2)
   if(j)line(x-step/2,y-7,x-step/2,y+7,edge,1.5)
   text(sensors[i],x-21,y,14,sub,43)
   text(w(33,i)+'°',x+23,y,17,[accent,pressureColor,hot][i],46,'center',800)
  })
 }
 const pillWidth=276
 const holdGuide=420
 const directions=[
  [240,91,4,'히스토리','time'],[240,365,1,'브루잉','cup'],
  [99,222,6,'프리인퓨전','drop'],[381,222,5,'스마트 추출','pressure']
 ]
 let goals=3
 function restore(){goals=store.get('sim:goals')?.[0]??3}
 function direction(p){
  const dx=p.u-p.x,dy=p.v-p.y
  if(Math.hypot(dx,dy)<44)return -1
  return Math.abs(dx)>Math.abs(dy)?dx<0?2:3:dy<0?0:1
 }
 function showGuide(p){
  return p?.action==='guide'&&(p.swiping||(!p.scale&&performance.now()-p.start>=holdGuide))
 }
 function guide(p){
  const active=direction(p)
  directions.forEach(([x,y,cmd,label,key],i)=>{
   const selected=active===i,c=selected?accent:dim
   ctx.save();ctx.translate(240,222);ctx.rotate([0,180,-90,90][i]*rad)
   const end=i<2?94:60
   line(0,-38,0,-end,c,2.5)
   line(-5,-end+6,0,-end,c,2);line(5,-end+6,0,-end,c,2)
   ctx.restore()
   box(x,y,146,55,28,selected?accent:card,selected?accent:edge)
   icon(key,x-50,y,19,selected?bg:accent)
   text(label,x+12,y,17,selected?bg:ink,102)
   if(selected&&cmd===6)text(n(97)?'끄기':'켜기',x,y+(i===1?-41:41),15,accent)
  })
  cap('settings',240,222,29)
  text(active<0?'원하는 방향으로 미세요':'손을 떼면 선택돼요',240,417,15,sub,213)
 }
 function scaleIcon(x,y){
  const off=!!s[20],linked=connected&&!!s[30],color=off?sub:linked?accent:hot
  icon('scale',x,y,21,color)
  if(off){
   line(x-9,y-9,x+9,y+9,bg,5)
   line(x-9,y-9,x+9,y+9,hot,2.4)
  }else if(!linked){
   dot(x+8,y-7,6,hot);text('!',x+8,y-7,10,bg)
  }
 }
 function scaleBadge(x,y,small=false){
  const off=!!s[20],linked=connected&&!!s[30],width=small?100:116
  box(x,y,width,35,18,card,off?edge:null)
  scaleIcon(x-width/2+21,y)
  text(off?'꺼짐':linked?f(s[6])+' g':'미연결',x+13,y,small?15:17,off?sub:linked?ink:hot,width-42)
 }
 const etaText=t=>t<0?'--:--':[Math.floor(t/60),t%60].map(x=>String(x).padStart(2,'0')).join(':')
 function home(){
  if(showGuide(press)){guide(press);return}
  const temp=n(2),steam=n(3),limit=n(4),target=n(5)
  const weightGoal=target||n(125),weightOn=target>0&&s[19]>0&&!s[20]
  gauge(184,266,28,4,(temp-70)/28,s[23]?accent:mutedSetting(),s[23]?n(7):null)
  steamGauge(steam)
  gauge(90,180,s[16]?90:12,s[16]?10:1,limit/(s[16]?9:12),pressureColor)
  gauge(86,4,100,10,weightGoal>0?weightGoal/100:null,weightOn?gold:mutedSetting())
  const ok=n(6)
  font(15)
  const eta=n(131),status=w(0),max=eta?136:194,x=eta?220:247
  const statusWidth=Math.min(max,ctx.measureText(status).width)
  dot(x-13-statusWidth/2,65,3,ok?accent:hot)
  text(status,x,65,15,ok?accent:hot,max)
  if(eta)text(etaText(eta),x+statusWidth/2+31,65,14,sub)
  const name=n(9)?w(2):w(1),profile=!!n(19)
  // Reserve the chevron space only for profiles. Fit the font uniformly,
  // so longer messages never need canvas's horizontal text compression.
  const pad=profile?84:54
  let size=profile?22:18
  font(size,profile?800:700)
  const width=ctx.measureText(name).width
  if(width>pillWidth-pad)size=Math.floor(size*(pillWidth-pad)/width)
  box(240,111,pillWidth,44,22,card,edge)
  text(name,profile?230:240,111,size,profile?ink:gold,pillWidth-pad,'center',profile?800:700)
  if(profile)icon('more',240+pillWidth/2-30,111,18,accent)
  function block(x,y,ic,title,val,unit,c,on=true){
   const color=on?c:sub
   font(16)
   icon(ic,x-ctx.measureText(title).width/2-4,y,18,color)
   text(title,x+12,y,16,color,104)
   if(ic==='steam'&&n(134)>=0){
    value(323,y+32,val,unit,c,27,51)
    text(etaText(n(134)),388,y+32,22,s[14]?hot:sub)
   }else if(on&&ic==='steam'&&n(132)){
    value(337,y+32,val,unit,c,34,54)
    text(etaText(n(132)),389,199,14,sub)
   }else if(on)value(x,y+32,val,unit,c,34,132)
   else text('꺼짐',x,y+32,24,sub,132,'center',700)
  }
  block(116,162,'heat','목표 온도',temp,'°C',accent,s[23])
  block(364,162,'steam','스팀',steam,'단',hot,s[24])
  line(55,222,193,222,edge);line(287,222,425,222,edge)
  cap('settings',240,209,30)
  scaleBadge(240,278,true)
  block(116,249,s[16]?'flow':'pressure',s[16]?'패들 유량':'패들 압력',s[16]?f(limit):limit,s[16]?'mL/s':'bar',pressureColor)
  block(364,249,'weight','목표 무게',weightGoal,'g',gold,weightOn)
  sensorStrip(326)
  keys('play',false,true,ok,true)
 }
 // Keep the original target when a finger crosses into another control.
 function hit(x,y){
  const at=(u=x,v=y,hold=0)=>({x,y,u:x,v:y,mode,dx:u-x,dy:v-y,hold,start:performance.now()})
  const action=(name,hold=0)=>({...at(x,y,hold),action:name})
  const near=(u,v,r)=>Math.hypot(x-u,y-v)<r
  if(n(134)>=0&&(
     (mode==='Shot'&&Math.abs(x-326)<62&&Math.abs(y-123)<24)||
     (mode==='Brewing'&&preset<0&&Math.abs(x-366)<56&&Math.abs(y-123)<36)))
   return action('hideSteam')
  if(mode==='Number'&&[2,6].includes(n(14))&&
      (y<100||y>=306&&y<355||y>=151&&y<236&&Math.abs(x-240)<=104||n(14)===6&&y<150))
   return action('steamPage')
  // Both App keys now have native back and home targets at these positions.
  if(mode==='App'&&y>=354)return at()
  const nav=navigation()
  if(nav){
   if(near(240,395,40))return action('settingsHome')
   if(near(159,383,35)){
    return nav.key||nav.extra?at(159,383):at(240,400)
   }
   if(nav.key&&near(321,383,34))return at(240,395)
   if(nav.extra&&near(117,mode==='ScheduleEdit'?103:72,24))return at(321,383)
   if(y>=354)return {ignore:true}
  }
  if(mode==='Themes'){
   if(Math.abs(y-115)<=24&&Math.abs(x-240)<156){
    if(x>=292)return action('startupTab')
    startupTab=false
    return at(x<188?170:310,115)
   }
   if(startupTab){
    const i=Math.round((x-118)/122)
    if(i>=0&&i<3&&Math.abs(x-118-122*i)<=56&&Math.abs(y-225)<=72)return {...action('startupStyle'),i}
    return {ignore:true}
   }
   if(n(18)){
    const i=Math.round((y-212)/45)
    if(i>=0&&i<3&&Math.abs(x-240)<169&&Math.abs(y-212-45*i)<=20)return {...action('sensor'),i}
   }else{
    for(let i=0;i<palettes.length;i++){
     const [cx,cy]=swatch(i)
     if(Math.abs(x-cx)<=40&&Math.abs(y-cy)<=40)
      return at(157+166*(i%2),171+51*Math.floor(i/2))
    }
   }
   return {ignore:true}
  }
  if(mode==='Menu'){
   if(near(240,400,36))return at(240,400)
   const count=n(50)
   for(let i=0;i<count;i++){
    const r=menuRow(i,count)
    if(Math.abs(x-r.x)<=r.width/2&&Math.abs(y-r.y)<=r.height/2)
     return at(r.nativeX,r.nativeY)
   }
   return {ignore:true}
  }
  if(mode==='Temperature'){
   const i=Math.round((y-235)/45)
   if(i>=0&&i<3&&Math.abs(x-240)<169&&Math.abs(y-235-45*i)<=20)return at(240,235+i*45)
  }
  if(mode==='Number'){
   if(n(98)&&Math.abs(x-240)<97&&Math.abs(y-125)<24)return {...action('goalToggle'),bit:n(98)}
   if(near(105,202,34)||near(375,202,34))return action('increment')
   if(y>=237&&y<=302&&x>47&&x<433)return action('slider')
   if(y>=151&&y<363&&!(n(16)&&Math.abs(y-337)<16))return {ignore:true}
  }
  if(mode==='AutoOff'){
   if(near(135,105,24)||near(345,105,24))return action('timerStep')
   if(y>=128&&y<202)return x>=50&&x<=430?action('timer'):{ignore:true}
   if(n(83)&&Math.abs(y-331)<21&&Math.abs(x-240)<116)return action('preview')
   if(Math.abs(y-233)<23&&Math.abs(x-240)<157)return x<241?at(185,240):at(240,296)
   if(n(83)&&Math.abs(y-283)<22&&Math.abs(x-240)<152)return at(338,240)
   if(y<348)return {ignore:true}
  }
  if(mode==='ScheduleEdit'){
   if(y>70&&y<135&&x>155&&x<321)return action('scheduleTime')
   if(y>=241&&y<=289)return !(n(90)&2)&&x>=208&&x<=415?action('scheduleHeat'):{ignore:true}
  }
  if(mode==='Smart'){
   const cx=x<240?155:325
   if(Math.abs(x-cx)<=77&&Math.abs(y-143)<=50)return at(cx,130)
   if(y<300)return {ignore:true}
   if(near(240,395,42))return action('smartRun')
  }
  if(mode==='Brewing'||mode==='BrewStep'){
   const edit=mode==='BrewStep'
   if(preset>=0)return action('cards')
   if(!s[27]){
    if(!edit){
     if(Math.abs(x-240)<82&&Math.abs(y-60)<24)return action('presets')
     if(near(348,60,25))return at(366,169)
     if(x>305&&y<198)return {ignore:true}
    }
    const rim=x<212&&y<230&&!near(240,240,201)
    const temp=edit?y<148&&near(125,109,47):near(113,129,49)
    if(rim||temp)return {...action('pourTemp'),rim,initial:n(41)}
   }
   if(edit&&y<367){
    if(near(350,118,24)&&n(45))return at(350,127)
    if(near(403,118,24)&&n(43)<n(61))return at(403,127)
    if(Math.abs(y-189)<=38){
     if(x>=38&&x<80&&n(45))return at(60,189)
     if(x>400&&x<=442&&n(45)+1<n(43))return at(420,189)
     if(x>=80&&x<=400&&(x>=186||n(45)))return at()
    }
    if(Math.abs(x-157)<=79&&Math.abs(y-255)<=21&&n(129))return at(240,248)
    return {ignore:true}
   }
   if(!edit&&y>=pourY-pourHeight/2&&y<353){
    const {left,step,count,start}=pourLayout(),j=Math.floor((x-left)/step)
    const i=j+start
    return {...action('pours'),i,grams:!s[27]&&j>=0&&j<count?n(46,i):null}
   }
  }
  if(mode==='Profiles'){
   if(Math.abs(y-87)<=24&&Math.abs(x-240)<menuTabsWidth/2+5){
    const halfTab=menuTabsWidth/profileTabs.length/2
    return at(x<240-halfTab?148:x>=240+halfTab?330:240,70)
   }
   if(y>=112&&y<343&&n(37))return action('cards')
   if(y<343)return {ignore:true}
  }
  if(mode!=='Home')return at()
  if(near(159,383,35))return at(159,383)
  if(near(321,383,35))return at(321,383)
  if(near(240,395,41))return at(240,395)
  if(Math.abs(x-240)<=75&&y>=135&&y<305){
   const scale=Math.abs(x-240)<=53&&Math.abs(y-278)<=22
   return {...action('guide',holdGuide),scale,menu:near(240,209,43)}
  }
  if(y>=305&&y<346&&Math.abs(x-240)<(n(1)===7?159:115))return at(240,159)
  // Keep both rounded ends of the enlarged name inside the profile target.
  if(Math.hypot(Math.max(0,Math.abs(x-240)-pillWidth/2+22),y-111)<=24)return at(240,216,420)
  const homeHold=n(126)
  if(!near(240,240,194)&&Math.abs(x-240)>=9&&Math.abs(y-240)>=9){
   // Project a generous hit area onto the same LVGL arc as the classic tab.
   return {...at(x,y,homeHold),rim:true}
  }
  if(y>135&&y<222&&(x<194||x>286))return at(x<240?122:357,112,homeHold)
  if(y>=222&&y<306&&(x<194||x>286))return x<240?at(99,283,homeHold):at(377,280,homeHold)
  return {ignore:true}
 }
 function track(x,end,y,t,c,labels,positions){
  const thumb=x+(end-x)*clamp(t)
  line(x,y,end,y,dim,8);line(x,y,thumb,y,c,8)
  if(labels)labels.forEach((label,i)=>{
   const a=x+(end-x)*(positions?positions[i]:i/(labels.length-1))
   dot(a,y,2.3,a<thumb?bg:sub)
   const shift=!i&&positions&&(end-x)*positions[1]<24?-6:0
   text(label,a+shift,y+31,15,Math.abs(a-thumb)<1?c:sub,positions?58:Math.min(65,(end-x)/(labels.length-1)-1))
  })
  dot(thumb,y,17,bg);dot(thumb,y,14,c);dot(thumb,y,6,bg)
 }
 // Native and simulated value editors use the same grid, including
 // off-grid pour starts and the forbidden range below the first ramp.
 function rangeTrack(v,lo,hi,c,time){
  const zero=w(64),top=w(65),span=hi-lo
  const fraction=x=>span>0?clamp((x-lo)/span):0
  const label=x=>x===lo&&zero&&zero!=='수동'&&n(14)!==5?'끔':x===hi&&top?top:time?clock(x):+x.toFixed(2)
  const marks=Array.from({length:n(130,-1)},(_,i)=>n(130,i))
  track(72,408,266,fraction(v),c,marks.map(label),marks.map(fraction))
 }
 function number(){
  const k=n(14),bit=n(98),active=n(10),lo=n(11),hi=n(12)
  const v=k===5&&!active?n(125):active
  const muted=k===5?!active:k===1||k===2?!s[22+k]:false
  const c=bit===2?gold:[accent,accent,hot,pressureColor,pressureColor,gold,hot][k]
  header(bit?bit===1?'목표 시간':'목표 무게':k===3||k===4?'패들 설정':w(3))
  if(k===2||k===6){
   box(231,89,k===2?16:6,6,3,k===2?hot:dim)
   box(249,89,k===6?16:6,6,3,k===6?hot:dim)
  }
  if(k===6)text('웹에서 짧은 스팀을 누르면 적용됩니다',240,125,16,sub,318)
  else if(bit){
   const on=goals&bit
   box(240,125,190,44,22,card,on?c:edge)
   text(on?'사용 중':'사용 안 함',213,125,17,on?c:sub)
   toggle(295,125,on,c)
  }else if(k===1||k===2||k===5){
   const on=!muted
   box(240,125,180,44,22,on?c:card,on?c:edge)
   icon('power',184,125,20,on?bg:sub)
   text((k===1?'보일러':k===2?'스팀':'목표')+(on?' 끄기':' 켜기'),254,125,18,on?bg:ink)
  }else if(k===3||k===4)tabs(240,125,222,['압력','유량'],k-3,c)
  else if(w(71)){
   box(240,124,192,38,19,card,edge)
   text(w(66),240,124,17,accent,171)
  }else text(w(6)||w(66),240,124,18,sub,294)
  const str=k===5&&!active?String(v):w(4),time=!!n(114)
  if(time)value(240,202,clock(v),'',c,49,184)
  else if(muted)value(240,202,str,w(5),mutedSetting(),49,184,mutedSetting())
  else if(/^-?[0-9.]+$/.test(str))value(240,202,str,w(5),c,49,184)
  else text(str,240,202,32,c,178)
  cap('minus',105,202,29);cap('plus',375,202,29)
  if(n(104)){
   const labels=Array.from({length:n(104)},(_,j)=>w(52,j))
   track(72,408,266,(v-lo)/(hi-lo||1),c,labels)
  }else rangeTrack(v,lo,hi,muted?mutedSetting():c,time)
  if(k===2)text('스팀 온도  '+w(33,2)+'°C',240,334,18,sub)
  else if(k===1)text('보일러 '+w(33,0)+'°  ·  그룹 '+w(33,1)+'°',240,337,18,sub)
  else if(w(71))text(w(71),240,337,16,sub,305)
  else if(n(16))text('기본값 '+w(7),240,337,17,accent,146)
  else if(bit)text(goals&bit?'스마트 추출에 적용':'값만 저장하고 추출에 사용하지 않음',240,337,15,sub,290)
  back()
 }
 function toggle(x,y,on,color){
  box(x,y,46,26,13,on?color:dim)
  dot(x+(on?10:-10),y,10,on?bg:sub)
 }
 function temperature(){
  header('온도 상세')
  sensors.forEach((label,i)=>{
   const l=i===1?'그룹헤드':label
   const c=[accent,pressureColor,hot][i],x=118+122*i,y=235+45*i
   text(l,x,115,17,c)
   value(x,151,w(33,i),'°C',c,31,113)
   if(i)line(x-61,110,x-61,166,edge)
   settingRow(y)
   text(l,92,y,18,ink,140,'left');toggle(364,y,n(1)&(1<<i),c)
  })
  text('홈 화면에 표시',240,196,16,sub);back()
 }
 const swatch=i=>[111+86*(i%4),194+88*Math.floor(i/4)]
 function settingRow(y,height=40){box(240,y,338,height,14,card)}
 let startupTab=false
 const startupStyle=()=>{
  const index=store.get('pl-boot-ui')?.[0]
  return index<3?index:0
 }
 function startupCards(){
  const names=['A 시그니처','B 에스프레소','C 다이얼']
  names.forEach((label,i)=>{
   const x=118+122*i,on=i===startupStyle()
   box(x,225,112,144,19,on?accent+'27':card,on?accent:edge)
   dot(x,209,44,bg)
   if(i===0){
    ctx.save();ctx.translate(x-240,209-240);arc(39,-90,168,accent,2);ctx.restore()
    text('WPM',x,204,19);line(x-16,220,x+16,220,accent,2)
   }else if(i===1){
    icon('cup',x,207,48);line(x-13,212,x+2,212,accent,5)
   }else{
    for(let j=-10;j<=10;j++){
     const dx=Math.sin(j*.23),dy=-Math.cos(j*.23)
     line(x+31*dx,209+31*dy,x+36*dx,209+36*dy,j<5?accent:edge,2)
    }
    text('72%',x,211,18)
   }
   text(label,x,273,15,on?accent:ink,104)
  })
  text('다음 부팅부터 적용됩니다',240,326,17,sub)
 }
 function startup(progress){
  surface()
  const index=startupStyle(),pct=Math.floor(progress*100)
  arc(223,0,360,edge,index===0?3:1)
  if(index===0){
   const angle=360*progress-90
   arc(223,-90,angle,accent,3)
   dot(240+223*Math.cos(angle*rad),240+223*Math.sin(angle*rad),5,accent)
   text('WPM',240,220,88,ink,360,'center',900)
   text('P R I M U S',240,297,29,accent)
  }else if(index===1){
   for(let i=-1;i<=1;i++){
    const x=241+32*i,y=i?86:66,h=i?62:80
    ctx.beginPath();ctx.moveTo(x,y);ctx.bezierCurveTo(x-20,y+h*.4,x+20,y+h*.6,x,y+h)
    ctx.lineWidth=5;ctx.strokeStyle=i?accent+'a4':accent;ctx.stroke()
   }
   const cup=new Path2D('M142 173H326C326 245 300 270 260 291H208C168 270 142 245 142 173Z')
   ctx.lineWidth=6;ctx.strokeStyle=ink;ctx.stroke(cup)
   ctx.stroke(new Path2D('M323 184C381 160 383 240 307 245'))
   ctx.save()
   ctx.clip(new Path2D('M152 185H316C313 241 291 266 258 284H210C177 266 155 241 152 185Z'))
   ctx.fillStyle=accent+'8e';ctx.fillRect(150,285-pct,170,pct)
   ctx.fillStyle=accent;ctx.fillRect(150,285-pct,170,10)
   ctx.restore()
   ctx.lineWidth=5;ctx.stroke(new Path2D('M108 289Q234 321 360 289M195 308H273'))
   text('P R I M U S',240,365,26)
  }else{
   arc(184,134,406,edge,2)
   for(let j=0;j<=80;j++){
    const angle=(134+j*3.4)*rad,x=Math.cos(angle),y=Math.sin(angle),r=j%10?200:191
    line(240+r*x,240+r*y,240+210*x,240+210*y,pct&&j*100<=pct*80?accent:edge,j%10?2:4)
   }
   const a=(134+pct*2.72)*rad
   dot(240+184*Math.cos(a),240+184*Math.sin(a),6,hot)
   text('P R I M U S',240,142,21,accent)
   text(String(pct),218,231,75,ink,270,'center',900)
   font(75,900);text('%',241+ctx.measureText(String(pct)).width/2,245,29,accent)
   text('시스템 시작 중',240,304,19,sub)
   line(163,374,193,374,edge,2);line(287,374,317,374,edge,2)
   text('KD360X',240,374,17)
  }
 }
 function themes(){
  header('커스터마이즈')
  tabs(240,115,312,['테마 색상','화면 구성','시작 화면'],startupTab?2:n(18))
  if(startupTab){startupCards();back();return}
  if(!n(18))palettes.forEach(([title,base,c],i)=>{
   const [x,y]=swatch(i),active=i===n(0)
   box(x,y,80,80,17,active?accent+'18':card,active?accent:edge)
   dot(x,y-12,20,base);dot(x,y-12,14,c)
   if(active)icon('check',x,y-12,18,base)
   text(title,x,y+20,16,active?accent:ink,74)
  })
  else{
   text('홈에 표시할 온도',240,164,17,sub)
   sensors.forEach((label,i)=>{
    const y=212+i*45,c=[accent,pressureColor,hot][i]
    settingRow(y)
    text(label,92,y,18,ink,110,'left')
    text(w(33,i)+'°C',295,y,17,c)
    toggle(364,y,n(1)&(1<<i),c)
   })
  }
  back()
 }
 function option(x,y,width,label,on){
  box(x,y,width,39,17,on?accent:card)
  text(label,x,y,17,on?bg:ink,width-12)
 }
 const timerMinutes=[0,10,20,30,60,120]
 function autoOff(){
  text('자동 꺼짐',240,55,25)
  const t=timerMinutes[press?.action==='timer'?timerIndex(press):timerMinutes.indexOf(n(82))]
  if(t)value(240,108,t,'분',accent,35)
  else text('해제',240,108,26,sub)
  cap('minus',135,105,21);cap('plus',345,105,21)
  track(92,388,154,timerMinutes.indexOf(t)/5,accent,['해제',10,20,30,60,120])
  option(161,233,157,'가열만 끄기',n(83))
  option(319,233,145,'머신 끄기',!n(83))
  if(n(83)){
   box(240,283,300,41,18,card)
   text('화면 끄기',115,283,17,ink,134,'left');toggle(341,283,n(84),accent)
   box(240,331,226,37,18,card,edge)
   icon('time',157,331,18,accent)
   text(t?(n(84)?'화면 끄기 체험':'대기 시계 체험'):'시간을 먼저 선택',254,331,16,t?accent:sub)
  }
  navKeys()
 }
 function sleepClock(){
  const sec=n(100),a=(sec*6-90)*rad
  for(let i=0;i<60;i++){
   const t=(i*6-90)*rad,r=i%5?214:207
   const x=d=>240+Math.cos(t)*d,y=d=>240+Math.sin(t)*d
   line(x(r),y(r),x(220),y(220),i%5?dim:ink,2)
   if(!(i%10))text(String(i).padStart(2,'0'),x(191),y(191),16,sub)
  }
  if(sec)arc(226,-90,sec*6-90,accent,2)
  dot(240+226*Math.cos(a),240+226*Math.sin(a),3.5,accent)
  text('P R I M U S',240,95,15,accent,170,'center',900)
  text(w(47),240,146,21,sub)
  text(w(48),240,224,76,ink,284,'center',300)
  icon('heat',174,301,21,accent);text('그룹  '+w(50),253,301,19,accent)
  if(w(49))text(w(49),240,343,16,sub)
  text(n(101)?'수위 확인':'가열 꺼짐',240,381,16,n(101)?hot:sub)
 }
 // Read the service controller's own prompts and button states. LVGL still
 // receives the original touches, including the hold required to exit.
 function maintenance(){
  const kind=n(106),state=n(107),running=n(108),round=n(109)
  const mid=w(62),right=w(63),ended=[3,14,26,33].includes(state)
  const warn=[4,34].includes(state),c=warn?hot:accent
  header(w(57))
  if(running){
   const flush=kind===3,ratio=clamp(flush?s[4]/12:n(112)/300)
   arc(224,-90,270,dim,3)
   if(ratio)arc(224,-90,-90+ratio*360,flush?pressureColor:accent,4)
   text(w(58),240,127,20,n(111)?accent:sub,326)
   box(240,201,240,92,25,card,edge)
   value(240,200,w(60),w(61),accent,52,211)
   text(w(59),240,278,17,sub,340)
   if(flush){
    for(let i=0;i<10;i++)box(123+26*i,315,20,7,4,i<round?accent:i===round?ink:dim)
   }
  }else{
   const symbol=ended?'check':warn?'stop':['flush','steam','drop','repeat'][kind]
   dot(240,150,40,c+'1e')
   icon(symbol,240,150,41,c)
   text(w(58),240,224,21,warn?hot:ink,366)
   text(w(59),240,263,17,sub,350)
   if(kind===3&&(state===30||state===31)){
    box(240,309,260,37,18,hot+'16')
    text('물 전용 · 세정제 사용 금지',240,309,16,hot)
   }
  }
  if(!mid&&!right){back();return}
  cap('back',159,383)
  if(mid)cap(mid,240,395,38,n(110)?dim:mid==='stop'?hot:accent)
  if(right)cap(right,321,383)
 }
 function info(){
  header('정보')
  const rows=w(51).split('\n').filter(Boolean)
  const gap=Math.min(31,161/Math.max(1,rows.length-1))
  rows.forEach((l,i)=>text(l,240,107+i*gap,i?16:19,i?sub:accent,315))
  option(165,306,180,n(103)?'진단 로그 켜짐':'진단 로그 꺼짐',n(103))
  option(335,306,140,'라이선스',false)
  navKeys()
 }
 function schedule(){
  const flags=n(90),heat=!(flags&2)
  text('예약 '+(n(85)+1)+' / '+n(86),240,49,21,accent)
  text(clock(n(87)*60+n(88)),240,101,45,ink,161,'center',900)
  icon('trash',361,103,23,hot)
  Array.from('월화수목금토일').forEach((l,i)=>option(99+i*47,160,40,l,n(89)&1<<i))
  option(165,214,142,'가열 켜기',heat);option(315,214,142,'가열 끄기',!heat)
  text('보일러',112,265,17)
  if(heat){
   const t=press?.action==='scheduleHeat'?heatIndex(press):n(91)
   text(t+'°C',181,265,17,gold)
   track(226,389,265,(t-70)/28,gold)
  }else text('꺼짐',365,265,18,sub)
  text('스팀',108,313,18);toggle(170,313,heat&&(flags&1),hot)
  text('예약',298,313,18);toggle(374,313,flags&4,accent)
  navKeys()
 }
 function web(){
  const on=n(63)
  header('웹 연결',w(42))
  tabs(240,144,232,['켜기','끄기'],on?0:1)
  if(on){
   text('가상 머신  ·  '+w(43),240,190,17,sub,340)
   text('PIN   '+w(44),240,226,24,accent)
   ;['인증서','웹 QR','새 PIN'].forEach((l,i)=>option(132+108*i,268,103,l,false))
   option(166,315,140,'원격 조작',n(64))
   option(314,315,140,'허용된 기기',false)
  }else{
   icon('wifi',240,237,47,sub)
   text('가상 머신 · 외부 연결 없음',240,n(135)?280:305,17,sub)
   if(n(135))option(314,315,140,'허용된 기기',false)
  }
  cap('back',159,383);cap('home',240,395,38,accent)
 }
 function pairing(){
  if(n(138)){
   text(w(45),240,49,21,ink,260,'center',800)
   text(w(72),240,85,17,sub,310)
   if(!n(140)){
    text('등록된 기기가 없습니다.',240,175,19,ink)
    text('가상 기기에서 조작을 요청하세요.',240,208,17,sub,320)
   }
   ctx.save();ctx.beginPath();ctx.rect(87,108,306,234);ctx.clip()
   for(let i=0;n(140,i);i++){
    const y=130+47*i-n(139),pending=n(140,i)===1
    box(239,y,294,41,12,pending?accent:card)
    text(w(73,i),108,y,18,pending?bg:ink,190,'left',700)
    text(pending?'허용':'삭제',370,y,17,pending?bg:hot,65,'right',700)
   }
   ctx.restore();back();return
  }
  header(n(96)?'인증서':'웹 QR',w(45))
  icon('wifi',240,189,55,accent)
  text('시뮬레이션 전용',240,256,24)
  text('연결 코드는 실제 머신에서 확인하세요',240,300,17,sub,340)
  back()
 }
 function list(){
  const root=n(20),top=n(21),h=n(26),step=n(22),first=n(23),limit=n(25)
  if(m.screen()==='ScaleReg'&&!n(105)){
   header(w(8))
   const virtual=w(53)==='등록된 저울 없음'&&w(55).endsWith(' g')
   text(virtual?'가상 저울':w(53),240,132,20,ink,317)
   text(w(54),240,164,16,sub,295)
   scaleIcon(240,204)
   text(w(55),240,247,23,accent,345)
   text(virtual?'가상 저울 연결됨 · 무게 수신 중':w(56),240,289,16,sub,318)
   navKeys();return
  }
  if(root)header('설정')
  else header(w(8),w(9))
  ctx.save();ctx.beginPath();ctx.rect(0,top,480,h);ctx.clip()
  for(let i=0;i<n(27);i++){
   const y=first+(i+.5)*step
   if(y<top-step/2||y>top+h+step/2)continue
   const custom=root&&i===6,l=custom?'커스터마이즈':w(10,i),v=custom?palettes[n(0)][0]:w(11,i)
   if(!l&&!v)continue
   const more=root||n(29,i),muted=n(28,i)
   settingRow(y,step-5)
   const isScale=root?i===2:l==='저울 사용'
   if(isScale)scaleIcon(94,y)
   else if(root)icon(['drop','cup','scale','pressure','time','flush','theme','settings','wifi'][i],94,y,21,accent)
   const left=root||isScale?116:92,right=more?367:387
   font(17,muted||root?400:700)
   const width=Math.min(ctx.measureText(v).width,root?120:152)
   text(l,left,y,18,muted?sub:ink,right-left-width-10,'left')
   if((v==='켬'||v==='끔')&&!muted)toggle(right-23,y,v==='켬',accent)
   else text(v,right,y,17,muted||root?sub:accent,width+2,'right')
   if(more)icon('next',386,y,16,sub)
  }
  ctx.restore()
  if(limit){
   const length=h*h/(h+limit),start=top+(h-length)*n(24)/limit
   line(421,top,421,top+h,dim,3);line(421,start,421,start+length,accent,3)
  }
  if(w(12))text(w(12),240,345,14,sub,280)
  if(navigation()){navKeys();return}
  const mid=w(40),right=w(41)
  if(!mid&&!right)back()
  else{
   cap('back',159,383)
   if(mid)cap(mid,240,395,38,n(81)?dim:accent)
   if(right)cap(right,321,383)
  }
 }
 function pi(){
  header('프리인퓨전',n(58)?'프로필 편집':m.profile())
  ;['종료 기준','적심 방식','적심 세기','적심 종료','대기 시간'].forEach((l,i)=>{
   const y=133+i*45
   settingRow(y)
   text(l,92,y,18,ink,148,'left')
   text(i===0?['끄기','시간','누적량'][n(53)]:i===1?(n(54)?'유량':'압력'):w(30,i),387,y,18,i>1&&!n(53)?sub:accent,140,'right')
  })
  back()
 }
 // Map the more spacious rows to the classic LVGL action centres.
 function menuRow(i,count){
  const cols=count>6?2:1,rows=Math.ceil(count/cols),row=Math.floor(i/cols)
  const step=rows===6?42:49
  return {x:cols===1?240:161+158*(i%2),y:223+(row-(rows-1)/2)*step,
   width:cols===1?306:150,height:step-8,
   nativeX:cols===1?240:170+140*(i%2),nativeY:245-19*rows+38*row}
 }
 function menu(){
  header(w(26))
  const count=n(50)
  for(let i=0;i<count;i++){
   const {x,y,width,height}=menuRow(i,count)
   box(x,y,width,height,14,card)
   text(w(27,i),x,y,18,/삭제|초기화/.test(w(27,i))?hot:ink,width-32)
  }
  back()
 }
 const encoder=new TextEncoder()
 function keyboard(){
  const ascii=n(122),layout=n(119),length=n(120),limit=n(123)
  let entry=ascii?'•'.repeat(length):w(68)
  const used=limit?encoder.encode(entry.trim()).length:0
  const warn=n(121)||used>limit
  const title=n(121)?w(67):warn?'이름이 길어요':limit?w(70):w(67)
  const counter=used>limit?used+' / '+limit+' B':length+' / '+n(124)
  text(title,240,56,warn?20:25,warn?hot:ink,258,'center',800)
  box(240,108,314,54,18,card,warn?hot:edge)
  line(317,98,317,118,edge,1.5)
  text(counter,355,108,14,warn?hot:sub,65,'center',700)
  // Keep the caret and newest syllable visible for a long name.
  font(20)
  while(entry&&ctx.measureText(entry).width>201)entry=Array.from(entry).slice(1).join('')
  const right=100+ctx.measureText(entry).width
  text(entry,100,108,20,ink,203,'left')
  line(right+3,97,right+3,119,warn?hot:accent,2)
  const language=layout===2||layout===3?'한':'EN'
  const actions=['',language,layout>=4?(ascii?'abc':'한'):'123','공백']
  for(let k=0;k<=33;k++){
   const width=n(117,k)
   if(width<0)continue
   const x=n(115,k)+width/2,y=n(116,k)+21
   const selected=n(118)===k||k===30&&layout%2===1
   const control=k>=30,col=selected?bg:control?accent:ink
   const keyFill=control?accent+'20':light?'#efe1cf':'#fff1dc1a'
   box(x,y,width,40,control?18:11,selected?accent:keyFill)
   if(k===30)icon('shift',x,y,20,col)
   else text(control?actions[k-30]:w(69,k),x,y,control?16:20,col,width-7,'center',control?800:700)
  }
  cap('back',159,383);cap('check',240,395,38,length&&used<=limit?accent:dim);cap('erase',321,383)
 }
 function question(){
  header(w(28))
  const lines=w(29).split('\n'),rows=[]
  font(Math.min(20,174/lines.length))
  for(const line of lines){
   let row=''
   for(const word of line.split(' ')){
    const next=row?row+' '+word:word
    if(row&&ctx.measureText(next).width>336){rows.push(row);row=word}
    else row=next
   }
   rows.push(row)
  }
  const dy=Math.min(31,216/rows.length)
  rows.forEach((l,i)=>text(l,240,224+dy*(i-(rows.length-1)/2),Math.min(20,dy*.8),ink,336))
  if(n(51))cap('back',159,383)
  cap(n(52)?'trash':'check',240,395,38,n(52)?hot:accent)
 }
 function graph(top,bottom,live=false){
  const addr=m.c.trace(0),a=new Float32Array(m.c.memory.buffer,addr),count=a[0]
  const span=Math.max(live?20:1,a[1],count?a[4+5*(count-1)]:0)
  const left=73,right=407
  for(let i=0;i<=4;i++){
   const y=bottom-i*(bottom-top)/4
   line(left,y,right,y,edge)
   text(i*3,left-10,y,13,sub,24,'right')
   text(+(span*i/4).toFixed(1)+'s',left+(right-left)*i/4,bottom+15,13,sub,57)
  }
  for(let k=1;k<=4;k++){
   const col=k%2?pressureColor:accent
   const x=i=>left+a[4+5*i]*(right-left)/span
   const y=v=>bottom-clamp(v/12)*(bottom-top)
   ctx.save();ctx.strokeStyle=col;ctx.lineWidth=k>2?1.5:3
   if(k>2){ctx.setLineDash([4,6]);ctx.globalAlpha=.7}
   let last=null
   ctx.beginPath()
   for(let i=0;i<count;i++){
    const v=a[4+5*i+k]
    if(v<0){last=null;continue}
    if(last==null)ctx.moveTo(x(i),y(v));else ctx.lineTo(x(i),y(v))
    last=v
   }
   ctx.stroke()
   if(last!=null&&k<=2)dot(x(count-1),y(last),4,col)
   ctx.restore()
  }
 }
 // The centre card uses the selected profile. Previewing a neighbour only
 // reads its curve. Selection is committed once, when the finger lifts.
 let preset=-1,slide=null
 const spacing=276
 function reset(){startupTab=false;preset=-1;slide=null}
 function carousel(){
  return preset>=0?{count:3,index:preset}:{count:n(37),index:n(36)}
 }
 function moveCards(step,offset){
  const {count,index}=carousel()
  if(count<2)return
  const nextIndex=(index+step+count)%count
  if(preset>=0)preset=nextIndex
  else if(step)m.c.selectCard(nextIndex)
  slide={start:performance.now(),offset:offset+spacing*step}
 }
 const timerIndex=p=>Math.round(5*clamp((p.u-92)/296))
 const heatIndex=p=>70+Math.round(28*clamp((p.u-226)/163))
 function move(p){
  if(p.mode!==mode)return
  if(p.action==='guide'&&Math.hypot(p.u-p.x,p.v-p.y)>=14)p.swiping=true
  if(p.action==='slider')m.c.adjust(0,Math.round(336*clamp((p.u-72)/336)))
  if(p.action==='pours'&&p.grams!=null&&p.moved&&!p.axis)
   p.axis=Math.abs(p.v-p.y)>Math.abs(p.u-p.x)?'grams':'scroll'
 }
 function release(p){
  if(p.mode!==m.str(m.c.view())||p.mode!==mode)return
  const dx=p.u-p.x,dy=p.v-p.y
  if(p.action==='steamPage'){
   if(Math.abs(dx)>48&&Math.abs(dx)>Math.abs(dy)*1.5)m.c.steamPage()
   return
  }
  if(p.action==='hideSteam'){if(!p.moved)m.c.hideSteam();return}
  if(p.action==='settingsHome'){if(!p.moved)m.c.settingsHome();return}
  if(p.action==='timerStep'){
   if(!p.moved)m.c.adjust(2,timerMinutes.indexOf(n(82))+(p.x<240?-1:1))
   return
  }
  if(p.action==='timer'){m.c.adjust(2,timerIndex(p));return}
  if(p.action==='scheduleHeat'){m.c.adjust(3,heatIndex(p));return}
  if(p.action==='scheduleTime'){if(!p.moved)m.c.scheduleField(+(p.x>=240));return}
  if(p.action==='preview'){
   if(!p.moved&&!m.c.previewIdle())say(n(82)?'패들과 스팀을 닫고 대기 중에 시도하세요.':'자동 꺼짐 시간을 먼저 선택하세요.')
   return
  }
  if(p.action==='increment'){if(!p.moved)m.c.adjust(1,p.x<240?-1:1);return}
  if(p.action==='startupTab'){if(!p.moved)startupTab=true;return}
  if(p.action==='startupStyle'){
   if(!p.moved)store.set('pl-boot-ui',Uint8Array.of(p.i))
   return
  }
  if(p.action==='sensor'){if(!p.moved)m.c.layoutSensor(p.i);return}
  if(p.action==='goalToggle'){
   if(!p.moved){
    goals^=p.bit
    store.set('sim:goals',Uint8Array.of(goals))
   }
   return
  }
  if(p.action==='smartRun'){if(!p.moved)m.c.smartRun(goals);return}
  if(p.action==='pourTemp'){
   m.c.pourAction(1,p.moved?previewTemp(p):-1);return
  }
  if(p.action==='pours'){pourRelease(p);return}
  if(p.action==='guide'){
   const selected=direction(p)
   if(!showGuide(p)){
    if(p.scale)m.c.homeScale(+(performance.now()-p.start>=holdGuide))
    else if(p.menu&&!p.moved)m.c.shortcut(3)
    return
   }
   const cmd=directions[selected]?.[2]
   if(cmd&&(s[14]||!m.c.shortcut(cmd)))say('패들을 닫고 가상 머신이 준비되면 다시 시도하세요.')
   return
  }
  if(p.action==='presets'){
   if(!p.moved&&!s[27])preset=n(40)<3?n(40):0
   return
  }
  if(p.action!=='cards'||(mode==='Brewing'&&(s[27]||preset<0)))return
  if(p.y>=112&&p.y<343&&Math.abs(dx)>Math.abs(dy)){
   if(Math.abs(dx)>40){moveCards(-Math.sign(dx),dragDistance(dx));return}
   if(p.moved){moveCards(0,dragDistance(dx));return}
  }
  if(preset<0&&dy< -60&&-dy>2*Math.abs(dx)){m.c.selectCard(-1);return}
  if(p.moved)return
  if(preset>=0&&p.y>=360){
   if(Math.hypot(p.x-159,p.y-405)<36)reset()
   else if(Math.hypot(p.x-240,p.y-417)<43){m.c.selectCard(preset);reset()}
  }else if(p.y>=112&&p.y<=317){
   if(p.x<105||p.x>375){moveCards(p.x<105?-1:1,0);return}
   if(preset>=0){m.c.selectCard(preset);reset()}
   else if(p.y<=172){m.c.tap(240,125,1);m.c.tap(240,125,0)}
  }
 }
 const dragDistance=dx=>Math.min(spacing,Math.max(-spacing,dx))
 function cardOffset(){
  if(press?.action==='cards'&&press.y>=112&&press.y<343){
   slide=null
   return dragDistance(press.u-press.x)
  }
  if(!slide)return 0
  const t=clamp((performance.now()-slide.start)/220)
  const shift=slide.offset*(1-t)**3
  if(t===1)slide=null
  return shift
 }
 function spark(values,color){
  const peak=Math.max(1,...values.map(p=>p[1]))
  const x=t=>-102+204*clamp(t),y=v=>32-65*v/peak
  line(-102,32,102,32,edge)
  if(!values.length)return
  const path=new Path2D()
  for(const [t,v] of values)path.lineTo(x(t),y(v))
  ctx.strokeStyle=color;ctx.lineWidth=3.4;ctx.stroke(path)
 }
 function cardData(index){
  const values=[]
  if(preset>=0){
   const ptr=m.c.pourCard(index),a=new Float32Array(m.c.memory.buffer,ptr)
   const count=a[2],duration=Math.max(1,a[3])
   for(let j=0;j<count;j++){
    const k=4+j*5,start=a[k],flow=a[k+2],rise=a[k+3],fall=a[k+4]
    const end=Math.min(start+a[k+1],j+1<count?a[k+5]:duration)
    const low=Math.min(flow,1.5),peak=Math.min(start+rise,end)
    values.push([start/duration,0],[start/duration,rise?low:flow],[peak/duration,flow],
     [Math.max(peak,end-fall)/duration,flow],[end/duration,fall?low:flow],[end/duration,0])
   }
   return {label:'프리셋 '+(index+1),meta:a[0]+'°C  ·  '+count+'회 주입',
    summary:Math.round(a[1])+' g  ·  '+clock(Math.round(duration)),values,color:accent}
  }
  const ptr=m.c.trace(index),a=new Float32Array(m.c.memory.buffer,ptr)
  const count=a[0],duration=count?Math.max(.01,a[4+5*(count-1)]):1
  const history=n(30)===2
  let flow=false,max=0
  for(let i=0;i<count;i++){
   const k=4+i*5,v=history?a[k+1]:Math.max(a[k+1],a[k+2])
   if(!history&&a[k+2]>=0)flow=true
   max=Math.max(max,v)
   values.push([a[k]/duration,Math.max(0,v)])
  }
  const current=index===n(36)
  const label=(current&&n(35)?'★ ':'')+w(46,index)
  const meta=history?'추출 기록  ·  압력':current?w(14).split(' · ')[0]:flow?'유량 제어':'압력 제어'
  const summary=history?f(a[1])+'초  ·  '+f(a[3])+' g':current?w(15).replace('최대 ','').replace('목표 꺼짐','무게 해제'):f(a[1])+'초  ·  '+f(max)+(flow?' mL/s':' bar')
  return {label,meta,summary,values,color:flow?accent:pressureColor}
 }
 function drawCards(){
  const {count,index}=carousel(),offset=count>1?cardOffset():0
  // Neighbor cards extend across the inset ring to the physical screen edge.
  for(let j=count>1?-2:0;j<=(count>1?2:0);j++){
   const d=spacing*j+offset
   if(Math.abs(d)>375)continue
   const i=(index+j+count*2)%count
   const {label,meta,summary,values,color}=cardData(i)
   const focus=1-clamp(Math.abs(d)/spacing)
   ctx.save()
   ctx.translate(240+d,216+9*(1-focus));ctx.scale(.9+.1*focus,.9+.1*focus)
   ctx.globalAlpha=.52+.48*focus
   box(0,0,254,192,28,light?'#fffdf8':card,focus>.6?accent+'86':edge)
   // Only show the curve on a cropped card at the edge of the dial.
   ctx.save();ctx.globalAlpha*=clamp((focus-.55)/.4)
   text(label,preset>=0?0:-6,-68,20,ink,196,'center',800)
   if(preset>=0&&i===n(40))icon('check',94,-68,21,accent)
   if(preset<0)for(let y=-74;y<=-62;y+=6)dot(105,y,1.9,accent)
   text(meta,0,-42,14,sub,213)
   text(summary,0,70,15,ink,225)
   ctx.restore()
   ctx.translate(0,9);spark(values,color)
   ctx.restore()
  }
  if(count<=10){
   for(let i=0;i<count;i++){
    const x=240+(i-(count-1)/2)*17
    box(x,332,i===index?13:6,6,3,i===index?accent:dim)
   }
  }else text((index+1)+' / '+count,240,333,15,sub)
 }
 function profiles(){
  const active=n(30)
  tabs(240,87,menuTabsWidth,profileTabs,active)
  if(n(31)){
   text(active===2?'아직 추출 기록이 없어요':'저장된 프로필이 없어요',240,209,21)
   text(active===2?'추출이 끝나면 여기에 저장돼요':'프로필 탭에서 추가하세요',240,248,16,sub)
  }else drawCards()
  keys('play',false,true,!n(31)&&n(57))
 }
 function shotScreen(){
  const live=n(38),mask=m.c.smartMask(),goal=n(94)
  const grams=n(39)?parseFloat(w(22))||0:0
  const weightMax=goal>0?goal:Math.max(40,Math.ceil(grams/40)*40)
  if((live||s[14])&&s[24])steamGauge(s[29])
  if(live){
   // Both quadrants originate at six o'clock. The right arc is reversed.
   function meter(r,left,ratio,color){
    const start=left?95:85,span=left?84:-84,t=clamp(ratio)
    arc(r,start,start+span,dim,4)
    if(t>0)arc(r,start,start+t*span,color,4.5)
   }
   meter(228,true,s[4]/12,pressureColor)
   meter(218,true,s[5]/9,accent)
   meter(228,false,grams/weightMax,gold)
  }
  text(w(17),240,44,17,live?accent:gold,194)
  text(w(16),240,80,24,ink,300)
  const elapsed=n(134)
  if(elapsed>=0){
   value(157,123,w(19),'s',accent,37,132)
   line(240,110,240,136,edge)
   icon('steam',285,123,20,hot)
   text(etaText(elapsed),338,123,26,s[14]?hot:sub)
  }else value(240,123,w(19),'s',accent,37,270)
  const info=live&&mask>=0?goalSummary(mask):w(18)
  if(info)text(info,240,155,15,sub,271)
  graph(info?184:163,264,live)
  if(live&&n(39)&&goal>0)text('목표 '+(+goal.toFixed(1))+' g',358,346,14,gold,100)
  const readings=[w(20),w(21)]
  if(n(39))readings.push(w(22))
  readings.forEach((reading,i)=>{
   const x=240+(i-(readings.length-1)/2)*118
   const [val,unit]=reading.split(' ')
   value(x,320,val,unit,[pressureColor,accent,gold][i],27,111)
   if(i)line(x-59,309,x-59,331,edge)
  })
  keys(live?'stop':'play',false,!live,live||n(57))
 }
 function editor(){
  const sel=n(69),first=n(70),end=n(71),c=n(77)?accent:pressureColor
  text(w(35),230,49,18,ink,198,'center',800);icon('more',339,49,17,accent)
  line(72,170,408,170,edge)
  let last=first?n(74,first-1):0
  const y=v=>170-68*clamp(v/(n(76)||1))
  for(let i=first;i<end;i++){
   const x=n(73,i),r=n(73,i+1),v=n(74,i),ramp=x+(r-x)*clamp(n(75,i))
   if(sel===i)box((x+r)/2,135,r-x,78,4,c+'22')
   line(x,100,x,170,edge)
   line(x,y(last),ramp,y(v),c,3);line(ramp,y(v),r,y(v),c,3)
   if(r-x>14)text(i+1,(x+r)/2,79,16,sel===i?c:sub,r-x)
   if(sel===i)line(r,97,r,172,gold,3)
   last=v
  }
  text('0s',74,186,14,sub);text(+n(79).toFixed(1)+'s',395,186,14,sub)
  if(end===n(68)&&n(72))cap('plus',436,145,18)
  if(sel<n(68))icon('trash',435,242,24,hot)
  for(let i=0;i<4;i++){
   const x=i%2?320:160,y=i<2?231:312
   box(x,y,150,61,17,card)
   text(w(36,i),x,y-12,15,sub,133);text(w(37,i),x,y+12,23,i%2?c:ink,134)
  }
  text(Math.min(sel+1,n(68))+' / '+n(68)+' 단계',240,271,14,gold)
  keys('check',false,false);cap('drop',321,383,31,n(53)?accent:null)
 }
 function goalSummary(mask){
  return [mask&1?n(55)+'초':'',mask&2?f(n(56))+' g':''].filter(Boolean).join('  ·  ')||'직접 정지'
 }
 function smart(){
  header('스마트 추출')
  ;['목표 시간','목표 무게'].forEach((label,i)=>{
   const x=155+170*i,c=i?gold:accent,on=goals&(1<<i)
   box(x,143,154,100,21,card)
   text(label,x,118,17,on?c:sub)
   if(on)value(x,162,i?f(n(56)):n(55),i?'g':'s',c,37)
   else text('설정 안 함',x,162,19,sub)
  })
  if(goals===3){
   text(w(34),240,225,16,sub)
   line(90,279,390,279,edge)
   ctx.setLineDash([5,6]);line(90,279,390,247,accent,2);ctx.setLineDash([])
   dot(390,247,4,gold)
  }else{
   text(['직접 정지','시간 도달 시 정지','무게에 맞춰 예측 정지'][goals],240,232,19,ink)
   text('가상 유량 1.5 mL/s  ·  최대 120초',240,268,15,sub)
  }
  scaleBadge(240,322);keys('play',false,true,n(57)&&weight()!=null)
 }
 const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(v=>String(v).padStart(2,'0')).join(':')
 function previewTemp(p=press){
  if(p?.action!=='pourTemp'||!p.moved)return n(41)
  const horizontal=Math.abs(p.u-p.x)>Math.abs(p.v-p.y)
  const t=p.rim?70+28*clamp((Math.atan2(240-p.v,240-p.u)/rad-4)/74):
   horizontal?70+28*clamp((p.u-(mode==='BrewStep'?92:80))/66):p.initial+(p.y-p.v)/7
  return Math.max(70,Math.min(98,Math.round(t)))
 }
 function brewTemp(x,y){
  const t=previewTemp()
  gauge(184,258,28,4,(t-70)/28,accent)
  text('목표 온도',x,y-27,15,accent)
  value(x,y+1,t,'°C',accent,24,98,accent)
  line(x-33,y+20,x+33,y+20,dim,2)
  const pos=x-33+66*(t-70)/28
  line(x-33,y+20,pos,y+20,accent,2);dot(pos,y+20,3,accent)
 }
 const pourY=265,pourHeight=128
 function pourLayout(){
  const total=n(43),count=Math.min(total,n(59)),start=n(44)
  const step=mode==='BrewStep'?77:89
  return {total,count,start,step,left:240-step*count/2}
 }
 function gramsDelta(p=press){
  if(p?.action!=='pours'||p.axis!=='grams'||s[27])return 0
  return Math.max(5,Math.min(500,p.grams+Math.round((p.y-p.v)/12)*5))-p.grams
 }
 function pourRelease(p){
  if(p.axis==='grams'){
   if(!s[27])m.c.pourGrams(p.i,p.grams+gramsDelta(p))
   return
  }
  const {left,count,step,start,total}=pourLayout()
  const dx=p.u-p.x
  if(Math.abs(dx)>32&&Math.abs(dx)>Math.abs(p.v-p.y)){
   m.c.pourAction(3,dx<0?1:-1);return
  }
  if(p.moved)return
  const j=Math.floor((p.x-left)/step)
  if(j<0||j>=count){
   if(j<0&&start>0||j>=count&&start+count<total)
    m.c.pourAction(3,j<0?-1:1)
   return
  }
  if(!s[27])m.c.pourAction(2,start+j)
  else if(s[27]===1&&start+j===n(45)){
   const x=80+320*(j+.5)/count
   m.c.tap(x,216,1);m.c.tap(x,216,0)
  }
 }
 function pourTimeline(){
  const {left,count,step,start,total}=pourLayout(),k=n(45)
  const x0=left+step/2,x1=480-x0
  if(count>1)line(x0,299,x1,299,dim,2)
  for(let j=0;j<count;j++){
   const i=start+j,x=x0+step*j,on=i===k
   dot(x,299,on?8:5,on?accent:dim)
   if(on)dot(x,299,3,bg)
   text(w(38,i),x,321,15,on?accent:sub,step-6,'center',on?800:400)
   text(clock(n(48,i)),x,344,16,on?ink:sub,step-8)
  }
  morePours(start,total-start-count,174,326)
 }
 function morePours(before,after,offset,y){
  for(const side of [-1,1]){
   const extra=side<0?before:after
   if(extra<=0)continue
   const x=240+side*offset
   icon(side<0?'prev':'next',x,y-6,23,accent)
   text('+'+extra,x,y+15,13,accent,31)
  }
 }
 // Keep the same card bounds from the first edit through the last pour.
 function pours(){
  const {left,count,step,start,total}=pourLayout(),st=s[27]
  const y=pourY,width=step-7
  for(let j=0;j<count;j++){
   const i=j+start,x=left+step*(j+.5)
   const dragging=press?.axis==='grams'&&press.i===i
   const grams=n(46,i)+(dragging?gramsDelta():0)
   const current=dragging||st===1&&i===n(45),done=st===2||st&&i<n(45)
   const c=current?accent:done?pressureColor:sub
   box(x,y,width,pourHeight,18,current?accent+'17':card,current?accent:edge)
   if(current)box(x,y-45,60,26,13,accent)
   if(done)icon('check',x-20,y-45,15,c)
   text(w(38,i),x+(done?8:0),y-45,15,current?bg:c,48,'center',800)
   value(x,y-12,Math.round(grams),'g',current?accent:gold,25,width-12)
   line(x-28,y+10,x+28,y+10,st?dim:edge,st?4:1)
   const fill=st?clamp(n(60,j)/60):0
   if(fill)line(x-28,y+10,x-28+56*fill,y+10,current?accent:pressureColor,4)
   text(clock(n(48,i)),x,y+28,16,ink,width-12)
   text(n(47,i)>9?'최대':+n(47,i).toFixed(1)+' mL/s',x,y+48,14,sub,width-10)
  }
  morePours(start,total-start-count,199,y)
  const range=total>count?(start+1)+'–'+(start+count)+' / '+total+'회':total+'회 주입'
  const summary=st&&!n(78)?'목표 '+Math.round(n(42))+' g':range
  text(gramsDelta()?'주입량 조절 중':summary+'   ·   예상 '+clock(Math.round(n(127))),240,350,15,sub,280)
 }
 function brewName(){return '프리셋 '+(n(40)+1)}
 function brewStats(){
  const st=s[27],timed=st&&n(78),elapsed=Math.floor(n(128))
  for(const x of [174,306])line(x,103,x,143,edge)
  if(!st){
   box(240,60,158,42,21,card,edge)
   text(brewName(),228,60,19,ink,113)
   icon('more',292,60,17,accent)
   cap('edit',348,60,20)
   brewTemp(113,127)
   text('총 주입량',240,99,15,sub)
   value(240,131,Math.round(n(42)+gramsDelta()),'g',gold,35,122)
   scaleBadge(240,174)
   if(n(95))text('시간 기준',365,174,14,hot)
  }else{
   const color=st===3?hot:accent
   box(240,57,222,38,19,color+'14',color+'59')
   text(w(23),240,57,17,color,193)
   text(timed?'총 주입량':'경과 시간',113,100,15,sub)
   if(timed)value(113,131,Math.round(n(42)),'g',gold,24,104)
   else text(clock(elapsed),113,131,22,ink,103)
   text(timed?'경과 시간':'누적 주입량',240,99,15,sub)
   value(240,131,timed?clock(elapsed):w(24),timed?'':'g',gold,35,111)
   const ratio=st===2?1:clamp(timed?n(128)/Math.max(1,n(127)):Number(w(24))/Math.max(1,n(42)))
   line(89,174,391,174,dim,6)
   if(ratio)line(89,174,89+302*ratio,174,color,6)
   dot(89+302*ratio,174,5,color)
  }
  if(n(134)>=0){
   text('스팀',366,100,15,hot)
   text(etaText(n(134)),366,131,24,s[14]?hot:sub)
  }else{
   text('그룹헤드',366,100,15,sub)
   value(366,131,w(33,1),'°C',pressureColor,24,99)
  }
 }
 function brewing(){
  if(preset>=0){
   header('브루잉 프리셋')
   drawCards();keys('check',true,false);return
  }
  brewStats();pours()
  const st=s[27]
  if(st===1){cap('back',159,405);cap('stop',240,417,38,hot)}
  else keys(st?'check':'play',true,!st,st||n(49))
 }
 function brewStep(){
  const k=n(45),canAdd=n(43)<n(61)
  text(brewName()+' 편집',240,48,22,ink,210,'center',800)
  brewTemp(125,112)
  text('총 주입량',240,85,15,sub)
  value(240,116,Math.round(n(42)),'g',gold,33,122)
  text(w(38,k),372,80,16,accent,86,'center',800)
  for(const [x,key,on] of [[350,'trash',k],[403,'plus',canAdd]]){
   const color=!on?dim:key==='plus'?accent:hot
   box(x,118,40,40,20,on?color+'15':card,on?color+'70':edge)
   icon(key,x,118,21,color)
  }
  if(k)icon('prev',59,189,25,accent)
  if(k+1<n(43))icon('next',421,189,25,accent)
  ;['시작 시각','주입량','유량'].forEach((label,i)=>{
   const x=132+i*108,fixed=i===0&&!k
   box(x,189,102,75,16,fixed?bg:card,edge)
   text(label,x+(fixed?9:0),171,15,fixed?sub:accent)
   if(fixed)icon('lock',x-32,171,14,sub)
   if(!i)text(clock(n(48,k)),x,204,21,fixed?sub:ink,90)
   else if(i===1)value(x,204,n(46,k),'g',gold,24,90)
   else if(n(47,k)>9)text('최대',x,204,21,ink)
   else value(x,204,w(39,2),'mL/s',gold,22,91)
  })
  const ramp=n(129),amount=w(39,3)
  box(157,255,157,39,19.5,card,edge)
  text('램프업',116,255,15,sub)
  text(!ramp?'불가':amount==='끔'?amount:amount+'초',181,255,16,ramp?accent:sub,61)
  if(ramp)icon('next',218,255,16,accent)
  text(w(32),319,255,15,sub,155)
  pourTimeline();keys('check',true,false)
 }
 const panel=document.createElement('canvas'),native=panel.getContext('2d')
 panel.width=panel.height=480
 function fallback(){
  native.putImageData(new ImageData(m.frame(),480,480),0,0)
  ctx.save()
  if(n(0)===6)ctx.filter='sepia(.17)'
  ctx.drawImage(panel,0,0);ctx.restore()
 }
 function surface(){
  const index=n(0)
  ;[,bg,accent]=palettes[index]||palettes[6]
  light=index===3
  ;[ink,sub,dim,card,edge,hot,pressureColor,gold]=light?
   ['#34241a','#735e50','#cdbba6','#f3e7d5','#d8c6af','#a63e23','#765820','#855019']:
   ['#fff5e4','#cebaa7','#57463a','#ffd7af13','#ffd5ad36','#ff936e','#ded392','#ffda82']
  ctx.setTransform(2,0,0,2,0,0)
  ctx.lineCap=ctx.lineJoin='round'
  ctx.fillStyle=bg;ctx.fillRect(0,0,480,480)
 }
 function draw(){
  mode=m.str(m.c.view())
  if(mode!=='Brewing'||s[27])preset=-1
  if(mode!=='Profiles'&&preset<0)slide=null
  if(mode!=='Themes')startupTab=false
  surface()
  const views={Home:home,Number:number,Temperature:temperature,Themes:themes,
   Clock:sleepClock,Run:maintenance,Info:info,List:list,AutoOff:autoOff,ScheduleEdit:schedule,Mirror:web,App:pairing,
   Preinfusion:pi,ProfilePreinfusion:pi,Menu:menu,Question:question,TextInput:keyboard,
   Profiles:profiles,Shot:shotScreen,Editor:editor,Smart:smart,Brewing:brewing,BrewStep:brewStep}
  ;(views[mode]||fallback)()
  if(preset>=0||!['Home','Brewing','BrewStep','Shot','Clock'].includes(mode))arc(229,0,360,edge,1)
  if(press&&!press.ignore&&press.mode===mode&&mode!=='TextInput'&&!showGuide(press)&&!press.action?.startsWith("card")){
   dot(press.x,press.y,20,ink+'1f')
   if(press.hold&&!press.moved){
    ctx.save();ctx.translate(press.x-240,press.y-240)
    arc(21,-90,-90+360*clamp((performance.now()-press.start)/press.hold),accent,2.5)
    ctx.restore()
   }
  }
 }
 function hint(){
  if(mode==='Run'){
   if(n(111))return '작동을 멈추고 나가려면 왼쪽 뒤로가기 버튼을 길게 누르세요.'
   if(w(63))return n(106)===2?'오른쪽 버튼을 누르면 배수를 종료해요.':'오른쪽 버튼으로 헹굼 단계로 이동해요.'
  }
  if(mode==='Smart')return '목표 시간이나 목표 무게를 누르면 값과 사용 여부를 바꿀 수 있어요.'
  if(mode==='Mirror'&&!n(63))return '웹 연결을 켜면 가상 기기로 조작 요청을 보낼 수 있어요.'
  if(mode==='Mirror'||n(136))return '가상 머신의 조작 요청 버튼으로 기기 등록을 체험하세요. 실제 네트워크 연결은 없어요.'
  if(mode==='App')return '가상 웹 연결 화면이에요. 실제 연결과 인증서 발급은 진행되지 않아요.'
  if(mode==='Editor')return '그래프에서 단계를 고른 다음 값을 누르거나 위아래로 미세요. 오른쪽 물방울은 프리인퓨전 설정이에요.'
  if(n(99))return '화면이 꺼졌어요. LCD를 빠르게 두 번 눌러 깨우세요.'
  if(mode==='Clock')return '가열을 끈 대기 시계예요. 화면을 누르면 홈으로 돌아가요.'
  if(mode==='AutoOff')return '시간을 정하고 가열만 끄기를 선택하면 대기 화면을 바로 체험할 수 있어요.'
  if(mode==='ScheduleEdit')return '시와 분을 눌러 시간을 조절하세요. 확인은 예약을 저장하고 홈은 편집을 취소해요.'
  if(mode==='BrewStep')return '위쪽 화살표로 차수를 바꾸고 값을 누르거나 위아래로 미세요. ✓는 저장, 뒤로 가기는 변경 취소예요.'
  if(mode==='Number'&&[2,6].includes(n(14)))return '숫자나 제목을 좌우로 밀어 스팀 단계와 짧은 스팀 시간을 설정하세요.'
  if(mode==='Number'&&n(102)&&w(3)==='예약 시각')return '왼쪽 화살표로 예약 편집을 계속하거나 홈으로 돌아가 편집을 취소하세요.'
  if(mode==='Number')return '슬라이더로 값을 바꾸고 숫자 옆의 −와 +로 미세 조절하세요.'
  if(preset>=0)return '좌우로 넘기고 중앙 카드나 확인을 누르면 프리셋이 바뀌어요.'
  if(mode==='Home'&&s[20])return '중앙의 사선 저울 아이콘을 길게 누르면 저울 사용을 다시 켤 수 있어요.'
  if(mode==='Home'&&!connected)return '저울 사용이 켜져 있어요. 가상 머신의 저울 연결 버튼을 눌러 연결하세요.'
  if(mode==='Home'&&!s[2]&&+$('paddle').value===0)return '테두리를 밀어 값을 조절하거나 0.5초 눌러 상세 설정을 여세요.'
  if(mode==='List'&&n(25))return '목록을 위아래로 밀어 더 많은 설정을 확인하세요.'
  if(mode==='Brewing'&&s[27]<2)return s[27]===1?'브루잉을 멈추려면 시작 후 0.5초가 지난 뒤 정지를 꾹 누르세요.':'카드를 위아래로 밀어 주입량을 조절하고 좌우로 밀어 다른 차수를 확인하세요.'
  if(mode==='Profiles')return '좌우로 밀거나 옆 카드를 눌러 선택하세요. 카드의 이름을 누르면 관리 메뉴가 열려요.'
 }
 return {draw,hit,hint,move,release,reset,restore,startup,animating:()=>!!slide}
})()

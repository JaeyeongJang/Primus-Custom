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
  stop:'M7 4H17Q20 4 20 7V17Q20 20 17 20H7Q4 20 4 17V7Q4 4 7 4',
  heat:'M9 14V5a3 3 0 0 1 6 0V14a5 5 0 1 1-6 0M12 10V18',
  steam:'M5 21C0 14 10 11 5 3M12 21C7 14 17 11 12 3M19 21C14 14 24 11 19 3',
  pressure:'M3 18A10 10 0 1 1 21 18H3ZM11 14L16 8M5 9l2 1M12 5v1',
  flow:'M2 7q5-4 10 0t10 0M2 13q5-4 10 0t10 0M2 19q5-4 10 0t10 0',
  weight:'M9 8a3 3 0 1 1 6 0M6 8H18L21 20H3Z',
  scale:'M2 6H22M6 10H18L21 19H3ZM10 14H14',
  cup:'M3 9H17V15Q17 21 10 21Q3 21 3 15ZM17 10H19A3 3 0 0 1 19 16H17M6 5V3M10 5V3M14 5V3',
  flush:'M3 6H21M6 3H18M6 10L5 13M18 10L19 13M4 17L3 20M20 17L21 20M12 11Q6 18 10 20Q12 22 14 20Q18 18 12 11Z',
  settings:'M3 7H12M18 7H21M3 17H6M12 17H21M12 7a3 3 0 1 0 6 0a3 3 0 1 0-6 0M6 17a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
  back:'M20 12H4M12 4L4 12L12 20',check:'M4 12L10 18L21 6',next:'M9 5L16 12L9 19',prev:'M15 5L8 12L15 19',
  more:'M5 9L12 16L19 9',plus:'M12 4V20M4 12H20',minus:'M4 12H20',
  edit:'M4 15L17 2L22 7L9 20L3 21ZM14 5L19 10',
  time:'M2 12a10 10 0 1 0 20 0a10 10 0 1 0-20 0M12 6V12L16 14',
  trash:'M3 6H21M6 6L7 21H17L18 6M10 3H14M10 10V17M14 10V17',
  power:'M12 2V12M7 5a9 9 0 1 0 10 0',drop:'M12 2Q-2 18 12 22Q26 18 12 2Z',
  wifi:'M2 8Q12-1 22 8M5 12Q12 6 19 12M9 16Q12 13 15 16M12 20h.1',
  theme:'M12 2a10 10 0 0 0 0 20C19 22 10 14 17 14Q22 14 22 10Q21 3 12 2M7 10h.5M11 6h.5M16 8h.5'
 }
 const icons=Object.fromEntries(Object.entries(symbols).map(([k,v])=>[k,new Path2D(v)]))
 let mode,bg,ink,sub,dim,card,edge,accent,hot,pressureColor,gold,light
 function icon(key,x,y,size=24,color=ink){
  ctx.save();ctx.translate(x-size/2,y-size/2);ctx.scale(size/24,size/24)
  ctx.strokeStyle=ctx.fillStyle=color;ctx.lineWidth=1.9
  if(key==='play'||key==='stop')ctx.fill(icons[key]);else ctx.stroke(icons[key])
  ctx.restore()
 }
 function text(str,x,y,size=18,color=ink,max=370,align='center',numeric=false){
  ctx.font=numeric?'bold '+size+'px Arial,sans-serif':size+'px Neo,sans-serif'
  ctx.textAlign=align;ctx.textBaseline='middle';ctx.fillStyle=color
  ctx.fillText(String(str),x,y+size*.045,max)
 }
 function value(x,y,str,unit,col,size=43,max=140){
  const u=Math.ceil(size*.43)
  ctx.font=u+'px Neo,sans-serif'
  const uw=unit?ctx.measureText(unit).width+5:0
  ctx.font='bold '+size+'px Arial,sans-serif'
  const width=Math.min(max-uw,ctx.measureText(str).width)
  text(str,x-uw/2,y,size,ink,max-uw,'center',true)
  if(uw)text(unit,x+(width-uw)/2+5,y+size*.12,u,col,uw,'left')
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
 function dial(a,b,p,color,count,actual){
  p=clamp(p)
  const angle=t=>a+(b-a)*t
  const gap=Math.sign(b-a)*(count>15?1:1.22)
  for(let j=0;j<count;j++){
   const start=angle(j/count)+gap,end=angle((j+1)/count)-gap
   const part=clamp(p*count-j)
   arc(227,start,end,dim,6)
   if(part)arc(227,start,start+part*(end-start),color,6)
  }
  if(actual!=null){
   arc(216,a,b,dim,2.6);if(actual>0)arc(216,a,angle(actual),color,2.6)
  }
 }
 // Marks share the angular coordinate system used by the four rim controls.
 function gauge(from,to,count,major,level,color,actual){
  const angle=t=>from+(to-from)*t,p=clamp(level)
  arc(226,from,to,dim,2)
  if(p)arc(226,from,angle(p),color,3)
  for(let i=0;i<=count;i++){
   const a=angle(i/count)*rad,big=i%major===0
   const r=big?216:count>40?227:222
   const x=d=>240+d*Math.cos(a),y=d=>240+d*Math.sin(a)
   line(x(r),y(r),x(233),y(233),p&&i/count<=p?color:dim,big?2.4:1.2)
  }
  if(p)dot(240+226*Math.cos(angle(p)*rad),240+226*Math.sin(angle(p)*rad),4,color)
  if(actual!=null){
   arc(209,from,to,dim,2)
   if(actual>0)arc(209,from,angle(actual),color,2.5)
  }
 }
 function cap(key,x,y,r=31,accent=null){
  const down=press&&!press.ignore&&Math.hypot(press.x-x,press.y-y)<r+4
  const c=accent||card
  box(x,y,2*r,2*r,r,c,down?ink:accent||edge)
  icon(key,x-(key==='play'?1:0),y,r*(accent ? .9 : .8),accent?bg:ink)
  if(down)dot(x,y,r-2,ink+'24')
 }
 const back=()=>cap('back',240,400,35)
 function keys(key='play',brew=false,flush=true,enabled=true,homeRow=false){
  if(homeRow)cap(s[2]===3?'stop':'cup',159,383,31,s[2]===3?hot:null)
  else cap('back',159,brew?405:383)
  cap(key,240,brew?417:395,38,enabled?key==='stop'?hot:accent:dim)
  if(flush)cap(s[2]===2?'stop':'flush',321,brew?405:383,31,s[2]===2?hot:null)
 }
 function header(label,subtitle){
  text(label,240,subtitle?57:68,27,ink,266)
  if(subtitle)text(subtitle,240,90,16,sub,320)
 }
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
   text(w(33,i)+'°',x+23,y,17,[accent,pressureColor,hot][i],44,'center',true)
  })
 }
 let pillWidth=260
 const holdGuide=420
 const directions=[
  {x:240,y:91,cmd:4,label:'히스토리',icon:'time'},
  {x:240,y:365,cmd:1,label:'브루잉',icon:'cup'},
  {x:99,y:222,cmd:6,label:'프리인퓨전',icon:'drop'},
  {x:381,y:222,cmd:5,label:'스마트 추출',icon:'pressure'}
 ]
 function direction(p){
  const dx=p.u-p.x,dy=p.v-p.y
  if(Math.hypot(dx,dy)<44)return -1
  return Math.abs(dx)>Math.abs(dy)?dx<0?2:3:dy<0?0:1
 }
 function showGuide(p){
  return p?.action==='guide'&&performance.now()-p.start>=holdGuide
 }
 function compass(x,y,r,selected=-1){
  box(x,y,r*2,r*2,r,card,edge)
  dot(x,y,3.5,accent)
  ;[0,180,-90,90].forEach((a,i)=>{
   ctx.save();ctx.translate(x,y);ctx.rotate(a*rad)
   const c=i===selected?accent:sub
   line(-4,-r*.46,0,-r*.61,c,2);line(0,-r*.61,4,-r*.46,c,2)
   ctx.restore()
  })
 }
 function guide(p){
  const active=direction(p)
  directions.forEach(({x,y,label,icon:key},i)=>{
   const selected=active===i,c=selected?accent:dim
   ctx.save();ctx.translate(240,222);ctx.rotate([0,180,-90,90][i]*rad)
   const end=i<2?94:60
   line(0,-38,0,-end,c,2.5)
   line(-5,-end+6,0,-end,c,2);line(5,-end+6,0,-end,c,2)
   ctx.restore()
   box(x,y,146,55,28,selected?accent:card,selected?accent:edge)
   icon(key,x-50,y,19,selected?bg:accent)
   text(label,x+12,y,17,selected?bg:ink,102)
  })
  compass(240,222,33,active)
  if(active===2)text(n(97)?'끄기':'켜기',99,265,16,accent)
  text(active<0?'원하는 방향으로 미세요':'손을 떼면 선택돼요',240,417,15,sub,213)
 }
 function home(){
  if(showGuide(press)){guide(press);return}
  const temp=n(2),steam=n(3),limit=n(4),weightGoal=n(5)
  gauge(184,266,28,4,s[23]?(temp-70)/28:0,accent,s[23]?n(7):null)
  dial(356,274,s[24]?steam/7:0,hot,7,s[24]?n(8):null)
  gauge(90,180,s[16]?90:12,s[16]?10:1,limit/(s[16]?9:12),pressureColor)
  gauge(86,4,100,10,weightGoal/100,gold)
  const ok=n(6),lbs=weight()
  dot(137,68,3.5,ok?accent:hot)
  text(w(0),147,68,14,ok?accent:hot,58,'left')
  cap('settings',240,57,22)
  icon('scale',288,68,16,sub)
  text(lbs==null?'—':f(lbs)+' g',301,68,14,ink,50,'left')
  const name=n(9)?w(2):w(1)
  ctx.font='22px Neo'
  pillWidth=Math.min(276,Math.max(174,ctx.measureText(name).width+65))
  box(240,111,pillWidth,44,22,card,edge)
  text(name,230,111,22,n(19)?ink:gold,pillWidth-58)
  if(n(19))icon('more',240+pillWidth/2-24,111,18,accent)
  function block(x,y,ic,title,val,unit,c,on=true){
   const color=on?c:sub
   ctx.font='16px Neo'
   icon(ic,x-ctx.measureText(title).width/2-4,y,18,color)
   text(title,x+12,y,16,color,104)
   if(on)value(x,y+32,val,unit,c,34,132)
   else text('꺼짐',x,y+32,24,sub)
  }
  block(116,162,'heat','목표 온도',temp,'°C',accent,s[23])
  block(364,162,'steam','스팀',steam,'단',hot,s[24])
  line(55,222,193,222,edge);line(287,222,425,222,edge)
  compass(240,222,29)
  block(116,249,s[16]?'flow':'pressure',s[16]?'패들 유량':'패들 압력',s[16]?f(limit):limit,s[16]?'mL/s':'bar',pressureColor)
  block(364,249,'weight','목표 무게',weightGoal,'g',gold,weightGoal>0)
  sensorStrip(326)
  keys('play',false,true,ok,true)
 }
 // Keep the original target when a finger crosses into another control.
 function hit(x,y){
  const at=(u=x,v=y,hold=0)=>({x,y,u:x,v:y,mode,dx:u-x,dy:v-y,hold,start:performance.now()})
  const action=(name,hold=0)=>({...at(x,y,hold),action:name})
  const near=(u,v,r)=>Math.hypot(x-u,y-v)<r
  if(mode==='Profiles'){
   if(y>=55&&y<=106&&Math.abs(x-240)<153)return at(x<190?148:x>290?330:240,70)
   if(y>=112&&y<343&&n(37))return action('cards')
   if(y<343)return {ignore:true}
  }
  if(mode==='Brewing'&&!s[27]){
   if(preset>=0)return action('cards')
   if(near(240,240,201)&&x>307&&x<422&&y>=97&&y<147)return action('presets')
  }
  if(mode!=='Home')return at()
  if(near(159,383,35))return at(159,383)
  if(near(321,383,35))return at(321,383)
  if(near(240,395,41))return at(240,395)
  if(near(240,57,27))return at(240,76)
  if(near(240,222,51))return action('guide',holdGuide)
  if(y>=305&&y<346&&Math.abs(x-240)<(n(1)===7?159:115))return at(240,159)
  if(y>49&&y<88&&x>=270&&x<353&&near(240,240,208))return at(240,272,420)
  if(!near(240,240,205))return Math.abs(x-240)>=9&&Math.abs(y-240)>=9?at():{ignore:true}
  if(y>=87&&y<=135&&Math.abs(x-240)<pillWidth/2+3)return at(240,216,420)
  if(y>135&&y<222&&(x<194||x>286))return at(x<240?122:357,112,x<240?500:1000)
  if(y>=222&&y<306&&(x<194||x>286))return x<240?at(99,283,500):at(377,280,500)
  return {ignore:true}
 }
 function number(){
  const k=n(14),slider=n(15),y=slider?266:304
  const c=[accent,accent,hot,pressureColor,pressureColor,gold][k],v=n(10),lo=n(11),hi=n(12)
  header(k===3||k===4?'패들 설정':w(3))
  if(k===1||k===2||k===5){
   const on=k===5?v>0:s[22+k]
   box(240,125,180,44,22,on?c:card,on?c:edge)
   icon('power',184,125,20,on?bg:sub)
   text((k===1?'보일러':k===2?'스팀':'목표')+(on?' 끄기':' 켜기'),254,125,18,on?bg:ink)
  }else if(k===3||k===4)tabs(240,125,222,['압력','유량'],k-3,c)
  else text(w(6),240,124,18,sub,294)
  const str=w(4)
  if(/^-?[0-9.]+$/.test(str))value(240,slider?202:210,str,w(5),c,slider?61:48,slider?295:176)
  else text(str,240,209,34,c,184)
  if(!slider){cap('minus',105,213);cap('plus',375,213)}
  const thumb=72+336*clamp((v-lo)/(hi-lo||1))
  line(72,y,408,y,dim,9);line(72,y,thumb,y,c,9)
  const steps=slider?[0,7,6,11,8,5][k]:1
  for(let j=0;j<=steps;j++){
   const x=72+336*j/steps
   if(slider)dot(x,y,2.4,x<thumb?bg:sub)
   text(+(lo+(hi-lo)*j/steps).toFixed(2),x,slider?296:336,16,Math.abs(x-thumb)<1?c:sub,slider?39:66)
  }
  dot(thumb,y,18,bg);dot(thumb,y,15,c);dot(thumb,y,7,bg)
  if(k===1||k===2)text(k===1?'보일러 '+w(33,0)+'°  ·  그룹 '+w(33,1)+'°':'스팀 온도  '+w(33,2)+'°C',240,slider?337:266,18,sub)
  if(!slider&&n(16))text('기본값 '+w(7),240,337,17,accent,146)
  back()
 }
 function toggle(x,y,on,color){
  box(x,y,46,26,13,on?color:dim)
  dot(x+(on?10:-10),y,10,on?bg:sub)
 }
 function temperature(){
  header('온도 상세')
  sensors.forEach((l,i)=>{
   const c=[accent,pressureColor,hot][i],x=118+122*i,y=235+45*i
   text(l,x,115,17,c)
   value(x,151,w(33,i),'°C',c,31,113)
   if(i)line(x-61,110,x-61,166,edge)
   box(240,y,282,40,16,card)
   text(l,124,y,18,ink,140,'left');toggle(342,y,n(1)&(1<<i),c)
  })
  text('홈 화면에 표시',240,196,16,sub);back()
 }
 function themes(){
  header('테마 설정')
  tabs(240,115,280,['테마 색상','화면 구성'],n(18))
  if(!n(18))palettes.forEach(([title,base,c],i)=>{
   const x=157+166*(i%2),y=171+51*Math.floor(i/2)
   box(x,y,158,44,17,card,i===n(0)?accent:null)
   dot(x-53,y,14,base);dot(x-53,y,9,c)
   text(title,x-28,y,17,ink,82,'left')
   if(i===n(0))icon('check',x+59,y,19,accent)
  })
  else{
   for(let i=0;i<2;i++){
    const x=155+i*170,c=n(17)===i?accent:sub
    box(x,236,158,94,22,card,n(17)===i?c:edge)
    if(i){line(x-42,219,x+42,219,dim,6);line(x-42,219,x+11,219,c,6);dot(x+11,219,10,c)}
    else{icon('minus',x-37,219,21,c);icon('plus',x+37,219,21,c);text('92',x,219,21,c)}
    text(i?'슬라이더':'버튼',x,255,18,c)
   }
   box(240,324,294,48,21,card)
   text('홈 온도 표시',222,324,18);icon('next',359,324,18,accent)
  }
  back()
 }
 function option(x,y,width,label,on){
  box(x,y,width,39,17,on?accent:card)
  text(label,x,y,17,on?bg:ink,width-12)
 }
 function autoOff(){
  header('자동 꺼짐')
  ;[0,10,20,30,60,120].forEach((t,i)=>option(132+108*(i%3),124+52*Math.floor(i/3),96,t?t+'분':'해제',n(82)===t))
  option(185,240,190,'가열만 끄기',n(83))
  option(338,240,104,'화면 끄기',n(83)&&n(84))
  option(240,296,300,'머신 끄기',!n(83));keys('check',false,false)
 }
 function schedule(){
  const flags=n(90),heat=!(flags&2)
  text('예약 '+(n(85)+1)+' / '+n(86),240,49,21,accent)
  text(clock(n(87)*60+n(88)),240,101,47,ink,161,'center',true)
  icon('trash',361,103,23,hot)
  Array.from('월화수목금토일').forEach((l,i)=>option(99+i*47,160,40,l,n(89)&1<<i))
  option(165,214,142,'가열 켜기',heat);option(315,214,142,'가열 끄기',!heat)
  text('보일러',116,265,18)
  if(heat){cap('minus',235,265,19);text(n(91)+'°C',310,265,21,gold);cap('plus',382,265,19)}
  else text('꺼짐',365,265,18,sub)
  text('스팀',108,313,18);toggle(170,313,heat&&(flags&1),hot)
  text('예약',298,313,18);toggle(374,313,flags&4,accent)
  keys('check',false,false)
  if(n(86)<4)cap('plus',321,383)
 }
 function web(){
  const on=n(63)
  header('웹 연결',w(42))
  tabs(240,144,232,['켜기','끄기'],on?0:1)
  if(on){
   text('가상 머신  ·  '+w(43),240,190,17,sub,340)
   text('PIN   '+w(44),240,226,24,accent)
   ;['인증서','웹 QR','새 PIN'].forEach((l,i)=>option(132+108*i,268,103,l,false))
   option(n(92)?172:240,312,128,'원격 조작',n(64))
   if(n(92))option(308,312,128,'인터넷 원격',n(93))
  }else{
   icon('wifi',240,237,47,sub)
   text('가상 머신 · 외부 연결 없음',240,305,17,sub)
  }
  cap('back',159,383);cap('home',240,395,38,accent)
 }
 function pairing(){
  header(n(96)?'인증서':'웹 QR',w(45))
  icon('wifi',240,189,55,accent)
  text('시뮬레이션 전용',240,256,24)
  text('연결 코드는 실제 머신에서 확인하세요',240,300,17,sub,340)
  back()
 }
 function list(){
  const root=n(20),top=n(21),h=n(26),step=n(22),first=n(23),limit=n(25)
  header(w(8),w(9))
  ctx.save();ctx.beginPath();ctx.rect(0,top,480,h);ctx.clip()
  for(let i=0;i<n(27);i++){
   const y=first+(i+.5)*step
   if(y<top-step/2||y>top+h+step/2)continue
   const l=w(10,i),v=l==='테마 설정'?palettes[n(0)][0]:w(11,i)
   if(!l&&!v)continue
   const more=root||n(29,i),muted=n(28,i)
   box(240,y,344,step-5,15,card)
   if(root)icon(['drop','cup','scale','pressure','time','flush','theme','settings','wifi'][i],94,y,21,accent)
   const left=root?116:85,right=more?374:393
   ctx.font='17px Neo'
   const width=Math.min(ctx.measureText(v).width,root?120:152)
   text(l,left,y,19,muted?sub:ink,right-left-width-10,'left')
   if((v==='켬'||v==='끔')&&!muted)toggle(right-23,y,v==='켬',accent)
   else text(v,right,y,17,muted||root?sub:accent,width+2,'right')
   if(more)icon('next',393,y,16,sub)
  }
  ctx.restore()
  if(limit){
   const length=h*h/(h+limit),start=top+(h-length)*n(24)/limit
   line(421,top,421,top+h,dim,3);line(421,start,421,start+length,accent,3)
  }
  if(w(12))text(w(12),240,339,15,sub,280)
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
   box(240,y,338,40,14,card)
   text(l,92,y,18,ink,148,'left')
   text(i===0?['끄기','시간','누적량'][n(53)]:i===1?(n(54)?'유량':'압력'):w(30,i),387,y,18,i>1&&!n(53)?sub:accent,140,'right')
  })
  back()
 }
 function menu(){
  header(w(26))
  const count=n(50),cols=count>6?2:1
  for(let i=0;i<count;i++){
   const x=cols===1?240:170+140*(i%2),y=245-19*Math.ceil(count/cols)+38*Math.floor(i/cols)
   box(x,y,280/cols-5,34,13,card)
   text(w(27,i),x,y,17,/삭제|초기화/.test(w(27,i))?hot:ink,280/cols-18)
  }
  back()
 }
 function question(){
  header(w(28))
  const rows=w(29).split('\n').flatMap(l=>l.match(/.{1,21}/gu)||[''])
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
 function reset(){preset=-1;slide=null}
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
 function release(p){
  if(p.mode!==m.str(m.c.view())||p.mode!==mode)return
  const dx=p.u-p.x,dy=p.v-p.y
  if(p.action==='guide'){
   const selected=direction(p)
   if(!showGuide(p)){say('중앙을 꾹 누른 채 원하는 방향으로 미세요.');return}
   if(selected>=0&&(s[14]||!m.c.shortcut(directions[selected].cmd)))say('패들을 닫고 가상 머신이 준비되면 다시 시도하세요.')
   return
  }
  if(p.action==='presets'){
   if(!s[27])preset=n(40)<3?n(40):0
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
  path.lineTo(x(values.at(-1)[0]),32);path.lineTo(-102,32);path.closePath()
  const fill=ctx.createLinearGradient(0,-33,0,32)
  fill.addColorStop(0,color+'52');fill.addColorStop(1,color+'08')
  ctx.fillStyle=fill;ctx.fill(path)
 }
 function cardData(index){
  const values=[]
  if(preset>=0){
   const ptr=m.c.pourCard(index),a=new Float32Array(m.c.memory.buffer,ptr)
   const count=a[2],time=j=>a[3+j*3],grams=j=>a[4+j*3],flow=j=>a[5+j*3]
   const end=j=>time(j)+grams(j)/Math.max(.1,flow(j))
   const duration=count?Math.max(1,end(count-1)):0
   for(let j=0;j<count;j++){
    const x=time(j)/duration,u=Math.min(end(j),j+1<count?time(j+1):duration)/duration
    values.push([x,0],[x,flow(j)],[u,flow(j)],[u,0])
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
   text(label,preset>=0?0:-6,-68,21,ink,196)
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
  box(240,82,302,46,23,card,edge)
  ;['즐겨찾기','프로필','히스토리'].forEach((l,i)=>{
   const x=240+(i-1)*96
   if(i===active)box(x,82,92,38,19,accent)
   text(l,x,82,16,i===active?bg:ink,76)
  })
  if(n(31)){
   text(active===2?'아직 추출 기록이 없어요':'저장된 프로필이 없어요',240,209,21)
   text(active===2?'추출이 끝나면 여기에 저장돼요':'프로필 탭에서 추가하세요',240,248,16,sub)
  }else drawCards()
  keys('play',false,true,!n(31)&&n(57))
 }
 function shotScreen(){
  const live=n(38),goal=n(94)
  if(live){
   if(s[24])dial(356,274,s[29]/7,hot,7,n(8))
   const pressure=clamp(s[4]/12),flow=clamp(s[5]/9)
   arc(226,179,95,dim,5);arc(226,179,179-84*pressure,pressureColor,5)
   arc(226,1,85,dim,5);arc(226,1,1+84*flow,accent,5)
  }
  text(w(17),240,44,17,live?accent:gold,194)
  text(w(16),240,80,24,ink,300)
  value(240,123,w(19),'s',accent,37,270)
  if(w(18))text(w(18),240,155,15,sub,271)
  graph(w(18)?184:163,264,live)
  if(goal&&n(39))text('목표 '+(+goal.toFixed(1))+' g',358,346,14,gold,100)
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
  text(w(35),230,45,18,ink,198);icon('more',339,45,17,accent)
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
 function scaleChip(y){
  box(240,y,112,35,18,card)
  text(weight()==null?'저울 없음':f(weight())+' g',240,y,18,weight()==null?hot:ink)
 }
 function smart(){
  text('스마트 추출',240,53,25)
  ;['목표 시간','목표 무게'].forEach((label,i)=>{
   const x=155+170*i,c=i?gold:accent
   box(x,128,154,85,21,card)
   text(label,x,106,16,c);value(x,144,i?f(n(56)):n(55),i?'g':'s',c,35)
  })
  text(w(34),240,193,16,sub)
  for(let i=0;i<3;i++)line(80,216+37*i,400,216+37*i,edge)
  ctx.setLineDash([5,6]);line(80,290,400,216,accent,2);ctx.setLineDash([]);dot(400,216,5,gold)
  text('0s',80,308,15,sub);text(n(55)+'s',400,308,15,sub)
  scaleChip(322);keys('play',false,true,n(57)&&weight()!=null)
 }
 const clock=t=>[Math.floor(t/60),Math.floor(t%60)].map(v=>String(v).padStart(2,'0')).join(':')
 function timeline(active){
  const start=n(44),count=Math.min(n(43),n(59))
  for(let j=0;j<count;j++){
   const i=j+start,x=240+90*(j-(count-1)/2),c=i===active?accent:sub
   box(x,323,84,59,14,i===active?accent+'22':card)
   text(clock(n(48,i)),x,312,16,c)
   text(+n(47,i).toFixed(1)+' mL/s',x,336,14,sub,78)
  }
 }
 function brewing(){
  if(preset>=0){
   text('브루잉 프리셋',240,70,24)
   drawCards();keys('check',true,false);return
  }
  const st=s[27],start=n(44),count=Math.min(n(43),n(59))
  if(!st){
   if(n(95))text('시간 기준',240,198,13,hot)
   dial(184,258,(n(41)-70)/28,accent,14)
   for(let j=0;j<3;j++)arc(227,283+24*j,304+24*j,j===n(40)?gold:dim,6)
   text('브루잉',240,53,25)
   value(240,113,Math.round(n(42)),'g',gold,48,134)
   text(n(41)+'°C',113,129,25,accent);text('그룹 '+w(33,1)+'°',113,164,15,sub)
   box(366,122,111,39,20,card,edge)
   text(n(40)>2?'임시':'프리셋 '+(n(40)+1),357,122,16,gold)
   icon('more',404,122,14,gold)
   box(366,169,92,36,18,card);icon('edit',344,169,16,accent);text('편집',380,169,16)
   scaleChip(171)
   if(start>0)icon('prev',47,241)
   if(start+count<n(43))icon('next',433,241)
  }else{
   text('브루잉',240,48,20,accent);text(w(23),240,82,19,ink,300)
   value(240,128,w(24),n(78)?'':'g',gold,43,250)
   text(w(25),240,275,17,sub,326)
  }
  for(let j=0;j<count;j++){
   const i=start+j,x=240+(st?320/count:80)*(j-(count-1)/2),y=st?207:241
   const v=n(46,i),ratio=clamp(st?n(60,j)/60:v/100),c=st&&n(45)===i?accent:pressureColor
   box(x,y,68,70,17,card,c+'77')
   if(ratio)box(x,y+31-31*ratio,60,62*ratio,12,c+'40')
   text(w(38,i),x,y-14,13,c,57)
   text(Math.round(v)+'g',x,y+11,20,ink,59)
  }
  timeline(st===1?n(45):-1)
  if(st===1){cap('back',159,405);cap('stop',240,417,38,hot)}
  else keys(st?'check':'play',true,!st,st||n(49))
 }
 function brewStep(){
  const k=n(45)
  text(n(40)>2?'임시 프리셋':'프리셋 '+(n(40)+1),240,47,23)
  text(n(41)+'°C',120,108,22,accent)
  value(240,108,Math.round(n(42)),'g',gold,38,124)
  text(w(38,k),365,86,16,sub,90)
  icon('trash',350,127,23,k?hot:dim)
  if(n(43)<n(61))cap('plus',403,127,19)
  if(k)icon('prev',60,189)
  if(k+1<n(43))icon('next',420,189)
  ;['시작 시각','주입량','유량'].forEach((label,i)=>{
   const x=132+i*108
   box(x,190,102,72,16,card)
   text(label,x,173,15,sub);text([clock(n(48,k)),n(46,k)+' g',w(39,2)+' mL/s'][i],x,206,20,ink,91)
  })
  text(w(31,3),240,247,17,accent,192);text(w(32),240,274,15,sub,315)
  timeline(k);keys('check',true,false)
 }
 const panel=document.createElement('canvas'),native=panel.getContext('2d')
 panel.width=panel.height=480
 function fallback(){
  native.putImageData(new ImageData(m.frame(),480,480),0,0)
  ctx.save()
  if(n(0)===6)ctx.filter='sepia(.17)'
  ctx.drawImage(panel,0,0);ctx.restore()
 }
 function draw(){
  mode=m.str(m.c.view())
  if(mode!=='Brewing'||s[27])preset=-1
  if(mode!=='Profiles'&&preset<0)slide=null
  const index=n(0)
  ;[,bg,accent]=palettes[index]||palettes[6]
  light=index===3
  ;[ink,sub,dim,card,edge,hot,pressureColor,gold]=light?
   ['#34241a','#756153','#cdbba6','#f3e7d5','#d8c6af','#b44528','#80622b','#8d551a']:
   ['#fff5e4','#cebaa7','#57463a','#ffd7af13','#ffd5ad36','#ff936e','#ded392','#ffda82']
  ctx.setTransform(2,0,0,2,0,0)
  ctx.lineCap=ctx.lineJoin='round'
  ctx.fillStyle=bg;ctx.fillRect(0,0,480,480)
  const wash=ctx.createRadialGradient(240,167,0,240,167,288)
  wash.addColorStop(0,'#ffffff0e');wash.addColorStop(1,'#ffffff00')
  ctx.fillStyle=wash;ctx.fillRect(0,0,480,480)
  if(mode!=='Home')arc(229,0,360,edge,1)
  const views={Home:home,Number:number,Temperature:temperature,Themes:themes,
   List:list,AutoOff:autoOff,ScheduleEdit:schedule,Mirror:web,App:pairing,
   Preinfusion:pi,ProfilePreinfusion:pi,Menu:menu,Question:question,
   Profiles:profiles,Shot:shotScreen,Editor:editor,Smart:smart,Brewing:brewing,BrewStep:brewStep}
  ;(views[mode]||fallback)()
  if(press&&!press.ignore&&press.mode===mode&&!showGuide(press)&&!press.action?.startsWith("card")){
   dot(press.x,press.y,20,ink+'1f')
   if(press.hold&&!press.moved){
    ctx.save();ctx.translate(press.x-240,press.y-240)
    arc(21,-90,-90+360*clamp((performance.now()-press.start)/press.hold),accent,2.5)
    ctx.restore()
   }
  }
 }
 function hint(){
  if(mode==='Mirror'||mode==='App')return '가상 웹 연결 화면이에요. 실제 기기 연결이나 인증서 발급은 진행되지 않아요.'
  if(mode==='Editor')return '그래프에서 단계를 고른 다음 값을 누르거나 위아래로 미세요. 오른쪽 물방울은 프리인퓨전 설정이에요.'
  if(mode==='Number')return n(15)?'슬라이더를 밀고 아래 화살표로 돌아가면 변경한 값이 유지돼요.':'양옆 버튼으로 값을 조절하거나 아래 막대를 드래그하세요.'
  if(preset>=0)return '좌우로 넘기고 중앙 카드나 확인을 누르면 프리셋이 바뀌어요.'
  if(mode==='Home'&&!s[2]&&+$('paddle').value===0)return '하단 ▶로 추출해요. 화면 중앙을 길게 누르면 방향별 바로가기가 보여요.'
  if(mode==='List'&&n(25))return '목록을 위아래로 밀어 더 많은 설정을 확인하세요.'
  if(mode==='Brewing'&&s[27]<2)return s[27]===1?'브루잉을 멈추려면 시작 후 0.5초가 지난 뒤 정지를 꾹 누르세요.':'프리셋 이름을 눌러 카드를 넘기거나 주입 단계를 눌러 편집하세요.'
  if(mode==='Profiles')return '좌우로 밀거나 옆 카드를 눌러 선택하세요. 카드의 이름을 누르면 관리 메뉴가 열려요.'
 }
 return {draw,hit,hint,release,reset,animating:()=>!!slide}
})()

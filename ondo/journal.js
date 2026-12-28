(function(){
'use strict'
const E=window.PrimusExchange
function render(el,code){
 el.replaceChildren()
 if(!code)return
 let x
 try{x=E.read(code)}catch(e){el.textContent='추출 그래프를 열 수 없습니다. '+e.message;return}
 const title=document.createElement('strong'),sub=document.createElement('p'),plot=document.createElement('div')
 title.textContent=x.name
 sub.textContent=E.description(x)+' · '+new Date(x.time).toLocaleString('ko-KR')
 sub.style.cssText='font-size:12px;line-height:1.7;overflow-wrap:anywhere'
 const a=E.stats(x.samples)
 plot.innerHTML=E.chart(x.samples,Math.min(740,el.clientWidth||460),206)+E.legend()+'<p style="font-size:13px;line-height:1.8">'+a[0]+' · 최고 '+a[1]+' · 최대 '+a[2]+' · '+a[3]+'</p>'
 el.style.cssText='min-width:0;overflow-wrap:anywhere;margin:12px 0'
 el.append(title,sub,plot)
 if(x.plan){
   let plan=document.createElement('details')
   plan.innerHTML='<summary>사용한 주입 단계</summary>'
   x.plan.rows.forEach(([g,t,f,u],i)=>{
     let p=document.createElement('p');p.textContent=(i+1)+'차 · '+t+'초 · '+g+' g · '+(f===10?'최대':f+' mL/s')+' · 램프업 '+u+'초'
     plan.append(p)
   })
   el.append(plan)
 }
}
const box=document.createElement('details')
box.className='brew-snapshot'
box.innerHTML='<summary>프리머스 추출 결과 붙여넣기</summary><label>결과 코드<textarea id="px-result" rows="2" placeholder="PRIMUS.1.…" spellcheck="false"></textarea></label><button class="secondary" type="button" id="px-clear">첨부 해제</button><div id="px-preview" aria-live="polite"></div>'
document.querySelector('#log-form .log-bean-heading').before(box)
const field=box.querySelector('textarea'),preview=box.querySelector('#px-preview')
function update(){
 const code=field.value.trim()
 render(preview,code)
 box.querySelector('summary').textContent=code?'프리머스 추출 결과':'프리머스 추출 결과 붙여넣기'
 box.querySelector('button').hidden=!code
}
field.addEventListener('input',update)
box.addEventListener('toggle',()=>{if(box.open)update()})
box.querySelector('button').onclick=()=>{field.value='';update()}
window.primusLog={
 open(log){field.value=log?.primusCode||'';box.open=!!field.value;update()},
 save(log){
    const code=field.value.trim()
    if(!code)return true
    try{log.primusCode=E.encode(E.read(code));return true}
    catch{box.open=true;field.focus();update();return false}
 },
 show(log){
   if(!log?.primusCode)return
   const slot=document.createElement('section')
   slot.className='brew-snapshot'
   const detail=document.querySelector('#journal-detail')
   detail.insertBefore(slot,detail.querySelector(':scope > .memo'))
   render(slot,log.primusCode)
   const btn=document.createElement('button')
   btn.className='secondary';btn.type='button';btn.textContent='추출 결과 다시 복사'
   btn.onclick=async()=>{
     const input=document.createElement('textarea')
     input.readOnly=true;input.value=log.primusCode;slot.append(input)
     if(await E.copy(input)){input.remove();btn.textContent='복사 완료'}
     else btn.textContent='아래 코드를 직접 복사하세요'
   }
   slot.append(btn)
 }
}
})()

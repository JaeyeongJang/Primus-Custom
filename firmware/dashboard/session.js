// Only an explicit empty object means "enter the PIN". A broken response
// must never switch IndexedDB owners or trigger another PIN submission.
function parseSession(raw){
 const value=JSON.parse(raw)
 if(value&&typeof value==='object'&&!Array.isArray(value)&&!Object.keys(value).length)return null
 if(typeof value?.dev!=='string'||!/^[a-f0-9]{16}$/i.test(value.dev)||
    typeof value.csrf!=='string'||!/^[a-z0-9]{32}$/i.test(value.csrf)||
    typeof value.fw!=='string'||!value.fw.length||value.fw.length>32)
  throw Error('머신 로그인 응답을 확인할 수 없습니다.')
 return value
}

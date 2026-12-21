const [secret,operation]=location.hash.slice(1).split('!')
async function operationApi(action,fields={}){
  const res=await fetch(location.pathname,{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},body:JSON.stringify({token:secret,action,...fields})})
  if(!res.ok)throw Error(res.status===429?'The buyer has reached the monthly request limit.':action==='load'?'This private link is invalid or has expired.':'Nothing was confirmed. Check the details and try again.')
  return res.json()
}
function element(tag,text,cls){
  const el=document.createElement(tag)
  el.textContent=text
  if(cls)el.className=cls
  return el
}

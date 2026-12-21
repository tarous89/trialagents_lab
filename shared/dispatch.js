const view=document.querySelector('#view')
async function loadReview(){
  const {spec,targets,email}=await operationApi('load')
  view.replaceChildren(element('h1',spec.code+' · '+spec.title),element('p',email+' approved this request as “'+spec.buyer+'”.'),
    element('p','Delivery to '+spec.region+' · Respond by '+spec.due))
  for(const [key,value] of spec.rows)view.append(element('p',key+' · '+value))
  view.append(element('h2','Check recipients'),element('p','Verify the buyer, seller, shipping route, identity disclosures and any required institutional checks. Leave unconfirmed, restricted or hazardous requests on hold.'))
  const choices=[]
  for(const x of targets){
    const row=element('div','')
    row.style.cssText='padding:14px 0;border-top:1px solid #dfe6ea'
    const box=document.createElement('input')
    box.type='checkbox'
    box.disabled=!['Awaiting checks','Contact needed'].includes(x.state)
    const label=element('label',' '+x.company+(x.geo?' ('+x.geo+')':'')+' · '+x.domain+' · '+x.state)
    label.prepend(box)
    row.append(label,element('div',x.channel==='form'?'Authorised form':x.address||''))
    const address=document.createElement('input')
    if(!box.disabled&&!x.address){
      address.type='email'
      address.className='inp'
      address.placeholder='Confirmed business email on this domain'
      row.append(address)
    }
    choices.push({box,x,address})
    view.append(row)
  }
  const action=element('button','Send checked requests','btn-primary'),note=element('p','')
  const confirmed=element('input','')
  confirmed.type='checkbox'
  view.append(confirmed,document.createTextNode(' I verified that these requests are low risk and the selected contacts and delivery routes are eligible.'),element('p',''),action,note)
  action.onclick=async()=>{
    const ids=choices.filter(v=>v.box.checked).map(v=>({id:v.x.id,email:v.address.value.trim()}))
    if(!confirmed.checked||!ids.length){note.textContent='Select verified recipients and confirm the checks first.';return}
    action.disabled=true
    try{await operationApi('release',{ids,checked:true});await loadReview()}
    catch(e){note.textContent=e.message;action.disabled=false}
  }
}
loadReview().catch(e=>{view.textContent=e.message})

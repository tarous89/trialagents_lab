// Quote history is a directory. Step 3 always reads one buyer-owned request.
function part(type,text,cls){
  const el=document.createElement(type)
  if(text!=null)el.textContent=text
  if(cls)el.className=cls
  return el
}
function command(label,fn,cls='btn-sec'){
  const button=part('button',label,cls)
  button.type='button'
  button.onclick=async()=>{
    button.disabled=true
    try{await fn()}catch(err){alert(err.message)}finally{button.disabled=false}
  }
  return button
}
const stamp=at=>new Date(at).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'})
const euros=cents=>'€'+(cents/100).toFixed(2)
const cents=value=>value!==''&&value!=null&&Number.isFinite(+value)?Math.round(+value*100):null
const totals=f=>cents(f?.price)!=null&&cents(f?.delivery)!=null?cents(f.price)+cents(f.delivery):null
const price=value=>cents(value)==null?'—':euros(cents(value))
const responseName=d=>({yes:'Offer',alt:'Alternative',no:'Declined',email:'Email reply'})[d.choice]||'Reply'

async function quoteHistory(root,id,offset=0){
  if(id){
    const sheet=part('section')
    root.append(command('All quotes',()=>app.openHistory()),sheet)
    return comparison(sheet,id,true)
  }
  root.replaceChildren(part('h1','Quotes'),part('p','Loading quotes…'))
  try{
    const {rows}=await api('dashboard',{offset,summary:true})
    if(!root.isConnected)return
    root.lastChild.remove()
    for(const row of rows){
      const project=app.state.reqs.find(r=>r.approved===row.id)
      if(project?.archived||app.archivedHistory.some(x=>x.id===row.id))continue
      const btn=command(project?.title||row.spec.title,()=>{
        if(!project)return app.openHistory(row.id)
        project.view=3
        app.setState({page:'req',sel:project.id,drawer:null})
      },'rf-directory')
      const vendors=row.vendors||[]
      btn.append(part('small',[row.spec.code,stamp(row.created),vendors.length+' vendors',
        vendors.filter(v=>v.replied||v.answers?.length).length+' replied'].join(' · ')))
      root.append(btn)
    }
    if(!root.querySelector('button'))root.append(part('p','No submitted requests on this page.'))
    if(offset)root.append(command('Newer',()=>quoteHistory(root,null,offset-30)))
    if(rows.length===30)root.append(command('Older',()=>quoteHistory(root,null,offset+30)))
  }catch(e){root.append(part('p',e.message),command('Retry',()=>quoteHistory(root,null,offset)))}
}
function describeVendor(v,region){
  const thread=v.answers||[]
  // A later email may need review. A later structured decline supersedes an offer.
  const reply=thread.find(a=>a.response.choice!=='email')
  const d=reply?.response,f=d?.f
  const offered=['yes','alt'].includes(d?.choice)
  const total=offered?totals(f):null
  const expired=!!f?.valid&&f.valid<new Date().toISOString().slice(0,10)
  const reason=!offered?'':expired?'Expired':!f.valid?'Validity unknown':
    !d.shipping||d.destination!==region?'Shipping unconfirmed':d.choice==='alt'?'Alternative':
    total==null?'Incomplete price':thread[0]!==reply?'Review newer email':''
  const state=d?.shipping===false?'Cannot ship':d?.choice==='yes'?'As specified':d?responseName(d):v.state
  return {...v,thread,d,f,offered,total,reason,status:state,eligible:offered&&!reason}
}
function grid(headers,rows){
  const wrap=part('div',null,'rf-scroll')
  const table=part('table')
  const head=table.createTHead().insertRow()
  for(const label of headers)head.append(part('th',label))
  const body=table.createTBody()
  for(const cells of rows){
    const tr=body.insertRow()
    for(const value of cells)tr.insertCell().append(value instanceof Node?value:String(value??'—'))
  }
  wrap.append(table)
  return wrap
}
function requestAnswers(spec,vendors){
  const rows=spec.rows.map(([k,v],i)=>[k,v,...vendors.map(x=>x.f?.answers?.[i]||'—')])
  const terms=[
    ['Response',x=>x.status],['Items',x=>price(x.f?.price)],['Delivery',x=>price(x.f?.delivery)],
    ['Delivered total',x=>x.total==null?'—':euros(x.total)],['Working days',x=>x.f?.lead],
    ['Valid until',x=>x.f?.valid],['Shipping',x=>x.d?.shipping===true?'Confirmed to '+x.d.destination:x.d?.shipping===false?'Cannot ship':'—'],
    ['Alternative',x=>x.f?.alt],['Reason',x=>x.d?.reason],['Vendor notes',x=>x.f?.notes],
    ['Reference',x=>x.f?.ref],['Latest email',x=>x.thread.find(a=>a.response.choice==='email')?.response.text?.slice(0,320)]
  ]
  for(const [label,get] of terms){
    const values=vendors.map(get)
    if(values.some(t=>t&&t!=='—'))rows.push([label,'',...values])
  }
  return grid(['RFQ field','Requested',...vendors.map(v=>v.company)],rows)
}
async function downloadOffer(id,code){
  const {pdf}=await api('document',{id})
  const url=URL.createObjectURL(new Blob([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],{type:'application/octet-stream'}))
  const link=part('a')
  link.href=url
  link.download=code+'.pdf'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),2000)
}
function conversation(spec,v){
  const box=part('div',null,'rf-thread')
  box.append(part('h3','Communication · '+v.company),part('small',[v.address,v.state].filter(Boolean).join(' · ')))
  if(!v.thread.length)box.append(part('p','No replies yet.'))
  for(const a of v.thread){
    const d=a.response,f=d.f
    const event=part('article')
    event.append(part('strong',responseName(d)+' · '+stamp(a.at)))
    if(d.needsReview)event.append(part('p','Verify the sender before relying on this email.','rf-alert'))
    if(f){
      event.append(part('small',[f.company,f.name,f.email,f.ref].filter(Boolean).join(' · ')))
      if(f.price)event.append(part('p',[price(f.price)+' items',price(f.delivery)+' delivery',
        totals(f)!=null&&euros(totals(f))+' total',f.lead+' working days','Valid until '+f.valid].filter(Boolean).join(' · ')))
      if(d.shipping!=null)event.append(part('p',(d.shipping?'Ships to ':'Cannot ship to ')+d.destination))
      for(const value of [d.reason,f.alt,f.notes])if(value)event.append(part('p',value))
      if(f.answers?.some(Boolean)){
        const details=part('details')
        details.append(part('summary','Answers in this reply'))
        f.answers.forEach((value,i)=>{if(value)details.append(part('p',spec.rows[i][0]+' · '+value))})
        event.append(details)
      }
    }else{
      event.append(part('small',[d.from,d.subject].filter(Boolean).join(' · ')),part('p',d.text))
      if(d.attachments?.length)event.append(part('small','Attachments · '+d.attachments.join(', ')))
    }
    if(d.attached)event.append(command('Download quote PDF',()=>downloadOffer(a.id,spec.code)))
    box.append(event)
  }
  return box
}
async function comparison(root,id,legacy=false){
  if(!id){
    root.append(part('h2','Vendor responses'),part('p','No requests sent for this quote. Responses will appear here after submission.'))
    return
  }
  root.replaceChildren(part('p','Loading vendor responses…'))
  const refresh=()=>comparison(root,id,legacy)
  try{
    const {rows,used}=await api('dashboard',{requestId:id})
    if(!root.isConnected)return
    app.account.used=used
    const row=rows.find(x=>x.id===id)
    if(!row)throw Error('This request is unavailable. Check Archived or refresh.')
    const {spec}=row
    const vendors=(row.vendors||[]).map(v=>describeVendor(v,spec.region))
    const saved=app.shortlists.find(x=>x.request===id)
    const shortlist=new Set(vendors.filter(v=>saved?.targets.includes(v.id)).map(v=>v.id))
    const offers=vendors.filter(v=>v.eligible)
    const byCost=(a,b)=>a.total-b.total
    const byLead=(a,b)=>Number(a.f.lead)-Number(b.f.lead)
    const cheapest=offers.slice().sort(byCost)[0]
    const fastest=offers.filter(v=>+v.f?.lead>0).sort(byLead)[0]
    const replied=vendors.filter(v=>v.thread.length)
    const titlebar=part('div',null,'rf-head')
    const heading=part('div')
    heading.append(part('h2',legacy?spec.title:'Compare vendor responses'),part('small',
      [spec.code,spec.region,spec.due&&'Reply by '+spec.due,row.example&&'Fictional example',row.cancelled&&'Unsent requests cancelled',row.declined&&'Request declined'].filter(Boolean).join(' · ')))
    titlebar.append(heading,command('Refresh',refresh))
    if(legacy)titlebar.append(command('Archive quote',()=>{
      app.archivedHistory.push({id,title:spec.code+' · '+spec.title})
      app.openHistory()
    }))
    if(!row.cancelled&&!row.declined&&vendors.some(v=>['Sent to TrialAgents','Queued'].includes(v.state)))
      titlebar.append(command('Cancel unsent requests',async()=>{
        if(!confirm('Cancel all remaining unsent requests?'))return
        await api('cancel',{id})
        await refresh()
      }))
    const stats=part('div',null,'rf-stats')
    const stat=(label,value,note)=>{
      const card=part('div')
      card.append(part('small',label),part('strong',value),part('small',note))
      stats.append(card)
    }
    stat('Requested vendors',vendors.length,replied.length+' replied')
    stat('Current offers',offers.length,vendors.filter(v=>v.offered&&!v.eligible).length+' other offers')
    stat('Lowest delivered total',cheapest?euros(cheapest.total):'—',cheapest?.company||'No comparable offers')
    stat('Shortest lead time',fastest?fastest.f.lead+' working days':'—',fastest?.company||'No confirmed lead time')
    const tools=part('div',null,'rf-tools')
    const search=part('input')
    search.type='search'
    search.placeholder='Find a vendor'
    search.setAttribute('aria-label','Find a vendor')
    const select=(name,labels)=>{
      const el=part('select')
      el.setAttribute('aria-label',name)
      for(const label of labels)el.add(new Option(label,label))
      return el
    }
    const filters={'All vendors':()=>true,'Offers':v=>v.offered,'Replied':v=>v.thread.length,
      'Awaiting reply':v=>!v.thread.length&&!!v.receipt,'Pending':v=>['Queued','Sent to TrialAgents','Awaiting checks'].includes(v.state),
      'Not sent':v=>/not sent|failed|cancelled|duplicate|contact needed|skipped/i.test(v.state),
      'Shortlist':v=>shortlist.has(v.id)}
    const filter=select('Filter vendors',Object.keys(filters))
    const sort=select('Sort vendors',['Vendor name','Lowest total','Shortest lead','Latest reply'])
    const toggle=command('Compare',()=>{comparing=!comparing;render()})
    tools.append(search,filter,sort,toggle)
    const table=part('div',null,'rf-list')
    const matrix=part('div',null,'rf-matrix')
    const note=part('small','Select up to four vendors to save a shortlist and compare their answers. A dash means no answer was recorded.')
    root.replaceChildren(titlebar,stats,tools,note,matrix,table)
    let comparing=false
    const expanded=new Set()
    function render(){
      toggle.textContent=comparing?'Close comparison':'Compare ('+shortlist.size+')'
      toggle.disabled=shortlist.size<2
      matrix.replaceChildren()
      if(comparing){
        const selected=vendors.filter(v=>shortlist.has(v.id))
        matrix.append(part('h3','Shortlisted offers'),requestAnswers(spec,selected))
      }
      const list=vendors.filter(v=>filters[filter.value](v)&&[v.company,v.address].join(' ').toLowerCase().includes(search.value.trim().toLowerCase()))
      if(sort.selectedIndex===1)list.sort((a,b)=>Number(b.eligible)-Number(a.eligible)||(a.total??Infinity)-(b.total??Infinity))
      if(sort.selectedIndex===2)list.sort((a,b)=>Number(b.eligible)-Number(a.eligible)||(a.f?.lead??Infinity)-(b.f?.lead??Infinity))
      if(sort.selectedIndex===3)list.sort((a,b)=>Date.parse(b.thread[0]?.at||'1970-01-01')-Date.parse(a.thread[0]?.at||'1970-01-01'))
      const header=part('div',null,'rf-line rf-labels')
      for(const label of ['Vendor','Status','Delivered total','Lead time','Valid until','Last reply','Details'])header.append(part('span',label))
      table.replaceChildren(header)
      if(!list.length)table.append(part('p','No vendors match this view.'))
      for(const v of list){
        const line=part('div',null,'rf-line')
        const who=part('label')
        const box=part('input')
        box.type='checkbox'
        box.checked=shortlist.has(v.id)
        box.disabled=!box.checked&&shortlist.size>=4
        box.setAttribute('aria-label','Shortlist '+v.company)
        box.onchange=()=>{
          if(box.checked)shortlist.add(v.id)
          else shortlist.delete(v.id)
          if(shortlist.size<2)comparing=false
          app.shortlists=app.shortlists.filter(x=>x.request!==id)
          if(shortlist.size)app.shortlists.push({request:id,targets:[...shortlist]})
          app.changed()
          render()
        }
        const identity=part('div')
        identity.append(part('strong',v.company),part('small',v.address||'No inbox'))
        who.append(box,identity)
        const state=part('div')
        state.append(part('span',v.status,'rf-pill '+(v.eligible?'rf-good':v.reason||/not sent|failed|cannot|declined/i.test(v.status)?'rf-warn':'')))
        if(v.thread.length&&v.state!==v.status&&v.state==='Email received')state.append(part('small',v.state))
        if(v.reason&&v.reason!==v.status)state.append(part('small',v.reason))
        if(v.thread[0]?.response.needsReview)state.append(part('small','Verify sender','rf-alert'))
        const total=part('div')
        total.append(part('strong',v.total==null?'—':euros(v.total)))
        if(v.total!=null)total.append(part('small',price(v.f.price)+' + '+price(v.f.delivery)+' delivery'))
        const lead=part('div',v.f?.lead?v.f.lead+' working days':'—')
        const valid=part('div',v.f?.valid||'—')
        const last=part('div',v.thread.length?stamp(v.thread[0].at):'—')
        if(v.thread.length)last.append(part('small',v.thread.length===1?'1 reply':v.thread.length+' replies'))
        for(const [cell,label] of [[total,'Delivered total'],[lead,'Lead time'],[valid,'Valid until'],[last,'Last reply']])cell.dataset.label=label
        const details=part('div',null,'rf-details')
        const open=command('View',()=>{
          if(expanded.has(v.id))expanded.delete(v.id)
          else expanded.add(v.id)
          reveal()
        },'link-action')
        function reveal(){
          const active=expanded.has(v.id)
          open.textContent=active?'Hide details':'View details'
          open.setAttribute('aria-expanded',String(active))
          details.hidden=!active
          if(active&&!details.childElementCount)details.append(part('h3','RFQ answers · '+v.company),requestAnswers(spec,[v]),conversation(spec,v))
        }
        reveal()
        line.append(who,state,total,lead,valid,last,open)
        table.append(line,details)
      }
    }
    search.oninput=filter.onchange=sort.onchange=render
    render()
    root.append(part('small','Totals include items and delivery. Highlights use current, shipping-confirmed offers in EUR. Alternatives, expired offers and offers with newer emails require review. Shortlisting does not contact vendors or place an order.'))
  }catch(e){root.replaceChildren(part('p',e.message),command('Retry',refresh))}
}

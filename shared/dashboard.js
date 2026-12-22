// Quote history is a directory. Step 3 always reads one buyer-owned request.
function part(type,text,cls){
  const el=document.createElement(type)
  if(text!=null)el.textContent=text
  if(cls)el.className=cls
  return el
}
/* web:start */
const tell=message=>alert(message)
const sure=async message=>confirm(message)
/* web:end */
function command(label,fn,cls='btn-sec'){
  const button=part('button',label,cls)
  button.type='button'
  button.onclick=async()=>{
    button.disabled=true
    try{await fn()}catch(err){tell(err.message)}finally{button.disabled=false}
  }
  return button
}
const stamp=at=>new Date(at).toLocaleString('en-GB',{dateStyle:'medium',timeStyle:'short'})
const euros=cents=>'€'+(cents/100).toFixed(2)
const cents=value=>value!==''&&value!=null&&Number.isFinite(+value)?Math.round(+value*100):null
const totals=f=>cents(f?.price)!=null&&cents(f?.delivery)!=null?cents(f.price)+cents(f.delivery):null
const price=value=>cents(value)==null?'—':euros(cents(value))
const responseName=d=>({yes:'Offer',alt:'Alternative',no:'Declined',email:'Email reply',message:'Message'})[d.choice]||'Reply'

async function quoteHistory(root,id,offset=0){
  if(id){
    const sheet=part('section')
    root.append(sheet)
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
  const reply=thread.find(a=>['yes','no','alt'].includes(a.response.choice))
  const d=reply?.response,f=d?.f
  const offered=['yes','alt'].includes(d?.choice)
  const total=offered?totals(f):null
  const expired=!!f?.valid&&f.valid<new Date().toISOString().slice(0,10)
  const reason=!offered?'':expired?'Expired':!f.valid?'Validity unknown':
    !d.shipping||d.destination!==region?'Shipping unconfirmed':d.choice==='alt'?'Alternative':
    total==null?'Incomplete price':thread[0]!==reply?'Review newer message':''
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
    ['Reference',x=>x.f?.ref],['Latest message',x=>x.thread.find(a=>['email','message'].includes(a.response.choice))?.response.text?.slice(0,320)]
  ]
  for(const [label,get] of terms){
    const values=vendors.map(get)
    if(values.some(t=>t&&t!=='—'))rows.push([label,'',...values])
  }
  return grid(['RFQ field','Requested',...vendors.map(v=>v.company)],rows)
}
/* web:start */
async function downloadOffer(id,code){
  const {pdf}=await api('document',{id})
  const url=URL.createObjectURL(new Blob([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],{type:'application/octet-stream'}))
  const link=part('a')
  link.href=url
  link.download=code+'.pdf'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),2000)
}
/* web:end */
function vendorWebsite(domain,fallback){
  let host=String(domain||'').trim().toLowerCase()
  if(!host&&fallback)try{host=new URL(fallback).hostname}catch{}
  if(!/^[a-z0-9.-]+\.[a-z]{2,}$/.test(host))return part('small','Website unavailable')
  if(host.endsWith('.example'))return part('small',host)
  const a=part('a',host.replace(/^www\./,'')+' ↗','rf-site')
  a.href='https://'+host
  a.target='_blank'
  a.rel='noopener noreferrer'
  return a
}
const draftsByTarget=new Map()
function followupComposer(v,id,mailReady){
  const area=part('div',null,'rf-compose')
  const field=part('textarea')
  field.dataset.target=v.id
  field.placeholder='Write a follow-up about this quote'
  field.setAttribute('aria-label','Message to '+v.company)
  field.maxLength=3000
  field.rows=3
  const draft=draftsByTarget.get(v.id)||{message:'',id:crypto.randomUUID()}
  field.value=draft.message
  const status=part('small','Only '+v.company+' will receive this message. Leave out personal and confidential details.')
  status.setAttribute('role','status')
  const send=command('Send follow-up',async()=>{
    if(draft.pending||!mailReady||!field.value.trim()||!await sure('Send this follow-up email to '+v.company+'?'))return
    field.disabled=draft.pending=true
    const message=draft.message
    try{
      const result=await api('followup',{id:draft.id,target:v.id,requestId:id,message,confirm:true})
      if(result.limit)throw Error('followup_limit')
      draftsByTarget.delete(v.id)
      draft.id=crypto.randomUUID()
      draft.message=field.value=''
      status.textContent='Follow-up '+result.state+'.'
      const event=outgoingEvent({at:new Date(),kind:'followup',text:result.text,state:result.state})
      area.after(event)
    }catch(e){
      status.textContent=e.message==='followup_limit'?'Five follow-ups have been sent to this recipient in 24 hours. Try again later.':'Sending could not be confirmed. Check the thread before retrying.'
    }finally{
      field.disabled=draft.pending=false
      setTimeout(sync,0)
    }
  },'btn-primary')
  const sync=()=>{send.disabled=!mailReady||!!draft.pending||!field.value.trim()}
  field.oninput=()=>{
    draft.message=field.value
    draft.id=crypto.randomUUID()
    draftsByTarget.set(v.id,draft)
    sync()
  }
  sync()
  if(!mailReady)status.textContent='Email delivery is currently unavailable.'
  area.append(field,status)
  if(app.followupNote)area.append(part('small',app.followupNote(v)))
  area.append(send)
  return area
}
function outgoingEvent(item){
  const event=part('article',null,'rf-outgoing')
  const label=item.kind==='vendor'?'Original request':'Follow-up'
  event.append(part('strong','You · '+label+' · '+item.state+' · '+stamp(item.at)))
  if(item.subject)event.append(part('small',item.subject))
  event.append(part('p',item.text))
  return event
}
function conversation(row,v,mailReady){
  const {spec}=row
  const box=part('div',null,'rf-thread')
  box.append(part('h3','Communication · '+v.company))
  if(v.canFollow&&!row.example)box.append(followupComposer(v,row.id,mailReady))
  else if(!row.example)box.append(part('small','Follow-up is unavailable for this recipient.'))
  const outgoing=v.outgoing||[]
  if(!v.thread.length&&!outgoing.length)box.append(part('p','No messages yet.'))
  const events=[...v.thread,...outgoing].sort((a,b)=>Date.parse(b.at)-Date.parse(a.at))
  for(const a of events){
    if(a.kind){box.append(outgoingEvent(a));continue}
    const d=a.response,f=d.f
    const event=part('article')
    event.append(part('strong',v.company+' · '+responseName(d)+' · '+stamp(a.at)))
    if(d.needsReview)event.append(part('p','Verify the sender before relying on this email.','rf-alert'))
    if(f){
      event.append(part('small',[f.company,f.name,f.ref].filter(Boolean).join(' · ')))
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
      event.append(part('small',d.subject||''),part('p',d.text))
      if(d.attachments?.length)event.append(part('small','Attachments · '+d.attachments.join(', ')))
    }
    if(d.attached)event.append(command('Download quote PDF',()=>downloadOffer(a.id,spec.code)))
    box.append(event)
  }
  return box
}
/* web:start */
// The shared proxy strips query parameters. Use the same signed-in POST as
// dashboard reads and parse only the server's single-line SSE marker frames.
function watchQuote(root,id,onMarker,unavailable){
  let current,retry,delay=1000
  function pause(){
    clearTimeout(retry)
    current?.abort()
    current=null
  }
  function dispose(){
    pause()
    observer.disconnect()
    document.removeEventListener('visibilitychange',resume)
    window.removeEventListener('pagehide',pause)
    window.removeEventListener('pageshow',resume)
  }
  function resume(){
    if(!root.isConnected)return dispose()
    if(document.hidden)return pause()
    if(!current)void stream()
  }
  async function stream(){
    clearTimeout(retry)
    const controller=current=new AbortController()
    const {signal}=controller
    let timeout
    const arm=()=>{
      clearTimeout(timeout)
      timeout=setTimeout(()=>controller.abort(),50000)
    }
    try{
      arm()
      const response=await fetch('/lab-api',{method:'POST',credentials:'same-origin',signal,
        headers:{'Content-Type':'application/json','Accept':'text/event-stream'},
        body:JSON.stringify({action:'quoteEvents',requestId:id})})
      if(response.status===401){dispose();location.replace('/');return}
      if([400,403].includes(response.status)){dispose();unavailable();return}
      if(!response.ok||!response.headers.get('content-type')?.startsWith('text/event-stream'))return
      const reader=response.body.getReader(),decoder=new TextDecoder()
      let buffer=''
      while(!signal.aborted){
        const {value,done}=await reader.read()
        if(done||signal.aborted)break
        arm()
        buffer+=decoder.decode(value,{stream:true})
        const frames=buffer.split('\n\n')
        buffer=frames.pop()
        for(const frame of frames){
          if(!frame.startsWith('data: '))continue
          const marker=frame.slice(6)
          if(marker==='unavailable'){dispose();unavailable();return}
          delay=1000
          onMarker(marker)
        }
      }
    }catch{ /* A new stream sends the current marker after a disconnect. */ }
    finally{
      clearTimeout(timeout)
      if(current===controller){
        current=null
        retry=setTimeout(resume,delay)
        delay=Math.min(30000,delay*2)
      }
    }
  }
  const observer=new MutationObserver(()=>{if(!root.isConnected)dispose()})
  observer.observe(view,{childList:true,subtree:true})
  document.addEventListener('visibilitychange',resume)
  window.addEventListener('pagehide',pause)
  window.addEventListener('pageshow',resume)
  resume()
  return dispose
}
/* web:end */
async function comparison(root,id,legacy=false,expanded=new Set()){
  if(!id){
    root.append(part('h2','Vendor responses'),part('p','No requests sent for this quote. Responses will appear here after submission.'))
    return
  }
  root.replaceChildren(part('p','Loading vendor responses…'))
  let previous,controls,timer,watch,dirty=false,reading=false
  const active=()=>root.isConnected&&root.refreshQuote===refresh
  const unavailable=()=>{
    if(!active())return
    watch?.()
    root.refreshQuote=null
    root.replaceChildren(part('p','This request is unavailable. Check Archived quotes.'))
  }
  function changed(marker){
    if(!active()||marker===previous)return
    dirty=true
    clearTimeout(timer)
    timer=setTimeout(refresh,150)
  }
  async function refresh(){
    if(!active())return
    if(reading){dirty=true;return}
    clearTimeout(timer)
    dirty=false
    reading=true
    try{
      const {rows,used,mailReady}=await api('dashboard',{requestId:id})
      if(!active())return
      app.account.used=used
      const row=rows.find(x=>x.id===id)
      if(!row)return unavailable()
      const version=row.revision
      if(row.vendors?.some(v=>draftsByTarget.get(v.id)?.pending)){
        timer=setTimeout(refresh,1500)
        return
      }
      if(previous&&previous===version)return
      const field=root.querySelector('textarea:focus')
      const cursor=field&&[field.selectionStart,field.selectionEnd]
      draw(row,mailReady,controls?.())
      previous=version
      watch??=watchQuote(root,id,changed,unavailable)
      if(field){
        const next=[...root.querySelectorAll('textarea')].find(el=>el.dataset.target===field.dataset.target)
        next?.focus({preventScroll:true})
        next?.setSelectionRange(...cursor)
      }
    }catch(e){
      if(!active())return
      if(!previous)root.replaceChildren(part('p',e.message),command('Retry',refresh))
      else timer=setTimeout(refresh,5000)
    }finally{
      reading=false
      if(dirty&&active()){clearTimeout(timer);timer=setTimeout(refresh,150)}
    }
  }
  root.refreshQuote=refresh
  function draw(row,mailReady,prior){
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
      'Select up to four vendors to save a shortlist and compare their answers. A dash means no answer was recorded.'))
    if(row.cancelled||row.declined)heading.append(part('small',row.cancelled?'Unsent requests cancelled':'Request declined'))
    titlebar.append(heading)
    if(legacy)titlebar.append(command('Archive quote',()=>app.confirmArchive(spec.title,()=>{
      app.archivedHistory.push({id,title:spec.code+' · '+spec.title})
      app.openHistory()
    })))
    if(!row.cancelled&&!row.declined&&vendors.some(v=>['Sent to TrialAgents','Queued'].includes(v.state)))
      titlebar.append(command('Cancel unsent requests',async()=>{
        if(!await sure('Cancel all remaining unsent requests?'))return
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
    const focused=prior?.focus
    root.replaceChildren(titlebar,stats,tools,matrix,table)
    let comparing=!!prior?.comparing&&shortlist.size>=2
    if(prior){
      search.value=prior.query
      filter.value=prior.filter
      sort.value=prior.sort
      if(focused)tools.querySelector(focused)?.focus({preventScroll:true})
    }
    controls=()=>({query:search.value,filter:filter.value,sort:sort.value,comparing,
      focus:document.activeElement===search?'input':document.activeElement===filter?'select:first-of-type':document.activeElement===sort?'select:last-of-type':null})
    function render(){
      toggle.textContent=comparing?'Close comparison':'Compare ('+shortlist.size+')'
      toggle.disabled=shortlist.size<2
      matrix.replaceChildren()
      if(comparing){
        const selected=vendors.filter(v=>shortlist.has(v.id))
        matrix.append(part('h3','Shortlisted offers'),requestAnswers(spec,selected))
      }
      const list=vendors.filter(v=>filters[filter.value](v)&&[v.company,v.domain].join(' ').toLowerCase().includes(search.value.trim().toLowerCase()))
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
        identity.append(part('strong',v.company),vendorWebsite(v.domain))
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
          if(active&&!details.childElementCount)details.append(part('h3','RFQ answers · '+v.company),requestAnswers(spec,[v]),conversation(row,v,mailReady))
        }
        reveal()
        const actions=part('div',null,'rf-actions')
        actions.append(open)
        if(v.canFollow&&!row.example)actions.append(command('Follow up',()=>{
          expanded.add(v.id)
          reveal()
          details.querySelector('textarea')?.focus()
        },'link-action'))
        line.append(who,state,total,lead,valid,last,actions)
        table.append(line,details)
      }
    }
    search.oninput=filter.onchange=sort.onchange=render
    render()
    root.append(part('small','Totals include items and delivery. Highlights use current, shipping-confirmed offers in EUR. Alternatives, expired offers and offers with newer messages require review. Shortlisting does not contact vendors or place an order.'))
  }
  return refresh()
}

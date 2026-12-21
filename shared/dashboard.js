function showLabExample(){
  const dialog=document.createElement('dialog')
  dialog.className='example-dialog'
  dialog.setAttribute('aria-labelledby','example-title')
  const close=document.createElement('button')
  close.type='button'
  close.className='btn-sec'
  close.style.float='right'
  close.textContent='Close'
  close.onclick=()=>dialog.close()
  const content=document.createElement('div')
  renderLabExample(content,labExample)
  dialog.append(close,content)
  dialog.onclose=()=>dialog.remove()
  document.body.append(dialog)
  dialog.showModal()
}
async function quotes(offset=0,focusId){
  app.historyOpen=true
  app.changed()
  const dialog=document.createElement('dialog')
  dialog.className='history'
  dialog.style.width='min(920px,94vw)'
  const tag=(type,text,cls)=>{
    const el=document.createElement(type)
    el.textContent=text
    if(cls)el.className=cls
    return el
  }
  const action=(text,handler)=>{
    const btn=tag('button',text,'btn-sec')
    btn.onclick=async()=>{btn.disabled=true;try{await handler()}catch(e){alert(e.message)}finally{btn.disabled=false}}
    return btn
  }
  const close=action('Close',()=>dialog.close())
  close.style.float='right'
  dialog.append(close,tag('h2','Quotes'),action('LAB-101 · Example quote',showLabExample),tag('p','Refreshing your quotes…'))
  document.body.append(dialog)
  dialog.onclose=()=>{
    dialog.remove()
    if(!document.querySelector('dialog.history[open]')){
      app.historyOpen=false
      if(location.hash==='#quotes')history.replaceState(null,'',location.pathname+location.search)
      app.changed()
    }
  }
  dialog.showModal()
  const reload=async n=>{dialog.close();await quotes(n,focusId)}
  try{
    const {rows,used}=await api('dashboard',{offset})
    app.account.used=used
    dialog.lastChild.remove()
    dialog.append(action('Refresh',()=>reload(offset)))
    if(!rows.length)dialog.append(tag('p','No requests yet.'))
    for(const [index,row] of rows.entries()){
      const section=tag('details','')
      section.open=focusId?row.id===focusId:index===0
      const {spec,vendors}=row
      section.append(tag('summary',spec.code+' · '+spec.title+' · '+new Date(row.created).toLocaleDateString()))
      const answers=vendors.filter(v=>v.answers?.length)
      const sent=vendors.filter(v=>v.receipt).length
      const status=row.cancelled?'Cancelled':row.declined?'Not sent':sent?sent+' sent to vendors':
        vendors.some(v=>v.state==='Sent to TrialAgents')?'Sent to TrialAgents':vendors.some(v=>v.state==='Queued')?'Queued for delivery':vendors.every(v=>v.state.startsWith('Not sent')||v.state==='Duplicate contact')?'Not sent':'Check delivery'
      section.append(tag('p',spec.buyer+' · '+spec.region+' · '+status+' · '+answers.length+' replied'))
      const info=tag('details','')
      info.append(tag('summary','Request details'),tag('p',spec.rows.map(pair=>pair.join(' · ')).join('\n')))
      section.append(info)
      if(!row.cancelled&&!row.declined&&vendors.some(v=>['Sent to TrialAgents','Queued'].includes(v.state)))section.append(action('Cancel unsent requests',async()=>{
        if(confirm('Cancel all remaining unsent requests?')){
          await api('cancel',{id:row.id})
          await reload(offset)
        }
      }))
      for(const v of vendors.sort((a,b)=>Number(!!b.answers)-Number(!!a.answers))){
        const box=tag('div','')
        box.append(tag('strong',v.company),tag('span',' · '+[v.address,v.state].filter(Boolean).join(' · ')))
        for(const a of v.answers||[]){
          const d=a.response,f=d.f
          const detail=tag('details','')
          const price=f?.price?' · €'+((Math.round(+f.price*100)+Math.round(+f.delivery*100))/100).toFixed(2)+' delivered · '+f.lead+' working days':''
          detail.append(tag('summary',new Date(a.at).toLocaleString()+price+(d.reason?' · '+d.reason:'')))
          detail.append(tag('p',f?[f.company,f.name,f.email,d.shipping===true?'Shipping confirmed to '+d.destination:d.shipping===false?'Cannot ship to '+d.destination:'',f.alt,f.price&&('Items €'+f.price+' · Delivery €'+f.delivery+' · Valid until '+f.valid),f.ref,f.notes].filter(Boolean).join('\n'):
            [d.needsReview?'Check sender identity before relying on this reply.':'Email reply',d.from,d.subject,d.text,...(d.attachments||[])].join('\n')))
          if(d.attached)detail.append(action('Download quote PDF',async()=>{
            const {pdf}=await api('document',{id:a.id})
            const url=URL.createObjectURL(new Blob([Uint8Array.from(atob(pdf),c=>c.charCodeAt(0))],{type:'application/octet-stream'}))
            const link=tag('a','')
            link.href=url
            link.download=spec.code+'.pdf'
            link.click()
            setTimeout(()=>URL.revokeObjectURL(url),2000)
          }))
          box.append(detail)
        }
        section.append(box)
      }
      dialog.append(section)
    }
    if(offset)dialog.append(action('Newer',()=>reload(offset-30)))
    if(rows.length===30)dialog.append(action('Older',()=>reload(offset+30)))
  }catch(e){dialog.append(tag('p',e.message))}
}

// One self-contained, read-only quote for web and MCP. Only the preview is editable.
function renderLabExample(container,example,state={},onStep){
  const el=(tag,text,cls)=>{
    const node=document.createElement(tag)
    if(text!=null)node.textContent=String(text)
    if(cls)node.className=cls
    return node
  }
  const button=(text,action,cls)=>{
    const b=el('button',text,cls)
    b.type='button'
    b.onclick=action
    return b
  }
  const {vendors,quantity,pack,destination,specification}=example
  const titles=['Product details','Vendors & prices','Quotes']
  const money=n=>n==null?'Unknown':'€'+n
  const total=v=>v.items+v.delivery
  const lowest=vendors.reduce((a,b)=>total(a)<total(b)?a:b)
  const fastest=vendors.reduce((a,b)=>a.workingDays<b.workingDays?a:b)
  state.selected??=new Set(vendors.filter(v=>v.selected).map(v=>v.name))
  const root=el('section',null,'lab-example')
  root.setAttribute('aria-label',example.code+' · Example quote')
  const heading=el('h1',example.title)
  const nav=el('nav',null,'ex-steps')
  nav.setAttribute('aria-label','Example steps')
  const body=el('section',null,'ex-body')
  const footer=el('div',null,'ex-footer')
  root.append(el('div',example.code+'  /  Completed example','ex-kicker'),heading,
    el('p',example.notice,'ex-notice'),nav,body,footer)
  function fields(parent,title,entries){
    const block=el('section',null,'ex-block'),grid=el('dl')
    block.append(el('h3',title),grid)
    for(const [key,value] of Object.entries(entries)){
      const pair=el('div')
      pair.append(el('dt',key),el('dd',value))
      grid.append(pair)
    }
    parent.append(block)
  }
  function table(headers,rows){
    const wrapper=el('div',null,'ex-table')
    wrapper.tabIndex=0
    wrapper.setAttribute('role','region')
    wrapper.setAttribute('aria-label',titles[state.step-1])
    const t=el('table'),head=el('thead'),line=el('tr'),list=el('tbody')
    for(const label of headers){
      const th=el('th',label)
      th.scope='col'
      line.append(th)
    }
    head.append(line)
    for(const row of rows){
      const tr=el('tr')
      row.forEach((value,i)=>{
        const cell=el(i?'td':'th')
        if(!i)cell.scope='row'
        else cell.setAttribute('data-label',headers[i])
        cell.append(value)
        tr.append(cell)
      })
      list.append(tr)
    }
    t.append(head,list)
    wrapper.append(t)
    body.append(wrapper)
  }
  function details(){
    fields(body,'Product',{'Category':example.category,'Product type':example.product,...specification})
    fields(body,'Quantity & delivery',{'Quantity':quantity,'Pack size':pack,'Ship to':destination,
      'Delivery by':example.deliveryBy,'Respond by':example.replyBy,'Sender':'Anonymous buyer'})
    body.append(el('h3','Comment'),el('p',example.comment))
  }
  function listings(){
    const preview=el('section',null,'ex-block'),recipients=el('p')
    recipients.setAttribute('aria-live','polite')
    function update(){
      const names=vendors.filter(v=>state.selected.has(v.name)).map(v=>v.name)
      recipients.textContent=names.length?'To '+names.join(', ')+' · Buyer identity hidden':'Select a vendor to preview the request.'
    }
    body.append(el('p','Checked '+example.checked+' · Listed prices for '+quantity+' · '+pack))
    table(['Vendor','Product reference','Listed price','Company inbox','Source'],vendors.map(v=>{
      const label=el('label'),input=el('input')
      input.type='checkbox'
      input.checked=state.selected.has(v.name)
      input.onchange=()=>{
        if(input.checked)state.selected.add(v.name)
        else state.selected.delete(v.name)
        update()
      }
      label.append(input,' '+v.name)
      const product=el('span',v.sku)
      product.append(el('small',example.title))
      return [label,product,v.listed==null?'Quote only':money(v.listed),v.contact,v.source]
    }))
    update()
    preview.append(el('h3','Anonymous request preview'),recipients,
      el('p','Please quote '+quantity+' of '+example.title+' ('+pack+') for delivery to '+destination+' by '+example.deliveryBy+'.'),
      el('p',Object.values(specification).join(' · ')),
      el('p',example.comment+' Please reply by '+example.replyBy+'.'),
      el('small','Change recipients to preview the message. The three recorded replies stay unchanged.'))
    body.append(preview)
  }
  function replies(){
    fields(body,'Quote comparison',{'Lowest delivered cost':lowest.name+' · '+money(total(lowest)),
      'Fastest delivery':fastest.name+' · '+fastest.workingDays+' working days',
      'Responses':vendors.length+' of '+vendors.length+' received'})
    body.append(el('p',example.submitted+' · Anonymous request approved · '+quantity+' · '+destination+' · EUR, excluding VAT'))
    table(['Vendor','Items','Delivery','Delivered','Working days','Valid until'],vendors.map(v=>
      [v.name,money(v.items),money(v.delivery),money(total(v)),String(v.workingDays),v.valid]))
    body.append(el('h3','Vendor replies'))
    for(const v of vendors){
      const reply=el('details'),summary=el('summary',v.name+' · '+v.reference+' · '+v.received)
      reply.open=v===lowest
      reply.append(summary,el('p',v.reply),el('small',v.sku+' · '+quantity+' · '+pack+' · Shipping confirmed'))
      body.append(reply)
    }
  }
  function show(step,move=false){
    state.step=step
    const steps=titles.map((title,i)=>{
      const b=button((i+1)+'. '+title,()=>show(i+1,true))
      b.setAttribute('aria-current',step===i+1?'step':'false')
      b.append(el('small',['Finalized','3 vendors checked','3 replies'][i]))
      return b
    })
    nav.replaceChildren(...steps)
    body.replaceChildren(el('h2',titles[step-1]))
    const render=[details,listings,replies][step-1]
    render()
    footer.replaceChildren()
    if(step>1)footer.append(button('← '+titles[step-2],()=>show(step-1,true)))
    if(step<3)footer.append(button(titles[step]+' →',()=>show(step+1,true),'ex-next'))
    if(move){
      onStep?.(step)
      steps[step-1].focus({preventScroll:true})
      root.scrollIntoView({block:'start'})
    }
  }
  show(state.step||1)
  container.replaceChildren(root)
}

// Compiled into both the signed-in buyer UI and the isolated MCP example.
// This component has no transport. Only the local preview selection is mutable.
function renderLabExample(container,example){
  const element=(tag,text)=>{
    const node=document.createElement(tag)
    if(text!=null)node.textContent=text
    return node
  }
  const money=n=>n==null?'Unknown':'€'+n
  const root=element('section')
  root.className='lab-example'
  const heading=element('h2',example.code+' · '+example.title)
  heading.id='example-title'
  const scroll=element('div')
  scroll.className='example-table'
  scroll.tabIndex=0
  scroll.setAttribute('role','region')
  scroll.setAttribute('aria-label','Example quotes in euros')
  const table=element('table')
  const header=element('tr')
  for(const name of ['Vendor','Listed','Items','Delivery','Delivered','Working days']){
    const th=element('th',name)
    th.scope='col'
    header.append(th)
  }
  const head=element('thead'),body=element('tbody')
  head.append(header)
  table.append(head,body)
  scroll.append(table)
  const choices=[],preview=element('p')
  preview.setAttribute('aria-live','polite')
  const details=example.quantity+' · '+example.destination
  function update(){
    const names=choices.filter(x=>x.input.checked).map(x=>x.name)
    preview.textContent=names.length
      ? 'To '+names.join(', ')+' · '+example.title+' · '+details+' · Buyer identity hidden'
      : 'Select a vendor to preview an anonymous request.'
  }
  for(const v of example.vendors){
    const tr=element('tr'),cell=element('th'),label=element('label'),input=element('input')
    cell.scope='row'
    input.type='checkbox'
    input.checked=v.selected
    input.onchange=update
    choices.push({name:v.name,input})
    label.append(input,' '+v.name)
    cell.append(label,element('small',v.contact||'Contact unknown'),element('small',v.source))
    const total=v.delivery==null?null:v.items+v.delivery
    tr.append(cell,...[money(v.listed),money(v.items),money(v.delivery),money(total),v.workingDays].map(x=>element('td',x)))
    body.append(tr)
  }
  update()
  root.append(heading,element('p',details),element('p',example.notice),scroll,
    element('h3','Anonymous request preview'),preview)
  container.replaceChildren(root)
}

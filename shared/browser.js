'use strict'
const view=document.querySelector('#view')
const source=document.querySelector('#canvas')
const read=(obj,key)=>key.split('.').reduce((value,k)=>value?.[k],obj)
function bind(node,data){
  if(node.nodeType===3){
    node.data=node.data.replace(/{{([\w.]+)}}/g,(_,key)=>read(data,key)??'')
    return
  }
  if(node instanceof HTMLTemplateElement){
    const {if:test,for:list}=node.dataset
    const values=list?read(data,list):read(data,test)?[data]:[]
    for(const entry of values||[]){
      const child=node.content.cloneNode(true)
      bind(child,list?{...data,[node.getAttribute('as')]:entry}:data)
      node.before(child)
    }
    node.remove()
    return
  }
  for(const attr of [...(node.attributes||[])]){
    const match=/^{{([\w.]+)}}$/.exec(attr.value)
    if(!match)continue
    const value=read(data,match[1])
    const name=attr.name
    node.removeAttribute(name)
    if(name.startsWith('on')){
      if(['sendSupport','sendInvite','contactSales','toggleAnonDefault','sendFollowup'].includes(match[1]))node.disabled=true
      else if(typeof value==='function'){
        const typing=name==='onchange'&&node.type!=='checkbox'
        node.addEventListener(typing?'input':name.slice(2),event=>{
          if(typing)app.editing=true
          try{value(event)}finally{app.editing=false}
        })
      }
    }else if(['disabled','checked','readonly'].includes(name))node.toggleAttribute(name,!!value)
    else if(value!=null)node.setAttribute(name,String(value))
  }
  for(const child of [...node.childNodes])bind(child,data)
}
async function api(action,args={}){
  const res=await fetch('/lab-api',{method:'POST',credentials:'omit',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...args})})
  if(!res.ok)throw Error(res.status===400?'Check the item and supplied fields.':'Lab is temporarily unavailable. Please retry.')
  return res.json()
}
class DCLogic{
  setState(patch){
    Object.assign(this.state,patch)
    if(!this.editing)this.draw()
  }
}
/* CANVAS */

const ids=['antibodies','peptides','proteins','dna','cells','enzymes','assay_kits','consumables','rna']
const title=k=>k.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())
const link=url=>/^https:\/\/[^/@\s]+(\/|$)/i.test(url||'')?url:''
function seller(v,r){
  const price=v.evidence.find(x=>x.kind==='price'&&r.catalogId&&x.sku===r.catalogId)
  const contact=v.evidence.find(x=>x.kind==='contact')
  const url=link(contact?.url||v.contact_url)
  return {id:v.vendor_id,name:v.display_name,country:v.domain||'Check identity',contact:url,
    channel:url?(contact?'Contact':'Contact lead'):'Check in chat',
    source:link(price?.url),note:price?price.checked_at.slice(0,10)+' · '+price.country+' · tax '+price.tax:'Check in chat',
    l:{[r.choice.id]:['Listed',price?price.variant+' · '+price.pack:r.choice.name,price?.sku||'Verify in chat',price?price.currency+' '+price.amount:null]}}
}
class Workspace extends Component{
  async start(){
    const {menu,groups}=await api('menu')
    this.menu=menu
    this.groups=groups
    this.P.push({...this.P[3],name:'RNA',blurb:'RNA oligonucleotides, mRNA and RNA ladders'})
    Object.assign(this.P[3],{name:'DNA',blurb:'Oligonucleotides, plasmids and DNA fragments'})
    this.draw()
  }
  async choose(req,p){
    try{
      const form=await api('form',{pid:p.product_id})
      const kinds=form.allowed_subtypes||[]
      const groups=[['Product',form.scope,[]],['Quantity & documents','How much you need and the paperwork that must ship with it.',[]],['Delivery','Where and by when.',[]]]
      for(const [key,f] of Object.entries(form.fields)){
        if(key==='anonymous'||key==='subtype'&&kinds.length<2)continue
        const options=key==='subtype'?kinds:f.enum?.filter(x=>x!=null)
        const i=['arrival_date','deadline'].includes(key)?2:/quantity|^unit$|pack_|requirements|comment|preferences|alternatives/.test(key)?1:0
        groups[i][2].push([key,title(key),key==='subtype'?'Required':'Optional',options?.join(', ')||f.description||title(key),options])
      }
      if(!form.status)groups[2][2].unshift(['country','Delivery country','Required','Two-letter country code'])
      this.state.values[req.id]={}
      this.setReq(req.id,{choice:{id:p.product_id,name:p.label,fields:groups.flatMap(g=>g[2])},product:p.category_id,form,groups:groups.filter(g=>g[2].length),
        included:{},rows:[],open:null,error:'',title:req.title==='New quote'||req.title===req.choice?.name+' quote'?p.label+' quote':req.title})
    }catch(e){this.setReq(req.id,{error:e.message})}
  }
  async review(req){
    const vals=this.state.values[req.id], pid=req.choice.id, country=vals.country?.toUpperCase()
    this.setReq(req.id,{busy:true,error:''})
    try{
      const answers={}
      for(const [k,v] of Object.entries(vals)){
        if(!v.trim()||k==='country')continue
        const type=req.form.fields[k]?.type||''
        answers[k]=type.includes('array')?v.split(',').map(x=>x.trim()):type.includes('number')||type.includes('integer')?Number(v):type.includes('boolean')?JSON.parse(v):v.trim()
      }
      const result=await api('preview',{pid,country,answers})
      if(!result.preview&&!req.form.status){
        const errors=Object.entries(result.errors||{}).map(([k,v])=>title(k)+' · '+v)
        this.setReq(req.id,{busy:false,error:result.questions?.join(' ')||errors.join(', ')||'Review the specification in chat.'})
        return
      }
      const rows=[]
      let offset=0
      do{
        const page=await api('vendors',{pid,country,offset})
        rows.push(...page.rows.map(v=>seller(v,{...req,catalogId:answers.catalog_id})))
        offset=page.more
      }while(offset!=null)
      this.setReq(req.id,{rows,preview:result.preview,finalized:true,busy:false,finalizedOn:new Date().toLocaleDateString('en-GB'),view:2,anon:true})
      window.scrollTo(0,0)
    }catch(e){this.setReq(req.id,{busy:false,error:e.message})}
  }
  draw(){
    const data=this.renderVals(),req=data.req
    data.scope=req.form?.status||'Standard template v3. Every vendor receives the same questions.'
    data.productCards=this.P.map((card,i)=>{
      const key=ids[i],open=req.open===key,selected=req.product===key
      return {...card,open,selected,disabled:req.finalized||req.busy,vendorText:this.groups[key]+' vendors list it',
        chipStyle:'display:inline-flex;align-items:center;gap:8px;padding:7px 12px;border-radius:7px;font-size:14px;'+(selected?'background:#0d1110;color:#91d7a4;border:1px solid #0d1110':'background:white;color:#33445a;border:1px solid #ced7e1'),
        items:this.menu.filter(p=>p.category_id===key).map(p=>({...p,pick:()=>this.choose(req,p)})),
        pick:()=>{this.setReq(req.id,{choice:null,product:null,open:open?null:key,error:'',rows:[]})
          document.querySelector('.pcard[aria-expanded=true]')?.focus({preventScroll:true})}}
    })
    data.templateIncomplete=!!req.busy
    data.missingText=req.error||''
    data.noneIncluded=data.noneIncluded||!req.preview
    data.step2Hint=req.form?.status||'Verify each listing and contact in chat before requesting a quote.'
    data.message=req.preview?Object.entries(req.preview).map(([k,v])=>title(k)+' · '+(typeof v==='object'?JSON.stringify(v):v)).join('\n'):''
    data.anonChecked='true'
    const content=source.content.cloneNode(true)
    bind(content,data)
    if(!req.choice&&req.error)content.querySelector('main').append(req.error)
    for(const field of content.querySelectorAll('[data-field]')){
      const key=field.dataset.field
      const choices=req.choice?.fields.find(x=>x[0]===key)?.[4]
      if(choices?.length){
        const select=document.createElement('select')
        select.className=field.className
        select.dataset.field=key
        select.disabled=field.disabled
        select.add(new Option('—',''))
        choices.forEach(x=>select.add(new Option(x,x)))
        select.value=field.value
        select.onchange=()=>{this.state.values[req.id][key]=select.value;this.draw()}
        field.replaceWith(select)
      }else{
        field.disabled=field.disabled||!!req.busy
        field.addEventListener('input',()=>{
          const d=this.renderVals()
          const bar=view.querySelector('.bar>span')
          if(bar){bar.style.cssText=d.reqBar;bar.parentNode.previousElementSibling.lastElementChild.textContent=d.reqDone+' of '+d.reqTotal}
          field.classList.toggle('need',!field.value&&req.choice.fields.some(f=>f[0]===key&&f[2]==='Required'))
        })
      }
    }
    view.replaceChildren(content)
  }
}
const app=new Workspace()
app.start().catch(e=>{view.textContent=e.message})


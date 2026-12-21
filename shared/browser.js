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
// Initial procurement priorities. Keep the general supplies card last.
const order=['antibodies','proteins','enzymes','assay_kits','cells','dna','rna','peptides']
function popularCategories(requests){
  const count=new Map()
  for(const r of requests)if(r.finalized)count.set(r.product,(count.get(r.product)||0)+1)
  return [...order].sort((a,b)=>(count.get(b)||0)-(count.get(a)||0)).concat('consumables')
}
const present=v=>v!=null&&String(v).trim()!==''
function matches(rule,values){
  if(!rule)return true
  if(rule.all)return rule.all.every(r=>matches(r,values))
  if(rule.any)return rule.any.some(r=>matches(r,values))
  const v=values[rule.field]
  if('present' in rule)return present(v)===rule.present
  if(rule.in)return rule.in.includes(v)
  if(rule.contains)return Array.isArray(v)&&v.includes(rule.contains)
  if('gt' in rule)return Number(v)>rule.gt
  return false
}
const labels={quantity:'Quantity',unit:'Unit',country:'Delivery country',pack_size:'Quantity per container',pack_unit:'Unit inside each container',units_per_pack:'Units per pack',set_count:'Number of complete sets',comment:'Comment'}
const captions={exact:'Exact reference',primary:'Primary',secondary:'Secondary',ug:'µg',uL:'µL',item:'Item',rrid:'RRID',exact_catalog:'Catalogue reference',name:'Product name'}
function optionText(x){return captions[x]||(/^(?:[a-z]+|[a-z]+_[a-z_]+)$/.test(x)&&x.length>3?title(x):x)}
function configure(req,v){
  const form=req.form
  const kinds=Object.keys(form.variants)
  // The first variant is the product's standard form. Keep the selector editable.
  if(kinds.length>1&&!kinds.includes(v.subtype))v.subtype=kinds[0]
  const kind=kinds.length>1?v.subtype:kinds[0]
  const defs=form.variants[kind]
  const required=[],quantities=[],optional={'Product':[],'Quantity & options':[],'Quote':[]},comments=[]
  const add=(arr,key,label,level,hint,options,type)=>arr.push([key,label,level,hint,options,type])
  if(kinds.length>1)add(required,'subtype','Product type','Required','',kinds,'one')
  if(kind==='exact'){
    add(required,'referenceMode','Identify by','Required','',['exact_catalog','name','rrid'],'one')
    v.referenceMode??='exact_catalog'
  }
  const state={...v,identity_basis:kind==='exact'?v.referenceMode:(present(v.catalog_id)||present(v.catalog_owner))?'exact_catalog':'description'}
  const packed=['pack','box','rack'].includes(v.unit)
  for(const f of defs){
    const k=f.key
    if(k==='country'||k==='anonymous'||!matches(f.visible_if,state))continue
    if(!matches(f.required_if,state)&&!(k==='pack_unit'&&packed))continue
    if(k==='pack_unit'&&!packed)continue
    const mandatory=f.mandatory||f.require_when&&matches(f.require_when,state)||
      f.paired_with&&present(v[f.paired_with])||
      packed&&['pack_size','pack_unit','units_per_pack'].includes(k)||
      v.set_type==='catalog_panel'&&['catalog_id','catalog_owner'].includes(k)
    const group=k==='comment'?comments:!mandatory?optional[f.section||'Product']:
      ['quantity','unit','set_count','pack_size','pack_unit','units_per_pack'].includes(k)?quantities:required
    const choices=f.type==='one'?f.choices.filter(x=>k!=='pack_unit'||x!==v.unit):null
    if(choices?.length===1&&mandatory&&!v[k])v[k]=choices[0]
    if(f.default&&mandatory&&!v[k])v[k]=f.default
    let hint=f.placeholder||f.label
    if(f.type==='list')hint='Separate multiple entries with commas'
    if(k==='comment')hint='Anything else the supplier should know?'
    const label=form.status&&k==='quantity'?'Quantity (items)':labels[k]||f.label
    add(group,k,label,mandatory?'Required':'Optional',hint,choices,f.type)
  }
  add(quantities,'country','Delivery country','Required','',Object.keys(form.countries).sort((a,b)=>form.countries[a].localeCompare(form.countries[b])),'one')
  req.groups=[]
  req.sections=[]
  const section=(id,name,desc,fields)=>{
    if(!fields.length)return
    req.sections.push(id)
    req.groups.push([name,desc,fields])
  }
  section('main','Product',form.scope,required)
  section('main','Quantity & delivery','Specify the amount and the country the supplier should serve.',quantities)
  section('optional','Product details','Add any preferences or references for this product.',optional.Product)
  section('optional','Quantity & options','Include any requirements that affect the quote.',optional['Quantity & options'])
  section('optional','Delivery','When do you need the order?',optional.Quote)
  section('comment','Comments',form.status?'Optional commercial note for manual review only.':'Optional. Visible in the supplier preview. Leave out personal details, budgets and confidential information.',comments)
  req.choice.fields=req.groups.flatMap(g=>g[2])
}
function ready(req,values){
  return req.choice.fields.every(([key,,required,,,type])=>required!=='Required'||present(values[key])&&
    (!['integer','number'].includes(type)||Number(values[key])>0&&(type!=='integer'||Number.isInteger(Number(values[key])))))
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
    const ticket=++this.ticket
    try{
      const form=await api('form',{pid:p.product_id})
      if(ticket!==this.ticket||this.state.sel!==req.id)return
      const old=req.choice?.id===p.product_id
      if(!old){
        req.drafts??={}
        if(req.choice)req.drafts[req.choice.id]={values:this.state.values[req.id],variants:req.variants}
        const saved=req.drafts[p.product_id]
        this.state.values[req.id]=saved?.values||{}
        req.variants=saved?.variants||{}
      }
      this.setReq(req.id,{choice:{id:p.product_id,name:p.label,fields:[]},product:p.category_id,form,
        included:{},rows:[],open:null,error:'',extraOpen:old&&req.extraOpen,
        title:req.title==='New quote'||req.title===req.choice?.name+' quote'?p.label+' quote':req.title})
      view.querySelector('[data-field]')?.focus({preventScroll:true})
      view.querySelector('.bar')?.closest('section').scrollIntoView({block:'start'})
    }catch(e){this.setReq(req.id,{error:e.message})}
  }
  ticket=0
  async review(req){
    const vals=this.state.values[req.id], pid=req.choice.id, country=vals.country
    if(req.busy||req.finalized||!ready(req,vals))return
    this.setReq(req.id,{busy:true,error:''})
    try{
      const answers={}
      for(const [k,,,,,type] of req.choice.fields){
        const value=vals[k]?.trim()
        if(!value||k==='country'||k==='referenceMode')continue
        answers[k]=type==='lines'?value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean):
          type==='many'||type==='list'?value.split(',').map(x=>x.trim()).filter(Boolean):
          type==='number'||type==='integer'?Number(value):value
      }
      const result=await api('preview',{pid,country,answers})
      if(!result.preview&&result.status!=='manual specification review'){
        const errors=Object.entries(result.errors||{}).map(([k,v])=>title(k)+' · '+v)
        const extraOpen=req.extraOpen||req.choice.fields.some(([k,,level])=>level==='Optional'&&k!=='comment'&&result.errors?.[k])
        this.setReq(req.id,{busy:false,extraOpen,error:result.questions?.join(' ')||errors.join(', ')||'Review the specification in chat.'})
        const first=Object.keys(result.errors||{}).find(k=>req.choice.fields.some(f=>f[0]===k))
        if(first)view.querySelector('[data-field="'+first+'"]')?.focus()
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
    const current=this.state.reqs.find(r=>r.id===this.state.sel)
    if(current.choice)configure(current,this.state.values[current.id])
    const data=this.renderVals(),req=data.req
    data.scope=req.form?.status||'Standard template v3. Every vendor receives the same questions.'
    data.compact=!!(req.open||req.choice)
    data.noProduct=!data.compact
    data.productCards=popularCategories(this.state.reqs).map(key=>{
      const card=this.P[ids.indexOf(key)],open=req.open===key,selected=(req.open||req.product)===key
      return {...card,key,open,selected,disabled:req.finalized||req.busy,vendorText:this.groups[key]+' vendors',
        pick:()=>{
          this.ticket++
          this.setReq(req.id,{open:open?null:key,error:''})
          const heading=document.getElementById('product-heading')
          if(heading){
            heading.focus({preventScroll:true})
            const chips=view.querySelector('.category-chip').closest('section')
            const top=chips.getBoundingClientRect().top-12
            const bottom=heading.parentElement.getBoundingClientRect().bottom+12
            // Restore the picker after a click low in the original nine-card grid.
            if(top<0||bottom>innerHeight){
              const headingTop=heading.getBoundingClientRect().top-16
              window.scrollBy(0,Math.min(headingTop,Math.max(top,bottom-innerHeight)))
            }
          }else view.querySelector('[data-category="'+key+'"]')?.focus({preventScroll:true})
        }}
    })
    data.showProducts=!!req.open
    data.categoryName=data.productCards.find(c=>c.open)?.name
    data.options=this.menu.filter(p=>p.category_id===req.open).map(p=>({...p,pick:()=>this.choose(req,p)}))
    const groups=data.fieldGroups
    const only=id=>groups.filter((_,i)=>req.sections?.[i]===id)
    data.fieldGroups=only('main')
    data.optionalGroups=only('optional')
    data.commentGroups=only('comment')
    if(data.commentGroups.length)data.commentGroups[0].mark='＋'
    const n=data.optionalGroups.reduce((sum,g)=>sum+g.fields.length,0)
    data.hasOptional=n>0
    data.optionalLabel=n+(n===1?' optional field':' optional fields')
    data.templateIncomplete=!!req.busy||!!req.choice&&!ready(req,this.state.values[req.id])
    data.missingText=req.error||''
    data.noneIncluded=data.noneIncluded||!req.preview
    data.step2Hint=req.form?.status||'Verify each listing and contact in chat before requesting a quote.'
    data.message=req.preview?Object.entries(req.preview).map(([k,v])=>title(k)+' · '+(typeof v==='object'?JSON.stringify(v):v)).join('\n'):''
    data.anonChecked='true'
    const content=source.content.cloneNode(true)
    bind(content,data)
    if(!req.choice&&req.error)content.querySelector('main').append(req.error)
    const extras=content.querySelector('#extras')
    if(extras){
      extras.open=!!req.extraOpen
      extras.ontoggle=()=>{if(extras.isConnected)req.extraOpen=extras.open}
    }
    for(const field of content.querySelectorAll('[data-field]'))this.control(req,field)
    view.replaceChildren(content)
  }
  control(req,field){
    const k=field.dataset.field,v=this.state.values[req.id]
    const [,,level,hint,choices,type]=req.choice.fields.find(x=>x[0]===k)
    let input=field
    if(choices||type==='many'){
      input=document.createElement('select')
      if(type==='many')input.multiple=true
      else if(k!=='subtype'&&k!=='referenceMode')input.add(new Option('Select…',''))
      const opts=choices||req.form.variants[v.subtype||req.choice.id].find(f=>f.key===k).choices
      for(const x of opts){
        const label=k==='country'?req.form.countries[x]+' ('+x+')':optionText(x)
        const option=new Option(label,x)
        option.selected=(v[k]||'').split(',').includes(x)
        input.add(option)
      }
    }else if(k==='comment'||type==='lines'){
      input=document.createElement('textarea')
      input.rows=3
      input.placeholder=hint
      input.value=v[k]||''
    }else if(type==='number'||type==='integer'){
      input.type='number'
      input.min=type==='integer'?'1':'0'
      input.step=type==='integer'?'1':'any'
    }else if(type==='date')input.type='date'
    if(input!==field){
      input.className=field.className
      input.dataset.field=k
      field.replaceWith(input)
    }
    input.required=level==='Required'
    input.disabled=!!req.finalized||!!req.busy
    input.addEventListener(choices?'change':'input',()=>{
      const values=this.state.values[req.id]
      const old=values[k]
      const next=input.multiple?[...input.selectedOptions].map(x=>x.value).join(','):input.value
      values[k]=next
      req.error=''
      if(k==='subtype'&&old!==next){
        req.extraOpen=false
        // Save variant-specific answers within this draft only. Never submit hidden fields.
        req.variants[old]={...values,subtype:old}
        const restored={...req.variants[next],subtype:next,country:values.country||'',comment:values.comment||''}
        const defs=req.form.variants[next]
        if(!req.variants[next]){
          for(const key of ['quantity','unit','pack_size','pack_unit','units_per_pack','arrival_date']){
            const f=defs.find(x=>x.key===key)
            if(!f||!present(values[key])||f.choices&&!f.choices.includes(values[key]))continue
            if(f.type==='integer'&&!Number.isInteger(Number(values[key])))continue
            if(['pack_size','pack_unit','units_per_pack'].includes(key)&&!restored.unit)continue
            restored[key]=values[key]
          }
        }
        this.state.values[req.id]=restored
      }
      if(k==='unit'&&old!==next)for(const x of ['pack_size','pack_unit','units_per_pack'])delete values[x]
      const prev=req.choice.fields.map(f=>[f[0],f[2]]).join()
      configure(req,this.state.values[req.id])
      if(choices||prev!==req.choice.fields.map(f=>[f[0],f[2]]).join()){
        const cursor=input.selectionStart
        this.draw()
        const control=view.querySelector('[data-field="'+k+'"]')
        control?.focus({preventScroll:true})
        if(cursor!=null&&control)control.setSelectionRange(cursor,cursor)
        return
      }
      const d=this.renderVals(),bar=view.querySelector('.bar>span')
      if(bar){
        bar.style.cssText=d.reqBar
        bar.parentNode.previousElementSibling.lastElementChild.textContent=d.reqDone+' of '+d.reqTotal
      }
      const step=view.querySelector('.step.on .eyebrow')?.parentElement.lastElementChild
      if(step)step.textContent=d.steps[0].sub
      view.querySelector('[role=alert]')?.remove()
      view.querySelector('#finalize').disabled=!ready(req,values)
      input.classList.toggle('need',input.required&&!present(next))
    })
  }
}
const app=new Workspace()
app.start().catch(e=>{view.textContent=e.message})

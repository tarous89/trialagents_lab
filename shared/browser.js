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
      if(['sendSupport','sendInvite','contactSales','sendFollowup'].includes(match[1]))node.disabled=true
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
/* web:start */
async function api(action,args={}){
  const body=JSON.stringify({action,...args})
  const keepalive=action==='saveProjects'&&new Blob([body]).size<60000
  const res=await fetch('/lab-api',{keepalive,method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body})
  if(res.status===401){location.replace('/');throw Error('Sign in again.')}
  if(res.status===429)throw Error('You’ve used your 10 free requests this month. See Settings → Billing.')
  if(!res.ok)throw Error(res.status===400?'Please check the product details and try again.':'Lab is temporarily unavailable. Please retry.')
  return res.json()
}
/* web:end */
class DCLogic{
  setState(patch){
    Object.assign(this.state,patch)
    if(!this.editing)this.draw()
    else this.changed?.()
  }
}
/* CANVAS */

const ids=['antibodies','peptides','proteins','dna','cells','enzymes','assay_kits','consumables','rna']
const title=k=>k.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())
const link=url=>/^https:\/\/[^/@\s]+(\/|$)/i.test(url||'')?url:''
function seller(v,r){
  const price=v.evidence.find(x=>x.kind==='price'&&!x.fingerprint&&r.catalogId&&x.sku===r.catalogId&&Date.now()-Date.parse(x.checked_at)<86400000)
  const contact=v.evidence.find(x=>x.kind==='contact')
  const url=link(contact?.url||v.contact_url)
  return {listed:true,id:v.vendor_id,domain:v.domain,name:v.display_name,country:'',contact:url,
    channel:url?(contact?'Contact page':'Vendor website'):'Ask in chat',
    source:link(price?.url),note:price?'Checked '+price.checked_at.slice(0,10)+' · '+price.country+' · '+({included:'Tax included',excluded:'Tax excluded'}[price.tax]||'Tax unknown'):'',
    l:{[r.choice.id]:['Listed',price?price.variant+' · '+price.pack:r.choice.name,price?'Catalogue number '+price.sku:'',price?price.currency+' '+price.amount:null]}}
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
  if(rule.contains)return (Array.isArray(v)?v:String(v||'').split(',')).includes(rule.contains)
  if('gt' in rule)return Number(v)>rule.gt
  return false
}
// Visible wording for menus and previews. Only translate known codes, never buyer-entered text.
const captions={
  exact:'Product description or reference',primary:'Primary antibody by description',secondary:'Secondary antibody by description',
  established:'Established cell line',primary_cells:'Primary cells',catalog_derivative:'Catalogue derivative',
  hybridoma:'Hybridoma',pluripotent_stem:'Pluripotent stem cell',panel:'Panel or set',
  exact_catalog:'Catalogue number',name:'Product name or description',rrid:'Research resource ID (RRID)',
  ug:'µg',uL:'µL',umol:'µmol',U:'U',g:'g',mg:'mg',ng:'ng',nmol:'nmol',mL:'mL',
  existing:'Yes, I have an agreement',new_required:'I need a new agreement',unknown:'I’m not sure',
  per_donor:'Per donor',per_pool:'Per pool',total:'Total for the order',
  none:'None',quote_separately:'Yes, price them separately',same_identity_other_source:'Only the same item from another supplier',
  complete_only:'No, quote the whole order',partial_offers_separate:'Yes, list partial offers separately',
  matched_control:'Matched control',parental:'Parent line',bundled:'Include in the total',
  separate:'Show a separate price',either:'Either',both:'Both',
  split_allowed:'Separate shipments are fine',together:'Ship everything together',
  access_agreement:'Access agreement',genetic_stability_report:'Genetic stability report',
  human_str_report:'Human cell authentication report (STR)',identity_report:'Identity report',
  license_summary:'Licence summary',line_information_pack:'Cell line information',
  lot_coa:'Certificate of analysis for this batch',mycoplasma_report:'Mycoplasma test report',
  passage_record:'Passage history',pluripotency_report:'Pluripotency report',
  safety_sheet:'Safety data sheet',viability_report:'Viability report',
  single_donor_per_lot:'One donor per batch',pooled:'Pooled',any_acceptable:'Any format',
  fee_for_service:'Paid services for others',internal_commercial_rd:'Research and development within a company',
  noncommercial_research:'Non-commercial research',sponsored_research:'Sponsored research',
  match_previous:'Match a previous batch',single_lot:'One batch',specific_lot:'A specific batch',
  distinct_donors:'Different donors',matched_supplier_lot:'Same supplier batch',
  same_donor_across_items:'Same donor for all items',at_freezing:'At freezing',
  at_release:'At release',other_documented:'Another documented time',post_thaw:'After thawing',
  bundle:'One total price',itemized:'Price per item',indicative_rates:'Estimated price',
  previous_quote:'Update an earlier quote',buyer_list:'My own list',catalog_panel:'A set from a catalogue',
  matched_pair:'Matched pair',esc:'Embryonic stem cells',ipsc:'Induced pluripotent stem cells',
  on_site_access:'Yes, at our site',transfer_to_another_organization:'Yes, at another organisation',
  transfer_to_another_site:'Yes, at another site',undecided:'To be decided',viable_cells:'Viable cells',
  named_clone:'Specific clone',named_subline:'Specific subline',reference_line:'Reference line'
}
function optionText(x,key){
  if(x==='none'&&['alternatives','third_party_access'].includes(key))return 'No'
  if(x==='both'&&key==='pricing')return 'Total and price per item'
  return captions[x]||title(x)
}
const extraLabels={
  confirmation:'Product check',product:'Product',name:'Name',currency:'Currency',reply_by:'Reply by',species:'Species',
  antibody_type:'Antibody type',cellosaurus_id:'Cellosaurus ID',rrid:'Research resource ID',
  registry_catalog:'Catalogue number',registry_vendor:'Supplier',same_donor_as_items:'Same donor as items',
  deliverable:'Product requested',price_request:'Pricing',quantity_request:'Quantity',components:'Products in this set'
}
function previewText(req,values){
  const defs=req.form.variants[values.subtype||req.choice.id]||Object.values(req.form.variants)[0]
  function lines(record){
    return Object.entries(record).map(([key,value])=>{
      const f=defs.find(x=>x.key===key)
      const label=f?.label||extraLabels[key]||'Additional details'
      const show=x=>{
        if(x&&typeof x==='object')return '\n'+lines(x)
        if(f?.choices?.includes(x)||key==='antibody_type')return optionText(x,key)
        if(key==='deliverable')return title(String(x))
        return String(x)
      }
      return label+' · '+(Array.isArray(value)?value.map(show).join(', '):show(value))
    }).join('\n')
  }
  const {product,...details}=req.preview
  return lines({product:product||req.choice.name,...details})
}
function feedback(req,errors={}){
  const messages={
    review:'Check your entries for personal or confidential details.',
    disclosure:'Remove personal or confidential details before continuing.',
    comment:'Check your comment and remove any private details.',
    components:'Enter each product on a new line using the brand name, a | and the catalogue number.',
    country:'Choose a delivery country.',quantity:'Enter a quantity greater than zero.',
    arrival_date:'Choose a future delivery date.',
    catalog_review:'Check the supplier and catalogue number for this item.',
    lookup_status:'Check the product name or enter its full catalogue reference.'
  }
  const items=Object.keys(errors).map(key=>{
    const k=key.split('.').pop()
    if(Object.hasOwn(messages,k))return messages[k]
    const field=req.choice.fields.find(f=>f[0]===k)
    return field?'Check the entry for “'+field[1]+'”.':'This request needs review before you can continue.'
  })
  return [...new Set(items)].join(' ')||'Check the product details before continuing.'
}

// Multiple choices stay in a compact dropdown. Native checkboxes work with touch and keyboard.
function multiControl(field,label,hint,choices,value,disabled){
  const k=field.dataset.field
  const wrapper=document.createElement('div')
  wrapper.className='multi'
  const original=field.closest('label')
  const heading=original.firstElementChild
  original.replaceWith(wrapper)
  const button=document.createElement('button')
  button.type='button'
  button.className=field.className
  button.dataset.field=k
  button.setAttribute('aria-expanded','false')
  const panel=document.createElement('div')
  panel.className='multi-panel'
  panel.hidden=true
  panel.id='options-'+k
  panel.setAttribute('role','group')
  panel.setAttribute('aria-label',label)
  button.setAttribute('aria-controls',panel.id)
  wrapper.append(heading,button,panel)
  const update=()=>{
    const checked=[...panel.querySelectorAll('input:checked')].map(c=>c.value)
    button.value=checked.join(',')
    button.textContent=checked.map(x=>optionText(x,k)).join(', ')||hint
    button.setAttribute('aria-label',label+', '+button.textContent)
    button.classList.toggle('empty',!checked.length)
    const mark=heading.querySelector('[aria-label="Answered"]')
    if(mark)mark.style.display=checked.length?'':'none'
  }
  for(const x of choices){
    const row=document.createElement('label')
    const box=document.createElement('input')
    box.type='checkbox'
    box.checked=value.split(',').includes(x)
    box.value=x
    box.disabled=disabled
    box.onchange=()=>{update();button.dispatchEvent(new Event('input'))}
    row.append(box,optionText(x,k))
    panel.append(row)
  }
  update()
  const toggle=open=>{
    panel.hidden=!open
    button.setAttribute('aria-expanded',String(open))
    if(open){
      const bounds=button.getBoundingClientRect()
      panel.classList.toggle('above',innerHeight-bounds.bottom<285&&bounds.top>innerHeight-bounds.bottom)
    }
  }
  button.onclick=()=>toggle(panel.hidden)
  button.onkeydown=e=>{
    if(e.key==='ArrowDown'){e.preventDefault();toggle(true);panel.querySelector('input').focus()}
  }
  wrapper.onkeydown=e=>{
    if(e.key==='Escape'&&!panel.hidden){e.preventDefault();toggle(false);button.focus()}
  }
  wrapper.addEventListener('focusout',e=>{
    if(e.relatedTarget&&!wrapper.contains(e.relatedTarget))toggle(false)
  })
  return button
}
document.addEventListener('pointerdown',e=>{
  for(const button of view.querySelectorAll('.multi button[aria-expanded=true]')){
    if(!button.parentElement.contains(e.target))button.click()
  }
})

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
    v.referenceMode??='name'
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
    add(group,k,f.label,mandatory?'Required':'Optional',f.placeholder,choices,f.type)
  }
  add(quantities,'country','Delivery country','Required','',Object.keys(form.countries).sort((a,b)=>form.countries[a].localeCompare(form.countries[b])),'one')
  req.groups=[]
  req.sections=[]
  const section=(id,name,desc,fields)=>{
    if(!fields.length)return
    req.sections.push(id)
    req.groups.push([name,desc,fields])
  }
  section('main','Product','Tell vendors which product you need.',required)
  section('main','Quantity & delivery','How much do you need and where should it go?',quantities)
  section('optional','Product details','Add any preferences or references for this product.',optional.Product)
  section('optional','Quantity & options','Include any requirements that affect the quote.',optional['Quantity & options'])
  section('optional','Delivery','When do you need the order?',optional.Quote)
  section('comment','Comments',form.manualReview?'Private draft note. This text is not sent to vendors.':'This note appears in the preview. Leave out personal details, your budget and confidential information.',comments)
  req.choice.fields=req.groups.flatMap(g=>g[2])
}
function ready(req,values){
  return req.choice.fields.every(([key,,required,,,type])=>required!=='Required'||present(values[key])&&
    (!['integer','number'].includes(type)||Number(values[key])>0&&(type!=='integer'||Number.isInteger(Number(values[key])))))
}
// Visible answers only, in the types the shared validator expects.
function answersOf(req,vals){
  const answers={}
  for(const [k,,,,,type] of req.choice.fields){
    const value=vals[k]?.trim()
    if(!value||k==='country'||k==='referenceMode')continue
    answers[k]=type==='lines'?value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean):
      type==='many'||type==='list'?value.split(',').map(x=>x.trim()).filter(Boolean):
      type==='number'||type==='integer'?Number(value):value
  }
  return answers
}
class Workspace extends Component{
  // Persist buyer inputs only. Rebuild forms, listings and price results on load.
  snapshot(){
    const {sel,n,values,reqs,prefs}=this.state
    return {sel,n,values,archivedHistory:this.archivedHistory,org:prefs.org,shortlists:this.shortlists,reqs:reqs.map(r=>({
      id:r.id,title:r.title,archived:!!r.archived,view:r.view,pid:r.choice?.id,open:r.open,anon:r.anon,
      finalized:r.finalized,finalizedOn:r.finalizedOn,approved:r.approved,
      drafts:r.drafts,variants:r.variants,extraOpen:r.extraOpen,reviewData:r.reviewData,
      search:r.search?{code:r.search.code,total:r.search.total,until:r.search.until}:null,
      selected:Object.keys(r.included).filter(id=>r.included[id]),
      edits:(r.rows||[]).filter(v=>!v.listed||v.requestEmail||v.geo)
        .map(({id,name,domain,requestEmail,geo})=>({id,name,domain,requestEmail,geo}))
    }))}
  }
  async vendorRows(pid,country,choice,catalogId){
    const rows=[]
    let offset=0
    do{
      const page=await api('vendors',{pid,country,offset})
      rows.push(...page.rows.map(v=>seller(v,{choice,catalogId})))
      offset=page.more
    }while(offset!=null)
    return rows
  }
  cachedListings(rows,pid,cached){
    for(const {vendor,listing} of cached||[]){
      const row=rows.find(x=>x.id===vendor)
      if(!row)continue
      row.source=link(listing.url)
      row.l[pid]=[listing.match==='exact'?'Exact match':'Alternative',listing.variant+' · '+listing.pack,listing.sku,listing.amount?listing.currency+' '+listing.amount:null]
      row.note='Checked '+listing.checked_at.slice(0,10)
    }
  }
  async restore(s){
    const forms=new Map(),lists=new Map()
    const reqs=await Promise.all(s.reqs.map(async saved=>{
      const {selected,edits,pid,search,...r}=saved
      r.code='Quote '+(r.id==='first'?1:1+Number(r.id.slice(1)))
      r.included=Object.fromEntries(selected.map(id=>[id,true]))
      r.rows=[]
      if(!pid)return r
      const p=this.menu.find(x=>x.product_id===pid)
      r.choice={id:pid,name:p.label,fields:[]}
      r.product=p.category_id
      if(!forms.has(pid))forms.set(pid,api('form',{pid}))
      r.form=await forms.get(pid)
      r.variants??={}
      if(r.id==='example'){
        r.code='LAB-101'
        const listings=this.listings
        r.rows=listings.map(v=>({id:v.id,name:v.name,domain:v.domain,listed:true,
          l:{[pid]:['Exact match',v.variant,v.sku,v.amount]}}))
        r.search={total:listings.length,offset:listings.length,results:new Map(listings.map(v=>[v.id,v]))}
      }else{
        if(!r.finalized)return r
        const {country,catalog_id}=s.values[r.id],key=JSON.stringify([pid,country,catalog_id])
        if(!lists.has(key))lists.set(key,this.vendorRows(pid,country,r.choice,catalog_id))
        r.rows=structuredClone(await lists.get(key))
      }
      for(const {id,name,domain,geo,requestEmail} of edits.slice().reverse()){
        let row=r.rows.find(v=>v.id===id)
        if(!row){
          row={id,name,domain,contact:link('https://'+domain),channel:'Vendor website',source:'',note:'',
            l:{[pid]:['Listing unconfirmed',p.label,'',null]}}
          r.rows.unshift(row)
        }
        Object.assign(row,{geo,requestEmail,country:geo||''})
      }
      if(search&&r.id!=='example'){
        const job=r.search={...search,offset:0,results:new Map(),expired:Date.now()>search.until}
        if(!job.expired)try{
          const update=await api('prices',{code:job.code,offset:0,restore:true})
          this.cachedListings(r.rows,pid,update.cached)
          for(const row of update.rows)job.results.set(row.vendor,row.result)
          Object.assign(job,{offset:update.offset,current:update.current,active:update.active})
        }catch{ /* normal Step 2 polling retries transient failures */ }
      }
      return r
    }))
    Object.assign(this.state,{reqs,sel:s.sel,n:s.n,values:s.values})
    this.state.prefs.org=s.org||''
    this.archivedHistory=s.archivedHistory||[]
    this.shortlists=s.shortlists||[]
    const selected=reqs.find(r=>r.id===s.sel)
    if(s.history&&selected?.approved)selected.view=3
  }
  warning(message){
    if(!this.saveNotice){
      this.saveNotice=document.createElement('div')
      this.saveNotice.id='save-notice'
      this.saveNotice.setAttribute('role','status')
      this.saveNotice.style.cssText='position:fixed;bottom:12px;left:12px;max-width:90vw;background:#392a17;color:white;padding:12px;z-index:110'
      document.body.append(this.saveNotice)
    }
    this.saveNotice.hidden=!message
    this.saveNotice.textContent=message
  }
  journal(){
    try{
      if(!this.dirty)sessionStorage.removeItem(this.cacheKey)
      else sessionStorage.setItem(this.cacheKey,JSON.stringify({base:this.base,inflight:this.inflight,...this.dirty}))
    }catch{ /* server save still runs when browser storage is disabled */ }
  }
  changed(){
    if(!this.cacheKey)return
    const text=JSON.stringify(this.snapshot())
    if(text===this.last)return
    this.last=text
    this.dirty={version:crypto.randomUUID(),snapshot:JSON.parse(text)}
    this.journal()
    clearTimeout(this.timer)
    this.timer=setTimeout(()=>this.flush(),350)
  }
  conflicted(){
    this.warning('Another tab changed these projects. Copy your unsaved edits before reloading.')
  }
  async flush(){
    if(!this.dirty||this.inflight||this.conflict)return
    const change=this.dirty
    if(new Blob([JSON.stringify(change.snapshot)]).size>335000){
      this.warning('Workspace is too large to sync. Keep this tab open and copy unsaved edits.')
      return
    }
    this.inflight=change.version
    this.journal()
    try{
      const result=await api('saveProjects',{key:this.key,base:this.base,...change})
      if(result.conflict){
        this.conflict=true
        return this.conflicted()
      }
      this.base=result.version
      if(this.dirty===change)this.dirty=null
      if(this.saveNotice)this.warning('')
    }catch{
      this.warning('Projects could not sync. Keep this tab open while Lab retries.')
    }finally{
      this.inflight=null
      this.journal()
      if(this.dirty&&!this.conflict){
        clearTimeout(this.timer)
        this.timer=setTimeout(()=>this.flush(),this.dirty===change?5000:100)
      }
    }
  }
  async resume(workspace){
    this.listings=workspace.listings
    this.key=workspace.key
    this.base=workspace.version
    const key='lab:unsaved:'+this.key
    let pending
    try{pending=JSON.parse(sessionStorage.getItem(key))}catch{}
    if(pending&&pending.version!==this.base&&[pending.base,pending.inflight].includes(this.base))
      this.dirty={version:pending.version,snapshot:pending.snapshot}
    const snapshot=this.dirty?.snapshot||workspace.snapshot
    // Carry a pending pre-migration draft forward without losing the new seed.
    if(this.dirty&&workspace.listings&&!snapshot.reqs.some(r=>r.id==='example')){
      snapshot.reqs.push(workspace.snapshot.reqs.find(r=>r.id==='example'))
      snapshot.values.example=workspace.snapshot.values.example
    }
    if(snapshot)await this.restore(snapshot)
    this.last=JSON.stringify(this.snapshot())
    this.cacheKey=key
    this.journal()
    if(this.dirty)this.flush()
    window.addEventListener('pagehide',()=>this.flush())
    document.addEventListener('visibilitychange',()=>{if(document.hidden)this.flush()})
    window.addEventListener('online',()=>this.flush())
  }
  // Shared by the website and the assistant panels.
  async enter({menu,groups,account,workspace}){
    this.account=account
    Object.assign(this.state.prefs,{name:account.name,email:account.email})
    this.menu=menu
    this.groups=groups
    Object.assign(this.P[1],{name:'Peptides',blurb:'Catalogue and custom peptides'})
    Object.assign(this.P[2],{name:'Proteins',blurb:'Native and recombinant proteins'})
    this.P[4].blurb='Cell lines, primary cells and cell models'
    this.P[6].blurb='ELISA, cell-based and other assay kits'
    this.P[7].blurb='Gloves, tubes, pipette tips and more'
    this.P.push({...this.P[3],name:'RNA',blurb:'RNA oligonucleotides, mRNA and RNA ladders'})
    Object.assign(this.P[3],{name:'DNA',blurb:'Oligonucleotides, plasmids and DNA fragments'})
    if(workspace)await this.resume(workspace)
  }
  /* web:start */
  async start(){
    await this.enter(await api('menu'))
    if(location.hash==='#settings/team'||location.hash==='#settings')
      Object.assign(this.state,{page:'settings',setTab:location.hash==='#settings/team'?'Team':'Personal'})
    const example=location.hash.match(/^#example(?:\/([123]))?$/)
    if(example){
      const quote=this.state.reqs.find(r=>r.id==='example')
      history.replaceState(null,'',location.pathname+location.search)
      if(quote?.archived)return this.setState({page:'settings',setTab:'Archived quotes'})
      if(quote){
        this.state.sel=quote.id
        quote.view=Number(example[1]||1)
      }
    }
    if(location.hash==='#quotes'){
      history.replaceState(null,'',location.pathname+location.search)
      this.state.page='history'
    }
    // Open app from an assistant panel lands on the same project and step.
    const saved=location.hash.match(/^#project\/(example|first|n\d{1,9})\/([123])$/)
    if(saved){
      const quote=this.state.reqs.find(r=>r.id===saved[1])
      history.replaceState(null,'',location.pathname+location.search)
      if(quote?.archived)return this.setState({page:'settings',setTab:'Archived quotes'})
      if(quote){
        this.state.sel=quote.id
        quote.view=quote.finalized?Number(saved[2]):saved[2]==='3'?3:1
      }
    }
    this.draw()
  }
  /* web:end */
  confirmArchive(title,archive){
    const dialog=part('dialog')
    dialog.setAttribute('aria-labelledby','archive-heading')
    const heading=part('h2','Archive quote?')
    heading.id='archive-heading'
    const footer=part('footer')
    footer.append(command('Cancel',()=>dialog.close()),command('Archive quote',()=>{
      dialog.close()
      archive()
    },'btn-primary'))
    dialog.append(heading,part('p','You can find and restore “'+title+'” under Settings → Archived quotes.'),footer)
    dialog.style.overflowWrap='anywhere'
    dialog.onclose=()=>dialog.remove()
    view.append(dialog)
    dialog.showModal()
  }
  archive(req){
    const s=this.state
    req.archived=true
    const next=s.reqs.find(r=>!r.archived)
    if(!next)return this.renderVals().newRequest()
    this.setState({sel:s.sel===req.id?next.id:s.sel,drawer:null,confirm:false})
  }
  shortlists=[]
  openHistory(id=null){
    this.setState({page:'history',legacyId:id,drawer:null})
  }
  archivedHistory=[]
  archives(dialog){
    const heading=document.createElement('h2')
    heading.textContent='Archived quotes'
    dialog.append(heading)
    const addRow=(title,code,restore)=>{
      const row=part('div',null,'archive-row')
      const name=part('div')
      name.append(part('strong',title))
      if(code)name.append(part('small',code))
      row.append(name,command('Restore quote',restore))
      dialog.append(row)
    }
    const archived=this.state.reqs.filter(r=>r.archived)
    if(!archived.length&&!this.archivedHistory.length)dialog.append(part('p','No archived quotes.'))
    for(const r of archived){
      addRow(r.title,r.code,()=>{
        r.archived=false
        this.setState({sel:r.id,page:'req',drawer:null,confirm:false})
      })
    }
    for(const entry of this.archivedHistory){
      addRow(entry.title,null,async()=>{
        this.archivedHistory=this.archivedHistory.filter(x=>x!==entry)
        this.changed()
        await this.flush()
        this.openHistory(entry.id)
      })
    }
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
      const answers=answersOf(req,vals)
      const result=await api('preview',{pid,country,answers,enrich:true})
      if(!result.canReview&&result.status!=='manual specification review'){
        const extraOpen=req.extraOpen||req.choice.fields.some(([k,,level])=>level==='Optional'&&k!=='comment'&&result.errors?.[k])
        this.setReq(req.id,{busy:false,extraOpen,error:feedback(req,result.errors)})
        const first=Object.keys(result.errors||{}).find(k=>req.choice.fields.some(f=>f[0]===k))
        if(first)view.querySelector('[data-field="'+first+'"]')?.focus()
        return
      }
      const rows=await this.vendorRows(pid,country,req.choice,answers.catalog_id)
      this.cachedListings(rows,pid,result.search?.cached)
      const search=result.search?{...result.search,offset:0,results:new Map(),until:Date.now()+86400000}:null
      this.setReq(req.id,{rows,search,reviewData:result.canReview?{pid,country,answers,requestId:crypto.randomUUID()}:null,finalized:true,busy:false,finalizedOn:new Date().toLocaleDateString('en-GB'),view:2})
      view.querySelector('main').scrollTo(0,0)
    }catch(e){this.setReq(req.id,{busy:false,error:e.message})}
  }
  async addVendor(req){
    const dialog=document.createElement('dialog')
    dialog.setAttribute('aria-label','Add vendor')
    dialog.innerHTML='<form><h2>Add vendor</h2><p>Search all vendors or add one to this quote, even if the product isn’t listed.</p>'+
      '<label>Vendor name<input name="company" class="inp" required maxlength="160" autocomplete="off"></label>'+
      '<label>Website<input name="website" class="inp" required maxlength="300" placeholder="vendor.com" autocomplete="off"></label>'+
      '<div id="suggestions" aria-label="Matching vendors"></div><p role="status">Checking the vendor directory…</p>'+
      '<label>Country or region (optional)<input name="geo" class="inp" maxlength="80"></label>'+
      '<label>Email (optional)<input type="email" name="email" class="inp" maxlength="254"></label>'+
      '<footer><button type="button" class="btn-sec">Cancel</button><button type="button" class="btn-primary" disabled>Add vendor</button></footer></form>'
    view.append(dialog)
    dialog.onclose=()=>dialog.remove()
    dialog.querySelector('.btn-sec').onclick=()=>dialog.close()
    dialog.showModal()
    const form=dialog.querySelector('form'),{company,website,geo,email}=form.elements
    form.onsubmit=e=>e.preventDefault()
    form.onkeydown=e=>{
      if(e.key!=='Enter'||e.target.localName!=='input')return
      e.preventDefault()
      form.querySelector('.btn-primary').click()
    }
    const note=form.querySelector('[role=status]'),options=form.querySelector('#suggestions')
    try{
      this.directory??=(await api('directory')).vendors
    }catch{note.textContent='Couldn’t load the vendor directory. Close this window and try again.';return}
    const norm=s=>s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'')
    const domain=s=>{
      try{
        const u=new URL(/^https?:\/\//i.test(s)?s:'https://'+s)
        if(u.username||u.password||!u.hostname.includes('.')||u.port||/[\s@]/.test(s)||s.includes('://')&&!/^https?:\/\//i.test(s))return ''
        return u.hostname.replace(/^www\./,'').replace(/\.$/,'')
      }catch{return ''}
    }
    const records=new Map(this.directory.map(x=>[x.vendor_id,x]))
    for(const row of req.rows)records.set(row.id,{name:row.name,domain:row.domain,vendor_id:row.id})
    const vendors=[...records.values()].map(x=>({...x,host:domain(x.domain||''),key:norm(x.name)}))
    let selected
    const render=()=>{
      const q=norm(company.value),d=website.value.toLowerCase().replace(/^(https?:\/\/)?(www\.)?/,'').split('/')[0]
      options.replaceChildren()
      const hits=vendors.filter(x=>(q&&x.key.includes(q))||(d&&x.host.includes(d)))
        .sort((a,b)=>Number(b.key===q||b.host===d)-Number(a.key===q||a.host===d))
      for(const hit of hits.slice(0,8)){
        const button=document.createElement('button')
        button.type='button'
        button.textContent=hit.name+' · '+(hit.host||'Website needed')
        button.onclick=()=>{
          selected=hit
          company.value=hit.name
          website.value=hit.host
          options.replaceChildren()
          note.textContent='Selected from the vendor directory.'
          if(!hit.host)website.focus()
        }
        options.append(button)
      }
      note.textContent=hits.length?'Choose a match below the website field to reuse its details.':'New vendors are added to this quote only.'
    }
    company.oninput=website.oninput=()=>{selected=null;render()}
    render()
    form.querySelector('.btn-primary').disabled=false
    // Assistant panels cannot submit forms. A click and Enter work the same everywhere.
    form.querySelector('.btn-primary').onclick=()=>{
      if(!form.reportValidity())return
      const host=domain(website.value.trim()),name=company.value.trim()
      if(!host||!norm(name)){note.textContent='Enter a vendor name and valid website.';return}
      const exact=selected||vendors.find(x=>x.host===host&&x.key===norm(name))||vendors.find(x=>x.host===host)
      const sameName=vendors.find(x=>x.key===norm(name))
      if(!exact&&sameName?.host){note.textContent='That name has another website. Choose the existing vendor or use a more specific name.';return}
      const match=exact||sameName
      const id=match?.vendor_id||'custom-'+crypto.randomUUID()
      const existing=req.rows.find(row=>row.id===id||row.domain===host)
      const row=existing||{id,name:match?.name||name,domain:host,country:host,contact:'https://'+host,
        channel:'Vendor website',source:'',note:'',l:{[req.choice.id]:['Listing unconfirmed',req.choice.name,'',null]}}
      if(!existing)req.rows.unshift(row)
      if(email.value)row.requestEmail=email.value.trim()
      if(geo.value)row.geo=geo.value.trim()
      row.country=row.geo||''
      req.included[row.id]=true
      dialog.close()
      this.draw()
      const target=view.querySelectorAll('#vendors tbody tr')[req.rows.indexOf(row)]
      target?.scrollIntoView({block:'center'})
      target?.querySelector('input').focus({preventScroll:true})
    }
  }
  /* web:start */
  settings(data){
    const a=this.account
    data.planName=a.paid?'Team':'Free'
    data.initial=(a.name||a.email).charAt(0).toUpperCase()
    data.used=Math.min(10,a.used)
    data.usage=a.used+' of 10 requests this month'
    data.billingOff=!a.billing||a.member
    data.billingLabel=a.member?'Team member':a.paid?'Manage subscription':a.billing?'Upgrade to Team':'Coming soon'
    data.billingNote=a.billing?'':'Paid subscriptions aren’t open yet. You won’t be charged.'
    data.upgrade=async e=>{
      e.currentTarget.disabled=true
      try{
        const {url}=await api(a.paid?'portal':'checkout')
        if(!/^https:\/\/(billing|checkout)\.stripe\.com\//.test(url))throw Error()
        location.assign(url)
      }catch{document.getElementById('billing-status').textContent='Billing could not open. Please try again later.'}
    }
    data.logout=async()=>{
      const res=await fetch('/api/auth/logout',{method:'POST'})
      if(res.ok)location.replace('/')
    }
  }
  team(box){
    const a=this.account
    const note=document.createElement('p')
    const action=(title,operation,params=()=>({}))=>{
      const btn=document.createElement('button')
      btn.className='btn-sec'
      btn.textContent=title
      btn.onclick=async()=>{
        btn.disabled=true
        try{
          const result=await api(operation,params())
          if(result.code)note.textContent='Share this single-use code privately. It expires in 24 hours. '+result.code
          else {this.account=result;this.draw()}
        }catch{note.textContent='Couldn’t update your team. Check your details and retry.'}
        btn.disabled=false
      }
      box.append(btn)
    }
    if(a.member)action('Leave team','leave')
    else if(a.paid){
      action('Create invitation code','invite')
      for(const member of a.members)action('Remove '+member.email,'remove',()=>({email:member.email}))
    }else{
      note.textContent='The Team plan includes unlimited requests for you and your team. Each member keeps their own drafts.'
      if(a.billing){
        const code=document.createElement('input')
        code.className='inp'
        code.placeholder='Team invitation code'
        box.append(code)
        action('Join team','join',()=>({code:code.value.trim()}))
      }
    }
    box.append(note)
  }
  /* web:end */

  vendorActions(req,data){
    const rows=req.rows
    const selected=()=>rows.filter(row=>req.included[row.id])
    data.addVendor=()=>this.addVendor(req)
    const update=()=>{
      this.changed()
      const count=selected().length
      document.getElementById('selection').textContent=count+' of '+rows.length+' selected'
      document.getElementById('bulk').disabled=count===rows.length
      document.getElementById('clear').disabled=!count
      document.getElementById('review').disabled=!count||(!req.reviewData&&req.id!=='example')
      const step=view.querySelector('.step.on .eyebrow')?.parentElement.lastElementChild
      if(step)step.textContent=count+' of '+rows.length+' vendors selected'
    }
    data.matchRows.forEach((item,i)=>{
      item.toggle=e=>{
        req.included[rows[i].id]=e.target.checked
        update()
      }
    })
    data.allSelected=selected().length===rows.length
    data.noneSelected=!selected().length
    data.bulk=()=>select(true)
    data.clearSelection=()=>select(false)
    const select=checked=>{
      view.querySelectorAll('#vendors tbody input').forEach((box,i)=>{
        req.included[rows[i].id]=box.checked=checked
      })
      update()
    }
    data.openConfirm=async e=>{
      if(!selected().length||(!req.reviewData&&req.id!=='example'))return
      const btn=e.currentTarget
      const error=document.getElementById('review-error')
      error.textContent=''
      if(req.id==='example'){
        const {country,subtype,pack_size,pack_unit,...fields}=this.state.values[req.id]
        req.preview={product:req.choice.name,...fields}
        req.reviewResult={region:req.form.countries[country],available:false,
          targets:selected().map(v=>({company:v.name,domain:v.domain}))}
      }else{
        btn.disabled=true
        try{
          const result=await api('review',{...req.reviewData,name:this.state.prefs.name,org:this.state.prefs.org,
            targets:selected().map(({id,name,domain,requestEmail,geo})=>({id,name,domain,email:requestEmail,geo}))})
          if(!result.preview)throw Error('Check the request details before continuing.')
          if(result.previousAnonymous!=null)req.anon=result.previousAnonymous
          req.preview=result.preview
          req.reviewResult=result
        }catch(e){error.textContent=e.message;return}
        finally{btn.disabled=!selected().length}
      }
      const names=(req.reviewResult.targets||selected()).map(row=>row.company||row.name)
      if(!btn.isConnected||!names.length)return
      const fragment=source.content.querySelector('template[data-if="confirmOpen"]').content.cloneNode(true)
      const overlay=fragment.firstElementChild
      const close=()=>{
        overlay.remove()
        view.firstElementChild.inert=false
        document.getElementById('review').focus({preventScroll:true})
      }
      bind(fragment,{...data,closeConfirm:close,confirmTitle:'Review request for '+names.length+(names.length===1?' vendor':' vendors'),
        recipients:names.slice(0,3).map(name=>({name})),recipientNames:names.join('\n'),
        moreRecipients:names.length>3?'+'+(names.length-3)+(names.length===4?' other':' others'):''})
      const anonymous=overlay.querySelector('#anonymous')
      const note=overlay.querySelector('#anon-note')
      const copy=overlay.querySelector('#request-copy')
      const refresh=()=>{
        const {name,org}=this.state.prefs
        const sender=[name,org].map(x=>x?.trim()).filter(Boolean).join(' · ')
        anonymous.setAttribute('aria-checked',String(req.anon))
        anonymous.className=req.anon?'sw on':'sw off'
        note.textContent=req.anon?'Your name and organisation are hidden.':sender?
          'Your sender details appear in the preview.':'Add your name or organisation in Settings to identify yourself.'
        copy.textContent=(!req.anon&&sender?'From · '+sender+'\n\n':'')+previewText(req,this.state.values[req.id])+
          '\nShip to · '+req.reviewResult.region+
          (req.reviewResult.due?'\nRespond by · '+req.reviewResult.due:'')
      }
      const result=req.reviewResult
      const send=overlay.querySelector('#approve')
      if(req.approved&&req.id!=='example'){
        copy.parentElement.after(part('small','Only new recipients will receive this request.'))
      }
      const notice=document.createElement('span')
      notice.setAttribute('role','alert')
      send.before(notice)
      send.disabled=!result.available
      if(!result.available&&req.id!=='example')notice.textContent='Email delivery is unavailable.'
      if(req.approved)anonymous.disabled=true
      if(result.available)send.onclick=async()=>{
        send.disabled=true
        try{
          anonymous.disabled=true
          const answer=await api('approve',{approve:true,reviewId:result.reviewId,confirmation:result.confirmation,anonymous:req.anon})
          req.approved=answer.id
          req.view=3
          if(overlay.isConnected)close()
          this.draw()
        }catch(e){notice.textContent=e.message;send.disabled=false;anonymous.disabled=!!req.approved}
      }
      anonymous.onclick=()=>{req.anon=!req.anon;this.changed();refresh()}
      refresh()
      const more=overlay.querySelector('#more'),tip=overlay.querySelector('#vendor-tip')
      let pinned=false
      if(more){
        const show=open=>{
          tip.hidden=!open
          more.setAttribute('aria-expanded',String(open))
        }
        more.parentElement.onmouseenter=()=>show(true)
        more.parentElement.onmouseleave=()=>{if(!pinned)show(false)}
        more.onfocus=()=>show(true)
        more.onclick=()=>{pinned=!pinned;show(pinned)}
        overlay.addEventListener('pointerdown',e=>{
          if(!more.parentElement.contains(e.target)){pinned=false;show(false)}
        })
        more.parentElement.onfocusout=e=>{
          if(!more.parentElement.contains(e.relatedTarget)){pinned=false;show(false)}
        }
        tip.onkeydown=e=>{
          if(e.key==='Escape'){e.stopPropagation();more.focus();pinned=false;show(false)}
        }
      }
      overlay.onkeydown=e=>{
        if(e.key==='Escape'){
          if(tip&&!tip.hidden){pinned=false;tip.hidden=true;more.setAttribute('aria-expanded','false')}
          else close()
        }
      }
      view.firstElementChild.inert=true
      view.append(fragment)
      overlay.querySelector('[aria-label="Close"]').focus({preventScroll:true})
    }
  }

  draw(anchor){
    const current=this.state.reqs.find(r=>r.id===this.state.sel)
    if(current.choice)configure(current,this.state.values[current.id])
    this.changed()
    const data=this.renderVals(),req=data.req
    data.scope=req.finalized?'These details are locked. Start a new quote to request a different item.':req.form?.manualReview?'Request an estimated price by item count. Technical details are excluded.':'Enter your details to see vendors and any available prices.'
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
            const main=view.querySelector('main')
            const offset=main.getBoundingClientRect().top
            const top=chips.getBoundingClientRect().top-offset-12
            const bottom=heading.parentElement.getBoundingClientRect().bottom+12
            // Restore the picker after a click low in the original nine-card grid.
            if(top<0||bottom>innerHeight){
              const headingTop=heading.getBoundingClientRect().top-offset-16
              main.scrollBy(0,Math.min(headingTop,Math.max(top,bottom-innerHeight)))
            }
          }else view.querySelector('[data-category="'+key+'"]')?.focus({preventScroll:true})
        }}
    })
    data.showProducts=!!req.open
    data.categoryName=data.productCards.find(c=>c.open)?.name
    data.options=this.menu.filter(p=>p.category_id===req.open).map(p=>({...p,selected:req.choice?.id===p.product_id,pick:()=>this.choose(req,p)}))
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
    this.settings(data)
    const historyPage=this.state.page==='history'
    if(historyPage){
      data.onReq=false
      for(const entry of data.reqList)entry.current='false'
    }
    data.reqList=data.reqList.filter((_,i)=>!this.state.reqs[i].archived)
    data.archiveQuote=()=>this.confirmArchive(req.title,()=>this.archive(req))
    const sample=req.id==='example'&&data.onReq
    if(sample)data.scope=data.stageLabel='Fictional example · Sending disabled'
    Object.assign(data.steps[2],{disabled:false,title:'Quotes',go:()=>this.setReq(req.id,{view:3}),
      sub:req.approved?'Compare offers and replies':'No requests sent'})
    if(req.approved&&data.show3)Object.assign(data.steps[1],{done:true,notDone:false,eye:'Step 2 · done'})
    data.noneIncluded=data.noneIncluded||(!sample&&!req.reviewData)
    data.step2Hint=req.form?.manualReview?'Request an estimated price by item count. Technical details are excluded.':'Choose the vendors you want TrialAgents to contact.'
    if(data.show2&&!data.onSettings)this.vendorActions(req,data)
    const content=source.content.cloneNode(true)
    bind(content,data)
    if(sample){
      content.querySelector('.title-inp').readOnly=true
      const hint=content.querySelector('#vendors h2 + p')
      if(hint)hint.textContent='Add and select vendors to preview a request. No emails will be sent.'
    }
    const archived=content.querySelector('#archived-quotes')
    if(archived)this.archives(archived)
    const review=content.querySelector('#review')
    if(review&&req.approved){
      review.textContent=sample?'Review request':'Send again'
      review.className='btn-sec'
      review.after(command('View quotes',data.steps[2].go,'btn-primary view-quotes'))
    }
    const team=content.querySelector('#team-controls')
    if(team)this.team(team)
    if(!req.choice&&req.error)content.querySelector('main').append(req.error)
    const extras=content.querySelector('#extras')
    if(extras){
      extras.open=!!req.extraOpen
      extras.querySelector('summary').onclick=()=>{req.extraOpen=!extras.open}
      extras.ontoggle=()=>{if(extras.isConnected){req.extraOpen=extras.open;this.changed()}}
    }
    for(const field of content.querySelectorAll('[data-field]'))this.control(req,field)
    this.showPrices(req,content)
    if(anchor){
      // Only a conditional field or unit changed. Keep the surrounding page mounted.
      const section=view.querySelector('#finalize')?.closest('section')
      const next=content.querySelector('#finalize')?.closest('section')
      if(section&&next){
        const y=anchor.getBoundingClientRect().top
        section.replaceWith(next)
        const replacement=view.querySelector('[data-field="'+anchor.dataset.field+'"]')
        if(replacement)view.querySelector('main').scrollBy(0,replacement.getBoundingClientRect().top-y)
        const step=view.querySelector('.step.on .eyebrow')?.parentElement.lastElementChild
        if(step)step.textContent=data.steps[0].sub
        return
      }
    }
    const main=view.querySelector('main')
    const pos=main?.dataset.page===req.id+':'+req.view+':'+data.onSettings?main.scrollTop:0
    view.replaceChildren(content)
    const next=view.querySelector('main')
    next.dataset.page=req.id+':'+req.view+':'+data.onSettings
    next.scrollTop=pos
    if(historyPage){
      const root=document.createElement('section')
      root.className='rfq'
      next.replaceChildren(root)
      quoteHistory(root,this.state.legacyId)
    }else if(data.onReq&&data.show3)comparison(next.querySelector('#comparison'),req.approved)
  }
  assistant='your assistant'
  slowest=0
  /* web:start */
  priceControls(req,job,info,status,tip){
    const button=document.createElement('button')
    button.className='link-action'
    button.textContent='Copy request for assistant'
    info.append(button)
    button.title=tip
    button.hidden=!job
    button.onclick=async()=>{
      const prompt='Open TrialAgents Lab Step 2 using open_step_2 with code '+job.code+'. Check the database, supplier catalogues and web for current prices and public contacts, one vendor at a time. Follow the tool instructions and save each result with save_vendor_result until done. Do not send requests.'
      try{
        await navigator.clipboard.writeText(prompt)
        button.textContent='Copied · Paste into chat'
      }catch{window.prompt('Copy this into your connected assistant',prompt)}
    }
    return done=>{
      status.textContent=!job?'Live price checks are unavailable. You can still request quotes.':
        job.expired?'Price check expired. You can still request quotes.':
        done?'Checked '+job.total+' vendors. Request a quote for missing prices.':
        job.active?'Checking prices and contacts · '+job.offset+' of '+job.total+' checked':
        job.current?'Price check paused · '+job.offset+' of '+job.total+' checked. Ask your assistant to resume.':
        'Ask your assistant to check missing details, or request quotes now.'
      button.hidden=!job||done||job.expired
    }
  }
  /* web:end */
  showPrices(req,content){
    clearTimeout(this.priceTimer)
    const panel=content.querySelector('#vendors')
    if(!panel)return
    const job=req.search
    const entries=[...panel.querySelectorAll('tbody tr')]
    const info=document.createElement('div')
    info.style.cssText='display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:10px 20px;background:#f0f8f5;font-size:14px;color:#245747'
    const status=document.createElement('span')
    status.style.flex='1 1 270px'
    info.append(status)
    if(req.id!=='example'||this.exampleChecks)panel.firstElementChild.after(info)
    const tip='Ask '+this.assistant+' to check product matches, prices and contacts, or go ahead and request quotes now.'
    const help=document.createElement('span')
    help.className='unknown-help'
    help.setAttribute('role','tooltip')
    help.id='unknown-help'
    help.textContent=tip
    help.hidden=true
    info.append(help)
    function unknown(cell){
      const label=document.createElement('button')
      label.type='button'
      label.className='unknown-value'
      label.textContent='Unknown'
      label.setAttribute('aria-describedby',help.id)
      const show=()=>{
        help.hidden=false
        const rect=label.getBoundingClientRect()
        const left=Math.max(8,Math.min(innerWidth-help.offsetWidth-8,rect.left))
        help.style.left=left+'px'
        help.style.top=(rect.top>help.offsetHeight+12?rect.top-help.offsetHeight-7:rect.bottom+7)+'px'
      }
      const hide=()=>{help.hidden=true}
      label.onfocus=label.onmouseenter=label.onclick=show
      label.onblur=label.onmouseleave=hide
      label.onkeydown=e=>{if(e.key==='Escape')hide()}
      cell.replaceChildren(label)
    }
    panel.querySelector('table').parentElement.addEventListener('scroll',()=>{help.hidden=true})
    content.querySelector('main')?.addEventListener('scroll',()=>{help.hidden=true})
    const update=this.priceControls(req,job,info,status,tip,panel)
    const add=(parent,text,url)=>{
      const el=document.createElement(url?'a':'small')
      if(url){el.href=url;el.target='_blank';el.rel='noopener noreferrer'}
      el.style.cssText='display:block;color:#536478;font-size:13px;margin-top:3px;overflow-wrap:anywhere'
      el.textContent=text
      parent.append(el)
    }
    const paint=()=>{
      const done=job?.offset===job?.total
      update(done)
      entries.forEach((tr,i)=>{
        const row=req.rows[i], result=job?.results.get(row.id), cells=tr.cells
        const state=result||'unknown'
        if(tr.priceState===state)return
        tr.priceState=state
        const price=cells[3], match=cells[4], contact=cells[5]
        const cached=row.l[req.choice.id]
        if(result?.amount){
          price.textContent=result.currency+' '+result.amount
          add(price,'Checked '+result.checked_at.slice(0,10)+' · Tax '+result.tax)
        }else if(result||!cached[3])unknown(price)
        if(result?.variant){
          cells[2].textContent=result.variant
          add(cells[2],[result.sku,result.pack].join(' · '))
          if(req.id==='example')add(cells[2],result.source)
          if(result.url)add(cells[2],'View product ↗',result.url)
          match.textContent=result.match==='exact'?'Exact match':'Alternative'
        }else if(result||!row.source){
          cells[2].textContent=req.choice.name
          unknown(match)
        }
        contact.replaceChildren(vendorWebsite(row.domain,result?.contact_url||row.contact))
      })
    }
    paint()
    if(!job||job.expired||job.offset===job.total)return
    const poll=async()=>{
      if(!panel.isConnected)return
      if(!document.hidden){
        try{
          const update=await api('prices',{code:job.code,offset:job.offset})
          if(!panel.isConnected)return
          for(const row of update.rows)job.results.set(row.vendor,row.result)
          Object.assign(job,{offset:update.offset,current:update.current,active:update.active})
          paint()
        }catch{
          if(!panel.isConnected)return
          if(Date.now()>job.until){job.expired=true;paint();return}
          status.textContent='Reconnecting to price checks… You can still request quotes.'
        }
      }
      if(job.offset<job.total)this.priceTimer=setTimeout(poll,Math.max(this.slowest,job.active?3000:10000))
    }
    this.priceTimer=setTimeout(poll,Math.max(this.slowest,2000))
  }
  control(req,field){
    const k=field.dataset.field,v=this.state.values[req.id]
    const [,label,level,hint,choices,type]=req.choice.fields.find(x=>x[0]===k)
    let input=field
    if(type==='many'){
      const opts=req.form.variants[v.subtype||req.choice.id].find(f=>f.key===k).choices
      input=multiControl(field,label,hint,opts,v[k]||'',!!req.finalized||!!req.busy)
      input.setAttribute('aria-required',String(level==='Required'))
    }else if(choices){
      input=document.createElement('select')
      if(k!=='subtype'&&k!=='referenceMode')input.add(new Option(k==='country'?'Choose a country':hint,''))
      for(const x of choices){
        const label=k==='country'?req.form.countries[x]+' ('+x+')':optionText(x,k)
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
    if(input!==field&&type!=='many'){
      input.className=field.className
      input.dataset.field=k
      field.replaceWith(input)
    }
    input.required=level==='Required'
    input.disabled=!!req.finalized||!!req.busy
    input.addEventListener(choices?'change':'input',()=>{
      const values=this.state.values[req.id]
      const old=values[k]
      const next=input.value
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
      this.changed()
      if(k==='subtype'||(k==='unit'&&['pack','box','rack'].includes(next))||prev!==req.choice.fields.map(f=>[f[0],f[2]]).join()){
        const cursor=input.selectionStart
        this.draw(input)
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
/* web:start */
const app=new Workspace()
app.start().catch(e=>{view.textContent=e.message})
/* web:end */

import {createHash,createHmac,randomUUID,timingSafeEqual} from 'node:crypto'
import {call as labCall,commercial,observation} from './tools.mjs'
import {catalogue} from './research.mjs'
import {buyerView} from './outreach.mjs'
import {pluginResult} from './plugin-contacts.mjs'
import {productOf,buyerForm,buyerWorkspace,checkDetails,countries,vendorPage} from './buyer-api.mjs'
import {configure,ready,answersOf,optionText} from './labels.mjs'
import {pluginStore,refuse,Refused} from './plugin-store.mjs'
import {app,hosts,modelTools,panelTools} from './plugin-descriptors.mjs'
export {Refused}

const day=()=>new Date().toISOString().slice(0,10)
const hash=value=>createHash('sha256').update(typeof value==='string'?value:JSON.stringify(value)).digest('hex')
const outId=id=>id==='example'?'LAB-101':id
const inId=id=>id==='LAB-101'?'example':id
const steps=['product','vendors','quotes']
const appOnly='This action can only be activated from the TrialAgents Lab app.'
export const limitText='You’ve reached this account’s request limit. You can still review drafts and replies.'

// A small validator for the exact schema subset used by the descriptors. Unknown fields are refused.
export function validate(schema,value,path=''){
  const bad=reason=>refuse((path||'The input')+' '+reason+'.')
  if(schema.anyOf){
    if(!schema.anyOf.some(s=>{try{validate(s,value,path);return true}catch{return false}}))bad('has an unsupported value')
    return
  }
  if('const' in schema&&value!==schema.const)bad('must be '+schema.const)
  if(schema.type==='object'){
    if(!value||typeof value!=='object'||Array.isArray(value))bad('must be an object')
    const keys=Object.keys(value)
    if(schema.maxProperties&&keys.length>schema.maxProperties||schema.minProperties&&keys.length<schema.minProperties)bad('has an unsupported number of fields')
    for(const key of schema.required||[])if(!Object.hasOwn(value,key))refuse('Add '+(path?path+'.':'')+key+'.')
    for(const key of keys){
      const child=schema.properties&&Object.hasOwn(schema.properties,key)?schema.properties[key]:schema.additionalProperties
      if(!child)refuse('Remove the unsupported field '+(path?path+'.':'')+key.slice(0,60)+'.')
      if(child!==true)validate(child,value[key],(path?path+'.':'')+key.slice(0,60))
    }
  }else if(schema.type==='array'){
    if(!Array.isArray(value))bad('must be a list')
    if(value.length>(schema.maxItems??1e4)||value.length<(schema.minItems??0))bad('has an unsupported number of items')
    value.forEach((item,i)=>validate(schema.items,item,path+'['+i+']'))
  }else if(schema.type==='integer'||schema.type==='number'){
    if(typeof value!=='number'||!Number.isFinite(value)||schema.type==='integer'&&!Number.isInteger(value))bad('must be a number')
    if(value<(schema.minimum??-Infinity)||value>(schema.maximum??Infinity))bad('is out of range')
  }else if(typeof value!==schema.type)bad('must be a '+schema.type)
  else if(schema.type==='string'){
    if(value.length>(schema.maxLength??1000)||schema.minLength&&!value.trim())bad('has an unsupported length')
    if(schema.enum&&!schema.enum.includes(value))bad('must be one of '+schema.enum.join(', '))
    if(schema.pattern&&!new RegExp(schema.pattern).test(value))bad('has an unsupported format')
  }
}

// Signed references. The signature binds buyer, host and one shown panel. OAuth is still checked on every call.
export function contexts(secret,host){
  if(!secret||secret.length<16)throw Error('Lab plugin secret missing')
  const mac=(...parts)=>createHmac('sha256',secret).update(JSON.stringify(['lab-plugin-v1',host,...parts])).digest('base64url').slice(0,32)
  const same=(a,b)=>a.length===b.length&&timingSafeEqual(Buffer.from(a),Buffer.from(b))
  const life={workspace:8*3600,panel:7*86400}
  const short=value=>typeof value==='string'&&value?hash(value).slice(0,12):'0'
  return {
    issue(kind,user,session,instance=randomUUID()){
      const expires=Math.floor(Date.now()/1000)+life[kind],s=short(session)
      return kind[0]+'.'+instance+'.'+expires.toString(36)+'.'+s+'.'+mac(kind,user.id,instance,expires,s)
    },
    read(value,user,session,kinds){
      const [letter,instance,expires,s,signature]=String(value).split('.')
      const kind={w:'workspace',p:'panel'}[letter],until=parseInt(expires,36)
      const valid=kind&&signature&&same(signature,mac(kind,user.id,instance,until,s))&&until>Date.now()/1000
      if(!valid||!kinds.includes(kind))return null
      // A host session, when both calls carry one, must match. It never grants access by itself.
      if(s!=='0'&&short(session)!=='0'&&short(session)!==s)return null
      return {kind,instance}
    },
    confirmation:(user,instance,review)=>mac('confirm',user.id,instance,review),
    confirms(user,instance,review,value){return same(String(value),mac('confirm',user.id,instance,review))}
  }
}

const jobRef=code=>'job_'+hash('job:'+code).slice(0,16)
export function revisionOf(snapshot,id){
  const r=snapshot.reqs.find(x=>x.id===id)
  return hash([r.title,r.pid||null,!!r.anon,[...r.selected].sort(),r.edits,!!r.finalized,!!r.archived,r.approved||null,
    Object.entries(snapshot.values[id]||{}).filter(([,v])=>v).sort()]).slice(0,16)
}
function projectIn(w,id){
  const r=w.snapshot.reqs.find(x=>x.id===inId(id))
  if(!r)refuse('That project was not found in this account.')
  return r
}
const live=r=>r.archived?refuse('This quote is archived. The buyer can restore it under Settings → Archived quotes.'):r

// Rebuild the visible form for a stored draft using the website's own rules.
function formState(db,saved,stored){
  if(!saved.pid)return null
  const p=productOf(db,saved.pid),values={...stored}
  const req={form:buyerForm(p),choice:{id:p.product_id,name:p.label,fields:[]},variants:saved.variants||{}}
  configure(req,values)
  const missing=req.choice.fields.filter(f=>f[2]==='Required'&&!String(values[f[0]]??'').trim())
  return {p,req,values,missing,complete:ready(req,values)}
}
const humanValue=(req,key,value,type)=>key==='country'?req.form.countries[value]||value:
  type==='one'?optionText(value,key):type==='many'?value.split(',').map(x=>optionText(x,key)).join(', '):String(value)
export function projectView(db,w,saved){
  const state=formState(db,saved,w.snapshot.values[saved.id])
  const details=state?state.req.choice.fields.filter(f=>String(state.values[f[0]]??'').trim()&&f[0]!=='referenceMode')
    .map(f=>({field:f[0],label:f[1],value:humanValue(state.req,f[0],state.values[f[0]],f[5])})):[]
  return {project:outId(saved.id),title:saved.title,revision:revisionOf(w.snapshot,saved.id),step:steps[(saved.view||1)-1],
    status:saved.approved?'submitted':saved.finalized?'details confirmed':'draft',...(saved.archived?{archived:true}:{}),
    ...(saved.id==='example'?{fictional_example:true}:{}),
    product:state?.p.label||null,product_id:saved.pid||null,details,
    missing:state?state.missing.map(f=>({field:f[0],label:f[1]})):[{field:'product_id',label:'Product'}],
    selected_vendors:saved.selected.length,sender:saved.anon?'anonymous':'named',...(saved.approved?{quote:saved.approved}:{})}
}

// Convert supplied facts to the stored form values. Refuse anything the form cannot show.
function applyAnswers(db,saved,values,{answers={},variant,country,clear_fields=[]}){
  const p=productOf(db,saved.pid),form=buyerForm(p),kinds=Object.keys(form.variants)
  const kind=variant||answers.subtype||values.subtype||kinds[0]
  if(!kinds.includes(kind))refuse('Choose a variant from '+kinds.join(', ')+'.')
  if(values.subtype&&values.subtype!==kind){
    saved.variants={...saved.variants,[values.subtype]:{...values}}
    for(const key of Object.keys(values))if(!['country','comment'].includes(key))delete values[key]
    Object.assign(values,saved.variants[kind]||{})
  }
  if(kinds.length>1)values.subtype=kind
  const defs=form.variants[kind]
  for(const [key,raw] of Object.entries(answers)){
    if(key==='subtype')continue
    if(key==='country'){country??=raw;continue}
    const f=defs.find(x=>x.key===key)
    if(!f||key==='anonymous')refuse('“'+key.slice(0,60)+'” is not a field of this product form.')
    const list=(Array.isArray(raw)?raw:['many','list'].includes(f.type)?String(raw).split(','):f.type==='lines'?String(raw).split(/\r?\n/):[String(raw)]).map(x=>String(x).trim()).filter(Boolean)
    if(['one','many'].includes(f.type)&&list.some(x=>!f.choices.includes(x)))refuse('Choose '+key+' from '+f.choices.join(', ')+'.')
    if(!['many','list','lines'].includes(f.type)&&list.length>1)refuse(key+' accepts one value.')
    if(['integer','number'].includes(f.type)&&list.some(x=>!(Number(x)>0)||f.type==='integer'&&!Number.isInteger(Number(x))))refuse(key+' must be a number greater than zero.')
    if(f.type==='date'&&list.some(x=>!/^\d{4}-\d\d-\d\d$/.test(x)||x<=day()))refuse(key+' must be a future date as YYYY-MM-DD.')
    values[key]=list.join(f.type==='lines'?'\n':',')
  }
  if(country!=null){
    if(!Object.hasOwn(countries(),country))refuse('Use a two-letter delivery country code.')
    values.country=country
  }
  for(const key of clear_fields)if(key!=='subtype')delete values[key]
  if(kind==='exact')values.referenceMode=values.requested_rrid?'rrid':values.catalog_id?'exact_catalog':'name'
}
const problems=(state,errors)=>Object.keys(errors).map(key=>{
  const k=key.split('.').pop(),field=state.req.choice.fields.find(f=>f[0]===k)
  return {field:k,message:['disclosure','review','comment'].includes(k)?'Remove personal or confidential details.':field?'Check “'+field[1]+'”.':'Check the product details.'}
})
async function checkState(state){
  if(!state.complete)refuse('Complete these details first: '+(state.missing.map(f=>f[1]).join(', ')||'check the quantities')+'.')
  const answers=answersOf(state.req,state.values),country=state.values.country
  const checked=await checkDetails(state.p,{answers,country})
  if(!checked.preview&&checked.status!=='manual specification review')
    refuse(problems(state,checked.errors).map(x=>x.message).join(' ')||'Check the product details.')
  return {...checked,answers,country}
}
const confirmDetails=(saved,values,state,checked)=>{
  Object.assign(values,state.values)
  Object.assign(saved,{finalized:true,finalizedOn:new Date().toLocaleDateString('en-GB'),view:2,search:null,
    reviewData:checked.preview?{pid:saved.pid,country:checked.country,answers:checked.answers,requestId:randomUUID()}:null})
}

export function labPlugin({db,host,flow,secret,wake=()=>{}}){
  const spec=hosts[host],store=pluginStore(db.sql),tokens=contexts(secret,host)
  const model=new Map(modelTools[host].map(t=>[t.name,t])),panel=new Map(panelTools.map(t=>[t.name,t]))
  const load=user=>buyerWorkspace(db,user)

  async function change(user,ctx,tool,args,edit){
    const {request_id,workspace_context,panel_context,...input}=args
    const earlier=await store.replay(user,tool,request_id,input)
    if(earlier)return earlier
    const run=await edit(await load(user))
    return store.once(user,tool,request_id,input,async t=>{
      const on=db.on(t),w=await on.projects.load(user)
      const {project,step,result}=await run(w,on)
      const saved=await on.projects.save(user,{key:w.key,base:w.version,version:randomUUID(),snapshot:w.snapshot})
      if(saved.conflict)refuse('The project changed elsewhere. Read it again and retry.')
      await store.target(t,user,host,ctx.instance,{id:randomUUID(),project,step})
      return result(w)
    })
  }
  const current=(w,args)=>{
    const saved=live(projectIn(w,args.project))
    if(revisionOf(w.snapshot,saved.id)!==args.base_revision)refuse('This project has changed. Read it again and use the new revision.')
    return saved
  }

  async function jobState(user,saved){
    if(!saved.search?.code)return {status:'not started'}
    const code=saved.search.code
    if(Date.now()>saved.search.until)return {status:'expired',total:saved.search.total}
    try{
      const p=await db.research.progress(user,code,0,true)
      const status=p.offset===p.total?'complete':p.active?'checking':saved.search.plugin||p.offset||p.current?'paused':'not started'
      return {status,code,job:jobRef(code),total:p.total,checked:p.offset,rows:p.rows,cached:p.cached||[]}
    }catch(e){
      if(e instanceof RangeError)return {status:'expired',total:saved.search.total}
      throw e
    }
  }
  const listing=(name,r)=>({vendor_id:r.vendor,vendor:name,match:r.result.match,product:r.result.variant||null,reference:r.result.sku||null,
    pack:r.result.pack||null,price:r.result.amount||'Unknown',currency:r.result.currency||null,tax:r.result.tax||null,
    source:r.result.url||null,checked:r.result.checked_at?.slice(0,10)||null})
  function exampleRows(w,saved){
    return w.listings.map(v=>({vendor_id:v.id,vendor:v.name,website:v.domain||null,product:v.variant,reference:v.sku,pack:v.pack,
      price:v.amount==null?'Unknown':String(v.amount),currency:v.amount==null?null:v.currency,tax:v.amount==null?null:v.tax,
      quantity:v.amount==null?null:'Total for both vials, before delivery',source:v.source,checked:v.checked_at,selected:saved.selected.includes(v.id)}))
  }
  async function progressView(user,w,saved,from=0){
    if(saved.id==='example'){
      const rows=exampleRows(w,saved)
      return {project:'LAB-101',status:'complete',fictional_example:true,checked:rows.length,outstanding:0,total:rows.length,results:rows.slice(from),next_rows:[]}
    }
    const job=await jobState(user,saved)
    if(!job.code)return {project:outId(saved.id),status:job.status,...(job.total?{total:job.total}:{}),results:[],next_rows:[]}
    const names=new Map((await db.catalogues(saved.pid)&&await db.directory()).map(v=>[v.vendor_id,v.name]))
    const ids=await db.research.scope(user,job.code),order=new Map(ids.map((id,i)=>[id,i]))
    const done=job.rows.sort((a,b)=>order.get(a.vendor)-order.get(b.vendor)).slice(from,from+25)
    const next=job.status==='complete'?{rows:[],criteria:{}}:await db.research.batch(user,job.code,10)
    return {project:outId(saved.id),job:job.job,status:job.status,checked:job.checked,outstanding:job.total-job.checked,total:job.total,
      results:done.map(r=>listing(names.get(r.vendor),r)),next_cursor:from+done.length<job.checked?from+done.length:null,
      next_rows:next.rows.map(v=>({vendor_id:v.vendor_id,vendor:v.name,website:v.domain,catalogue:v.catalogue||null})),
      ...(next.rows.length?{search_terms:{product:productOf(db,saved.pid).label,...next.criteria,country:next.country}}:{})}
  }

  const read={
    async screen(user,ctx,a){
      const w=await load(user)
      const shown=await store.panel(user,host,a.panel_instance||ctx.instance)
      const id=a.project||shown?.screen?.project
      if(!id)return {screen:null,projects:projectList(w),note:'No project is in view. Ask the buyer which project they mean.'}
      return {screen:shown?.screen?.step||null,...projectView(db,w,projectIn(w,id))}
    },
    async vendors(user,ctx,a){
      const w=await load(user),saved=live(projectIn(w,a.project)),limit=a.limit||25,offset=a.cursor||0
      if(saved.id==='example'){
        const rows=exampleRows(w,saved)
        return {project:'LAB-101',fictional_example:true,total:rows.length,vendors:rows.slice(offset,offset+limit),next_cursor:null,
          note:'Fixed fictional listings. A listed price is not a quote. Unknown means no price was listed.'}
      }
      if(!saved.finalized)refuse('Confirm the product details first. Vendors appear in Step 2.')
      const country=w.snapshot.values[saved.id].country,job=await jobState(user,saved)
      const page=await db.list({product_id:saved.pid,country,offset,limit})
      const checked=new Map((job.rows||[]).map(r=>[r.vendor,r.result])),cached=new Map((job.cached||[]).map(r=>[r.vendor,r.listing]))
      const sku=w.snapshot.values[saved.id].catalog_id
      const rows=page.candidates.map(v=>{
        const seen=checked.get(v.vendor_id)||cached.get(v.vendor_id)||v.evidence.find(x=>x.kind==='price'&&!x.fingerprint&&sku&&x.sku===sku&&Date.now()-Date.parse(x.checked_at)<86400000)
        const ships=v.evidence.find(x=>x.ships_to_country!==undefined)?.ships_to_country
        return {vendor_id:v.vendor_id,vendor:v.display_name,website:v.domain||null,product:seen?.variant||null,reference:seen?.sku||null,pack:seen?.pack||null,
          match:seen?.match||null,price:seen?.amount||'Unknown',currency:seen?.amount?seen.currency:null,tax:seen?.amount?seen.tax:null,
          source:seen?.url||null,checked:seen?.checked_at?.slice(0,10)||null,
          ships_to_country:ships===true?'confirmed':ships===false?'no':'to be confirmed by the vendor',selected:saved.selected.includes(v.vendor_id)}
      })
      const added=offset?[]:saved.edits.filter(v=>v.id.startsWith('custom-')).map(v=>({vendor_id:v.id,vendor:v.name,website:v.domain,price:'Unknown',added_by_buyer:true,selected:saved.selected.includes(v.id)}))
      return {project:outId(saved.id),product:productOf(db,saved.pid).label,delivery_country:country,vendors:[...added,...rows],next_cursor:page.next_offset,
        checks:job.status,note:'Saved listings. A listing does not confirm stock, and a listed price is not a quote.'}
    },
    async progress(user,ctx,a){
      const w=await load(user)
      return progressView(user,w,live(projectIn(w,a.project)),a.cursor||0)
    },
    async quotes(user,ctx,a){
      const w=await load(user),{rows}=await flow.dashboard(user,{action:'dashboard',offset:a.cursor||0,summary:true})
      return {quotes:rows.map(r=>{
        const saved=w.snapshot.reqs.find(x=>x.approved===r.id)
        return {quote:r.example?'LAB-101':r.id,project:saved?outId(saved.id):null,title:saved?.title||r.spec.title,code:r.spec.code,created:r.created?new Date(r.created).toISOString().slice(0,10):null,
          status:r.cancelled?'cancelled':r.declined?'declined by TrialAgents':r.example?'fictional example':r.sent?'sent to vendors':'with TrialAgents for review',
          vendors:(r.vendors||[]).length,replied:(r.vendors||[]).filter(v=>v.replied).length}
      }),next_cursor:rows.length===30?(a.cursor||0)+30:null}
    },
    async quote(user,ctx,a){
      const w=await load(user)
      const id=a.quote==='LAB-101'?w.snapshot.reqs.find(r=>r.id==='example')?.approved:a.quote
      const {rows}=await flow.dashboard(user,{action:'dashboard',requestId:id||'none'})
      const row=rows.find(r=>r.id===id)
      if(!row)refuse('That quote was not found. It may be archived under Settings → Archived quotes.')
      return quoteView(w,row,a.vendor)
    }
  }
  const projectList=w=>w.snapshot.reqs.filter(r=>!r.archived).slice(0,30).map(r=>({project:outId(r.id),title:r.title,step:steps[(r.view||1)-1],
    status:r.approved?'submitted':r.finalized?'details confirmed':'draft'}))
  const prepare={
    async identify(user,ctx,a){
      const found=await labCall(db,'identify',{sentence:a.phrase})
      const show=p=>({product_id:p.product_id,label:p.label,category:p.category_id})
      return found.matches.length===1?{match:show(productOf(db,found.matches[0]))}:
        found.matches.length?{matches:found.matches.map(id=>show(productOf(db,id))),note:'Ask the buyer which product they mean.'}:
        {matches:[],products:db.menu.map(show),note:'No single match. Choose with the buyer.'}
    },
    async form(user,ctx,a){
      const p=productOf(db,a.product_id),form=buyerForm(p),kinds=Object.keys(form.variants)
      const kind=a.variant||kinds[0]
      if(!kinds.includes(kind))refuse('Choose a variant from '+kinds.join(', ')+'.')
      return {product_id:p.product_id,product:p.label,variant:kind,variants:kinds,...(form.manualReview?{note:'Priced by manual estimate. Technical details are excluded.'}:{}),
        fields:form.variants[kind].filter(f=>f.key!=='anonymous').map(f=>({field:f.key,label:f.label,type:f.type,required:!!f.mandatory,...(f.choices?{choices:f.choices}:{}),
          ...Object.fromEntries(['visible_if','required_if','require_when','paired_with'].filter(k=>f[k]).map(k=>[k,f[k]]))})),
        country:'Required. Pass it separately as a two-letter code.'}
    },
    async validate(user,ctx,a){
      const saved={pid:a.product_id,variants:{}},values={}
      productOf(db,a.product_id)
      applyAnswers(db,saved,values,a)
      const state=formState(db,saved,values)
      const missing=state.missing.map(f=>({field:f[0],label:f[1],...(f[4]&&f[0]!=='country'?{choices:f[4]}:{})}))
      // Private details are checked even when the draft is incomplete.
      const checked=await checkDetails(state.p,{answers:answersOf(state.req,state.values),country:state.values.country})
      const wrong=problems(state,Object.fromEntries(Object.entries(checked.errors).filter(([k])=>state.complete||['disclosure','review','comment'].includes(k.split('.').pop()))))
      return {product_id:a.product_id,ready:state.complete&&(!!checked.preview||checked.status==='manual specification review'),missing,problems:wrong,...(checked.preview?{preview:checked.preview}:{}),saved:false}
    }
  }

  const write={
    create:(user,ctx,a)=>{
      const p=productOf(db,a.product_id)
      return change(user,ctx,'create',a,async()=>async w=>{
        const s=w.snapshot,n=s.n+1,id='n'+n
        if(s.reqs.length>=400)refuse('This account has too many saved projects. Archive is not enough. Ask support for help.')
        const saved={id,title:a.title?.trim()||p.label+' quote',view:1,anon:true,selected:[],edits:[],pid:p.product_id,open:null,finalized:false,finalizedOn:'',
          drafts:{},variants:{},extraOpen:false,archived:false,search:null}
        const values={}
        applyAnswers(db,saved,values,a)
        s.n=n
        s.sel=id
        s.reqs.unshift(saved)
        s.values[id]=values
        return {project:id,step:1,result:latest=>({...projectView(db,latest,saved),saved:true,note:'Saved as a new draft. No vendors were contacted.'})}
      })
    },
    edit:(user,ctx,a)=>{
      const c=a.changes
      const {confirm_details,select_vendors,deselect_vendors,clear_selection,...fields}=c
      const editing=Object.keys(fields).length>0
      if(confirm_details===false)refuse('Leave out confirm_details unless the buyer confirms the details.')
      const mutate=w=>{
        const saved=current(w,a),values=w.snapshot.values[saved.id]
        if(saved.id==='example'&&(editing||confirm_details))refuse('LAB-101 has fixed details. Only its vendor selection can change.')
        if(saved.finalized&&(Object.keys(fields).some(k=>k!=='title')||confirm_details))refuse('These details are confirmed and locked. Create a new draft for a different request.')
        if(fields.title)saved.title=fields.title.trim()
        if(fields.product_id&&fields.product_id!==saved.pid){
          productOf(db,fields.product_id)
          saved.drafts??={}
          if(saved.pid)saved.drafts[saved.pid]={values:{...values},variants:saved.variants}
          const kept=saved.drafts[fields.product_id]
          for(const key of Object.keys(values))delete values[key]
          Object.assign(values,kept?.values||{})
          saved.variants=kept?.variants||{}
          saved.pid=fields.product_id
        }
        if(fields.answers||fields.variant||fields.country||fields.clear_fields){
          if(!saved.pid)refuse('Choose a product first.')
          applyAnswers(db,saved,values,fields)
        }
        return {saved,values}
      }
      return change(user,ctx,'edit',a,async before=>{
        const trial=structuredClone(before),{saved:draftOf,values:now}=mutate(trial)
        let state,checked
        if(confirm_details){
          if(!draftOf.pid)refuse('Choose a product first.')
          state=formState(db,draftOf,now)
          checked=await checkState(state)
        }
        let known
        if(select_vendors){
          if(!draftOf.finalized&&!confirm_details)refuse('Confirm the product details before choosing vendors.')
          known=new Set([...(draftOf.id==='example'?before.listings.map(v=>v.id):(await db.directory()).map(v=>v.vendor_id)),...draftOf.edits.map(v=>v.id)])
          if(select_vendors.some(id=>!known.has(id)))refuse('Choose vendor IDs from the vendor list.')
        }
        return async w=>{
          const {saved,values}=mutate(w)
          if(checked)confirmDetails(saved,values,state,checked)
          const picks=new Set(clear_selection?[]:saved.selected)
          for(const id of deselect_vendors||[])picks.delete(id)
          for(const id of select_vendors||[])picks.add(id)
          saved.selected=[...picks]
          return {project:saved.id,step:saved.view,result:latest=>({...projectView(db,latest,saved),saved:true})}
        }
      })
    },
    async start(user,ctx,a){
      const w=await load(user)
      const example=projectIn(w,a.project)
      if(example.id==='example')return {...await progressView(user,w,live(example)),mode:'fixture',note:'Built-in example results. Nothing was looked up, saved or sent.'}
      if((a.scope==='vendors')!==!!a.vendor_ids)refuse('Use vendor_ids together with scope vendors.')
      await change(user,ctx,'start',a,async before=>{
        const trial=structuredClone(before),draftOf=current(trial,a)
        if(!draftOf.pid)refuse('Choose a product first.')
        const state=formState(db,draftOf,trial.snapshot.values[draftOf.id])
        const checked=await checkState(state)
        if(!checked.preview)refuse('Price checks are unavailable for this manual estimate. The buyer can still request quotes.')
        const all=[]
        for(let offset=0;offset!=null;){
          const page=await db.list({product_id:draftOf.pid,offset,limit:100})
          all.push(...page.candidates.map(v=>v.vendor_id))
          offset=page.next_offset
        }
        if(a.scope==='current'&&(!draftOf.search?.code||Date.now()>draftOf.search.until))refuse('There is no check to resume. Choose the range to check.')
        const wanted=a.scope==='current'?await db.research.scope(user,draftOf.search.code):a.scope==='all'?all:all.filter(id=>(a.scope==='selected'?draftOf.selected:a.vendor_ids).includes(id))
        if(!wanted.length)refuse(a.scope==='selected'?'Select at least one listed vendor first.':'Choose vendor IDs from the vendor list.')
        return async(latest,on)=>{
          const saved=current(latest,a),values=latest.snapshot.values[saved.id]
          if(!saved.finalized)confirmDetails(saved,values,state,checked)
          let code
          const old=saved.search?.code&&Date.now()<saved.search.until?saved.search.code:null
          if(old)try{
            const same=JSON.stringify(await on.research.scope(user,old))===JSON.stringify(wanted)
            const {offset,total}=await on.research.progress(user,old)
            if(same&&(offset<total||!a.refresh))code=old
          }catch(e){if(!(e instanceof RangeError))throw e}
          if(!code){
            const job=await on.research.begin(user,saved.pid,checked.country,checked.preview,a.scope==='all'?null:wanted)
            code=job.code
            saved.search={code,total:job.total,until:Date.now()+86400000,plugin:true}
          }
          await on.research.resume(user,code)
          saved.view=2
          return {project:saved.id,step:2,result:()=>({project:saved.id})}
        }
      })
      const after=await load(user),view=await progressView(user,after,projectIn(after,a.project))
      return {...view,revision:revisionOf(after.snapshot,a.project),
        note:view.status==='complete'?'These checks are already complete. Repeat them only if the buyer asks.':'Check these rows in order using public vendor pages and save each result. Stop if a save is refused.'}
    },
    async save(user,ctx,a){
      const {workspace_context,request_id,project,job,...found}=a
      const w=await load(user),saved=live(projectIn(w,project))
      if(saved.id==='example')refuse('LAB-101 has fixed results. Nothing can be saved to it.')
      const input={project,job,...found},earlier=await store.replay(user,'save',request_id,input)
      if(!earlier){
        const state=await jobState(user,saved)
        if(state.job!==job)refuse('This check is no longer current. Read the progress again.')
        if(state.status==='complete')refuse('This check is complete.')
        if(state.status==='paused'&&!(await db.research.progress(user,state.code)).current)refuse('The check was stopped. Continue only if the buyer asks to resume.')
        const expected=(await db.research.scope(user,state.code))[state.checked]
        if(expected!==a.vendor_id)refuse('Save the rows in order. The next vendor is '+expected+'.')
        try{await db.research.finish({...found,code:state.code},x=>observation(db,x),{stay:true})}
        catch(e){
          if(!(e instanceof RangeError)||e instanceof Refused)throw e
          refuse('The result was not saved. Use an official page of this vendor opened within the last hour, exact public prices and a company role inbox, or save unknown.')
        }
        await store.remember(user,'save',request_id,input,{saved:true})
      }
      return {saved:true,vendor_id:a.vendor_id,...await progressView(user,w,saved,Math.max(0,(await jobState(user,saved)).checked-1))}
    }
  }
  const search=async(user,ctx,a)=>{
    productOf(db,a.product_id)
    return catalogue(a.product_id,commercial(a.query.replace(/^RRID:\s*/i,'')))
  }
  async function open(user,ctx,a,session){
    const w=await load(user)
    let saved=null,screen=a.screen
    if(a.quote){
      saved=a.quote==='LAB-101'?projectIn(w,'LAB-101'):w.snapshot.reqs.find(r=>r.approved===a.quote)
      if(!saved){
        const {rows}=await flow.dashboard(user,{action:'dashboard',requestId:a.quote,summary:true})
        if(!rows.length)refuse('That quote was not found.')
      }
      screen??='quotes'
    }
    if(a.project)saved=projectIn(w,a.project)
    if(saved)live(saved)
    const general=['settings','archived','team','support'].includes(screen)
    if(!saved&&!a.quote&&!general&&screen!=='quotes')saved=projectIn(w,w.snapshot.sel)
    const instance=randomUUID(),step=saved?screen&&!general?steps.indexOf(screen)+1:saved.view:null
    const workspace_context=tokens.issue('workspace',user,session,instance)
    const url=app+(screen==='team'?'/#settings/team':general?'/#settings':saved?'/#project/'+saved.id+'/'+step:'/#quotes')
    const result={workspace_context,panel_instance:instance,screen:general?screen:saved?steps[step-1]:'quotes',
      ...(saved?{current:projectView(db,w,saved)}:{}),projects:projectList(w),open_app:url,...(screen==='team'?{note:appOnly}:{})}
    if(result.current)result.current.step=steps[step-1]
    return {result,meta:{panel_context:tokens.issue('panel',user,session,instance),instance,
      destination:{screen:general?screen:saved?steps[step-1]:'quotes',project:saved?.id||null,quote:saved?null:a.quote||null}}}
  }

  // Panel operations.
  const forPanel=w=>({key:'panel',version:w.version,listings:w.listings,
    snapshot:{...w.snapshot,reqs:w.snapshot.reqs.map(r=>({...r,search:r.search?{code:jobRef(r.search.code),total:r.search.total,until:r.search.until,plugin:!!r.search.plugin}:null}))}})
  const codeFor=(w,job)=>w.snapshot.reqs.find(r=>r.search&&jobRef(r.search.code)===job)?.search.code||refuse('This price check has ended.')
  const need=(a,...keys)=>{for(const k of keys)if(a[k]===undefined)refuse('Add '+k+'.')}
  const panelRead={
    async workspace(user){
      const w=await load(user)
      return {menu:db.menu,groups:db.groups,account:{name:[user.firstName,user.lastName].filter(Boolean).join(' '),email:user.email},workspace:forPanel(w)}
    },
    async workspace_revision(user,ctx,a){
      const revision=await store.version(user),shown=await store.panel(user,host,ctx.instance)
      const result={revision,changed:revision!==a.knownRevision,target:shown?.target||null}
      if(a.project){
        const w=await load(user)
        result.project_revision=revisionOf(w.snapshot,projectIn(w,a.project).id)
      }
      return result
    },
    form(user,ctx,a){need(a,'product_id');return buyerForm(productOf(db,a.product_id))},
    async details(user,ctx,a){
      need(a,'product_id','answers')
      const {status,errors,preview}=await checkDetails(productOf(db,a.product_id),a)
      return {status,search:null,canReview:!!preview,errors:Object.fromEntries(Object.keys(errors).map(k=>[k,true]))}
    },
    vendors(user,ctx,a){need(a,'product_id');return vendorPage(db,productOf(db,a.product_id),a)},
    directory:async()=>({vendors:await db.directory()}),
    async prices(user,ctx,a){
      need(a,'job')
      const progress=await db.research.progress(user,codeFor(await load(user),a.job),a.offset||0,a.restore===true)
      return buyerView(progress)
    },
    async quotes(user,ctx,a){const {rows,mailReady}=await flow.dashboard(user,{action:'dashboard',offset:a.offset||0,summary:true});return {rows,mailReady}},
    async quote(user,ctx,a){need(a,'quote');const {rows,mailReady}=await flow.dashboard(user,{action:'dashboard',requestId:a.quote});return {rows,mailReady}},
    async revision(user,ctx,a){
      need(a,'quote')
      const revision=await store.marker(user,a.quote)
      if(!revision)refuse('This request is unavailable.')
      return {revision,changed:revision!==a.knownRevision}
    }
  }
  const controls={
    lab_panel_read:(user,ctx,a)=>panelRead[a.mode](user,ctx,a),
    async lab_panel_state(user,ctx,a){
      if(a.action==='screen'){
        need(a,'step')
        await store.screen(user,host,ctx.instance,{project:a.project||null,step:a.step})
        return {ok:true}
      }
      need(a,'base','version','snapshot')
      const w=await load(user),s=a.snapshot
      if(!Array.isArray(s.reqs))refuse('The project could not be saved.')
      // The panel never holds the private search code. Keep the stored job for the same project.
      for(const r of s.reqs){
        const stored=w.snapshot.reqs.find(x=>x.id===r?.id)
        r.search=r.finalized&&stored?.search||null
      }
      return db.projects.save(user,{key:w.key,base:a.base,version:a.version,snapshot:s})
    },
    async lab_panel_review(user,ctx,a){
      const w=await load(user),saved=live(projectIn(w,a.project)),data=saved.reviewData
      if(!saved.finalized||!data)refuse('Confirm the product details first.')
      const p=productOf(db,saved.pid),{preview}=await checkDetails(p,data)
      if(!preview)refuse('Check the product details before continuing.')
      const result=await flow.review(user,{...data,name:a.name||'',org:a.org||'',targets:a.targets},preview,p)
      return {...buyerView(result),confirmation:tokens.confirmation(user,ctx.instance,result.reviewId)}
    },
    async lab_panel_submit(user,ctx,a){
      if(!tokens.confirms(user,ctx.instance,a.review,a.confirmation))refuse('Review the request again before submitting.')
      const result=await flow.approve(user,{approve:true,anonymous:a.anonymous,reviewId:a.review})
      wake(true)
      if(result.limit)refuse(limitText)
      return {id:result.id}
    },
    async lab_panel_cancel(user,ctx,a){
      if(a.target==='quote'){
        need(a,'quote')
        return flow.dashboard(user,{action:'cancel',id:a.quote})
      }
      need(a,'project')
      const saved=projectIn(await load(user),a.project)
      if(saved.search?.code)await db.research.stop(user,saved.search.code)
      return {ok:true}
    },
    async lab_panel_followup(user,ctx,a){
      const w=await load(user)
      if(w.snapshot.reqs.find(r=>r.id==='example')?.approved===a.quote)refuse('LAB-101 is fictional. Follow-ups are unavailable.')
      const result=await flow.followup(user,{confirm:true,id:a.request_id,target:a.target,requestId:a.quote,message:a.message})
      wake(true)
      return result
    },
    lab_panel_document:(user,ctx,a)=>flow.dashboard(user,{action:'document',id:a.document})
  }

  const direct=host==='chatgpt'?{read_lab_screen:read.screen,identify_lab_product:prepare.identify,get_lab_form:prepare.form,validate_lab_details:prepare.validate,
    create_lab_draft:write.create,update_lab_draft:write.edit,start_lab_checks:write.start,list_lab_vendors:read.vendors,search_lab_catalogue:search,
    read_lab_progress:read.progress,save_lab_result:write.save,list_lab_quotes:read.quotes,read_lab_quote:read.quote}:
    {create_lab_draft:write.create,edit_lab_draft:write.edit,start_lab_checks:write.start,search_lab_catalogue:search,save_lab_result:write.save}
  // Grouped Claude reads accept only the fields of the chosen operation.
  const grouped={read_lab:['what',read,{screen:[[],['project','panel_instance']],vendors:[['project'],['cursor','limit']],progress:[['project'],['cursor']],quotes:[[],['cursor']],quote:[['quote'],['vendor']]}],
    prepare_lab_details:['action',prepare,{identify:[['phrase'],[]],form:[['product_id'],['variant']],validate:[['product_id','answers'],['variant','country']]}]}
  const reply=(result,extra={})=>({structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}],...extra})

  return {
    // Give a new account its projects and LAB-101 as part of sign-in, before any tool runs.
    provision:user=>db.projects.load(user),
    async call(user,name,args={},session){
      const spec_=model.get(name)||panel.get(name)
      if(!spec_)refuse('Unknown tool.')
      if(!panel.has(name)&&args?.workspace_context===undefined&&spec_.inputSchema.required.includes('workspace_context'))refuse('Call open_lab first and pass its workspace_context.')
      validate(spec_.inputSchema,args)
      if(panel.has(name)){
        const ctx=tokens.read(args.panel_context,user,session,['panel'])
        if(!ctx)refuse('This control works only in the open Lab panel. Open Lab again.')
        const {panel_context,...input}=args
        const result=await controls[name](user,ctx,input)
        // Presentation data only. The host keeps result metadata away from the conversation.
        return {structuredContent:{ok:true},content:[{type:'text',text:'Done.'}],_meta:{lab:{result}}}
      }
      if(name==='open_lab'){
        const {result,meta}=await open(user,null,args,session)
        return reply(safe(result),{_meta:{lab:meta}})
      }
      let ctx=null
      if(args.workspace_context){
        ctx=tokens.read(args.workspace_context,user,session,['workspace','panel'])
        if(!ctx)refuse('This workspace reference has expired or belongs to another conversation. Call open_lab and use the new workspace_context.')
      }
      let work=direct[name]
      const group=host==='claude'&&grouped[name]
      if(group){
        const [selector,handlers,fields]=group,chosen=args[selector],[must,may]=fields[chosen]
        need(args,...must)
        const extra=Object.keys(args).find(k=>!['workspace_context',selector,...must,...may].includes(k))
        if(extra)refuse('Remove '+extra+'. It does not apply to '+chosen+'.')
        work=handlers[chosen]
      }
      return reply(safe(await work(user,ctx,args)))
    }
  }
  // Model-visible text never includes an address, a private vendor link or a search code.
  function safe(value){return buyerView(pluginResult(value))}
}

const money=value=>value!==''&&value!=null&&Number.isFinite(+value)?Math.round(+value*100)/100:null
function quoteView(w,row,only){
  const saved=w.snapshot.reqs.find(r=>r.approved===row.id)
  const vendors=(row.vendors||[]).map(v=>{
    const thread=v.answers||[],offer=thread.find(a=>['yes','alt','no'].includes(a.response.choice)),d=offer?.response,f=d?.f
    const offered=['yes','alt'].includes(d?.choice)
    const items=offered?money(f?.price):null,delivery=offered?money(f?.delivery):null
    const total=items!=null&&delivery!=null?Math.round((items+delivery)*100)/100:null
    const expired=offered&&f?.valid?f.valid<day():null
    const newer=!!offer&&thread[0]!==offer
    return {vendor:v.company,website:v.domain||null,status:d?.shipping===false?'cannot ship':d?.choice==='no'?'declined':offered?(d.choice==='alt'?'offered an alternative':'offer received'):v.state,
      ...(offered?{offer:{received:String(new Date(offer.at).toISOString()).slice(0,10),item_price:items,delivery_price:delivery,delivered_total:total,currency:'EUR',
        working_days:f.lead?Number(f.lead):null,valid_until:f.valid||null,expired,ships_to:d.shipping?d.destination:'unconfirmed',reference:f.ref||null,
        ...(f.alt?{alternative:f.alt}:{}),notes:f.notes||null,...(newer?{newer_message:true}:{})}}:{}),
      ...(d?.reason?{reason:d.reason}:{}),
      messages:[...thread.filter(a=>a!==offer).map(a=>({from:'vendor',date:new Date(a.at).toISOString().slice(0,10),kind:a.response.choice,
          text:String(a.response.text||a.response.f?.notes||a.response.reason||'').slice(0,1200),...(a.response.needsReview?{verify_sender:true}:{})})),
        ...(v.outgoing||[]).map(o=>({from:'buyer',date:new Date(o.at).toISOString().slice(0,10),kind:o.kind==='vendor'?'original request':'follow-up',state:o.state,text:String(o.text||'').slice(0,600)}))]
        .sort((x,y)=>y.date.localeCompare(x.date)).slice(0,8)}
  })
  const chosen=only?vendors.filter(v=>v.vendor.toLowerCase()===only.trim().toLowerCase()):vendors
  if(only&&!chosen.length)refuse('That vendor is not part of this quote.')
  // Compare complete, as-specified offers with confirmed shipping. Expired offers stay visible and flagged.
  const comparable=vendors.filter(v=>v.offer&&v.status==='offer received'&&v.offer.delivered_total!=null&&v.offer.ships_to===row.spec.region&&!v.offer.newer_message)
  const lowest=(get,unit)=>{
    const best=comparable.filter(v=>get(v)!=null).sort((a,b)=>get(a)-get(b))[0]
    return best?{vendor:best.vendor,...unit(best),expired:best.offer.expired}:null
  }
  return {quote:row.example?'LAB-101':row.id,project:saved?outId(saved.id):null,title:saved?.title||row.spec.title,code:row.spec.code,...(row.example?{fictional_example:true}:{}),
    status:row.cancelled?'cancelled':row.declined?'declined by TrialAgents':row.sent||row.example?'sent':'with TrialAgents for review',
    requested:row.spec.rows.map(([field,value])=>({field,value})),deliver_to:row.spec.region,...(row.spec.due?{reply_by:row.spec.due}:{}),
    vendors:chosen,
    ...(comparable.length&&!only?{comparison:{basis:'Complete offers as specified with confirmed shipping, including expired offers, which are flagged. Prices cover the full requested quantity.',
      lowest_item_price:lowest(v=>v.offer.item_price,v=>({amount:v.offer.item_price,currency:'EUR'})),
      lowest_delivered_total:lowest(v=>v.offer.delivered_total,v=>({amount:v.offer.delivered_total,currency:'EUR'})),
      shortest_lead_time:lowest(v=>v.offer.working_days,v=>({working_days:v.offer.working_days}))}}:{})}
}

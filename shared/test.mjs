import {adminScreening} from './outreach.mjs'
import {provisionStripe,provisionMail} from './providers.mjs'
import {configureBilling} from './accounts.mjs'
import {PGlite} from '@electric-sql/pglite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {install,root} from './store.mjs'
import {call} from './tools.mjs'
{
  const spec={pid:'lab_glove',title:'Gloves',rows:[['Comment','Routine use']]}
  assert.match(adminScreening(spec),/No automated flags/)
  assert.match(adminScreening({}),/Incomplete request/)
  assert.match(adminScreening({...spec,pid:'primary_cell',title:'Human cells'}),/donor permissions/)
  assert.match(adminScreening({...spec,pid:'gene_synthesis'}),/genetic material/)
  const alert=adminScreening({...spec,rows:[['Comment','RESTRICTED — biohazard test private-string']]})
  assert.match(alert,/Review required.*hazard.*Authorization/)
  assert(!alert.includes('private-string'))
}
const pg=new PGlite()
function adapter(c){
  return {unsafe:async(s,args)=>(await c.query(s,args)).rows,begin:fn=>pg.transaction(t=>fn(adapter(t)))}
}
await pg.exec("CREATE TABLE public.products(id integer); INSERT INTO public.products VALUES (7); CREATE SCHEMA other; CREATE TABLE other.observations(id integer);")
const sql=adapter(pg)
const archive=readFileSync(root()+'/catalogue.json.gz')
const db=await install(sql,archive)
assert.equal(db.menu.length,46)
assert.equal((await db.directory()).length,1021)
assert.equal(db.menu.filter(p=>p.category_id==='dna').length,7)
assert.equal(db.menu.filter(p=>p.category_id==='rna').length,5)
const owner={id:'owner',email:'owner@example.invalid'},guest={id:'guest',email:'guest@example.invalid'}
const originalFetch=globalThis.fetch
try{
  const setup=await provisionStripe(async (path,{body})=>{
    if(!body)return Response.json({data:[]})
    if(path==='/prices'){
      assert.equal(body.get('unit_amount'),'4900')
      assert.equal(body.get('currency'),'usd')
      return Response.json({active:true,id:'price_lab',unit_amount:4900,currency:'usd',recurring:{interval:'month',interval_count:1},metadata:{lab_plan:'team'},livemode:false})
    }
    assert.equal(body.get('features[subscription_cancel][mode]'),'at_period_end')
    return Response.json({active:true,id:'portal_lab',features:{subscription_cancel:{enabled:true}}})
  },'test')
  assert.equal(setup.portal,'lab_only')
  const mail=await provisionMail('fake',async url=>{
    if(url.includes('domains?'))return Response.json({data:[{name:'mail.trialagents.com',status:'verified',capabilities:{sending:'enabled',receiving:'enabled'}}]})
    if(url.includes('webhooks?'))return Response.json({data:[]})
    return Response.json({signing_secret:'whsec_mock'})
  })
  assert.equal(mail.hook,'created')
  configureBilling({enabled:()=>true,request:(path,args)=>globalThis.fetch("https://example.invalid/v1"+path,args)})

  const price={id:'monthly',unit_amount:4900,currency:'usd',recurring:{interval:'month',interval_count:1}}
  let status='active'
  globalThis.fetch=async (url,args)=>{
    if(url.endsWith('/checkout/sessions')){
      assert.equal(args.body.get('line_items[0][price]'),'price_lab')

      assert.equal(args.body.get('metadata[lab_owner]'),owner.id)
    }
    const data={
      'prices/monthly':price,
      'checkout/sessions':{id:'sample',url:'https://example.invalid/pay'},
      'checkout/sessions/sample':{status:'complete',client_reference_id:'owner',subscription:'sub',customer:'customer'},
      'subscriptions/sub':{status,metadata:{lab_owner:'owner'},items:{data:[{price}]}}
    }[url.split('/v1/')[1]]
    assert(data)
    return Response.json(data)
  }
  assert.equal((await db.manage(owner,{action:'checkout'})).url,'https://example.invalid/pay')
  assert((await db.account(owner)).paid)
  const {code}=await db.manage(owner,{action:'invite'})
  assert((await db.manage(guest,{action:'join',code})).paid)
  await db.manage(owner,{action:'remove',email:guest.email})
  assert(!(await db.account(guest)).paid)
  await assert.rejects(db.manage(guest,{action:'join',code}))
  price.unit_amount=490
  await assert.rejects(db.account(owner))
  status='canceled'
  assert(!(await db.account(owner)).paid)
}finally{
  globalThis.fetch=originalFetch
  configureBilling(null)
}
const buyerForms=JSON.parse(readFileSync(root()+'/buyer-forms.json','utf8'))
let total=0
for(const p of db.menu){
  const key={product_id:p.product_id}
  const catalogues=await db.catalogues(p.product_id)
  assert(catalogues.length && catalogues.some(x=>x.url?.startsWith('https://')))
  assert(catalogues.every(x=>x.name&&!x.email))
  const assistant=await call(db,'form',key)
  assert(assistant.fields&&assistant.instructions&&assistant.scope)
  const buyer=buyerForms[p.product_id]
  assert.deepEqual(Object.keys(buyer).sort(),['manualReview','variants'])
  assert.deepEqual(Object.keys(buyer.variants),Object.keys(assistant.variants))
  for(const [kind,fields] of Object.entries(buyer.variants)){
    assert.deepEqual(fields.map(f=>f.key),assistant.variants[kind].map(f=>f.key))
    for(const f of fields){
      assert(f.label&&f.placeholder&&f.placeholder!==f.label)
      assert(!f.description&&!f.ai_instruction&&!f.instructions)
    }
  }
  let offset=0
  do{
    const page=await call(db,'search_vendors',{...key,country:'GB',offset,limit:100})
    assert(page.candidates.every(x=>x.search.length===2))
    total+=page.candidates.length
    offset=page.next_offset
  }while(offset!=null)
}
assert.equal(total,2506)
const sentence='Please quote medium laboratory gloves'
const {matches}=await call(db,'identify',{sentence})
assert.deepEqual(matches,['lab_glove'])
const product_id=matches[0]
for(const answers of [{size:'M'},{quantity:1,unit:'item'},{size:'M',quantity:0,unit:'item'},
  {size:'M',quantity:1,unit:'box'},{size:'M',quantity:1,unit:'box',pack_size:100}]){
  const missing=await call(db,'prepare',{product_id,sentence,answers,country:'GB'})
  assert(!missing.draft.preview&&!missing.discovery)
}
const draft=await call(db,'prepare',{product_id,sentence,answers:{size:'M',quantity:1,unit:'box',pack_size:100,pack_unit:'item'},country:'GB'})
assert.equal(draft.draft.preview.size,'M')
assert.equal(draft.eligible_for_dispatch,false)
// Approval, dispatch and delivery tests never contact a provider.
const {randomUUID,createHmac}=await import('node:crypto')
const sent=[]
let statusCode=200
const flow=db.workflow({verified:()=>true,ready:()=>true,admin:'admin@example.invalid',submit:async job=>{
  sent.push(job)
  return Response.json({id:randomUUID()},{status:statusCode})
}})
{
  const owner={id:'stream-test',email:'stream@example.invalid'}
  const other={id:'other-stream-test',email:'other@example.invalid'}
  const request=async user=>(await db.projects.load(user)).snapshot.reqs.find(r=>r.id==='example').approved
  const id=await request(owner),otherId=await request(other)
  const marker=async()=> (await flow.dashboard(owner,{requestId:id})).rows[0].revision
  const before=await marker()
  assert.match(before,/^[a-f0-9-]{36}$/)
  let listeners=0
  sql.listen=async(channel,notify,ready)=>{
    const remove=await pg.listen(channel,notify)
    listeners++
    ready()
    return {unlisten:async()=>{listeners--;await remove()}}
  }
  const controller=new AbortController()
  await assert.rejects(db.quoteStream(other,id,controller.signal),RangeError)
  assert.equal(listeners,0)
  const stream=await db.quoteStream(owner,id,controller.signal)
  const reader=stream.body.getReader()
  const read=async r=>{
    const timeout=setTimeout(()=>controller.abort(),3000)
    try{return new TextDecoder().decode((await r.read()).value)}finally{clearTimeout(timeout)}
  }
  assert.equal(await read(reader),'data: '+before+'\n\n')
  await sql.unsafe("UPDATE lab.targets SET state='Other' WHERE request=$1",[otherId])
  await assert.rejects(sql.begin(async t=>{
    await t.unsafe("UPDATE lab.targets SET state='Rollback' WHERE request=$1",[id])
    throw Error('rollback')
  }),/rollback/)
  assert.equal(await marker(),before)
  await sql.unsafe("UPDATE lab.targets SET state='Changed' WHERE request=$1",[id])
  const next=await marker()
  assert.notEqual(next,before)
  assert.equal(await read(reader),'data: '+next+'\n\n')
  controller.abort()
  assert.equal((await reader.read()).done,true)
  assert.equal(listeners,0)
  await sql.unsafe("UPDATE lab.responses SET details=details||'{\"test\":true}'::jsonb WHERE target IN (SELECT id FROM lab.targets WHERE request=$1)",[id])
  const latest=await marker()
  assert.notEqual(latest,next)
  const reconnected=(await db.quoteStream(owner,id,new AbortController().signal)).body.getReader()
  assert.equal(await read(reconnected),'data: '+latest+'\n\n')
  await reconnected.cancel()
  assert.equal(listeners,0)
  console.log('PASS quote revision, ownership, rollback, committed change, abort and reconnect')
}
{
  const user={id:'old-example',email:'old@example.invalid'}
  const {snapshot,listings,version}=await db.projects.load(user)
  const project=snapshot.reqs.find(r=>r.id==='example')
  const id=project.approved
  const old=listings.slice(0,3)
  project.archived=true
  project.selected=old.map(v=>v.id)
  project.edits=[{id:'custom-1',name:'Saved vendor',domain:'saved.example'}]
  const targets=(await flow.dashboard(user,{})).rows[0].vendors
  const west=targets.find(v=>v.company==='West')
  snapshot.shortlists=[{request:id,targets:targets.map(v=>v.id)}]
  await sql.unsafe("UPDATE lab.requests SET spec=jsonb_set(spec,'{listings}',$2::text::jsonb) WHERE id=$1",[id,JSON.stringify(old)])
  for(const [name,v] of [['Central',old[0]],['East',old[1]]])
    await sql.unsafe('UPDATE lab.targets SET vendor_id=$1,company=$2,address=$3 WHERE request=$4 AND company=$5',[v.id,v.name,v.email,id,name])
  await sql.unsafe('UPDATE lab.buyer_workspace SET snapshot=$1::text::jsonb WHERE buyer=$2',[JSON.stringify(snapshot),user.id])
  const updated=await db.projects.load(user)
  assert.notEqual(updated.version,version)
  assert.deepEqual(updated.listings,listings)
  const sample=updated.snapshot.reqs.find(r=>r.id==='example')
  assert.equal(sample.approved,id)
  assert(sample.archived)
  assert.deepEqual(sample.edits,project.edits)
  assert.deepEqual(sample.selected,listings.slice(2).map(v=>v.id))
  assert.deepEqual(updated.snapshot.shortlists[0].targets,[west.id])
  assert.deepEqual(await db.projects.load(user),updated)
  assert.deepEqual((await sql.unsafe('SELECT company FROM lab.targets WHERE request=$1 ORDER BY company',[id])).map(r=>r.company),['Central','East','West'])
  console.log('PASS existing example upgrade, saved edits, archive, shortlist and repeat load')
}
const buyer={id:'lab-only',email:'buyer@example.invalid'}
{
  const legacy={id:'legacy',email:'legacy@example.invalid'}
  const old={sel:'n1',n:1,values:{n1:{size:'M'}},reqs:[{id:'n1',title:'Keep this',view:1,edits:[],selected:[]}]}
  await sql.unsafe('INSERT INTO lab.buyer_workspace(buyer,version,snapshot) VALUES($1,$2,$3::text::jsonb)',
    [legacy.id,randomUUID(),JSON.stringify(old)])
  const migrated=await db.projects.load(legacy)
  assert.equal(migrated.snapshot.sel,'n1')
  assert.deepEqual(migrated.snapshot.reqs[0],old.reqs[0])
  assert.deepEqual(migrated.snapshot.values.n1,old.values.n1)
  assert.equal((await db.projects.load(legacy)).snapshot.reqs.length,2)
  assert.equal((await flow.dashboard(legacy,{})).rows.length,1)
  const owner=await db.projects.load(buyer)
  const snapshot={sel:'first',n:0,values:{first:{size:'M'}},reqs:[{id:'first',title:'Saved draft',view:1,pid:product_id,edits:[],selected:[]}]}
  const sample=owner.snapshot.reqs.find(r=>r.id==='example')
  assert.equal(sample.title,'Example quote')
  assert.deepEqual(owner.listings.map(v=>v.amount),[100,106,null,null,null])
  assert.deepEqual(sample.selected,owner.listings.slice(2).map(v=>v.id))
  const dashboard=await flow.dashboard(buyer,{})
  assert.equal(dashboard.used,0)
  assert.equal(dashboard.rows.length,1)
  assert.equal((await flow.dashboard(legacy,{requestId:sample.approved})).rows.length,0)
  assert.equal((await flow.dashboard(buyer,{requestId:sample.approved})).rows.length,1)
  assert(dashboard.rows[0].vendors.every(v=>v.answers.length===1&&!v.receipt))
  assert.deepEqual(dashboard.rows[0].vendors.map(v=>v.company),['Central','East','West'])
  const directory=await flow.dashboard(buyer,{summary:true})
  assert(directory.rows[0].vendors.every(v=>v.replied&&!v.answers))
  snapshot.shortlists=[{request:sample.approved,targets:dashboard.rows[0].vendors.slice(0,2).map(v=>v.id)}]
  if(process.env.LAB_TEST_SAMPLE)(await import('node:fs')).writeFileSync(process.env.LAB_TEST_SAMPLE,JSON.stringify({owner,dashboard}))
  snapshot.reqs.push({...sample,archived:true,selected:['outside'],
    edits:[{id:'outside',name:'Extra',domain:'extra.example'}]})
  snapshot.values.example=owner.snapshot.values.example
  const write={key:owner.key,base:owner.version,version:randomUUID(),snapshot}
  assert.deepEqual(await db.projects.save(buyer,write),{version:write.version})
  assert.deepEqual((await db.projects.load(buyer)).snapshot,snapshot)
  assert.deepEqual((await db.projects.load(buyer)).snapshot.reqs[1].selected,['outside'])
  assert.equal((await db.projects.load(buyer)).snapshot.reqs[1].edits[0].domain,'extra.example')
  assert.equal((await flow.dashboard(buyer,{})).rows.length,0)
  assert.notEqual((await db.projects.load(guest)).snapshot.reqs[1].approved,sample.approved)
  assert.equal((await db.projects.load(buyer)).snapshot.reqs.length,2)
  await assert.rejects(db.projects.save(guest,write))
  assert((await db.projects.save(buyer,{...write,version:randomUUID()})).conflict)
  snapshot.reqs[1].archived=false
  const next={...write,version:randomUUID(),base:write.version}
  assert.equal((await db.projects.save(buyer,next)).version,next.version)
  assert.equal((await db.projects.save(buyer,next)).version,next.version)
  assert.equal((await flow.dashboard(buyer,{})).rows[0].id,sample.approved)
  assert((await db.projects.save(buyer,{...next,snapshot:{...snapshot,n:2}})).conflict)
  assert.equal((await db.account(buyer)).used,0)
  console.log('PASS account-bound autosave, conflict, idempotency, no usage')
}
const batch=async(n=1,preview=draft.draft.preview)=>{
  const data={pid:product_id,requestId:randomUUID(),country:'GB',name:'Private name',answers:{},targets:[
    {id:'web-gloveclub-co-uk'},{id:'web-the-glove-store'}].slice(0,n)}
  const reviewed=await flow.review(buyer,data,preview,db.items.get(product_id))
  assert.equal(reviewed.targets.filter(x=>x.verified).length,n)
  const approval={approve:true,anonymous:true,reviewId:reviewed.reviewId}
  await assert.rejects(flow.approve(guest,approval))
  const r=await flow.approve(buyer,approval)
  if(r.limit)return r
  assert.equal((await flow.approve(buyer,approval)).id,r.id)
  return r
}
const denied=await flow.review(buyer,{pid:product_id,country:'GB',requestId:randomUUID(),targets:[
 {id:'web-gloveclub-co-uk',email:'override@example.invalid'},
 {id:'custom-'+randomUUID(),name:'Shop',domain:'example.invalid',email:'private@example.invalid'}],answers:{}},draft.draft.preview,db.items.get(product_id))
assert(denied.available)
assert(denied.targets.every(x=>!x.verified))
const held=await flow.approve(buyer,{reviewId:denied.reviewId,approve:true,anonymous:true})
assert.equal((await sql.unsafe('SELECT id FROM lab.outbox WHERE request=$1',[held.id])).length,0)
assert.equal(flow.admin,undefined)
const drain=async()=>{for(let i=0;i<60&&await flow.process();i++);}
const count=async()=> (await db.account(buyer)).used
const cancelled=await batch()
await flow.dashboard(buyer,{action:'cancel',id:cancelled.id})

await assert.rejects(flow.decide(cancelled.id,'approved',true))
const rejected=await batch()
await drain()
assert.equal(sent.filter(m=>m.kind==='vendor').length,0)
assert.equal((await flow.pending()).length,1)
assert.equal((await flow.pending())[0].id,rejected.id)
await flow.decide(rejected.id,'declined')
await assert.rejects(flow.decide(rejected.id,'approved',true))
assert.equal((await flow.pending()).length,0)
const failed=await batch()
await flow.decide(failed.id,'approved',true)

statusCode=422
await drain()
assert.equal(await count(),0)
statusCode=200
const bulk=await batch(2,{...draft.draft.preview,product_name:'Restricted test gloves'})
const before=sent.filter(m=>m.kind==='vendor').length
await drain()
assert.equal(sent.filter(m=>m.kind==='vendor').length,before)
assert.equal((await flow.pending())[0].recipients.length,2)
assert(sent.some(m=>m.kind==='admin'&&m.payload.text.includes('/admin/lab#request-'+bulk.id)))
const note=(await flow.pending())[0].screeningNote
assert.match(note,/Review required.*Authorization/)
assert(sent.some(m=>m.kind==='admin'&&m.payload.text.includes(note)&&m.payload.text.includes(bulk.id)))
assert(!JSON.stringify(await flow.dashboard(buyer,{})).includes('Internal screening'))
await assert.rejects(flow.decide(bulk.id,'approved'))
await flow.decide(bulk.id,'approved',true)
await flow.decide(bulk.id,'approved',true)
assert.equal((await flow.pending()).length,0)
console.log('PASS pending, cancelled, declined, admin alert, duplicate decision')


assert.equal(await count(),0)
await drain()
assert.equal(await count(),1)
assert.deepEqual((await flow.dashboard(guest,{})).rows.map(r=>r.example),[true])
assert(sent.filter(x=>x.kind==='admin').every(x=>!x.payload.text.includes('/dispatch')))
const invite=sent.filter(x=>x.kind==='vendor').at(-1)
assert(!JSON.stringify(invite.payload).includes('Internal screening'))
assert.equal(invite.payload.from,'RFQ via TrialAgents <rfq@mail.trialagents.com>')
assert.match(invite.payload.subject,/^RFQ – /)
assert(!invite.payload.reply_to)
for(const body of [invite.payload.html,invite.payload.text]){
  assert(body.includes('A buyer on TrialAgents is requesting a quote for '))
  assert(body.includes('Submit your quote')&&body.includes('Please do not reply directly to this email.'))
}
assert(!invite.payload.html.includes('Private name')&&!invite.payload.html.includes('{{'))
const token=invite.payload.text.match(/vendor#([a-f0-9]+)/)[1]
const loaded=await flow.vendor({token,action:'load'})
assert.equal(loaded.spec.region,'United Kingdom')
assert(!loaded.spec.country&&!loaded.spec.email)
const reply={shipping:true,destination:loaded.spec.region,token,action:'respond',id:randomUUID(),choice:'yes',f:{price:'100',delivery:'3',lead:'4',name:'Supplier',email:'sales@shop1.invalid',company:'Shop',valid:'2099-12-31'}}
await assert.rejects(flow.vendor({...reply,token:'invalid'}))
for(const choice of ['yes','alt']){
  const offer={...reply,choice,f:{...reply.f,alt:'Equivalent'}}
  for(const shipping of [false,null,undefined,'true'])await assert.rejects(flow.vendor({...offer,shipping}))
  await assert.rejects(flow.vendor({...offer,destination:'Other country'}))
}
await assert.rejects(flow.vendor({...reply,pdf:'invalid'}))
await assert.rejects(flow.vendor({...reply,answers:['a'.repeat(501)]}))
reply.answers=loaded.spec.rows.map((_,i)=>i?'':'Confirmed')
await flow.vendor(reply)
await flow.vendor(reply)
assert.deepEqual((await flow.vendor({token,action:'load'})).last.f.answers,reply.answers)
await drain()
assert.equal(sent.filter(x=>x.kind==='buyer').length,1)
assert.equal((await flow.vendor({token,action:'load'})).last.shipping,true)
const hookKey=process.env.LAB_RESEND_WEBHOOK_SECRET
try{
  const time=String(Math.floor(Date.now()/1000)),id=randomUUID()
  const receipt=(await sql.unsafe('SELECT receipt FROM lab.targets WHERE id=$1',[invite.target]))[0].receipt
  const raw=JSON.stringify({type:'email.delivered',data:{email_id:receipt}})
  const signature=createHmac('sha256','test').update(id+'.'+time+'.'+raw).digest('base64')
  process.env.LAB_RESEND_WEBHOOK_SECRET='whsec_'+Buffer.from('test').toString('base64')
  const req={headers:new Headers({'svix-id':id,'svix-timestamp':time,'svix-signature':'v1,'+signature})}
  await assert.rejects(flow.incoming(req,raw+' '))
  await flow.incoming(req,raw)
  await flow.incoming(req,raw)
  assert.equal((await sql.unsafe('SELECT * FROM lab.mail_events')).length,1)
}finally{
  if(hookKey)process.env.LAB_RESEND_WEBHOOK_SECRET=hookKey
  else delete process.env.LAB_RESEND_WEBHOOK_SECRET
}
const outcomes=await Promise.all(Array.from({length:10},()=>batch()))
assert.equal(outcomes.filter(x=>x.limit).length,0)
for(const r of outcomes.slice(0,9))await flow.decide(r.id,'approved',true)
await assert.rejects(flow.decide(outcomes[9].id,'approved',true))
await flow.decide(outcomes[9].id,'declined')
assert.equal(await count(),1)
await drain()
assert.equal(await count(),10)
assert((await batch()).limit)
console.log('PASS sent-only quota, concurrency, failures, duplicate approvals and replies, ownership, cancellation and notifications')

// One quote, independent staff decisions, and at most one delivery per normalized inbox.
{
  const owner={id:'retry-test',email:'retry@example.invalid'}
  const requestId=randomUUID(),vendor={id:'custom-'+randomUUID(),domain:'sample.invalid',name:'Sample'}
  async function submit(email,extra=[]){
    const review=await flow.review(owner,{pid:product_id,country:'GB',requestId,targets:[{...vendor,email},...extra],answers:{}},draft.draft.preview,db.items.get(product_id))
    assert(review.available)
    const result=await flow.approve(owner,{approve:true,anonymous:true,reviewId:review.reviewId})
    return {...result,batch:review.reviewId}
  }
  const first=await submit()
  const vendors=async()=> (await flow.dashboard(owner,{})).rows[0].vendors
  assert.equal((await vendors())[0].state,'Not sent · No email available')
  assert.equal((await flow.pending()).length,0)
  const second=await submit('Sales@sample.invalid')
  assert.equal(first.id,second.id)
  assert.equal((await vendors()).length,1)
  await submit(' sales@SAMPLE.invalid ')
  assert.equal((await flow.pending()).length,1)
  await flow.decide(second.batch,'approved',true)
  await submit('sales@sample.invalid')
  await drain()
  const third=await submit('quotes@sample.invalid',[{...vendor,id:'custom-'+randomUUID(),email:'QUOTES@sample.invalid'}])
  assert.equal(first.id,third.id)
  assert.equal((await flow.pending())[0].recipients.length,1)
  await drain()
  const messages=()=>sent.filter(m=>m.kind==='vendor'&&m.request===first.id)
  assert.equal(messages().length,1)
  await flow.decide(third.batch,'approved',true)
  await drain()
  await submit('sales@sample.invalid')
  await drain()
  assert.equal(messages().length,2)
  assert.equal((await db.account(owner)).used,1)
  assert.equal((await flow.dashboard(owner,{})).rows.length,1)
  assert.equal((await flow.pending()).length,0)
  const original=messages()[0]
  const follow={confirm:true,id:randomUUID(),requestId:first.id,target:original.target,message:'Can you confirm the total?'}
  const before=await vendors()
  const originalThread=before.find(v=>v.id===original.target)
  assert(originalThread.canFollow)
  assert(!JSON.stringify(originalThread).includes('@'))
  assert(!JSON.stringify(originalThread).includes('/vendor#'))
  await assert.rejects(flow.followup(guest,follow))
  await assert.rejects(flow.followup(owner,{...follow,confirm:false}))
  const oldDomain=process.env.LAB_REPLY_DOMAIN
  process.env.LAB_REPLY_DOMAIN='replies.example'
  try{
    assert.equal((await flow.followup(owner,follow)).state,'queued')
  }finally{
    if(oldDomain)process.env.LAB_REPLY_DOMAIN=oldDomain
    else delete process.env.LAB_REPLY_DOMAIN
  }
  await flow.followup(owner,follow)
  await assert.rejects(flow.followup(owner,{...follow,message:'Other'}))
  await drain()
  const followups=sent.filter(m=>m.kind==='followup'&&m.target===original.target)
  assert.equal(followups.length,1)
  assert.equal(followups[0].payload.reply_to,'rfq+'+original.target+'@replies.example')
  assert.deepEqual(followups[0].payload.to,original.payload.to)
  assert.equal((await db.account(owner)).used,1)
  const privateToken=original.payload.text.match(/vendor#([a-f0-9]+)/)[1]
  assert.equal((await flow.vendor({token:privateToken,action:'load'})).messages[0].message,follow.message)
  await flow.vendor({token:privateToken,action:'message',id:randomUUID(),message:'Confirmed. Contact sales@sample.invalid.'})
  const thread=(await vendors()).find(v=>v.id===original.target)
  assert.equal(thread.outgoing.length,2)
  assert(thread.answers[0].response.text.includes('Confirmed'))
  assert(!JSON.stringify(thread).includes('@')&&!JSON.stringify(thread).includes(privateToken))
  await flow.followup(owner,{...follow,id:randomUUID()})
  await flow.vendor({token:privateToken,action:'stop'})
  await assert.rejects(flow.followup(owner,{...follow,id:randomUUID()}))
  await drain()
  assert.equal(sent.filter(m=>m.kind==='followup'&&m.target===original.target).length,1)
  console.log('PASS follow-up consent, ownership, idempotency, privacy, replies, usage and stop')
  console.log('PASS missing inbox, supplemental batch, duplicates before and after send, one usage')
}

// Exercise routing with synthetic buyer and quote data. Do not run any provider.
const covered=new Set(),inboxes=new Set()
let routesCount=0,allProducts=0
for(const p of JSON.parse((await import('node:zlib')).gunzipSync(archive))){
  const buyer={id:'fixture-'+p.product_id,email:'fixture@example.invalid'}
  const candidate=await flow.review(buyer,{pid:p.product_id,requestId:randomUUID(),country:'DE',
    answers:{subtype:Object.keys(buyerForms[p.product_id].variants)[0]},targets:p.vendors.map(v=>({id:v.vendor_id}))},
    {product:'Sample product',quantity:1},p)
  const manual=await flow.review(buyer,{pid:p.product_id,requestId:randomUUID(),country:'DE',
    answers:{subtype:Object.keys(buyerForms[p.product_id].variants)[0]},
    targets:[{id:'custom-'+randomUUID(),domain:'sample.invalid',name:'Unlisted',email:'sales@sample.invalid'}]},
    {product:'Sample product',quantity:1},p)
  assert(manual.targets[0].manual&&manual.targets[0].verified,p.product_id)
  const targets=candidate.targets.filter(v=>v.verified)
  assert(candidate.available,p.product_id)
  assert.equal(new Set(targets.map(v=>v.address)).size,targets.length)
  for(const v of targets){covered.add(v.id);inboxes.add(v.address)}
  routesCount+=targets.length
  allProducts++
  const submission=await flow.approve(buyer,{approve:true,anonymous:true,reviewId:candidate.reviewId})
  assert.equal((await sql.unsafe("SELECT kind FROM lab.outbox WHERE request=$1",[submission.id])).map(x=>x.kind).join(','),'admin')
  await flow.decide(submission.id,'declined')
}
assert.equal(allProducts,46)
console.log('PASS review and held submission',allProducts,'products',covered.size,'vendors',inboxes.size,'inboxes',routesCount,'pairs')

const lookup={product_id,vendor_id:'web-gloveclub-co-uk',country:'GB'}
const entry={...lookup,kind:'price',official_page_opened:true,checked_at:new Date().toISOString(),url:'https://www.gloveclub.co.uk/test',sku:'TEST',variant:'test',pack:'test',currency:'GBP',amount:'1.00',exact_public_price:true,tax:'excluded'}
for(const patch of [{vendor_id:'other'},{country:'X'},{url:'https://other.invalid'},{checked_at:'1999-01-01T00:00:00Z'},{amount:'from 12'},{exact_public_price:false},{kind:'contact',email:'private@gloveclub.co.uk'}])
  await assert.rejects(call(db,'save_evidence',{...entry,...patch}))
assert((await call(db,'save_evidence',entry)).saved)
assert((await call(db,'save_evidence',entry)).duplicate)
assert((await call(db,'save_evidence',{...entry,kind:'contact',contact_page:true})).saved)
const again=await install(sql,archive)
assert.equal((await again.list(lookup)).candidates[0].evidence.length,2)
assert.equal((await again.list({...lookup,country:'DE'})).candidates[0].evidence.length,0)
// Contact freshness and destination coverage are independent.
const inbox={...lookup,kind:'contact',email:'info@gloveclub.co.uk'}
const inspectRecipient=async()=> (await flow.review(guest,{pid:product_id,country:'GB',requestId:randomUUID(),
  targets:[{id:lookup.vendor_id}],answers:{}},draft.draft.preview,db.items.get(product_id))).targets[0]
for(const email of ['info@notgloveclub.co.uk','alice.smith@gloveclub.co.uk','noreply@gloveclub.co.uk','bad-address'])
  await assert.rejects(call(db,'save_evidence',{...inbox,email}))
await assert.rejects(call(db,'save_evidence',{...inbox,ships_to_country:true}))
assert((await call(db,'save_evidence',inbox)).saved)
assert((await inspectRecipient()).verified)
const refreshBuyer={id:'refresh',email:'refresh@example.invalid'}
const refreshDraft={pid:product_id,country:'GB',requestId:randomUUID(),targets:[{id:lookup.vendor_id},{id:'web-the-glove-store'}],answers:{}}
async function refreshContacts(){
  const review=await flow.review(refreshBuyer,refreshDraft,draft.draft.preview,db.items.get(product_id))
  const result=await flow.approve(refreshBuyer,{approve:true,anonymous:true,reviewId:review.reviewId})
  return {...result,batch:review.reviewId}
}
const original=await refreshContacts()
assert((await call(db,'save_evidence',{...inbox,email:'hello@uk.gloveclub.co.uk',checked_at:'2000-01-01T00:00:00Z'})).saved)
const older=await inspectRecipient()
assert(older.verified&&older.address==='hello@uk.gloveclub.co.uk')
await flow.decide(original.batch,'approved',true)
const refreshed=await refreshContacts()
assert.equal(refreshed.id,original.id)
assert.deepEqual((await flow.pending())[0].recipients.map(x=>x.email),[older.address])
await flow.decide(refreshed.batch,'approved',true)
await drain()
const deliveries=sent.filter(m=>m.request===original.id&&m.kind==='vendor')
assert.equal(deliveries.length,2)
assert.equal(deliveries.filter(m=>m.payload.to.includes(older.address)).length,1)
assert(!deliveries.some(m=>m.payload.to.includes(inbox.email)))
console.log('PASS changed saved inbox, unaffected recipients, separate staff review')
await call(db,'save_evidence',{...entry,...inbox,contact_page:true,shipping_url:entry.url,ships_to_country:false})
await call(db,'save_evidence',{...inbox,email:'enquiry@gloveclub.co.uk'})
assert(!(await inspectRecipient()).verified)
console.log('PASS undated general inbox, old company subdomain, conflicting shipping, no address override')
assert.deepEqual((await pg.query('select * from public.products')).rows,[{id:7}])
assert.equal((await pg.query('select * from other.observations')).rows.length,0)
console.log('PASS',total,'seller pairs, all forms, isolation, restart and write validation')
const second=sent.filter(x=>x.kind==='vendor'&&x.request===bulk.id&&x.target!==invite.target)[0]
const other=second.payload.text.match(/vendor#([a-f0-9]+)/)[1]
await flow.vendor({...reply,token:other,choice:'no',reason:'Cannot ship to this country',shipping:false})
const refused=(await flow.vendor({token:other,action:'load'})).last
assert.equal(refused.shipping,false)
assert(!refused.f.price)
console.log('PASS destination binding, mandatory shipping confirmation, shipping decline')
// Contract for a connected assistant. All prices and results here are simulated.
for(const product of db.menu){
  const task=await db.research.begin(owner,product.product_id,'DE',{quantity:1,comment:'private remark'})
  const start=await call(db,'open_step_2',{code:task.code})
  const board=await call(db,'step_2_updates',{code:task.code})
  assert.equal(board.vendors.length,product.listings)
  assert.equal(board.current,start.vendor.vendor_id)
  assert(!JSON.stringify(board).includes('private remark'))
  assert.equal(start.total,product.listings)
  assert(start.vendor.vendor_id&&start.searches.length===3&&start.local.pages)
  assert(!JSON.stringify(start).includes('private remark'))
  assert.equal(start.criteria.quantity,'1')
  const following=await call(db,'save_vendor_result',{code:task.code,vendor_id:start.vendor.vendor_id,match:'unknown'})
  assert.equal(following.position,2)
  const status=await db.research.progress(owner,task.code)
  assert.equal(status.rows[0].result.match,'unknown')
}
console.log('PASS 46 commercial queues, local catalogue searches and unknown results')
{
  const args=[owner,'lab_glove','DE',{size:'L',unit:'item',quantity:1}]
  const task=await db.research.begin(...args)
  const {code}=task
  await assert.rejects(db.research.progress(guest,code))
  const {vendor}=await call(db,'next_vendor',{code})
  const result={code,match:'exact',vendor_id:vendor.vendor_id,sku:'TEST-15',pack:'1 item',variant:'Example',
    currency:'EUR',amount:'7.50',tax:'included',official_page_opened:true,exact_public_price:true,
    checked_at:new Date().toISOString(),url:'https://'+vendor.domain+'/example',email:'sales@'+vendor.domain}
  const submit=patch=>call(db,'save_vendor_result',{...result,...patch})
  await assert.rejects(submit({url:'https://wrong.invalid/'}))
  await assert.rejects(submit({vendor_id:'wrong'}))
  await assert.rejects(submit({amount:'0'}))
  await assert.rejects(submit({email:'wrong@example.invalid'}))
  await assert.rejects(submit({official_page_opened:false}))
  assert.equal((await db.research.progress(owner,code)).offset,0)
  const second=await submit({})
  await assert.rejects(submit({}))
  const stored=await db.research.progress(owner,code)
  assert.equal(stored.rows[0].result.email,result.email)
  assert.equal(stored.rows[0].result.amount,'7.50')
  assert.equal((await db.research.begin(...args)).cached[0].listing.sku,result.sku)
  assert.equal((await db.research.progress(owner,code,0,true)).cached[0].listing.sku,result.sku)
  assert.equal((await db.research.begin(owner,'lab_glove','US',args[3])).cached.length,0)
  assert.equal((await db.research.begin(owner,'lab_glove','DE',{...args[3],size:'S'})).cached.length,0)
  await call(db,'save_vendor_result',{code,match:'alternative',vendor_id:second.vendor.vendor_id,sku:'TEST-16',variant:'Related item',pack:'2 items',url:'https://'+second.vendor.domain+'/product',checked_at:new Date().toISOString(),official_page_opened:true})
  const delta=await db.research.progress(owner,code,1)
  assert.equal(delta.rows.length,1)
  assert.equal(delta.rows[0].result.match,'alternative')
  assert(!delta.rows[0].result.amount)
  await sql.unsafe("UPDATE lab.price_searches SET expires=now()-interval '1 hour'")
  await assert.rejects(call(db,'next_vendor',{code}))
  console.log('PASS owner isolation, sequential writes, sources, pack and country cache, contact, alternative and expiry')
}

{
  const open=answers=>call(db,'open_step_2',{product_id:'lab_glove',country:'GB',answers})
  assert.equal((await open({size:'L'})).ready,false)
  let current=await open({size:'L',unit:'item',quantity:1})
  const {code,total}=current
  assert.equal(current.position,1)
  const checked=new Set()
  while(!current.done){
    const vendor_id=current.vendor.vendor_id
    assert(!checked.has(vendor_id))
    checked.add(vendor_id)
    if(checked.size===3)assert.equal((await call(db,'open_step_2',{code})).position,3)
    current=await call(db,'save_vendor_result',{code,match:'unknown',vendor_id})
  }
  assert.equal(checked.size,total)
  assert.equal(current.checked,total)
  const board=await call(db,'step_2_updates',{code,offset:total-1})
  assert.equal(board.rows.length,1)
  assert.equal(board.current,undefined)
  await assert.rejects(call(db,'step_2_updates',{code:'0'.repeat(48)}))
  console.log('PASS plugin Step 2 launch, resume and full queue',total)
}
if(process.env.TEST_SERVER){
  const {createServer}=await import('node:http')
  const {GET}=await import('./route.js')
  createServer(async(req,res)=>{
    const chunks=[]
    for await(const chunk of req)chunks.push(chunk)
    const r=await GET(new Request('http://localhost'+req.url,{method:req.method,headers:{...req.headers,host:'lab.trialagents.com','x-lab-route':req.url},body:req.method==='POST'?Buffer.concat(chunks):undefined}))
    res.writeHead(r.status,Object.fromEntries(r.headers))
    res.end(Buffer.from(await r.arrayBuffer()))
  }).listen(5255,'127.0.0.1')
}else await pg.close()

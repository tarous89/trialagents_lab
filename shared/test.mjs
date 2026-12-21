import {PGlite} from '@electric-sql/pglite'
import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {install,root} from './store.mjs'
import {call} from './tools.mjs'
const pg=new PGlite()
function adapter(c){
  return {unsafe:async(s,args)=>(await c.query(s,args)).rows,begin:fn=>pg.transaction(t=>fn(adapter(t)))}
}
await pg.exec("CREATE TABLE public.products(id integer); INSERT INTO public.products VALUES (7); CREATE SCHEMA other; CREATE TABLE other.observations(id integer);")
const sql=adapter(pg)
const archive=readFileSync(root()+'/catalogue.json.gz')
const db=await install(sql,archive)
assert.equal(db.menu.length,46)
assert.equal((await db.directory()).length,1006)
const usage=await Promise.all(Array.from({length:12},(_,i)=>db.consume('test',String(i),false)))
assert.equal(usage.filter(n=>n===null).length,2)
assert.equal(await db.consume('test','0',false),10)
assert.equal(await db.consume('test','12',true),11)
assert.equal(await db.consume('other','0',false),1)
assert.equal(db.menu.filter(p=>p.category_id==='dna').length,7)
assert.equal(db.menu.filter(p=>p.category_id==='rna').length,5)
const owner={id:'owner',email:'owner@example.invalid'},guest={id:'guest',email:'guest@example.invalid'}
const originalFetch=globalThis.fetch,env={...process.env}
try{
  process.env.LAB_STRIPE_SECRET_KEY='fake'
  process.env.LAB_STRIPE_TEAM_PRICE_ID='monthly'
  const price={id:'monthly',unit_amount:4900,currency:'usd',recurring:{interval:'month',interval_count:1}}
  let status='active'
  globalThis.fetch=async url=>{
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
  for(const key of ['LAB_STRIPE_SECRET_KEY','LAB_STRIPE_TEAM_PRICE_ID']){
    if(key in env)process.env[key]=env[key]
    else delete process.env[key]
  }
}
const buyerForms=JSON.parse(readFileSync(root()+'/buyer-forms.json','utf8'))
let total=0
for(const p of db.menu){
  const key={product_id:p.product_id}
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
assert.equal(total,2488)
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
assert.deepEqual((await pg.query('select * from public.products')).rows,[{id:7}])
assert.equal((await pg.query('select * from other.observations')).rows.length,0)
console.log('PASS',total,'seller pairs, all forms, isolation, restart and write validation')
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

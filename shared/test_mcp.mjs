// Offline test of both public plugin endpoints. Disposable database, simulated sign-in, no email or web request.
import {PGlite} from '@electric-sql/pglite'
import {createHash,randomUUID} from 'node:crypto'
import {readFileSync,existsSync} from 'node:fs'
import assert from 'node:assert/strict'
import {install,root} from './store.mjs'
import {call as labCall} from './tools.mjs'
import {labPlugin,contexts} from './plugin-tools.mjs'
import {labMcp,panelMeta,protectedResource,claudeDomain} from './plugin-http.mjs'
import {hosts,modelTools,panelTools,panelUri} from './plugin-descriptors.mjs'

const pg=new PGlite()
const adapter=c=>({unsafe:async(s,args)=>(await c.query(s,args)).rows,begin:fn=>pg.transaction(t=>fn(adapter(t)))})
const sql=adapter(pg)
globalThis.fetch=async url=>{throw Error('No network in this test: '+url)}
const db=await install(sql,readFileSync(root()+'/catalogue.json.gz'))
const services={admin:'staff@lab.invalid',ready:()=>true,verified:()=>true,submit:async()=>{throw Error('No sending in this test')}}
const flow=db.workflow(services)
const people={A:{id:'a',email:'a@buyer.invalid',firstName:'Ada',lastName:'Buyer'},B:{id:'b',email:'b@buyer.invalid'}}
const secret='test-secret-for-lab-plugins-only',logged=[]
const servers={}
for(const host of ['chatgpt','claude']){
  const plugin=labPlugin({db,host,flow,secret})
  servers[host]=labMcp({host,authorize:async token=>{
    if(token==='down')throw Error('database')
    const [kind,who]=token.split('-')
    return kind===host?people[who]||null:null
  },plugin:async user=>{await plugin.provision(user);return plugin},panel:()=>existsSync(root()+'/panel-'+host+'.html')?readFileSync(root()+'/panel-'+host+'.html','utf8'):'<!doctype html>'+host,
  log:(...x)=>logged.push(x)})
}
const headers={'content-type':'application/json',accept:'application/json, text/event-stream','mcp-protocol-version':'2025-06-18'}
let n=0
async function rpc(host,who,method,params={},token){
  const response=await servers[host](new Request(hosts[host].audience,{method:'POST',headers:{...headers,authorization:'Bearer '+(token||host+'-'+who)},
    body:JSON.stringify({jsonrpc:'2.0',id:++n,method,params})}))
  const body=await response.text()
  if(!response.headers.get('content-type')?.includes('event-stream'))return {status:response.status,headers:response.headers,...JSON.parse(body||'{}')}
  return {status:response.status,...JSON.parse(body.split('\n').filter(x=>x.startsWith('data:')).pop().slice(5))}
}
const seen=[]
async function run(host,who,name,args={},session='s1'){
  const r=await rpc(host,who,'tools/call',{name,arguments:args,_meta:{'openai/session':session}})
  assert(r.result,JSON.stringify(r))
  if(!name.startsWith('lab_panel_')&&!r.result.isError){
    assert.deepEqual(JSON.parse(r.result.content[0].text),r.result.structuredContent)
    seen.push(r.result.content[0].text)
  }
  return r.result
}
const ok=async(...a)=>{const r=await run(...a);assert(!r.isError,a[2]+': '+JSON.stringify(r.content));return r.structuredContent}
const no=async(match,...a)=>{const r=await run(...a);assert(r.isError,a[2]+' should be refused');assert.match(r.content[0].text,match);assert(!r.structuredContent&&!r._meta?.lab);return r}
const id=()=>randomUUID()

// Transport, authorization and lists
for(const host of ['chatgpt','claude']){
  const init=await rpc(host,'A','initialize',{protocolVersion:'2025-06-18',capabilities:{},clientInfo:{name:'test',version:'1'}})
  assert.equal(init.result.serverInfo.name,'TrialAgents Lab')
  assert(init.result.instructions.includes('LAB-101'))
  assert(!/hazard|restricted|credits|\bplan\b|upgrade|Stripe/i.test(init.result.instructions))
  const other=host==='claude'?'chatgpt':'claude'
  for(const token of [other+'-A','junk',host+'-nobody']){
    const refused=await rpc(host,'A','tools/list',{},token)
    assert.equal(refused.status,401)
    assert.equal(refused.headers.get('www-authenticate'),`Bearer resource_metadata="https://mcp.trialagents.com/.well-known/oauth-protected-resource/lab/${host}", scope="mcp:tools"`)
  }
  assert.equal((await rpc(host,'A','tools/list',{},'down')).status,503)
  assert.equal((await servers[host](new Request('https://mcp.trialagents.com/lab/'+other,{method:'POST'}))).status,404)
  const meta=await protectedResource(host,'https://intel.trialagents.com/oauth/intel').json()
  assert.equal(meta.resource,hosts[host].audience)
  assert(meta.resource_policy_uri.endsWith('/privacy')&&meta.resource_tos_uri.endsWith('/terms'))
  const {tools}=(await rpc(host,'A','tools/list')).result
  assert.equal(tools.length,(host==='chatgpt'?14:8)+7)
  const expected={chatgpt:{open_lab:'TFF',read_lab_screen:'TFF',identify_lab_product:'TFF',get_lab_form:'TFF',validate_lab_details:'TFF',create_lab_draft:'FFF',update_lab_draft:'FTF',
      start_lab_checks:'FFF',list_lab_vendors:'TFF',search_lab_catalogue:'TFF',read_lab_progress:'TFF',save_lab_result:'FTF',list_lab_quotes:'TFF',read_lab_quote:'TFF'},
    claude:{open_lab:'TFF',read_lab:'TFF',prepare_lab_details:'TFF',create_lab_draft:'FFF',edit_lab_draft:'FTF',start_lab_checks:'FFF',search_lab_catalogue:'TFF',save_lab_result:'FTF'}}[host]
  const panel={lab_panel_read:'TFF',lab_panel_state:'FTF',lab_panel_review:'FFF',lab_panel_submit:'FTT',lab_panel_cancel:'FTF',lab_panel_followup:'FTT',lab_panel_document:'TFF'}
  assert.deepEqual(Object.fromEntries(tools.map(t=>[t.name,['readOnlyHint','destructiveHint','openWorldHint'].map(k=>t.annotations[k]===true?'T':t.annotations[k]===false?'F':'?').join('')])),{...expected,...panel})
  for(const t of tools){
    assert(t.title&&t.title.length<=64&&t.description&&t.inputSchema.additionalProperties===false)
    const hidden=t.name in panel
    assert.deepEqual(t._meta?.ui?.visibility,hidden?['app']:undefined)
    if(host==='chatgpt'&&hidden)assert(t._meta['openai/visibility']==='private'&&t._meta['openai/widgetAccessible'])
    if(host==='claude')assert(!JSON.stringify(t).includes('openai/')&&!/ChatGPT/.test(JSON.stringify(t)))
    else assert(!/Claude/.test(JSON.stringify(t)))
    assert.equal(!!t._meta?.ui?.resourceUri,t.name==='open_lab')
  }
  const {resources:[resource]}=(await rpc(host,'A','resources/list')).result
  assert.equal(tools[0]._meta.ui.resourceUri,resource.uri)
  assert.equal(resource.mimeType,'text/html;profile=mcp-app')
  const older=panelUri(host,'0123456789ab')
  for(const uri of [resource.uri,older]){
    const {contents:[c]}=(await rpc(host,'A','resources/read',{uri})).result
    assert(c.uri===uri&&c.text.startsWith('<!doctype html>'))
    assert.deepEqual(c._meta,panelMeta[host])
  }
  for(const uri of [panelUri(other,'0123456789ab'),'ui://trialagents-lab/x','file:///etc/passwd'])assert((await rpc(host,'A','resources/read',{uri})).error)
}
assert.equal(claudeDomain,'d23a9eaa6e2330575aad3a3bf52b12ca.claudemcpcontent.com')
assert(!JSON.stringify(panelMeta.claude).includes('openai'))
console.log('PASS transport, sign-in separation, annotations, visibility, resources and metadata')

const vendorWords=/vendor_id|"website"|candidates|discovery/
for(const [host,who] of [['chatgpt','A'],['claude','B']]){
  const chat=host==='chatgpt'
  const T=(name,args={})=>{
    const map={screen:['read_lab_screen'],vendors:['list_lab_vendors'],progress:['read_lab_progress'],quotes:['list_lab_quotes'],quote:['read_lab_quote'],identify:['identify_lab_product'],form:['get_lab_form'],validate:['validate_lab_details'],edit:[chat?'update_lab_draft':'edit_lab_draft']}
    if(!map[name])return [host,who,name,args]
    if(chat||name==='edit')return [host,who,map[name][0],args]
    return ['identify','form','validate'].includes(name)?[host,who,'prepare_lab_details',{action:name,...args}]:[host,who,'read_lab',{what:name,...args}]
  }
  const opened=await run(...T('open_lab'))
  const home=opened.structuredContent,c=home.workspace_context,panel=opened._meta.lab.panel_context
  assert(!JSON.stringify(opened.structuredContent).includes(panel))
  assert(home.projects.some(p=>p.project==='LAB-101'))
  const before=(await pg.query('SELECT buyer,version FROM lab.buyer_workspace ORDER BY 1')).rows
  await ok(...T('open_lab',{project:'LAB-101',screen:'quotes'}))
  assert.deepEqual((await pg.query('SELECT buyer,version FROM lab.buyer_workspace ORDER BY 1')).rows,before)
  assert.match((await ok(...T('open_lab',{screen:'team'}))).note,/^This action can only be activated from the TrialAgents Lab app\.$/)

  // Input rules
  await no(/open_lab first/,...T('quotes'))
  await no(/expired or belongs/,...T('quotes',{workspace_context:c.slice(0,-1)+(c.endsWith('A')?'B':'A')}))
  await no(/unsupported field extra/,...T('open_lab',{extra:1}))
  await no(/open Lab panel/,host,who,'lab_panel_read',{panel_context:c,mode:'workspace'})
  assert((await run(host,who,'lab_panel_submit',{panel_context:c,review:id(),confirmation:'x',anonymous:true,confirmed:true})).isError)
  await no(/expired or belongs/,host,who,chat?'list_lab_quotes':'read_lab',chat?{workspace_context:c}:{workspace_context:c,what:'quotes'},'another-chat')
  if(!chat){
    await no(/Remove project/,host,who,'read_lab',{workspace_context:c,what:'quotes',project:'LAB-101'})
    await no(/Add quote/,host,who,'read_lab',{workspace_context:c,what:'quote'})
  }

  // Step 1 never returns vendor data
  const one=await ok(...T('identify',{phrase:'Please quote medium laboratory gloves'}))
  assert.equal(one.match.product_id,'lab_glove')
  const form=await ok(...T('form',{product_id:'lab_glove'}))
  assert(form.fields.some(f=>f.field==='quantity'&&f.required))
  const missing=await ok(...T('validate',{product_id:'lab_glove',answers:{size:'M'}}))
  assert(!missing.ready&&missing.missing.some(f=>f.field==='quantity')&&missing.missing.some(f=>f.field==='country'))
  const full={size:'M',quantity:100,unit:'item'}
  const good=await ok(...T('validate',{product_id:'lab_glove',answers:full,country:'DE'}))
  assert(good.ready&&!good.problems.length,JSON.stringify(good))
  assert((await ok(...T('validate',{product_id:'lab_glove',answers:{...full,comment:'Call me on bob@private.invalid'},country:'DE'}))).problems.length)
  for(const x of [one,form,missing,good])assert(!vendorWords.test(JSON.stringify(x)),JSON.stringify(x))
  await no(/not a field/,...T('validate',{product_id:'lab_glove',answers:{colour_of_box:'x'}}))

  // Drafts: idempotent, revision checked, incomplete allowed
  const request_id=id(),input={workspace_context:c,request_id,product_id:'lab_glove',answers:{size:'M'},title:'Glove quote'}
  const draft=await ok(...T('create_lab_draft',input))
  assert.deepEqual(await ok(...T('create_lab_draft',input)),draft)
  await no(/different change/,...T('create_lab_draft',{...input,title:'Other'}))
  assert.equal(draft.status,'draft')
  assert(!vendorWords.test(JSON.stringify(draft)))
  await no(/Confirm the product details first/,...T('vendors',{workspace_context:c,project:draft.project}))
  const edit=(changes,rev,rid=id(),project=draft.project)=>T('edit',{workspace_context:c,project,base_revision:rev,request_id:rid,changes})
  await no(/Complete these details/,...edit({confirm_details:true},draft.revision))
  const filled=await ok(...edit({answers:full,country:'DE'},draft.revision))
  assert(!filled.missing.length)
  await no(/has changed/,...edit({title:'Late'},draft.revision))
  await no(/before choosing vendors/,...edit({select_vendors:['x']},filled.revision))
  const done=await ok(...edit({confirm_details:true},filled.revision))
  assert(done.status==='details confirmed'&&done.step==='vendors')
  await no(/locked/,...edit({answers:{size:'L'}},done.revision))
  const page=await ok(...T('vendors',{workspace_context:c,project:draft.project,limit:20}))
  assert(page.vendors.length===20&&page.vendors.every(v=>v.price==='Unknown'&&!('email' in v)))
  assert.equal((await pg.query('SELECT count(*)::int AS n FROM lab.price_searches WHERE buyer=$1',[people[who].id])).rows[0].n,0)
  const ids=page.vendors.map(v=>v.vendor_id)
  await no(/from the vendor list/,...edit({select_vendors:['nobody']},done.revision))
  const picked=await ok(...edit({select_vendors:ids.slice(0,3)},done.revision))
  assert.equal(picked.selected_vendors,3)

  // Checks: explicit scope, one job, ordered saves, stop and resume, no silent restart
  const start=(extra={},rid=id(),rev=picked.revision)=>T('start_lab_checks',{workspace_context:c,project:draft.project,base_revision:rev,request_id:rid,scope:'vendors',vendor_ids:ids.slice(0,12),...extra})
  await no(/together with scope/,...start({scope:'all'}))
  const startId=id(),job=await ok(...start({},startId))
  assert.equal(job.total,12)
  assert.equal(job.next_rows.length,10)
  assert.equal(job.status,'checking')
  assert.equal((await ok(...start({},startId))).job,job.job)
  assert.equal((await ok(...start({},id(),job.revision))).job,job.job)
  assert.equal((await pg.query('SELECT count(*)::int AS n FROM lab.price_searches WHERE buyer=$1',[people[who].id])).rows[0].n,1)
  const touched=()=>pg.query('SELECT touched,position_index FROM lab.price_searches WHERE buyer=$1',[people[who].id]).then(r=>JSON.stringify(r.rows))
  const quiet=await touched()
  await ok(...T('progress',{workspace_context:c,project:draft.project}))
  assert.equal(await touched(),quiet)
  const save=(row,extra={},rid=id())=>T('save_lab_result',{workspace_context:c,project:draft.project,job:job.job,request_id:rid,vendor_id:row.vendor_id,match:'unknown',...extra})
  await no(/in order/,...save(job.next_rows[1]))
  await no(/not saved/,...save(job.next_rows[0],{match:'exact',sku:'G-1',variant:'Gloves M',pack:'100 items',url:'https://wrong.invalid/x',checked_at:new Date().toISOString(),official_page_opened:true}))
  const row=job.next_rows[0]
  const saveId=id(),found={match:'exact',sku:'G-1',variant:'Gloves M',pack:'100 items',url:'https://'+row.website+'/g',checked_at:new Date().toISOString(),official_page_opened:true,amount:'7.50',currency:'EUR',tax:'excluded',exact_public_price:true}
  const first=await ok(...save(row,found,saveId))
  assert(first.checked===1&&first.results[0].price==='7.50'&&first.next_rows[0].vendor_id===job.next_rows[1].vendor_id,JSON.stringify(first))
  assert.equal((await ok(...save(row,found,saveId))).checked,1)
  assert.equal((await run(host,who,'lab_panel_cancel',{panel_context:panel,target:'checks',project:draft.project,confirmed:true})).isError,undefined)
  await no(/stopped/,...save(job.next_rows[1]))
  const paused=await ok(...T('progress',{workspace_context:c,project:draft.project}))
  assert(paused.status==='paused'&&paused.checked===1&&paused.outstanding===11)
  const again=await ok(...start({},id(),job.revision))
  assert(again.job===job.job&&again.status==='checking'&&again.next_rows[0].vendor_id===job.next_rows[1].vendor_id)
  let current=again
  while(current.next_rows.length)current=await ok(...save(current.next_rows[0]))
  assert.equal(current.status,'complete')
  const settled=await ok(...start({},id(),job.revision))
  assert(settled.job===job.job&&settled.status==='complete')
  const fresh=await ok(...start({refresh:true},id(),job.revision))
  assert(fresh.job!==job.job&&fresh.status==='checking'&&fresh.checked===0)
  assert.equal((await ok(...T('vendors',{workspace_context:c,project:draft.project,limit:20}))).vendors.find(v=>v.vendor_id===row.vendor_id).price,'7.50')

  // LAB-101 stays fixed
  const counts=()=>pg.query("SELECT (SELECT count(*) FROM lab.price_searches) a,(SELECT count(*) FROM lab.observations) b,(SELECT count(*) FROM lab.outbox) c,(SELECT count(*) FROM lab.requests) d").then(r=>JSON.stringify(r.rows))
  const fixed=await counts()
  const example=await ok(...T('screen',{workspace_context:c,project:'LAB-101'}))
  assert(example.fictional_example)
  const fixture=await ok(...T('start_lab_checks',{workspace_context:c,project:'LAB-101',base_revision:example.revision,request_id:id(),scope:'all'}))
  assert(fixture.mode==='fixture'&&fixture.total===5&&!fixture.next_rows.length)
  await no(/fixed/,...T('save_lab_result',{workspace_context:c,project:'LAB-101',job:job.job,request_id:id(),vendor_id:'example-N-101',match:'unknown'}))
  await no(/fixed details/,...edit({title:'x'},example.revision,id(),'LAB-101'))
  const quotes=await ok(...T('quotes',{workspace_context:c}))
  assert.equal(quotes.quotes.find(q=>q.quote==='LAB-101').replied,3)
  const q=await ok(...T('quote',{workspace_context:c,quote:'LAB-101'}))
  assert.equal(q.vendors.filter(v=>v.offer).length,3)
  assert.equal(q.comparison.lowest_delivered_total.vendor.split(' ')[0],'East',JSON.stringify(q.comparison))
  const w=await run(host,who,'lab_panel_read',{panel_context:panel,mode:'workspace'})
  assert.deepEqual(w.structuredContent,{ok:true})
  const {workspace:ws,account}=w._meta.lab.result
  assert.deepEqual(Object.keys(account),['name','email'])
  assert(!/"code":"[a-f0-9]{48}"/.test(JSON.stringify(ws)))
  const exampleQuote=ws.snapshot.reqs.find(r=>r.id==='example').approved
  await no(/fictional/,host,who,'lab_panel_followup',{panel_context:panel,quote:exampleQuote,target:id(),request_id:id(),message:'Hi',confirmed:true})
  assert((await run(host,who,'lab_panel_review',{panel_context:panel,project:'LAB-101',targets:[{id:'example-N-101'}]})).isError)
  assert.equal(await counts(),fixed)

  // Final submission: panel only, reviewed snapshot, one confirmation, one result
  const review=await run(host,who,'lab_panel_review',{panel_context:panel,project:draft.project,name:'Ada',org:'Lab',targets:ids.slice(0,2).map(id=>({id}))})
  assert(!review.isError,JSON.stringify(review.content))
  const {reviewId,confirmation}=review._meta.lab.result
  const submit=(x={})=>[host,who,'lab_panel_submit',{panel_context:panel,review:reviewId,confirmation,anonymous:true,confirmed:true,...x}]
  await no(/must be true/,...submit({confirmed:false}))
  await no(/Review the request again/,...submit({confirmation:'nope'}))
  const sent=await run(...submit())
  assert(!sent.isError,JSON.stringify(sent.content))
  assert.equal((await run(...submit()))._meta.lab.result.id,sent._meta.lab.result.id)
  assert.equal((await pg.query("SELECT count(*)::int AS n FROM lab.requests WHERE buyer=$1 AND review<>'example'",[people[who].id])).rows[0].n,1)
  // The panel saves the submitted state. Its copy has no private search code, and the stored one survives.
  const snap=ws.snapshot,mine=snap.reqs.find(r=>r.id===draft.project)
  Object.assign(mine,{approved:sent._meta.lab.result.id,view:3,open:null})
  const base=(await run(host,who,'lab_panel_read',{panel_context:panel,mode:'workspace_revision',knownRevision:'x'}))._meta.lab.result.revision
  const stored=await run(host,who,'lab_panel_state',{panel_context:panel,action:'save',base,version:id(),snapshot:snap})
  assert(!stored.isError&&stored._meta.lab.result.version,JSON.stringify(stored))
  assert.equal((await pg.query("SELECT count(*)::int AS n FROM lab.buyer_workspace WHERE buyer=$1 AND snapshot::text ~ '[a-f0-9]{48}'",[people[who].id])).rows[0].n,1)
  await ok(host,who,'lab_panel_state',{panel_context:panel,action:'screen',project:draft.project,step:'quotes'}).catch(()=>{})
  const look=await ok(...T('screen',{workspace_context:c}))
  assert(look.project===draft.project&&look.screen==='quotes'&&look.status==='submitted',JSON.stringify(look))
  const mineQuote=await ok(...T('quote',{workspace_context:c,quote:sent._meta.lab.result.id}))
  assert.equal(mineQuote.status,'with TrialAgents for review')
  const mark=(await run(host,who,'lab_panel_read',{panel_context:panel,mode:'revision',quote:sent._meta.lab.result.id}))._meta.lab.result
  assert.deepEqual(Object.keys(mark),['revision','changed'])
  assert.equal((await run(host,who,'lab_panel_read',{panel_context:panel,mode:'revision',quote:sent._meta.lab.result.id,knownRevision:mark.revision}))._meta.lab.result.changed,false)
  people[who].quote=sent._meta.lab.result.id
  people[who].draft=draft
  people[who].context=c
  people[who].panel=panel
}
// Accounts and hosts stay separate
for(const [host,who,other] of [['chatgpt','A','B'],['claude','B','A']]){
  const mine=people[who],theirs=people[other]
  const quote=q=>host==='chatgpt'?[host,who,'read_lab_quote',{workspace_context:mine.context,quote:q}]:[host,who,'read_lab',{workspace_context:mine.context,what:'quote',quote:q}]
  const a=await no(/not found/,...quote(theirs.quote)),b=await no(/not found/,...quote(id()))
  assert.deepEqual(a.content,b.content)
  await no(/open Lab panel/,host,who,'lab_panel_read',{panel_context:theirs.panel,mode:'workspace'})
  assert((await run(host,who,'lab_panel_read',{panel_context:mine.panel,mode:'quote',quote:theirs.quote}))._meta.lab.result.rows.length===0)
  assert((await run(host,who,'lab_panel_cancel',{panel_context:mine.panel,target:'quote',quote:theirs.quote,confirmed:true})).isError)
  assert((await run(host,who,'lab_panel_document',{panel_context:mine.panel,document:id()})).isError)
}
const all=seen.join('\n')
assert(!/[\w.+-]+@[\w.-]+\.[a-z]{2,}/i.test(all),all.match(/.{80}[\w.+-]+@[\w.-]+\.[a-z]{2,}/i)?.[0])
assert(!/[a-f0-9]{48}/.test(all),'search code')
assert(!/plan|credits|upgrade|Stripe|billing/i.test(all.replace(/plant|explan/gi,'')),all.match(/.{60}(plan|credits|upgrade|billing).{40}/i)?.[0])
assert.deepEqual(logged,[])
assert(createHash)
// Every product: form and incomplete validation without vendor data
{
  const c=people.A.context
  for(const p of db.menu){
    const f=await ok('chatgpt','A','get_lab_form',{product_id:p.product_id})
    assert(f.fields.length&&f.variants.length)
    const v=await ok('chatgpt','A','validate_lab_details',{workspace_context:c,product_id:p.product_id,answers:{}})
    assert(!v.ready&&v.missing.length)
  }
}
console.log('PASS both hosts: drafts, checks, stop, LAB-101, review, submission, isolation and 46 products')
await pg.close()

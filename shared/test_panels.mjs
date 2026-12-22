// Runs both generated panels in Chromium inside a sandboxed frame, against the real tool handlers and a disposable database.
// Usage from a staged build: node app/api/lab-internal/test_panels.mjs [screenshot folder]
import {PGlite} from '@electric-sql/pglite'
import {createRequire} from 'node:module'
import {randomUUID} from 'node:crypto'
import {readFileSync,mkdirSync} from 'node:fs'
import assert from 'node:assert/strict'
import {install,root} from './store.mjs'
import {labPlugin} from './plugin-tools.mjs'
import {labMcp} from './plugin-http.mjs'
import {hosts} from './plugin-descriptors.mjs'
const {chromium}=createRequire('/')('playwright')
const shots=process.argv[2]
if(shots)mkdirSync(shots,{recursive:true})
const pg=new PGlite()
const adapter=c=>({unsafe:async(s,args)=>(await c.query(s,args)).rows,begin:fn=>pg.transaction(t=>fn(adapter(t)))})
globalThis.fetch=async()=>{throw Error('No network in this test')}
const db=await install(adapter(pg),readFileSync(root()+'/catalogue.json.gz'))
const flow=db.workflow({admin:'staff@lab.invalid',ready:()=>true,verified:()=>true,submit:async()=>{throw Error('No sending')}})
const browser=await chromium.launch()

async function exercise(key){
  const buyer={id:'buyer-'+key,email:key+'@buyer.invalid',firstName:'Ada',lastName:'Buyer'}
  const plugin=labPlugin({db,host:key,flow,secret:'panel-test-secret-only'})
  const server=labMcp({host:key,authorize:async()=>buyer,plugin:async()=>{await plugin.provision(buyer);return plugin},panel:()=>readFileSync(root()+'/panel-'+key+'.html','utf8'),log:(...x)=>console.log('tool failure',...x)})
  let n=0
  const calls=[],messages=[],links=[],modes=[],errors=[],outside=[]
  let accept=true,delay=0
  async function tool(name,args={}){
    const r=await server(new Request(hosts[key].audience,{method:'POST',headers:{'content-type':'application/json',accept:'application/json, text/event-stream','mcp-protocol-version':'2025-06-18',authorization:'Bearer x'},
      body:JSON.stringify({jsonrpc:'2.0',id:++n,method:'tools/call',params:{name,arguments:args}})}))
    const text=await r.text()
    return JSON.parse(text.startsWith('{')?text:text.split('\n').filter(x=>x.startsWith('data:')).pop().slice(5)).result
  }
  const context=await browser.newContext({viewport:{width:1440,height:900},deviceScaleFactor:shots?2:1})
  const page=await context.newPage()
  page.on('pageerror',e=>errors.push(String(e)))
  page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
  page.on('dialog',d=>{errors.push('native dialog '+d.message());d.dismiss()})
  await page.route('**/*',route=>{
    const url=route.request().url()
    if(url==='https://host.invalid/')return route.fulfill({contentType:'text/html',body:'<!doctype html><style>body{margin:0}iframe{border:0;width:100vw;height:100vh;display:block}</style><iframe sandbox="allow-scripts" src="https://panel.invalid/"></iframe>'})
    if(url==='https://panel.invalid/')return route.fulfill({contentType:'text/html',headers:{'content-security-policy':"default-src 'none';script-src 'unsafe-inline';style-src 'unsafe-inline';img-src data:"},body:readFileSync(root()+'/panel-'+key+'.html')})
    outside.push(url)
    return route.abort()
  })
  let opened
  await page.exposeFunction('hostRequest',async(method,params)=>{
    if(delay)await new Promise(r=>setTimeout(r,delay))
    if(method==='ui/initialize')return {protocolVersion:'2026-01-26',hostInfo:{name:'test',version:'1'},hostCapabilities:{},hostContext:{displayMode:'inline',availableDisplayModes:['inline','fullscreen'],containerDimensions:{maxHeight:900}}}
    if(method==='tools/call'){calls.push([params.name,params.arguments]);return tool(params.name,params.arguments)}
    if(method==='ui/message'){messages.push(params.content[0].text);return accept?{}:{isError:true}}
    if(method==='ui/open-link'){links.push(params.url);return {}}
    if(method==='ui/request-display-mode'){modes.push(params.mode);return {mode:params.mode}}
    throw Error('unsupported '+method)
  })
  await page.addInitScript(()=>{
    if(window!==window.top)return
    window.addEventListener('message',async e=>{
      const frame=document.querySelector('iframe').contentWindow
      if(e.source!==frame||e.data?.jsonrpc!=='2.0')return
      const m=e.data
      if(m.method==='ui/notifications/initialized')return window.ready=true
      if(m.id==null||!m.method)return
      try{frame.postMessage({jsonrpc:'2.0',id:m.id,result:await window.hostRequest(m.method,m.params)},'*')}
      catch(err){frame.postMessage({jsonrpc:'2.0',id:m.id,error:{code:-32000,message:err.message}},'*')}
    })
  })
  const notify=(method,params)=>page.evaluate(([method,params])=>document.querySelector('iframe').contentWindow.postMessage({jsonrpc:'2.0',method,params},'*'),[method,params])
  const show=async args=>{
    await page.goto('https://host.invalid/')
    await page.waitForFunction(()=>window.ready)
    opened=await tool('open_lab',args)
    assert(!opened.isError)
    await notify('ui/notifications/tool-result',opened)
  }
  const frame=page.frameLocator('iframe')
  const shot=async name=>{if(shots)await page.screenshot({path:shots+'/'+key+'-'+name+'.png'})}
  const text=()=>frame.locator('#view').innerText()
  const inner=()=>page.frames().find(f=>f.url()==='https://panel.invalid/')
  page.setDefaultTimeout(8000)

  // Quotes for the example
  await show({project:'LAB-101',screen:'quotes'})
  await frame.getByText('3 replied',{exact:true}).waitFor()
  assert((await text()).includes('€110.00'))
  await shot('3-quotes')
  for(const [w,h] of [[900,800],[390,800]]){
    await page.setViewportSize({width:w,height:h})
    assert(await inner().evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+w)
    await shot('3-quotes-'+w)
  }
  await page.setViewportSize({width:1440,height:900})
  const other=key==='claude'?'ChatGPT':'Claude',name=hosts[key].assistant
  assert(!(await inner().content()).includes(other))
  assert.deepEqual(modes,key==='chatgpt'?['fullscreen']:[])
  assert.equal(await frame.getByRole('button',{name:'Ask '+name}).count(),1)
  await frame.getByRole('button',{name:'Open app ↗'}).click()
  await page.waitForTimeout(200)
  assert.equal(links.pop(),'https://lab.trialagents.com/#project/example/3')

  // Example Step 2 and its fixture check
  await frame.locator('.step').nth(1).click()
  await frame.locator('#vendors tbody tr').nth(4).waitFor()
  assert(!(await frame.locator('#vendors').innerText()).includes('@'))
  await frame.getByRole('button',{name:'Check prices & contacts'}).click()
  await frame.getByText('Checked 5 of 5 example listings',{exact:false}).waitFor()
  assert.equal(messages.length,0)
  await frame.locator('#review').click()
  assert(await frame.locator('#approve').isDisabled())
  assert.equal(await frame.locator('#approve').innerText(),'Submit to TrialAgents for review')
  await inner().press('#approve','Escape').catch(()=>{})
  await page.keyboard.press('Escape')
  if(await frame.locator('#approve').count())await frame.getByRole('button',{name:'Close',exact:true}).click()

  // Settings
  await frame.getByRole('button',{name:'Settings',exact:true}).click()
  const tabs=await frame.locator('.stab').allInnerTexts()
  assert(!tabs.some(t=>/Billing/.test(t))&&tabs.length===6,JSON.stringify(tabs))
  await frame.getByRole('button',{name:'Team',exact:true}).click()
  await frame.getByText('This action can only be activated from the TrialAgents Lab app.').waitFor()
  await frame.locator('main').getByRole('button',{name:'Open app ↗'}).click()
  await page.waitForTimeout(200)
  assert.equal(links.pop(),'https://lab.trialagents.com/#settings/team')
  await frame.getByRole('button',{name:'Support',exact:true}).click()
  await shot('settings')
  await frame.getByText('Privacy ↗').click()
  await page.waitForTimeout(100)
  assert.equal(links.pop(),'https://lab.trialagents.com/privacy')
  assert(!/plan|upgrade|billing|credits|\$/i.test(await text()),await text())

  // A draft created in the conversation appears, without a new panel
  const c=opened.structuredContent.workspace_context
  await inner().evaluate(()=>{app.touched=0})
  const draft=(await tool('create_lab_draft',{workspace_context:c,request_id:randomUUID(),product_id:'lab_glove',title:'Gloves from chat',answers:{size:'M'}})).structuredContent
  await inner().evaluate(()=>app.sync())
  await frame.locator('[data-field=size]').waitFor()
  assert.equal(await frame.locator('[data-field=size]').inputValue(),'M')
  // Edits in both places: different projects join, the same project asks
  await frame.locator('[data-field=quantity]').fill('100')
  await frame.locator('[data-field=quantity]').blur()
  await inner().evaluate(()=>app.settle())
  let rev=(await tool(key==='chatgpt'?'read_lab_screen':'read_lab',{workspace_context:c,project:draft.project,...(key==='claude'?{what:'screen'}:{})})).structuredContent
  assert.equal(rev.details.find(d=>d.field==='quantity').value,'100')
  const edit=key==='chatgpt'?'update_lab_draft':'edit_lab_draft'
  const changed=await tool(edit,{workspace_context:c,project:draft.project,base_revision:rev.revision,request_id:randomUUID(),changes:{answers:{unit:'item'},country:'DE'}})
  assert(!changed.isError,JSON.stringify(changed.content))
  await frame.locator('[data-field=size]').fill('L')
  await inner().evaluate(()=>app.flush())
  await frame.getByText('also changed somewhere else',{exact:false}).waitFor()
  await shot('conflict')
  assert.equal(await frame.locator('[data-field=size]').inputValue(),'L')
  await frame.getByRole('button',{name:'Load latest'}).click()
  await inner().waitForFunction(()=>document.querySelector('[data-field=size]').value==='M')
  assert.equal(await frame.locator('[data-field=country]').inputValue(),'DE')
  // Two panels never answer each other: an idle sync saves nothing
  const version=async()=>(await pg.query('SELECT version FROM lab.buyer_workspace WHERE buyer=$1',[buyer.id])).rows[0].version
  await inner().evaluate(()=>app.settle())
  const steady=await version()
  await inner().evaluate(async()=>{app.base='00000000-0000-4000-8000-000000000000';await app.sync()})
  await page.waitForTimeout(700)
  assert.equal(await version(),steady)
  await shot('1-details')

  // View vendors reads saved listings only
  await frame.getByRole('button',{name:'View vendors',exact:true}).click()
  await frame.locator('#vendors tbody tr').nth(10).waitFor()
  await inner().evaluate(()=>app.settle())
  const searches=async()=>(await pg.query('SELECT count(*)::int AS n FROM lab.price_searches WHERE buyer=$1',[buyer.id])).rows[0].n
  assert.equal(await searches(),0)
  assert.equal(messages.length,0)
  assert(!(await frame.locator('#vendors').innerText()).includes('@'))
  const total=await frame.locator('#vendors tbody tr').count()
  await frame.getByText('Check all '+total+' listings against public sources and save results to this project.',{exact:false}).waitFor()
  assert(!await frame.getByLabel('Listings to check').isVisible())
  await shot('2-vendors')
  // Unknown help stays keyboard accessible and names only this assistant
  await frame.locator('.unknown-value').first().focus()
  assert((await frame.locator('#unknown-help').innerText()).includes('Ask '+name))
  // One click, one job, one message. A refused message pauses the check.
  accept=false
  await frame.getByRole('button',{name:'Check prices & contacts'}).click()
  await frame.getByText('Paused · 0 checked, '+total+' remaining',{exact:false}).waitFor()
  assert.equal(messages.length,1)
  accept=true
  await frame.getByRole('button',{name:'Resume in '+name}).click()
  await frame.getByText('Checking prices & contacts · 0 of '+total,{exact:false}).waitFor()
  assert.equal(messages.length,2)
  assert.equal(await searches(),1)
  assert.match(messages[1],/\[Lab panel: project n\d+, job_[a-f0-9]{16}\]$/)
  assert(!/size|glove|@/i.test(messages[1]))
  await shot('2-checking')
  const read=async()=>(await tool(key==='chatgpt'?'read_lab_progress':'read_lab',{workspace_context:c,project:draft.project,...(key==='claude'?{what:'progress'}:{})})).structuredContent
  const job=await read(),row=job.next_rows[0]
  const saved=await tool('save_lab_result',{workspace_context:c,project:draft.project,job:job.job,request_id:randomUUID(),vendor_id:row.vendor_id,match:'exact',sku:'G-1',variant:'Nitrile gloves M',pack:'100 items',url:'https://'+row.website+'/g',checked_at:new Date().toISOString(),official_page_opened:true,amount:'7.50',currency:'EUR',tax:'excluded',exact_public_price:true})
  assert(!saved.isError,JSON.stringify(saved.content))
  await frame.getByText('Checking prices & contacts · 1 of '+total,{exact:false}).waitFor({timeout:25000})
  assert((await frame.locator('#vendors').innerText()).includes('EUR 7.50'))
  await frame.getByRole('button',{name:'Stop',exact:true}).click()
  await frame.getByText('Paused · 1 checked',{exact:false}).waitFor()
  assert.equal((await read()).status,'paused')

  // Add a vendor without form submission, review and submit once
  await frame.locator('#add-vendor').click()
  await frame.locator('dialog [name=company]').fill('Test Supplies')
  await frame.locator('dialog [name=website]').fill('test-supplies.example')
  await frame.locator('dialog [name=website]').press('Enter')
  assert.equal(await frame.locator('dialog').count(),0)
  await frame.locator('#vendors tbody input').nth(1).check()
  await frame.locator('#review').click()
  await frame.locator('#approve').waitFor()
  await shot('review')
  assert((await frame.locator('[role=dialog]').innerText()).includes('TrialAgents checks every quote request before it is sent to vendors.'))
  // Background changes never replace an open review
  await inner().evaluate(()=>app.sync())
  assert.equal(await frame.locator('#approve').count(),1)
  assert.equal((await pg.query("SELECT count(*)::int AS n FROM lab.requests WHERE buyer=$1 AND review<>'example'",[buyer.id])).rows[0].n,0)
  await frame.locator('#approve').dblclick()
  await frame.locator('main #comparison').getByText('Compare vendor responses').waitFor()
  assert.equal((await pg.query("SELECT count(*)::int AS n FROM lab.requests WHERE buyer=$1 AND review<>'example'",[buyer.id])).rows[0].n,1)
  assert.equal(calls.filter(x=>x[0]==='lab_panel_submit').length,1)
  await shot('3-submitted')
  // In-panel confirmation instead of a browser dialog
  await frame.getByRole('button',{name:'Cancel unsent requests'}).click()
  await frame.locator('dialog').getByRole('button',{name:'Confirm'}).click()
  await frame.getByText('Unsent requests cancelled').waitFor()
  // Revision checks: marker only, every ten seconds, paused when hidden, stopped on teardown
  await inner().evaluate(()=>app.settle())
  calls.length=0
  await page.waitForTimeout(11000)
  const marks=calls.filter(x=>x[1].mode==='revision')
  assert(marks.length===1,JSON.stringify(calls.map(x=>[x[0],x[1].mode])))
  assert.equal(calls.filter(x=>x[1].mode==='quote').length,0)

  // Archive and restore
  await inner().evaluate(()=>app.archive(app.current()))
  await frame.getByRole('button',{name:'Settings',exact:true}).click()
  await frame.getByRole('button',{name:'Archived quotes',exact:true}).click()
  await frame.getByRole('button',{name:'Restore quote'}).click()
  await inner().evaluate(()=>app.settle())
  // Two widths for each step
  for(const w of [900,390])for(const step of [0,1]){
    await page.setViewportSize({width:w,height:800})
    await frame.locator('.step').nth(step).click()
    assert(await inner().evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+w+' step '+(step+1))
    await shot((step+1)+'-'+w)
  }
  assert.deepEqual(errors,[])
  assert.deepEqual(outside,[])
  await context.close()
  console.log('PASS',name,'panel: example, details, joining edits, vendors, checks, stop, review, submission, quotes, archive, 1440/900/390')
}
try{await Promise.all([exercise('chatgpt'),exercise('claude')])}
finally{await browser.close()}
await pg.close()
process.exit(0)

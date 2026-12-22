// Run node shared/test_plugins.mjs <staging-directory> after shared/build.py.
// No database, buyer credentials, remote requests or delivery provider.
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {gunzipSync} from 'node:zlib'
import vm from 'node:vm'
import {panelAsset,activation} from './panels.mjs'
import {pluginResult,roleInbox} from './plugin-contacts.mjs'
const root=resolve(process.argv[2],'lab-runtime')
const read=file=>readFileSync(file,'utf8')
const json=file=>JSON.parse(read(file))
const fixture=json('shared/example.json')
const panel=panelAsset(root)
const web=read(root+'/index.html')
assert.deepEqual(panel.open({screen:'example'}),{screen:'example',...fixture,title:'Example quote',url:'https://lab.trialagents.com/#example'})
assert(!web.includes('renderLabExample')&&!panel.text.includes('renderLabExample'))
assert(web.includes("location.hash==='#settings/team'"))
assert.equal(panel.tool.annotations.readOnlyHint,true)
for(const args of [null,{screen:'example',buyer:'other'},{screen:'submit'},{screen:'account',url:'https://example.invalid'}])
  assert.throws(()=>panel.open(args),RangeError)
for(const resource of [panel.text,read(root+'/step2.html')]){
  assert.doesNotMatch(resource,/stripe|checkout|upgrade|subscription|choose your plan|\/ month|<iframe|\$49/i)
  new vm.Script(resource.match(/<script>([\s\S]*?)<\/script>/)[1])
}
assert.match(panel.text,/target="_blank" rel="noopener noreferrer"/)
class Element {
  children=[]
  focus(){}
  scrollIntoView(){}
  setAttribute(k,v){this[k]=v}
  append(...items){this.children.push(...items)}
  replaceChildren(...items){this.children=items}
  set textContent(value){this.children=[value]}
  get textContent(){return this.children.map(x=>x.textContent??x).join(' ')}
}
for(const bridge of [true,false]){
  const els={content:new Element(),open:new Element(),status:new Element()}
  const calls=[],inputs=[]
  const parent={postMessage:m=>calls.push(m)}
  const document={getElementById:id=>els[id],createElement:tag=>{
    const el=new Element()
    if(tag==='input')inputs.push(el)
    return el
  }}
  const window={addEventListener:(event,handler)=>{window.receive=handler}}
  vm.runInNewContext(panel.text.match(/<script>([\s\S]*?)<\/script>/)[1],{parent,document,window})
  const receive=m=>window.receive({source:parent,origin:'https://host.example',data:{jsonrpc:'2.0',...m}})
  receive({id:1,result:{protocolVersion:'2026-01-26',hostCapabilities:{openLinks:bridge}}})
  const open=screen=>receive({method:'ui/notifications/tool-result',params:{structuredContent:panel.open({screen})}})
  open('example')
  assert.equal(els.open.href,'https://lab.trialagents.com/#example')
  assert.match(els.content.textContent,/Example quote/)
  for(const screen of ['team','account']){
    open(screen)
    assert.equal(els.content.textContent,activation)
    assert.equal(els.open.href,panel.open({screen}).url)
    let prevented=false
    els.open.onclick({preventDefault:()=>{prevented=true}})
    assert.equal(prevented,bridge)
    if(bridge){
      assert.equal(calls.at(-1).method,'ui/open-link')
      assert.equal(calls.at(-1).params.url,els.open.href)
    }
  }
}
assert(roleInbox('sales@vendor.example'))
assert(!roleInbox('alice.smith@vendor.example'))
assert.deepEqual(pluginResult({email:'alice.smith@vendor.example',rows:[{email:'info@vendor.example'}]}),
  {email:null,rows:[{email:'info@vendor.example'}]})
const catalog=JSON.parse(gunzipSync(readFileSync('shared/catalogue.json.gz')))
const manifest=json('plugins/chatgpt/plugin.json')
const ext=manifest.extensions['com.openai'],listing=ext.interface
assert.equal(listing.shortDescription,'Find lab vendors & get quotes')
assert.equal(manifest.description,listing.shortDescription)
assert(listing.shortDescription.length<=30&&listing.longDescription.length<=4000)
assert.equal(ext.onboardingSkill,'./skills/lab/SKILL.md')
assert.equal(catalog.length,46)
assert.equal(new Set(catalog.map(p=>p.category_id)).size,9)
const categories=['Antibodies','Proteins','Enzymes','Assay kits','Cell lines','DNA','RNA','Peptides','Lab consumables']
for(const host of ['chatgpt','claude']){
  const dir='plugins/'+host+'/'
  const skill=read(dir+'skills/lab/SKILL.md')
  const listingText=read(dir+'README.md')
  const text=listingText.split('Describe what you need')[0]
  assert.match(skill,/^---\nname: lab\n/)
  assert.doesNotMatch(skill+listingText,host==='claude'?/chatgpt|openai/i:/claude|anthropic/i)
  assert(skill.includes(activation)&&skill.includes('LAB-101'))
  for(const label of [...categories,...catalog.map(p=>p.label)]){
    assert(text.includes(label),label)
    assert(listing.longDescription.split('Describe what you need')[0].includes(label),label)
  }
  assert(listing.defaultPrompt.every(p=>p.length<=128&&categories.some(c=>p.toLowerCase().includes(c.toLowerCase()))))
}
const {positive,negative}=ext.review.test_cases
assert.equal(positive.length,5)
assert.equal(negative.length,3)
assert.equal(ext.review.commerce,false)
assert.match(negative[0].prompt,/personal email/)
assert.match(negative[1].prompt,/another buyer/)
assert.match(negative[2].prompt,/sell them/)
assert.deepEqual(ext.review.prompts,positive.map(c=>c.prompt))
console.log('PASS listing, host skills, 46 products, 5+3 scenarios, example, simulated bridge, handoff and contact redaction')

assert.equal(listing.category,'Education & Research')
assert(listing.longDescription.length<=4000)
const kit=read('docs/plugins/REVIEW.md')
for(const entry of [...positive,...negative])assert(kit.includes(entry.prompt))
for(const entry of positive){
  const line=kit.split('\n').find(row=>row.includes(entry.prompt))
  assert.equal(line.split('|')[2].replaceAll('`','').trim(),entry.tools_triggered)
}
assert.match(positive[4].prompt,/established cell line/i)
assert(positive[4].tools_triggered.includes('create_lab_draft'))
for(const entry of [...positive.slice(0,4),...negative])assert(entry.prompt.includes(fixture.code))
for(const entry of positive)assert(kit.includes(entry.expected_behavior))
for(const entry of negative)assert(kit.includes(entry.description))
assert(!positive.some(c=>c.tools_triggered.includes('start_lab_checks')))
assert.deepEqual(fixture.vendors.map(v=>v.listed),[100,106,null,null,null])
const quotes=fixture.vendors.filter(v=>v.reply)
assert.deepEqual(quotes.map(v=>v.name),['West','East','Central'])
for(const v of fixture.vendors){
  assert(positive[1].expected_behavior.includes(v.name))
  assert.equal(v.selected,v.listed===null)
  if(v.listed!=null)assert(!v.reply&&!v.received&&!v.reference&&v.items==null)
  else assert(positive[3].expected_behavior.includes(v.name+' €'+v.items+' + €'+v.delivery+' = €'+(v.items+v.delivery)+' in '+v.workingDays))
}
const sameLot=quotes.filter(v=>v.reply.includes('same lot'))
assert.equal(sameLot.length,1)
assert(positive[2].expected_behavior.includes(sameLot[0].name+'’s '+sameLot[0].received))
assert(kit.includes('captured delivery walkthrough'))
assert(!positive.some(c=>c.tools_triggered.includes('lab_panel_submit')))
for(const host of ['chatgpt','claude']){
  const skill=read('plugins/'+host+'/skills/lab/SKILL.md')
  const listingText=read('plugins/'+host+'/README.md')
  assert(skill.includes('Check prices & contacts')&&listingText.includes('Check prices & contacts'))
  assert(skill.includes('start_lab_checks')&&skill.includes('save_lab_result'))
  assert(skill.includes('fixture mode')&&skill.includes('Never call `save_lab_result` for the example'))
  assert(skill.includes('reads saved data only'))
}
console.log('PASS category, review cases, fixture controls and explicit check instructions')

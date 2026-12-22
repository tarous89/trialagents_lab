import {wake} from './worker.mjs'
import {prepareProviders,labPortal,labPrice} from './providers.mjs'
import {readFileSync} from 'node:fs'
import {timingSafeEqual} from 'node:crypto'
import {authenticatedUser} from '../../lib/auth'
import {configureBilling} from './accounts.mjs'
import {stripeMode,stripeRequest} from '../../lib/stripe'
import {ADMIN_EMAIL,RESEND_API_URL} from '../../lib/email'
import {serviceClient,buyerView} from './outreach.mjs'
import {connect,root} from './store.mjs'
import {tools,call,instructions,commercialPreview,stepUri} from './tools.mjs'
import {pluginResult} from './plugin-contacts.mjs'
import {panelAsset,handoffInstructions} from './panels.mjs'

export const runtime='nodejs'
export const dynamic='force-dynamic'
const headers={'cache-control':'private, no-store','x-content-type-options':'nosniff','referrer-policy':'no-referrer',
 'x-frame-options':'DENY','content-security-policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}
const json=(value,status=200)=>Response.json(value,{status,headers})
function authorized(req){
  const token=process.env.LAB_MCP_TOKEN
  const provided=Buffer.from(req.headers.get('authorization')||'')
  const expected=Buffer.from('Bearer '+token)
  return token?.length>=40&&provided.length===expected.length&&timingSafeEqual(provided,expected)
}
let panel
async function rpc({jsonrpc,id,method,params}){
  const ok=result=>json({jsonrpc:'2.0',id,result})
  const fail=(code,message)=>json({jsonrpc:'2.0',id:id??null,error:{code,message}})
  if(jsonrpc!=='2.0'||typeof method!=='string')return fail(-32600,'Invalid request')
  if(id===undefined)return new Response(null,{status:202,headers})
  if(method==='initialize')return ok({protocolVersion:['2025-11-25','2025-06-18','2025-03-26'].includes(params?.protocolVersion)?params.protocolVersion:'2025-11-25',
    capabilities:{tools:{},resources:{}},serverInfo:{name:'TrialAgents Lab',version:'2.2.0'},instructions:handoffInstructions+' '+instructions})
  panel??=panelAsset(root())
  const mimeType='text/html;profile=mcp-app'
  if(method==='resources/list')return ok({resources:[{uri:panel.uri,name:panel.name,mimeType},{uri:stepUri,name:'Vendors and prices',mimeType}]})
  if(method==='resources/templates/list')return ok({resourceTemplates:[]})
  if(method==='resources/read'){
    const uri=params?.uri
    if(uri!==stepUri&&uri!==panel.uri)return fail(-32002,'Unknown resource')
    return ok({contents:[{uri,mimeType,text:uri===panel.uri?panel.text:readFileSync(root()+'/step2.html','utf8'),
      _meta:{ui:{prefersBorder:true,csp:{connectDomains:[],resourceDomains:[]}}}}]})
  }
  if(method==='ping')return ok({})
  if(method==='tools/list')return ok({tools:[panel.tool,...tools]})
  if(method!=='tools/call')return fail(-32601,'Method not found')
  try{
    if(params?.name===panel.tool.name){
      const result=buyerView(panel.open(params.arguments))
      return ok({structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}]})
    }
    const db=await connect()
    const result=buyerView(pluginResult(await call(db,params?.name,params?.arguments)))
    if(params.name==='open_step_2'&&result.ready!==false){
      const code=result.code||params.arguments.code
      const board=buyerView(pluginResult(await db.research.board(code)))
      return ok({structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}],_meta:{board,code}})
    }
    return ok({structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}]})
  }catch(e){
    return ok({isError:true,content:[{type:'text',text:e instanceof RangeError?'Check the item, source and supplied fields.':'Lab temporarily unavailable.'}]})
  }
}
// The browser uses a separate, allowlisted set of buyer fields. The authenticated
// form tool keeps the complete assistant instructions and schema.
const services=serviceClient(ADMIN_EMAIL,RESEND_API_URL)
configureBilling({enabled:()=>stripeMode()!=='not_configured',sales:()=>!!labPrice()&&!!labPortal()&&services.ready()&&process.env.LAB_BILLING_ENABLED!=='false',request:stripeRequest})
let buyerForms
async function buyerApi(data,user,signal){
  const db=await connect()
  if(data.action==='quoteEvents')return await db.quoteStream(user,data.requestId,signal)
  if(data.action==='saveProjects')return json(await db.projects.save(user,data))
  if(data.action==='prices')return json(buyerView(await db.research.progress(user,data.code,data.offset,data.restore===true)))
  await prepareProviders(stripeRequest,stripeMode)
  const flow=db.workflow(services)
  wake(flow)
  if(['dashboard','cancel','document'].includes(data.action))return json(await flow.dashboard(user,data))
  if(data.action==='followup'){
    const result=await flow.followup(user,data)
    wake(flow,true)
    return json(result)
  }
  if(data.action==='approve'){
    const result=await flow.approve(user,data)
    wake(flow,true)
    return json(result,result.limit?429:200)
  }
  if(data.action==='menu'){
    await db.visit(user.id)
    const workspace=await db.projects.load(user)
    workspace.listings=buyerView((workspace.listings||[]).map(v=>({...v,domain:v.email?.split('@')[1]})))
    return json({menu:db.menu,groups:db.groups,account:await db.account(user),workspace})
  }
  if(data.action==='directory')return json({vendors:await db.directory()})
  if(['checkout','portal','invite','join','leave','remove'].includes(data.action))return json(await db.manage(user,data))
  if(data.action==='identify')return json(await call(db,'identify',{sentence:data.sentence}))
  const p=db.items.get(data.pid)
  if(!p)throw new RangeError()
  if(data.action==='form'){
    buyerForms??=JSON.parse(readFileSync(root()+'/buyer-forms.json','utf8'))
    return json({...buyerForms[p.product_id],countries:JSON.parse(readFileSync(root()+'/countries.json','utf8'))})
  }
  if(data.action==='preview'||data.action==='review'){
    const result=await call(db,'prepare',{product_id:p.product_id,answers:data.answers,sentence:p.label,...(data.country?{country:data.country}:{})})
    const {status,errors}=result.draft
    const preview=commercialPreview(p,result.draft)
    // Keep diagnostic explanations and assistant follow-up questions out of the web response.
    if(data.action==='review'&&preview){
      if(typeof data.requestId!=='string'||!/^[a-f0-9-]{36}$/i.test(data.requestId))throw new RangeError()
      return json(buyerView(await flow.review(user,data,preview,p)))
    }
    let search=null
    if(preview&&data.action==='preview'&&data.enrich===true&&process.env.LAB_MCP_TOKEN?.length>=40){
      try{search=await db.research.begin(user,p.product_id,data.country,preview)}
      catch{console.warn('Lab price search unavailable')}
    }
    return json({status,search,canReview:!!preview,errors:Object.fromEntries(Object.keys(errors||{}).map(k=>[k,true]))})
  }
  if(data.action==='vendors'){
    const page=await db.list({product_id:p.product_id,offset:data.offset??0,limit:100,country:data.country})
    const rows=buyerView(page.candidates.map(({vendor_id,display_name,domain,contact_url,evidence})=>({
      vendor_id,display_name,domain,contact_url,evidence})))
    return json({rows,more:page.next_offset})
  }
  throw new RangeError()
}
export async function GET(req){
  const host=(req.headers.get('x-forwarded-host')||req.headers.get('host')||'').split(',')[0].trim().toLowerCase().split(':')[0]
  const path=req.headers.get('x-lab-route')
  if(host!=='lab.trialagents.com'||!['/','/lab-api','/mcp','/vendor','/lab-hook','/lab-mark.png'].includes(path))return json({},404)
  if(req.headers.has('origin')&&req.headers.get('origin')!=='https://lab.trialagents.com')return json({},403)
  if(path==='/mcp'&&!authorized(req))return json({},401)
  const publicPage=path==='/vendor'
  if(req.method==='GET'&&publicPage)return new Response(readFileSync(root()+path+'.html','utf8'),{headers:{...headers,'content-type':'text/html; charset=utf-8'}})
  if(path==='/lab-mark.png')return new Response(readFileSync(root()+'/mark.png'),{headers:{'content-type':'image/png'}})
  if(path==='/')void prepareProviders(stripeRequest,stripeMode)
  if(path==='/lab-hook')await prepareProviders(stripeRequest,stripeMode)
  const user=path==='/'||path==='/lab-api'?await authenticatedUser(req):null
  if(path==='/lab-api'&&!user)return json({},401)
  if(path==='/'&&!user)return new Response(null,{status:307,headers:{...headers,location:'https://lab.trialagents.com/auth?mode=login'}})
  if(path==='/'&&(req.method==='GET'||req.method==='HEAD'))
    return new Response(readFileSync(root()+'/index.html','utf8'),{headers:{...headers,'content-type':'text/html; charset=utf-8'}})
  if(path==='/'||req.method!=='POST')return json({},405)
  if(!/^application\/json(?:;|$)/i.test(req.headers.get('content-type')||''))return json({},415)
  const limit=path==='/vendor'?4300000:path==='/mcp'?16000:350000
  if(Number(req.headers.get('content-length'))>limit)return json({},413)
  let data,raw
  try{
    const reader=req.body.getReader(), chunks=[]
    let size=0
    for(;;){
      const {done,value}=await reader.read()
      if(done)break
      if((size+=value.length)>limit){await reader.cancel();return json({},413)}
      chunks.push(value)
    }
    raw=Buffer.concat(chunks).toString()
    data=JSON.parse(raw)
    if(!data||typeof data!=='object'||Array.isArray(data))throw new Error()
  }catch{return json({},400)}
  try{
    if(publicPage||path==='/lab-hook'){
      const flow=(await connect()).workflow(services)
      if(path==='/lab-hook')await flow.incoming(req,raw)
      else if(!/^[a-f0-9]{64}$/.test(data.token))return json({},403)
      const result=path==='/vendor'?await flow.vendor(data):{ok:true}
      wake(flow,data.action!=='load')
      return json(result,result.limit?429:200)
    }
    return path==='/mcp'?await rpc(data):await buyerApi(data,user,req.signal)}
  catch(e){
    if(e instanceof RangeError)return json({error:'Check the item and supplied fields.'},400)
    console.error('Lab request unavailable',e.code||'runtime')
    return json({error:'Lab temporarily unavailable.'},503)
  }
}
export const POST=GET

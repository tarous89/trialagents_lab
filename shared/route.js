import {readFileSync} from 'node:fs'
import {timingSafeEqual} from 'node:crypto'
import {authenticatedUser} from '../../lib/auth'
import {reviewKey} from './accounts.mjs'
import {connect,root} from './store.mjs'
import {tools,call,instructions} from './tools.mjs'

export const runtime='nodejs'
export const dynamic='force-dynamic'
const headers={'cache-control':'private, no-store','x-content-type-options':'nosniff','referrer-policy':'no-referrer',
 'x-frame-options':'DENY','content-security-policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}
const json=(value,status=200)=>Response.json(value,{status,headers})
function authorized(req){
  const token=process.env.LAB_MCP_TOKEN
  const provided=Buffer.from(req.headers.get('authorization')||'')
  const expected=Buffer.from('Bearer '+token)
  return token?.length>=40&&provided.length===expected.length&&timingSafeEqual(provided,expected)
}
async function rpc({jsonrpc,id,method,params}){
  const ok=result=>json({jsonrpc:'2.0',id,result})
  const fail=(code,message)=>json({jsonrpc:'2.0',id:id??null,error:{code,message}})
  if(jsonrpc!=='2.0'||typeof method!=='string')return fail(-32600,'Invalid request')
  if(id===undefined)return new Response(null,{status:202,headers})
  if(method==='initialize')return ok({protocolVersion:['2025-11-25','2025-06-18','2025-03-26'].includes(params?.protocolVersion)?params.protocolVersion:'2025-11-25',
    capabilities:{tools:{}},serverInfo:{name:'TrialAgents Lab',version:'2.0.0'},instructions})
  if(method==='ping')return ok({})
  if(method==='tools/list')return ok({tools})
  if(method!=='tools/call')return fail(-32601,'Method not found')
  try{
    const result=await call(await connect(),params?.name,params?.arguments)
    return ok({structuredContent:result,content:[{type:'text',text:JSON.stringify(result)}]})
  }catch(e){
    return ok({isError:true,content:[{type:'text',text:e instanceof RangeError?'Check the item, source and supplied fields.':'Lab temporarily unavailable.'}]})
  }
}
// The browser uses a separate, allowlisted set of buyer fields. The authenticated
// form tool keeps the complete assistant instructions and schema.
let buyerForms
async function buyerApi(data,user){
  const db=await connect()
  if(data.action==='menu')return json({menu:db.menu,groups:db.groups,account:await db.account(user)})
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
    const {status,preview,errors}=result.draft
    // Keep diagnostic explanations and assistant follow-up questions out of the web response.
    if(data.action==='review'&&preview){
      if(typeof data.requestId!=='string'||!/^[a-f0-9-]{36}$/i.test(data.requestId))throw new RangeError()
      const a=await db.account(user)
      const used=await db.consume(user.id,reviewKey(data),a.paid)
      if(used===null)return json({limit:true},429)
      return json({preview,used})
    }
    return json({status,canReview:!!preview,errors:Object.fromEntries(Object.keys(errors||{}).map(k=>[k,true]))})
  }
  if(data.action==='vendors'){
    const page=await db.list({product_id:p.product_id,offset:data.offset??0,limit:100,country:data.country})
    const rows=page.candidates.map(({vendor_id,display_name,domain,contact_url,evidence})=>({
      vendor_id,display_name,domain,contact_url,evidence:evidence.map(({email,...info})=>info)}))
    return json({rows,more:page.next_offset})
  }
  throw new RangeError()
}
export async function GET(req){
  const host=(req.headers.get('x-forwarded-host')||req.headers.get('host')||'').split(',')[0].trim().toLowerCase().split(':')[0]
  const path=req.headers.get('x-lab-route')
  if(host!=='lab.trialagents.com'||!['/','/lab-api','/mcp'].includes(path))return json({},404)
  if(req.headers.has('origin')&&req.headers.get('origin')!=='https://lab.trialagents.com')return json({},403)
  if(path==='/mcp'&&!authorized(req))return json({},401)
  const user=path==='/mcp'?null:await authenticatedUser(req)
  if(path==='/lab-api'&&!user)return json({},401)
  if(path==='/'&&(req.method==='GET'||req.method==='HEAD'))
    return new Response(readFileSync(root()+(user?'/index.html':'/login.html'),'utf8'),{headers:{...headers,'content-type':'text/html; charset=utf-8'}})
  if(path==='/'||req.method!=='POST')return json({},405)
  if(!/^application\/json(?:;|$)/i.test(req.headers.get('content-type')||''))return json({},415)
  if(Number(req.headers.get('content-length'))>16000)return json({},413)
  let data
  try{
    const reader=req.body.getReader(), chunks=[]
    let size=0
    for(;;){
      const {done,value}=await reader.read()
      if(done)break
      if((size+=value.length)>16000){await reader.cancel();return json({},413)}
      chunks.push(value)
    }
    data=JSON.parse(Buffer.concat(chunks).toString())
    if(!data||typeof data!=='object'||Array.isArray(data))throw new Error()
  }catch{return json({},400)}
  try{return path==='/mcp'?await rpc(data):await buyerApi(data,user)}
  catch(e){
    if(e instanceof RangeError)return json({error:'Check the item and supplied fields.'},400)
    console.error('Lab request unavailable',e.code||'runtime')
    return json({error:'Lab temporarily unavailable.'},503)
  }
}
export const POST=GET

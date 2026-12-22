import {createHash,randomUUID} from 'node:crypto'
import {Server,createMcpHandler} from '@modelcontextprotocol/server'
import {Refused} from './plugin-tools.mjs'
import {app,hosts,instructionsFor,isPanelUri,panelUri,toolList} from './plugin-descriptors.mjs'

// Streamable HTTP for one assistant host. Each host has its own OAuth audience, tools, panel and sandbox metadata.
const mime='text/html;profile=mcp-app'
export const metadataPath=host=>'/.well-known/oauth-protected-resource/lab/'+host
// Claude serves a panel from a host derived from the exact connector address.
export const claudeDomain=createHash('sha256').update(hosts.claude.audience).digest('hex').slice(0,32)+'.claudemcpcontent.com'
const csp={connectDomains:[],resourceDomains:[],frameDomains:[]}
export const panelMeta={
  chatgpt:{ui:{domain:app,csp},'openai/widgetDomain':app,'openai/widgetDescription':'The buyer’s TrialAgents Lab workspace: product details, vendors and prices, and quotes.',
    'openai/widgetCSP':{connect_domains:[],resource_domains:[],redirect_domains:[app]}},
  claude:{ui:{domain:claudeDomain,csp,preferredDisplayMode:'fullscreen'}}
}
export function protectedResource(host,issuer){
  return Response.json({resource:hosts[host].audience,authorization_servers:[issuer],scopes_supported:['mcp:tools'],bearer_methods_supported:['header'],
    resource_name:'TrialAgents Lab',resource_documentation:app+'/connectors',resource_policy_uri:app+'/privacy',resource_tos_uri:app+'/terms'},
    {headers:{'Cache-Control':'no-store'}})
}
const failed=text=>({isError:true,content:[{type:'text',text}]})

// authorize(token) returns the signed-in buyer or null. plugin() returns the typed operations. panel() returns the HTML.
export function labMcp({host,authorize,plugin,panel,version='0.1.0',log=()=>{}}){
  let shown
  const current=()=>shown??=Promise.resolve(panel()).then(html=>({html,uri:panelUri(host,createHash('sha256').update(html).digest('hex').slice(0,12))}),e=>{shown=null;throw e})
  return async request=>{
    if(new URL(request.url).pathname!==new URL(hosts[host].audience).pathname)return new Response(null,{status:404})
    const token=/^Bearer (\S+)$/i.exec(request.headers.get('authorization')??'')?.[1]
    let user
    try{if(token)user=await authorize(token)}
    catch{return Response.json({error:'Authorization temporarily unavailable'},{status:503,headers:{'Cache-Control':'no-store'}})}
    if(!user)return Response.json({error:'Connect TrialAgents Lab'},{status:401,headers:{'Cache-Control':'no-store',
      'WWW-Authenticate':'Bearer resource_metadata="'+new URL(metadataPath(host),hosts[host].audience).href+'", scope="mcp:tools"'}})
    const handler=createMcpHandler(()=>{
      const server=new Server({name:'TrialAgents Lab',version},{capabilities:{tools:{},resources:{}},instructions:instructionsFor(host)})
      server.setRequestHandler('tools/list',async()=>({tools:toolList(host,(await current()).uri)}))
      server.setRequestHandler('tools/call',async({params})=>{
        try{
          const operations=await plugin(user)
          return await operations.call(user,params.name,params.arguments??{},params._meta?.['openai/session'])
        }catch(e){
          if(e instanceof Refused)return failed(e.message)
          if(e instanceof RangeError)return failed('Check the supplied details and try again.')
          // Keep the tool and error class only. Never log inputs, messages or account data.
          const reference=randomUUID().slice(0,8)
          log(params.name,e?.code||e?.name||'error',reference)
          return failed('Lab is temporarily unavailable. Try again. Support reference '+reference+'.')
        }
      })
      server.setRequestHandler('resources/list',async()=>({resources:[{uri:(await current()).uri,name:'TrialAgents Lab workspace',mimeType:mime,_meta:panelMeta[host]}]}))
      server.setRequestHandler('resources/read',async({params})=>{
        // Conversations keep the panel address they opened with. Earlier versions of this host load the current panel.
        if(!isPanelUri(host,params.uri))throw Error('Unknown TrialAgents Lab resource')
        return {contents:[{uri:params.uri,mimeType:mime,text:(await current()).html,_meta:panelMeta[host]}]}
      })
      return server
    },{legacy:'stateless',maxRequestBodySize:1_500_000})
    const response=await handler.fetch(request)
    response.headers.set('Cache-Control','private, no-store')
    return response
  }
}

import {createHmac} from 'node:crypto'
import {readFile} from 'node:fs/promises'
import {introspectAccessToken} from '../../lib/oauth-server'
import {OAUTH_SCOPE,oauthIssuer} from '../../lib/oauth-config'
import {ADMIN_EMAIL,RESEND_API_URL} from '../../lib/email'
import {stripeMode,stripeRequest} from '../../lib/stripe'
import {connect,root} from './store.mjs'
import {serviceClient} from './outreach.mjs'
import {prepareProviders,labPortal,labPrice} from './providers.mjs'
import {configureBilling} from './accounts.mjs'
import {wake} from './worker.mjs'
import {labPlugin} from './plugin-tools.mjs'
import {labMcp,protectedResource} from './plugin-http.mjs'
import {hosts} from './plugin-descriptors.mjs'

// The Intel service hosts the endpoints. Each host has its own off switch and stays off until it is set to true.
const enabled=host=>process.env['LAB_'+host.toUpperCase()+'_ENABLED']==='true'
const services=serviceClient(ADMIN_EMAIL,RESEND_API_URL)
configureBilling({enabled:()=>stripeMode()!=='not_configured',sales:()=>!!labPrice()&&!!labPortal()&&services.ready()&&process.env.LAB_BILLING_ENABLED!=='false',request:stripeRequest})
function secret(){
  const own=process.env.LAB_PLUGIN_SECRET?.trim()
  if(own)return own
  const base=process.env.MCP_INTERNAL_SERVICE_TOKEN?.trim()||process.env.DATABASE_URL?.trim()
  if(!base)throw Error('Lab plugin secret missing')
  return createHmac('sha256',base).update('trialagents-lab-plugin').digest('base64url')
}
const authorize=host=>async token=>{
  const info=await introspectAccessToken(token)
  if(!info.active||!info.sub||!String(info.scope).split(' ').includes(OAUTH_SCOPE)||info.resource!==hosts[host].audience)return null
  const db=await connect()
  const [user]=await db.sql.unsafe('SELECT id,email,first_name AS "firstName",last_name AS "lastName" FROM public.users WHERE id=$1',[info.sub])
  return user??null
}
const operations={}
async function plugin(host,user){
  const db=await connect()
  // Prepares the shared email sender check only. No plugin operation opens checkout.
  await prepareProviders(stripeRequest,stripeMode)
  if(!operations[host]){
    const flow=db.workflow(services)
    operations[host]=labPlugin({db,host,flow,secret:secret(),wake:urgent=>wake(flow,urgent)})
  }
  await operations[host].provision(user)
  return operations[host]
}
const servers={}
export function handle(host,request){
  if(!enabled(host))return new Response(null,{status:404})
  servers[host]??=labMcp({host,authorize:authorize(host),plugin:user=>plugin(host,user),
    panel:()=>readFile(root()+'/panel-'+host+'.html','utf8'),log:(...details)=>console.error('Lab plugin call failed',host,...details)})
  return servers[host](request)
}
export const metadata=host=>enabled(host)?protectedResource(host,oauthIssuer()+'/oauth/intel'):new Response(null,{status:404})

import {validInternalMcpAdminRequest} from '../../../../lib/internal-auth'
import {ADMIN_EMAIL,RESEND_API_URL} from '../../../../lib/email'
import {stripeMode,stripeRequest} from '../../../../lib/stripe'
import {configureBilling} from '../../../lab-internal/accounts.mjs'
import {connect} from '../../../lab-internal/store.mjs'
import {prepareProviders} from '../../../lab-internal/providers.mjs'
import {serviceClient} from '../../../lab-internal/outreach.mjs'
import {wake} from '../../../lab-internal/worker.mjs'

export const dynamic='force-dynamic'
export const runtime='nodejs'
const json=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'private, no-store'}})
export async function GET(req){
  if(!validInternalMcpAdminRequest(req))return json({error:{code:'UNAUTHORIZED'}},401)
  try{
    const services=serviceClient(ADMIN_EMAIL,RESEND_API_URL)
    const flow=(await connect()).workflow(services)
    if(req.method==='GET'){
      const rows=await flow.pending(Number(new URL(req.url).searchParams.get('offset')||0))
      return json({rows:rows.slice(0,25),more:rows.length>25})
    }
    if(req.method!=='POST'||!req.headers.get('content-type')?.startsWith('application/json'))return json({},400)
    const {id,decision,routine}=await req.json()
    if(decision==='approved'){
      await prepareProviders(stripeRequest,stripeMode)
      configureBilling({enabled:()=>stripeMode()!=='not_configured',request:stripeRequest})
    }
    const result=await flow.decide(id,decision,routine)
    if(decision==='approved')wake(flow,true)
    return json(result)
  }catch(e){
    return e instanceof RangeError?json({error:{code:'REVIEW_REQUIRED'}},409):json({error:{code:'TEMPORARILY_UNAVAILABLE'}},503)
  }
}
export const POST=GET

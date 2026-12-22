// Lab-specific provider resources only. No checkout, payment, RFQ or test message during setup.
const home='https://lab.trialagents.com'
const priceKey='trialagents_lab_team_usd_49_monthly_v1'
const portalKey='trialagents_lab_portal_v1'
const handler=home+'/lab-hook'
const events=['email.delivered','email.bounced','email.failed','email.complained']
let setup,mail,price,portal
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms))
async function checked(response){
  if(!response.ok)throw Error('http_'+response.status)
  return response.json()
}
export async function provisionStripe(request,mode){
  if(!['live','test'].includes(mode))return {mode:'unset'}
  const api=async(path,fields,key)=>checked(await request('/'+path,{
    method:fields?'POST':'GET',cache:'no-store',signal:AbortSignal.timeout(9000),
    headers:fields?{'Content-Type':'application/x-www-form-urlencoded','Idempotency-Key':key+'-'+mode}:{},
    body:fields?new URLSearchParams(fields):undefined
  },mode))
  const prior=await api('prices?lookup_keys[]='+priceKey+'&limit=1')
  const p=prior.data[0]||await api('prices',{lookup_key:priceKey,currency:'usd',unit_amount:'4900','recurring[interval]':'month',
    'product_data[name]':'TrialAgents Lab Team','product_data[metadata][lab_plan]':'team','metadata[lab_plan]':'team'},priceKey)
  if(!p.active||p.currency!=='usd'||p.unit_amount!==4900||p.recurring?.interval!=='month'||p.recurring.interval_count!==1||
    p.metadata?.lab_plan!=='team'||p.livemode!==(mode==='live')||!p.id)throw Error('price_mismatch')
  price=p.id
  const configs=await api('billing_portal/configurations?active=true&limit=100')
  const config=configs.data.find(c=>c.metadata?.lab_portal===portalKey)||await api('billing_portal/configurations',{
    'business_profile[headline]':'Manage your TrialAgents Lab subscription',default_return_url:home+'/',
    'business_profile[privacy_policy_url]':'https://trialagents.com/privacy-policy',
    'features[invoice_history][enabled]':'true','features[payment_method_update][enabled]':'true',
    'features[subscription_cancel][enabled]':'true','features[subscription_cancel][mode]':'at_period_end',
    'metadata[lab_portal]':portalKey},portalKey)
  if(!config?.active||!config.id||config.is_default||!config.features?.subscription_cancel?.enabled)throw Error('portal_mismatch')
  portal=config.id
  return {mode,price:'usd_49_monthly',portal:'lab_only'}
}
export async function provisionMail(key,request=fetch){
  const api=async(path,body)=>{
    if(!key)throw Error('missing_key')
    const options={method:body?'POST':'GET',cache:'no-store',redirect:'error',headers:{Authorization:'Bearer '+key,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined}
    const run=()=>request('https://api.resend.com/'+path,{...options,signal:AbortSignal.timeout(8500)})
    const r=await run()
    if(r.status!==429)return checked(r)
    await wait(1800)
    return checked(await run())
  }
  const domains=(await api('domains?limit=100')).data
  const sender=domains.find(d=>d.name==='mail.trialagents.com')
  const inbound=domains.find(d=>d.status==='verified'&&d.capabilities?.receiving==='enabled'&&
    ['mail.trialagents.com','lab.trialagents.com','reply.trialagents.com','replies.trialagents.com','trialagents.com'].includes(d.name))
  mail={sender:sender?.status==='verified'&&sender?.capabilities?.sending!=='disabled',domain:inbound?.name}
  const result={sender:mail.sender?'verified':sender?.status||'not_listed',receiving:inbound?'enabled':'not_configured',hook:'missing'}
  try{
    await wait(650)
    const hooks=(await api('webhooks?limit=100')).data
    const existing=hooks.find(h=>h.endpoint===handler)
    await wait(650)
    const hook=existing?await api('webhooks/'+encodeURIComponent(existing.id)):await api('webhooks',{endpoint:handler,events:inbound?[...events,'email.received']:events})
    mail.receives=!!inbound&&(hook.events||existing?.events||[]).includes('email.received')
    if(hook.signing_secret&&hook.status!=='disabled')mail.secret=hook.signing_secret
    if(mail.secret&&hook.status!=='disabled')result.hook=existing?'connected':'created'
    if(existing&&!events.every(e=>existing.events?.includes(e)))result.hook='events_incomplete'
  }catch(e){result.hook=safe(e)}
  return result
}
function safe(error){return /^(http_\d+|price_mismatch|portal_mismatch|missing_key)$/.test(error?.message)?error.message:'unavailable'}
export function prepareProviders(stripeRequest,stripeMode){
  if(process.env.RENDER_SERVICE_ID!=='srv-da655mrncjis73anvej0')return Promise.resolve()
  if(!setup)setup=Promise.all([
    provisionStripe(stripeRequest,stripeMode()).catch(e=>({mode:stripeMode(),error:safe(e)})),
    provisionMail(process.env.RESEND_API_KEY).catch(e=>({error:safe(e)}))
  ]).then(([stripe,resend])=>{
    console.info('LabProviderSetup '+JSON.stringify({stripe,resend}))
    if(!portal||!mail?.secret)setTimeout(()=>{setup=null},1800000).unref?.()
  })
  return setup
}
export const labPrice=()=>price
export const labPortal=()=>portal
export const webhookSecret=()=>process.env.LAB_RESEND_WEBHOOK_SECRET||mail?.secret
export const replyDomain=()=>process.env.LAB_REPLY_DOMAIN||(mail?.secret&&mail?.domain)
export const senderVerified=()=>mail?.sender===true

export const receivingDomain=()=>webhookSecret()&&(process.env.LAB_REPLY_DOMAIN||(mail?.receives&&mail.domain))

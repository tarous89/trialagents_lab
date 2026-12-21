import {labPortal,labPrice} from './providers.mjs'
import {createHash,randomBytes} from 'node:crypto'

const hash=s=>createHash('sha256').update(s).digest('hex')
const home='https://lab.trialagents.com/'
const month="date_trunc('month',current_timestamp AT TIME ZONE 'UTC')::date"
// The host supplies its own mode-aware Stripe client. No duplicate credentials.
let provider
export function configureBilling(client){provider=client}
const enabled=()=>!!provider?.enabled()
export async function setupAccounts(t){
  await t.unsafe('CREATE TABLE IF NOT EXISTS lab.sent_usage (buyer text, request_key text, period date NOT NULL, PRIMARY KEY(buyer,request_key))')
  await t.unsafe('CREATE TABLE IF NOT EXISTS lab.team_plans (buyer text PRIMARY KEY, checkout text, customer text, subscription text)')
  await t.unsafe('CREATE TABLE IF NOT EXISTS lab.team_members (buyer text PRIMARY KEY, owner text NOT NULL, email text NOT NULL)')
  await t.unsafe('CREATE TABLE IF NOT EXISTS lab.team_invites (token text PRIMARY KEY, owner text NOT NULL, expires timestamptz NOT NULL)')
}

async function stripe(path,fields,key){
  const headers={'Content-Type':'application/x-www-form-urlencoded'}
  if(key)headers['Idempotency-Key']=key
  const r=await provider.request('/'+path,{headers,method:fields?'POST':'GET',
    body:fields?new URLSearchParams(fields):undefined,cache:'no-store',signal:AbortSignal.timeout(8000)})
  if(!r.ok)throw Error('Payment provider unavailable')
  return r.json()
}
function checkPrice(p){
  if(!p||p.currency!=='usd'||p.unit_amount!==4900||
    p.recurring?.interval!=='month'||p.recurring.interval_count!==1)throw Error('Check Lab price')
}
export function accounts(sql){
  async function active(owner){
    if(!enabled())return false
    const [plan]=await sql.unsafe('SELECT * FROM lab.team_plans WHERE buyer=$1',[owner])
    if(!plan)return false
    let subscription=plan.subscription
    if(!subscription&&plan.checkout){
      const session=await stripe('checkout/sessions/'+plan.checkout)
      if(session.status!=='complete'||session.client_reference_id!==owner)return false
      subscription=session.subscription
      await sql.unsafe('UPDATE lab.team_plans SET subscription=$2,customer=$3 WHERE buyer=$1 AND checkout=$4',[owner,subscription,session.customer,plan.checkout])
    }
    if(!subscription)return false
    const sub=await stripe('subscriptions/'+subscription)
    if(sub.status!=='active'||sub.metadata?.lab_owner!==owner)return false
    const item=sub.items.data[0]?.price
    if(labPrice()&&item?.id!==labPrice()&&item?.lookup_key)return false
    checkPrice(item)
    return true
  }
  async function account(user){
    const id=user.id
    const [m]=await sql.unsafe('SELECT owner FROM lab.team_members WHERE buyer=$1',[id])
    const owner=m?.owner||id
    const paid=await active(owner)
    const [row]=await sql.unsafe('SELECT count(*)::int AS used FROM lab.sent_usage WHERE buyer=$1 AND period='+month,[id])
    return {name:[user.firstName,user.lastName].filter(Boolean).join(' '),email:user.email,paid,used:row.used,
      member:!!m,billing:enabled()&&(paid||provider.sales?.()!==false),members:paid&&!m?await sql.unsafe('SELECT email FROM lab.team_members WHERE owner=$1',[id]):[]}
  }
  async function manage(user,data){
    const id=user.id,a=await account(user)
    if(data.action==='leave'){
      await sql.unsafe('DELETE FROM lab.team_members WHERE buyer=$1',[id])
      return account(user)
    }
    if(!enabled()||a.member)throw new RangeError()
    if(data.action==='checkout'&&!a.paid&&a.billing){
      const [old]=await sql.unsafe('SELECT * FROM lab.team_plans WHERE buyer=$1',[id])
      if(old?.checkout){
        const previous=await stripe('checkout/sessions/'+old.checkout)
        if(previous.status==='open')return {url:previous.url}
        if(old.subscription&&!['canceled','incomplete_expired'].includes((await stripe('subscriptions/'+old.subscription)).status))throw new RangeError()
      }

      if(!labPrice())throw new RangeError()
      const session=await stripe('checkout/sessions',{mode:'subscription',client_reference_id:id,customer_email:user.email,
        'metadata[lab_owner]':id,
        'line_items[0][price]':labPrice(),'line_items[0][quantity]':'1','subscription_data[metadata][lab_owner]':id,
        success_url:home,cancel_url:home},'lab-'+hash(id+(old?.checkout||'')))
      await sql.unsafe('INSERT INTO lab.team_plans(buyer,checkout) VALUES($1,$2) ON CONFLICT(buyer) DO UPDATE SET checkout=$2,subscription=NULL,customer=NULL',[id,session.id])
      return {url:session.url}
    }
    if(data.action==='join'&&!a.paid&&typeof data.code==='string'){
      const [invite]=await sql.unsafe('SELECT owner FROM lab.team_invites WHERE token=$1 AND expires>now()',[hash(data.code)])
      if(!invite||invite.owner===id||!await active(invite.owner))throw new RangeError()
      const claimed=await sql.unsafe('WITH claimed AS (DELETE FROM lab.team_invites WHERE token=$1 AND expires>now() RETURNING owner) INSERT INTO lab.team_members SELECT $2,owner,$3 FROM claimed RETURNING buyer',[hash(data.code),id,user.email])
      if(!claimed.length)throw new RangeError()
      return account(user)
    }
    if(data.action==='portal'){
      const [p]=await sql.unsafe('SELECT customer FROM lab.team_plans WHERE buyer=$1',[id])
      if(!p?.customer||!labPortal())throw new RangeError()
      const session=await stripe('billing_portal/sessions',{customer:p.customer,configuration:labPortal(),return_url:home})
      return {url:session.url}
    }
    if(!a.paid)throw new RangeError()
    if(data.action==='invite'){
      const code=randomBytes(24).toString('base64url')
      await sql.unsafe("INSERT INTO lab.team_invites VALUES($1,$2,now()+interval '24 hours')",[hash(code),id])
      return {code}
    }
    if(data.action==='remove'){
      await sql.unsafe('DELETE FROM lab.team_members WHERE owner=$1 AND email=$2',[id,data.email])
      return account(user)
    }
    throw new RangeError()
  }
  return {account,manage}
}

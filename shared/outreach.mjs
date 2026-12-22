import {markerSQL,visibleQuote} from './quote-events.mjs'
import {roleInbox} from './plugin-contacts.mjs'
import {senderVerified,webhookSecret,replyDomain,receivingDomain} from './providers.mjs'
import {randomBytes,randomUUID,createHmac,timingSafeEqual} from 'node:crypto'
import {readFileSync} from 'node:fs'
import {previewText} from './labels.mjs'

const home='https://lab.trialagents.com'
const from='RFQ via TrialAgents <rfq@mail.trialagents.com>'
const token=()=>randomBytes(32).toString('hex')
const validEmail=x=>typeof x==='string'&&x.length<=254&&/^[a-z0-9._+%-]+@[a-z0-9.-]+\.[a-z]{2,}$/i.test(x)
export function companyEmail(value,domain){
  const host=domain?.toLowerCase().replace(/^www\./,'')
  const address=value?.trim?.().toLowerCase()
  if(!host||!validEmail(address))return null
  const [local,mailHost]=address.split('@')
  if(/^(?:no[._-]?reply|do[._-]?not[._-]?reply|mailer-daemon|private|personal|abuse|privacy|unsubscribe|postmaster)$/.test(local)||mailHost.includes('remove-this'))return null
  return mailHost===host||mailHost.endsWith('.'+host)?address:null
}
const html=s=>String(s??'').replace(/[<>&"']/g,x=>'&#'+x.charCodeAt(0)+';')
const check=ok=>{if(!ok)throw new RangeError()}
const clean=(s,n=160)=>{check(typeof s==='string'&&s.trim()&&s.length<=n&&!/[\x00-\x1f]/.test(s));return s.trim()}
const file=name=>readFileSync(process.cwd()+'/lab-runtime/'+name,'utf8')
const month="date_trunc('month',current_timestamp AT TIME ZONE 'UTC')::date"
const lock=(t,id)=>t.unsafe("SELECT pg_advisory_xact_lock(hashtext('lab.send'),hashtext($1))",[id])
const query=(t,s,...args)=>t.unsafe(s,args)
const one=async(...args)=>(await query(...args))[0]
const js=JSON.stringify
export async function setupOutreach(t){
  for(const ddl of [
    'reviews_v2(id text primary key,buyer text, draft text, snapshot jsonb, created timestamptz default now())',
    'requests(id text primary key,buyer text,email text,review text,admin_key text unique,spec jsonb,created timestamptz default now(),sent timestamptz, reservation date,cancelled boolean default false,unique(buyer,review))',
    'targets(id text primary key,request text references lab.requests,company text,domain text,address text,access_key text unique,channel text,state text,stopped boolean default false,receipt text,verified timestamptz,unique(request,address))',
    'outbox(id text primary key,request text,target text,kind text,payload jsonb,state text default \'queued\',attempts int default 0,run_at timestamptz default now(),started timestamptz,receipt text)',
    'responses(id text primary key,target text references lab.targets,created timestamptz default now(),details jsonb,pdf text)',
    "dispatch_reviews(request text primary key references lab.requests,decision text NOT NULL DEFAULT 'pending' CHECK(decision IN ('pending','approved','declined')),decided_at timestamptz)",
    "dispatch_batches(id text primary key,request text references lab.requests,decision text NOT NULL DEFAULT 'pending' CHECK(decision IN ('pending','approved','declined')),created timestamptz default now(),decided_at timestamptz)",
    'mail_events(id text primary key,receipt text,event text,created timestamptz default now())'
  ])await t.unsafe('CREATE TABLE IF NOT EXISTS lab.'+ddl)
  await t.unsafe('ALTER TABLE lab.outbox ADD COLUMN IF NOT EXISTS created timestamptz, ADD COLUMN IF NOT EXISTS message text')
  await t.unsafe('CREATE INDEX IF NOT EXISTS lab_target_messages ON lab.outbox(target,kind)')
  await t.unsafe('ALTER TABLE lab.targets ADD COLUMN IF NOT EXISTS geo text, ADD COLUMN IF NOT EXISTS vendor_id text, ADD COLUMN IF NOT EXISTS batch text REFERENCES lab.dispatch_batches, ADD COLUMN IF NOT EXISTS manual boolean DEFAULT false')
  await t.unsafe('CREATE INDEX IF NOT EXISTS lab_batch_request ON lab.dispatch_batches(request)')
  // Keep the original decisions readable without altering the release status of legacy mail.
  await t.unsafe(`CREATE OR REPLACE VIEW lab.delivery_reviews AS
    SELECT request AS id,request,decision,NULL::timestamptz AS created FROM lab.dispatch_reviews
    UNION ALL SELECT id,request,decision,created FROM lab.dispatch_batches`)
  await t.unsafe("CREATE INDEX IF NOT EXISTS lab_pending ON lab.outbox(run_at) WHERE state IN ('queued','sending')")
  await t.unsafe('CREATE INDEX IF NOT EXISTS lab_responses ON lab.responses(target,created)')
}

function emailBody(e,rows){
  const template=file('email.html')
  return template.replace(/<sc-for[^>]*>([\s\S]*?)<\/sc-for>/,(_,row)=>rows.map(([k,v])=>row.replace(/{{row\.([kv])}}/g,(_,key)=>html(key==='k'?k:v))).join(''))
    .replace(/{{e\.(\w+)}}/g,(_,key)=>html(e[key]))
}
// Share only the country name for delivery. Never include a street address.
function publicSpec({code,title,rows,due,buyer,region}){return {code,title,rows,due,buyer,region}}
function replyRoute(target){
  const domain=receivingDomain()
  return domain&&target.id?{reply_to:'rfq+'+target.id+'@'+domain}:{}
}
export function vendorMail(spec,target){
  const url=home+'/vendor#'+target.access_key
  const e={url,stop:url+'!stop',code:spec.code,hello:'Hello '+target.company+',',
    line1:spec.buyer+' is requesting a quote for '+spec.title+'.',
    line2:'Please confirm delivery to '+spec.region+' in the form below. You can attach your official quotation or decline the request. No account is required.',
    cta:'Submit your quote',noReply:replyRoute(target).reply_to?'Reply to this email for questions.':'Please do not reply directly to this email.',
    signoff:'Thank you,',foot:'This is a request for a quote. No order has been placed.'}
  return {from,...replyRoute(target),to:[target.address],subject:'RFQ – '+spec.title,
    html:emailBody(e,[['Item',spec.title],...spec.rows.filter(([k])=>/quantity|^unit$|pack size/i.test(k)).slice(0,3),['Ship to',spec.region],['Respond by',spec.due]]),
    text:[e.hello,e.line1,e.line2,e.cta+' · '+url,e.noReply,e.code,'Stop emails about this request: '+e.stop].join('\n\n')}
}
const enqueue=(t,r,target,kind,payload,id=randomUUID())=>query(t,'INSERT INTO lab.outbox(id,request,target,kind,payload,created) VALUES ($1,$2,$3,$4,$5::text::jsonb,now()) ON CONFLICT DO NOTHING',id,r.id,target,kind,js(payload))
function partner(domain){
  const p=process.env.LAB_FORM_DOMAIN
  if(!p||domain!==p||!process.env.LAB_FORM_SECRET)return false
  const url=new URL(process.env.LAB_FORM_URL)
  return url.protocol==='https:'&&url.hostname===p&&!url.username&&!url.password
}
function validateAnswer(d,spec){
  const {f,choice,reason,pdf}=d
  check(['yes','no','alt'].includes(choice)&&validEmail(f?.email))
  const fields={name:clean(f.name),email:f.email,company:clean(f.company),notes:typeof f.notes==='string'?f.notes.slice(0,3000):''}
  // Bind answers to the ordered specification the vendor actually received.
  if(d.answers!=null){
    check(Array.isArray(d.answers)&&d.answers.length===spec.rows.length&&
      d.answers.every(v=>typeof v==='string'&&v.length<=500))
    fields.answers=d.answers.map(v=>v.trim())
  }
  if(choice==='no'){
    const decline=clean(reason)
    return {f:fields,choice,reason:decline,...(decline==='Cannot ship to this country'?{shipping:false,destination:spec.region}:{})}
  }
  check(d.shipping===true&&spec.region&&d.destination===spec.region)
  if(choice==='alt')fields.alt=clean(f.alt,1500)
  for(const k of ['price','delivery','lead']){
    const v=k==='delivery'&&!f.delivery?'0':f[k]
    check(typeof v==='string'&&/^\d{1,9}(\.\d{1,2})?$/.test(v)&&(k==='delivery'||+v>0)&&(k!=='lead'||Number.isInteger(+v)))
    fields[k]=v
  }
  check(/^\d{4}-\d\d-\d\d$/.test(f.valid)&&Number.isFinite(Date.parse(f.valid))&&new Date(f.valid).toISOString().slice(0,10)===f.valid&&f.valid>=new Date().toISOString().slice(0,10))
  if(pdf){
    check(typeof pdf==='string'&&pdf.length<=4200000&&/^[a-zA-Z0-9+/]+=*$/.test(pdf))
    const b=Buffer.from(pdf,'base64')
    check(b.length<=3145728&&b.subarray(0,5).toString()==='%PDF-'&&b.subarray(-1024).includes('%%EOF'))
  }
  return {choice,shipping:true,destination:spec.region,f:{...fields,valid:f.valid,ref:f.ref?clean(f.ref):''},attached:!!pdf}
}

// The buyer supplies text and an owned target ID, never a recipient or sender.
const followable=`t.receipt IS NOT NULL AND t.address IS NOT NULL AND t.access_key IS NOT NULL
  AND t.verified>now()-interval '30 days' AND NOT t.stopped AND NOT r.cancelled
  AND r.review IS DISTINCT FROM 'example' AND t.state NOT IN ('Bounced','Failed','Complaint','Cancelled','Cannot ship','Declined')
  AND EXISTS(SELECT 1 FROM lab.delivery_reviews dr WHERE dr.id=coalesce(t.batch,t.request)
    AND dr.request=r.id AND dr.decision='approved')
  AND NOT EXISTS(SELECT 1 FROM lab.mail_events me WHERE me.receipt=t.receipt AND me.event IN ('email.bounced','email.failed','email.complained'))
  AND (SELECT a.details->>'choice' FROM lab.responses a WHERE a.target=t.id AND a.details->>'choice' IN ('yes','alt','no')
       ORDER BY a.created DESC LIMIT 1) IS DISTINCT FROM 'no'`
function messageText(body){
  check(typeof body==='string'&&body.trim()&&body.length<=3000&&!/[\x00-\x08\x0b-\x1f]/.test(body))
  return body.trim()
}
export function buyerView(value){
  return JSON.parse(JSON.stringify(value,(key,v)=>{
    if(['email','address','from','messageId','access_key'].includes(key))return undefined
    if(typeof v!=='string')return v
    if(!v.includes('@')&&!v.includes('/vendor#'))return v
    return v.replace(/(?:https?:\/\/[^\s]+)?\/vendor#[\da-f]{64}(?:!stop)?/gi,'[private link]')
      .replace(/[\w.+%'-]+@[\w.-]+\.[a-z]{2,}/gi,'[email hidden]')
  }))
}

// Advisory only. Never attach this to spec, which also feeds buyer and vendor views.
export function adminScreening(spec){
  const flags=[]
  const rows=spec?.rows
  const complete=spec?.pid && spec.title && Array.isArray(rows) && rows.length &&
    rows.every(row=>Array.isArray(row)&&row.length===2&&row.every(v=>typeof v==='string'))
  if(!complete)flags.push('Incomplete request data')
  const text=[spec?.title,...(complete?rows.flat():[])].join(' ').normalize('NFKC')
    .replace(/\p{Cf}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ')
  if(/\b(?:hazardous|biohazard\w*|pathogen\w*|infectious|virulen\w*|toxins?|neurotoxins?|select agents?|biosafety level [34]|bsl [34]|dual use)\b/u.test(text))
    flags.push('Potential biological hazard')
  if(/\b(?:restricted|controlled material|export control\w*|permit required|licen[cs]e required|without (?:approval|authorization|authorisation|a permit)|bypass|evade)\b/u.test(text))
    flags.push('Authorization or handling restrictions')
  if(['primary_cell','derived_cell','genomic_dna','extracted_rna'].includes(spec?.pid) &&
    /\b(?:human|patients?|donors?)\b/u.test(text))flags.push('Check donor permissions and intended use')
  if(['gene_synthesis','custom_cell_line','plasmid','dna_fragment','cdna_clone'].includes(spec?.pid))
    flags.push('Review genetic material and intended use')
  return flags.length
    ? 'Internal screening — Review required. '+flags.join('. ')+'. Keep pending until resolved. Contact the buyer for clarification or authorization if needed.'
    : 'Internal screening — No automated flags. Standard staff review still required.'
}

export function outreach(sql,account,services){
  const notify=(to,subject,text)=>({from:process.env.AUTH_FROM_EMAIL,to:[to],subject,text})
  // The catalogue is not a safety classification. Unlisted business contacts
  // enter staff review only. The screened preview and routine check still apply.
  const manualRoute=x=>roleInbox(x.address)&&companyEmail(x.address,x.domain)===x.address
  async function denials(t,pid,country){
    const rows=await query(t,`SELECT DISTINCT ON (vendor_id) vendor_id,data->>'ships_to_country' AS ships
      FROM lab.observations WHERE country=$1 AND product_id=$2 AND kind='contact'
      AND data->>'ships_to_country' IS NOT NULL ORDER BY vendor_id,recorded_at DESC`,country,pid)
    return new Set(rows.filter(r=>r.ships==='false').map(r=>r.vendor_id))
  }
  // Locality hints alone do not establish shipping coverage.
  async function routes(t,pid,country){
    const rows=await query(t,`SELECT l.vendor_id, l.details, (SELECT o.data FROM lab.observations o
      WHERE o.vendor_id=l.vendor_id AND o.country=$1 AND o.product_id=$2 AND o.kind='contact'
        AND o.data->>'email' IS NOT NULL ORDER BY recorded_at DESC LIMIT 1) AS contact,
      (SELECT o.data FROM lab.observations o WHERE o.vendor_id=l.vendor_id AND o.country=$1 AND o.product_id=$2
        AND o.kind='contact' AND o.data->>'ships_to_country' IS NOT NULL ORDER BY recorded_at DESC LIMIT 1) AS shipping
      FROM lab.listings l WHERE l.product_id=$2 AND l.revision=(SELECT revision FROM lab.catalogue_v1 ORDER BY loaded_at DESC LIMIT 1)`,country,pid)
    const result=new Map()
    for(const {vendor_id,details:v,contact,shipping} of rows){
      const host=v.domain?.toLowerCase().replace(/^www\./,'')
      const address=companyEmail(contact?.email||v.email,host)
      if(!address)continue
      // Unknown coverage is a question for the vendor. Respect an explicit denial.
      if(shipping?.ships_to_country===false)continue
      result.set(vendor_id,{address,domain:host})
    }
    return result
  }
  async function review(user,d,preview,p){
    check(Array.isArray(d.targets)&&d.targets.length>0&&d.targets.length<=1100)
    check(d.requestId!=='example'&&!d.targets.some(x=>String(x?.id).startsWith('example-')))
    check((await one(sql,"SELECT count(*)::int AS n FROM lab.reviews_v2 WHERE buyer=$1 AND created>now()-interval '1 minute'",user.id)).n<30)
    const eligible=services.verified() ? await routes(sql,d.pid,d.country) : new Map()
    const denied=await denials(sql,d.pid,d.country)
    const previous=await one(sql,'SELECT spec,ARRAY(SELECT address FROM lab.targets WHERE request=r.id AND address IS NOT NULL) AS used FROM lab.requests r WHERE buyer=$1 AND review=$2',user.id,d.requestId)
    const directory=await query(sql,`SELECT DISTINCT ON (l.vendor_id) l.vendor_id,l.details,
      (SELECT o.data->>'email' FROM lab.observations o WHERE o.vendor_id=l.vendor_id AND o.country=$1 AND o.product_id=$2 AND o.kind='contact' AND o.data->>'email' IS NOT NULL ORDER BY recorded_at DESC LIMIT 1) AS contact
      FROM lab.listings l JOIN lab.catalogue_v1 c USING(revision) ORDER BY l.vendor_id,c.loaded_at DESC,(l.product_id=$2) DESC,l.rank`,d.country,p.product_id)
    const byId=new Map(directory.map(v=>[v.vendor_id,v]))
    const unique=new Set(),emails=new Set()
    const targets=d.targets.map(x=>{
      const record=byId.get(x.id),v=record?.details
      check(v||/^custom-[a-f0-9-]{36}$/.test(x.id))
      const company=clean(v?.display_name||x.name),domain=String(v?.domain||x.domain||'').toLowerCase()
      if(!v)check(/^[a-z0-9.-]+\.[a-z]{2,}$/.test(domain))
      const saved=companyEmail(record?.contact||v?.email,v?.domain)
      const supplied=x.email?.trim().toLowerCase()
      const candidate=saved&&previous?.used.includes(supplied)&&!previous.used.includes(saved)?saved:supplied||saved
      if(x.email)check(validEmail(supplied))
      const address=validEmail(candidate)?candidate.toLowerCase():null
      check(!unique.has(x.id))
      unique.add(x.id)
      const facts=eligible.get(x.id)
      const manual=!!address&&facts?.address!==address&&!denied.has(x.id)&&manualRoute({address,domain})
      const reason=!address?'No email available':emails.has(address)?'Duplicate email':
        manual||facts?.address===address?'':'Delivery checks required'
      const verified=!reason
      if(verified)emails.add(address)
      return {id:x.id,company,domain,address,manual,verified,reason,channel:address?'email':'lookup',geo:x.geo?clean(x.geo):''}
    })
    const form=JSON.parse(file('buyer-forms.json'))[d.pid]
    const region=JSON.parse(file('countries.json'))[d.country]
    check(region)
    const text=previewText({preview,form,choice:{name:p.label,id:d.pid}},d.answers)
    const rows=text.split('\n').map(line=>{const [key,...v]=line.split(' · ');return [key,v.join(' · ')]})
    const title=clean(String(preview.product_name||preview.name||preview.product||p.label).replace(/[\r\n]+/g,' ').slice(0,200),220)
    const sender=[d.name,d.org].filter(x=>x?.trim()).map(x=>clean(x)).join(' · ')
    check(!/https?:|www\.|@/i.test(sender))
    const id=randomUUID(),code='LAB-'+id.slice(0,8).toUpperCase()
    const due=previous?.spec.due||preview.reply_by||new Date(Date.now()+7*86400000).toISOString().slice(0,10)
    const spec={code,title,region,rows,due,sender,targets,pid:d.pid,country:d.country,version:3}
    await query(sql,"DELETE FROM lab.reviews_v2 WHERE created<now()-interval '30 minutes'")
    await query(sql,'INSERT INTO lab.reviews_v2(id,buyer,draft,snapshot) VALUES($1,$2,$3,$4::text::jsonb)',id,user.id,d.requestId,js(spec))
    return {preview,reviewId:id,targets,due,title,sender,region,previousAnonymous:previous?previous.spec.buyer==='A buyer on TrialAgents':null,available:services.ready()&&services.verified()}
  }
  async function approve(user,d){
    check(services.ready()&&typeof d.anonymous==='boolean'&&d.approve===true)
    const a=await account(user)
    return sql.begin(async t=>{
      await lock(t,user.id)
      const prev=await one(t,`SELECT r.id FROM lab.requests r WHERE buyer=$1 AND
        (id=$2 OR EXISTS(SELECT 1 FROM lab.dispatch_batches b WHERE b.request=r.id AND b.id=$2))`,user.id,d.reviewId)
      if(prev)return prev
      const row=await one(t,"SELECT * FROM lab.reviews_v2 WHERE id=$1 AND buyer=$2 AND created>now()-interval '30 minutes'",d.reviewId,user.id)
      check(row)
      const prior=await one(t,'SELECT *,reservation='+month+' AS reserved FROM lab.requests WHERE buyer=$1 AND review=$2 FOR UPDATE',user.id,row.draft)
      check(!prior?.cancelled)
      if(!a.paid&&!prior?.sent&&!prior?.reserved){
        const {n}=await one(t,'SELECT count(*)::int AS n FROM lab.requests WHERE buyer=$1 AND reservation='+month,user.id)
        if(n>=10||a.used>=10)return {limit:true}
      }
      const recent=await one(t,`SELECT count(*)::int AS n FROM lab.reviews_v2 v
        WHERE v.buyer=$1 AND v.created>now()-interval '10 minutes'
        AND (EXISTS(SELECT 1 FROM lab.requests r WHERE r.id=v.id)
          OR EXISTS(SELECT 1 FROM lab.dispatch_batches b WHERE b.id=v.id))`,user.id)
      check(recent.n<25)
      const {targets,sender,...spec}=row.snapshot
      check(d.anonymous||sender)
      spec.buyer=d.anonymous?'A buyer on TrialAgents':sender
      check(spec.version===3&&services.verified())
      // Keep the original quote and disclosure immutable across contact refreshes.
      if(prior){
        spec.code=prior.spec.code
        check((await one(t,'SELECT spec=$2::text::jsonb AS same FROM lab.requests WHERE id=$1',prior.id,js(spec))).same)
      }
      const r=prior||await one(t,'INSERT INTO lab.requests(id,buyer,email,review,spec) VALUES($1,$2,$3,$4,$5::text::jsonb) RETURNING *',row.id,user.id,user.email,row.draft,js(spec))
      const allowed=await routes(t,spec.pid,spec.country)
      const denied=await denials(t,spec.pid,spec.country)
      const existing=await query(t,'SELECT vendor_id,address FROM lab.targets WHERE request=$1',r.id)
      const addresses=new Set(existing.filter(v=>v.address).map(v=>v.address.trim().toLowerCase()))
      const known=new Set(existing.map(v=>v.vendor_id))
      const additions=[]
      for(const x of targets){
        const duplicate=x.address&&addresses.has(x.address)
        const send=!duplicate&&x.verified&&!denied.has(x.id)&&(x.manual?manualRoute(x):allowed.get(x.id)?.address===x.address)
        if(!send&&known.has(x.id))continue
        if(send)addresses.add(x.address)
        additions.push({...x,send,address:send?x.address:null,state:send?'Sent to TrialAgents':
          duplicate?'Duplicate contact':!x.address?'Not sent · No email available':'Not sent · Delivery checks required'})
      }
      if(!additions.length)return {id:r.id}
      const count=additions.filter(x=>x.send).length
      if(count){
        await query(t,'INSERT INTO lab.dispatch_batches(id,request) VALUES($1,$2)',row.id,r.id)
        await enqueue(t,r,null,'admin',notify(services.admin,'Review Lab request · '+spec.code,
          adminScreening(spec)+'\n\n'+user.email+' submitted '+spec.title+' for '+spec.region+'. Review '+count+' new contacts. Verify business inboxes and delivery before release.\n\nhttps://admin.trialagents.com/admin/lab#request-'+row.id))
      }
      for(const x of additions){
        if(x.send&&known.has(x.id))await query(t,"DELETE FROM lab.targets WHERE request=$1 AND vendor_id=$2 AND verified IS NULL AND address IS NULL AND receipt IS NULL AND (state LIKE 'Not sent · %' OR state='Duplicate contact' OR state='Skipped · not eligible')",r.id,x.id)
        await query(t,`INSERT INTO lab.targets(id,request,company,domain,address,access_key,channel,state,geo,vendor_id,verified,batch,manual)
          VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,CASE WHEN $11 THEN now() END,$12,$13)`,
          randomUUID(),r.id,x.company,x.domain,x.address,token(),x.channel,x.state,x.geo,x.id,x.send,x.send?row.id:null,!!x.manual)
      }
      return {id:r.id}
    })
  }
  // Exposed only by the authenticated internal admin route. A read cannot release mail.
  async function pending(offset=0){
    check(Number.isSafeInteger(offset)&&offset>=0&&offset<=1000000)
    const rows=await query(sql,`SELECT d.id,r.email,coalesce(d.created,r.created) AS created,r.spec,
      (SELECT jsonb_agg(jsonb_build_object('name',v.company||CASE WHEN v.manual THEN ' (verify business inbox, product and destination)' ELSE '' END,'email',v.address) ORDER BY v.company)
        FROM lab.targets v WHERE v.request=r.id AND coalesce(v.batch,v.request)=d.id AND v.verified IS NOT NULL) AS recipients
      FROM lab.requests r JOIN lab.delivery_reviews d ON d.request=r.id
      WHERE d.decision='pending' AND NOT r.cancelled AND (d.created IS NOT NULL OR r.sent IS NULL)
      ORDER BY created DESC,d.id LIMIT 26 OFFSET $1`,offset)
    return rows.map(row=>({...row,screeningNote:adminScreening(row.spec)}))
  }
  async function decide(id,decision,routine=false){
    check(typeof id==='string'&&/^[a-f0-9-]{36}$/.test(id)&&['approved','declined'].includes(decision))
    const owner=await one(sql,'SELECT buyer FROM lab.requests r JOIN lab.delivery_reviews d ON d.request=r.id WHERE d.id=$1',id)
    check(owner)
    const plan=decision==='approved'?await account({id:owner.buyer}):null
    return sql.begin(async t=>{
      await lock(t,owner.buyer)
      const r=await one(t,`SELECT r.*,d.decision,d.created IS NULL AS legacy,r.reservation=${month} AS reserved FROM lab.requests r JOIN lab.delivery_reviews d ON d.request=r.id
        WHERE d.id=$1 AND NOT r.cancelled FOR UPDATE OF r`,id)
      check(r)
      if(r.decision===decision)return {ok:true}
      check(r.decision==='pending'&&(!r.legacy||!r.sent))
      if(decision==='declined'){
        await query(t,"UPDATE lab.targets SET state='Not sent' WHERE coalesce(batch,request)=$1 AND verified IS NOT NULL",id)
      }else{
        check(services.ready()&&services.verified()&&r.spec.version===3)
        check(r.spec.due>=new Date().toISOString().slice(0,10))
        if(!plan.paid&&!r.sent&&!r.reserved){
          const {n}=await one(t,'SELECT count(*)::int AS n FROM lab.requests WHERE buyer=$1 AND reservation='+month,r.buyer)
          check(n<10&&plan.used<10)
        }
        const item=await one(t,'SELECT meta FROM lab.products WHERE product_id=$1 AND revision=(SELECT revision FROM lab.catalogue_v1 ORDER BY loaded_at DESC LIMIT 1)',r.spec.pid)
        check(item?.meta.product_id===r.spec.pid)
        check(routine===true)
        check(r.spec.region===JSON.parse(file('countries.json'))[r.spec.country])
        const allowed=await routes(t,r.spec.pid,r.spec.country)
        const denied=await denials(t,r.spec.pid,r.spec.country)
        const recipients=await query(t,'SELECT * FROM lab.targets WHERE coalesce(batch,request)=$1 AND verified IS NOT NULL',id)
        check(recipients.length>0)
        let queued=0
        for(const target of recipients){
          check(!target.stopped&&!target.receipt&&target.state==='Sent to TrialAgents')
          const current=target.manual?manualRoute(target):allowed.get(target.vendor_id)?.address===target.address
          if(!current||denied.has(target.vendor_id)){
            await query(t,"UPDATE lab.targets SET state='Not sent · Delivery checks changed' WHERE id=$1",target.id)
            continue
          }
          queued++
          await enqueue(t,r,target.id,'vendor',vendorMail(r.spec,target),'send-'+target.id)
        }
        await query(t,"UPDATE lab.targets SET verified=now(),state='Queued' WHERE coalesce(batch,request)=$1 AND verified IS NOT NULL AND state='Sent to TrialAgents'",id)
        if(queued&&!r.sent)await query(t,'UPDATE lab.requests SET reservation='+month+' WHERE id=$1',r.id)
      }
      await query(t,r.legacy?'UPDATE lab.dispatch_reviews SET decision=$2,decided_at=now() WHERE request=$1':
        'UPDATE lab.dispatch_batches SET decision=$2,decided_at=now() WHERE id=$1',id,decision)
      return {ok:true}
    })
  }
  async function answer(t,dest,details,pdf,id){
    const r=await one(t,'SELECT * FROM lab.requests WHERE id=$1',dest.request)
    const inserted=await one(t,'INSERT INTO lab.responses(id,target,details,pdf) VALUES($1,$2,$3::text::jsonb,$4) ON CONFLICT DO NOTHING RETURNING id',id,dest.id,js(details),pdf||null)
    if(!inserted)return
    const state=details.shipping===false?'Cannot ship':({yes:'Quoted',alt:'Alternative',no:'Declined',email:'Email received',message:'Message received'})[details.choice]
    await query(t,'UPDATE lab.targets SET state=$2 WHERE id=$1',dest.id,state)
    await enqueue(t,r,dest.id,'buyer',notify(r.email,r.spec.code+' · '+state,
      dest.company+' responded to your request for '+r.spec.title+'.\n\nOpen your Quotes dashboard to read the response and see documents.\n'+home+'#quotes'))
  }
  async function vendor(d){
    const x=await one(sql,"SELECT t.*,r.spec FROM lab.targets t JOIN lab.requests r ON r.id=t.request WHERE access_key=$1 AND t.verified>now()-interval '30 days' AND t.receipt IS NOT NULL",d.token)
    check(x)
    if(d.action==='stop'){
      await query(sql,'UPDATE lab.targets SET stopped=true WHERE id=$1',x.id)
      return {ok:true}
    }
    if(d.action==='load'){
      const last=await one(sql,"SELECT details FROM lab.responses WHERE target=$1 AND details->>'choice' IN ('yes','alt','no') ORDER BY created DESC LIMIT 1",x.id)
      const messages=await query(sql,`SELECT message,created FROM lab.outbox WHERE target=$1 AND kind='followup'
        AND state IN ('sent','delivered') ORDER BY created`,x.id)
      return {messages,spec:publicSpec(x.spec),email:x.address,company:x.company,last:last?.details,stopped:x.stopped}
    }
    check(['respond','message'].includes(d.action)&&/^[a-f0-9-]{36}$/.test(d.id))
    const details=d.action==='message'?{choice:'message',text:messageText(d.message)}:validateAnswer(d,x.spec)
    if(d.action==='message')check(!x.stopped&&await one(sql,"SELECT 1 FROM lab.outbox WHERE target=$1 AND kind='followup' AND receipt IS NOT NULL",x.id))
    return sql.begin(async t=>{
      await lock(t,x.id)
      const {n}=await one(t,'SELECT count(*)::int AS n FROM lab.responses WHERE target=$1',x.id)
      check(n<20)
      await answer(t,x,details,d.action==='message'||d.choice==='no'?null:d.pdf,x.id+'-'+d.id)
      return {ok:true}
    })
  }
  async function followup(user,d){
    check(d.confirm===true&&services.ready()&&services.verified()&&typeof d.id==='string'&&/^[a-f0-9-]{36}$/.test(d.id))
    const message=messageText(d.message)
    const key='follow-'+d.id
    return sql.begin(async t=>{
      await lock(t,user.id)
      const target=await one(t,`SELECT t.*,r.spec FROM lab.targets t JOIN lab.requests r ON r.id=t.request
        WHERE r.buyer=$1 AND r.id=$2 AND t.id=$3 AND ${followable} FOR UPDATE OF t`,user.id,d.requestId,d.target)
      check(target)
      const previous=await one(t,'SELECT target,message,state FROM lab.outbox WHERE id=$1',key)
      if(previous){
        check(previous.target===target.id&&previous.message===message)
        return {state:previous.state,text:buyerView(message)}
      }
      const recent=await one(t,`SELECT count(*)::int AS n FROM lab.outbox WHERE kind='followup' AND target=$1
        AND created>now()-interval '24 hours'`,target.id)
      if(recent.n>=5)return {limit:true}
      const route=replyRoute(target),url=home+'/vendor#'+target.access_key
      const payload={from,...route,to:[target.address],subject:'Re: RFQ – '+target.spec.title+' · '+target.spec.code,
        text:[target.spec.buyer+' sent a follow-up about '+target.spec.code+':',message,
          route.reply_to?'Reply to this email or use the private link below.':'Please reply through this private link:',
          url,'Stop emails about this request: '+url+'!stop'].join('\n\n')}
      await query(t,`INSERT INTO lab.outbox(id,request,target,kind,payload,message,created)
        VALUES($1,$2,$3,'followup',$4::text::jsonb,$5,now())`,key,target.request,target.id,js(payload),message)
      return {state:'queued',text:buyerView(message)}
    })
  }
  async function dashboard(user,d){
    if(d.action==='cancel')return sql.begin(async t=>{
      await lock(t,user.id)
      const row=await one(t,'UPDATE lab.requests SET cancelled=true WHERE buyer=$1 AND id=$2 AND review IS DISTINCT FROM \'example\' RETURNING id',user.id,d.id)
      check(row)
      await query(t,"UPDATE lab.outbox SET state='cancelled' WHERE request=$1 AND state='queued' AND attempts=0 AND kind IN ('form','vendor','followup')",d.id)
      await query(t,"UPDATE lab.targets SET state='Cancelled' WHERE request=$1 AND state IN ('Contact needed','Awaiting checks','Sent to TrialAgents','Queued') AND NOT EXISTS(SELECT 1 FROM lab.outbox WHERE target=lab.targets.id AND attempts>0)",d.id)
      await releaseSlot(t,row.id)
      return {ok:true}
    })
    if(d.action==='document'){
      const doc=await one(sql,'SELECT pdf FROM lab.responses a JOIN lab.targets t ON a.target=t.id JOIN lab.requests r ON r.id=t.request WHERE a.id=$1 AND r.buyer=$2 AND pdf IS NOT NULL',d.id,user.id)
      check(doc)
      return doc
    }
    const rows=await query(sql,`SELECT r.id,${markerSQL} AS revision,r.spec-'listings' AS spec,r.review='example' AS example,r.created,r.sent,r.cancelled,
      (SELECT bool_and(d.decision='declined') FROM lab.delivery_reviews d WHERE d.request=r.id) AS declined,
      (SELECT jsonb_agg(jsonb_build_object('id',t.id,'company',t.company,'domain',t.domain,'state',t.state,'channel',t.channel,'receipt',t.receipt IS NOT NULL,
      'canFollow',(${followable}),
      'outgoing',CASE WHEN $5::boolean THEN NULL ELSE (SELECT jsonb_agg(jsonb_build_object(
        'kind',o.kind,'at',coalesce(o.started,o.created,r.created),'state',o.state,'subject',o.payload->>'subject',
        'text',coalesce(o.message,o.payload->>'text')) ORDER BY coalesce(o.started,o.created,r.created) DESC)
        FROM lab.outbox o WHERE o.target=t.id AND o.kind IN ('vendor','followup')) END,
      'replied',EXISTS(SELECT 1 FROM lab.responses a WHERE a.target=t.id),
      'answers',CASE WHEN $5::boolean THEN NULL ELSE (SELECT jsonb_agg(jsonb_build_object('id',a.id,'at',a.created,'response',a.details) ORDER BY a.created DESC,a.id DESC) FROM lab.responses a WHERE a.target=t.id) END) ORDER BY t.company,t.id)
      FROM lab.targets t WHERE t.request=r.id) AS vendors FROM lab.requests r WHERE buyer=$1 AND ($4::text IS NULL OR r.id=$4) AND ${visibleQuote} ORDER BY (r.id=$3) DESC,greatest(created,(SELECT max(b.created) FROM lab.dispatch_batches b WHERE b.request=r.id)) DESC LIMIT 30 OFFSET $2`,user.id,Number.isSafeInteger(d.offset)&&d.offset>=0?d.offset:0,typeof d.focusId==='string'?d.focusId:null,typeof d.requestId==='string'?d.requestId:null,d.summary===true)
    return {rows:buyerView(rows),used:(await account(user)).used,mailReady:services.ready()&&services.verified()}
  }
  return {review,approve,vendor,followup,dashboard,pending,decide,process:()=>processOne(sql,services),incoming:(req,raw)=>incoming(sql,answer,req,raw)}
}

async function releaseSlot(t,id){
  await query(t,`UPDATE lab.requests SET reservation=NULL WHERE id=$1 AND sent IS NULL AND NOT EXISTS
    (SELECT 1 FROM lab.outbox WHERE request=$1 AND kind IN ('form','vendor') AND state IN ('queued','sending','uncertain'))`,id)
}
async function processOne(sql,services){
  if(!services.ready())return false
  const job=await one(sql,`UPDATE lab.outbox SET state='sending',attempts=attempts+1,started=coalesce(started,now()),run_at=now()+interval '2 minutes'
    WHERE id=(SELECT id FROM lab.outbox WHERE state IN ('queued','sending') AND run_at<=now()
      AND (kind IN ('admin','buyer','followup') OR (kind='vendor' AND EXISTS(
        SELECT 1 FROM lab.delivery_reviews d JOIN lab.requests r ON r.id=d.request
        JOIN lab.targets v ON v.request=r.id AND coalesce(v.batch,v.request)=d.id
        WHERE v.id=lab.outbox.target AND d.request=lab.outbox.request AND d.decision='approved' AND NOT r.cancelled)))
      ORDER BY run_at LIMIT 1 FOR UPDATE SKIP LOCKED)
    RETURNING *,started<now()-interval '22 hours' AS stale`)
  if(!job)return false
  const form=job.kind==='form',outbound=form||job.kind==='vendor'
  let receipt,state='uncertain'
  try{
    if(job.kind==='followup'&&(!services.verified()||!await one(sql,`SELECT 1 FROM lab.targets t JOIN lab.requests r ON r.id=t.request
      WHERE t.id=$1 AND t.request=$2 AND t.address=$3 AND ${followable}`,job.target,job.request,job.payload.to[0])))state='cancelled'
    else if(!job.stale){
      const res=await services.submit(job,form)
      if(res.ok){
        const body=await res.json()
        if(typeof body.id==='string'&&body.id){receipt=body.id;state='sent'}
      }else if([400,401,403,404,422].includes(res.status))state='failed'
      else if(res.status===429)state=job.attempts<6?'queued':'failed'
      else if(job.attempts<6)state='queued'
    }
  }catch{if(job.attempts<6)state='queued'}
  await sql.begin(async t=>{
    const row=await one(t,`UPDATE lab.outbox SET state=$2,receipt=$3,run_at=now()+interval '10 seconds'*power(2,attempts)
      WHERE id=$1 AND state='sending' AND attempts=$4 RETURNING id`,job.id,state,receipt||null,job.attempts)
    if(!row||state==='queued')return
    if(!outbound){
      if(state!=='sent'&&state!=='cancelled')console.error('Lab notification needs review',job.id,job.kind)
      return
    }
    const link=await one(t,'SELECT buyer FROM lab.requests WHERE id=$1',job.request)
    await lock(t,link.buyer)
    await query(t,'UPDATE lab.targets SET state=$2,receipt=$3 WHERE id=$1',job.target,receipt?'Sent':state==='failed'?'Failed':'Check delivery',receipt||null)
    if(receipt){
      const first=await one(t,'UPDATE lab.requests SET sent=now(),reservation='+month+' WHERE id=$1 AND sent IS NULL RETURNING buyer',job.request)
      if(first)await query(t,'INSERT INTO lab.sent_usage VALUES($1,$2,'+month+') ON CONFLICT DO NOTHING',first.buyer,job.request)
    }else await releaseSlot(t,job.request)
  })
  return true
}
export function serviceClient(admin,endpoint){
  return {admin,verified:senderVerified,ready:()=>!!(process.env.RESEND_API_KEY&&process.env.AUTH_FROM_EMAIL&&process.env.LAB_RFQ_ENABLED!=='false'),
    submit:(job,form)=>{
      if(form)check(partner(job.payload.domain))
      return fetch(form?process.env.LAB_FORM_URL:endpoint,{method:'POST',redirect:'error',signal:AbortSignal.timeout(10000),
        headers:{'Idempotency-Key':'lab/'+job.id,'Content-Type':'application/json',
          Authorization:'Bearer '+(form?process.env.LAB_FORM_SECRET:process.env.RESEND_API_KEY)},body:js(job.payload)})
    }}
}

// Authenticate the original bytes before parsing, then deduplicate by provider message ID.
async function incoming(sql,answer,req,raw){
  const key=webhookSecret()
  const id=req.headers.get('svix-id'),time=req.headers.get('svix-timestamp')
  check(key&&id&&time&&Math.abs(Date.now()/1000-Number(time))<300)
  const expected=createHmac('sha256',Buffer.from(key.replace(/^whsec_/,''),'base64')).update(id+'.'+time+'.'+raw).digest()
  check((req.headers.get('svix-signature')||'').split(' ').some(item=>{
    if(!item.startsWith('v1,'))return false
    const sig=Buffer.from(item.slice(3),'base64')
    return sig.length===expected.length&&timingSafeEqual(sig,expected)
  }))
  const {type,data}=JSON.parse(raw)
  if(!/^[a-f0-9-]{36}$/i.test(data?.email_id))return
  if(type==='email.received'){
    const domain=replyDomain()
    const address=data.to?.find(x=>x.startsWith('rfq+')&&x.endsWith('@'+domain))
    if(!domain||!address)return
    const dest=await one(sql,'SELECT * FROM lab.targets WHERE id=$1 AND receipt IS NOT NULL',address.slice(4).split('@')[0])
    if(!dest||await one(sql,'SELECT 1 FROM lab.responses WHERE id=$1','mail-'+data.email_id))return
    const res=await fetch('https://api.resend.com/emails/receiving/'+data.email_id,{headers:{Authorization:'Bearer '+process.env.RESEND_API_KEY},signal:AbortSignal.timeout(9000)})
    if(!res.ok)throw Error('Inbound email unavailable')
    const mail=await res.json()
    const exact=String(mail.from).toLowerCase().replace(/^.*<([^<>]+)>$/,'$1')===dest.address
    let pdf=null
    if(exact&&mail.attachments?.some(a=>a.content_type==='application/pdf')){
      const list=await fetch('https://api.resend.com/emails/receiving/'+data.email_id+'/attachments',{headers:{Authorization:'Bearer '+process.env.RESEND_API_KEY},signal:AbortSignal.timeout(6000)})
      if(!list.ok)throw Error('Attachments unavailable')
      const a=(await list.json()).data.find(x=>x.content_type==='application/pdf'&&x.size<=3145728)
      if(a&&new URL(a.download_url).origin==='https://cdn.resend.app'){
        const doc=await fetch(a.download_url,{redirect:'error',signal:AbortSignal.timeout(8000)})
        if(!doc.ok)throw Error('Attachment unavailable')
        const bytes=Buffer.from(await doc.arrayBuffer())
        if(bytes.length<=3145728&&bytes.subarray(0,5).toString()==='%PDF-'&&bytes.subarray(-1024).includes('%%EOF'))pdf=bytes.toString('base64')
      }
    }
    const details={choice:'email',attached:!!pdf,messageId:data.email_id,from:mail.from,subject:mail.subject,text:String(mail.text||'').slice(0,60000),needsReview:!exact,attachments:mail.attachments?.map(a=>a.filename)}
    await sql.begin(t=>answer(t,dest,details,pdf,'mail-'+data.email_id))
    return
  }
  const state=({'email.delivered':'Delivered','email.bounced':'Bounced','email.failed':'Failed','email.complained':'Complaint'})[type]
  if(!state)return
  await sql.begin(async t=>{
    const follow=await one(t,"SELECT id,target FROM lab.outbox WHERE kind='followup' AND receipt=$1",data.email_id)
    if(follow){
      await query(t,"UPDATE lab.outbox SET state=$2 WHERE id=$1 AND state IN ('sent','delivered')",follow.id,state.toLowerCase())
      if(state!=='Delivered')await query(t,'UPDATE lab.targets SET stopped=true WHERE id=$1',follow.target)
      return
    }
    const existing=await one(t,'SELECT id FROM lab.targets WHERE receipt=$1',data.email_id)
    if(!existing)return
    await query(t,'INSERT INTO lab.mail_events(id,receipt,event) VALUES($1,$2,$3) ON CONFLICT DO NOTHING',id,data.email_id,type)
    await query(t,"UPDATE lab.targets SET state=$2 WHERE receipt=$1 AND state IN ('Sent','Delivered')",data.email_id,state)
  })
}


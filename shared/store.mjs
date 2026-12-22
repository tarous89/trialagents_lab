import {setupQuoteEvents,quoteStream} from './quote-events.mjs'
import {projects,setupProjects} from './projects.mjs'
import {setupResearch,research} from './research.mjs'
import {setupPlugins} from './plugin-store.mjs'
import {setupOutreach,outreach} from './outreach.mjs'
import {accounts,setupAccounts} from './accounts.mjs'
import postgres from 'postgres'
import {readFileSync} from 'node:fs'
import {gunzipSync} from 'node:zlib'
import {createHash} from 'node:crypto'

const digest = data => createHash('sha256').update(data).digest('hex')
export const root = () => process.cwd() + '/lab-runtime'
let pending, client, retryAfter = 0

// One lazy Lab connection. No startup hook, shared pool, session role change or public search path.
export async function connect(){
  if(!process.env.DATABASE_URL || Date.now()<retryAfter) throw Error('Lab unavailable')
  if(!pending){
    client ??= postgres(process.env.DATABASE_URL, {
      max:1, connect_timeout:5, idle_timeout:15, prepare:false, onnotice:()=>{},
      connection:{application_name:'trialagents_lab',search_path:'pg_catalog',statement_timeout:5000,lock_timeout:1000}
    })
    pending=install(client,readFileSync(root()+'/catalogue.json.gz')).catch(e=>{
      console.error('Lab initialization failed', e.code || 'config')
      retryAfter=Date.now()+30000
      pending=null
      throw e
    })
    // Aggregate diagnostics only. Never log requests, recipients or credentials.
    pending.then(async()=>{
      const [row]=await client.unsafe(`SELECT
        (SELECT count(*)::int FROM lab.observations WHERE kind='contact' AND data->>'email' IS NOT NULL) AS added_emails,
        (SELECT count(*)::int FROM lab.observations WHERE data->>'ships_to_country' IS NOT NULL) AS shipping_updates,
        (SELECT count(*)::int FROM lab.outbox WHERE kind IN ('form','vendor') AND state IN ('sending','queued')
          AND NOT EXISTS(SELECT 1 FROM lab.delivery_reviews d JOIN lab.targets v ON v.request=d.request AND coalesce(v.batch,v.request)=d.id WHERE v.id=lab.outbox.target AND d.request=lab.outbox.request AND d.decision='approved')) AS held_legacy`)
      console.info('LabDispatchGate '+JSON.stringify({...row,assistantConfigured:process.env.LAB_MCP_TOKEN?.length>=40,adminConfigured:!!process.env.MCP_ADMIN_CONTROL_TOKEN?.trim(),
        sendingConfigured:!!(process.env.AUTH_FROM_EMAIL&&process.env.RESEND_API_KEY&&process.env.LAB_RFQ_ENABLED!=='false')}))
    }).catch(()=>{})

  }
  return pending
}

export async function install(sql, archive){
  const revision=digest(archive)
  await sql.begin(async t=>{
    await t.unsafe("SET LOCAL search_path = pg_catalog")
    await t.unsafe("SET LOCAL lock_timeout = '1s'")
    await t.unsafe("SET LOCAL statement_timeout = '5s'")
    await t.unsafe("SELECT pg_advisory_xact_lock(48127632615510)")
    const [existing]=await t.unsafe("SELECT to_regnamespace('lab') IS NOT NULL AS present")
    if(!existing.present){
      await t.unsafe('CREATE SCHEMA lab')
      await t.unsafe('REVOKE ALL ON SCHEMA lab FROM PUBLIC')
      await t.unsafe('CREATE TABLE lab.catalogue_v1(revision text PRIMARY KEY, loaded_at timestamptz NOT NULL DEFAULT now())')
      await t.unsafe('CREATE TABLE lab.products(revision text REFERENCES lab.catalogue_v1, product_id text, meta jsonb NOT NULL, PRIMARY KEY(revision,product_id))')
      await t.unsafe(`CREATE TABLE lab.listings(revision text, product_id text, vendor_id text, rank integer NOT NULL,
        details jsonb NOT NULL, PRIMARY KEY(revision,product_id,vendor_id),
        FOREIGN KEY(revision,product_id) REFERENCES lab.products)`)
      await t.unsafe(`CREATE TABLE lab.observations(revision text, product_id text, vendor_id text, country text NOT NULL,
        kind text NOT NULL CHECK(kind IN ('price','contact')), data jsonb NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
        FOREIGN KEY(revision,product_id,vendor_id) REFERENCES lab.listings,
        PRIMARY KEY(product_id,vendor_id,country,kind,data))`)
      await t.unsafe('REVOKE ALL ON ALL TABLES IN SCHEMA lab FROM PUBLIC')
    }
    await t.unsafe("CREATE TABLE IF NOT EXISTS lab.visits(buyer text PRIMARY KEY,opened timestamptz NOT NULL DEFAULT now())")
    await setupProjects(t)
    await setupResearch(t)
    await setupAccounts(t)
    await setupOutreach(t)
    await setupQuoteEvents(t)
    await setupPlugins(t)
    // Fail closed on any pre-existing, unrelated schema. New release rows never replace an active snapshot.
    if((await t.unsafe('SELECT 1 FROM lab.catalogue_v1 WHERE revision=$1',[revision])).length)return
    const products=JSON.parse(gunzipSync(archive).toString())
    const listings=products.flatMap(p=>p.vendors.map((details,rank)=>({product_id:p.product_id,rank,details})))
    if(products.length!==46||listings.length!==2506||new Set(listings.map(x=>x.details.vendor_id)).size!==1021)throw Error('catalogue')
    await t.unsafe('INSERT INTO lab.catalogue_v1(revision) VALUES ($1)',[revision])
    await t.unsafe(`INSERT INTO lab.products SELECT $1, p->>'product_id', p
      FROM jsonb_array_elements($2::text::jsonb) p`,[revision,JSON.stringify(products.map(({vendors,...p})=>p))])
    await t.unsafe(`INSERT INTO lab.listings SELECT $1, p->>'product_id',p->'details'->>'vendor_id',
      (p->>'rank')::int,p->'details' FROM jsonb_array_elements($2::text::jsonb) p`,[revision,JSON.stringify(listings)])
  })
  const products=await sql.unsafe(`SELECT meta, count(*)::int AS listings FROM lab.products JOIN lab.listings
    USING(revision,product_id) WHERE revision=$1 GROUP BY meta ORDER BY meta->>'label'`,[revision])
  const menu=products.map(({meta:{form,aliases,...p},listings})=>({...p,listings}))
  const counts=await sql.unsafe(`SELECT meta->>'category_id' AS category_id,count(DISTINCT vendor_id)::int AS total
    FROM lab.products JOIN lab.listings USING(revision,product_id) WHERE revision=$1 GROUP BY 1`,[revision])
  const groups=Object.fromEntries(counts.map(x=>[x.category_id,x.total]))
  const items=new Map(products.map(({meta})=>[meta.product_id,meta]))
  async function catalogues(pid){
    const rows=await sql.unsafe(`SELECT details->>'display_name' AS name, details->>'domain' AS domain,
      details->>'catalogue_url' AS url FROM lab.listings WHERE revision=$1 AND product_id=$2 ORDER BY rank`,[revision,pid])
    return rows.map(({name,domain,url})=>{
      try{
        const u=new URL(url)
        if(u.protocol==='https:'&&!u.username&&!u.password)return {name,domain,url:u.href}
      }catch{}
      return {name,domain}
    })
  }
  async function list({product_id, country='', vendor_id='',limit=10,offset=0}){
    if(!items.has(product_id)||typeof vendor_id!=='string'||!Number.isInteger(limit)||limit<1||limit>100||
        !Number.isInteger(offset)||offset<0||offset>10000||country&&!/^[A-Z]{2}$/.test(country))throw new RangeError()
    const rows=await sql.unsafe(`SELECT details, (SELECT jsonb_agg(entry) FROM (
      SELECT data || jsonb_build_object('kind',kind,'country',country,'recorded_at',recorded_at) AS entry
      FROM lab.observations o WHERE o.product_id=l.product_id AND o.vendor_id=l.vendor_id AND o.country=$4
      ORDER BY recorded_at DESC LIMIT 20) saved) AS evidence
      FROM lab.listings l WHERE revision=$1 AND product_id=$2 AND ($3='' OR vendor_id=$3)
      ORDER BY rank LIMIT $5 OFFSET $6`,[revision,product_id,vendor_id,country,limit+1,offset])
    return {product_id,candidates:rows.slice(0,limit).map(r=>({...r.details,evidence:r.evidence||[]})),
      eligible_for_dispatch:false,next_offset:rows.length>limit?offset+limit:null}
  }
  async function record({product_id,vendor_id,country,kind},data,tx=sql){
    const [r]=await tx.unsafe(`INSERT INTO lab.observations(revision,product_id,vendor_id,country,kind,data)
      VALUES($1,$2,$3,$4,$5,$6::text::jsonb) ON CONFLICT DO NOTHING RETURNING recorded_at`,
      [revision,product_id,vendor_id,country,kind,JSON.stringify(data)])
    return {saved:!!r,duplicate:!r,recorded_at:r?.recorded_at,eligible_for_dispatch:false}
  }
  const directory=()=>sql.unsafe(`SELECT DISTINCT ON (vendor_id) vendor_id,details->>'display_name' AS name,
      details->>'domain' AS domain FROM lab.listings WHERE revision=$1 ORDER BY vendor_id,rank`,[revision])
  const plans=accounts(sql)
  const visit=id=>sql.unsafe("INSERT INTO lab.visits(buyer) VALUES($1) ON CONFLICT(buyer) DO UPDATE SET opened=now() WHERE lab.visits.opened<now()-interval '10 minutes'",[id])
  // Typed operations on one transaction. The single connection must never be re-entered from inside it.
  const on=t=>{
    const inner={unsafe:(s,args)=>t.unsafe(s,args),begin:fn=>fn(inner)}
    return {projects:projects(inner,items),research:research(inner,revision,items,list,record)}
  }
  return {sql,on,quoteStream:(user,id,signal)=>quoteStream(sql,user,id,signal),projects:projects(sql,items),research:research(sql,revision,items,list,record),menu,groups,items,list,catalogues,record,directory,visit,...plans,workflow:services=>outreach(sql,plans.account,services)}
}

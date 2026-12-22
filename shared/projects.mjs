import {createHash,randomUUID} from 'node:crypto'
import {readFileSync} from 'node:fs'

// The reserved review key cannot be a live draft UUID. No outbound batch,
// verification, receipt, access key, notification or usage reservation.
async function seed(t,buyer,s,previous){
  const q=JSON.parse(readFileSync(process.cwd()+'/lab-runtime/example.json','utf8'))
  const project=s.reqs.find(r=>r.id==='example')
  const id=previous?project.approved:randomUUID(),pid=q.product_id
  const values={subtype:'primary',target:q.specification.Target,reactivity:'Human',applications:'Western blot',
    host:'Mouse',clonality:'monoclonal',clone_id:'Any suitable clone',conjugate:'Unconjugated',
    formulation:'Liquid',quantity:'2',unit:'vial',pack_size:'100',pack_unit:'ug',country:'DE',
    alternatives:'quote_separately',requirements:q.pack+', '+q.specification['Other requirements'],
    comment:q.comment,arrival_date:'2026-12-18'}
  const spec={code:q.code,title:'Example quote',pid,country:'DE',buyer:'Anonymous',region:q.destination,
    rows:[['Product',q.title],...Object.entries(q.specification),['Quantity',q.quantity],['Pack',q.pack],
      ['Destination',q.destination],['Delivery by',q.deliveryBy],['Reply by',q.replyBy],['Comment',q.comment]],
    listings:q.vendors.map(v=>({id:'example-'+v.sku,name:v.name,email:v.contact,sku:v.sku,
      variant:q.title,pack:q.pack,amount:v.listed,currency:q.currency,checked_at:'2026-12-01',tax:'excluded',match:'exact',source:v.source}))}
  const selected=q.vendors.filter(v=>v.selected).map(v=>'example-'+v.sku)
  if(previous){
    // Upgrade only this buyer's reserved synthetic request. Keep West's thread
    // and ID, custom vendors, explicit edits and the archive state intact.
    const changed=await t.unsafe(`UPDATE lab.requests SET spec=jsonb_set(spec,'{listings}',$3::text::jsonb)
      WHERE id=$1 AND buyer=$2 AND review='example' AND spec->>'code'='LAB-101' RETURNING id`,
      [id,buyer,JSON.stringify(spec.listings)])
    if(!changed.length)throw new RangeError()
    const old=await t.unsafe(`SELECT id FROM lab.targets WHERE request=$1 AND vendor_id IN ('example-N-101','example-S-204')`,[id])
    for(const target of old){
      await t.unsafe('DELETE FROM lab.responses WHERE target=$1',[target.id])
      await t.unsafe('DELETE FROM lab.targets WHERE id=$1',[target.id])
    }
    const shortlist=s.shortlists?.find(x=>x.request===id)
    if(shortlist)shortlist.targets=shortlist.targets.filter(x=>!old.some(t=>t.id===x))
    if(previous.every(v=>project.selected.includes(v.id))){
      project.selected=[...project.selected.filter(x=>!previous.some(v=>v.id===x)),...selected]
    }
  }else await t.unsafe(`INSERT INTO lab.requests(id,buyer,review,spec,created)
    VALUES($1,$2,'example',$3::text::jsonb,$4)`,[id,buyer,JSON.stringify(spec),q.submitted])
  for(const v of q.vendors){
    if(!v.reply||previous?.some(item=>item.id==='example-'+v.sku))continue
    const target=randomUUID()
    await t.unsafe(`INSERT INTO lab.targets(id,request,company,domain,address,channel,state,vendor_id)
      VALUES($1,$2,$3,$4,$5,'Email','Replied',$6)`,[target,id,v.name,v.contact.split('@')[1],v.contact,'example-'+v.sku])
    const details={choice:'yes',shipping:true,destination:q.destination,f:{company:v.name,name:'Sales team',
      email:v.contact,price:String(v.items),delivery:String(v.delivery),lead:String(v.workingDays),
      valid:new Date(v.valid+' 00:00 UTC').toISOString().slice(0,10),ref:v.reference,notes:v.reply}}
    await t.unsafe(`INSERT INTO lab.responses(id,target,created,details) VALUES($1,$2,$3,$4::text::jsonb)`,
      [randomUUID(),target,v.received,JSON.stringify(details)])
  }
  if(previous)return spec.listings
  s.values.example=values
  s.reqs.push({id:'example',title:spec.title,view:1,pid,anon:true,finalized:true,finalizedOn:q.submitted,
    approved:id,extraOpen:true,selected,edits:[]})
  return spec.listings
}

// Only reachable from authenticated buyer routes. A draft grants no authority to send.
export async function setupProjects(t){
  await t.unsafe(`CREATE TABLE IF NOT EXISTS lab.buyer_workspace(
    buyer text PRIMARY KEY, version text NOT NULL, snapshot jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now())`)
  await t.unsafe('REVOKE ALL ON lab.buyer_workspace FROM PUBLIC')
}

export function projects(sql,items){
  const keyFor=user=>createHash('sha256').update('lab-workspace:'+user.id).digest('hex')
  const validId=id=>typeof id==='string'&&/^(example|first|n[1-9][0-9]*)$/.test(id)
  const uuid=id=>typeof id==='string'&&/^[a-f0-9-]{36}$/.test(id)
  async function load(user){
    const key=keyFor(user)
    const read=async t=>(await t.unsafe(`SELECT version,snapshot,
      (SELECT spec->'listings' FROM lab.requests WHERE buyer=$1 AND review='example') AS listings
      FROM lab.buyer_workspace WHERE buyer=$1`,[user.id]))[0]
    const legacy=row=>row?.listings?.length===3&&['N-101','S-204','W-308'].every((sku,i)=>row.listings[i].sku===sku)
    const current=await read(sql)
    if(current?.listings&&!legacy(current))return {key,...current}
    return sql.begin(async t=>{
      const blank={n:0,sel:'first',values:{first:{}},reqs:[{id:'first',title:'New quote',view:1,anon:true,selected:[],edits:[]}]}
      await t.unsafe('INSERT INTO lab.buyer_workspace(buyer,version,snapshot) VALUES($1,$2,$3::text::jsonb) ON CONFLICT DO NOTHING',
        [user.id,randomUUID(),JSON.stringify(blank)])
      await t.unsafe('SELECT buyer FROM lab.buyer_workspace WHERE buyer=$1 FOR UPDATE',[user.id])
      const row=await read(t)
      if(legacy(row)){
        row.listings=await seed(t,user.id,row.snapshot,row.listings)
        row.version=randomUUID()
        await t.unsafe('UPDATE lab.buyer_workspace SET snapshot=$2::text::jsonb,version=$3 WHERE buyer=$1',
          [user.id,JSON.stringify(row.snapshot),row.version])
      }else if(!row.listings){
        row.listings=await seed(t,user.id,row.snapshot)
        await t.unsafe('UPDATE lab.buyer_workspace SET snapshot=$2::text::jsonb WHERE buyer=$1',
          [user.id,JSON.stringify(row.snapshot)])
      }
      return {key,...row}
    })
  }
  async function save(user,{key,base,version,snapshot:s}){
    if(key!==keyFor(user)||!uuid(version)||base!==''&&!uuid(base)||!Array.isArray(s?.reqs)||
      !Number.isSafeInteger(s.n)||s.n<0||!s.reqs.some(r=>r.id===s.sel&&!r.archived)||
      new Set(s.reqs.map(r=>r.id)).size!==s.reqs.length)throw new RangeError()
    for(const r of s.reqs){
      if(r.archived!=null&&typeof r.archived!=='boolean'||!validId(r.id)||typeof r.title!=='string'||![1,2,3].includes(r.view)||
        (r.pid&&!items.has(r.pid))||!s.values?.[r.id]||!Array.isArray(r.selected)||
        !Array.isArray(r.edits)||r.reviewData&&(!uuid(r.reviewData.requestId)||r.reviewData.pid!==r.pid))
        throw new RangeError()
    }
    if(s.archivedHistory!=null&&(!Array.isArray(s.archivedHistory)||
      s.archivedHistory.some(x=>!uuid(x?.id)||typeof x.title!=='string')))throw new RangeError()
    if(s.shortlists!=null&&(!Array.isArray(s.shortlists)||s.shortlists.some(x=>
      !uuid(x?.request)||!Array.isArray(x.targets)||x.targets.length>4||!x.targets.every(uuid))))throw new RangeError()
    const sample=s.reqs.find(r=>r.id==='example')
    if(sample){
      const [row]=await sql.unsafe(`SELECT
        (SELECT project FROM jsonb_array_elements(snapshot->'reqs') project WHERE project->>'id'='example') AS project,
        snapshot->'values'->'example' AS fields FROM lab.buyer_workspace WHERE buyer=$1`,[user.id])
      const original=row?.project
      if(!original)throw new RangeError()
      s.reqs[s.reqs.indexOf(sample)]={...original,view:sample.view,archived:!!sample.archived,
        extraOpen:sample.extraOpen,selected:sample.selected,edits:sample.edits}
      s.values.example=row.fields
    }
    const data=JSON.stringify(s)
    if(Buffer.byteLength(data)>335000)throw new RangeError()
    // Compare and swap prevents a stale page from silently replacing a newer workspace.
    const rows=await sql.unsafe(`INSERT INTO lab.buyer_workspace(buyer,version,snapshot)
      VALUES($1,$2,$3::text::jsonb) ON CONFLICT(buyer) DO UPDATE
      SET version=excluded.version,snapshot=excluded.snapshot,updated_at=now()
      WHERE (NOT (lab.buyer_workspace.snapshot->'reqs' @> '[{"id":"example"}]') OR
        excluded.snapshot->'reqs' @> '[{"id":"example"}]') AND ((lab.buyer_workspace.version=$4 AND $4<>excluded.version)
        OR (lab.buyer_workspace.version=excluded.version AND lab.buyer_workspace.snapshot=excluded.snapshot))
      RETURNING version`,[user.id,version,data,base])
    return rows[0]||{conflict:true}
  }
  return {load,save}
}

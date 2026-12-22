import {createHash} from 'node:crypto'

// Only reachable from authenticated buyer routes. A draft grants no authority to send.
export async function setupProjects(t){
  await t.unsafe(`CREATE TABLE IF NOT EXISTS lab.buyer_workspace(
    buyer text PRIMARY KEY, version text NOT NULL, snapshot jsonb NOT NULL,
    updated_at timestamptz NOT NULL DEFAULT now())`)
  await t.unsafe('REVOKE ALL ON lab.buyer_workspace FROM PUBLIC')
}

export function projects(sql,items){
  const keyFor=user=>createHash('sha256').update('lab-workspace:'+user.id).digest('hex')
  const validId=id=>typeof id==='string'&&/^(first|n[1-9][0-9]*)$/.test(id)
  const uuid=id=>typeof id==='string'&&/^[a-f0-9-]{36}$/.test(id)
  async function load(user){
    const [row]=await sql.unsafe('SELECT version,snapshot FROM lab.buyer_workspace WHERE buyer=$1',[user.id])
    return {key:keyFor(user),version:row?.version||'',snapshot:row?.snapshot||null}
  }
  async function save(user,{key,base,version,snapshot:s}){
    if(key!==keyFor(user)||!uuid(version)||base!==''&&!uuid(base)||!Array.isArray(s?.reqs)||
      !Number.isSafeInteger(s.n)||s.n<0||!s.reqs.some(r=>r.id===s.sel)||
      new Set(s.reqs.map(r=>r.id)).size!==s.reqs.length)throw new RangeError()
    for(const r of s.reqs){
      if(!validId(r.id)||typeof r.title!=='string'||![1,2].includes(r.view)||
        (r.pid&&!items.has(r.pid))||!s.values?.[r.id]||!Array.isArray(r.selected)||
        !Array.isArray(r.edits)||r.reviewData&&(!uuid(r.reviewData.requestId)||r.reviewData.pid!==r.pid))
        throw new RangeError()
    }
    const data=JSON.stringify(s)
    if(Buffer.byteLength(data)>330000)throw new RangeError()
    // Compare and swap prevents a stale page from silently replacing a newer workspace.
    const rows=await sql.unsafe(`INSERT INTO lab.buyer_workspace(buyer,version,snapshot)
      VALUES($1,$2,$3::text::jsonb) ON CONFLICT(buyer) DO UPDATE
      SET version=excluded.version,snapshot=excluded.snapshot,updated_at=now()
      WHERE (lab.buyer_workspace.version=$4 AND $4<>excluded.version)
        OR (lab.buyer_workspace.version=excluded.version AND lab.buyer_workspace.snapshot=excluded.snapshot)
      RETURNING version`,[user.id,version,data,base])
    return rows[0]||{conflict:true}
  }
  return {load,save}
}

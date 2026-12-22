import {createHash} from 'node:crypto'
import {quoteMarker} from './quote-events.mjs'

// Two small tables for the public plugins. Retries of a write and the place a panel last showed.
// Neither holds messages, prompts, credentials or vendor contacts.
export async function setupPlugins(t){
  await t.unsafe(`CREATE TABLE IF NOT EXISTS lab.plugin_requests(
    buyer text NOT NULL, id text NOT NULL, tool text NOT NULL, input text NOT NULL,
    result jsonb NOT NULL, created timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(buyer,id))`)
  await t.unsafe(`CREATE TABLE IF NOT EXISTS lab.plugin_panels(
    id text PRIMARY KEY, buyer text NOT NULL, host text NOT NULL, screen jsonb, target jsonb,
    updated timestamptz NOT NULL DEFAULT now())`)
  await t.unsafe('REVOKE ALL ON lab.plugin_requests,lab.plugin_panels FROM PUBLIC')
}
export class Refused extends RangeError{}
export const refuse=message=>{throw new Refused(message)}
const digest=value=>createHash('sha256').update(JSON.stringify(value)).digest('hex')

export function pluginStore(sql){
  const used='That request_id was already used for a different change. Use a new request_id.'
  async function find(t,user,tool,id,input){
    const [old]=await t.unsafe('SELECT tool,input,result FROM lab.plugin_requests WHERE buyer=$1 AND id=$2',[user.id,id])
    if(old&&(old.tool!==tool||old.input!==digest(input)))refuse(used)
    return old?.result
  }
  const record=(t,user,tool,id,input,result)=>t.unsafe(`INSERT INTO lab.plugin_requests(buyer,id,tool,input,result)
    VALUES($1,$2,$3,$4,$5::text::jsonb) ON CONFLICT DO NOTHING`,[user.id,id,tool,digest(input),JSON.stringify(result)])
  return {
    replay:(user,tool,id,input)=>find(sql,user,tool,id,input),
    remember:(user,tool,id,input,result)=>record(sql,user,tool,id,input,result),
    // One write per request ID. Serialized for each buyer, stored with its result in the same transaction.
    once:(user,tool,id,input,work)=>sql.begin(async t=>{
      await t.unsafe("SELECT pg_advisory_xact_lock(hashtext('lab.plugin'),hashtext($1))",[user.id])
      const old=await find(t,user,tool,id,input)
      if(old)return old
      const result=await work(t)
      await t.unsafe("DELETE FROM lab.plugin_requests WHERE buyer=$1 AND created<now()-interval '7 days'",[user.id])
      await record(t,user,tool,id,input,result)
      return result
    }),
    async panel(user,host,id){
      const [row]=await sql.unsafe('SELECT screen,target FROM lab.plugin_panels WHERE id=$1 AND buyer=$2 AND host=$3',[id,user.id,host])
      return row
    },
    async screen(user,host,id,screen){
      await sql.unsafe("DELETE FROM lab.plugin_panels WHERE buyer=$1 AND updated<now()-interval '7 days'",[user.id])
      await sql.unsafe(`INSERT INTO lab.plugin_panels(id,buyer,host,screen) VALUES($1,$2,$3,$4::text::jsonb)
        ON CONFLICT(id) DO UPDATE SET screen=excluded.screen,updated=now()
        WHERE lab.plugin_panels.buyer=$2 AND lab.plugin_panels.host=$3`,[id,user.id,host,JSON.stringify(screen)])
    },
    // Where a change made in the conversation should appear in the panel that conversation opened.
    target:(t,user,host,id,target)=>t.unsafe(`INSERT INTO lab.plugin_panels(id,buyer,host,target) VALUES($1,$2,$3,$4::text::jsonb)
        ON CONFLICT(id) DO UPDATE SET target=excluded.target,updated=now()
        WHERE lab.plugin_panels.buyer=$2 AND lab.plugin_panels.host=$3`,[id,user.id,host,JSON.stringify(target)]),
    async version(user){
      const [row]=await sql.unsafe('SELECT version FROM lab.buyer_workspace WHERE buyer=$1',[user.id])
      return row?.version||''
    },
    marker:(user,id)=>quoteMarker(sql,user,id)
  }
}

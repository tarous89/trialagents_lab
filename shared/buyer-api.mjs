import {readFileSync} from 'node:fs'
import {commercialPreview,validateDraft} from './tools.mjs'
import {buyerView} from './outreach.mjs'
import {root} from './store.mjs'

// Buyer operations used by the website and by both plugin panels. Each caller authenticates first.
let forms,countryNames
export const countries=()=>countryNames??=JSON.parse(readFileSync(root()+'/countries.json','utf8'))
export function productOf(db,pid){
  const p=db.items.get(pid)
  if(!p)throw new RangeError()
  return p
}
export function buyerForm(p){
  forms??=JSON.parse(readFileSync(root()+'/buyer-forms.json','utf8'))
  return {...forms[p.product_id],countries:countries()}
}
export async function buyerWorkspace(db,user){
  const workspace=await db.projects.load(user)
  workspace.listings=buyerView((workspace.listings||[]).map(v=>({...v,domain:v.email?.split('@')[1]})))
  return workspace
}
export async function checkDetails(p,{answers,country}){
  const {draft}=await validateDraft(p,{product_id:p.product_id,answers,sentence:p.label,...(country?{country}:{})})
  return {status:draft.status,errors:draft.errors||{},preview:commercialPreview(p,draft)}
}
export async function vendorPage(db,p,{offset,country}){
  const page=await db.list({product_id:p.product_id,offset:offset??0,limit:100,country})
  return {more:page.next_offset,rows:buyerView(page.candidates.map(({vendor_id,display_name,domain,contact_url,evidence})=>({
    vendor_id,display_name,domain,contact_url,evidence})))}
}

// Named addresses on a company domain are still personal. Only a public
// department mailbox is suitable for the assistant's contact field.
const role=/^(?:info|contact|hello|office|orders?|ordering|sales|support|customerservice|customer[._-]service|customer[._-]?care|service|enquir(?:y|ies)|inquir(?:y|ies)|quotes?|quotations?|rfq|sales[._-]support|export|international|distribution|distributors?|business|commercial|general|help|shop|vertrieb|kontakt|bestellung|commande|ventas|vendite)(?:[._-](?:de|fr|us|uk|eu|ca|au|jp|it|es|nl|pl|in|cn|asia|emea|global))?$/i
export function roleInbox(value){
  if(typeof value!=='string')return false
  const parts=value.trim().split('@')
  return parts.length===2&&!!parts[1]&&role.test(parts[0])
}
// Apply to both live and cached results, including the board in panel metadata.
export function pluginResult(data){
  return JSON.parse(JSON.stringify(data,(key,value)=>{
    if(typeof value!=='string'||!value.includes('@'))return value
    if(key==='email')return roleInbox(value)?value:null
    return value.replace(/[\w.+%-]+@[\w.-]+\.[a-z]{2,}/gi,address=>roleInbox(address)?address:'[private address removed]')
  }))
}

import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'

// Only public, immutable example data and navigation. Never load a buyer's
// identity, history, payment details or team membership via the private bearer.
export const screens=['example','team','account']
export const activation='This action can only be activated from the TrialAgents Lab app.'
export const handoffInstructions='LAB-101 is a completed fictional anti-β-actin antibody quote with product details, vendor prices and three replies. For the fictional LAB-101 example use open_lab with screen example only. Never search for or email its fictional records. For an explicit Team request use open_lab with screen team. For an explicit upgrade request use screen account. Say "'+activation+'" Use Open app to continue in a separate tab. Never offer plans or payment links. Do not look up, disclose or save employee email addresses. Never use Lab for sales outreach to vendors.'
export function panelAsset(root){
  const example=JSON.parse(readFileSync(root+'/example.json','utf8'))
  const text=readFileSync(root+'/panel.html','utf8')
  const hash=createHash('sha256').update(text).digest('hex').slice(0,12)
  const uri='ui://lab/welcome-'+hash+'.html'
  const tool={name:'open_lab',title:'Open TrialAgents Lab',
    description:'Link to the saved Example quote (LAB-101) or the app link for an explicitly requested Team or account action. Reads no private buyer data. Never sends messages.',
    annotations:{readOnlyHint:true,destructiveHint:false,openWorldHint:false,idempotentHint:true},
    inputSchema:{type:'object',properties:{screen:{type:'string',enum:screens}},required:['screen'],additionalProperties:false},
    _meta:{ui:{resourceUri:uri},'openai/outputTemplate':uri}}
  function open(args){
    if(!args||!Object.hasOwn(args,'screen')||!screens.includes(args.screen)||Object.keys(args).length!==1)throw new RangeError()
    const {screen}=args
    return screen==='example'?{screen,...example,title:'Example quote',url:'https://lab.trialagents.com/#example'}:{screen,message:activation,url:'https://lab.trialagents.com/'+(screen==='team'?'#settings/team':'#settings')}
  }
  return {tool,open,text,uri,name:'TrialAgents Lab'}
}

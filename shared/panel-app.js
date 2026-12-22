// Panel transport, account copy and host actions. Screens, forms, table, review and comparison are the website's own code.
const website='https://lab.trialagents.com'
const accountOnly='This action can only be activated from the TrialAgents Lab app.'
const tick=10000
let access=null,renewing=null
const compact=value=>JSON.parse(JSON.stringify(value,(k,v)=>v===null||v===undefined?undefined:v))
function ask(message,label){
  return new Promise(resolve=>{
    const dialog=part('dialog'),footer=part('footer')
    let answer=false
    const finish=value=>()=>{answer=value;dialog.close()}
    if(label)footer.append(command('Cancel',finish(false)))
    footer.append(command(label||'Close',finish(true),'btn-primary'))
    dialog.setAttribute('aria-label',message)
    dialog.append(part('p',message),footer)
    dialog.onclose=()=>{dialog.remove();resolve(answer)}
    document.body.append(dialog)
    dialog.showModal()
  })
}
const tell=message=>ask(message)
const sure=message=>ask(message,'Confirm')

async function invoke(name,args,retried=false){
  // The snapshot keeps its empty values. Every other field is simply left out when empty.
  const {snapshot,...fields}=args
  const reply=await host.tool(name,{...compact(fields),...(snapshot?{snapshot:JSON.parse(JSON.stringify(snapshot))}:{}),panel_context:access.panel_context})
  if(!reply.isError)return reply._meta?.lab?.result
  const message=reply.content?.find(c=>c.type==='text')?.text||'Lab is temporarily unavailable. Please retry.'
  if(!retried&&/open Lab panel/.test(message)){
    await renew()
    return invoke(name,args,true)
  }
  throw Error(message)
}
// A panel reopened later gets a fresh reference. A different signed-in buyer never receives this panel's edits.
function renew(){
  return renewing??=(async()=>{
    const reply=await host.tool('open_lab',{})
    if(reply.isError||!reply._meta?.lab?.panel_context)throw Error('Connect TrialAgents Lab in '+assistant+' again to continue.')
    access=reply._meta.lab
    if(app.account){
      const fresh=await invoke('lab_panel_read',{mode:'workspace'},true)
      if(fresh.account.email!==app.account.email){
        app.dirty=null
        app.conflict=true
        app.changed=()=>{}
        view.replaceChildren(part('p','The connected account changed. Open Lab again to continue.'))
        throw Error('The connected account changed. Open Lab again to continue.')
      }
    }
  })().finally(()=>{renewing=null})
}
const readPanel=(mode,args={})=>invoke('lab_panel_read',{mode,...args})
async function api(action,args={}){
  switch(action){
    case 'menu':return readPanel('workspace')
    case 'saveProjects':return invoke('lab_panel_state',{action:'save',base:args.base,version:args.version,snapshot:args.snapshot})
    case 'form':return app.once('form '+args.pid,()=>readPanel('form',{product_id:args.pid}))
    case 'preview':return readPanel('details',{product_id:args.pid,answers:args.answers,country:args.country||undefined})
    case 'vendors':return app.once('vendors '+[args.pid,args.country,args.offset],()=>readPanel('vendors',{product_id:args.pid,country:args.country,offset:args.offset}))
    case 'directory':return readPanel('directory')
    case 'prices':return readPanel('prices',{job:args.code,offset:args.offset,restore:args.restore})
    case 'dashboard':return args.requestId?readPanel('quote',{quote:args.requestId}):readPanel('quotes',{offset:args.offset})
    case 'document':return invoke('lab_panel_document',{document:args.id})
    case 'cancel':return invoke('lab_panel_cancel',{target:'quote',quote:args.id,confirmed:true})
    case 'followup':return invoke('lab_panel_followup',{quote:args.requestId,target:args.target,request_id:args.id,message:args.message,confirmed:true})
    case 'review':{
      await app.settle()
      const project=app.state.reqs.find(r=>r.reviewData?.requestId===args.requestId)
      return invoke('lab_panel_review',{project:project.id,name:args.name,org:args.org,targets:args.targets})
    }
    case 'approve':return invoke('lab_panel_submit',{review:args.reviewId,confirmation:args.confirmation,anonymous:!!args.anonymous,confirmed:true})
  }
  throw Error(accountOnly)
}
async function downloadOffer(id,code){
  if(host.canSave()){
    const {pdf}=await api('document',{id})
    try{return await host.save(code+'.pdf','application/pdf',pdf)}catch{ /* Offer the signed-in page instead. */ }
  }
  if(await ask('Open this quote in Lab to download the document.','Open app ↗'))await app.openApp()
}
// Step 3 checks one revision marker every ten seconds while visible. It reloads the quote only after a change.
function watchQuote(root,id,onMarker,unavailable){
  let timer,known,delay=tick,busy=false,ended=false
  const dispose=()=>{
    ended=true
    clearTimeout(timer)
    observer.disconnect()
    document.removeEventListener('visibilitychange',resume)
  }
  async function check(){
    clearTimeout(timer)
    if(ended||busy)return
    if(!root.isConnected)return dispose()
    if(document.hidden)return
    busy=true
    try{
      const {revision,changed}=await readPanel('revision',{quote:id,knownRevision:known})
      if(ended||!root.isConnected)return
      delay=tick
      if(changed){known=revision;onMarker(revision)}
    }catch(e){
      if(/unavailable\.$/.test(e.message)&&/request/.test(e.message)){dispose();return unavailable()}
      delay=Math.min(120000,delay*2)
    }finally{
      busy=false
      if(!ended)timer=setTimeout(check,delay)
    }
  }
  const resume=()=>{if(!document.hidden)check()}
  const observer=new MutationObserver(()=>{if(!root.isConnected)dispose()})
  observer.observe(view,{childList:true,subtree:true})
  document.addEventListener('visibilitychange',resume)
  timer=setTimeout(check,tick)
  return dispose
}

const stable=value=>JSON.stringify(value,(k,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.entries(v).filter(([,x])=>x!=null).sort(([a],[b])=>a<b?-1:1)):v)
const stepNames=['product','vendors','quotes']
class PanelWorkspace extends Workspace{
  assistant=assistant
  slowest=tick
  exampleChecks=true
  memo=new Map()
  once(key,load){
    const old=this.memo.get(key)
    if(old&&Date.now()-old.at<300000)return old.value.then(structuredClone)
    const value=load()
    this.memo.set(key,{at:Date.now(),value})
    value.catch(()=>this.memo.delete(key))
    return value.then(structuredClone)
  }
  // Unsaved edits stay in this panel. Nothing is written to browser storage.
  journal(){}
  async begin(destination){
    await this.enter(await api('menu'))
    this.synced=this.snapshot()
    this.follow(destination)
    this.draw()
    this.poll()
    document.addEventListener('visibilitychange',()=>{if(!document.hidden)this.sync()})
  }
  follow({screen,project,quote}={}){
    const s=this.state
    if(['settings','archived','team','support'].includes(screen))
      return Object.assign(s,{page:'settings',setTab:{archived:'Archived quotes',team:'Team',support:'Support'}[screen]||'Personal'})
    const saved=project&&s.reqs.find(r=>r.id===project&&!r.archived)
    if(saved){
      Object.assign(s,{page:'req',sel:saved.id,drawer:null})
      const step=stepNames.indexOf(screen)+1
      if(step)saved.view=step===2&&!saved.finalized?1:step
    }else if(quote||screen==='quotes')Object.assign(s,{page:'history',legacyId:quote||null})
  }
  current(){return this.state.reqs.find(r=>r.id===this.state.sel)}
  location(){
    const s=this.state,req=this.current()
    if(s.page==='settings')return {step:'settings'}
    if(s.page==='history')return {step:'quotes'}
    return {project:req.id,step:stepNames[(req.view||1)-1]}
  }
  note(){
    const at=this.location(),key=JSON.stringify(at)
    if(key===this.noted)return
    clearTimeout(this.noteTimer)
    this.noteTimer=setTimeout(()=>{
      this.noted=key
      invoke('lab_panel_state',{action:'screen',...at}).catch(()=>{this.noted=null})
    },700)
  }
  async settle(){
    for(let i=0;i<40&&(this.dirty||this.inflight);i++){
      if(this.conflict)throw Error('Choose which version of this project to keep first.')
      if(!this.inflight){
        clearTimeout(this.timer)
        await this.flush()
        if(this.dirty&&!this.conflict)await new Promise(r=>setTimeout(r,500))
      }else await new Promise(r=>setTimeout(r,150))
    }
    if(this.dirty)throw Error('Your changes could not be saved. Please retry.')
  }
  async flush(){
    const change=this.dirty
    await super.flush()
    if(change&&this.base===change.version)this.synced=change.snapshot
  }
  // Join changes made in the conversation, on the website or in another panel, project by project.
  join(theirs){
    const mine=this.snapshot(),base=this.synced
    const pick=(s,id)=>s.reqs.find(r=>r.id===id)
    const content=(s,id)=>{
      const r=pick(s,id)
      if(!r)return null
      const {view,open,extraOpen,search,drafts,variants,...rest}=r
      return stable([{...rest,selected:[...rest.selected].sort()},Object.fromEntries(Object.entries(s.values[id]||{}).filter(([,v])=>v))])
    }
    const out={...theirs,values:{...theirs.values},reqs:[],sel:mine.sel,n:Math.max(mine.n,theirs.n)},clash=[]
    const own=[]
    for(const r of mine.reqs){
      const old=content(base,r.id),here=content(mine,r.id),there=content(theirs,r.id)
      if(there===null&&old===null)own.push(r)
      else if(there===null)continue
      else if(old===null&&here!==there){
        const id='n'+(++out.n)
        if(out.sel===r.id)out.sel=id
        own.push({...r,id})
        out.values[id]=mine.values[r.id]
        continue
      }else if(here!==old&&there!==old&&here!==there)clash.push(r.id)
      if(there===null)out.values[r.id]=mine.values[r.id]
    }
    const keepMine=new Set(mine.reqs.filter(r=>content(theirs,r.id)!==null&&content(base,r.id)!==null&&content(mine,r.id)!==content(base,r.id)&&!clash.includes(r.id)).map(r=>r.id))
    const apply=choice=>{
      out.reqs=[...own,...theirs.reqs.map(r=>{
        const local=pick(mine,r.id)
        const keep=keepMine.has(r.id)||clash.includes(r.id)&&choice==='mine'
        if(keep)out.values[r.id]=mine.values[r.id]
        const chosen=keep?local:r
        // Each panel keeps its own place. A step the conversation opened is followed separately.
        return local?{...chosen,search:r.search,view:local.finalized===chosen.finalized?local.view:chosen.view,open:chosen.finalized?null:local.open,extraOpen:local.extraOpen}:chosen
      })]
      if(!out.reqs.some(r=>r.id===out.sel&&!r.archived))out.sel=(out.reqs.find(r=>!r.archived)||out.reqs[0]).id
      const changed=['org','shortlists','archivedHistory'].filter(key=>stable(mine[key]??null)!==stable(base[key]??null))
      for(const key of changed)out[key]=mine[key]
      // Save again only when this panel adds something. Two open panels must never answer each other.
      return {merged:out,local:!!(own.length||keepMine.size||changed.length||clash.length&&choice==='mine')}
    }
    return {clash,apply}
  }
  async conflicted(){
    try{await this.merge(await api('menu'))}
    catch{
      this.conflict=false
      this.warning('Projects could not sync. Lab retries automatically.')
    }
  }
  async merge({workspace},choice){
    const {clash,apply}=this.join(workspace.snapshot)
    if(clash.length&&!choice){
      this.conflict=true
      const names=clash.map(id=>'“'+this.state.reqs.find(r=>r.id===id).title+'”').join(', ')
      this.warning(names+' also changed somewhere else. Your edits here are not saved yet. ')
      const act=(label,value)=>command(label,async()=>this.merge(await api('menu'),value),'link-action')
      this.saveNotice.append(act('Load latest','theirs'),' ',act('Keep mine','mine'))
      return false
    }
    const {merged,local}=apply(choice),field=view.querySelector('[data-field]:focus,.title-inp:focus')
    const place=field&&[field.dataset.field,field.selectionStart,field.selectionEnd]
    this.listings=workspace.listings
    const page={page:this.state.page,setTab:this.state.setTab,legacyId:this.state.legacyId}
    clearTimeout(this.timer)
    this.dirty=null
    await this.restore(merged)
    Object.assign(this.state,page)
    this.base=workspace.version
    this.synced=workspace.snapshot
    this.conflict=false
    this.last=local?null:JSON.stringify(this.snapshot())
    this.warning('')
    this.redraw()
    if(place){
      const next=view.querySelector(place[0]?'[data-field="'+place[0]+'"]':'.title-inp')
      next?.focus({preventScroll:true})
      try{next?.setSelectionRange(place[1],place[2])}catch{ /* Selects and numbers have no text range. */ }
    }
    return true
  }
  redraw(){
    // An open review or dialog stays in place. The next screen change shows the latest data.
    if(view.firstElementChild?.inert||document.querySelector('dialog[open]')){this.stale=true;return}
    this.stale=false
    this.draw()
  }
  poll(){
    clearTimeout(this.syncTimer)
    this.syncTimer=setTimeout(()=>this.sync(),this.wait||tick)
  }
  async sync(){
    clearTimeout(this.syncTimer)
    if(this.syncing||this.closed)return
    this.syncing=true
    try{
      if(!document.hidden&&!this.conflict&&!this.inflight&&!(this.state.page==='req'&&this.current().view===3&&this.current().approved&&this.skipped++<2)){
        this.skipped=0
        const {revision,changed,target}=await readPanel('workspace_revision',{knownRevision:this.base})
        if(changed&&revision!==this.base&&!this.inflight)await this.merge(await api('menu'))
        if(target&&target.id!==this.target){
          this.target=target.id
          this.arrive(target)
        }
        if(this.stale)this.redraw()
      }
      this.wait=tick
    }catch{this.wait=Math.min(120000,(this.wait||tick)*2)}
    finally{this.syncing=false;this.poll()}
  }
  skipped=0
  // The conversation changed a project. Show it unless the buyer is working here.
  arrive({project,step}){
    const at=this.location(),destination={project,screen:stepNames[step-1]}
    if(at.project===project&&at.step===destination.screen||this.conflict)return
    const busy=Date.now()-(this.touched||0)<20000||view.firstElementChild?.inert||document.querySelector('dialog[open]')
    if(!busy){this.follow(destination);return this.draw()}
    this.warning(assistant+' updated another project. ')
    this.saveNotice.append(command('Show it',()=>{this.warning('');this.follow(destination);this.draw()},'link-action'))
  }
  async openApp(path){
    const at=this.location()
    try{await this.settle()}catch{ /* The website shows the last saved version. */ }
    const fallback=at.project?'/#project/'+at.project+'/'+(stepNames.indexOf(at.step)+1):at.step==='quotes'?'/#quotes':'/#settings'
    await this.visit(website+(path||fallback))
  }
  async visit(url){
    try{await host.open(url)}catch{await tell('The link could not be opened. Copy this address into your browser: '+url)}
  }
  reference(){
    const at=this.location()
    return '[Lab panel: '+(at.project?'project '+(at.project==='example'?'LAB-101':at.project)+', ':'')+'step '+at.step+(access.instance?', panel_instance '+access.instance:'')+']'
  }
  async askAssistant(){
    await this.settle()
    const {step}=this.location()
    const text={product:'Help me complete the product details in the Lab project I have open.',vendors:'Help me review the vendors in the Lab project I have open.',
      quotes:'Summarize the quote I have open in Lab.',settings:'Help me with TrialAgents Lab.'}[step]
    try{await host.say(text+'\n\n'+this.reference())}catch{await tell('The message was not sent. Ask '+assistant+' in the chat instead.')}
  }
  followupNote(v){return 'This goes directly to '+v.company+'. TrialAgents staff do not review follow-ups before they are sent.'}
  settings(data){
    const a=this.account
    data.planName='Connected in '+assistant
    data.initial=(a.name||a.email).charAt(0).toUpperCase()
    data.connection='Connected to '+assistant+' as '+a.email+'.'
    data.openTeam=()=>this.openApp('/#settings/team')
    data.openAccount=()=>this.openApp('/#settings')
    data.askAssistant=()=>this.askAssistant()
    data.openApp=()=>this.openApp()
    const req=this.current()
    data.stepOneChecks=!!req.choice&&!req.finalized&&!req.form?.manualReview
    data.checkScope=req.choice?'Check all '+req.choice.name+' listings against public sources and save results to this project.':''
    data.checkFromDetails=async()=>{
      await this.review(req)
      if(req.finalized&&req.reviewData)await this.runChecks(req,'all')
    }
    data.confirmLabel='Submit to TrialAgents for review'
  }
  team(){}
  draw(anchor){
    super.draw(anchor)
    this.note()
  }
  // One explicit click starts or resumes one saved check, then asks the assistant to continue with an opaque reference.
  async runChecks(req,scope,refresh=false){
    if(this.starting)return
    this.starting=true
    const project=req.id==='example'?'LAB-101':req.id
    const problem=message=>{this.checkNote={id:req.id,message}}
    try{
      this.checkNote=null
      this.redraw()
      await this.settle()
      const {project_revision}=await readPanel('workspace_revision',{knownRevision:this.base,project:req.id})
      const reply=await host.tool('start_lab_checks',compact({workspace_context:access.panel_context,project,base_revision:project_revision,request_id:crypto.randomUUID(),scope,refresh:refresh||undefined}))
      if(reply.isError)throw Error(reply.content?.[0]?.text||'The check could not start. Please retry.')
      const result=reply.structuredContent
      if(result.mode==='fixture')return problem('Checked '+result.checked+' of '+result.total+' example listings. These results are fictional. Nothing was looked up or saved.')
      await this.merge(await api('menu'))
      if(result.status==='complete')return
      try{await host.say('Continue the price and contact check I started in Lab.\n\n[Lab panel: project '+project+', '+result.job+']')}
      catch{
        await invoke('lab_panel_cancel',{target:'checks',project:req.id,confirmed:true})
        const job=this.state.reqs.find(r=>r.id===req.id)?.search
        if(job)job.active=false
        problem(assistant+' did not take the request. Resume when you are ready, or request quotes now.')
      }
    }catch(e){problem(e.message)}
    finally{this.starting=false;this.redraw()}
  }
  priceControls(req,job,info,status,tip,panel){
    const main=command('',()=>{}),stop=command('Stop',async()=>{
      await invoke('lab_panel_cancel',{target:'checks',project:req.id,confirmed:true})
      job.active=false
      refresh()
    },'link-action')
    main.className='link-action'
    main.title=tip
    const range=part('select')
    range.setAttribute('aria-label','Listings to check')
    range.className='inp'
    range.style.cssText='width:auto;flex:none'
    info.append(range,main,stop)
    const listed=req.rows.filter(r=>r.listed)
    const chosen=()=>listed.filter(r=>req.included[r.id]).length
    const sample=req.id==='example'
    let done=false,choice='all'
    range.onchange=()=>{choice=range.value;refresh()}
    panel.addEventListener('click',()=>setTimeout(refresh,0))
    const refresh=()=>{
      const count=chosen(),note=this.checkNote?.id===req.id?this.checkNote.message:''
      const fresh=!job||job.expired||done||sample
      const offer=!sample&&fresh&&count>0&&count<listed.length&&!!req.reviewData
      if(!offer)choice='all'
      range.hidden=!offer
      if(range.count!==count){
        range.count=count
        range.replaceChildren(new Option('All '+listed.length+' listings','all',false,choice==='all'),new Option(count+' selected','selected',false,choice==='selected'))
      }
      range.value=choice
      const n=choice==='selected'?count:listed.length
      const scope=sample?'Show the saved results for all '+n+' example listings. Nothing is looked up.':
        'Check '+(choice==='selected'?'the '+n+' selected':'all '+n)+(n===1?' listing':' listings')+' against public sources and save results to this project.'
      stop.hidden=true
      main.hidden=!req.reviewData&&!sample
      main.disabled=!!this.starting
      let text,label='Check prices & contacts',action=()=>this.runChecks(req,choice)
      if(this.starting)text='Starting the check…'
      else if(main.hidden)text='Price checks are unavailable for this manual estimate. You can still request quotes.'
      else if(sample)text=note||scope
      else if(!job)text=scope
      else if(job.expired)text='The last check has ended. '+scope
      else if(done){
        text='Checked '+job.total+(job.total===1?' listing':' listings')+'. Request a quote for missing prices.'
        label='Check again'
        action=()=>this.runChecks(req,choice,true)
      }else if(job.active){
        text='Checking prices & contacts · '+job.offset+' of '+job.total+' checked'
        main.hidden=true
        stop.hidden=false
      }else{
        text='Paused · '+job.offset+' checked, '+(job.total-job.offset)+' remaining. You can still request quotes.'
        label='Resume in '+assistant
        // The saved range decides what continues. Completed rows are never repeated.
        action=()=>this.runChecks(req,'current')
      }
      status.textContent=note&&!sample&&!this.starting?note+' '+text:text
      main.textContent=label
      main.onclick=action
    }
    return value=>{done=!!job&&value;refresh()}
  }
}
const app=new PanelWorkspace()
const markTouched=()=>{app.touched=Date.now()}
for(const type of ['pointerdown','keydown','input'])document.addEventListener(type,markTouched,true)
// Links leave through the host, which may ask the buyer first.
document.addEventListener('click',event=>{
  const anchor=event.target.closest?.('a[href]')
  if(!anchor)return
  event.preventDefault()
  if(/^https:\/\//.test(anchor.href))app.visit(anchor.href)
},true)
let opened=false,firstResult
const arrived=new Promise(resolve=>{firstResult=resolve})
const fit=context=>{
  const box=context.containerDimensions
  if(box?.height||context.displayMode==='fullscreen')return
  host.size(Math.min(box?.maxHeight||760,760))
}
const host=connectHost({
  onContext:fit,
  onTeardown:async()=>{app.closed=true;clearTimeout(app.syncTimer);if(app.dirty)await app.flush()},
  onResult(result){
    const data=result._meta?.lab
    if(!data?.panel_context){
      if(opened&&!result.isError)app.sync()
      return
    }
    access=data
    if(!opened)return firstResult(data.destination)
    app.noted=null
    app.sync().then(()=>{app.follow(data.destination);app.redraw()})
  }
})
view.append(part('p','Opening your Lab workspace…'))
async function openPanel(){
  try{
    await host.start()
    // A reopened conversation may not repeat the first result.
    const destination=await Promise.race([arrived,new Promise(r=>setTimeout(r,6000))])
    if(!access)await renew()
    await app.begin(destination||access.destination)
    opened=true
    if(fullscreenOnce&&host.context().displayMode!=='fullscreen'&&host.context().availableDisplayModes?.includes('fullscreen'))
      host.display('fullscreen').catch(()=>{})
  }catch(e){
    view.replaceChildren(part('p',e.message),command('Retry',()=>openPanel()))
  }
}
openPanel()

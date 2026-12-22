// The MCP Apps bridge for the assistant panels. No network request, storage, frame or host-specific API.
function connectHost({onResult,onContext,onTeardown}){
  let next=0,context={},abilities={}
  const waiting=new Map()
  const post=message=>window.parent.postMessage({jsonrpc:'2.0',...message},'*')
  const request=(method,params={},timeout=60000)=>new Promise((resolve,reject)=>{
    const id=++next
    const timer=setTimeout(()=>{waiting.delete(id);reject(Error(assistant+' did not respond. Please retry.'))},timeout)
    waiting.set(id,{resolve,reject,timer})
    post({id,method,params})
  })
  window.addEventListener('message',async event=>{
    if(event.source!==window.parent)return
    const m=event.data
    if(m?.jsonrpc!=='2.0')return
    if(m.id!=null&&!m.method){
      const entry=waiting.get(m.id)
      if(!entry)return
      waiting.delete(m.id)
      clearTimeout(entry.timer)
      return m.error?entry.reject(Error(m.error.message||'The request was declined.')):entry.resolve(m.result||{})
    }
    if(m.method==='ui/notifications/tool-result')onResult(m.params||{})
    else if(m.method==='ui/notifications/host-context-changed'){
      context={...context,...m.params}
      onContext(context)
    }else if(m.id!=null){
      if(m.method==='ui/resource-teardown')try{await onTeardown()}catch{ /* The host closes the panel regardless. */ }
      if(['ui/resource-teardown','ping'].includes(m.method))post({id:m.id,result:{}})
      else post({id:m.id,error:{code:-32601,message:'Method not found'}})
    }
  })
  const accepted=result=>{
    if(result?.isError)throw Error('declined')
    return result
  }
  return {
    context:()=>context,
    async start(){
      const result=await request('ui/initialize',{protocolVersion:'2026-01-26',appInfo:{name:'TrialAgents Lab',version:'0.1.0'},
        appCapabilities:{availableDisplayModes:['inline','fullscreen']}},15000)
      context=result.hostContext||{}
      abilities=result.hostCapabilities||{}
      post({method:'ui/notifications/initialized',params:{}})
      onContext(context)
    },
    tool:(name,args)=>request('tools/call',{name,arguments:args}),
    open:url=>request('ui/open-link',{url}).then(accepted),
    say:text=>request('ui/message',{role:'user',content:[{type:'text',text}]}).then(accepted),
    display:mode=>request('ui/request-display-mode',{mode}),
    size:height=>post({method:'ui/notifications/size-changed',params:{height}}),
    canSave:()=>!!abilities.downloadFile,
    save:(name,mimeType,blob)=>request('ui/download-file',{contents:[{type:'resource',resource:{uri:'file:///'+encodeURIComponent(name),mimeType,blob}}]}).then(accepted)
  }
}

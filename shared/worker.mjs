let worker,running=false
export function wake(flow,urgent=false){
  if(urgent&&worker){clearTimeout(worker);worker=null}
  if(worker||running)return
  const run=async()=>{
    worker=null
    running=true
    let more=true
    try{more=await flow.process()}catch{console.error('Lab mail job deferred')}
    finally{running=false}
    worker=setTimeout(run,more?1100:30000)
    worker.unref?.()
  }
  worker=setTimeout(run,20)
}


class Vendor extends Component{
  async start(){
    const {spec,email,company,last,stopped,messages}=await operationApi('load')
    if(operation==='stop'){
      const btn=element('button','Stop emails about this request','btn-primary')
      view.append(btn)
      btn.onclick=async()=>{await operationApi('stop');view.textContent='Emails stopped.'}
      if(stopped)view.textContent='Emails stopped.'
      return
    }
    this.record={...spec,deliveryText:'Ship to '+spec.region,neededText:'Quote in EUR'}
    this.vendor=company
    this.messages=messages||[]
    this.stopped=stopped
    this.answers=spec.rows.map((_,i)=>last?.f?.answers?.[i]||'')
    this.groups=['Product','Quantity & delivery','Other details'].map((name,i)=>({name,rows:spec.rows.map(([k,v],index)=>({k,v,index})).filter(({k})=>(/quantity|unit|delivery|pack/i.test(k)?1:/comment|pricing|notes/i.test(k)?2:0)===i)})).filter(g=>g.rows.length).map((g,i)=>({...g,n:i+1}))
    Object.assign(this.state.f,{email:email||'',company},last?.f)
    if(last)Object.assign(this.state,{submitted:true,choice:last.choice,reason:last.reason,shipping:last.shipping===true&&last.destination===spec.region})
    this.draw()
  }
  selectFile(file){
    if(file?.size>3145728){alert('Choose a PDF up to 3 MB.');file=null}
    this.attachment=file
    this.state.file=file?.name||''
    this.draw()
  }
  draw(){
    const fragment=source.content.cloneNode(true)
    bind(fragment,this.renderVals())
    for(const input of fragment.querySelectorAll('textarea'))input.value=input.getAttribute('value')||''
    if(!this.state.submitted){
      const cells=fragment.querySelectorAll('dl dd')
      const ordered=this.groups.flatMap(group=>group.rows)
      if(cells.length===ordered.length)cells.forEach((cell,i)=>{
        const {index,k}=ordered[i]
        const input=element('input','','inp')
        input.placeholder='Your answer or exception (optional)'
        input.setAttribute('aria-label','Answer for '+k)
        input.maxLength=500
        input.value=this.answers[index]
        input.oninput=()=>{this.answers[index]=input.value}
        cell.append(input)
      })
    }
    const button=fragment.querySelector('button.btn-primary')
    if(button){
      const warning=element('p','','warning')
      warning.setAttribute('role','alert')
      button.after(warning)
      for(const field of fragment.querySelectorAll('.inp'))field.addEventListener('input',()=>{
        const v=this.renderVals()
        button.disabled=v.cantSubmit||!!this.sending
        const hint=view.querySelector('#missing')
        if(hint)hint.textContent=v.missingText?'Still needed: '+v.missingText:''
        const total=view.querySelector('#total')
        if(total)total.textContent=v.total
      })
    }
    if(this.messages.length){
      const section=element('section','','sec')
      section.style.padding='18px 24px'
      section.append(element('h2','Buyer follow-ups'))
      for(const m of this.messages){
        section.append(element('small',new Date(m.created).toLocaleString()))
        const text=element('p',m.message)
        text.style.whiteSpace='pre-wrap'
        section.append(text)
      }
      if(!this.stopped){
        const body=element('textarea','','inp')
        body.placeholder='Reply to the buyer'
        body.maxLength=3000
        body.value=this.reply||''
        body.oninput=()=>{this.reply=body.value;this.replyId=null}
        const send=element('button','Send reply','btn-sec')
        const note=element('p',this.replyStatus||'')
        note.setAttribute('role','status')
        send.onclick=async()=>{
          if(!body.value.trim()){body.focus();return}
          send.disabled=body.disabled=true
          try{
            this.replyId??=crypto.randomUUID()
            await operationApi('message',{message:body.value,id:this.replyId})
            this.reply=body.value=''
            this.replyId=null
            this.replyStatus=note.textContent='Reply sent.'
          }catch(e){note.textContent=e.message}
          finally{send.disabled=body.disabled=false}
        }
        section.append(body,send,note)
      }
      fragment.querySelector('section.sec').after(section)
    }
    view.replaceChildren(fragment)
  }
  async send(){
    if(this.sending)return
    this.sending=true
    view.inert=true
    try{
      const {choice,reason,f,shipping}=this.state
      let pdf
      if(this.attachment&&choice!=='no')pdf=await new Promise((resolve,reject)=>{
        const reader=new FileReader()
        reader.onload=()=>resolve(reader.result.split(',')[1])
        reader.onerror=reject
        reader.readAsDataURL(this.attachment)
      })
      this.id??=crypto.randomUUID()
      await operationApi('respond',{choice,reason,f,pdf,answers:this.answers,shipping:choice!=='no'&&shipping===true,destination:this.record.region,id:this.id})
      this.id=null
      this.setState({submitted:true})
      view.querySelector('[role=status]')?.scrollIntoView({block:'center'})
    }catch(e){view.querySelector('.warning').textContent=e.message}
    finally{this.sending=false;view.inert=false}
  }
}
const app=new Vendor()
app.start().catch(e=>{view.textContent=e.message})

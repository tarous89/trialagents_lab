"""Compile the repository canvas and package the stdlib-only intake adapter."""
import base64
import re
import shutil
import sys
from pathlib import Path

src=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve()
runtime=out/'lab-runtime'
route=out/'app/api/lab-internal'
for d in (route,runtime):
    d.mkdir(exist_ok=True,parents=True)
for f in ('route.js','tools.mjs','store.mjs'):
    shutil.copyfile(src/'shared'/f,route/f)
for f in ('lab_intake.py','quote_comment.py','shared/catalogue.json.gz'):
    shutil.copy(src/f,runtime)
for d in ('antibodies','product_forms','cell_lines'):
    shutil.copytree(src/d,runtime/d,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','vendors_v1','*.db','*.sqlite'))
canvas=(src/'design/canvas/Main.dc.html').read_text(encoding='utf8')
mark=base64.b64encode((src/'design/assets/trialagents-mark-white-112.png').read_bytes()).decode()
head=canvas.split('<script src=')[0]+'<meta name="viewport" content="width=device-width, initial-scale=1">'+canvas.split('<helmet>')[1].split('</helmet>')[0]
markup=canvas.split('</helmet>')[1].split('</x-dc>')[0]
markup=markup.replace('/_blob/a6531536f2afdcf0bc260ad9000d8aab','data:image/png;base64,'+mark)
markup=markup.replace('Alex Buyer','Guest').replace('>AB</span>','>G</span>')
markup=markup.replace('Standard template v1. Every vendor receives the same questions.','{{scope}}')
markup=markup.replace('onClick="{{authorize}}"','disabled').replace('onClick="{{toggleAnon}}"','disabled')
markup=markup.replace("TrialAgents sends each vendor its own email or web form with this message and your specification.","Preview only. No emails or web forms will be sent.")
markup=markup.replace('onChange="{{f.onChange}}"','data-field="{{f.key}}" onChange="{{f.onChange}}"')
markup=markup.replace('Still needed: {{missingText}}','{{missingText}}')
markup=markup.replace('{{m.channel}}</td>','''<sc-if value="{{m.contact}}"><a href="{{m.contact}}" target="_blank" rel="noopener noreferrer">{{m.channel}}</a></sc-if><sc-if value="{{m.noContact}}">{{m.channel}}</sc-if></td>''')
markup=markup.replace('{{m.priceSource}}</span>','''{{m.priceSource}}</span><sc-if value="{{m.source}}"><a href="{{m.source}}" target="_blank" rel="noopener noreferrer">Source</a></sc-if>''')
# Keep each original button intact. Options are sibling buttons within the same card.
card=re.search(r'<button type="button" class="pcard".*?</button>',markup,re.S)[0]
markup=markup.replace(card,'<div class="picker">'+card.replace('class="pcard"','class="pcard" aria-expanded="{{p.open}}"').replace('style="display: flex;', 'style="width:100%;height:100%;display: flex;',1)+'''
<sc-if value="{{p.open}}"><div class="options">
<sc-for list="{{p.items}}" as="item"><button type="button" onClick="{{item.pick}}">{{item.label}}</button></sc-for>
</div></sc-if></div>''')
markup=re.sub(r'<sc-(if|for) (?:value|list)="\{\{(\w+(?:\.\w+)*)\}\}"',r'<template data-\1="\2"',markup)
markup=re.sub(r'</sc-(?:if|for)>','</template>',markup)
assert '<sc-' not in markup
code='class Component '+canvas.split('class Component ')[1].split('</script>')[0]
# Take original icons, captions and steps. Remove fictional requests, vendors and send simulations.
def swap(a,b,new):
    global code
    i=code.index(a)
    code=code[:i]+new+code[code.index(b,i):]
swap('  COMMON =','  tag(kind)', '''  COMMON = [];
  V = [];
  state = {sel:'first',railOpen:false,confirm:false,drawer:null,draft:'',n:0,page:'req',setTab:'App',
    saved:'',invite:'',supportMsg:'',prefs:{org:'This session',anonDefault:true},notif:{},team:[],
    reqs:[{id:'first',title:'New quote',code:'Draft 1',view:1,included:{},anon:true}],values:{first:{}},quotes:{}};
''')
swap('    const productCards =','    const mkField', '''    const productCards = [];
''')
swap('    const groupDefs =','    const fieldGroups =', '''    const groupDefs = prod ? req.groups : [];
''')
swap('    const authorize =','    const ids =','    const authorize = undefined;\n')
swap('    const logs =','    const freeFeatures','    const logs = [];\n')
swap('    const sendFollowup =','    // Settings','    const sendFollowup = undefined;\n')
code=code.replace("const prod = this.P.find(p => p.id === req.product);","const prod = req.choice;").replace("this.V.filter(v => v.l[prod.id])","(req.rows||[])")
code=code.replace('return { label: f[1]', 'return { key:f[0], label: f[1]').replace("return { name: v.name, country: v.country","return { contact:v.contact, noContact:!v.contact, source:v.source, name: v.name, country: v.country")
swap("price: L[3] ||", "priceStyle:", "price:L[3]||'Not verified',priceSource:v.note, ")
code=code.replace("'LAB-01' + (42 + n)","'Draft ' + (1 + n)").replace("'Atlas Bio Research'","'This session'")
code=re.sub(r"finalize: \(\) => this\.setReq.*?go2:", "finalize: () => this.review(req), go2:",code)
code=re.sub(r"confirmLabel: .*?,\n","confirmLabel: 'Sending disabled',\n",code)
code=code.replace("'Ready to send'","'In review'")
code=code.replace("requestLabel: 'Request '","requestLabel: 'Review '").replace("confirmTitle: 'Send to '","confirmTitle: 'Review '")
css='''<style>
.picker:has(.options){align-self:start;outline:2px solid #36a16d;border-radius:10px;overflow:hidden}
.options{display:grid}.options button{padding:9px 16px;text-align:left;background:white;border:0;border-top:1px solid #d4dce4;font-size:14px}
.options button:hover,.options button:focus-visible{background:#eaf5ee;color:#14644e}
@media(max-width:620px){header{flex-wrap:wrap;height:auto!important;padding:14px!important}header>div:last-child{margin-left:0!important}.picker{min-width:0}main{padding-top:22px!important}}
</style>'''
js=(src/'shared/browser.js').read_text(encoding='utf8').replace('/* CANVAS */',code)
(runtime/'index.html').write_text(head+css+'</head><body><template id="canvas">'+markup+'</template><div id="view"></div><script>'+js+'</script></body></html>',encoding='utf8')


"""Compile the repository canvas and package the stdlib-only intake adapter."""
import base64
import gzip
import json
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
sys.path.insert(0,str(src))
from lab_intake import countries, commercial_form
with gzip.open(src/'shared/catalogue.json.gz') as archive:
    definitions={p['product_id']:commercial_form(p['product_id'],p['form']) for p in json.load(archive)}
(runtime/'forms.json').write_text(json.dumps(definitions),encoding='utf8')
(runtime/'countries.json').write_text(json.dumps(countries()),encoding='utf8')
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
# Use the same mark against the header colour on light and dark browser tabs.
icon = f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" rx="13" fill="#0d1110"/><image x="7" y="7" width="50" height="50" href="data:image/png;base64,{mark}"/></svg>'
head += '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,'+base64.b64encode(icon.encode()).decode()+'">'
markup=markup.replace('class="pcard"', 'class="pcard" aria-controls="products" aria-expanded="{{p.open}}" data-category="{{p.key}}"')
markup=markup.replace('grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; padding: 16px 20px 20px','grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; padding: 16px 20px 20px')
markup=markup.replace('<div style="display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; padding: 16px 20px 20px">','<div class="categories" style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:16px 20px 20px">')
end=markup.index('</section>',markup.index('class="pcard"'))+len('</section>')
markup=markup[:end]+"""
      <sc-if value="{{showProducts}}">
        <section id="products" class="rise" aria-labelledby="product-heading">
          <h2 tabindex="-1" id="product-heading">{{categoryName}}</h2>
          <div class="options">
            <sc-for list="{{options}}" as="item">
              <button type="button" onClick="{{item.pick}}" data-product="{{item.product_id}}">{{item.label}}<span aria-hidden="true">›</span></button>
            </sc-for>
          </div>
        </section>
      </sc-if>
"""+markup[end:]
# Use the reference field component for required, optional and comment sections alike.
a=markup.index('<sc-for list="{{fieldGroups}}"')
b=markup.index('</sc-for>',markup.index('</sc-for>',a)+len('</sc-for>'))+len('</sc-for>')
group=markup[a:b].replace('<div style="display: flex; flex-wrap: wrap; gap: 12px 32px;', '<div class="field-group" style="display: flex; flex-wrap: wrap; gap: 12px 32px;')
markup=markup[:a]+group+"""
          <sc-if value="{{hasOptional}}">
            <details id="extras">
              <summary>Add more details</summary>
              """+group.replace('fieldGroups','optionalGroups')+"""
            </details>
          </sc-if>
          """+group.replace('fieldGroups','commentGroups')+markup[b:]
markup=markup.replace('onClick="{{finalize}}"','id="finalize" onClick="{{finalize}}"')
markup=markup.replace('<sc-if value="{{missingText}}" hint-placeholder-val="{{ false }}"><span', '<sc-if value="{{missingText}}" hint-placeholder-val="{{ false }}"><span role="alert"')
markup=markup.replace('<aside style="width: 240px;', '<aside id="quotes-rail" style="width: 240px;')
markup=markup.replace('style="flex: 1; display: flex; align-items: stretch; min-height: 0"','class="shell" style="flex: 1; display: flex; align-items: stretch; min-height: 0"')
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
  state = {sel:'first',railOpen:true,confirm:false,drawer:null,draft:'',n:0,page:'req',setTab:'App',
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
code=code.replace("page: 'req', drawer: null, draft: '', railOpen: false", "page: 'req', drawer: null, draft: '', railOpen: s.railOpen")
css='''<style>
#products{background:#fff;border:1px solid #d4dce4;border-radius:12px;margin:0 0 16px;padding:16px 20px 20px;scroll-margin-top:16px}
#product-heading{margin:0 0 14px;font-size:16px;font-weight:600;letter-spacing:-.24px;outline:none}
.pcard[aria-expanded=true]{border-color:#14644e!important;box-shadow:0 0 0 2px #36a16d36;background:#f4fbf7!important}
.options{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.options button{display:flex;align-items:center;justify-content:space-between;gap:6px;min-height:46px;padding:10px 14px;text-align:left;background:#fff;border:1px solid #ced7e1;border-radius:8px;font-size:14px;font-weight:500;line-height:1.35}
.options button span{font-size:20px;line-height:1;color:#14644e}
.options button:hover,.options button:focus-visible{background:#eaf5ee;border-color:#14644e;color:#14644e}
#extras{border-top:1px solid #d4dce4}
#extras summary{padding:16px 20px;font-size:14px;cursor:pointer;font-weight:600;color:#14644e}
#extras summary:hover{background:#f4fbf7}
#extras summary::marker{color:#14644e}
.field-group textarea{min-height:94px;resize:vertical;line-height:1.5}
.field-group label{min-width:0}
.field-group select{background:#fff}
.field-group .inp{min-width:0}
#quotes-rail{min-height:calc(100vh - 78px)}
@media(max-width:1110px){.shell:has(#quotes-rail) .categories,.shell:has(#quotes-rail) .options{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
@media(max-width:900px){
 .shell{flex-direction:column}
 .band .step{flex-basis:auto;padding:10px 14px}
 #quotes-rail .rail-btn{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
 #quotes-rail nav button>span{display:block!important;max-width:100%}
 #quotes-rail{width:100%!important;min-height:0;flex-direction:row!important;align-items:center;gap:8px!important;padding:6px 12px 10px!important}
 #quotes-rail>div{display:none!important}
 #quotes-rail nav{flex-direction:row!important;overflow-x:auto;min-width:0}
 #quotes-rail nav button{min-width:140px;max-width:210px;flex-shrink:0}
 #quotes-rail nav button>span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
 .categories,.options{grid-template-columns:repeat(2,minmax(0,1fr))!important}
}
@media(max-width:620px){
 header{flex-wrap:wrap;height:auto!important;padding:14px!important}header>div:last-child{margin-left:0!important}main{padding-top:22px!important}
 .shell .categories,.shell .options,.shell:has(#quotes-rail) .categories,.shell:has(#quotes-rail) .options{grid-template-columns:minmax(0,1fr)!important}
 .field-group{padding:18px 16px!important}
}
</style>'''
js=(src/'shared/browser.js').read_text(encoding='utf8').replace('/* CANVAS */',code)
(runtime/'index.html').write_text(head+css+'</head><body><template id="canvas">'+markup+'</template><div id="view"></div><script>'+js+'</script></body></html>',encoding='utf8')


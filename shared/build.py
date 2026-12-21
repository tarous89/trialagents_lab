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
from buyer import buyer_form
with gzip.open(src/'shared/catalogue.json.gz') as archive:
    definitions={p['product_id']:commercial_form(p['product_id'],p['form']) for p in json.load(archive)}
(runtime/'forms.json').write_text(json.dumps(definitions),encoding='utf8')
(runtime/'buyer-forms.json').write_text(json.dumps({pid:buyer_form(f) for pid,f in definitions.items()}),encoding='utf8')
(runtime/'countries.json').write_text(json.dumps(countries()),encoding='utf8')
canvas=(src/'design/canvas/Main.dc.html').read_text(encoding='utf8')
mark=base64.b64encode((src/'design/assets/trialagents-mark-white-112.png').read_bytes()).decode()
head=canvas.split('<script src=')[0]+'<meta name="viewport" content="width=device-width, initial-scale=1">'+canvas.split('<helmet>')[1].split('</helmet>')[0]
markup=canvas.split('</helmet>')[1].split('</x-dc>')[0]
markup=markup.replace('/_blob/a6531536f2afdcf0bc260ad9000d8aab','data:image/png;base64,'+mark)
markup=markup.replace('Alex Buyer','Guest').replace('>AB</span>','>G</span>')
markup=markup.replace('Standard template v1. Every vendor receives the same questions.','{{scope}}')
markup=markup.replace('onClick="{{authorize}}"','disabled').replace('onClick="{{toggleAnon}}"','id="anonymous"')
markup=markup.replace("TrialAgents sends each vendor its own email or web form with this message and your specification.","Preview only. No emails or web forms will be sent.")
markup=markup.replace('onChange="{{f.onChange}}"','data-field="{{f.key}}" onChange="{{f.onChange}}"')
markup=markup.replace('Still needed: {{missingText}}','{{missingText}}')
markup=markup.replace('{{m.channel}}</td>','''<sc-if value="{{m.contact}}"><a href="{{m.contact}}" target="_blank" rel="noopener noreferrer">{{m.channel}}</a></sc-if><sc-if value="{{m.noContact}}">{{m.channel}}</sc-if></td>''')
markup=markup.replace('{{m.priceSource}}</span>','''{{m.priceSource}}</span><sc-if value="{{m.source}}"><a href="{{m.source}}" target="_blank" rel="noopener noreferrer">Source</a></sc-if>''')
# Use the same mark against the header colour on light and dark browser tabs.
icon = f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64"><rect width="64" height="64" rx="13" fill="#0d1110"/><image x="7" y="7" width="50" height="50" href="data:image/png;base64,{mark}"/></svg>'
head += '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,'+base64.b64encode(icon.encode()).decode()+'">'
# Keep the design canvas intact and publish only copy appropriate for the buyer view.
for old,new in {
    "Choose what you need quoted. Each product comes with a standard specification, so every vendor quotes the same thing.":"Choose a category, then select the product you need.",
    "{{productName}} specification":"{{productName}}",
    "Required answered":"Required fields completed",
    "Finalize specification":"Confirm details and see vendors",
    "Organization name":"Organisation name",
    "Thanks. Sales will email you within one working day.":"Sales enquiries are unavailable here.",
    "Sent. We'll reply to {{prefs.email}}.":"This message has not been sent.",
    "Locked after finalizing":"Details confirmed",
    "Vendors that list {{productName}}":"Vendors for {{productName}}",
    "Matched to each vendor's listed products. A listed price is not a quote, and a listing is not confirmed stock.":"These vendors list this type of product. Confirm the exact item, price and availability with each vendor.",
    ">Ask</th>":">Select</th>", ">Channel</th>":">Contact</th>",
    "Catalog ref {{m.ref}}":"{{m.ref}}",
    "Message vendors receive · standard wording":"Request preview",
    "Send anonymously":"Anonymous preview",
    "Preview only. No emails or web forms will be sent.":"No requests will be sent.",
    "Your account":"Your profile", "{{prefs.email}} · Owner":"Guest",
    ">Saved</span>":">Saved for this visit</span>",
    "Send new quotes anonymously by default":"Keep my name off quote previews",
    "Default delivery address region":"Delivery region",
    "Quote defaults":"Quote preferences for this visit",
    "What you authorized and what vendors sent back.":"No requests have been sent.",
    "Team workspaces come with Enterprise":"Team access",
    "Shared quotes and vendor lists, roles per lab or site, and approvals before a request goes out.":"You are browsing as a guest. Team sharing is unavailable.",
    "Email me when":"Email preferences · No emails will be sent",
    "A person replies by email, usually within one working day.":"Support messages are unavailable here. See common questions below.",
    "Free for every lab. Enterprise adds teams, integrations and purchasing control.":"Billing",
    "Everything a lab needs to get quotes":"Prepare and review requests",
    "free for good":"for this preview",
    "Current plan":"Guest access",
    "For companies, institutes and multi-site labs":"For organisations with multiple buyers",
    "annual agreement":"pricing",
    "Write to the vendor. TrialAgents sends it in this thread.":"Write your reply",
}.items():
    markup=markup.replace(old,new)
markup=re.sub(r"Quote requests come from <strong.*?never show this name\.", "Your organisation is hidden in anonymous previews.", markup)
# Keep selection and the next action together, above the scrolling vendor table.
start=markup.index('<section',markup.index('<sc-if value="{{show2}}"'))
end=markup.index('</section>',start)
vendors=markup[start:end].replace('class="rise"', 'id="vendors"').replace('overflow: hidden','overflow: visible',1)
vendors=vendors[:vendors.index('</table>')+len('</table>')]+' </div>'
vendors=vendors.replace('{{includedCount}} of {{matchCount}} selected','{{matchCount}} vendors')
vendors=vendors.replace('<div style="overflow-x: auto">',"""
        <div class="vendor-actions">
          <button type="button" class="btn-sec" id="bulk" onClick="{{bulk}}">{{bulkLabel}}</button>
          <span id="selection" aria-live="polite">{{includedCount}} of {{matchCount}} selected</span>
          <button type="button" id="review" onClick="{{openConfirm}}" disabled="{{noneIncluded}}" class="btn-primary">Review request before sending →</button>
        </div>
        <p class="vendor-hint">{{step2Hint}}</p>
        <div style="overflow-x: auto">""")
markup=markup[:start]+vendors+markup[end:]
markup=markup.replace('<span style="color: #9aa5a1">{{rc.channel}}</span>', '')
i=markup.index('<sc-for list="{{recipients}}"')
j=markup.index('</sc-for>',i)+len('</sc-for>')
markup=markup[:i]+markup[i:j].replace('<span style="display: inline-flex;', '<span class="recipient" style="display: inline-flex;')+"""
          <sc-if value="{{moreRecipients}}">
            <span class="more-wrap">
              <button type="button" id="more" aria-describedby="vendor-tip" aria-controls="vendor-tip" aria-expanded="false">{{moreRecipients}}</button>
              <span id="vendor-tip" role="tooltip" tabindex="0" hidden>{{recipientNames}}</span>
            </span>
          </sc-if>"""+markup[j:]
markup=markup.replace('{{anonNote}}','<span id="anon-note">{{anonNote}}</span>').replace('>{{message}}</div>', ' id="request-copy">{{message}}</div>')
markup=markup.replace('No requests will be sent.', 'Preview only. Sending is unavailable in Lab.')
markup=markup.replace('Anonymous preview','Send anonymously')
markup=markup.replace('padding: 0 24px 18px; overflow-y: auto; display: grid;', 'padding: 0 24px 18px; overflow-y: auto; display: grid; grid-template-columns:minmax(0,1fr);')
markup=re.sub(r' hint-placeholder-(?:count|val)="[^"]*"', '', markup)
markup=markup.replace('class="pcard"', 'class="pcard" aria-controls="products" aria-expanded="{{p.open}}" data-category="{{p.key}}"')
markup=markup.replace('grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; padding: 16px 20px 20px','grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; padding: 16px 20px 20px')
markup=markup.replace('<div style="display: grid; grid-template-columns: repeat(3,minmax(0,1fr)); gap: 12px; padding: 16px 20px 20px">','<div class="categories" style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:16px 20px 20px">')
# The compact picker is independent of whether the buyer has chosen a product yet.
markup=markup.replace('<sc-if value="{{hasProduct}}"','<sc-if value="{{compact}}"',1)
markup=markup.replace('style="{{p.chipStyle}}"','class="category-chip" data-category="{{p.key}}" aria-expanded="{{p.open}}" aria-controls="products"')
end=markup.index('</section>',markup.index('class="pcard"'))+len('</section>')
markup=markup[:end]+"""
      <sc-if value="{{showProducts}}">
        <section id="products" aria-labelledby="product-heading">
          <h2 tabindex="-1" id="product-heading">{{categoryName}}</h2>
          <div class="options">
            <sc-for list="{{options}}" as="item">
              <button type="button" onClick="{{item.pick}}" data-product="{{item.product_id}}" aria-pressed="{{item.selected}}"><span>{{item.label}}</span>
                <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M4 12h15m-6-6 6 6-6 6"/></svg>
              </button>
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
              <summary>Add more details <span>{{optionalLabel}}</span></summary>
              """+group.replace('fieldGroups','optionalGroups')+"""
            </details>
          </sc-if>
          """+group.replace('fieldGroups','commentGroups')+markup[b:]
markup=markup.replace('onClick="{{finalize}}"','id="finalize" onClick="{{finalize}}"')
markup=markup.replace('<sc-if value="{{missingText}}"><span', '<sc-if value="{{missingText}}"><span role="alert"')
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
    saved:'',invite:'',supportMsg:'',prefs:{org:'',anonDefault:true},notif:{},team:[],
    reqs:[{id:'first',title:'New quote',code:'Draft 1',view:1,included:{},anon:true}],values:{first:{}},quotes:{}};
''')
# Discard mock fields and sample answers embedded in the design's category icons.
code=re.sub(r', fields: \[.*?\] \}(,?)$',r' }\1',code,flags=re.M)
swap('    const productCards =','    const mkField', '''    const productCards = [];
''')
swap('    const groupDefs =','    const fieldGroups =', '''    const groupDefs = prod ? req.groups : [];
''')
swap('    const spec =','    const recipients =',"    const message = '';\n")
swap('    const authorize =','    const ids =','    const authorize = undefined;\n')
swap('    const logs =','    const freeFeatures','    const logs = [];\n')
swap('    const freeFeatures =','    const NOTIFS =', '''    const freeFeatures = ['Choose products', 'Compare vendors and listed prices', 'Preview a quote request'].map(text => ({text}));
    const entShort = [{title:'Team purchases',text:'Ask about shared purchasing and approval options.'}];
''')
swap('    const faq =','    return {\n      railOpen:', '''    const faq = [
      ['How do I compare prices?', 'Choose a product and complete the required details to see available prices. Ask in chat to check the latest price.'],
      ['Will vendors receive my request?', 'No. You can select vendors and preview the request without contacting anyone.'],
      ['Does TrialAgents place orders?', 'No. You choose what to buy and order directly from the vendor.']
    ].map(x => ({q:x[0],a:x[1]}));

''')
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
code=code.replace("productName + ' · ' + (required.length - missing.length) + ' of ' + required.length + ' required'", "(required.length - missing.length) + ' of ' + required.length + ' required fields completed'")
code=code.replace("code:'Draft 1'","code:'Quote 1'").replace("code: 'Draft '","code: 'Quote '")
code=code.replace("Product & specification","Product details").replace("After the specification is final","After you confirm the details")
code=code.replace("Track replies after sending","No requests sent").replace("aria: 'Ask ' + v.name + ' for a quote'","aria: 'Select ' + v.name")
code=code.replace("name: t[0], icon: t[1]", "name: ({Logs:'Activity',App:'Preferences'})[t[0]]||t[0], icon: t[1]")
code=code.replace("Email the request owner when a vendor sends a quote.","When a vendor replies with a price.")
code=code.replace("Vendors wait for your answer before quoting.","When a vendor needs more details.")
css='''<style>
#view :is(button,.hd-btn),#view button span{font-family:Inter,system-ui,sans-serif!important;font-size:14px!important}
#view .rise,.step.on::after,.dot.cur::before,.link .fill,.flowline{animation:none!important}
#view .hd-btn{white-space:nowrap}
.vendor-actions{position:sticky;top:0;z-index:4;display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:white;border-block:1px solid #e1e6ec;padding:12px 20px;box-shadow:0 4px 10px #17263808}
#selection,.vendor-hint{font-size:14px;color:#425469}
.vendor-hint{margin:12px 20px}
#review{margin-left:auto}
.recipient{max-width:100%;overflow-wrap:anywhere}
.more-wrap{display:inline-flex;align-items:center}
div:has(>.more-wrap){position:relative}
#more{border:0;border-radius:20px;padding:6px 12px;color:#124c39;background:#e5f4ec;font-weight:600}
#vendor-tip{position:absolute;z-index:6;left:0;top:100%;width:min(100%,400px);max-height:min(34vh,260px);overflow:auto;overscroll-behavior:contain;background:#14251e;color:white;white-space:pre-line;overflow-wrap:anywhere;border-radius:10px;padding:14px 18px;line-height:1.75;box-shadow:0 8px 24px #17263836}
#request-copy{overflow-wrap:anywhere}
body:has(#anonymous){overflow:hidden}
@media(max-width:650px){
 .vendor-actions{padding:10px 12px;gap:8px}
 #review{width:100%;justify-content:center;white-space:normal}
 header>div:last-child{flex-wrap:wrap;gap:5px!important}
 #view .hd-btn{padding:6px 8px}
 #view .hd-btn svg{display:none}
}

#products{background:#fff;border:1px solid #d4dce4;border-radius:12px;margin:0 0 16px;padding:16px 20px 20px;scroll-margin-top:16px}
#product-heading{margin:0 0 14px;font-size:16px;font-weight:600;letter-spacing:-.24px;outline:none}
.category-chip{display:inline-flex;align-items:center;gap:7px;padding:7px 12px;border-radius:7px;font-size:14px;background:white;color:#33445a;border:1px solid #ced7e1}
.category-chip[aria-pressed=false]:hover:enabled{border-color:#36a16d;background:#f0faf4}
.category-chip[aria-pressed=true]{background:#0d1110;color:#91d7a4;border-color:#0d1110}
.options{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}
.options button{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:56px;padding:14px 16px;text-align:left;background:#edf5f0;color:#15382c;border:0;border-radius:10px;font-size:14px;font-weight:600;line-height:1.35;overflow-wrap:anywhere;transition:background-color .15s,color .15s}
.options svg{flex:none;color:inherit;transition:transform .15s}
.options button:is(:hover,:focus-visible){background:#235b46;color:white}
.options button:is(:hover,:focus-visible) svg{transform:translateX(3px)}
.options button:is(:active,[aria-pressed=true]){background:#123d2e;color:white}
.multi{position:relative;max-width:560px}
.multi button.inp{background:white;text-align:left;display:flex;justify-content:space-between;align-items:center;gap:12px;line-height:1.35}
.multi button.empty{color:#536478}
.multi button.inp:after{content:'';flex:none;width:6px;height:6px;margin-right:3px;border:solid currentColor;border-width:0 1.5px 1.5px 0;transform:rotate(45deg) translateY(-2px)}
.multi button[aria-expanded=true]:after{transform:rotate(225deg)}
.multi button[aria-expanded=true]{border-color:#14644e;box-shadow:0 0 0 3px #14905f1a}
.multi-panel{position:absolute;z-index:5;top:calc(100% + 5px);width:100%;border:1px solid #d4dce4;padding:5px;border-radius:10px;box-shadow:0 10px 24px #17263820;background:white;max-height:min(275px,45vh);overflow-y:auto;overscroll-behavior:contain}
.multi-panel.above{top:auto;bottom:calc(100% - 23px)}
.multi-panel label{padding:10px 8px;display:flex;align-items:center;gap:10px;cursor:pointer;font-size:14px;border-radius:6px}
.multi-panel label:is(:hover,:focus-within){background:#edf5f0}
.multi-panel label:has(:checked){background:#e2f2e9;color:#154f38}
.multi-panel input{accent-color:#14644e;width:16px;height:16px;flex-shrink:0;margin:0}
#extras{border-top:1px solid #d4dce4}
#extras summary{display:flex;align-items:center;gap:10px;padding:17px 20px;font-size:15px;cursor:pointer;font-weight:600;color:#11573e;background:#f0f8f3}
#extras summary span{margin-left:auto;font-size:13px;font-weight:500}
#extras summary:hover{background:#e5f5eb}
#extras summary::-webkit-details-marker{display:none}
#extras summary:before{content:"+";display:grid;place-items:center;flex:none;width:26px;height:26px;border-radius:50%;background:#14644e;color:white;font-size:19px;font-weight:400}
#extras[open] summary:before{content:"−"}
#extras .field-group{background:#fcfefd}
@media(prefers-reduced-motion:reduce){.options button,.options svg{transition:none!important;transform:none!important}}
.field-group textarea{min-height:94px;resize:vertical;line-height:1.5}
.field-group label{min-width:0}
.field-group select{background:#fff}
.field-group .inp{min-width:0}
#quotes-rail{min-height:calc(100vh - 78px)}
@media(max-width:1110px){.shell:has(#quotes-rail) .categories{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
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
 .categories{grid-template-columns:repeat(2,minmax(0,1fr))!important}
}
@media(max-width:740px){
 .options{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
 .options button{padding:10px;gap:5px;font-size:13px;min-height:50px}
 .options svg{width:15px}
 #products{padding:14px}
 .category-chip{padding:7px 9px;gap:5px;font-size:13px}
 #extras summary{padding:14px;gap:7px;font-size:14px}
 #extras summary span{font-size:12px}
}
@media(max-width:620px){
 header{flex-wrap:wrap;height:auto!important;padding:14px!important}header>div:last-child{margin-left:0!important}main{padding-top:22px!important}
 .shell .categories,.shell:has(#quotes-rail) .categories{grid-template-columns:minmax(0,1fr)!important}
 .field-group{padding:18px 16px!important}
}
</style>'''
js=(src/'shared/browser.js').read_text(encoding='utf8').replace('/* CANVAS */',code)
(runtime/'index.html').write_text(head+css+'</head><body><template id="canvas">'+markup+'</template><div id="view"></div><script>'+js+'</script></body></html>',encoding='utf8')


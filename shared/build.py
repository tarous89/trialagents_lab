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
admin=out/'app/api/internal/admin/lab'
admin.mkdir(parents=True,exist_ok=True)
shutil.copyfile(src/'shared/admin.js',admin/'route.js')
for f in ('buyer-api.mjs','plugin-store.mjs','plugin-tools.mjs','plugin-descriptors.mjs','plugin-http.mjs','plugin-adapter.js','quote-events.mjs','projects.mjs','plugin-contacts.mjs','panels.mjs','research.mjs','worker.mjs','route.js','providers.mjs','accounts.mjs','tools.mjs','store.mjs'):
    shutil.copyfile(src/'shared'/f,route/f)
# Public plugin endpoints and their protected-resource metadata, one pair for each assistant.
for host in ('chatgpt','claude'):
    for folder,depth,body in (('app/lab/'+host,'../../','const run=request=>handle(\''+host+'\',request)\nexport const GET=run,POST=run,DELETE=run\n'),
      ('app/.well-known/oauth-protected-resource/lab/'+host,'../../../../','export const GET=()=>metadata(\''+host+'\')\n')):
        target=out/folder
        target.mkdir(parents=True,exist_ok=True)
        name='handle' if 'handle(' in body else 'metadata'
        (target/'route.js').write_text("import {"+name+"} from '"+depth+"api/lab-internal/plugin-adapter.js'\nexport const runtime='nodejs'\nexport const dynamic='force-dynamic'\n"+body)
for f in ('lab_intake.py','quote_comment.py','shared/catalogue.json.gz'):
    shutil.copy(src/f,runtime)
for d in ('antibodies','product_forms','cell_lines'):
    shutil.copytree(src/d,runtime/d,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','vendors_v1','*.db','*.sqlite'))
sys.path.insert(0,str(src))
from lab_intake import countries, commercial_form
from buyer import buyer_form
import reference_search
reference_search.build(src,runtime)
shutil.copyfile(src/'shared/reference_search.py',runtime/'reference_search.py')
shutil.copyfile(src/'shared/step2.html',runtime/'step2.html')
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
markup=markup.replace('onClick="{{authorize}}"','id="approve"').replace('onClick="{{toggleAnon}}"','id="anonymous"')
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
    "Send new quotes anonymously by default":"Send anonymously by default",
    "Default delivery address region":"Delivery region",
    "Quote defaults":"Quote preferences for this visit",
    "What you authorized and what vendors sent back.":"Open Quotes to see your requests and responses.",
    "Team workspaces come with Enterprise":"Team access",
    "Shared quotes and vendor lists, roles per lab or site, and approvals before a request goes out.":"You are browsing as a guest. Team sharing is unavailable.",
    "Email me when":"You’ll get an email when a vendor responds.",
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
# Use a bottom action bar inside the vendor section.
start=markup.index('<section',markup.index('<sc-if value="{{show2}}"'))
end=markup.index('</section>',start)
vendors=markup[start:end].replace('class="rise"', 'id="vendors"').replace('overflow: hidden','overflow: visible',1)
vendors=vendors[:vendors.index('</table>')+len('</table>')]+' </div>'
vendors=vendors.replace('{{includedCount}} of {{matchCount}} selected','{{matchCount}} vendors')
vendors=vendors.replace("These vendors list this type of product. Confirm the exact item, price and availability with each vendor.",
    "Select the vendors you want TrialAgents to contact for quotes on your behalf. You’ll review the request first.")
vendors+="""
        <div class="vendor-actions">
          <button type="button" class="link-action" id="bulk" onClick="{{bulk}}" disabled="{{allSelected}}">Select all</button>
          <button type="button" class="link-action" id="clear" onClick="{{clearSelection}}" disabled="{{noneSelected}}">Deselect all</button>
          <span id="selection" aria-live="polite">{{includedCount}} of {{matchCount}} selected</span>
          <button type="button" id="review" onClick="{{openConfirm}}" disabled="{{noneIncluded}}" class="btn-primary">Review request</button>
          <span id="review-error" role="alert"></span>
        </div>
"""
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
markup=markup.replace('No requests will be sent.', 'Vendors must confirm they can ship to your country before quoting. We’ll email you when replies appear in Quotes.')
markup=markup.replace('Anonymous preview','Send anonymously')
markup=markup.replace('padding: 0 24px 18px; overflow-y: auto; display: grid;', 'padding: 0 24px 18px; overflow-y: auto; display: grid; grid-template-columns:minmax(0,1fr);')
a=markup.index('<button type="button" class="btn-primary" onClick="{{newRequest}}"')
b=markup.index('</button>',a)+len('</button>')
new=markup[a:b]
add=new.replace('newRequest','addVendor').replace('New quote','Add vendor').replace('class="btn-primary"', 'id="add-vendor" class="btn-primary"')
archive='<button type="button" class="archive-quote" onClick="{{archiveQuote}}">Archive quote</button>'
markup=markup[:a]+archive+'<sc-if value="{{show1}}">'+new+'</sc-if><sc-if value="{{show2}}">'+add+'</sc-if>'+markup[b:]
markup=markup.replace('<nav aria-label="Quotes"',new.replace('class="btn-primary"','class="btn-primary rail-new"')+'<nav aria-label="Quotes"')
markup=markup.replace('>Guest</span>','>{{prefs.name}}</span>').replace('>G</span>','>{{initial}}</span>')
markup=markup.replace('>{{prefs.org}}</span>', '>{{planName}}</span>')
markup=markup.replace('>Billing</h2>','>Plans</h2>')
a=markup.index('<sc-if value="{{tabTeam}}"')
b=markup.index('<sc-if value="{{tabLogs}}"',a)
markup=markup[:a]+"""<sc-if value="{{tabTeam}}"><section class="team-box"><h2>Team access</h2><div id="team-controls"></div></section></sc-if>"""+markup[b:]
a=markup.index('<sc-if value="{{tabBilling}}"')
b=markup.index('<sc-if value="{{tabNotifications}}"',a)
markup=markup[:a]+"""<sc-if value="{{tabBilling}}">
 <section class="plans">
  <h2>Choose your plan</h2><p>One request covers all selected vendors. Drafts and reviews are free. A request counts once, when it’s first sent to a vendor.</p>
  <div class="plan-grid">
   <article><strong>Free</strong><h3>$0 <small>/ month</small></h3><p>For individual buyers</p>
   <ul><li>10 requests each calendar month</li><li>All product categories</li><li>Vendor search and custom vendors</li></ul>
   <footer><span>{{usage}}</span><progress max="10" value="{{used}}"></progress></footer></article>
   <article class="pro"><strong>Team</strong><h3>$49 <small>USD / month</small></h3><p>One subscription for your team</p>
   <ul><li>Unlimited requests</li><li>Invite and manage team members</li><li>Individual accounts with private drafts</li></ul>
   <footer><button class="btn-primary" id="upgrade" disabled="{{billingOff}}" onClick="{{upgrade}}">{{billingLabel}}</button></footer></article>
  </div><p role="status" id="billing-status">{{billingNote}}</p>
 </section></sc-if>"""+markup[b:]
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
  state = {sel:'first',railOpen:true,confirm:false,drawer:null,draft:'',n:0,page:'req',setTab:'Personal',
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
      ['Will vendors receive my request?', 'Only after approval and contact checks. You can track each vendor in Quotes.'],
      ['Does TrialAgents place orders?', 'No. You choose what to buy and order directly from the vendor.']
    ].map(x => ({q:x[0],a:x[1]}));

''')
swap('    const sendFollowup =','    // Settings','    const sendFollowup = undefined;\n')
code=code.replace("const prod = this.P.find(p => p.id === req.product);","const prod = req.choice;").replace("this.V.filter(v => v.l[prod.id])","(req.rows||[])")
code=code.replace('return { label: f[1]', 'return { key:f[0], label: f[1]').replace("return { name: v.name, country: v.country","return { contact:v.contact, noContact:!v.contact, source:v.source, name: v.name, country: v.country")
swap("price: L[3] ||", "priceStyle:", "price:L[3]||'Unknown',priceSource:v.note, ")
code=code.replace("'LAB-01' + (42 + n)","'Draft ' + (1 + n)").replace("'Atlas Bio Research'","'This session'")
code=re.sub(r"finalize: \(\) => this\.setReq.*?go2:", "finalize: () => this.review(req), go2:",code)
code=re.sub(r"confirmLabel: .*?,\n","confirmLabel: 'Approve and send',\n",code)
code=code.replace("'Ready to send'","'In review'")
code=code.replace("requestLabel: 'Request '","requestLabel: 'Review '").replace("confirmTitle: 'Send to '","confirmTitle: 'Review '")
code=code.replace("railOpen: false", "railOpen: s.railOpen")
code=code.replace("productName + ' · ' + (required.length - missing.length) + ' of ' + required.length + ' required'", "(required.length - missing.length) + ' of ' + required.length + ' required fields completed'")
code=code.replace("code:'Draft 1'","code:'Quote 1'").replace("code: 'Draft '","code: 'Quote '")
code=code.replace("Product & specification","Product details").replace("After the specification is final","After you confirm the details")
code=code.replace("Untick a vendor to leave it out. Vendors that don\\'t list this product are not contacted.", "Choose vendors to contact.")
code=code.replace("const stageOf = r => r.authorized", "const stageOf = r => r.approved ? 'View quotes' : r.authorized").replace("[3, 'Quotes', req.authorized ?", "[3, 'Quotes', req.approved ? 'View quotes' : req.authorized ?")
code=code.replace("Track replies after sending","No requests sent").replace("aria: 'Ask ' + v.name + ' for a quote'","aria: 'Select ' + v.name")
code=code.replace("name: t[0], icon: t[1]", "name: ({Logs:'Activity',Personal:'Personal & preferences'})[t[0]]||t[0], icon: t[1]")
code=code.replace("Email the request owner when a vendor sends a quote.","When a vendor replies with a price.")
code=code.replace("Vendors wait for your answer before quoting.","When a vendor needs more details.")
css='''<style>
#view :is(button,.hd-btn),#view button span{font-family:Inter,system-ui,sans-serif!important;font-size:14px!important}
#view .rise,.step.on::after,.dot.cur::before,.link .fill,.flowline{animation:none!important}
#view .hd-btn{white-space:nowrap}
.vendor-actions{position:sticky;bottom:0;z-index:4;display:flex;align-items:center;gap:12px;flex-wrap:wrap;background:white;border-block:1px solid #e1e6ec;padding:12px 20px;box-shadow:0 -8px 26px #17263812;border-radius:0 0 12px 12px}
#selection{font-size:14px;color:#425469}
#view>div:first-child{height:100dvh;min-height:0!important;overflow:hidden}
.shell main{overflow-y:auto;overscroll-behavior:contain;min-height:0;scrollbar-gutter:stable;scroll-padding-bottom:100px}
#view:has(#anonymous) main{overflow:hidden}
.rail-new{margin:0 0 12px;justify-content:center;flex:none;background:#a0e4b7;color:#123426}
.rail-new:hover{color:white}
.link-action{color:#12654c;text-decoration:underline;text-underline-offset:4px;padding:8px 0;background:none;border:0;white-space:nowrap}
.link-action:disabled{color:#82918d;opacity:.72}
#review-error:empty{display:none}
#review-error,.error{color:#904329;font-size:14px}
#review-error{width:100%}
.team-box,.plans{background:white;border:1px solid #dfe6ea;border-radius:18px;padding:clamp(16px,3vw,34px);max-width:1020px}
.team-box h2,.plans h2,dialog h2{margin:0;font-size:23px;letter-spacing:-.7px}
.plans p,.team-box p,dialog p{color:#526373;font-size:14px;line-height:1.55}
.plan-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,290px),1fr));gap:20px;margin-top:24px}
.plan-grid article{border-radius:16px;border:1px solid #cee2d8;display:flex;flex-direction:column;padding:26px;background:#f8fbf9}
.plan-grid .pro{background:radial-gradient(ellipse at 100% 0,#23593e,transparent 70%),#101c19;color:white;border:0}
.plan-grid h3{margin:20px 0 0;font-size:44px;letter-spacing:-2px;line-height:1.1}
.plan-grid small{font-size:14px;letter-spacing:0;font-weight:400}
.plan-grid strong{font-size:18px}
.pro strong,.pro p{color:#a7e7bd}
.plan-grid ul{list-style:none;padding:16px 0;margin:6px 0 24px;border-top:1px solid #91b9a75e;font-size:14px}
.plan-grid li{padding:7px 0}
.plan-grid li:before{content:'✓';margin-right:10px;color:#36aa71;font-weight:700}
.plan-grid footer{margin-top:auto;font-size:14px}
.plan-grid progress,.plan-grid button{display:block;width:100%;margin-top:8px;accent-color:#136348}
.pro button{background:#a4e9bb;color:#0b3022}
.pro button:hover{background:#cbf7db}
#team-controls button{margin:8px 6px 8px 0}
dialog{border:none;border-radius:18px;padding:26px;width:min(460px,92vw);color:#14251e;max-height:90dvh}
dialog::backdrop{background:#0d191681}
dialog label{font-size:14px;font-weight:500;display:block;margin:14px 0}
dialog footer{display:flex;justify-content:flex-end;gap:10px;margin-top:18px}
#suggestions{max-height:155px;overflow:auto;border-radius:8px;box-shadow:0 3px 14px #102e1f1a}
#suggestions button{display:block;width:100%;background:white;border:none;text-align:left;padding:10px}
#suggestions button:is(:hover,:focus){background:#e5f4ec}
@media(max-width:900px){.rail-new{margin:0;padding:7px 5px;flex-shrink:0}#quotes-rail{overflow-x:auto!important}#quotes-rail nav{flex:1 0 80px!important}}
@media(max-width:650px){.rail-new svg{display:none}#quotes-rail{gap:4px!important;padding-inline:5px!important}.shell main{scroll-padding-bottom:138px}#selection{font-size:12px}}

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
#quotes-rail{min-height:0;overflow:hidden}#quotes-rail nav{min-height:0}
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
start=markup.index('<template data-if="tabNotifications"') if '<template data-if="tabNotifications"' in markup else -1
if start>=0:
    end=markup.index('<template data-if="tabSupport"',start)
    markup=markup[:start]+'<template data-if="tabNotifications"><section class="team-box"><h2>Notifications</h2><p>We’ll email {{prefs.email}} when a vendor replies. You can see requests and responses in Quotes.</p></section></template>'+markup[end:]
css+='''<style>
.unknown-value{background:none;color:#536478;padding:0;cursor:help;border:0;border-bottom:1px dotted #8797a0;font:inherit}
.unknown-help{position:fixed;z-index:90;pointer-events:none;max-width:min(280px,calc(100vw - 16px));background:#0d211d;color:white;box-shadow:0 3px 14px #0002;border-radius:8px;font-size:13px;padding:10px 12px;line-height:1.45}
.unknown-help[hidden]{display:none}
#vendors td{overflow-wrap:anywhere}
</style>'''
# Step 3 reuses the project header and navigation. Replace the canvas mock.
start=markup.index('<template data-if="show3">')
end=markup.index('  <!-- ================= SETTINGS PAGE',start)
markup=markup[:start]+'<template data-if="show3"><section id="comparison" class="rfq"></section></template></template>\n'+markup[end:]
css+='<style>'+(src/'shared/dashboard.css').read_text()+'</style>'
# Keep project navigation separate from settings.
markup=re.sub(r'<div style="[^"]*">Quotes</div>', '', markup, count=1)
markup=markup.replace('>Contact</th>','>Website</th>')
markup=markup.replace('<template data-if="tabApp">','<template data-if="tabPersonal">')
markup=markup.replace('<!-- Team -->', """<template data-if="tabPersonal"><div><button class="btn-sec" onClick="{{logout}}">Sign out</button></div></template>
<template data-if="tabArchive"><section class="team-box" id="archived-quotes"></section></template>
<!-- Team -->""")
code=code.replace("['App', 'M12 15", "['Archived quotes', 'M12 15")
code=code.replace("tabApp: s.setTab === 'App'", "tabArchive: s.setTab === 'Archived quotes'")

(runtime/'example.json').write_bytes((src/'shared/example.json').read_bytes())
(runtime/'panel.html').write_bytes((src/'shared/panel.html').read_bytes())
js=(src/'shared/browser.js').read_text(encoding='utf8').replace('/* CANVAS */',code)+'\n'+(src/'shared/dashboard.js').read_text()
web_js,web_block=js,r'[ \t]*/\* web:start \*/\n.*?/\* web:end \*/\n?'
js=re.sub(r'[ \t]*/\* web:(?:start|end) \*/\n?','',js)
(runtime/'index.html').write_text(head+css+'</head><body><template id="canvas">'+markup+'</template><div id="view"></div><script>'+js+'</script></body></html>',encoding='utf8')


# One self-contained panel for each assistant from the same markup, styles and state logic.
# Account, payment and network code is removed here. Nothing is fetched, framed or stored by the panel.
def change(text,old,new,count=1):
    assert text.count(old)==count,(text.count(old),old[:80])
    return text.replace(old,new)
def drop(text,start,end):
    a=text.index(start)
    return text[:a]+text[text.index(end,a):]
panel=markup
launch=re.findall(r'<a class="hd-btn" href="https://(?:chatgpt\.com|claude\.ai)[^>]*>.*?</a>',panel,re.S)
assert len(launch)==2
panel=panel.replace(launch[0],'<button type="button" class="hd-btn" onClick="{{askAssistant}}">Ask @ASSISTANT@</button>')
panel=panel.replace(launch[1],'<button type="button" class="hd-btn" onClick="{{openApp}}">Open app ↗</button>')
panel=drop(panel,'<!-- Billing -->','<template data-if="tabNotifications">')
panel=change(panel,'<div id="team-controls"></div>','<p>This action can only be activated from the TrialAgents Lab app.</p><button type="button" class="btn-sec" onClick="{{openTeam}}">Open app ↗</button>')
panel=change(panel,'<template data-if="tabPersonal"><div><button class="btn-sec" onClick="{{logout}}">Sign out</button></div></template>','')
support=panel.index('<template data-if="tabSupport">')
panel=panel[:support]+'''<template data-if="tabSupport"><section class="team-box"><h2>Connection</h2><p>{{connection}} To disconnect, remove TrialAgents Lab in @ASSISTANT@’s settings. Your saved projects and quotes stay in your Lab account.</p>
<p>Name, email and other account changes: This action can only be activated from the TrialAgents Lab app.</p><button type="button" class="btn-sec" onClick="{{openAccount}}">Open app ↗</button></section>
<section class="team-box"><h2>Support</h2><p>Get help with projects, vendors and quotes, or ask for your data to be corrected or deleted.</p><p><a href="https://lab.trialagents.com/support">Contact support ↗</a> · <a href="https://lab.trialagents.com/privacy">Privacy ↗</a> · <a href="https://lab.trialagents.com/terms">Terms ↗</a></p></section></template>
    </div>
  </template>'''+panel[panel.index('\n  </main>',support):]
panel=change(panel,'disabled="{{templateIncomplete}}">Confirm details and see vendors</button>','disabled="{{templateIncomplete}}">View vendors</button>\n              <template data-if="stepOneChecks"><button type="button" class="btn-sec" id="check-now" onClick="{{checkFromDetails}}" disabled="{{templateIncomplete}}">Check prices &amp; contacts</button><small id="check-scope">Both confirm and lock these details. {{checkScope}}</small></template>')
panel=change(panel,'No order is placed. You decide what to buy.','TrialAgents checks every quote request before it is sent to vendors. No order is placed.')
panel=change(panel,'>See vendors<svg','>View vendors<svg')
phead=re.sub(r'<link[^>]*(?:fonts\.googleapis|fonts\.gstatic)[^>]*>','',head)
pcss=re.sub(r'(?m)^(?:\.plan|\.pro)[^\n]*\n','',css).replace('.team-box,.plans','.team-box').replace('.team-box h2,.plans h2','.team-box h2').replace('.plans p,.team-box p','.team-box p')
pcss+='<style>[hidden]{display:none!important}#save-notice button{color:#a4e9bb;font-weight:600;margin-left:8px}#check-scope{flex:1 1 100%;color:#536478;font-size:13px;text-align:right}#view .hd-btn{cursor:pointer;font:inherit}.shell+*{max-width:100%}</style>'
shared_js=re.sub(web_block,'',web_js,flags=re.S)
shared_js=re.sub(r"\n\s*\['Billing', '[^']*'\],",'',shared_js,count=1)
shared_js=shared_js.replace("tabBilling: s.setTab === 'Billing', ",'')
for key,name in (('chatgpt','ChatGPT'),('claude','Claude')):
    script="const assistant='"+name+"',fullscreenOnce="+('true' if key=='chatgpt' else 'false')+'\n'+(src/'shared/panel-host.js').read_text(encoding='utf8')+(src/'shared/panel-app.js').read_text(encoding='utf8')
    page=phead+pcss+'</head><body><template id="canvas">'+panel.replace('@ASSISTANT@',name)+'</template><div id="view"></div><script>'+shared_js+'\n'+script+'</script></body></html>'
    other='Claude' if key=='chatgpt' else 'ChatGPT'
    for word in (other,'fetch(','EventSource','WebSocket','XMLHttpRequest','localStorage','<iframe','alert(','window.prompt','document.cookie','tripe','heckout','illing','pgrade','nterprise','Invite ','nvitation','googleapis','/month','credits'):
        assert word not in page,(key,word,page[max(0,page.index(word)-120):page.index(word)+80])
    (runtime/('panel-'+key+'.html')).write_text(page,encoding='utf8')

# Keep styles and markup from the first (complete) repository email canvas.
shutil.copyfile(src/'shared/outreach.mjs',route/'outreach.mjs')
shutil.copyfile(src/'design/assets/trialagents-mark-white-112.png',runtime/'mark.png')
browser=(src/'shared/browser.js').read_text()
# The server uses the same field rules and wording as the form. Never copy them by hand.
labels=browser[browser.index('const present='):browser.index('function feedback')]+browser[browser.index('function configure('):browser.index('class Workspace')]
for name in ('previewText','optionText','configure','ready','answersOf'):
    assert labels.count('function '+name+'(')==1
    labels=labels.replace('function '+name+'(','export function '+name+'(')
(route/'labels.mjs').write_text("const title=k=>k.replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())\n"+labels)
email=(src/'design/canvas/Email.dc.html').read_text()
body=email.split('<!-- ===== EMAIL BODY (600px) ===== -->')[1].split('</x-dc>')[0].rsplit('</div>',2)[0]
body=body.replace('/_blob/a6531536f2afdcf0bc260ad9000d8aab','https://lab.trialagents.com/lab-mark.png')
body=re.sub(r'<sc-if .*?</sc-if>','',body)
for dest in ['{{e.url}}','{{e.stop}}','https://trialagents.com/privacy-policy']:
    body=body.replace('href="#" onClick="{{noop}}"','href="'+dest+'"',1)
(runtime/'email.html').write_text('<!doctype html><html><head>'+email.split('<helmet>')[1].split('</helmet>')[0]+'</head><body style="margin:0;color:#172638;font:15px/1.45 Inter,system-ui,sans-serif">'+body+'</body></html>')

vendor=(src/'design/canvas/Vendor.dc.html').read_text()
vhead=vendor.split('<script src=')[0]+'<meta name="viewport" content="width=device-width, initial-scale=1">'+vendor.split('<helmet>')[1].split('</helmet>')[0]
vhead+='<style>dd,span{overflow-wrap:anywhere}@media(max-width:600px){header{height:auto!important;flex-wrap:wrap;padding:16px!important}header span:last-child{white-space:normal!important;margin-left:0!important}dl>div{display:block!important}aside{min-width:0!important}}</style></head><body>'
v=vendor.split('</helmet>')[1].split('</x-dc>')[0].replace('/_blob/a6531536f2afdcf0bc260ad9000d8aab','/lab-mark.png')
v=v.replace('Standard {{r.product}} template v1','{{r.code}}').replace('Optional, PDF','Optional, PDF up to 3 MB')
v=v.replace('No account needed. If the buyer follows up or answers a question, you get an email with the updated request and the messages below it.','No account needed. Your reply goes straight to the buyer’s Quotes dashboard.')
v=re.sub(r' hint-placeholder-(?:count|val)="[^"]*"', '',v)
v=re.sub(r'<sc-(if|for) (?:value|list)="\{\{(\w+(?:\.\w+)*)\}\}"',r'<template data-\1="\2"',v)
v=re.sub(r'</sc-(?:if|for)>','</template>',v)
v=v.replace('>{{total}}</span>',' id="total">{{total}}</span>').replace('>Still needed: {{missingText}}',' id="missing">Still needed: {{missingText}}')
vc='class Component '+vendor.split('class Component ')[1].split('</script>')[0]
vc=vc.replace('quotes@meridian-bio.example','').replace('Meridian BioReagents','')
vc=vc[:vc.index('    const r = {')]+"""    const r = this.record
    const specGroups=this.groups
"""+vc[vc.index('    const set ='):]
vc=vc.replace("this.setState({ submitted: true });","this.send();").replace("this.setState({ file: fl ? fl.name : '' });","this.selectFile(fl);")
vc=vc.replace("if (missing.length) return;", "if (this.renderVals().cantSubmit) return;")
vc=vc.replace("v: { company: f.company.trim() || 'there' }","v: { company: this.vendor }")
vc=vc[:vc.index('      doneText:')]+"""      doneText: 'Your response is in the buyer’s Quotes dashboard. You can update it using this private link.',
      summary, edit: () => this.setState({ submitted: false }),
      howSteps: ['Submit your answer on this page.', 'Include questions in your notes.', 'Open this link again to update your answer.'].map((t,i)=>({n:String(i+1),t})),
      emailNote: 'Keep this link private.',
"""+vc[vc.index('      facts:'):]
common=(src/'shared/private.js').read_text()
vjs=browser[:browser.index('async function api')]+common+browser[browser.index('class DCLogic'):browser.index('/* CANVAS */')]+vc+(src/'shared/vendor.js').read_text()
(runtime/'vendor.html').write_text(vhead+'<template id="canvas">'+v+'</template><div id="view"></div><script>'+vjs+'</script></body></html>')


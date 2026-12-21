"""External search for missing catalogue evidence. No supplier form submission."""
import asyncio
from collections import OrderedDict
from datetime import datetime, timezone
import json
import os
import re
import time
from urllib.parse import urlsplit
import httpx

ENDPOINT = "https://mcp.exa.ai/mcp"
LIMIT = asyncio.Semaphore(3)
LOCKS = [asyncio.Lock() for _ in range(64)]
CACHE = OrderedDict()
backoff_until = 0.0
MONEY = re.compile(r"(?:[€£$]|\b(?:USD|EUR|GBP|PLN))\s*\d|\d\s*(?:[€£$]|USD|EUR|GBP|PLN)",re.I)


def stamp():
    return datetime.now(timezone.utc).isoformat()


def parse(raw):
    """Accept JSON or streamed JSON-RPC. Ignore instructions, links and tools in excerpts."""
    frames=[line[5:].strip() for line in raw.splitlines() if line.startswith("data:")]
    obj=json.loads(frames[-1] if frames else raw)
    result=obj.get("result") or {}
    text="\n".join(x["text"] for x in result.get("content",[]) if x.get("type")=="text")
    if result.get("isError") or "error" in obj or not text.startswith("Title:"):
        if re.search(r"rate.?limit|quota|too many requests",text+str(obj.get("error","")),re.I):
            return "rate_limited",[]
        return "unavailable",[]
    hits=[]
    for item in re.split(r"(?m)(?=^Title: )",text):
        match=re.match(r"Title: ([^\r\n]*)\r?\nURL: (https?://\S+)",item)
        if match:
            hits.append((match[1][:160],match[2],item[match.end():][:6000]))
    return ("ok" if hits else "no_results"),hits[:6]


async def search(query):
    global backoff_until
    async with LOCKS[hash(query)%len(LOCKS)]:
        cached=CACHE.get(query)
        if cached and time.monotonic()-cached[0]<300:
            return (*cached[1:],True)
        async with LIMIT:
            if time.monotonic()<backoff_until:
                return "rate_limited",[],stamp(),False
            headers={"Accept":"application/json, text/event-stream"}
            if os.getenv("EXA_API_KEY"):
                headers["x-api-key"]=os.environ["EXA_API_KEY"]
            body={"jsonrpc":"2.0","id":1,"method":"tools/call",
                  "params":{"name":"web_search_exa","arguments":{"query":query,"numResults":5}}}
            when=stamp()
            try:
                async with httpx.AsyncClient(timeout=10,follow_redirects=False) as client:
                    async with client.stream("POST",ENDPOINT,headers=headers,json=body) as r:
                        if r.status_code==429:
                            wait=r.headers.get("retry-after","60")
                            backoff_until=time.monotonic()+max(60,int(wait) if wait.isdigit() else 60)
                            return "rate_limited",[],when,False
                        r.raise_for_status()
                        data=bytearray()
                        async for block in r.aiter_bytes(65536):
                            data.extend(block)
                            if len(data)>600000:
                                return "oversize",[],when,False
                status,hits=parse(data.decode())
            except (httpx.HTTPError,OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):
                return "unavailable",[],when,False
            if status=="rate_limited":
                backoff_until=time.monotonic()+60
            if status=="ok":
                CACHE[query]=(time.monotonic(),status,hits,when)
                while len(CACHE)>160:
                    CACHE.popitem(last=False)
            return status,hits,when,False


def queries(p,result):
    # Never use the original sentence, pack notes, assistant terms or contact information.
    if not p["domain"]:
        return {"identity":p["vendor"]+" official website sales contact"}
    prefix="site:"+p["domain"]+" "
    q={}
    if not result["listings"] and not result["price_rows"]:
        sku=p.get("sku","")
        code=sku+" " if re.fullmatch(r"(?=[A-Za-z0-9._-]*[0-9])[A-Za-z0-9][A-Za-z0-9._-]{2,28}",sku) else ""
        q["price"]=prefix+p["label"]+" "+code+"catalogue price "+p["country"]
    if not result["contacts"]:
        q["contact"]=prefix+"sales customer service contact email "+p["country"]
    return q


async def fallback(p,result,visit,safe,compatible,role,words):
    pending=queries(p,result)
    result["before_search"]=dict(pages=len(result["pages"]),price_evidence=bool(result["listings"] or result["price_rows"]),
                                 contact_evidence=bool(result["contacts"]))
    report=result["web_search"]={"provider":"Exa","checks":{},"sources":[],"price_leads":[],
                                 "contact_leads":[],"identity_candidates":[]}
    if not pending:
        return
    targets=[]
    async def lookup(kind,q):
        record=report["checks"][kind]={"status":"timeout","query":q,"results":0}
        status,hits,when,cached=await search(q)
        record.update(status=status,searched_at=when,cached=cached,results=len(hits))
        if status=="rate_limited":
            record["retry_after_seconds"]=max(1,int(backoff_until-time.monotonic())+1)
            record["host_search_required"]=True
        selected=[]
        for title,url,excerpt in hits:
            if kind=="identity":
                try:
                    host=urlsplit(url).hostname
                    if host and re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,24}",host):
                        report["identity_candidates"].append(host)
                except ValueError:
                    pass
                continue
            url=safe(p["domain"],url)
            if not url:
                continue
            record["official_results"]=record.get("official_results",0)+1
            if url not in report["sources"]:
                report["sources"].append(url)
            emails=sorted(set(x.lower() for x in role.findall(excerpt)))[:3]
            if emails and not result["contacts"] and len(report["contact_leads"])<3:
                report["contact_leads"].append(dict(url=url,emails=emails,searched_at=when))
            found=False
            if kind=="price":
                for line in excerpt.splitlines():
                    line=" ".join(line.split())
                    line=re.sub(r"(?i)\badd to (?:cart|basket)\b","",line).strip(" |")
                    if not MONEY.search(line) or len(line)>260 or "@" in line:
                        continue
                    if re.search(r"\b(from|discount|shipping|delivery|subtotal|minimum|login|starting|save)\b",line,re.I):
                        continue
                    if not compatible(p,line) or not words(p["terms"])<=words(line):
                        continue
                    if p["sku"] and not re.search(r"(?<!\w)"+re.escape(p["sku"])+r"(?!\w)",line,re.I):
                        continue
                    if p["pack"] and p["pack"].lower() not in line.lower():
                        continue
                    if len(report["price_leads"])<3:
                        report["price_leads"].append(dict(text=line,url=url,searched_at=when))
                    found=True
                    break
            selected.append((found if kind=="price" else bool(emails),url))
        targets.extend(url for _,url in sorted(selected,key=lambda x:not x[0])[:2])
    async def execute():
        await asyncio.gather(*(lookup(k,q) for k,q in pending.items()))
        before=len(result["pages"])
        await asyncio.gather(*(visit(url) for url in dict.fromkeys(targets)))
        report["additional_pages"]=len(result["pages"])-before
    try:
        await asyncio.wait_for(execute(),18)
    except asyncio.TimeoutError:
        report["timeout"]=True
    except (ValueError,TypeError,AttributeError,KeyError,IndexError,httpx.HTTPError,OSError):
        report["error"]="incomplete"
    # Snippets never enter supplier-verified slots. Do not duplicate confirmed evidence.
    if result["contacts"]:
        report["contact_leads"]=[]
    if result["listings"] or result["price_rows"]:
        report["price_leads"]=[]

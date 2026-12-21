"""Public read-only buyer view. No credentials, storage or outbound messaging."""
from pathlib import Path
import json
import re
import threading
import asyncio
import lab_search
import time

from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
import lab_mcp as lab

cache_lock = threading.Lock()
last = (0, None)
capacity = asyncio.Semaphore(5)
headers = {"Cache-Control":"no-store", "X-Content-Type-Options":"nosniff",
           "Referrer-Policy":"no-referrer", "Content-Security-Policy":
           "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}


def public(data, check):
    global last
    action = data["action"]
    if action=="menu":
        return lab.identify("")
    if action=="identify":
        return lab.identify(data["sentence"][:600])
    if action=="live":
        with cache_lock:
            if time.monotonic()-last[0]>60 or last[1] is None:
                last = (time.monotonic(), check())
            return last[1]
    pid=data["pid"]
    if action=="form":
        form=lab.form(pid)
        return dict(scope=form["scope"], fields=form["fields"], kinds=form.get("allowed_subtypes",[]))
    if action=="preview":
        answers=data["answers"]
        if not isinstance(answers,dict) or any(isinstance(v,dict) or
                isinstance(v,list) and any(not isinstance(s,str) for s in v) for v in answers.values()):
            raise ValueError()
        result=lab.prepare(data["sentence"][:600] or pid,pid,answers,country=data["country"])
        draft=result["draft"]
        return {k:draft.get(k) for k in ("status","preview","errors","questions")}
    if action=="vendors":
        offset=int(data.get("offset",0))
        result=lab.shortlist(pid,offset,limit=20)
        rows=result["candidates"]
        if pid=="lab_glove" and data.get("example"):
            rows=[r for r in lab.shortlist(pid,vendor_id="web-gloveclub-co-uk")["candidates"]]
            result["next_offset"]=None
        return dict(rows=[{k:r[k] for k in ("display_name","domain","contact_url","checked_on","vendor_id")}
                          for r in rows], more=result["next_offset"])
    raise ValueError()


async def web(scope, receive, send, check):
    req=Request(scope,receive)
    if req.method=="GET" and req.url.path=="/":
        response=HTMLResponse(Path(__file__).with_name("lab.html").read_text(),headers=headers)
    elif req.method=="POST" and req.url.path=="/lab-api" and req.headers.get("content-type")=="application/json":
        try:
            body=bytearray()
            async for chunk in req.stream():
                body.extend(chunk)
                if len(body)>12000:
                    raise ValueError()
            data=json.loads(body)
            if data.get("action")=="check":
                if capacity.locked():
                    return await JSONResponse({"error":"Busy"},429)(scope,receive,send)
                async with capacity:
                    plan=await run_in_threadpool(lab_search.plan,data["pid"],data["vendor_id"],
                                                 data["country"],data.get("sku",""))
                    result=await lab_search.check(plan)
                response=JSONResponse(result,headers=headers)
            else:
                response=JSONResponse(await run_in_threadpool(public,data,check),headers=headers)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError):
            response=JSONResponse({"error":"Check the item and supplied fields."},400,headers=headers)
    else:
        response=JSONResponse({},405)
    await response(scope,receive,send)

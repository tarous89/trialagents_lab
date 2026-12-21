"""Compatibility transport for existing installations. All logic lives on the shared service."""
import hmac
import os

import httpx
from starlette.requests import Request
from starlette.responses import Response, RedirectResponse

BASE = "https://lab.trialagents.com"


async def service(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            event = await receive()
            if event["type"] == "lifespan.startup":
                await send({"type": "lifespan.startup.complete"})
            elif event["type"] == "lifespan.shutdown":
                await send({"type": "lifespan.shutdown.complete"})
                return
    if scope["type"] != "http":
        return
    req = Request(scope, receive)
    path = scope["path"]
    if path == "/healthz":
        reply = Response("ok")
    elif path == "/" and req.method in {"GET", "HEAD"}:
        reply = RedirectResponse(BASE + "/", 307)
    elif path != "/mcp":
        reply = Response(status_code=404)
    elif len(os.environ.get("LAB_TOKEN", "")) < 40 or not hmac.compare_digest(
        req.headers.get("authorization", "").encode(), ("Bearer " + os.environ["LAB_TOKEN"]).encode()
    ):
        reply = Response(status_code=401)
    elif req.method != "POST":
        reply = Response(status_code=405)
    elif req.headers.get("origin") or req.headers.get("content-type","").split(";")[0] != "application/json":
        reply = Response(status_code=403)
    else:
        body = bytearray()
        async for part in req.stream():
            body.extend(part)
            if len(body) > 16000:
                return await Response(status_code=413)(scope, receive, send)
        headers = {"Authorization": "Bearer " + os.environ["LAB_MCP_TOKEN"], "Content-Type": "application/json"}
        async with httpx.AsyncClient(follow_redirects=False, timeout=20) as client:
            upstream = await client.post(BASE + "/mcp", headers=headers, content=bytes(body))
        reply = Response(upstream.content, status_code=upstream.status_code, media_type="application/json",
                         headers={"Cache-Control": "no-store"})
    await reply(scope, receive, send)


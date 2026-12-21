"""Authenticated, read-only MCP service. No RFQ transport or buyer storage."""
import asyncio
import hmac
import os
import re
import sys
from datetime import datetime, timezone
from decimal import Decimal

import httpx
from lxml import html
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import PlainTextResponse

import lab_mcp as lab
from lab_search import search_vendors, verify_pages

TOKEN = os.environ["LAB_TOKEN"]
if len(TOKEN) < 40:
    raise RuntimeError("Supply a private service token")
HOSTS = ["127.0.0.1:*", "localhost:*"]
if os.getenv("RENDER_EXTERNAL_HOSTNAME"):
    HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
server = FastMCP("TrialAgents Lab", instructions=lab.app.instructions + """
After shortlisting, use search_vendors for each requested product and all relevant pages
until next_offset is null. Inspect web_search.checks on every row. If a check is throttled,
unavailable, incomplete or timed out, automatically run the corresponding query in your
own web search when available. Do not count search snippets as confirmed evidence.
Use the returned vendor-specific searches in host web search
for missing offers, unresolved identities or missing contacts. Check official pages with
verify_pages. Where domains are unresolved, report manual identity review. Report
candidates separately from exact prices and cite dates and source URLs. Do not send.""",
                 stateless_http=True, json_response=True,
                 transport_security=TransportSecuritySettings(
                     enable_dns_rebinding_protection=True, allowed_hosts=HOSTS))
for tool in (lab.identify, lab.form, lab.prepare, lab.shortlist, lab.review_listing, search_vendors, verify_pages):
    server.add_tool(tool)

SHOP = "https://www.gloveclub.co.uk"
PRODUCT = SHOP + "/product/black-powder-free-nitrile-gloves/"
CONTACT = SHOP + "/contact-us/"
SELLER = "web-gloveclub-co-uk"


def read(url):
    with httpx.stream("GET", url, timeout=8, follow_redirects=False) as response:
        response.raise_for_status()
        data = bytearray()
        for block in response.iter_bytes():
            data.extend(block)
            if len(data) > 4000000:
                raise ValueError("Oversized catalogue page")
    return html.fromstring(bytes(data), parser=html.HTMLParser(encoding="utf-8"))


def parse_price(page):
    title = page.find(".//h1")
    if title is None or not re.search(r"Black Nitrile Gloves.*Box of 100", title.text_content(), re.I):
        return None
    if not re.search(r"\bSTBLNPF\b", page.text_content()):
        return None
    prices = set()
    for tr in page.iter("tr"):
        row = " ".join(tr.itertext())
        if not re.search(r"Black Nitrile Gloves.*?Medium\b", row, re.I):
            continue
        if re.search(r"\b(from|bulk|instead|sale)\b", row, re.I):
            continue
        amounts = re.findall(r"£\s*(\d+\.\d{2})\b", row)
        if len(amounts)==2 and re.search(r"Inc\.?\s*VAT", row, re.I):
            prices.add(tuple(amounts))
    if len(prices)!=1:
        return None
    net, gross = prices.pop()
    if Decimal(net)>0 and (Decimal(net)*Decimal("1.20")).quantize(Decimal(".01"))==Decimal(gross):
        return dict(currency="GBP", excluding_vat=net, including_vat=gross)


@server.tool()
def glove_check() -> dict[str, object]:
    """Fetch only the UK Glove Club STBLNPF medium black nitrile box of 100 and sales page."""
    row = lab.shortlist("lab_glove", vendor_id=SELLER)["candidates"][0]
    if row["domain"] != "gloveclub.co.uk" or row["contact_url"] != CONTACT:
        raise ValueError("Review vendor identity")
    result = dict(vendor_id=SELLER, market="GB", family="STBLNPF", size="M", box=100,
                  url=PRODUCT, contact_url=CONTACT, price=None, email=None,
                  eligible_for_dispatch=False, checked_at=datetime.now(timezone.utc).isoformat())
    for url, field in ((PRODUCT,"price"),(CONTACT,"email")):
        try:
            page = read(url)
            if field=="price":
                result[field] = parse_price(page)
            elif row["email"] and row["email"] in page.text_content():
                result[field] = row["email"]
        except (httpx.HTTPError, ValueError) as exc:
            result[field+"_error"] = type(exc).__name__
    return result


mcp_app = server.streamable_http_app()


async def service(scope, receive, send):
    if scope["type"]=="lifespan":
        return await mcp_app(scope,receive,send)
    if scope["type"]=="http" and scope["path"] in ("/", "/lab-api"):
        from lab_web import web
        return await web(scope,receive,send,glove_check)
    if scope["path"]=="/healthz" and scope["method"]=="GET":
        with lab.database() as db:
            db.execute("SELECT vendor_id FROM vendor_search LIMIT 1").fetchone()
        return await PlainTextResponse("ok")(scope,receive,send)
    auth = dict(scope["headers"]).get(b"authorization", b"")
    if not hmac.compare_digest(auth, ("Bearer "+TOKEN).encode()):
        return await PlainTextResponse("Unauthorized",401)(scope,receive,send)
    return await mcp_app(scope,receive,send)


async def smoke():
    base = "http://127.0.0.1:"+os.environ.get("PORT","8000")
    async with httpx.AsyncClient(timeout=35,trust_env=False) as client:
        for i in range(60):
            try:
                if (await client.get(base+"/healthz")).status_code==200:
                    break
            except httpx.ConnectError:
                pass
            await asyncio.sleep(1)
        assert (await client.get(base+"/mcp")).status_code==401
        client.headers["Authorization"]="Bearer "+TOKEN
        async with streamable_http_client(base+"/mcp",http_client=client) as (rx,tx,_):
            async with ClientSession(rx,tx) as session:
                await session.initialize()
                async def call(name,**args):
                    reply=await session.call_tool(name,args)
                    assert not reply.isError, name
                    return reply.structuredContent
                sentence="One box of 100 medium black nitrile laboratory gloves"
                pid,=(await call("identify",sentence=sentence))["matches"]
                assert pid=="lab_glove" and "size" in (await call("form",product_id=pid))["fields"]
                answers=dict(size="M",material="nitrile",preferences=["black"],quantity=1,
                             unit="box",pack_size=100,pack_unit="item")
                quote=await call("prepare",sentence=sentence,product_id=pid,answers=answers,
                                 country="GB",currency="GBP")
                assert quote["draft"]["preview"]["size"]=="M" and not quote["eligible_for_dispatch"]
                row,=(await call("shortlist",product_id=pid,vendor_id=SELLER))["candidates"]
                assert row["email"] and row["contact_url"]==CONTACT
                print("LAB TEST auth intake preview shortlist saved contact PASS",flush=True)
                if "--live" in sys.argv:
                    live=await call("glove_check")
                    print("LAB TEST live",live["price"],"contact match",live["email"]==row["email"],
                          live.get("price_error"),live.get("email_error"),flush=True)
                    assert live["price"] and live["email"]==row["email"]


if __name__=="__main__":
    asyncio.run(smoke())

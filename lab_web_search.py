"""Offline developer adapter. Only the chat host runs web searches."""


async def fallback(p, result, *_):
    checks = {}
    if not result.get("price"):
        checks["price"] = p["search"][0]
    if not result.get("contacts"):
        checks["contact"] = p["search"][1]
    result["web_search"] = {"provider": "chat_session", "checks": checks,
                            "instructions": "Open the official pages and verify each missing field. Never send."}

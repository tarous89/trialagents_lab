"""Read-only, on-demand checks against a caller-supplied reviewed page adapter."""
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

DIGEST = "55afac0070ca03234626f411f080f247b7cf1675f12149fdf1842091462ff06f"
REGIONAL = {"promega.com": "promega.de", "zymoresearch.com": "zymoresearch.de"}


def install(db):
    """Run in the vendor migration transaction. Profiles never confer eligibility."""
    data = Path(__file__).with_name("vendor_data").joinpath("retrieval_profiles.json").read_bytes()
    if sha256(data.replace(b"\r\n", b"\n")).hexdigest() != DIGEST:
        raise ValueError("Unexpected retrieval profiles")
    db.execute("""CREATE TABLE IF NOT EXISTS vendor_retrieval_profile(
        vendor_id TEXT NOT NULL, product_id TEXT NOT NULL, domain TEXT NOT NULL,
        search_pattern TEXT NOT NULL, catalogue_example TEXT, channel TEXT NOT NULL,
        contact_url TEXT, email TEXT, route_source TEXT, note TEXT, checked_on TEXT NOT NULL,
        PRIMARY KEY(vendor_id,product_id),
        FOREIGN KEY(vendor_id,product_id) REFERENCES vendor_products
    ) WITHOUT ROWID""")
    fields = [r[1] for r in db.execute("PRAGMA table_info(vendor_retrieval_profile)")]
    expected = sorted(tuple(row[k] for k in fields) for row in json.loads(data))
    current = [tuple(r) for r in db.execute(
        "SELECT * FROM vendor_retrieval_profile ORDER BY vendor_id, product_id")]
    if current and current != expected:
        raise ValueError("Conflicting retrieval profiles")
    if not current:
        db.executemany("INSERT INTO vendor_retrieval_profile VALUES (?,?,?,?,?,?,?,?,?,?,?)", expected)
    if db.execute("""SELECT 1 FROM vendor_retrieval_profile r LEFT JOIN vendor_products p
        USING(vendor_id,product_id) WHERE p.listed IS NOT 1""").fetchone():
        raise ValueError("Missing catalogue evidence")
    return not current


def tokens(value):
    return set(re.findall(r"\w+(?:\.\d+)?", value.casefold().replace("μ", "u")))


def price(value):
    """Parse one displayed price. Preserve an ambiguous symbol without assuming USD."""
    m = re.fullmatch(r"(?:(EUR|PLN|€|\$)\s*)?(\d+(?:[.,]\d{1,2})?)(?:\s*(EUR|PLN|€|\$))?",
                     value.strip())
    if not m or bool(m[1]) == bool(m[3]):
        return None
    mark = m[1] or m[3]
    amount = Decimal(m[2].replace(",", "."))
    if amount > 0:
        return {"amount": str(amount), "currency": {"€": "EUR", "$": None}.get(mark, mark),
                "display": value}


def lookup(db, vendor_id, product_id, query, provider, *, sku=None, pack=None):
    """Provider receives search text and returns a single scoped observation or None.

    Only pass public catalogue terms. Provider must verify variant and seller, restrict
    network destinations before fetching, bound latency and isolate each offer row.
    """
    row = db.execute("""SELECT domain, search_pattern FROM vendor_retrieval_profile
        JOIN vendor_products USING(vendor_id, product_id)
        WHERE vendor_id=? AND product_id=? AND listed""", (vendor_id, product_id)).fetchone()
    if not row or not tokens(query) or len(query) > 180 or re.search(r'[:\r\n]', query):
        raise ValueError("Unknown profile or invalid public query")
    domain, pattern = row
    try:
        page = provider(pattern.format(query=query))
    except TimeoutError:
        return {"status": "timeout"}
    if not page or page.get("state") != "live":
        return {"status": "unconfirmed"}
    try:
        link = urlsplit(page["url"])
        if (link.scheme != "https" or link.username is not None or link.port not in (443, None)
                or not link.hostname or link.hostname.removeprefix("www.") not in
                (domain, REGIONAL.get(domain))):
            return {"status": "untrusted"}
    except (ValueError, KeyError, TypeError):
        return {"status": "untrusted"}
    title = page.get("title") or ""
    code = page.get("sku") or ""
    size = page.get("pack") or ""
    if (not page.get("variant_checked") or not title or not tokens(query) <= tokens(title+" "+code)
            or (sku and sku.casefold() != code.casefold())
            or (pack and pack.casefold() != size.casefold())):
        return {"status": "review"}
    result = dict(status="matched", url=page["url"], title=title, sku=code, pack=size, price=None)
    offer = page.get("offer")
    if (offer and size.strip() and offer.get("pack") == size and offer.get("sku") == code
            and offer.get("title") == title):
        result["price"] = price(offer.get("display") or "")
    return result

"""One Registry identity across all sellers. Offers are independent, dated observations."""
from datetime import date
import re

from . import registry

STATES = ("unknown", "in_stock", "available_to_order", "production_possible",
          "made_to_order", "backordered", "unavailable", "discontinued")


def install(vendors):
    """Add only the listing layer to an existing unified vendor database."""
    vendors.execute("SELECT member_id, vendor_id FROM vendor_member LIMIT 0")
    vendors.execute(f"""CREATE TABLE IF NOT EXISTS antibody_offer (
        rrid TEXT NOT NULL, vendor_id TEXT NOT NULL REFERENCES vd_vendor(id),
        sku TEXT NOT NULL, pack TEXT NOT NULL, country TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN {STATES}),
        evidence TEXT NOT NULL, checked_on TEXT NOT NULL, expires_on TEXT NOT NULL,
        PRIMARY KEY(rrid, country, vendor_id, sku, pack, checked_on),
        CHECK(expires_on >= checked_on)
    ) WITHOUT ROWID""")


def record(refs, vendors, *, rrid, vendor_id, sku, pack, country, status, evidence,
           checked_on, expires_on):
    """Record a reviewed seller observation. Caller owns the transaction."""
    if not all(isinstance(s, str) and s.strip() for s in (sku, pack, evidence)):
        raise ValueError("Missing SKU, pack or evidence")
    if status not in STATES or not re.fullmatch("[A-Z]{2}", country):
        raise ValueError("Invalid availability or territory")
    if date.fromisoformat(checked_on) > date.fromisoformat(expires_on):
        raise ValueError("Invalid evidence dates")
    rrid = registry._identifier(rrid)
    if not refs.execute("SELECT 1 FROM ab_reference WHERE rrid=?", (rrid,)).fetchone():
        raise ValueError("Unknown Registry identity")
    seller = vendors.execute("SELECT vendor_id FROM vendor_member WHERE member_id=?", (vendor_id,)).fetchone()
    if not seller:
        raise ValueError("Unknown seller")
    vendors.execute("""INSERT INTO antibody_offer
        (rrid,country,vendor_id,sku,pack,status,evidence,checked_on,expires_on)
        VALUES (?,?,?,?,?,?,?,?,?)""",
        (rrid, country, seller[0], sku.strip(), pack.strip(), status, evidence, checked_on, expires_on))


def product(refs, vendors, rrid, country, *, today=None):
    """Return one identity and all applicable listing states. Never assert eligibility."""
    rrid = registry._identifier(rrid)
    references = registry.references(refs, rrid=rrid)
    if not references:
        return None
    offers = []
    if vendors is not None and vendors.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='antibody_offer'").fetchone():
        day = (today or date.today()).isoformat()
        cursor = vendors.execute("""
            WITH dated AS (
                SELECT *, row_number() OVER (
                    PARTITION BY vendor_id, sku, pack ORDER BY checked_on DESC
                ) AS position
                FROM antibody_offer WHERE rrid=? AND country=? AND checked_on<=?
            )
            SELECT vendor_id, sku, pack, country, checked_on, expires_on, evidence,
                   CASE WHEN expires_on < ? THEN 'unknown' ELSE status END AS status
            FROM dated WHERE position=1 ORDER BY vendor_id,sku,pack""", (rrid, country, day, day))
        names = [col[0] for col in cursor.description]
        offers = [dict(zip(names, row)) for row in cursor]
    return {"rrid": rrid, "references": references, "offers": offers,
            "categories": sorted({row["status"] for row in offers}) or ["unknown"]}

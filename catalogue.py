"""Public product evidence. One additional source per canonical vendor and product."""
import json

DATE = "2026-12-20"


def rows(seed):
    vendors = sorted((i, label, i, "lead") for i, label in seed["organizations"].items())
    if not all(i.startswith("web-") and name.strip() for i, name, *_ in vendors):
        raise ValueError("Invalid catalogue identities")
    evidence = sorted((i, p, status, url, term, checked[0] if checked else DATE)
                      for i, url, status, terms, *checked in seed["pages"] for p, term in terms.items())
    if not {i for i, *_ in vendors} <= {i for i, *_ in evidence}:
        raise ValueError("Unlinked discovery record")
    return vendors, evidence


def install(db, schema, data):
    if not db.in_transaction:
        raise ValueError("Use the product migration transaction")
    vendors, evidence = rows(json.loads(data))
    for stmt in schema.decode().split(";"):
        if stmt.strip():
            db.execute(stmt)
    db.executemany("INSERT INTO vd_vendor VALUES (?,?,?,?)", vendors)
    db.executemany("INSERT INTO catalogue_evidence VALUES (?,?,?,?,?,?)", evidence)
    # The caller reconciles the previous rollup before adding this evidence.
    db.execute("""INSERT INTO vendor_products SELECT * FROM product_rollup WHERE true
        ON CONFLICT(vendor_id,product_id) DO UPDATE SET listed=excluded.listed,
        sources=excluded.sources""")


def validate(db, data, extra=()):
    vendors, evidence = rows(json.loads(data))
    if sorted(map(tuple, db.execute("SELECT * FROM vd_vendor WHERE id LIKE 'web-%'"))) != vendors:
        raise ValueError("Unexpected catalogue organizations")
    if sorted(map(tuple, db.execute("SELECT * FROM catalogue_evidence"))) != sorted(evidence + list(extra)):
        raise ValueError("Unexpected catalogue evidence")
    if db.execute("""SELECT 1 FROM catalogue_evidence e JOIN vendor_identity v
                  ON v.member_id=e.vendor_id LIMIT 1""").fetchone():
        raise ValueError("Catalogue contains an unresolved alias")
    if db.execute("""SELECT 1 FROM catalogue_evidence e LEFT JOIN vendor_products p
                  USING(vendor_id,product_id) WHERE p.vendor_id IS NULL
                  OR (e.basis='published' AND NOT p.listed) LIMIT 1""").fetchone():
        raise ValueError("Unindexed catalogue entry")

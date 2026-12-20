"""Reconcile the second screening cohort against the pinned first catalogue."""
from hashlib import sha256
import json

DATE = "2026-12-20"


def additions(data):
    old, new, *_ = data["alias"]
    return sorted((new if v == old else v, p, b, u, t, DATE)
                  for v, p, b, u, t in data["observations"])


def audit(data, cohort):
    if sha256("\n".join(sorted(cohort)).encode()).hexdigest() != data["cohort_sha256"]:
        raise ValueError("Unexpected second-pass population")
    domains = data["domains"]
    candidates = set(data["title_candidates"])
    if not (set(domains) | candidates) <= cohort:
        raise ValueError("Outside discovery cohort")
    outcomes = {}
    for vendor, _, basis, *_ in data["observations"]:
        if vendor not in domains:
            raise ValueError("No supplier domain")
        if vendor not in outcomes or basis == "published":
            outcomes[vendor] = "listed" if basis == "published" else "lead"
    outcomes[data["alias"][0]] = "merged"
    return sorted((v, int(v in candidates), domains.get(v), outcomes.get(v, "unknown"))
                  for v in cohort)


def install(db, raw):
    data = json.loads(raw)
    cohort = {r[0] for r in db.execute("SELECT vendor_id FROM vendors EXCEPT SELECT vendor_id FROM vendor_products")}
    db.execute("""CREATE TABLE discovery_pass2(
        member_id TEXT PRIMARY KEY REFERENCES vd_vendor(id), title_candidate INTEGER NOT NULL,
        searched_domain TEXT, outcome TEXT NOT NULL) WITHOUT ROWID""")
    db.executemany("INSERT INTO discovery_pass2 VALUES (?,?,?,?)", audit(data, cohort))
    old, new, *_ = data["alias"]
    db.execute("INSERT INTO vendor_identity VALUES (?,?,?,?)", data["alias"])
    db.execute("UPDATE category_lead_evidence SET vendor_id=? WHERE vendor_id=?", (new, old))
    db.executemany("INSERT INTO catalogue_evidence VALUES (?,?,?,?,?,?)", additions(data))
    db.execute("""INSERT INTO vendor_products SELECT * FROM product_rollup WHERE true
        ON CONFLICT(vendor_id,product_id) DO UPDATE SET listed=excluded.listed,
        sources=excluded.sources""")


def validate(db, raw):
    data = json.loads(raw)
    rows = sorted(map(tuple, db.execute("SELECT * FROM discovery_pass2")))
    if rows != audit(data, {r[0] for r in rows}):
        raise ValueError("Unexpected screening outcomes")
    if not db.execute("SELECT 1 FROM vendor_identity WHERE member_id=? AND vendor_id=? AND reason=? AND url=?",
                      data["alias"]).fetchone():
        raise ValueError("Missing discovery alias")
    return additions(data)

"""Frozen search evidence for non-pilot vendors. No dispatch or network access."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from urllib.parse import urlsplit

DATA = Path(__file__).with_name("vendor_data") / "enrichment"
DIGEST = "7da0d828eed6073129100bd1e10220efd4f05c9aa99ce8cb2caa5671aafd3f3b"
DATE = "2026-12-20"
FIELDS = ("vendor_id", "identity_basis", "domain", "identity_source", "catalogue_example",
          "email", "email_kind", "email_source", "route_kind", "route_url",
          "entity_candidate", "entity_source", "role_hint", "role_source",
          "location_hint", "location_source", "distribution_url")


def _seed():
    files = [(DATA / f"{n:02d}.jsonl").read_bytes().replace(b"\r\n", b"\n")
             for n in range(1, 21)]
    if sha256(b"\0".join(files)).hexdigest() != DIGEST:
        raise ValueError("Unexpected search evidence digest")
    rows = []
    for batch, data in enumerate(files, 1):
        lines = data.splitlines()
        if len(lines) != (31 if batch == 20 else 50):
            raise ValueError("Incomplete search batch")
        for line in lines:
            values = [v or None for v in json.loads(line)]
            if len(values) != len(FIELDS):
                raise ValueError("Incomplete vendor evidence")
            domain = values[2]
            for k in (3, 4, 7, 9, 11, 13, 15, 16):
                if not values[k]:
                    continue
                link = urlsplit(values[k])
                if link.scheme not in ("http", "https") or not link.hostname or link.username:
                    raise ValueError("Invalid source URL")
                if domain and not ("." + link.hostname).endswith("." + domain):
                    raise ValueError("Unrelated vendor evidence")
            rows.append((*values, batch, DATE))
    return sorted(rows)


def install(db):
    """Call after pilot profiles in the existing atomic vendor migration."""
    if not db.in_transaction:
        raise ValueError("Use the vendor migration transaction")
    expected = _seed()
    db.execute("""CREATE TABLE IF NOT EXISTS vendor_enrichment(
        vendor_id TEXT PRIMARY KEY REFERENCES vd_vendor(id), identity_basis TEXT NOT NULL,
        domain TEXT, identity_source TEXT NOT NULL, catalogue_example TEXT,
        email TEXT, email_kind TEXT, email_source TEXT, route_kind TEXT, route_url TEXT,
        entity_candidate TEXT, entity_source TEXT, role_hint TEXT, role_source TEXT,
        location_hint TEXT, location_source TEXT, distribution_url TEXT,
        batch INTEGER NOT NULL CHECK(batch BETWEEN 1 AND 20), checked_on TEXT NOT NULL,
        CHECK((domain IS NULL) = (identity_basis='unresolved')),
        CHECK((email IS NULL) = (email_source IS NULL)),
        CHECK((route_kind IS NULL) = (route_url IS NULL)),
        CHECK(domain IS NOT NULL OR (email IS NULL AND route_url IS NULL))
    ) WITHOUT ROWID""")
    current = [tuple(r) for r in db.execute("SELECT * FROM vendor_enrichment ORDER BY vendor_id")]
    if current and current != expected:
        raise ValueError("Search profiles differ from frozen release")
    if not current:
        db.executemany("INSERT INTO vendor_enrichment VALUES (" + ",".join("?" * 19) + ")",
                       expected)
    ids = {r[0] for r in db.execute("""SELECT vendor_id FROM vendor_products WHERE listed
                                     EXCEPT SELECT vendor_id FROM vendor_retrieval_profile""")}
    if ids != {r[0] for r in expected}:
        raise ValueError("Search cohort overlaps pilot or differs from listed vendors")
    db.execute("""CREATE VIEW IF NOT EXISTS vendor_search AS
        WITH profiles AS (
          SELECT vendor_id, domain, identity_basis FROM vendor_enrichment
          UNION ALL SELECT vendor_id, domain, 'pilot' FROM vendor_retrieval_profile
        )
        SELECT vendor_id, product_id, domain, 'site:' || domain || ' {query}' AS search_pattern,
               identity_basis
        FROM profiles JOIN vendor_products USING(vendor_id)
        WHERE listed AND domain IS NOT NULL""")
    return not current


def export(db, stream):
    """Export a single row per search vendor. Keep lead-only products out of the list."""
    labels = {}
    for vendor, product in db.execute("""SELECT vendor_id,label FROM vendor_products
            JOIN products USING(product_id) WHERE listed ORDER BY vendor_id,label"""):
        labels.setdefault(vendor, []).append(product)
    writer = csv.writer(stream)
    writer.writerow(["Batch", "Vendor ID", "Vendor", "Listed products", "Search pattern",
                     *[f.replace("_", " ").capitalize() for f in FIELDS[1:]], "Checked on"])
    for row in db.execute("""SELECT v.display_name,e.* FROM vendor_enrichment e
                             JOIN vendors v USING(vendor_id) ORDER BY batch,vendor_id"""):
        name, vendor, _, domain = row[:4]
        writer.writerow([row[-2], vendor, name, " | ".join(labels[vendor]),
                         f"site:{domain} {{query}}" if domain else "", *row[2:-2], row[-1]])


if __name__ == "__main__":
    conn = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)
    with open(sys.argv[2], "w", encoding="utf-8-sig", newline="") as output:
        export(conn, output)
    conn.close()

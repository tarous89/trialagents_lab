"""Install offline evidence and rank reviewed routes. No network or messaging."""
import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import sqlite3

import product_index
import vendor_products
import vendor_coverage

from . import selectscience

SEED = Path(__file__).with_name("vendors_v1")
VERSION = "2026-12-20.1"
FILES = ("schema.sql", "vendors.json", "evidence.json", "profiles.json",
         "delivery.json", "distribution.json")
DIGEST = "1c497167fd10a2fb359f5b239549e37fc468e32809ae859d48190fc29d8ba603"


def install(db):
    """Upgrade source tables first, then the shared product index."""
    changed = _install_base(db)
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='vd_ss_release'").fetchone():
        return vendor_products.install(db) or changed
    return changed


def _install_base(db):
    """Install once in an empty DB or alongside the pinned catalog. Never replace live rows."""
    data = [(SEED / name).read_bytes().replace(b"\r\n", b"\n") for name in FILES]
    checksum = hashlib.sha256(b"\0".join(data)).hexdigest()
    if checksum != DIGEST:
        raise ValueError("Unexpected dictionary checksum")
    if db.in_transaction:
        raise ValueError("Use a separate connection for installation")
    db.execute("PRAGMA foreign_keys=ON")
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "vd_release" in tables:
        if [tuple(r) for r in db.execute("SELECT version,digest FROM vd_release")] != [(VERSION, checksum)]:
            raise ValueError("Incompatible vendor release. Build a fresh snapshot.")
        expanded = "vd_ss_release" in tables
        check(db, tables, expanded=expanded)
        if expanded:
            return False
        with db:
            db.execute("BEGIN IMMEDIATE")
            selectscience.extend(db)
            check(db, tables)
        return True
    try:
        db.executescript("BEGIN IMMEDIATE;\n" + data[0].decode())
        for batch in data[1:]:
            for table, records in json.loads(batch).items():
                name = "vd_" + table
                fields = [r[1] for r in db.execute(f"PRAGMA table_info({name})")]
                if fields != records["columns"]:
                    raise ValueError(f"Wrong fields in {name}")
                params = ",".join("?" * len(fields))
                db.executemany(f"INSERT INTO {name} VALUES ({params})", records["rows"])
        db.execute("INSERT INTO vd_release VALUES (?,?,?)", (VERSION, VERSION[:10], checksum))
        selectscience.extend(db)
        check(db, tables)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return True


def check(db, tables, *, expanded=True):
    if expanded:
        selectscience.validate(db)
    if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("Database integrity check failed")
    covered = vendor_coverage.active(db)
    for table, total in (("vd_vendor", 4292 if expanded else 500), ("vd_provider", 281), ("vd_route", 340),
                         ("vd_policy", 103), ("vd_profile", 4209 if expanded else 361)):
        if covered:
            total += {"vd_vendor": 897, "vd_profile": 192}.get(table, 0)
        if table == "vd_vendor" and "catalogue_evidence" in tables:
            version = db.execute("SELECT version FROM product_index_release").fetchone()[0]
            total += product_index.CATALOGUE_COUNTS.get(version, 308)
        if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != total:
            raise ValueError(f"Unexpected {table} count")
    if "catalog_provider" in tables:
        indexed = {r[0] for r in db.execute("SELECT provider_id FROM catalog_provider")}
        mapped = {r[0] for r in db.execute("SELECT provider_id FROM vd_provider WHERE origin='Cellosaurus'")}
        if indexed != mapped:
            raise ValueError("Cellosaurus provider set differs from this release")


@dataclass(frozen=True)
class Review:
    """One current, server-owned route decision per source and seller, per immutable item scope."""
    scope: str  # includes tenant, item/service, format, destination, use, timing and buyer eligibility
    country: str
    source: str
    seller: str
    recipient: str  # verified legal recipient id, never a user-supplied address
    evidence: str
    checked: date
    expires: date
    shipping: str = "unknown"
    verified: bool = False  # all independent eligibility checks incl. territory and channel
    required_seller: str | None = None  # None means unresolved, "" means no mandate
    route_id: int | None = None  # required for any intermediary


def shortlist(db, reviews, *, scope, country, today, limit=100):
    """One item. Rank only current reviewed sellers. This never approves or sends."""
    if type(limit) is not int or limit < 1:
        raise ValueError("A positive shortlist size is required")
    if not scope.strip() or not db.execute("SELECT 1 FROM vd_country WHERE code=?", (country,)).fetchone():
        return []
    # Consolidate reviewed supplier identities, keeping policy and route checks
    # on the precise source and seller IDs. A brand never inherits approval.
    entries = {v: (group, tier) for v, group, tier in db.execute("""
        SELECT m.member_id,v.review_group,p.tier
        FROM vendor_member m JOIN vd_vendor v ON v.id=m.vendor_id
        JOIN vd_priority p ON p.id=m.member_id""")}
    routes = {(rid, src, seller): role for rid, src, seller, role in db.execute("""
        SELECT id,source_id,seller_id,relationship FROM vd_route r
        WHERE relationship!='service_only' AND (
            NOT EXISTS (SELECT 1 FROM vd_route_country c WHERE c.route_id=r.id)
            OR EXISTS (SELECT 1 FROM vd_route_country c WHERE c.route_id=r.id AND c.country=?)
        )""", (country,))}
    mandatory = {v for v, in db.execute("""
        SELECT p.vendor_id FROM vd_policy p JOIN vd_policy_country c ON p.id=c.policy_id
        WHERE p.channel='required' AND c.country=?""", (country,))}
    guarded, applicable = set(), {}
    for rid, src, cc in db.execute("""
        SELECT DISTINCT route_id,source_id,country FROM vd_route_guard g
        JOIN vd_route r ON r.id=g.route_id WHERE r.relationship='required'"""):
        guarded.add(rid)
        if cc == country:
            applicable.setdefault(src, set()).add(rid)
    required, decisions = {}, {}
    for r in reviews:
        if (r.scope, r.country) != (scope, country) or r.source not in entries:
            continue
        if not (r.checked <= today <= r.expires):
            continue
        group = entries[r.source][0]
        required.setdefault(group, set()).add(r.required_seller)
        decisions.setdefault((r.source, r.seller), set()).add(r)
    ranked = []
    for (src, seller), facts in decisions.items():
        group, tier = entries[src]
        if len(facts) != 1 or seller not in entries or required[group] not in ({""}, {seller}):
            continue
        r = next(iter(facts))
        if (r.shipping != "confirmed" or r.verified is not True
                or not r.evidence.strip() or not r.recipient.strip()):
            continue
        if src in applicable and r.route_id not in applicable[src]:
            continue
        if r.route_id in guarded and r.route_id not in applicable.get(src, ()):
            continue
        if src == seller:
            if r.route_id is not None or r.required_seller or src in mandatory:
                continue
        else:
            role = routes.get((r.route_id, src, seller))
            if not role or (role == "required" and r.required_seller != seller):
                continue
        ranked.append(((tier, group, src != seller, entries[seller][1], src, seller), r))
    result, groups, recipients, sellers = [], set(), set(), set()
    for (_, group, *_), r in sorted(ranked, key=lambda x: x[0]):
        if group in groups or r.recipient in recipients or r.seller in sellers:
            continue
        groups.add(group)
        recipients.add(r.recipient)
        sellers.add(r.seller)
        result.append(r)
        if len(result) == limit:
            break
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    import os
    if os.getenv("LAB_BUILD_SQLITE") == "bundled":
        import pysqlite3 as sqlite3
    print("Building vendor snapshot with SQLite", sqlite3.sqlite_version)
    with closing(sqlite3.connect(args.database)) as db:
        print("Installed" if install(db) else "Already installed", product_index.VERSION)
        print("Records by review tier", list(db.execute(
            "SELECT tier,count(*) FROM vd_priority GROUP BY tier ORDER BY tier")))
        print("Distinct listed cell suppliers", db.execute("SELECT count(*) FROM cell_suppliers").fetchone()[0])

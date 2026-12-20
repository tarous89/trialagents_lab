"""Install reviewed directory additions, then optionally attach private Registry credits."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import unicodedata

DATA = Path(__file__).with_name("vendor_data")
DATE = "2026-12-20"
VERSION = DATE + ".2"
DIGEST = "3c85897a9713f0324274986e76201ed472ac73d413818f76291184dcb593c435"
REGISTRY = "https://www.antibodyregistry.org/download"
LABEL_DIGEST = "ca88f309467d05f6c7ae7a7da0d2409a63a40092001e11cb771156e46a7868f5"


def active(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='coverage_release'").fetchone())


def alias(db, member, name):
    key = ''.join(c for c in unicodedata.normalize("NFKD", name.casefold()) if c.isalnum())
    db.execute("INSERT OR IGNORE INTO vd_alias VALUES (?,?,?)", (member, name, key))


def extend(db):
    """Use the caller's transaction so all evidence and crosswalks advance together."""
    if not db.in_transaction:
        raise ValueError("Coverage migration needs an explicit transaction")
    sql, rows = [(DATA / name).read_bytes().replace(b"\r\n", b"\n")
                 for name in ("coverage.sql", "coverage.json")]
    if sha256(sql + b"\0" + rows).hexdigest() != DIGEST:
        raise ValueError("Unexpected coverage snapshot")
    if active(db):
        validate(db)
        return False

    data = json.loads(rows)
    # Preserve pre-merge lineage, even when a restored label now maps to a listed ID.
    baseline = {k: (v, listed) for k, v, listed in db.execute("""
        SELECT p.provider_id,m.vendor_id,s.vendor_id IS NOT NULL
        FROM vd_provider p JOIN vendor_member m ON p.vendor_id=m.member_id
        LEFT JOIN cell_suppliers s ON m.vendor_id=s.vendor_id WHERE origin='Cellosaurus'""")}
    if len(baseline) != 225 or len({v for v, listed in baseline.values() if not listed}) != 131:
        raise ValueError("Unexpected provider baseline")
    db.execute("DROP VIEW vendor_directory")
    for stmt in sql.decode().split(";"):
        if stmt.strip():
            db.execute(stmt)
    db.executemany("INSERT INTO cellosaurus_coverage VALUES (?,?,?,?,?,?)",
                   (r + list(baseline[r[0]]) for r in data["providers"]))
    db.executemany("INSERT INTO cellosaurus_archive VALUES (?,?)", data["archive"])
    db.executemany("INSERT INTO vd_vendor VALUES (?,?,?,'lead')",
                   ((i, name, i) for i, name in data["leads"]))
    db.executemany("INSERT INTO vendor_identity VALUES (?,?,?,?)", data["merges"])
    prefix = "https://www.scientist.com/sponsor/"
    db.executemany("INSERT INTO scientist_profile VALUES (?,?,'prior',?)",
                   ((url.removeprefix(prefix), i, url) for i, url in db.execute("""
                   SELECT vendor_id,url FROM vd_profile p JOIN vd_evidence e
                   ON e.id=p.evidence_id WHERE source='Scientist.com'""")))
    db.executemany("INSERT INTO scientist_profile VALUES (?,?,?,?)", data["sponsors"])
    for slug, member, _, _ in data["sponsors"]:
        eid = db.execute("INSERT INTO vd_evidence(source,url,checked_on) VALUES('Scientist.com',?,?)",
                         (prefix + slug, DATE)).lastrowid
        db.execute("INSERT INTO vd_profile VALUES (?,?)", (member, eid))
        alias(db, member, slug.replace("-", " "))

    for member, detail in db.execute("""SELECT member_id,detail FROM vendor_product_evidence
                                      WHERE basis='registry' AND product_code='antibody'"""):
        label, count = detail.rsplit(" / ", 1)
        db.execute("INSERT INTO registry_label VALUES (?,?,?,'prior')",
                   (label, int(count.split()[0]), member))
    db.executemany("INSERT INTO registry_label VALUES (?,?,?,?)", data["registry"])
    for label, count, member, _ in data["registry"]:
        alias(db, member, label)
        db.execute("""INSERT INTO vendor_product_evidence
                      VALUES (?,'antibody','registry',?,?,?)""",
                   (member, REGISTRY, f"{label} / {count} references", DATE))
    db.executemany("INSERT INTO vendor_product_evidence VALUES (?,?,?,?,?,?)",
                   (row + [DATE] for row in data["evidence"]))
    db.execute("INSERT INTO coverage_release VALUES (?,?)", (VERSION, DIGEST))
    validate(db)
    return True


def validate(db):
    if list(map(tuple, db.execute("SELECT * FROM coverage_release"))) != [(VERSION, DIGEST)]:
        raise ValueError("Unsupported vendor coverage")
    indexed = bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='product_index_release'").fetchone())
    indexed = int(indexed) + int(bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='discovery_pass2'").fetchone()))
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='vendor_web_screen'").fetchone():
        indexed += 4
    for query, n in (
        ("SELECT count(*) FROM vendor_directory WHERE vendor_id NOT LIKE 'web-%'", 5147 - indexed),
        ("SELECT count(*) FROM cellosaurus_archive", 34),
        ("SELECT count(*) FROM cellosaurus_coverage", 225),
        ("SELECT count(*) FROM scientist_profile", 275),
        ("SELECT count(*) FROM registry_label WHERE member_id IS NOT NULL", 917),
        ("SELECT count(*) FROM cell_catalogue WHERE restored", 131),
        ("SELECT count(*) FROM vendor_identity", 42 + indexed),
        ("SELECT count(*) FROM vendor_product_evidence WHERE basis='registry'", 917),
    ):
        if db.execute(query).fetchone()[0] != n:
            raise ValueError("Incomplete coverage: " + query)
    if db.execute("""SELECT 1 FROM scientist_profile s WHERE NOT EXISTS (
         SELECT 1 FROM vd_profile p JOIN vd_evidence e ON p.evidence_id=e.id
         WHERE e.source='Scientist.com' AND p.vendor_id=s.member_id AND
         e.url='https://www.scientist.com/sponsor/'||s.slug)""").fetchone():
        raise ValueError("Missing Scientist.com profile")
    if db.execute("SELECT 1 FROM registry_label WHERE member_id IS NULL").fetchone():
        check_labels(db.execute("SELECT label,reference_count FROM registry_label"))


def check_labels(rows):
    counts = dict(rows)
    digest = sha256(json.dumps(counts, sort_keys=True).encode()).hexdigest()
    if digest != LABEL_DIGEST:
        raise ValueError("Registry labels differ from the 20 December export")
    return counts


def attach_credits(db, registry):
    """Local only. Personal, publication and ambiguous labels never create supplier records."""
    with closing(sqlite3.connect(Path(registry).resolve().as_uri() + "?mode=ro", uri=True)) as refs:
        counts = check_labels(refs.execute("SELECT vendor,count(*) FROM ab_reference GROUP BY vendor"))
    with db:
        db.execute("BEGIN IMMEDIATE")
        validate(db)
        for label, n in db.execute("SELECT label,reference_count FROM registry_label"):
            if counts.pop(label, None) != n:
                raise ValueError("Inconsistent source counts")
        for label, n in counts.items():
            basis = "citation" if re.search(r"\b(?:19|20)\d\d\b|\bet al\b|\bPMID\b", label, re.I) else "unresolved"
            db.execute("INSERT INTO registry_label VALUES (?,?,NULL,?)", (label,n,basis))
        validate(db)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("registry", type=Path)
    args = parser.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=rw", uri=True)) as conn:
        attach_credits(conn, args.registry)

"""Offline product index. Categories group products for selection and reporting only."""
from hashlib import sha256
import json
from pathlib import Path

DATA = Path(__file__).with_name("vendor_data")
FILES = ("products.sql", "products.json", "product_review.jsonl", "registry_roles.jsonl")
VERSION = "2026-12-20.3"
DIGEST = "3d5aa8ee7c8a57195342d302345007a9c5b7563408fb0dd60c68b87a06646ed3"
BROAD = {"antibody": "antibodies", "dna": "dna", "rna": "rna", "peptide": "peptides"}
ALIAS = ("aborg-198fbc938ae22b2b", "ss-jackson-immunoresearch-laboratories-inc",
         "Jackson ImmunoResearch Labs is the abbreviated Registry name for Jackson ImmunoResearch Laboratories Inc.",
         "https://www.selectscience.net/company/jackson-immunoresearch-laboratories-inc")


def listed_vendors(db, product_id):
    """Return canonical directory IDs. Unknown IDs and category IDs return no rows."""
    return [row[0] for row in db.execute("""SELECT vendor_id FROM vendor_products
           WHERE product_id=? AND listed=1 ORDER BY vendor_id""", (product_id,))]


def menu(db):
    """Return the product picker, including products with no documented suppliers."""
    return [dict(zip(("category_id","category","product_id","product"), row))
            for row in db.execute("""SELECT c.category_id,c.label,p.product_id,p.label
                FROM product_categories c JOIN products p USING(category_id)
                ORDER BY c.position,p.position""")]


def _populate(db, taxonomy, decisions, signals):
    for rank, (category, (label, products)) in enumerate(taxonomy.items()):
        db.execute("INSERT INTO product_categories VALUES (?,?,?)", (category,label,rank))
        db.executemany("INSERT INTO products VALUES (?,?,?,?)",
                       ((code,name,category,n) for n,(code,name) in enumerate(products.items())))
    db.execute("INSERT INTO vendor_identity VALUES (?,?,?,?)", ALIAS)
    # No seller listings, authorizations or territorial evidence are rewritten.
    db.executemany("INSERT INTO registry_role_signal VALUES (?,?,?)", signals)
    assign = {}
    for member, old, basis, url, codes in decisions:
        key = (member, old, basis, url)
        if key in assign or not codes or any(k not in taxonomy[BROAD[old]][1] for k in codes):
            raise ValueError("Invalid reviewed product mapping")
        assign[key] = codes

    for vendor,member,code,basis,url,detail,day in db.execute("""
        SELECT m.vendor_id,e.member_id,e.product_code,e.basis,e.url,e.detail,e.checked_on
        FROM vendor_product_evidence e JOIN vendor_member m USING(member_id)"""):
        key = (member,code,basis,url)
        codes = assign.pop(key, []) if code in BROAD else [code]
        if codes:
            db.executemany("INSERT OR IGNORE INTO product_assignments VALUES (?,?,?,?,?)",
                           ((*key,product) for product in codes))
        else:
            db.execute("INSERT INTO category_lead_evidence VALUES (?,?,?,?,?,?,?)",
                       (vendor,BROAD[code],member,basis,url,detail,day))
    if assign:
        raise ValueError("Product review references missing evidence")
    # Provider labels preserve discovery. They cannot establish a specific type of cell.
    db.execute("""INSERT INTO category_lead_evidence
        SELECT m.vendor_id,'cells',m.member_id,'provider','https://www.cellosaurus.org/',
            c.provider_id||' / '||c.structured_refs||' structured, '||c.web_refs||' web references',
            (SELECT checked_on FROM vendor_product_release)
        FROM cellosaurus_coverage c JOIN vd_provider p USING(provider_id)
        JOIN vendor_member m ON m.member_id=p.vendor_id""")
    db.execute("INSERT INTO vendor_products SELECT * FROM product_rollup")
    db.execute("INSERT INTO product_index_release VALUES (?,?)", (VERSION, DIGEST))


def _validate(db, taxonomy):
    if list(map(tuple, db.execute("SELECT * FROM product_index_release"))) != [(VERSION,DIGEST)]:
        raise ValueError("Unexpected product index release")
    expected = [(cid, label, pid, name) for cid,(label,items) in taxonomy.items()
                for pid,name in items.items()]
    if [tuple(row.values()) for row in menu(db)] != expected:
        raise ValueError("Unexpected product menu")
    if not db.execute("SELECT 1 FROM vendor_identity WHERE member_id=? AND vendor_id=?", ALIAS[:2]).fetchone():
        raise ValueError("Missing Registry alias")
    for left,right in (("vendor_products","product_rollup"), ("product_rollup","vendor_products")):
        if db.execute(f"SELECT * FROM {left} EXCEPT SELECT * FROM {right} LIMIT 1").fetchone():
            raise ValueError("Inconsistent product index")
    if db.execute("""SELECT 1 FROM category_lead_evidence e JOIN vendor_member m USING(member_id)
                     WHERE e.vendor_id!=m.vendor_id LIMIT 1""").fetchone():
        raise ValueError("Category lead points to a different organization")
    if db.execute("""SELECT count(*) FROM product_evidence WHERE basis='registry'""").fetchone()[0] != 54:
        raise ValueError("Incomplete antibody role data")
    for table, count in (("product_categories", 9), ("product_assignments", 539),
                         ("category_lead_evidence", 1226), ("vendor_products", 516)):
        if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != count:
            raise ValueError(f"Incomplete index in {table}")
    # An unclassified source must still be traceable in the category queue.
    if db.execute("""SELECT 1 FROM vendor_product_evidence e JOIN vendor_member m USING(member_id) WHERE NOT EXISTS (
          SELECT 1 FROM product_assignments a WHERE a.member_id=e.member_id AND
          a.product_code=e.product_code AND a.basis=e.basis AND a.url=e.url)
          AND NOT EXISTS (SELECT 1 FROM category_lead_evidence c
          WHERE m.vendor_id=c.vendor_id
          AND c.member_id=e.member_id AND c.basis=e.basis AND c.url=e.url AND
          c.detail=e.detail AND c.checked_on=e.checked_on AND c.category_id=CASE e.product_code
          WHEN 'antibody' THEN 'antibodies' WHEN 'peptide' THEN 'peptides'
          ELSE e.product_code END) LIMIT 1""").fetchone():
        raise ValueError("Unaccounted source evidence")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("Invalid product index links")


def install(db):
    """Called under vendor_products.install's upgrade transaction."""
    if not db.in_transaction:
        raise ValueError("Product migration needs an explicit transaction")
    data = [(DATA / name).read_bytes().replace(b"\r\n", b"\n") for name in FILES]
    if sha256(b"\0".join(data)).hexdigest() != DIGEST:
        raise ValueError("Unexpected product index checksum")
    schema, menu_json, reviews, roles = data
    taxonomy = json.loads(menu_json)
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='product_index_release'").fetchone()
    if not exists:
        for stmt in schema.decode().split(";"):
            if stmt.strip():
                db.execute(stmt)
        _populate(db,taxonomy,map(json.loads,reviews.splitlines()),map(json.loads,roles.splitlines()))
    _validate(db,taxonomy)
    return not exists

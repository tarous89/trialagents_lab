"""Offline product index. Categories group products for selection and reporting only."""
from hashlib import sha256
import json
import catalogue
import discovery2
import web_screen
import re
import unicodedata
from pathlib import Path

DATA = Path(__file__).with_name("vendor_data")
FILES = ("products.sql", "products.json", "product_review.jsonl", "registry_roles.jsonl",
         "product_terms.json", "product_terms.sql", "catalogue.sql", "catalogue.json", "discovery2.json",
         "web_screen_1.jsonl", "web_screen_2.jsonl", "web_evidence.json", "directory_01.json", "directory_02.json", "directory_03.json", "directory_04.json", "directory_05.json", "directory_06.json", "directory_07.json", "directory_08.json", "directory_09.json", "directory_10.json")
FIRST_PASS = ("2026-12-20.5", "1947c43f718a7ef3b53e634bf2d2a5a72a1861a8b55e99c7f75726641c5a1000")
SECOND_PASS = ("2026-12-20.6", "ff31e7572b7c94053864db4c0456244d7a7376980deed30cf9d3dfabdcbfd5f4")
SCREEN_PASS = ("2026-12-20.7", "d4d83303d1e116de3379b5ad8b78819cce5e982692760c6c76108ee61f363b7d")
DIRECTORY_HISTORY = {
    ("2026-12-20.16", "6410586a1160f26e12613962de53dfa2097bc46417ebde737be0f5c78a8adb99"): (2907, 9),
    ("2026-12-20.15", "455b6b88ef414868576f217f510a396e530c4939378c347d031a792b5e412b83"): (2745, 8),
    ("2026-12-20.14", "f120805879c0f470d45333c01d6069b2fc2436641f5495d38c3199b66ab8f0b2"): (2740, 7),
    ("2026-12-20.13", "4973307c956df9cf5e132a605627e665744f5296a8e3823b563dc2dabe5e054a"): (2696, 6),
    ("2026-12-20.12", "47cbfb5b2ab215250d323e1b0df731ec7edda434e8e3852859874399cc42c698"): (2656, 5),
    ("2026-12-20.11", "57e6ec205c488ee416e0900d3b10f7fd93b040c5c5feed4e1504327807972557"): (2633, 4),
    ("2026-12-20.10", "ea894f688f50bd72f91b5cbfcb63f31e83c9614d251985e68980fe3abae0455e"): (2620, 3),
    ("2026-12-20.9", "61a923636ede42de773ae258f63193fe3385f0d873510bc1f4b07c411868a84a"): (2609, 2),
    ("2026-12-20.8", "be9efc9fa2a46a5fa1aac1bbb96d75e7b917b88d71c8c56bae8145ae061e59ed"): (2594, 1),
}
VERSION = "2026-12-22.17"
CURRENT_PAIRS = 2925
CATALOGUE_COUNTS = {VERSION: 395, "2026-12-20.16": 383, "2026-12-20.15": 383, "2026-12-20.14": 383, "2026-12-20.13": 375, "2026-12-20.12": 365, "2026-12-20.11": 360, "2026-12-20.10": 347, "2026-12-20.9": 337, "2026-12-20.8": 322}
BASE_RELEASE = ("2026-12-20.4", "dbc04177a7b946b62a3721a19d5ebb113a0a09d8f9a4fbc2ea61819cff7baf9b")
PREVIOUS = ("2026-12-20.3", "3d5aa8ee7c8a57195342d302345007a9c5b7563408fb0dd60c68b87a06646ed3")
DIGEST = "f9faf6c60b25c9cc9dd8781e2ee467b8a7dd6564699b9377f004392d686f7cb4"
BROAD = {"antibody": "antibodies", "dna": "dna", "rna": "rna", "peptide": "peptides",
         "enzyme": "enzymes", "assay_kit": "assay_kits", "consumable": "consumables"}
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


def _key(value):
    text = unicodedata.normalize("NFKC", value).casefold()
    return re.sub(r"[\W_]+", " ", text).strip()


def resolve_product(db, value):
    """Normalize an exact product name or alias. Ambiguous phrases stay unresolved."""
    if not isinstance(value, str) or not value.strip():
        return None
    row = db.execute("SELECT product_id FROM product_alias WHERE lookup_key=?", (_key(value),)).fetchone()
    return row[0] if row else None


def _terms(taxonomy, terms):
    categories = {_key(k) for k in BROAD}
    for cid, (label, _) in taxonomy.items():
        categories.update((_key(cid), _key(label)))
    result = {}
    seen = set()
    for _, products in taxonomy.values():
        for code, label in products.items():
            if code in seen or code not in terms:
                raise ValueError(f"Duplicate or undefined product {code}")
            seen.add(code)
            names = [(label, "label")]
            names.extend((a, "alias") for a in terms[code]["aliases"])
            names.append((code, "id"))
            for name, kind in names:
                key = _key(name)
                if not key or key in categories or (key in result and result[key][0] != code):
                    raise ValueError(f"Ambiguous product term {name}")
                result.setdefault(key, (code, name, kind))
    if seen != set(terms):
        raise ValueError("Product scope and menu do not match")
    return result


def _populate(db, taxonomy, decisions, signals, terms, upgrade):
    if upgrade:
        # Only the previous, pinned offline index may be refreshed. Leave identity,
        # source evidence, live seller records and historical product types intact.
        for table in ("vendor_products", "product_assignments", "category_lead_evidence",
                      "registry_role_signal", "product_index_release"):
            db.execute(f"DELETE FROM {table}")
        db.execute("DELETE FROM products WHERE product_id IN ('enzyme','assay_kit','consumable')")
    else:
        db.execute("INSERT INTO vendor_identity VALUES (?,?,?,?)", ALIAS)
    for rank, (category, (label, products)) in enumerate(taxonomy.items()):
        if not upgrade:
            db.execute("INSERT INTO product_categories VALUES (?,?,?)", (category, label, rank))
        db.executemany("""INSERT INTO products VALUES (?,?,?,?)
                          ON CONFLICT(product_id) DO UPDATE SET label=excluded.label,
                          category_id=excluded.category_id, position=excluded.position""",
                       ((code, name, category, n) for n, (code, name) in enumerate(products.items())))
    db.executemany("INSERT INTO product_scope VALUES (?,?)",
                   ((code, item["scope"]) for code, item in terms.items()))
    db.executemany("INSERT INTO product_alias VALUES (?,?,?,?)",
                   ((key, *row) for key, row in _terms(taxonomy, terms).items()))
    db.executemany("INSERT INTO legacy_product_category VALUES (?,?)", BROAD.items())
    db.executemany("INSERT INTO registry_role_signal VALUES (?,?,?)", signals)
    assign = {}
    for member, old, basis, url, codes in decisions:
        key = (member, old, basis, url)
        if key in assign or not codes or any(k not in taxonomy[BROAD[old]][1] for k in codes):
            raise ValueError("Invalid reviewed product mapping")
        assign[key] = codes

    unused = set(assign)
    for vendor,member,code,basis,url,detail,day in db.execute("""
        SELECT m.vendor_id,e.member_id,e.product_code,e.basis,e.url,e.detail,e.checked_on
        FROM vendor_product_evidence e JOIN vendor_member m USING(member_id)"""):
        key = (member,code,basis,url)
        unused.discard(key)
        codes = assign.get(key, []) if code in BROAD else [code]
        if codes:
            db.executemany("INSERT OR IGNORE INTO product_assignments VALUES (?,?,?,?,?)",
                           ((*key,product) for product in codes))
        else:
            db.execute("INSERT INTO category_lead_evidence VALUES (?,?,?,?,?,?,?)",
                       (vendor,BROAD[code],member,basis,url,detail,day))
    if unused:
        raise ValueError("Product review references missing evidence")
    # Provider labels preserve discovery. They cannot establish a specific type of cell.
    db.execute("""INSERT INTO category_lead_evidence
        SELECT m.vendor_id,'cells',m.member_id,'provider','https://www.cellosaurus.org/',
            c.provider_id||' / '||c.structured_refs||' structured, '||c.web_refs||' web references',
            (SELECT checked_on FROM vendor_product_release)
        FROM cellosaurus_coverage c JOIN vd_provider p USING(provider_id)
        JOIN vendor_member m ON m.member_id=p.vendor_id""")
    db.execute("INSERT INTO vendor_products SELECT * FROM product_rollup")
    db.execute("INSERT INTO product_index_release VALUES (?,?)", BASE_RELEASE)


def _validate(db, taxonomy, terms, release=BASE_RELEASE):
    if list(map(tuple, db.execute("SELECT * FROM product_index_release"))) != [release]:
        raise ValueError("Unexpected product index release")
    expected = [(cid, label, pid, name) for cid,(label,items) in taxonomy.items()
                for pid,name in items.items()]
    if [tuple(row.values()) for row in menu(db)] != expected:
        raise ValueError("Unexpected product menu")
    if dict(db.execute("SELECT * FROM legacy_product_category")) != BROAD:
        raise ValueError("Incorrect legacy category mapping")
    if dict(db.execute("SELECT * FROM product_scope")) != {k: v["scope"] for k, v in terms.items()}:
        raise ValueError("Incorrect product definitions")
    names = {k: (pid, name, kind) for k, pid, name, kind in db.execute("SELECT * FROM product_alias")}
    if names != _terms(taxonomy, terms):
        raise ValueError("Unexpected product aliases")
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
    for table, count in (("product_categories", 9), ("products", 46),
                         ("product_assignments", 520), ("category_lead_evidence", 1249),
                         ("vendor_products", 516 if release == BASE_RELEASE else
                          2039 if release == FIRST_PASS else 2176 if release == SECOND_PASS else
                          2573 if release == SCREEN_PASS else
                          DIRECTORY_HISTORY.get(release, (CURRENT_PAIRS, 0))[0])):
        if db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] != count:
            raise ValueError(f"Incomplete index in {table}")
    # An unclassified source must still be traceable in the category queue.
    if db.execute("""SELECT 1 FROM vendor_product_evidence e JOIN vendor_member m USING(member_id) WHERE NOT EXISTS (
          SELECT 1 FROM product_assignments a WHERE a.member_id=e.member_id AND
          a.product_code=e.product_code AND a.basis=e.basis AND a.url=e.url)
          AND NOT EXISTS (SELECT 1 FROM category_lead_evidence c
          WHERE m.vendor_id=c.vendor_id
          AND c.member_id=e.member_id AND c.basis=e.basis AND c.url=e.url AND
          c.detail=e.detail AND c.checked_on=e.checked_on AND c.category_id=(SELECT category_id FROM legacy_product_category WHERE old_code=e.product_code)) LIMIT 1""").fetchone():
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
    schema, menu_json, reviews, roles, scopes, term_schema, additions_sql, additions, second, *screen = data[:12]
    batches = data[12:]
    batch = batches[0]
    for extra in batches[1:]:
        batch = _combined(batch, extra)
    taxonomy, terms = json.loads(menu_json), json.loads(scopes)
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE name='product_index_release'").fetchone()
    release = []
    if exists:
        release = list(map(tuple, db.execute("SELECT * FROM product_index_release")))
        if len(release) == 1 and release[0] in DIRECTORY_HISTORY:
            _validate(db, taxonomy, terms, release[0])
            installed = DIRECTORY_HISTORY[release[0]][1]
            for previous in batches[:installed]:
                additions = _combined(additions, previous)
            catalogue.validate(db, additions, discovery2.validate(db, second) + web_screen.validate(db, screen))
            pending = batches[installed]
            for extra in batches[installed + 1:]:
                pending = _combined(pending, extra)
            return _directory(db, screen, additions, second, taxonomy, terms, pending)
        if release == [SCREEN_PASS]:
            _validate(db, taxonomy, terms, SCREEN_PASS)
            catalogue.validate(db, additions, discovery2.validate(db, second) + web_screen.validate(db, screen))
            return _directory(db, screen, additions, second, taxonomy, terms, batch)
        if release == [(VERSION, DIGEST)]:
            additions = _combined(additions, batch)
            catalogue.validate(db, additions, discovery2.validate(db, second) + web_screen.validate(db, screen))
            _validate(db, taxonomy, terms, (VERSION, DIGEST))
            return False
        if release == [SECOND_PASS]:
            _validate(db, taxonomy, terms, SECOND_PASS)
            catalogue.validate(db, additions, discovery2.validate(db, second))
            return _screen(db, screen, additions, second, taxonomy, terms, batch)
        if release not in ([PREVIOUS], [BASE_RELEASE], [FIRST_PASS]):
            raise ValueError("Unsupported product index migration")
    if release == [PREVIOUS]:
        # Protect locally changed classifications before replacing the old derived index.
        digest = sha256()
        for table in ("products", "product_assignments", "category_lead_evidence",
                      "registry_role_signal", "vendor_products"):
            rows = sorted(map(tuple, db.execute(f"SELECT * FROM {table}")))
            digest.update(json.dumps(rows, separators=(",", ":")).encode())
        if digest.hexdigest() != "f1ead2ce9aa4f27beebde268a4b5a93b09d81d523a30ca1209ef320cd2d0babe":
            raise ValueError("Previous product index has local changes")
    if release not in ([BASE_RELEASE], [FIRST_PASS]):
        for ddl in ([term_schema] if exists else [schema, term_schema]):
            for stmt in ddl.decode().split(";"):
                if stmt.strip():
                    db.execute(stmt)
        _populate(db, taxonomy, map(json.loads, reviews.splitlines()),
                  map(json.loads, roles.splitlines()), terms, bool(exists))
    if release == [FIRST_PASS]:
        _validate(db, taxonomy, terms, FIRST_PASS)
    else:
        _validate(db, taxonomy, terms)
        catalogue.install(db, additions_sql, additions)
    catalogue.validate(db, additions)
    discovery2.install(db, second)
    return _screen(db, screen, additions, second, taxonomy, terms, batch)


def _screen(db, screen, additions, second, taxonomy, terms, batch):
    web_screen.install(db, screen)
    return _directory(db, screen, additions, second, taxonomy, terms, batch)


def _combined(additions, batch):
    base, extra = json.loads(additions), json.loads(batch)
    if base["organizations"].keys() & extra["organizations"].keys():
        raise ValueError("Duplicate directory ID")
    base["organizations"].update(extra["organizations"])
    base["pages"].extend(extra["pages"])
    return json.dumps(base)


def _directory(db, screen, additions, second, taxonomy, terms, batch):
    additions = _combined(additions, batch)
    catalogue.install(db, b"", batch)
    db.execute("UPDATE product_index_release SET version=?,digest=?", (VERSION, DIGEST))
    catalogue.validate(db, additions, discovery2.validate(db, second) + web_screen.validate(db, screen))
    _validate(db, taxonomy, terms, (VERSION, DIGEST))
    return True

"""Public directory metadata only. Every company enters discovery, including single-source leads."""
import hashlib
import json
import lzma
from pathlib import Path
import unicodedata

import vendor_coverage

DATA = Path(__file__).with_name("selectscience_v1")
FILES = ("companies.jsonl.xz", *(f"items-{i}.jsonl.xz" for i in range(1, 8)))
SHA256 = "ae155b3047a3c9743647ea460da137592b4a13367ede8946628ae10ea0a557cc"
CHECKED = "2026-12-20"
COMPANY = "https://www.selectscience.net/company/"
SPONSOR = "https://www.scientist.com/sponsor/"

# Possible related entities share a deduplication group, never products or permissions.
REVIEW_WITH = {
    "biosan": "partner-biosan",
    "cellular-dynamics-international": "cs-fcdi",
    "fujifilm-wako-chemicals-europe-gmbh": "partner-fujifilmwako",
    "merck": "merck-life-science",
    "perkinelmer": "revvity",
    "system-biosciences": "cs-sbi",
    "tohoku-university": "cs-tkg",
}

DDL = (
    """CREATE TABLE vd_ss_release (snapshot TEXT PRIMARY KEY, digest TEXT NOT NULL)""",
    """CREATE TABLE vd_ss_company (
       slug TEXT PRIMARY KEY, vendor_id TEXT NOT NULL REFERENCES vd_vendor,
       source_modified TEXT NOT NULL, label_source TEXT NOT NULL
       CHECK(label_source IN ('directory','category','slug')),
       sponsor_slug TEXT UNIQUE, match_basis TEXT NOT NULL
       CHECK(match_basis IN ('exact_slug','name_variant','no_match')),
       CHECK((sponsor_slug IS NULL)=(match_basis='no_match'))
       ) WITHOUT ROWID""",
    """CREATE TABLE vd_ss_cell_page (
       slug TEXT REFERENCES vd_ss_company, page INTEGER CHECK(page BETWEEN 1 AND 54),
       PRIMARY KEY(slug,page)) WITHOUT ROWID""",
    """CREATE TABLE vd_ss_item (
       kind TEXT CHECK(kind IN ('product','antibody')), slug TEXT,
       source_modified TEXT NOT NULL, occurrences INTEGER NOT NULL CHECK(occurrences>0),
       PRIMARY KEY(kind,slug)) WITHOUT ROWID""",
    """CREATE VIEW vd_ss_discovery AS
       SELECT c.vendor_id, p.display_name, c.label_source, c.match_basis, p.tier,
          EXISTS(SELECT 1 FROM vd_ss_cell_page a WHERE a.slug=c.slug) AS cell_category,
          'https://www.selectscience.net/company/'||c.slug AS company_url,
          'https://www.scientist.com/sponsor/'||c.sponsor_slug AS sponsor_url,
          c.source_modified, p.policy_found
       FROM vd_ss_company c JOIN vd_priority p ON p.id=c.vendor_id""",
    """CREATE VIEW vd_ss_urls AS SELECT kind,
       'https://www.selectscience.net/'||kind||'/'||slug AS url,
       source_modified,occurrences FROM vd_ss_item""",
)


def _records(data):
    for line in lzma.decompress(data).splitlines():
        yield json.loads(line)


def _profile(db, vendor, platform, url):
    args = (platform, url, CHECKED)
    db.execute("INSERT OR IGNORE INTO vd_evidence(source,url,checked_on) VALUES(?,?,?)", args)
    db.execute("""INSERT OR IGNORE INTO vd_profile
                  SELECT ?,id FROM vd_evidence WHERE source=? AND url=? AND checked_on=?""",
               (vendor, *args))


def extend(db):
    """Run inside the vendor installer's transaction, including v1 upgrades."""
    data = [(DATA / name).read_bytes() for name in FILES]
    if hashlib.sha256(b"\0".join(data)).hexdigest() != SHA256:
        raise ValueError("Unexpected SelectScience snapshot")
    existing = {url: vendor for url, vendor in db.execute("""
        SELECT e.url,p.vendor_id FROM vd_profile p JOIN vd_evidence e ON e.id=p.evidence_id
        WHERE e.source='SelectScience'""")}
    for stmt in DDL:
        db.execute(stmt)
    for slug, modified, sponsor, label, pages in _records(data[0]):
        url = COMPANY + slug
        vendor = existing.pop(url, None)
        origin = "directory"
        if vendor is None:
            vendor = "ss-" + slug
            origin = "category" if label else "slug"
            name = label or slug.replace("-", " ")
            group = REVIEW_WITH.get(slug, vendor)
            db.execute("INSERT INTO vd_vendor VALUES(?,?,?,'lead')", (vendor, name, group))
            _profile(db, vendor, "SelectScience", url)
        for alias in {label, slug} - {None}:
            key = "".join(c for c in unicodedata.normalize("NFKD", alias.casefold()) if c.isalnum())
            db.execute("INSERT OR IGNORE INTO vd_alias VALUES (?,?,?)", (vendor, alias, key))
        basis = "no_match"
        if sponsor:
            basis = "exact_slug" if sponsor == slug else "name_variant"
            _profile(db, vendor, "Scientist.com", SPONSOR + sponsor)
        db.execute("INSERT INTO vd_ss_company VALUES(?,?,?,?,?,?)",
                   (slug, vendor, modified, origin, sponsor, basis))
        db.executemany("INSERT INTO vd_ss_cell_page VALUES(?,?)", ((slug, n) for n in pages))
    if existing:
        raise ValueError("Missing prior company profiles")
    for part in data[1:]:
        db.executemany("INSERT INTO vd_ss_item VALUES(?,?,?,?)", _records(part))
    db.execute("INSERT INTO vd_ss_release VALUES(?,?)", (CHECKED, SHA256))


def validate(db):
    if [tuple(r) for r in db.execute("SELECT * FROM vd_ss_release")] != [(CHECKED, SHA256)]:
        raise ValueError("Incompatible SelectScience snapshot")
    counts = tuple(db.execute("""SELECT count(*),sum(tier=1),sum(match_basis='no_match'),
                                  sum(cell_category) FROM vd_ss_discovery""").fetchone())
    items = tuple(db.execute("""SELECT sum(kind='product'),sum(kind='antibody'),
                                sum(occurrences) FROM vd_ss_item""").fetchone())
    if counts != (3853, 77 if vendor_coverage.active(db) else 72, 3781, 48) or items != (34218, 6336, 40595):
        raise ValueError("Incomplete SelectScience discovery index")

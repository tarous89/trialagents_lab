"""Install Cellosaurus provider evidence in a local identity seed. No network access."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing, ExitStack
import hashlib
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

from . import registry

XML_SHA = "28b224bd44b676d34ea4effc745b0bbe084abda83e2b40f3467afb0c8f021b55"
XREF_SHA = "21556086cfd097cde63c818dd24e0166935008a72826aa500c3a02b3fe46518e"
PROVIDERS = "Cell line collections (Providers)"
# Reviewed against the release's Db_URL rules. Detail URLs can still be stale.
SEARCH = frozenset("""
    Abeomics ABM BCRJ Cell_Biolabs EDITGENE Evercyte GeneCopoeia Genomeditech
    GenScript Horizon_Discovery Imanis Innoprot InvivoGen KCLB Kerafast KYinno
    Revvity/PerkinElmer Rockland Ubigene
""".split())
# Legacy CC names differ from the institution on some WW pages.
LEGACY = {"Agilent/Stratagene": "Agilent", "Takara/Clontech": "Takara Bio",
          **{"Thermo Fisher/" + s: "Thermo Fisher" for s in
             ("BioImage", "Cellomics", "Gibco", "Invitrogen", "MTI-GlobalStem", "Panomics")}}

SCHEMA = (
    """CREATE TABLE catalog_release (
        version TEXT PRIMARY KEY REFERENCES registry_release(version),
        released_on TEXT NOT NULL, xml_sha256 TEXT NOT NULL, xrefs_sha256 TEXT NOT NULL,
        counts TEXT NOT NULL CHECK(json_valid(counts)), attribution TEXT NOT NULL)""",
    """CREATE TABLE catalog_provider (
        provider_id TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL, website TEXT
    ) WITHOUT ROWID""",
    """CREATE TABLE catalog_reference (
        accession TEXT REFERENCES cell_identity(accession),
        provider_id TEXT REFERENCES catalog_provider(provider_id),
        source_reference TEXT NOT NULL, catalog_number TEXT NOT NULL,
        url TEXT, link_kind TEXT NOT NULL CHECK(link_kind IN ('detail_candidate','search','missing')),
        CHECK((link_kind='missing') = (url IS NULL)),
        PRIMARY KEY(accession, provider_id, source_reference)
    ) WITHOUT ROWID""",
    """CREATE INDEX catalog_by_provider ON catalog_reference(provider_id, catalog_number)""",
    """CREATE TABLE catalog_web_page (
        accession TEXT NOT NULL REFERENCES cell_identity(accession),
        provider_id TEXT NOT NULL REFERENCES catalog_provider(provider_id),
        specifier TEXT, url TEXT NOT NULL,
        UNIQUE(accession, provider_id, specifier, url)
    )""",
    """CREATE INDEX web_by_provider ON catalog_web_page(provider_id, specifier)""",
    """CREATE VIEW catalog_candidate AS
       SELECT accession, provider_id, source_reference, catalog_number, url, link_kind
       FROM catalog_reference
       UNION ALL
       SELECT accession, provider_id, specifier, NULL, url, 'provider_page'
       FROM catalog_web_page""",
)


def provider_definitions(text):
    result = {}
    for block in text.split("\n//"):
        fields = dict(line.split(": ", 1) for line in block.splitlines()
                      if line.startswith(("Abbrev: ", "Name  : ", "Server: ", "Cat   : ")))
        if fields.get("Cat   ") == PROVIDERS:
            result[fields["Abbrev"]] = (fields["Name  "].strip(), fields["Server"].strip())
    return result


def exclusions(lines):
    """Include older free-text notices and flags missing from the XML."""
    blocked = defaultdict(set)
    for line in lines:
        if line.startswith("AC   "):
            accession = line[5:].strip()
        elif line.startswith("CC   Discontinued: "):
            vendor, rest = line.removeprefix("CC   Discontinued: ").strip().split("; ", 1)
            if rest.startswith("Catalog number "):
                number = rest.removeprefix("Catalog number ").removesuffix(".")
            else:
                number, status = rest.split("; ")
                if status not in {"true.", "probable."}:
                    raise ValueError(f"Unknown discontinuation flag {status}")
            blocked[accession].add((vendor, number))
            if vendor in LEGACY:
                blocked[accession].add((LEGACY[vendor], number))
    return blocked


def usable(url):
    if not url:
        return False
    parts = urlsplit(url)
    return (parts.scheme in ("https", "http") and bool(parts.hostname)
            and not parts.username and not parts.password
            and parts.hostname != "archive.org" and not parts.hostname.endswith(".archive.org"))


def populate(db, xml, definitions, blocked):
    counts = Counter()
    seen, providers = set(), set()

    def register(provider):
        if provider not in providers:
            name, website = definitions.get(provider, (provider, None))
            db.execute("INSERT INTO catalog_provider VALUES (?,?,?)",
                       (provider, name, website if usable(website) else None))
            providers.add(provider)

    date = None
    for _, node in ET.iterparse(xml, events=("end",)):
        if node.tag == "release":
            if node.attrib["version"] != registry.VERSION:
                raise ValueError("Wrong XML version")
            date = node.attrib["updated"]
        if node.tag != "cell-line":
            continue
        ac = node.findtext("accession-list/accession[@type='primary']")
        if not ac or ac in seen:
            raise ValueError("Missing or repeated primary accession")
        seen.add(ac)
        banned = set(blocked.get(ac, ()))
        # Only the top-level xrefs describe the line. Nested citations are sources.
        for ref in node.findall("xref-list/xref"):
            if ref.get("category") != PROVIDERS:
                continue
            provider, raw = ref.attrib["database"], ref.attrib["accession"]
            if provider not in definitions or not raw.strip():
                raise ValueError("Unknown provider or missing reference")
            counts["references_seen"] += 1
            if ref.find("discontinued") is not None:
                banned.add((provider, raw))
                counts["excluded_xml"] += 1
                continue
            if (provider, raw) in banned:
                counts["excluded_text_only"] += 1
                continue
            register(provider)
            # AddexBio combines the catalog number and a separate page identifier.
            number = raw.split("/", 1)[0] if provider == "AddexBio" else raw
            url = ref.findtext("url")
            if not usable(url):
                url, kind = None, "missing"
            else:
                kind = "search" if provider in SEARCH else "detail_candidate"
            db.execute("INSERT INTO catalog_reference VALUES (?,?,?,?,?,?)",
                       (ac, provider, raw, number, url, kind))
            counts[kind] += 1
        for page in node.findall("web-page-list/web-page[@category='Provider']"):
            provider = page.attrib["institution"]
            spec = page.get("specifier")
            spec = None if spec in ("-", "") else spec
            url = page.findtext("url")
            counts["pages_seen"] += 1
            if not usable(url):
                counts["excluded_archived_or_invalid"] += 1
                continue
            if (provider, spec) in banned or (not spec and any(p == provider for p, _ in banned)):
                counts["excluded_discontinued_pages"] += 1
                continue
            register(provider)
            db.execute("INSERT INTO catalog_web_page VALUES (?,?,?,?)", (ac, provider, spec, url))
            counts["provider_pages"] += 1
        node.clear()
    if not date or seen != {row[0] for row in db.execute("SELECT accession FROM cell_identity")}:
        raise ValueError("XML and identity seed differ")
    counts["providers"] = len(providers)
    return date, dict(counts)


def install(db, release, xml, xrefs):
    """Atomic one-time migration of a clean seed. Reruns on the same release are no-ops."""
    if db.in_transaction:
        raise ValueError("Use a dedicated connection")
    db.execute("PRAGMA foreign_keys=ON")
    with db, ExitStack() as stack:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT version,sha256 FROM registry_release").fetchall() != [
                (registry.VERSION, registry.DIGEST)]:
            raise ValueError("Incompatible identity database")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalog_release'").fetchone():
            version, xml_hash, xref_hash, counts = db.execute(
                "SELECT version,xml_sha256,xrefs_sha256,counts FROM catalog_release").fetchone()
            if (version, xml_hash, xref_hash) != (registry.VERSION, XML_SHA, XREF_SHA):
                raise ValueError("Build a separate seed for a new release")
            return json.loads(counts)

        def checked(path, expected):
            stream = stack.enter_context(open(path, "rb"))
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected digest for {path}")
            stream.seek(0)
            return stream

        source = checked(release, registry.DIGEST)
        xml_source = checked(xml, XML_SHA)
        definitions = provider_definitions(checked(xrefs, XREF_SHA).read().decode())
        blocked = exclusions(line.decode() for line in source)
        for statement in SCHEMA:
            db.execute(statement)
        date, counts = populate(db, xml_source, definitions, blocked)
        expected = {"references_seen": 119035, "excluded_xml": 13328, "excluded_text_only": 6,
                    "detail_candidate": 85679, "search": 14614, "missing": 5408,
                    "pages_seen": 6330, "excluded_archived_or_invalid": 488,
                    "excluded_discontinued_pages": 110, "provider_pages": 5732, "providers": 225}
        if counts != expected:
            raise ValueError("Source totals differ from release 57")
        credit = (registry.CREDIT + " Provider references and pages filtered for "
                  "discontinuation and archival links. URL classifications by TrialAgents.")
        db.execute("INSERT INTO catalog_release VALUES (?,?,?,?,?,?)",
                   (registry.VERSION, date, XML_SHA, XREF_SHA, json.dumps(counts, sort_keys=True), credit))
        if db.execute("PRAGMA foreign_key_check").fetchone() or db.execute(
                "PRAGMA integrity_check").fetchone() != ("ok",):
            raise ValueError("Catalog integrity check failed")
        return counts


def evidence(db, accession):
    """Read candidate evidence for an already resolved, eligible identity."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='view' AND name='catalog_candidate'").fetchone():
        return {"status": "unavailable", "providers": []}
    identity = db.execute("SELECT facts FROM cell_identity WHERE accession=?", (accession,)).fetchone()
    if not identity or json.loads(identity[0])["needs_review"]:
        return {"status": "review", "providers": []}
    version, date = db.execute("SELECT version, released_on FROM catalog_release").fetchone()
    providers = {}
    rows = db.execute("""SELECT provider_id, name, source_reference, catalog_number, url, link_kind
        FROM catalog_candidate JOIN catalog_provider USING(provider_id)
        WHERE accession=? ORDER BY provider_id, link_kind, source_reference, url""", (accession,))
    for code, name, raw, number, url, kind in rows:
        item = providers.setdefault(code, dict(provider_id=code, name=name, selectable=False,
                                               match="insufficient_evidence", references=[]))
        item["references"].append(dict(source_reference=raw, catalog_number=number,
                                       url=url, link_kind=kind))
    return dict(status="candidates" if providers else "no_evidence", accession=accession,
                release=version, released_on=date, providers=list(providers.values()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("database", type=Path)
    cli.add_argument("release", type=Path)
    cli.add_argument("xml", type=Path)
    cli.add_argument("xrefs", type=Path)
    args = cli.parse_args()
    with closing(sqlite3.connect(args.database.resolve().as_uri() + "?mode=rw", uri=True)) as db:
        print(json.dumps(install(db, args.release, args.xml, args.xrefs), sort_keys=True))

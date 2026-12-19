from io import BytesIO
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from cell_lines import catalog, registry


def fixture(content):
    return BytesIO(f"""<Cellosaurus><header><release version="57.0" updated="2026-10-22"/>
    </header><cell-line-list><cell-line>
    <accession-list><accession type="primary">CVCL_TEST</accession></accession-list>
    {content}</cell-line></cell-line-list></Cellosaurus>""".encode())


def ref(provider, number, status="", url=""):
    flag = f"<discontinued>{status}</discontinued>" if status else ""
    return (f'<xref category="{catalog.PROVIDERS}" database="{provider}" accession="{number}">'
            f'{flag}<url>{url}</url></xref>')


def page(provider, spec, url):
    return (f'<web-page category="Provider" institution="{provider}" specifier="{spec}">'
            f'<url>{url}</url></web-page>')


class CatalogTest(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.execute("CREATE TABLE cell_identity(accession TEXT PRIMARY KEY)")
        self.db.execute("INSERT INTO cell_identity VALUES ('CVCL_TEST')")
        self.db.execute("CREATE TABLE registry_release(version TEXT PRIMARY KEY, sha256 TEXT)")
        self.db.execute("INSERT INTO registry_release VALUES (?,?)", (registry.VERSION, registry.DIGEST))
        self.db.commit()

    def populate(self, xml, notices=""):
        for sql in catalog.SCHEMA:
            self.db.execute(sql)
        definitions = {p: (p, None) for p in ("Example", "AddexBio", "ABM")}
        blocked = catalog.exclusions(("AC   CVCL_TEST\n" + notices).splitlines())
        return catalog.populate(self.db, fixture(xml), definitions, blocked)[1]

    def test_discontinued(self):
        rows = (ref("Example", "1", "true") + ref("Example", "2", "probable") +
                ref("Example", "3") + ref("Example", "4"))
        pages = page("Example", "2", "https://example.test/2") + page(
            "Takara Bio", "5", "https://example.test/5")
        counts = self.populate(f"<xref-list>{rows}</xref-list><web-page-list>{pages}</web-page-list>",
                               "CC   Discontinued: Example; 3; probable.\n"
                               "CC   Discontinued: Takara/Clontech; Catalog number 5.\n")
        self.assertEqual(counts["excluded_xml"], 2)
        self.assertEqual(counts["excluded_text_only"], 1)
        self.assertEqual(counts["excluded_discontinued_pages"], 2)
        self.assertEqual(self.db.execute("SELECT catalog_number, url FROM catalog_candidate").fetchall(),
                         [("4", None)])

    def test_links_and_scope(self):
        items = ref("AddexBio", "007/15", url="https://example.test/15") + ref(
            "ABM", "009", url="https://example.test/search?q=009")
        pages = (page("Other", "-", "https://other.test/") +
                 page("Old", "-", "https://web.archive.org/web/1/") +
                 page("Old", "12", "javascript:void(0)"))
        self.populate(f"""<source>{ref("Example", "1")}</source><xref-list>{items}
            <xref category="Other" database="NotAVendor" accession="9"/></xref-list>
            <web-page-list>{pages}</web-page-list>""")
        results = self.db.execute("""SELECT source_reference, catalog_number, link_kind
            FROM catalog_candidate ORDER BY link_kind""").fetchall()
        self.assertEqual(results, [("007/15", "007", "detail_candidate"),
                                   (None, None, "provider_page"), ("009", "009", "search")])
        self.assertEqual(self.db.execute("SELECT count(*) FROM catalog_provider").fetchone()[0], 3)

    def test_migration_rolls_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty"
            empty.touch()
            with self.assertRaisesRegex(ValueError, "digest"):
                catalog.install(self.db, empty, empty, empty)
            with patch("hashlib.file_digest") as digest:
                digest.return_value.hexdigest.side_effect = [
                    registry.DIGEST, catalog.XML_SHA, catalog.XREF_SHA]
                empty.write_bytes(fixture("").getvalue())
                with self.assertRaisesRegex(ValueError, "totals"):
                    catalog.install(self.db, empty, empty, empty)
        self.assertEqual(self.db.execute(
            "SELECT name FROM sqlite_master WHERE name LIKE 'catalog_%'").fetchall(), [])
        self.assertEqual(self.db.execute("SELECT count(*) FROM cell_identity").fetchone()[0], 1)

    def test_candidate_grouping(self):
        self.db.execute("ALTER TABLE cell_identity ADD COLUMN facts TEXT")
        self.db.execute("""UPDATE cell_identity SET facts='{"needs_review":false}'""")
        self.assertEqual(catalog.evidence(self.db, "CVCL_TEST")["status"], "unavailable")
        self.populate("<xref-list>" + ref("Example", "01") + ref("Example", "02") +
                      "</xref-list><web-page-list>" + page("Example", "01", "https://example.test/") +
                      "</web-page-list>")
        self.db.execute("INSERT INTO catalog_release VALUES (?, '2026-10-22', '', '', '{}', '')",
                        (registry.VERSION,))
        result = catalog.evidence(self.db, "CVCL_TEST")
        self.assertEqual(len(result["providers"]), 1)
        supplier = result["providers"][0]
        self.assertFalse(supplier["selectable"])
        self.assertEqual(len(supplier["references"]), 3)
        self.assertEqual(catalog.evidence(self.db, "CVCL_UNKNOWN")["status"], "review")
        self.db.execute("""UPDATE cell_identity SET facts='{"needs_review":true}'""")
        self.assertEqual(catalog.evidence(self.db, "CVCL_TEST")["providers"], [])

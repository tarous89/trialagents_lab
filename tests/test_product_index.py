import csv
import json
from io import StringIO
import sqlite3
import unittest
from unittest.mock import patch

from cell_lines.vendors import install
import export_product_master
import export_vendor_products
import product_index
import registry_role_audit


class ProductIndex(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        install(cls.db)

    def test_menu_and_lookup(self):
        menu = product_index.menu(self.db)
        self.assertEqual(len(menu), 46)
        self.assertEqual(len({entry["category_id"] for entry in menu}), 9)
        for key in ("cells", "antibodies", "antibody", "rna", "unknown", None):
            self.assertEqual(product_index.listed_vendors(self.db, key), [])
        for code, count in self.db.execute("SELECT product_id,listed FROM product_counts"):
            vendors = product_index.listed_vendors(self.db, code)
            self.assertEqual(count, len(set(vendors)))
            self.assertEqual(vendors, sorted(set(vendors)))
        plan = self.db.execute("""EXPLAIN QUERY PLAN SELECT vendor_id FROM vendor_products
                WHERE product_id='primary_cell' AND listed=1 ORDER BY vendor_id""").fetchall()
        self.assertIn("by_product_status", str(plan))

    def test_normalized_product_master(self):
        for item in product_index.menu(self.db):
            for value in (item["product_id"], item["product"]):
                self.assertEqual(product_index.resolve_product(self.db, value), item["product_id"])
        for name, code in (("  PRIMARY CELL LINES ", "primary_cell"), ("DNA-oligos", "dna_oligo"),
                           ("catalog peptides", "catalogue_peptide"), ("ＰＣＲ plates", "pcr_plate")):
            self.assertEqual(product_index.resolve_product(self.db, name), code)
        for broad in ("enzyme", "assay_kit", "consumable", "DNA", "antibodies", "oligos", "", None):
            self.assertIsNone(product_index.resolve_product(self.db, broad))
            self.assertFalse(product_index.listed_vendors(self.db, broad))
        output = StringIO()
        export_product_master.export(self.db, output)
        rows = list(csv.DictReader(StringIO(output.getvalue())))
        self.assertEqual(len(rows), 46)
        self.assertEqual(len(set(row["Product ID"] for row in rows)), 46)
        self.assertEqual(sum(int(row["Listed vendors"]) > 0 for row in rows), 46)
        self.assertEqual(sum(int(row["Identified vendors"]) > 0 for row in rows), 46)
        for row in rows:
            self.assertTrue(row["Scope"])
            for name in row["Aliases"].split(" | "):
                self.assertEqual(product_index.resolve_product(self.db, name), row["Product ID"])

    def test_ambiguous_names_rejected(self):
        taxonomy = {"group": ["Group", {"one": "First", "two": "Second"}]}
        for alias in ("Group", "FIRST", "second-item"):
            with self.assertRaises(ValueError):
                product_index._terms(taxonomy, {"one": {"aliases": ["second item"]},
                                               "two": {"aliases": [alias]}})

    def test_conservative_classification(self):
        self.assertEqual(self.db.execute("""SELECT count(*),sum(listed),
              count(DISTINCT CASE WHEN listed THEN vendor_id END)
              FROM vendor_products""").fetchone(), (2925,2506,1021))
        self.assertEqual(self.db.execute("""SELECT identified,listed,product_listed,category_only,
             listed_without_product FROM category_counts WHERE category_id='antibodies'""").fetchone(),
             (972,235,201,709,34))
        self.assertEqual(self.db.execute("""SELECT listed FROM vendor_products
             WHERE vendor_id='ss-bio-rad' AND product_id='primary_antibody'""").fetchone(), (0,))
        self.assertNotIn("ss-bio-rad", product_index.listed_vendors(self.db,"primary_antibody"))
        self.assertIn("ss-bio-rad", product_index.listed_vendors(self.db,"secondary_antibody"))
        self.assertFalse(self.db.execute("""SELECT 1 FROM category_leads c
             JOIN vendor_products vp USING(vendor_id) JOIN products p USING(product_id)
             WHERE c.category_only AND c.category_id=p.category_id""").fetchone())
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_products v
             WHERE v.listed AND NOT EXISTS (SELECT 1 FROM product_evidence e
             WHERE v.vendor_id=e.vendor_id AND v.product_id=e.product_id
             AND e.basis IN ('published','directory'))""").fetchone())

    def test_legacy_and_alias(self):
        self.assertEqual(self.db.execute("SELECT count(*) FROM vendors").fetchone()[0],5536)
        self.assertEqual(self.db.execute("""SELECT count(DISTINCT vendor_id) FROM vendor_member
                WHERE member_id IN (?,?)""", product_index.ALIAS[:2]).fetchone()[0],1)
        self.assertEqual(self.db.execute("""SELECT count(*) FROM cell_suppliers""").fetchone()[0],157)
        self.assertEqual(self.db.execute("""SELECT listed FROM category_counts
                           WHERE category_id='cells'""").fetchone()[0],210)
        self.assertFalse(self.db.execute("PRAGMA foreign_key_check").fetchall())

    def test_csv_and_role_exclusions(self):
        file = StringIO()
        export_vendor_products.export(self.db, file)
        rows = list(csv.DictReader(StringIO(file.getvalue())))
        self.assertEqual(len(rows), 5536)
        self.assertEqual(len({r["Vendor ID"] for r in rows}), 5536)
        self.assertEqual(sum(int(r["Listed products"]) for r in rows), 2506)
        examples = [("Org", "Primary antibody"), ("Org", "Secondary antibody kit"),
                    ("Org", "Secondary antibody and primary antibody"), ("Credit", "Primary antibody")]
        self.assertEqual(registry_role_audit.signals(examples, {"Org"}), [["Org", "primary_antibody", 1]])

    def test_primary_cells_directory(self):
        listed = product_index.listed_vendors(self.db, "primary_cell")
        self.assertEqual(len(listed), 92)
        self.assertIn("web-firstchoicebio-com", listed)
        self.assertIn("lead-028", listed)
        self.assertEqual(self.db.execute("""SELECT count(*),count(DISTINCT domain)
            FROM vendor_search WHERE product_id='primary_cell'""").fetchone(), (92, 92))
        self.assertEqual(self.db.execute("""SELECT count(*) FROM catalogue_evidence
            WHERE product_id='primary_cell' AND checked_on='2026-12-22'""").fetchone()[0], 18)

    def test_second_discovery(self):
        self.assertEqual(dict(self.db.execute("SELECT outcome,count(*) FROM discovery_pass2 GROUP BY outcome")),
                         {"unknown": 4646, "merged": 1, "listed": 80, "lead": 4})
        self.assertEqual(self.db.execute("""SELECT count(*), count(searched_domain), sum(title_candidate)
                          FROM discovery_pass2""").fetchone(), (4731, 150, 72))
        # Pass 2 is a historical audit. A later directory can supply evidence
        # for an unmatched member outside the original web-screen cohort.
        later = set()
        for filename in product_index.FILES:
            if filename.startswith("directory_"):
                batch = json.loads((product_index.DATA / filename).read_bytes())
                for vendor, url, basis, products, *_ in batch["pages"]:
                    if basis == "published":
                        later.update((vendor, product, url) for product in products)
        changes = self.db.execute("""SELECT d.member_id,p.product_id,e.url
            FROM discovery_pass2 d JOIN vendor_products p ON p.vendor_id=d.member_id
            LEFT JOIN catalogue_evidence e ON e.vendor_id=p.vendor_id
                AND e.product_id=p.product_id AND e.basis='published'
            WHERE (outcome='unknown' AND d.member_id NOT IN (SELECT member_id FROM vendor_web_screen))
               OR (outcome='lead' AND p.listed)""").fetchall()
        self.assertTrue(set(changes) <= later)
        self.assertIn(("ss-biolegend", "non_elisa_immunoassay"),
                      {(v, p) for v, p, url in changes})
        self.assertIn("partner-usbio", product_index.listed_vendors(self.db, "elisa_kit"))

    def test_batched_search(self):
        rows = self.db.execute("""SELECT batch,count(*) FROM vendor_web_screen
                                GROUP BY batch ORDER BY batch""").fetchall()
        self.assertEqual(rows, [(b, 150) for b in range(1,31)] + [(31, 81)])
        self.assertEqual(dict(self.db.execute("SELECT outcome,count(*) FROM vendor_web_screen GROUP BY outcome")),
                         {"listed":241, "lead":29, "unknown":4311})
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_web_screen w
            JOIN discovery_pass2 d USING(member_id)
            WHERE d.searched_domain IS NOT NULL OR d.outcome!='unknown'""").fetchone())
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_web_screen w
            JOIN vendor_member m USING(member_id)
            WHERE w.outcome='listed' AND NOT EXISTS (SELECT 1 FROM vendor_products p
                WHERE p.vendor_id=m.vendor_id AND p.listed)""").fetchone())
        copy = sqlite3.connect(":memory:")
        self.addCleanup(copy.close)
        self.db.backup(copy)
        with copy:
            copy.execute("DELETE FROM vendor_web_screen WHERE batch=31")
        with self.assertRaises(ValueError):
            install(copy)

    def test_web_discovery_and_export(self):
        self.assertEqual(self.db.execute("""SELECT count(*),count(DISTINCT vendor_id),
                 count(DISTINCT url) FROM catalogue_evidence""").fetchone(), (2510,951,1558))
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_directory
            WHERE vendor_id LIKE 'web-%' AND in_original_500""").fetchone())
        output = StringIO()
        export_vendor_products.offerings(self.db, output)
        rows = list(csv.DictReader(StringIO(output.getvalue())))
        self.assertEqual(len(rows), 2925)
        self.assertEqual(len({(r["Vendor ID"], r["Product ID"]) for r in rows}), len(rows))
        self.assertTrue(all(r["Source URL"].startswith(("https://", "http://")) for r in rows))
        self.assertEqual(sum(r["Status"] == "Listed" for r in rows), 2506)
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.db.backup(db)
        db.execute("UPDATE catalogue_evidence SET detail='altered'")
        db.commit()
        with self.assertRaises(ValueError):
            install(db)

    def test_index_validation_and_rollback(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.db.backup(db)
        db.execute("DELETE FROM vendor_products WHERE product_id='mrna' OR product_id='cell_line'")
        db.commit()
        with self.assertRaises(ValueError):
            install(db)
        fresh = sqlite3.connect(":memory:")
        self.addCleanup(fresh.close)
        with patch.object(product_index, "_validate", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                install(fresh)
        self.assertFalse(fresh.execute("SELECT 1 FROM sqlite_master WHERE name='products'").fetchone())
        self.assertTrue(install(fresh))
        self.assertFalse(install(fresh))

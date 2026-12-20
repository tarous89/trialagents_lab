import sqlite3
import unittest
from datetime import date
from unittest.mock import patch

from cell_lines.vendors import Review, install, shortlist
import vendor_products


class ProductDirectory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.snapshot.close)
        install(cls.snapshot)

    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.snapshot.backup(self.db)
        self.db.execute("PRAGMA foreign_keys=ON")

    def test_counts(self):
        self.assertEqual(self.db.execute("""SELECT count(*),count(DISTINCT vendor_id),
            sum(cell_line),sum(primary_cell),sum(primary_cell AND cell_line),
            sum(cell_line OR primary_cell),sum(custom_cell_line),sum(other_types>0)
            FROM cell_suppliers""").fetchone(), (139, 139, 73, 62, 24, 111, 58, 60))
        self.assertEqual(self.db.execute("""SELECT sum(in_original_500),sum(in_selectscience),
            sum(in_selectscience AND in_original_500),sum(in_cell_category),
            sum(in_selectscience AND (cell_line OR primary_cell)) FROM cell_suppliers""").fetchone(),
            (137, 52, 50, 24, 42))
        self.assertEqual(self.db.execute("""SELECT count(*),sum(decision='include')
            FROM selectscience_cell_review""").fetchone(), (48,25))

    def test_product_links(self):
        self.assertFalse(install(self.db))
        rows = list(self.db.execute("""SELECT product_code FROM vendor_product
                       WHERE vendor_id='cs-thermo-fisher' AND listed"""))
        self.assertEqual(len(set(rows)), len(rows))
        self.assertTrue({'primary_cell','dna','antibody','cell_line'} <= {r[0] for r in rows})
        self.assertTrue(self.db.execute("""SELECT 1 FROM vendor_product
            WHERE product_code='antibody' AND registry_match AND NOT listed""").fetchone())
        self.assertFalse(self.db.execute("""SELECT 1 FROM cell_suppliers
            WHERE vendor_id IN ('ss-stemtek','ss-corning-life-sciences','lead-033','ss-abzena')""").fetchone())
        self.assertEqual(self.db.execute("""SELECT count(*) FROM vendor_product WHERE
            vendor_id='ss-corning-life-sciences' AND product_code='consumable' AND listed""").fetchone()[0], 1)
        self.assertTrue(self.db.execute("""SELECT 1 FROM cell_suppliers
            WHERE NOT in_cell_category AND in_selectscience AND primary_cell""").fetchone())

    def test_aliases_do_not_send_or_duplicate(self):
        today = date(2026, 12, 20)
        options = dict(scope="mock-item", country="DE", today=today)
        self.assertEqual(shortlist(self.db, [], **options), [])
        reviews = [Review("mock-item", "DE", i, i, "mock-"+i, "mock-review", today, today,
                          "confirmed", True, "") for i in ("lead-034", "ss-ccs-cell-culture-service-gmbh")]
        self.assertEqual(len(shortlist(self.db, reviews, **options)), 1)
        self.assertEqual(self.db.execute("""SELECT vendor_id FROM vendor_member
            WHERE member_id='ss-ccs-cell-culture-service-gmbh'""").fetchone(), ('lead-034',))

    def test_upgrade_rollback(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with patch.object(vendor_products, "install", return_value=False):
            install(db)
        before = set(db.execute("SELECT * FROM vd_provider"))
        with patch.object(vendor_products, "_rows", return_value=[]):
            with self.assertRaises(ValueError):
                install(db)
        self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='vendor_member'").fetchone())
        self.assertTrue(install(db))
        self.assertEqual(before, set(db.execute("SELECT * FROM vd_provider")))
        self.assertFalse(db.execute("PRAGMA foreign_key_check").fetchall())

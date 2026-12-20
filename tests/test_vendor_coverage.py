import csv
from io import StringIO
import sqlite3
import unittest
from unittest.mock import patch

from cell_lines.vendors import install
from export_cell_catalogue import export
import vendor_coverage


class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        install(cls.db)

    def test_profiles(self):
        self.assertEqual(self.db.execute("""SELECT count(*),count(DISTINCT member_id)
                         FROM scientist_profile""").fetchone(), (275,272))
        self.assertEqual(dict(self.db.execute("""SELECT source,count(*) FROM
                         profile_classification GROUP BY source""")),
                         {"Scientist.com": 275*12, "SelectScience": 3853*12})
        self.assertEqual(self.db.execute("""SELECT count(*),sum(cell_review IS NOT NULL)
                         FROM profile_screen""").fetchone(), (4128,48))
        self.assertEqual(self.db.execute("""SELECT count(*),sum(in_original_500),
                         sum(in_scientist),sum(in_selectscience) FROM vendor_directory""").fetchone(),
                         (5478,493,272,3823))
        self.assertEqual(self.db.execute("""SELECT count(*),count(DISTINCT m.vendor_id)
                         FROM registry_label JOIN vendor_member m USING(member_id)""").fetchone(), (917,901))
        self.assertFalse(self.db.execute("PRAGMA foreign_key_check").fetchall())

    def test_restoration(self):
        self.assertEqual(self.db.execute("""SELECT count(DISTINCT previous_id),sum(structured_refs),
            sum(web_refs) FROM restored_provider_review""").fetchone(), (131,8016,3989))
        self.assertEqual(dict(self.db.execute("""SELECT outcome,count(DISTINCT previous_id)
                FROM restored_provider_review GROUP BY outcome""")),
                {"new_listing":13,"linked_to_listed":1,"structured_reference":11,"web_reference":106})
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_product
                 WHERE listed AND NOT (public_page OR directory_listing)""").fetchone())
        data = StringIO()
        export(self.db, data)
        rows = list(csv.DictReader(StringIO(data.getvalue())))
        self.assertEqual(len(rows), len({r["Vendor ID"] for r in rows}))
        self.assertEqual(sum(r["Listed cell offer"]=="Yes" for r in rows),157)
        self.assertEqual(len(rows),276)

    def test_migration_rollback(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        with patch("vendor_coverage.validate", side_effect=ValueError("test")):
            with self.assertRaises(ValueError):
                install(db)
        self.assertFalse(vendor_coverage.active(db))
        self.assertEqual(db.execute("SELECT count(*) FROM vd_vendor").fetchone()[0],4292)
        self.assertTrue(install(db))
        self.assertFalse(install(db))
        with self.assertRaises(ValueError):
            vendor_coverage.check_labels([("unrelated", 1)])

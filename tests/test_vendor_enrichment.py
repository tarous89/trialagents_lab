import csv
import io
import sqlite3
import unittest

from cell_lines.vendors import install
import vendor_enrichment
import vendor_lookup


class SearchCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        cls.addClassCleanup(cls.db.close)
        install(cls.db)

    def test_exact_cohort_and_batches(self):
        rows = self.db.execute("""SELECT batch,count(*) FROM vendor_enrichment
                                  GROUP BY batch ORDER BY batch""").fetchall()
        self.assertEqual(rows, [(n, 50) for n in range(1, 20)] + [(20, 31), (21, 15)])
        self.assertEqual(self.db.execute("""SELECT count(*),count(distinct vendor_id),
            count(email),count(route_url),count(domain) FROM vendor_enrichment""").fetchone(),
                         (996, 996, 764, 857, 979))
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_enrichment
            JOIN vendor_retrieval_profile USING(vendor_id)""").fetchone())

    def test_exact_product_scope(self):
        self.assertEqual(self.db.execute("""SELECT count(*),count(distinct vendor_id)
            FROM vendor_search""").fetchone(), (2489, 1004))
        self.assertFalse(self.db.execute("""SELECT 1 FROM vendor_search JOIN vendor_products
            USING(vendor_id,product_id) WHERE NOT listed""").fetchone())
        vendor, product, domain = self.db.execute("""SELECT vendor_id,product_id,domain
            FROM vendor_search WHERE identity_basis='catalogue domain' LIMIT 1""").fetchone()
        queries = []
        before = self.db.total_changes
        result = vendor_lookup.lookup(self.db, vendor, product, "example", queries.append)
        self.assertEqual(queries, ["site:" + domain + " example"])
        self.assertEqual(result["status"], "unconfirmed")
        self.assertEqual(before, self.db.total_changes)
        v, p = self.db.execute("""SELECT vendor_id,product_id FROM vendor_enrichment
            JOIN vendor_products USING(vendor_id) WHERE domain IS NULL AND listed LIMIT 1""").fetchone()
        with self.assertRaises(ValueError):
            vendor_lookup.lookup(self.db, v, p, "example", self.fail)

    def test_frozen_evidence(self):
        with self.assertRaises(ValueError), self.db:
            self.db.execute("UPDATE vendor_enrichment SET email='x' WHERE email IS NOT NULL")
            vendor_enrichment.install(self.db)
        self.assertFalse(self.db.execute("SELECT 1 FROM vendor_enrichment WHERE email='x'").fetchone())

    def test_export(self):
        out = io.StringIO()
        vendor_enrichment.export(self.db, out)
        rows = list(csv.DictReader(io.StringIO(out.getvalue())))
        self.assertEqual(len({r["Vendor ID"] for r in rows}), 996)
        for row in rows:
            self.assertTrue(row["Listed products"])
            self.assertEqual(bool(row["Email"]), bool(row["Email source"]))
            self.assertEqual(bool(row["Route kind"]), bool(row["Route url"]))
            self.assertEqual(bool(row["Domain"]), bool(row["Search pattern"]))

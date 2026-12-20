from dataclasses import replace
from datetime import date, timedelta
import sqlite3
import unittest

from cell_lines.vendors import Review, install, shortlist


class Vendors(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.assertTrue(install(self.db))
        self.today = date(2026, 12, 20)
        self.args = dict(scope="tenant-a/revision-2/item-1/DE-01234", country="DE", today=self.today)
        self.row = Review(self.args["scope"], "DE", "lead-001", "lead-001", "recipient-1",
                          "review-1", self.today, self.today, "confirmed", True, "")

    def choose(self, *rows, **kw):
        return shortlist(self.db, rows, **(self.args | kw))

    def test_seed(self):
        self.assertFalse(install(self.db))
        self.assertEqual(self.db.execute("SELECT count(*) FROM vd_priority WHERE tier=1").fetchone()[0], 16)
        self.assertEqual(self.db.execute("SELECT count(*) FROM vd_alias WHERE lookup_key='cellsystems'").fetchone()[0], 2)
        self.assertEqual(self.db.execute("SELECT count(DISTINCT vendor_id) FROM vd_provider WHERE provider_id IN ('FCDI','Fujifilm CDI')").fetchone()[0], 1)
        self.assertEqual(self.choose(), [])

    def test_wrong_catalog_rolls_back(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE catalog_provider(provider_id TEXT PRIMARY KEY)")
            with self.assertRaises(ValueError):
                install(db)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='vd_vendor'").fetchone())
        db.close()

    def test_shipping_gate(self):
        r = self.row
        self.assertEqual(self.choose(r), [r])
        for change in (dict(verified=False), dict(shipping="unknown"), dict(shipping="denied"),
                       dict(required_seller=None), dict(evidence=""), dict(recipient=""),
                       dict(country="FR"), dict(scope="changed"), dict(seller="absent"),
                       dict(checked=self.today + timedelta(days=1)),
                       dict(expires=self.today - timedelta(days=1))):
            self.assertEqual(self.choose(replace(r, **change)), [], change)
        self.assertEqual(self.choose(r, replace(r, shipping="denied")), [])
        self.assertEqual(self.choose(r, country="ZZ"), [])

    def test_intermediary(self):
        direct = replace(self.row, source="cs-atcc", seller="cs-atcc", required_seller="lead-050")
        local = replace(direct, seller="lead-050", route_id=164)
        self.assertEqual(self.choose(direct, local), [local])
        self.assertEqual(self.choose(replace(direct, required_seller="")), [])
        self.assertEqual(self.choose(replace(local, country="AU"), country="AU"), [])
        self.assertEqual(self.choose(replace(local, route_id=None)), [])
        self.assertEqual(self.choose(replace(local, required_seller="")), [])
        self.assertEqual(self.choose(replace(direct, required_seller=""), local), [])
        self.assertEqual(self.choose(replace(direct, required_seller="", country="AU"), country="AU"), [])
        rid = self.db.execute("SELECT id FROM vd_route WHERE source_id='cs-sciencell' AND seller_id='lead-055' AND territory_label='Germany'").fetchone()[0]
        distributor = replace(self.row, source="cs-sciencell", seller="lead-055", route_id=rid)
        self.assertEqual(self.choose(distributor), [distributor])
        self.assertEqual(self.choose(replace(distributor, country="FR"), country="FR"), [])
        supplier = replace(distributor, seller=distributor.source, route_id=None, recipient="recipient-2")
        self.assertEqual(self.choose(distributor, supplier), [supplier])

    def test_ranking_after_checks(self):
        r = self.row
        other = replace(r, source="cs-sciencell", seller="cs-sciencell", recipient="recipient-2")
        self.assertEqual(self.choose(other, r, r), [r, other])
        self.assertEqual(self.choose(other, r, limit=1), [r])
        self.assertEqual(self.choose(other, replace(r, shipping="unknown"), limit=1), [other])
        self.assertEqual(self.choose(other, replace(r, recipient=other.recipient)), [replace(r, recipient=other.recipient)])
        with self.assertRaises(ValueError):
            self.choose(r, limit=0)

    def test_default_preview_size(self):
        # Fabricated reviews only. No sending or live contacts.
        rows = [replace(self.row, source=str(i), seller=str(i), recipient=str(i)) for i in range(110)]
        self.db.executemany("INSERT INTO vd_vendor VALUES (?,?,?,'provider')",
                            [(r.source, "Example", r.source) for r in rows])
        self.assertEqual(len(self.choose(*rows)), 100)
        self.assertEqual(len(self.choose(*rows, limit=110)), 110)
        self.assertEqual(self.choose(*rows), self.choose(*reversed(rows)))

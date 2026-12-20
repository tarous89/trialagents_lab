import sqlite3
import unittest

import vendor_lookup as api
from cell_lines.vendors import install


class LookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = sqlite3.connect(":memory:")
        install(cls.db)
        cls.addClassCleanup(cls.db.close)

    def setUp(self):
        self.page = dict(state="live", url="https://www.thermofisher.com/item",
                         variant_checked=True, title="Example item", sku="A1", pack="5 mL")
        self.page["offer"] = dict(title="Example item", sku="A1", pack="5 mL", display="€23,40")
        self.vendor, self.product = self.db.execute(
            "SELECT vendor_id,product_id FROM vendor_retrieval_profile WHERE domain='thermofisher.com'"
        ).fetchone()

    def check(self, **kw):
        def read(pattern):
            self.assertEqual(pattern, "site:thermofisher.com Example item")
            return self.page
        return api.lookup(self.db, self.vendor, self.product, "Example item", read, **kw)

    def test_profiles(self):
        self.assertEqual(self.db.execute("""SELECT count(distinct vendor_id),
            count(distinct category_id) FROM vendor_retrieval_profile JOIN products USING(product_id)
            """).fetchone(), (25, 9))
        with self.assertRaises(ValueError):
            api.lookup(self.db, self.vendor, "invalid", "example", self.fail)

    def test_read_only(self):
        before = self.db.total_changes
        self.assertEqual(self.check(sku="A1")["price"]["amount"], "23.40")
        self.assertEqual(before, self.db.total_changes)
        self.assertIsNone(api.price("$22")["currency"])
        for value in ["€0", "12", "EUR 20–40", "€1.200", "12 EUR shipping"]:
            self.assertIsNone(api.price(value))

    def test_other_rows(self):
        for key in ["sku", "pack", "title"]:
            with self.subTest(key=key):
                old = self.page["offer"][key]
                self.page["offer"][key] = "other"
                self.assertIsNone(self.check()["price"])
                self.page["offer"][key] = old
        self.page["pack"] = ""
        self.assertIsNone(self.check()["price"])

    def test_rejection(self):
        self.assertEqual(self.check(sku="A10")["status"], "review")
        self.assertEqual(self.check(pack="10 mL")["status"], "review")
        for key, value in [("variant_checked", False), ("title", "Example"), ("state", "document"),
                           ("url", "https://thermofisher.com.example.org/item")]:
            old = self.page[key]
            self.page[key] = value
            self.assertNotEqual(self.check()["status"], "matched")
            self.page[key] = old

    def test_timeout(self):
        def slow(_):
            raise TimeoutError
        self.assertEqual(api.lookup(self.db, self.vendor, self.product, "item", slow)["status"],
                         "timeout")

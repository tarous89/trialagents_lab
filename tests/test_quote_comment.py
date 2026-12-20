import sqlite3
import unittest
from antibodies import build as ab, intake as antibody
from cell_lines import build as cell, intake as cells
from product_forms import build as products, intake as other


class Comments(unittest.TestCase):
    def test_pins_and_coverage(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for family in (cell, ab, products):
            family.install(db, 2)
            family.install(db)
            family.install(db)
            for before, after in zip(family.definitions(2), family.definitions(), strict=True):
                fields = [f for f in after["fields"] if f["key"] != "comment"]
                self.assertEqual(before["fields"], fields)
                self.assertEqual(len(after["fields"]), len(fields) + 1)
                self.assertEqual(after["version"], 3)
        self.assertEqual(db.execute("SELECT count(*) FROM template_version").fetchone()[0], 98)

    def test_comment_optional_and_screened(self):
        context = {"app_data.organization.country": "DE"}
        for api, raw in (
            (antibody, dict(subtype="primary", target="Example", reactivity=["Mouse"], applications=["WB"])),
            (cells, dict(subtype="primary_cells", cell_type="Example", species="Mouse", source_tissue="Example")),
            (other, dict(subtype="lab_glove", size="M")),
            (other, dict(subtype="custom_peptide")),
        ):
            self.assertIn("comment", api.schema()["properties"])
            for comment in (None, " ", "Please itemize handling fees.", "Split the delivery.\nList both charges."):
                r = api.draft("Please quote", context, extracted=dict(raw, comment=comment))
                self.assertEqual(r["status"], "preview", r)
                self.assertEqual(r["preview"].get("comment"), (comment or "").strip() or None)
            for comment in ("budget 400", "person@example.org"):
                r = api.draft("Please quote", context, extracted=dict(raw, comment=comment))
                self.assertIsNone(r["preview"])
                self.assertNotIn(comment, str(r))

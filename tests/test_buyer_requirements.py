"""Commercial form regressions. Offline only and no dispatch."""
import gzip
import json
from pathlib import Path
import unittest

from lab_intake import build_draft, commercial_form, templates, cells


class Requirements(unittest.TestCase):
    def test_all_products(self):
        path = Path(__file__).resolve().parents[1] / "shared/catalogue.json.gz"
        with gzip.open(path) as source:
            products = json.load(source)
        self.assertEqual(len(products), 46)
        checked = 0
        for p in products:
            pid = p["product_id"]
            form = commercial_form(pid, p["form"])
            for kind, fields in form["variants"].items():
                with self.subTest(product=pid, subtype=kind):
                    answers = {"subtype":kind} if "subtype" in form["fields"] else {}
                    draft = build_draft("Commercial request", pid, answers)["draft"]
                    self.assertIsNone(draft["preview"])
                    self.assertIn("country", draft["errors"])
                    count = "set_count" if kind == "panel" else "quantity"
                    self.assertIn(count, draft["errors"])
                    mandatory = {f["key"] for f in fields if f["mandatory"]}
                    self.assertIn(count, mandatory)
                    if count == "quantity" and not form.get("status"):
                        self.assertIn("unit", draft["errors"])
                        self.assertIn("unit", mandatory)
                    self.assertEqual([f["key"] for f in fields].count("comment"), 1)
                    self.assertNotIn("comment", mandatory)
                    if kind in templates():
                        expected = [f for f in templates()[kind]["fields"] if cells.extractable(f)]
                        self.assertEqual([(f["key"],f["section"]) for f in fields if f["key"] != "components"],
                                         [(f["key"],f["section"]) for f in expected])
                    checked += 1
        self.assertEqual(checked, 53)

    def test_panel_inquiries_without_catalogue_matches(self):
        for pid in ("cell_line", "primary_cell"):
            def request(**fields):
                result=build_draft("Commercial request", pid, dict(subtype="panel",set_count=1,**fields), "GB")
                self.assertFalse(result["eligible_for_dispatch"])
                return result["draft"]
            for mode in ("matched_pair","buyer_list"):
                d=request(set_type=mode, components=["Supplier | Ref-01","Supplier | Ref-02"])
                self.assertEqual(d["errors"],{})
                self.assertEqual([x["catalog_id"] for x in d["preview"]["components"]],["Ref-01","Ref-02"])
                self.assertIn("confirmation",d["preview"])
                self.assertNotIn("catalog_review",str(d["preview"]))
            d=request(set_type="catalog_panel",catalog_owner="Supplier",catalog_id="Set-01")
            self.assertEqual(d["preview"]["catalog_id"],"Set-01")
            for refs in (["bad input"],["Supplier | A"],["Supplier | A","Supplier | A"],
                         ["private@example.invalid | A","Supplier | B"]):
                self.assertIsNone(request(set_type="matched_pair",components=refs)["preview"])

    def test_anonymous_item(self):
        def draft(**answers):
            return build_draft("Laboratory gloves", "lab_glove", answers, "GB")["draft"]
        for qty in (-1, 0, 0.5):
            self.assertIsNone(draft(size="M", quantity=qty, unit="item")["preview"])
        for missing in ("size", "quantity", "unit", "pack_size", "pack_unit"):
            values = dict(quantity=2, unit="box", size="M", pack_size=100, pack_unit="item")
            del values[missing]
            self.assertIsNone(draft(**values)["preview"])
        data = draft(size="M", quantity=20, unit="item", comment="Include shipping.")
        self.assertEqual(data["preview"]["comment"], "Include shipping.")
        self.assertNotIn("country", data["preview"])
        self.assertIsNone(draft(size="M", quantity=20, unit="item", comment="budget 123")["preview"])

    def test_count_only_stays_manual(self):
        for pid in ("derived_cell","custom_cell_line"):
            for count in (0,-1,None,0.2):
                result=build_draft("Quote",pid,{"quantity": count},"DE")
                self.assertEqual(result["draft"]["status"],"clarify")
            result=build_draft("Quote",pid,{"quantity": 2},"DE")
            self.assertEqual(result["draft"]["status"],"manual specification review")
            self.assertIsNone(result["draft"]["preview"])
            self.assertFalse(result["eligible_for_dispatch"])


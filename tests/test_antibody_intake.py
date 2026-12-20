from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from antibodies import build, catalog, intake, registry, runtime
from cell_lines import vendors


PROFILES = {"app_data.organization.sender_name": "Example University", "user_data.name": "Example Person",
            "app_data.organization.country": "DE", "app_data.request.identity_mode": "named_buyer",
            "app_data.organization.bill_to": "Private invoice address", "user_data.email": "buyer@example.org"}
EXACT = {"subtype": "exact", "catalog_owner": "Millipore", "catalog_id": "AB1542"}
PRIMARY = {"subtype": "primary", "target": "Example target", "reactivity": ["murine"], "applications": ["WB"]}
SECONDARY = {"subtype": "secondary", "recognized_species": ["mouse"], "recognized_class": "IgG",
             "applications": ["IF"]}


class AntibodyIntake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        path = Path(tmp.name) / "ab.sqlite"
        registry.build(Path(registry.__file__).with_name("resolver_sample.csv"), path,
                       origin="resolver-sample", retrieved="2026-12-20")
        cls.db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        cls.addClassCleanup(cls.db.close)

    def draft(self, fields, context=PROFILES, sentence="Quote this item"):
        return intake.draft(sentence, context, self.db, extracted=fields)

    def test_metadata_and_versions(self):
        with closing(sqlite3.connect(":memory:")) as db:
            build.install(db, version=1)
            build.install(db)
            build.install(db)
            self.assertEqual(db.execute("SELECT count(*) FROM template_version").fetchone()[0], 6)
        for t in build.definitions():
            self.assertEqual(t["version"], 3)
            fields = {f["key"]: f for f in t["fields"]}
            for field in fields.values():
                self.assertTrue(all(field[k] for k in ("ai_instruction","source_kind","rule","control","label")))
                for key in ("visible_if","required_if","integer_if","conflicts_with"):
                    if key in field:
                        for expr in field[key].get("all", [field[key]]):
                            self.assertIn(expr["field"], fields)
                if "paired_with" in field:
                    self.assertIn(field["paired_with"], fields)
            self.assertFalse({"ship_to","bill_to","postal_code","buyer_type","contact_email",
                              "intended_use","third_party_access","budget"} & fields.keys())

    def test_model_contract_and_defaults(self):
        client = Mock()
        sentence = "Please quote Millipore AB1542."
        reply = client.responses.create.return_value
        reply.status = "completed"
        reply.output_text = json.dumps(EXACT)
        r = intake.draft(sentence, PROFILES, self.db, client=client, model="configured-model")
        params = client.responses.create.call_args.kwargs
        self.assertEqual(params["input"], sentence)
        self.assertNotIn("Example University", str(params))
        keys = set(params["text"]["format"]["schema"]["properties"])
        self.assertFalse({"organization","contact_name","country","rrid","identity_mode","bill_to"} & keys)
        self.assertEqual(r["status"], "preview")
        self.assertEqual(r["preview"]["rrid"], "AB_90755")
        self.assertIn("standard pack", r["preview"]["quantity_request"])
        self.assertEqual(r["origins"]["rrid"], "antibody_registry.rrid")
        self.assertEqual(r["preview"]["organization"], "Example University")
        self.assertEqual(r["preview"]["contact_name"], "Example Person")
        self.assertNotIn("country", r["preview"])
        reply.status = "incomplete"
        self.assertIsNone(intake.draft(sentence, PROFILES, client=client, model="configured-model")["preview"])

    def test_anonymous_and_profile_boundaries(self):
        fields = dict(EXACT, bill_to="private", ship_to="private", contact_name="forged", identity_mode="named_buyer")
        for r in [self.draft(fields, sentence="Quote anonymously"),
                  self.draft(dict(fields, anonymous=True)),
                  self.draft(fields, {"app_data.organization.country":"DE"})]:
            self.assertEqual(r["status"], "preview")
            self.assertFalse({"organization","contact_name","contact_email","ship_to","bill_to","country"}
                             & r["preview"].keys())
            self.assertNotIn("forged", str(r))
        self.assertIsNone(self.draft(dict(fields, requirements=["ship to private"]))["preview"])
        self.assertIsNone(self.draft(dict(fields, anonymous=True, requirements=["Example Person"]))["preview"])
        r = self.draft(dict(fields, country="US"), {})
        self.assertEqual(list(r["errors"]), ["country"])
        self.assertEqual(len(r["questions"]), 1)

    def test_multiple_candidates(self):
        a = dict(subtype="exact", requested_rrid="RRID:AB_90755", selected_reference="forged")
        r = self.draft(a)
        self.assertEqual(r["status"], "clarify")
        self.assertEqual(len(r["questions"]), 1)
        selection = r["lookup"]["candidates"][0]
        ctx = {**PROFILES, "user_selection.selected_reference": selection["reference_id"]}
        self.assertEqual(self.draft(a, ctx)["preview"]["catalog_owner"], selection["vendor"])
        self.assertIsNone(self.draft(dict(a,catalog_id="wrong"), ctx)["preview"])
        self.assertIsNone(self.draft(dict(a,requested_rrid="AB_1"),ctx)["preview"])

    def test_reference_review(self):
        fields = dict(EXACT, catalog_id="0001", catalog_review="confirmed")
        self.assertEqual(self.draft(fields)["status"], "review")
        ctx = {**PROFILES, "vendor_catalog.review":"confirmed",
               "vendor_catalog.catalog_owner":"Millipore", "vendor_catalog.catalog_id":"0001"}
        self.assertEqual(self.draft(fields,ctx)["preview"]["catalog_id"], "0001")
        self.assertIsNone(self.draft(dict(fields,catalog_id="0002"),ctx)["preview"])

    def test_exact_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"source.csv"
            src.write_text("rrid,ab_name,catalog_num,cat_alt,vendor_name,proper_citation\n"
                           "AB_42,Example antibody,001,,Example,Citation\n")
            path = Path(tmp)/"refs.sqlite"
            registry.build(src, path, origin="registry-export", retrieved="2026-12-20")
            with closing(sqlite3.connect(path)) as db:
                r = intake.draft("Example antibody", PROFILES, db,
                                 extracted={"subtype":"exact","product_name":"example antibody"})
                self.assertEqual(r["preview"]["catalog_id"], "001")
                self.assertNotIn("clonality", r["preview"])

    def test_minimal_specs_and_choices(self):
        r = self.draft(dict(PRIMARY, quantity=10, unit="µg"))
        self.assertEqual(r["questions"], [])
        self.assertEqual(r["preview"]["unit"], "ug")
        self.assertEqual(r["preview"]["applications"], ["Western blot"])
        self.assertEqual(r["preview"]["reactivity"], ["Mouse"])
        self.assertNotIn("host", r["preview"])
        self.assertEqual(self.draft(SECONDARY)["preview"]["recognized_species"], ["Mouse"])
        for fields, key in [(dict(PRIMARY,applications=[]),"applications"),
                            (dict(SECONDARY,recognized_class=None),"recognized_class"),
                            (dict(PRIMARY,quantity=5),"unit"), (dict(EXACT,unit="mg"),"quantity"),
                            (dict(PRIMARY,clone_id="Clone",clonality="polyclonal"),"clone_id"),
                            (dict(EXACT,quantity=2,unit="pack",pack_size=10),"pack_unit")]:
            draft = self.draft(fields)
            self.assertEqual(list(draft["errors"]), [key])
            self.assertEqual(len(draft["questions"]), 1)
        packing = self.draft(dict(EXACT,quantity=2,unit="packs",pack_size=50,pack_unit="µL"))
        self.assertEqual(packing["preview"]["pack_unit"],"uL")
        self.assertIsNone(self.draft(dict(EXACT,quantity=0.5,unit="vials"))["preview"])
        self.assertEqual(self.draft({"subtype":"review"})["status"], "review")

    def test_seller_availability(self):
        with closing(sqlite3.connect(":memory:")) as db:
            vendors.install(db)
            catalog.install(db)
            catalog.install(db)
            def states(country="DE", day=20):
                p = catalog.product(self.db, db, "AB_90755", country, today=date(2026,12,day))
                self.assertEqual(len(p["references"]), 2)
                return set(p["categories"])
            self.assertEqual(states(), {"unknown"})
            def offer(vendor, state, pack="standard", start="2026-12-10", end="2026-12-25"):
                catalog.record(self.db, db, rrid="AB_90755",vendor_id=vendor,sku="fixture",
                               country="DE",pack=pack,status=state,evidence="test evidence",
                               checked_on=start,expires_on=end)
            offer("cs-thermo-fisher","in_stock")
            offer("cs-sigma-aldrich","discontinued")
            offer("cs-thermo-fisher","made_to_order","large")
            self.assertEqual(states(), {"in_stock","discontinued","made_to_order"})
            self.assertEqual(states("FR"), {"unknown"})
            offer("cs-thermo-fisher","backordered",start="2026-12-21",end="2026-12-22")
            self.assertIn("in_stock",states())
            self.assertIn("backordered",states(day=21))
            self.assertEqual(states(day=23), {"unknown","discontinued","made_to_order"})
            with self.assertRaises(ValueError):
                offer("unknown-vendor", "in_stock")

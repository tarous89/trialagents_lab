import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from cell_lines import build, intake, registry, runtime


PROFILE = {"app_data.organization.country": "DE", "app_data.organization.sender_name": "Example University",
           "user_data.name": "Example Person", "user_data.email": "private@example.org",
           "app_data.organization.address": "99 Secret Rd"}
PRIMARY = dict(subtype="primary_cells", species="Example species", cell_type="Type A", source_tissue="Source A")
LINE = dict(subtype="established", original_name="Example A")
SKU = dict(catalog_owner="Catalog", catalog_id="0001-A")
PAIR = dict(subtype="panel", set_type="matched_pair", components=[LINE, dict(LINE, original_name="Example B")])


def listing(kind):
    return {"vendor_catalog." + k: v for k, v in dict(SKU, subtype=kind, review="confirmed").items()}


class CellIntake(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE registry_release(version TEXT)")
        self.db.execute("INSERT INTO registry_release VALUES ('synthetic')")
        stream = io.StringIO()
        for i, (name, kind, extra) in enumerate([
            ("Example A", "Example", "SY   Shared; Example Alias"),
            ("Example B", "Example", "SY   Shared"),
            ("Example C", "Example", "HI   CVCL_0000 ! Example A"),
            ("Example D", "Induced pluripotent stem cell", ""),
            ("Example E", "Hybridoma", ""),
            ("Example F", "Example", "CC   Caution: Review"),
        ]):
            stream.write(f"ID   {name}\nAC   CVCL_{i:04d}\nOX   Example ! Test\nCA   {kind}\n{extra}\n//\n")
        stream.seek(0)
        registry.create_index(self.db, stream)

    def draft(self, raw, extra=None, sentence="Quote please"):
        return intake.draft(sentence, {**PROFILE, **(extra or {})}, self.db, extracted=raw)

    def test_metadata_and_schema(self):
        templates = list(build.definitions())
        self.assertEqual(len(templates), 6)
        props = intake.schema()["properties"]
        for key in ("contact_name", "organization", "country", "identity_mode", "checks",
                    "lookup_status", "catalog_review", "cellosaurus_id", "selected_accession"):
            self.assertNotIn(key, props)
        self.assertNotIn("components", props["components"]["items"]["properties"])
        self.assertIn("lot_coa", props["documents"]["items"]["enum"])
        self.assertIn("ipsc", props["stem_type"]["enum"])
        for template in templates:
            self.assertEqual(template["version"], 3)
            fields = {f["key"]: f for f in template["fields"]}
            self.assertFalse({"bill_to", "ship_to", "postal_code", "city_region", "contact_email",
                              "quote_type", "buyer_type", "end_user", "tax_status"} & fields.keys())
            for key, f in fields.items():
                for label in ("source", "population", "source_kind", "ai_instruction", "label",
                              "stage", "section", "scope", "type", "rule", "control", "required"):
                    self.assertTrue(f[label], (key, label))
                self.assertIsInstance(f["sent_to_vendor"], bool)
                self.assertEqual(f["required"] == "Conditional", "required_if" in f)
                if f["type"] in ("one", "many"):
                    self.assertTrue(f["choices"])
                if intake.extractable(f):
                    self.assertIn(key, props)
                if "paired_with" in f:
                    self.assertEqual(fields[f["paired_with"]]["paired_with"], key)
                for rule in ("require_when", "required_if", "visible_if", "min_items_if", "min_if"):
                    if rule not in f:
                        continue
                    expr = f[rule].get("when", f[rule])
                    for cond in expr.get("any", [expr]):
                        parent = fields[cond["field"]]
                        for opt in cond.get("in", []) + ([cond["contains"]] if "contains" in cond else []):
                            self.assertIn(opt, parent["choices"])

    def test_install_export_and_rollback(self):
        build.install(self.db, 1)
        build.install(self.db)
        build.install(self.db)
        count = "SELECT count(*) FROM template_version"
        self.assertEqual(self.db.execute(count).fetchone(), (12,))
        self.db.execute("DELETE FROM template_version WHERE version=3 AND template_id='cell.established'")
        self.db.execute("UPDATE template_version SET definition='{}' WHERE version=3 AND template_id='cell.panel'")
        with self.assertRaises(ValueError):
            build.install(self.db)
        self.assertEqual(self.db.execute(count).fetchone(), (11,))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "forms"
            build.build(Path(tmp) / "test.sqlite", export=out)
            self.assertEqual(len(list(out.glob("*.json"))), 6)
            for t in build.definitions():
                self.assertEqual(json.loads((out / (t["template_id"] + ".json")).read_text()), t)

    def test_minimal_requests(self):
        for raw in [LINE, dict(subtype="catalog_derivative", original_name="Example C"),
                    dict(subtype="pluripotent_stem", original_name="Example D"),
                    dict(subtype="hybridoma", original_name="Example E"), PRIMARY, PAIR]:
            with self.subTest(kind=raw["subtype"]):
                result = self.draft(raw)
                self.assertEqual(result["status"], "preview", result["errors"])
                self.assertEqual(result["questions"], [])
                self.assertIn("quantity_request", result["preview"])
                self.assertNotIn("quantity", result["preview"])
                self.assertNotIn("country", result["preview"])
        self.assertEqual(self.draft(LINE)["origins"]["cellosaurus_id"], "cellosaurus.AC")

    def test_ambiguity_and_conflicts(self):
        shared = dict(LINE, original_name="Shared", selected_accession="CVCL_0000")
        self.assertEqual(len(self.draft(shared)["questions"]), 1)
        key = "user_selection.selected_accession"
        self.assertEqual(self.draft(shared, {key: "CVCL_0001"})["preview"]["name"], "Example B")
        self.assertEqual(self.draft(shared, {key: "CVCL_0002"})["status"], "review")
        for raw in [dict(LINE, original_name="Example F"), dict(LINE, original_name="Example E"),
                    dict(LINE, variant="named_clone", variant_id="Example B"),
                    dict(LINE, subtype="catalog_derivative"),
                    dict(subtype="pluripotent_stem", original_name="Example D", stem_type="esc")]:
            self.assertEqual(self.draft(raw)["status"], "review")
        self.assertEqual(self.draft(dict(LINE, original_name="Missing"))["status"], "clarify")
        self.assertEqual(intake.draft("test", PROFILE, extracted=LINE)["status"], "review")

    def test_sku(self):
        for t in build.definitions():
            kind = t["subtype"]
            raw = dict(SKU, subtype=kind, catalog_review="confirmed")
            if kind == "panel":
                raw["set_type"] = "catalog_panel"
            self.assertEqual(self.draft(raw)["status"], "review")
            self.assertEqual(self.draft(raw, listing(kind))["status"], "preview")
            self.assertIsNone(self.draft(dict(raw, catalog_id="wrong"), listing(kind))["preview"])
        ref = listing("established")
        self.assertIsNone(self.draft(dict(LINE, **SKU), ref)["preview"])
        ref["vendor_catalog.cellosaurus_id"] = "CVCL_0000"
        self.assertEqual(self.draft(dict(LINE, **SKU), ref)["status"], "preview")
        self.assertIn("catalog_owner", self.draft(dict(LINE, catalog_id="001"))["errors"])
        clone = dict(SKU, subtype="hybridoma", clone_id="Clone-A")
        review = listing("hybridoma")
        self.assertIsNone(self.draft(clone, review)["preview"])
        review["vendor_catalog.clone_id"] = "Clone-A"
        self.assertTrue(self.draft(clone, review)["preview"])

    def test_dependencies(self):
        for key, extra in [("unit", dict(quantity=2)), ("quantity", dict(unit="vials")),
                           ("quantity", dict(quantity=True, unit="vial")),
                           ("passage_max", dict(passage_min=3, passage_max=2)),
                           ("measurement_basis", dict(minimum_viability_pct=80)),
                           ("minimum_viability_pct", dict(minimum_viability_pct=101)),
                           ("variant_id", dict(variant="named_subline")),
                           ("lot_reference", dict(lot_rule="match_previous")),
                           ("arrival_date", dict(arrival_date="2000-01-01"))]:
            self.assertIn(key, self.draft(dict(LINE, **extra))["errors"])
        result = self.draft(dict(LINE, unit="Vials", quantity=2, format="Frozen", passage_min=0))
        self.assertEqual(result["preview"]["unit"], "vial")
        self.assertEqual(result["preview"]["format"], "cryopreserved")
        self.assertEqual(result["preview"]["passage_min"], 0)
        control = dict(subtype="catalog_derivative", original_name="Example C", control_option="both")
        self.assertIn("control_reference", self.draft(dict(control, control_reference=["A"]))["errors"])
        self.assertTrue(self.draft(dict(control, control_reference=["A", "B"]))["preview"])

    def test_vendor_checks(self):
        checks = ["format", "intended_use", "third_party_access"]
        c = {"app_data.item.checks": checks}
        self.assertEqual(set(self.draft(LINE, c)["errors"]), set(checks))
        raw = dict(LINE, format="any_acceptable", third_party_access="undecided", intended_use=["other"])
        self.assertIsNone(self.draft(raw, c)["preview"])
        self.assertTrue(self.draft(dict(LINE, format="frozen", intended_use=["teaching"],
                                       third_party_access="none"), c)["preview"])

    def test_donors(self):
        raw = dict(PRIMARY, quantity=3, unit="vials", allocation="per_donor")
        self.assertIn("donor_count", self.draft(raw)["errors"])
        self.assertEqual(self.draft(dict(raw, donor_count=2))["preview"]["donor_basis"], "single_donor_per_lot")
        self.assertIsNone(self.draft(dict(PRIMARY, donor_count=1, matching="distinct_donors"))["preview"])
        self.assertIsNone(self.draft(dict(PRIMARY, allocation="per_pool", pool_size=3))["preview"])
        other = dict(PRIMARY, cell_type="Type B")
        pair = dict(PAIR, components=[dict(PRIMARY, matching="same_donor_across_items"), other])
        first = self.draft(pair)["preview"]["components"][0]
        self.assertEqual(first["same_donor_as_items"], [2])
        self.assertNotIn("linked_item_ids", first)
        config = {"component_contexts": [{"user_selection.linked_item_ids": ["b"]}, {"app_data.item.id": "b"}]}
        self.assertTrue(self.draft(pair, config)["preview"])
        other["donor_basis"] = "pooled"
        self.assertIsNone(self.draft(pair, config)["preview"])

    def test_panel(self):
        result = self.draft(PAIR)
        self.assertEqual(result["values"]["item_count"], 2)
        self.assertEqual(len(result["preview"]["components"]), 2)
        self.assertNotIn("component_ids", result["preview"])
        self.assertIsNone(self.draft(dict(PAIR, components=[LINE]))["preview"])
        self.assertIsNone(self.draft(dict(PAIR, components=[LINE, dict(LINE, original_name="Example Alias")]))["preview"])
        self.assertIsNone(self.draft(dict(PAIR, components=[LINE, PAIR]))["preview"])
        self.assertIsNone(self.draft(PAIR, {"component_contexts": [{"app_data.item.checks": ["format"]}]})["preview"])

    def test_privacy(self):
        forged = dict(LINE, identity_mode="named_buyer", contact_name="Injected", country="US",
                      organization="Injected", ship_to="Private", cellosaurus_id="CVCL_0001")
        anonymous = self.draft(forged)
        self.assertEqual(anonymous["values"]["country"], "DE")
        self.assertEqual(anonymous["preview"]["cellosaurus_id"], "CVCL_0000")
        self.assertNotIn("contact_name", anonymous["values"])
        named = {"app_data.request.identity_mode": "named_buyer"}
        result = self.draft(forged, named)["preview"]
        self.assertEqual(result["contact_name"], PROFILE["user_data.name"])
        self.assertEqual(result["organization"], PROFILE["app_data.organization.sender_name"])
        self.assertFalse({"country", "ship_to", "contact_email", "item_id"} & result.keys())
        self.assertNotIn("organization", self.draft(forged, named, "Anonymous quote")["preview"])
        self.assertIsNone(self.draft(LINE, {**named, "user_data.name": ""})["preview"])
        for detail in ["Example Person", "99 Secret Rd", "copy@example.com", "Bill to London", "Phone 12345678"]:
            self.assertIsNone(self.draft(dict(LINE, requirements=[detail]))["preview"])
        self.assertIsNone(intake.draft("test", {}, self.db, extracted=forged)["preview"])
        old = next(build.definitions(1))
        self.assertFalse(runtime.vendor_fields(old, dict(region="BE", country="DE", postal_code="10115")))

    def test_adapter(self):
        client = Mock()
        response = client.responses.create.return_value
        response.status, response.output_text = "completed", json.dumps(LINE)
        result = intake.draft("Example A please", PROFILE, self.db, client=client, model="mock")
        self.assertEqual(result["status"], "preview")
        kwargs = client.responses.create.call_args.kwargs
        self.assertFalse(kwargs["store"])
        self.assertEqual(kwargs["input"], "Example A please")
        self.assertNotIn("Example Person", str(kwargs))
        response.status = "incomplete"
        self.assertEqual(intake.draft("test", PROFILE, self.db, client=client, model="mock")["status"], "review")

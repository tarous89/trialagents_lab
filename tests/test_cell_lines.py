import io
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from cell_lines import build, registry
from cell_lines.runtime import active, prefill, validate, validate_items, vendor_fields

T = {t["subtype"]: t for t in build.definitions(1)}
COMMON = dict(original_name="Example", quote_type="budgetary", buyer_type="university",
              end_user="buyer", intended_use=["noncommercial_research"], third_party_access="none",
              country="DE", postal_applicable="yes", postal_code="01234", delivery_priority="flexible",
              price_basis="delivered_itemized", supplier_policy="all_eligible", alternatives="none",
              docs="none")
ITEM = dict(identity_basis="confirmed_name", confirmed_label="Example", confirmed_species="Human",
            source_rule="any_approved_source", format="cryopreserved", quantity=1, unit="vial",
            lot_rule="any", auth="identity_report", myco="report")
EXTRA = {
    "established": dict(variant="reference_line"),
    "catalog_derivative": dict(derivative_reference="EX-1", control_option="none"),
    "hybridoma": dict(clone_id="CL-1"),
    "pluripotent_stem": dict(stem_type="ipsc", stem_reference="EX-2", agreement_status="unknown"),
    "primary_cells": dict(cell_type="Example", source_tissue="Example", donor_basis="either",
                          allocation="total", matching="none", name="Example", species="Human"),
    "panel": dict(set_type="matched_pair", component_ids=["a","b"], set_count=1, set_name="Example pair",
                  completion_rule="complete_only", pricing="both", delivery="together"),
}


def sample(kind="established", key="a", count=1, **answers):
    context = {"app_data.item.id": key, "app_data.organization.currency": "EUR",
               "app_data.organization.region": "Berlin", "app_data.request.item_count": count,
               "app_data.request.identity_mode": "trialagents_intermediary"}
    user = {**COMMON, **({} if kind == "panel" else ITEM), **EXTRA[kind], **answers}
    if count > 1:
        user["partial_award"] = "all_items_together"
    return prefill(T[kind], user, context)[0]


def check_fields(case, fields):
    keys = {f["key"]: f for f in fields}
    case.assertEqual(len(keys), len(fields))

    def predicate(expr):
        for op in ("all", "any"):
            if op in expr:
                for sub in expr[op]:
                    predicate(sub)
                return
        parent = keys[expr["field"]]
        for choice in expr.get("in", []) + ([expr["contains"]] if "contains" in expr else []):
            case.assertIn(choice, parent["choices"])

    for f in fields:
        case.assertIn(f["population"], ["LLM", "deterministic"])
        case.assertTrue(f["label"] and f["source"] and f["rule"])
        case.assertEqual("required_if" in f, f["required"] == "Conditional")
        for rule in ("required_if", "visible_if"):
            if rule in f:
                predicate(f[rule])
        if "min_if" in f:
            predicate(f["min_if"]["when"])
        if "fields" in f:
            check_fields(case, f["fields"])


class TestContracts(unittest.TestCase):
    def test_templates(self):
        self.assertEqual(len(T), 6)
        for k, t in T.items():
            with self.subTest(template=k):
                check_fields(self, t["fields"])
                self.assertEqual(validate(t, sample(k, "current"), "preview"), {})
                if k in {"panel", "primary_cells"}:
                    self.assertFalse(any(f["source"].startswith("cellosaurus.") for f in t["fields"]))

    def test_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "t.sqlite"
            build.build(path, version=1)
            with sqlite3.connect(path) as con:
                rows = con.execute("SELECT definition FROM template_version").fetchall()
                self.assertEqual([json.loads(r[0]) for r in rows], list(T.values()))
            con.close()
            with self.assertRaises(FileExistsError):
                build.build(path, version=1)
            bad = Path(tmp) / "broken.sqlite"
            with self.assertRaises(ValueError):
                build.build(bad, path, version=1)
            self.assertFalse(bad.exists())

    def test_dependent_fields(self):
        t = T["established"]
        v = sample(delivery_priority="hard_deadline", unit="pack", pack_rule="specified",
                   lot_rule="specific_lot", passage_rule="range", passage_min=0,
                   minimum_viability_pct=101, docs="custom", requirements=[{"kind":"other"}])
        e = validate(t, v)
        for k in ["arrival_date","lot_reference","units_per_pack","passage_max",
                  "minimum_viability_pct","requirements.0.document_name"]:
            self.assertIn(k, e)
        self.assertNotIn("passage_min", e)
        v.update(unit="vial", units_per_pack=5, passage_max=0)
        self.assertNotIn("units_per_pack", active(t["fields"], v, "specification")[1])
        self.assertNotIn("passage_max", validate(t, v))
        self.assertIn("passage_max", validate(t, {**v, "passage_min":1}))

    def test_privacy_and_stages(self):
        t = T["established"]
        v = sample(budget=0, quote_type="formal", notes="private", docs="custom",
                   requirements=[{"kind":"lot_coa","budget":300}])
        self.assertNotIn("identity_mode", validate(t,v))
        self.assertIn("identity_mode", validate(t,v,"preview"))
        self.assertIn("organization", validate(t,{**v,"identity_mode":"named_buyer"},"preview"))
        projection = vendor_fields(t, {**v, "organization":"Hidden", "unknown":"Hidden"})
        self.assertFalse({"budget","notes","organization","unknown"} & projection.keys())
        self.assertEqual(projection["requirements"], [{"kind":"lot_coa"}])

    def test_subtypes(self):
        for k, changes, missing in [
            ("catalog_derivative", {"control_option":"both"}, "control_pricing"),
            ("established", {"variant":"named_clone"}, "variant_id"),
            ("primary_cells", {"allocation":"per_donor"}, "donor_count"),
            ("primary_cells", {"allocation":"per_pool"}, "pool_count"),
            ("primary_cells", {"matching":"distinct_donors","donor_count":1}, "donor_count"),
            ("panel", {"set_type":"catalog_panel"}, "panel_catalog"),
            ("panel", {"component_ids":["x","x"]}, "component_ids"),
        ]:
            self.assertIn(missing, validate(T[k], sample(k, **changes)))

    def test_panel(self):
        items = [(T[k],sample(k,i,2)) for k,i in [
            ("panel","p"), ("established","a"), ("hybridoma","b")]]
        self.assertEqual(validate_items(items), {})
        items[0][1]["component_ids"] = ["a","nonexistent"]
        self.assertIn("p.component_ids", validate_items(items))

    def test_identity(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE registry_release(version TEXT)")
        db.execute("INSERT INTO registry_release VALUES ('fixture')")
        stream = io.StringIO("".join(
            f"ID   Example-{i}\nAC   CVCL_00{i}X\nAS   CVCL_10{i}X\nSY   Shared; Example{i}\n"
            f"OX   NCBI_TaxID=9606; ! Human\nCA   Cancer cell line\n"
            + ("CC   Caution: Test.\n" if i == 3 else "") + "//\n" for i in [1,2,3]))
        registry.create_index(db, stream)
        self.assertEqual(registry.resolve(db,"shared")["status"],"ambiguous")
        self.assertEqual(registry.resolve(db,"unknown")["status"],"unresolved")
        self.assertEqual(registry.resolve(db,"Example3")["status"],"review")
        self.assertEqual(registry.identify(db,"Example2","CVCL_001X")["status"],"conflict")
        a = dict(original_name="Shared", selected_accession="RRID:CVCL_101X",
                 identity_basis="registry", species=["Forged"], name="Forged")
        v, origins, r = prefill(T["established"], a, {}, db)
        self.assertEqual(r["status"],"resolved")
        self.assertEqual(v["name"],"Example-1")
        self.assertEqual(v["species"],["Human"])
        self.assertEqual(v["cellosaurus_id"],"CVCL_001X")
        self.assertEqual(origins["species"],"cellosaurus.OX")
        self.assertEqual(prefill(T["primary_cells"], a, {}, db)[2]["status"],"not_applicable")
        self.assertEqual(prefill(T["established"], a, {})[2]["status"],"unavailable")

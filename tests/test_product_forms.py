from datetime import date
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock

from antibodies import build as antibody
from cell_lines import build as cell
from product_forms import build, intake, runtime


T = {t["product_id"]: t for t in build.definitions()}
APP = {"app_data.organization.country": "DE", "app_data.item.id": "line-1",
       "app_data.organization.currency": "EUR"}
NAMED = {**APP, "app_data.request.identity_mode": "named_buyer",
         "app_data.organization.sender_name": "Example University", "user_data.name": "Alex Buyer"}
EXACT = {"catalog_owner": "Example Brand", "catalog_id": "001-A"}
TODAY = date(2026, 12, 20)


def draft(pid, ctx=APP, sentence="Please quote this.", **answers):
    return intake.draft(sentence, ctx, extracted={"subtype": pid, **answers}, today=TODAY)


def minimum(t):
    fields = {
        "reference": {"product_name": "Published reference"},
        "molecule": {"product_name": "Named product"},
        "enzyme": {"enzyme_name": "Named product"},
        "service": {},
        "assay": {"assay_name": "Example assay"},
        "source": {"species": "Mouse"},
        "marker": {"size_range": "Commercial range A"},
        "plate": {"well_count": 96},
        "fit": {"fit": "Fits model X"},
        "capacity": {"capacity": "1.5 mL"},
        "glove": {"size": "M"},
    }[t["group"]]
    if "format_label" in t:
        fields["format"] = "Example format"
    if t["product_id"] in ("elisa_kit", "non_elisa_immunoassay"):
        fields["species"] = "Mouse"
    return fields


class ProductForms(unittest.TestCase):
    def test_exact_menu_coverage_and_field_contract(self):
        master = json.loads((build.ROOT.parent / "vendor_data/products.json").read_text())
        wanted = {(cat, pid, name) for cat, (_, products) in master.items()
                  if cat not in ("cells", "antibodies") for pid, name in products.items()}
        self.assertEqual(wanted, {(t["category_id"], p, t["template_name"]) for p, t in T.items()})
        self.assertEqual(len(T), 40)
        self.assertEqual(len({t["group"] for t in T.values()}), 11)
        for pid, t in T.items():
            self.assertEqual(t["version"], 2)
            self.assertEqual(t["sections"], antibody.load("templates")["sections"])
            props = intake.schema(pid)["properties"]
            self.assertEqual(set(props), {"subtype", "anonymous"} |
                             {f["key"] for f in t["fields"] if f["population"] == "LLM"})
            self.assertFalse({"identity_mode", "organization", "contact_name", "country",
                              "catalog_review", "budget", "item_id", "item_count"} & props.keys())
            for f in t["fields"]:
                self.assertTrue(all(f[k] for k in ("key", "label", "scope", "stage", "section", "level",
                                "source", "source_kind", "rule", "control", "ai_instruction")))
                self.assertIs(type(f["sent_to_vendor"]), bool)
                self.assertEqual("required_if" in f, f["required"] == "Conditional")

    def test_minimum_and_missing_inputs_for_every_product(self):
        for pid, t in T.items():
            with self.subTest(pid=pid):
                answers = minimum(t)
                result = draft(pid, **answers)
                self.assertEqual(result["status"], "preview", result)
                preview = result["preview"]
                self.assertEqual(preview["product"], t["template_name"])
                self.assertFalse({"country", "contact_name", "item_id", "organization", "quantity"} & preview.keys())
                self.assertEqual(set(result["origins"]), set(result["values"]))
                self.assertIn("price_request" if t["group"] == "service" else "quantity_request", preview)
                for k in answers:
                    missing = draft(pid, **{x: v for x, v in answers.items() if x != k})
                    self.assertEqual(missing["errors"], {k: "required"})
                    self.assertEqual(len(missing["questions"]), 1)
                    self.assertIsNone(missing["preview"])

    def test_reviewed_reference_all_38_goods(self):
        for pid, t in T.items():
            if t["group"] == "service":
                continue
            with self.subTest(pid=pid):
                ctx = {**APP, "vendor_catalog.review": "confirmed", "vendor_catalog.product_id": pid,
                       **{"vendor_catalog." + k: v for k, v in EXACT.items()}}
                self.assertEqual(draft(pid, ctx, **EXACT)["preview"]["catalog_id"], "001-A")
                self.assertEqual(draft(pid, ctx, catalog_id="001-A")["errors"], {"catalog_owner": "required"})
                for patch in ({"vendor_catalog.product_id": "other"}, {"vendor_catalog.catalog_id": "1-A"},
                              {"vendor_catalog.catalog_owner": "Another"}, {"vendor_catalog.review": None}):
                    self.assertIsNone(draft(pid, {**ctx, **patch}, **EXACT, catalog_review="confirmed")["preview"])
                self.assertEqual(draft(pid, ctx, **EXACT, **minimum(t))["lookup"]["status"], "conflict")
                ctx.update({"vendor_catalog." + k: v for k, v in minimum(t).items()})
                self.assertEqual(draft(pid, ctx, **EXACT, **minimum(t))["status"], "preview")

    def test_amount_pack_dependencies_and_units(self):
        def gloves(**answers):
            return draft("lab_glove", size="S", **answers)
        self.assertEqual(gloves(quantity=1)["errors"], {"unit": "required"})
        self.assertIn("quantity", gloves(unit="pair")["errors"])
        for bad in (0, -1, True, 1.5, float("nan")):
            self.assertIn("quantity", gloves(quantity=bad, unit="box")["errors"])
        self.assertIn("unit", gloves(quantity=2, unit="mg")["errors"])
        self.assertIn("pack_unit", gloves(quantity=2, unit="pack", pack_size=10)["errors"])
        self.assertIn("pack_size", gloves(quantity=2, unit="pack", pack_unit="pair")["errors"])
        self.assertIn("pack_size", gloves(quantity=2, unit="pack", pack_size=1.5, pack_unit="pair")["errors"])
        self.assertIsNone(gloves(quantity=2, unit="box", pack_size=3)["preview"])
        p = gloves(quantity=2, unit="boxes", pack_size=100, pack_unit="pieces")["preview"]
        self.assertEqual((p["unit"], p["pack_size"], p["pack_unit"]), ("box", 100, "item"))
        self.assertIn("pack_unit", gloves(quantity=2, unit="box", pack_size=100, pack_unit="box")["errors"])
        p = gloves(quantity=2, unit="packs", pack_size=50, pack_unit="pairs")["preview"]
        self.assertEqual((p["quantity"], p["unit"], p["pack_size"], p["pack_unit"]), (2, "pack", 50, "pair"))
        p = draft("native_protein", product_name="Example", quantity=1.5, unit="µg")["preview"]
        self.assertEqual(p["unit"], "ug")
        self.assertEqual(draft("extracted_rna", species="murine")["preview"]["species"], "Mouse")

    def test_domain_and_request_validation(self):
        for bad in (0, 1.1, "96", True):
            self.assertIn("well_count", draft("microplate", well_count=bad)["errors"])
        for bad in ("0 mL", "5", "20-10 mL"):
            self.assertIn("capacity", draft("sample_vial", capacity=bad)["errors"])
        self.assertEqual(draft("pipette_tip", capacity="5–20 µL")["status"], "preview")
        self.assertIn("arrival_date", draft("lab_glove", size="M", arrival_date="2026-01-01")["errors"])
        ctx = {**APP, "app_data.request.reply_by": "2027-02-01"}
        self.assertIn("reply_by", draft("lab_glove", ctx, size="M", arrival_date="2027-01-01")["errors"])
        self.assertIn("preferences", draft("lab_glove", size="M", preferences=["Blue"],
                                          requirements=["blue"])["errors"])
        self.assertIsNone(draft("microplate", well_count=96, size="XL")["preview"])
        self.assertIsNone(draft("microplate", {**APP, "app_data.item.product_id": "lab_glove"},
                                well_count=96)["preview"])
        self.assertIsNone(draft("enzymes")["preview"])

    def test_profile_privacy_and_stages(self):
        p = draft("lab_glove", NAMED, size="S", contact_name="Forged", country="US", budget="500")
        self.assertEqual(p["values"]["country"], "DE")
        self.assertEqual(p["preview"]["contact_name"], "Alex Buyer")
        self.assertNotIn("budget", p["values"])
        anon = draft("lab_glove", NAMED, "Quote anonymously", size="S")
        self.assertNotIn("organization", anon["values"])
        self.assertNotIn("contact_name", anon["preview"])
        self.assertNotIn("country", anon["preview"])
        for text in ("Alex Buyer", "Buyer@example.org", "Budget 400", "Ship to home", "Phone 123456789"):
            p = draft("lab_glove", NAMED, size="S", preferences=[text], anonymous=True)
            self.assertIsNone(p["preview"])
            self.assertNotIn(text, str(p))
        missing = draft("lab_glove", {}, size="S")
        self.assertEqual(missing["errors"], {"country": "required"})
        self.assertFalse(runtime.validate(T["lab_glove"], missing["values"]))
        self.assertEqual(draft("lab_glove", {"user_selection.country": "PL"}, size="S")
                         ["origins"]["country"], "user_selection.country")

    def test_service_pricing_privacy(self):
        for pid in ("gene_synthesis", "custom_peptide"):
            self.assertEqual(draft(pid)["preview"]["pricing_basis"], "indicative_rates")
            self.assertIn("quote_reference", draft(pid, pricing_basis="previous_quote")["errors"])
            self.assertIsNone(draft(pid, quote_reference="Q-29")["preview"])
            self.assertEqual(draft(pid, NAMED, quote_reference="Q-29")["preview"]["quote_reference"], "Q-29")
            self.assertIsNone(draft(pid, NAMED, quote_reference="Q-29", pricing_basis="indicative_rates")["preview"])
            self.assertIsNone(draft(pid, **EXACT)["preview"])
            self.assertIsNone(draft(pid, design="confidential")["preview"])

    def test_batch_across_all_three_template_families(self):
        from antibodies import runtime as ab_runtime
        from cell_lines import runtime as cell_runtime
        ab = next(t for t in antibody.definitions() if t["subtype"] == "primary")
        primary = next(t for t in cell.definitions() if t["subtype"] == "primary_cells")
        ctx = {**APP, "app_data.request.item_count": 3}
        items = [(T["lab_glove"], draft("lab_glove", ctx, size="M")["values"]),
                 (ab, ab_runtime.prefill(ab, {"target": "Example", "reactivity": ["Example"],
                     "applications": ["Example"]}, {**ctx, "app_data.item.id": "ab"})[0]),
                 (primary, cell_runtime.prefill(primary, {"species": "Example", "cell_type": "Type A",
                     "source_tissue": "Source A"}, {**ctx, "app_data.item.id": "cell"})[0])]
        self.assertEqual(runtime.validate_items(items, "preview"), {})
        del items[1][1]["target"]
        self.assertIn("ab.target", runtime.validate_items(items, "preview"))

    def test_batch_and_optional_adapter(self):
        a = {**APP, "app_data.request.item_count": 2}
        b = {**a, "app_data.item.id": "line-2"}
        items = [(T["lab_glove"], draft("lab_glove", a, size="S")["values"]),
                 (T["microplate"], draft("microplate", b, well_count=96)["values"])]
        self.assertFalse(runtime.validate_items(items, "preview"))
        items[1][1]["country"] = "FR"
        self.assertIn("line-2.country", runtime.validate_items(items, "preview"))
        self.assertIn("1.item_id", runtime.validate_items(items[:1] * 2))
        client = Mock()
        result = client.responses.create.return_value
        result.status = "completed"
        result.output_text = '{"subtype":"lab_glove","size":"L"}'
        self.assertEqual(intake.draft("Large lab gloves", NAMED, client=client, model="test")["status"], "preview")
        call = client.responses.create.call_args.kwargs
        self.assertFalse(call["store"])
        self.assertNotIn("Alex Buyer", str(call))
        result.status = "incomplete"
        self.assertIsNone(intake.draft("Sample", APP, client=client, model="test")["preview"])

    def test_combined_install_export_and_conflict_rollback(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        for module in (cell, antibody):
            for version in (1, 2):
                module.install(db, version)
        build.install(db)
        build.install(db)
        self.assertEqual(db.execute("SELECT count(*) FROM template_version").fetchone()[0], 58)
        db.execute("DELETE FROM template_version WHERE template_id='dna.plasmid'")
        db.execute("UPDATE template_version SET template_name='Changed' WHERE template_id='consumables.lab_glove'")
        with self.assertRaises(ValueError):
            build.install(db)
        self.assertEqual(db.execute("SELECT count(*) FROM template_version").fetchone()[0], 57)
        with tempfile.TemporaryDirectory() as tmp:
            dst = Path(tmp) / "forms.sqlite"
            export = Path(tmp) / "json"
            build.build(dst, export)
            self.assertEqual(len(list(export.glob("*.json"))), 40)
            for t in T.values():
                self.assertEqual(json.loads((export / (t["template_id"] + ".json")).read_text()), t)
            with self.assertRaises(FileExistsError):
                build.build(dst)

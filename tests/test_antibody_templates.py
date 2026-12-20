from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from antibodies import build, registry
from antibodies.runtime import active, prefill, validate, validate_items, vendor_fields
from cell_lines import build as cell_build

T = {t["subtype"]: t for t in build.definitions(1)}
TODAY = date(2026, 12, 20)
CONTEXT = {"app_data.item.id": "a", "app_data.request.item_count": 1,
           "app_data.organization.currency": "EUR", "app_data.organization.region": "Berlin",
           "app_data.request.identity_mode": "trialagents_intermediary",
           "app_data.request.reply_by": "2027-01-03"}
COMMON = dict(original_name="Buyer request", quote_type="budgetary", buyer_type="university",
              end_user="buyer", intended_use=["noncommercial_research"], third_party_access="none",
              country="DE", postal_applicable="yes", postal_code="01234", delivery_priority="flexible",
              price_basis="delivered_itemized", supplier_policy="all_eligible", docs="none",
              quantity=1, unit="mg")
SPEC = dict(applications=["Buyer application"], host="no_preference", clonality="no_preference")
EXTRA = {
    "exact": dict(identity_basis="exact_catalog", catalog_owner="Millipore", catalog_id="AB1542"),
    "primary": dict(**SPEC, target="Buyer target", reactivity=["Species A"]),
    "secondary": dict(**SPEC, recognized_species=["Species B"], recognized_class="IgG"),
}


def sample(kind="primary", db=None, context=None, **changes):
    return prefill(T[kind], {**COMMON, **EXTRA[kind], **changes}, {**CONTEXT, **(context or {})}, db)[0]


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
        case.assertIn(f["population"], ("LLM", "deterministic"))
        case.assertIs(type(f["sent_to_vendor"]), bool)
        case.assertTrue(f["label"] and f["source"] and f["rule"])
        case.assertEqual("required_if" in f, f["required"] == "Conditional")
        for rule in ("required_if", "visible_if", "integer_if"):
            if rule in f:
                predicate(f[rule])
        if "default" in f:
            case.assertIn(f["default"], f["choices"])
        if f["type"] == "records":
            check_fields(case, f["fields"])


class AntibodyTemplates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        path = Path(tmp.name) / "reference.sqlite"
        sample_csv = Path(registry.__file__).with_name("resolver_sample.csv")
        registry.build(sample_csv, path, origin="resolver-sample", retrieved="2026-12-20")
        cls.db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        cls.addClassCleanup(cls.db.close)

    def test_definitions_and_required_fields(self):
        self.assertEqual(set(T), set(EXTRA))
        for kind, t in T.items():
            with self.subTest(kind=kind):
                check_fields(self, t["fields"])
                v = sample(kind, self.db)
                self.assertEqual(validate(t, v, "preview", TODAY), {})
                for f in active(t["fields"], v, "preview")[0]:
                    if f["required"] != "Optional":
                        omitted = dict(v)
                        del omitted[f["key"]]
                        self.assertIn(f["key"], validate(t, omitted, "preview", TODAY))

    def test_export_and_shared_template_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out"
            target = Path(tmp) / "ab.sqlite"
            build.build(target, out, version=1)
            for template in T.values():
                path = out / (template["template_id"] + ".json")
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), template)
            with self.assertRaises(FileExistsError):
                build.build(target, version=1)
            shared = Path(tmp) / "shared.sqlite"
            cell_build.build(shared)
            with closing(sqlite3.connect(shared)) as db:
                build.install(db, version=1)
                build.install(db, version=1)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM template_version").fetchone()[0], 9)
                db.execute("DELETE FROM template_version WHERE template_id='ab.exact'")
                db.execute("UPDATE template_version SET definition='{}' WHERE template_id='ab.secondary'")
                with self.assertRaises(ValueError):
                    build.install(db, version=1)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM template_version").fetchone()[0], 8)

    def test_registry_selection_and_provenance(self):
        t = T["exact"]
        answers = dict(**COMMON, identity_basis="rrid", requested_rrid="RRID:AB_90755",
                       rrid="AB_1", catalog_id="stale", registry_vendor="forged", name="inferred")
        v, _, lookup = prefill(t, answers, CONTEXT, self.db)
        self.assertEqual(lookup["status"], "ambiguous")
        self.assertIn("selected_reference", validate(t, v, today=TODAY))
        self.assertFalse({"catalog_id", "name", "rrid", "registry_vendor"} & v.keys())
        chosen = next(r for r in lookup["candidates"] if r["vendor"] == "Millipore")
        answers["selected_reference"] = chosen["reference_id"]
        v, origins, lookup = prefill(t, answers, CONTEXT, self.db)
        self.assertEqual(validate(t, v, "preview", TODAY), {})
        self.assertEqual((v["registry_vendor"], v["rrid"]), ("Millipore", "AB_90755"))
        self.assertEqual(origins["rrid"], "antibody_registry.rrid")
        self.assertFalse(lookup["record"]["verified"])
        self.assertNotIn("selected_reference", vendor_fields(t, v))
        self.assertEqual(vendor_fields(t, v)["reference_purpose"], "exact")
        answers["requested_rrid"] = "AB_9999"
        v, _, lookup = prefill(t, answers, CONTEXT, self.db)
        self.assertEqual(lookup["status"], "conflict")
        self.assertNotIn("rrid", v)
        self.assertIn("selected_reference", validate(t, v, today=TODAY))

    def test_catalog_review_and_examples(self):
        t = T["exact"]
        ctx = {"vendor_catalog.review": "confirmed", "vendor_catalog.catalog_owner": "Millipore",
               "vendor_catalog.catalog_id": "001-A"}
        v = sample("exact", self.db, catalog_id="001-B", catalog_review="confirmed", context=ctx)
        self.assertEqual(validate(t, v, today=TODAY), {})
        self.assertIn("catalog_review", validate(t, v, "preview", TODAY))
        ok = sample("exact", self.db, catalog_id="001-A", context=ctx)
        self.assertEqual(validate(t, ok, "preview", TODAY), {})
        self.assertEqual(ok["catalog_id"], "001-A")
        for field in ("catalog_id", "catalog_owner"):
            self.assertIn(field, validate(t, sample("exact", **{field: ""}), today=TODAY))
        for bad in ("CVCL_1234", "AB_", 100, "AB_2!"):
            v = sample("exact", self.db, identity_basis="rrid", requested_rrid=bad)
            self.assertIn("requested_rrid", validate(t, v, today=TODAY))
        v = sample("primary", self.db, **EXTRA["exact"])
        self.assertEqual(vendor_fields(T["primary"], v)["reference_purpose"], "example_only")
        self.assertIn("target", validate(T["primary"], dict(v, target=""), today=TODAY))

    def test_specification_dependencies(self):
        for kind, changes, errors in [
            ("primary", dict(target="", reactivity=[], applications=[]), ["target","reactivity","applications"]),
            ("primary", dict(host="specified", clone_id="C", clonality="polyclonal"),
             ["host_species","clone_id","clone_id_priority"]),
            ("primary", dict(validation="specific_criteria", epitope="A", formulation="B"),
             ["validation_criteria","epitope_priority","formulation_priority"]),
            ("secondary", dict(recognized_species=[], recognized_class="subclass", adsorption=["Example"]),
             ["recognized_species","recognized_detail","adsorption_priority"]),
            ("primary", dict(conjugation="specified", concentration=0),
             ["conjugate","conjugation_priority","concentration","concentration_unit","concentration_priority"]),
            ("exact", dict(variant_rule="specified", alternatives="quote_separately", role="primary"),
             ["variant","allowed_differences","target","reactivity"]),
            ("primary", dict(reactivity=["One", " one "], applications=[""]), ["reactivity","applications"]),
        ]:
            with self.subTest(changes=changes):
                actual = validate(T[kind], sample(kind, self.db, **changes), today=TODAY)
                self.assertEqual(set(actual), set(errors))

    def test_prune_hidden_fields(self):
        v = sample("exact", self.db, alternatives="none", role="secondary", recognized_species=["old"],
                   recognized_class="other", recognized_detail="old", clone_id="old", clone_id_priority="required",
                   host="specified", host_species=["old"], allowed_differences=["old"],
                   conjugation="unconjugated", conjugate="old", conjugation_priority="required")
        self.assertEqual(validate(T["exact"], v, "preview", TODAY), {})
        self.assertFalse({"role","recognized_species","recognized_detail","clone_id_priority","clone_id",
                          "host","host_species","conjugate","allowed_differences"} & v.keys())
        self.assertEqual(v["conjugation"], "unconjugated")

    def test_quantity_and_lot(self):
        for unit, qty in (("mg", 0), ("ug", -1), ("vial", 1.1), ("test", 0.1),
                          ("mg", True), ("mg", float("inf")), ("mg", "1")):
            self.assertIn("quantity", validate(T["primary"], sample(unit=unit, quantity=qty), today=TODAY))
        v = sample(quantity=1.5, unit="pack", lot_rule="specific_lot")
        self.assertEqual(set(validate(T["primary"], v, today=TODAY)),
                         {"quantity", "pack_size", "pack_unit", "lot_reference"})
        v.update(quantity=2, pack_size=0.25, pack_unit="vial", lot_reference="private")
        self.assertIn("pack_size", validate(T["primary"], v, today=TODAY))
        v["pack_unit"] = "mg"
        self.assertEqual(validate(T["primary"], v, today=TODAY), {})
        self.assertNotIn("lot_reference", vendor_fields(T["primary"], v))

    def test_private_data_and_evidence(self):
        t = T["primary"]
        row = dict(kind="lot_coa", scope="product", priority="required", stage="with_quote", budget=88)
        v = sample(budget=42, quote_type="formal", docs="custom", requirements=[row,dict(row,kind="other")],
                   delivery_priority="hard_deadline", arrival_date="2027-01-01", contact_email="private")
        errors = validate(t, v, "preview", TODAY)
        for key in ["reply_by","identity_mode","requirements.0.scope","requirements.1.document_name"]:
            self.assertIn(key, errors)
        self.assertNotIn("budget", v["requirements"][0])
        sent = vendor_fields(t, v)
        self.assertFalse({"budget","postal_code","contact_email","original_name","item_id"} & sent.keys())
        self.assertNotIn("budget", sent["requirements"][0])
        v["identity_mode"] = "named_buyer"
        self.assertIn("organization", validate(t,v,"preview",TODAY))
        self.assertIn("postal_code", vendor_fields(t,v))

    def test_fully_specified_and_anonymous_preview(self):
        v = sample("secondary", recognized_class="subclass", recognized_detail="Buyer subclass",
                   adsorption=["Species C"], adsorption_priority="preferred",
                   host="specified", host_species=["Species D"], clonality="monoclonal",
                   clone_id="C-01", clone_id_priority="required", conjugation="specified",
                   conjugate="Label X", conjugation_priority="required",
                   concentration=0.5, concentration_unit="mg/mL", concentration_priority="preferred",
                   validation="specific_criteria", validation_criteria="Buyer criteria",
                   docs="custom", requirements=[dict(kind="other", document_name="Buyer document",
                       scope="product", priority="preferred", stage="before_order")])
        self.assertEqual(validate(T["secondary"], v, "preview", TODAY), {})
        self.assertEqual(vendor_fields(T["secondary"], v)["conjugate"], "Label X")
        self.assertEqual(v["reply_by"], CONTEXT["app_data.request.reply_by"])
        self.assertEqual(v["alternatives"], "none")

    def test_stages_and_default_overrides(self):
        t = T["primary"]
        v = sample(region="Buyer region", currency="GBP", reply_by="2027-01-02",
                   delivery_priority="preferred_date", arrival_date="2027-01-05",
                   supplier_policy="named_only", supplier_ids=["forged"],
                   context={"app_data.request.identity_mode":"named_buyer"})
        self.assertEqual((v["region"], v["currency"], v["reply_by"]),
                         ("Buyer region", "GBP", "2027-01-02"))
        self.assertEqual(validate(t, v, today=TODAY), {})
        self.assertTrue({"supplier_ids", "organization", "contact_name", "contact_email"}
                        <= validate(t, v, "preview", TODAY).keys())
        self.assertNotIn("supplier_ids", v)
        v.update(reply_by="2020-01-01", country="USA", currency="gbp", budget=-1)
        self.assertTrue({"country","reply_by","currency","budget"} <= validate(t,v,today=TODAY).keys())

    def test_request_consistency(self):
        items = [(T[k],sample(k, context={"app_data.item.id":k,"app_data.request.item_count":2},
                              partial_award="split_allowed")) for k in ("primary","secondary")]
        self.assertEqual(validate_items(items, "preview", TODAY), {})
        items[1][1].update(currency="USD", quantity=1.5, unit="vial")
        errors = validate_items(items, "preview", TODAY)
        self.assertIn("secondary.currency", errors)
        self.assertIn("secondary.quantity", errors)
        self.assertIn("1.item_id", validate_items([items[0],items[0]], today=TODAY))

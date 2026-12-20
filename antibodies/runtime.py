"""Form contract for antibody RFQs. No network, supplier qualification or sending."""
import hashlib
import json

from cell_lines import runtime as forms
from cell_lines.runtime import active, matches, present

from . import registry


def _lookup(answers, db):
    basis = answers.get("identity_basis")
    if basis not in ("rrid", "exact_catalog", "name"):
        return {"status": "not_applicable"}
    if db is None or db.execute("""SELECT count(*) FROM sqlite_master WHERE type='table'
            AND name IN ('ab_reference','ab_release')""").fetchone()[0] != 2:
        return {"status": "unavailable"}
    release = db.execute("SELECT sha256 FROM ab_release").fetchall()
    if len(release) != 1:
        return {"status": "unavailable"}
    digest = release[0][0]
    query = (dict(rrid=answers.get("requested_rrid")) if basis == "rrid" else
             dict(vendor=answers.get("catalog_owner"), catalog=answers.get("catalog_id")))
    if basis == "name":
        query = dict(name=answers.get("product_name"))
    if not all(isinstance(s, str) and s.strip() for s in query.values()):
        return {"status": "unresolved"}
    try:
        rows = registry.references(db, **query)
    except ValueError:
        return {"status": "unresolved"}
    candidates = []
    for row in rows:
        binding = json.dumps([digest, query, row], sort_keys=True, ensure_ascii=False)
        candidates.append(dict(row, reference_id=hashlib.sha256(binding.encode()).hexdigest()))
    result = {"candidates": candidates, "sha256": digest}
    selected = answers.get("selected_reference")
    if present(selected):
        candidates = [r for r in candidates if r["reference_id"] == selected]
        if not candidates:
            return dict(result, status="conflict")
    if not candidates:
        return dict(result, status="unresolved")
    if len(candidates) != 1:
        return dict(result, status="ambiguous")
    row = candidates[0]
    if not all(present(row[k]) for k in ("vendor", "catalog", "citation")):
        return dict(result, status="incomplete")
    return dict(result, status="resolved", record=row)


def prefill(template, answers, context, db=None):
    """Call on each edit with buyer answers and server-owned, item-scoped context."""
    lean = template["version"] in (2, 3)
    if lean:
        answers = dict(answers)
        basis = None
        if template["subtype"] == "exact":
            if present(answers.get("requested_rrid")):
                basis = "rrid"
            elif present(answers.get("catalog_owner")) or present(answers.get("catalog_id")):
                basis = "exact_catalog"
            else:
                basis = "name"
        answers["identity_basis"] = basis
        answers["selected_reference"] = context.get("user_selection.selected_reference")
    else:
        basis = answers.get("identity_basis")
    lookup = _lookup(answers, db)
    facts = {**lookup.get("record", {}), "status": lookup["status"], "sha256": lookup.get("sha256")}
    facts["selection_required"] = "yes" if len(lookup.get("candidates", [])) > 1 else "no"
    reviewed = (basis == "exact_catalog" and context.get("vendor_catalog.review") == "confirmed"
                and all(isinstance(answers.get(k), str) and answers[k].strip()
                        and answers[k] == context.get("vendor_catalog." + k)
                        for k in ("catalog_owner", "catalog_id")))
    values, origins = {}, {}
    for field in template["fields"]:
        key, src = field["key"], field["source"]
        if field["population"] == "LLM":
            value = answers.get(key)
        elif src == "app_data.item.identity_basis":
            value = basis
        elif src.startswith("app_data.template."):
            value = template[src.split(".")[-1]]
        elif src.startswith("antibody_registry."):
            value = facts.get(src.split(".")[-1])
        elif src.startswith("vendor_catalog."):
            value = context.get(src) if reviewed else None
        else:
            value = context.get(src)
        if lean and "fallback" in field and present(context.get(field["fallback"]["source"])):
            src = field["fallback"]["source"]
            value = context[src]
        elif not lean and "fallback" in field and present(answers.get(key)):
            value, src = answers[key], field["fallback"]["source"]
        if not present(value) and "default" in field:
            value, src = field["default"], "template.default"
        if present(value):
            values[key], origins[key] = value, src
    visible, clean = active(template["fields"], values, "preview")
    # Keep only declared, active document fields, even in the stored request revision.
    for field in visible:
        key = field["key"]
        if field["type"] == "records" and isinstance(clean.get(key), list):
            clean[key] = [active(field["fields"], row, "preview")[1] if isinstance(row, dict)
                          else row for row in clean[key]]
    return clean, {k: origins[k] for k in clean}, lookup


def validate(template, values, stage="specification", today=None):
    """Run after prefill. Validate only the visible answers for this stage."""
    fields, data = active(template["fields"], values, stage)
    errors = forms.validate(template, data, stage, today)
    get = data.get
    subtype = template["subtype"]
    if get("category") != subtype:
        errors["category"] = "template mismatch"
    if template["version"] == 1 and subtype != "exact" and get("role") != subtype:
        errors["role"] = "template mismatch"
    for field in fields:
        key = field["key"]
        if "paired_with" in field and present(get(field["paired_with"])) and not present(get(key)):
            errors[key] = "required"
        if key in errors or not present(get(key)):
            continue
        if "integer_if" in field and matches(field["integer_if"], data) and int(get(key)) != get(key):
            errors[key] = "whole count required"
        if field["type"] == "list":
            if len({s.strip().casefold() for s in get(key)}) != len(get(key)):
                errors[key] = "duplicate value"
    status = get("lookup_status")
    if status in ("ambiguous", "conflict"):
        errors["selected_reference"] = "select one matching Registry record"
    elif status in ("unresolved", "unavailable", "incomplete"):
        if get("identity_basis") in ("rrid", "name") or subtype != "exact":
            errors["lookup_status"] = "unresolved reference, review or remove optional example"
        if present(get("selected_reference")):
            errors["selected_reference"] = "stale selection"
    if status == "resolved" and get("identity_basis") == "rrid" and "requested_rrid" not in errors:
        if registry._identifier(get("requested_rrid")) != get("rrid"):
            errors["rrid"] = "reference mismatch"
    if get("identity_basis") == "exact_catalog" and status == "resolved":
        for key, actual in (("catalog_owner", "registry_vendor"), ("catalog_id", "registry_catalog")):
            if key not in errors and actual not in errors:
                left, right = get(key).strip(), get(actual)
                if key == "catalog_owner":
                    left, right = left.casefold(), right.casefold()
                if left != right:
                    errors[key] = "reference mismatch"
    if (get("identity_basis") == "name" and status == "resolved"
            and "product_name" not in errors and "name" not in errors):
        if not get("name") or get("product_name").strip().casefold() != get("name").casefold():
            errors["product_name"] = "reference mismatch"
    if get("clonality") == "polyclonal" and present(get("clone_id")):
        errors["clone_id"] = "incompatible with polyclonal selection"
    if template["version"] == 1 and "requirements" not in errors and isinstance(get("requirements"), list):
        for i, row in enumerate(get("requirements")):
            if row.get("kind") == "lot_coa" and row.get("scope") != "offered_lot":
                errors[f"requirements.{i}.scope"] = "lot certificate requires offered lot"
    return errors


def validate_items(items, stage="specification", today=None):
    """Enforce request consistency for a list of (template, prefilled item) pairs."""
    errors = forms.validate_items(items, stage, today)
    for template, values in items:
        key = values.get("item_id")
        if isinstance(key, str) and key.strip():
            errors.update({f"{key}.{k}": error for k, error in
                           validate(template, values, stage, today).items()})
    return errors


def vendor_fields(template, values):
    """Preview only. Screen free text and verify eligibility before seeking approval."""
    data = forms.vendor_fields(template, values)
    if template["version"] in (2, 3):
        if values.get("identity_mode") == "named_buyer":
            for key in ("organization", "contact_name"):
                if present(values.get(key)):
                    data[key] = values[key]
        if template["subtype"] != "exact":
            data["antibody_type"] = template["subtype"]
        elif "registry_catalog" in data:
            data["catalog_owner"] = data.pop("registry_vendor")
            data["catalog_id"] = data.pop("registry_catalog")
        if "quantity" not in data:
            data["quantity_request"] = "Please quote available standard pack sizes and prices."
        return data
    if values.get("identity_mode") != "named_buyer":
        for key in ("postal_code", "city_region"):
            data.pop(key, None)
    if values.get("identity_basis") in ("rrid", "exact_catalog"):
        data["reference_purpose"] = "exact" if template["subtype"] == "exact" else "example_only"
    return data

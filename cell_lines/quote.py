"""Cell-specific v2 checks. Identity data never establishes seller eligibility."""
from . import registry


def current(template):
    return template.get("category_id") == "cell" and template.get("version") in (2, 3)


def reviewed(template, answers, context):
    """Only trust review data scoped to this item, category and exact listing."""
    if context.get("vendor_catalog.review") != "confirmed":
        return False
    if context.get("vendor_catalog.subtype") != template["subtype"]:
        return False
    for key in ("catalog_owner", "catalog_id"):
        value = answers.get(key)
        if not isinstance(value, str) or not value.strip() or context.get("vendor_catalog." + key) != value:
            return False
    for key in ("variant_id", "clone_id", "stem_type", "cell_type", "source_tissue", "species"):
        if answers.get(key) and answers[key] != context.get("vendor_catalog." + key):
            return False
    return True


def resolve(template, answers, context, db):
    kind = template["subtype"]
    if kind in ("panel", "primary_cells"):
        return {"status": "not_applicable"}
    query = answers.get("original_name")
    selected = context.get("user_selection.selected_accession")
    if not isinstance(query, str) or not query.strip():
        return {"status": "catalog" if answers.get("catalog_id") else "unresolved"}
    if db is None or not db.execute("SELECT 1 FROM sqlite_master WHERE name='registry_release'").fetchone():
        return {"status": "unavailable"}
    if selected is not None and not isinstance(selected, str):
        return {"status": "conflict"}
    result = registry.identify(db, query, selected)
    if result["status"] != "resolved":
        return result
    record = result["record"]
    category = record["registry_category"]
    stem = category in ("Induced pluripotent stem cell", "Embryonic stem cell")
    hybrid = category == "Hybridoma"
    if ((kind == "hybridoma" and not hybrid) or (kind == "pluripotent_stem" and not stem)
            or (kind == "established" and (stem or hybrid))):
        return {"status": "conflict"}
    if kind == "catalog_derivative" and not record["parent_reference"] and not reviewed(template, answers, context):
        return {"status": "review"}
    for key in ("variant_id", "clone_id"):
        designation = answers.get(key)
        if (isinstance(designation, str) and designation.strip()
                and (key == "clone_id" or answers.get("variant") in ("named_clone", "named_subline"))):
            if registry.normalize(designation) not in (registry.normalize(query), registry.normalize(record["name"])):
                match = registry.resolve(db, designation)
                if match.get("record") != record:
                    return {"status": "conflict"}
    return result


def check(template, valid, errors, stage):
    kind = template["subtype"]
    if valid.get("category") != kind:
        errors["category"] = "template mismatch"
    status = valid.get("lookup_status")
    if status == "ambiguous":
        errors["selected_accession"] = "select one matching line"
    elif status in ("conflict", "review", "unavailable"):
        errors["lookup_status"] = "identity review required"
    elif status == "unresolved" and valid.get("original_name"):
        errors["original_name"] = "confirm the line or give the full catalog reference"
    elif status == "catalog" and not valid.get("catalog_id"):
        errors["catalog_id"] = "required"
    if kind == "panel":
        if valid.get("set_type") == "catalog_panel":
            for key in ("catalog_id", "catalog_owner"):
                if not valid.get(key):
                    errors[key] = "required"
        elif valid.get("catalog_id"):
            errors["set_type"] = "confirm the catalog panel or remove its code"
    if kind == "primary_cells":
        if valid.get("donor_count") and valid.get("donor_basis") == "pooled":
            errors["donor_count"] = "specify a pool size instead"
        if valid.get("pool_count") and valid.get("donor_basis") != "pooled":
            errors["donor_basis"] = "pooled required"
    if "format" in valid.get("checks", []) and (kind == "panel" or valid.get("format") == "any_acceptable"):
        errors["checks" if kind == "panel" else "format"] = "check the specific item format"
    if stage == "preview":
        if "third_party_access" in valid.get("checks", []) and valid.get("third_party_access") == "undecided":
            errors["third_party_access"] = "clarify required access"
        if "intended_use" in valid.get("checks", []) and "other" in valid.get("intended_use", []):
            errors["checks"] = "review other intended use"


def project(template, values, fields):
    """Addresses are excluded from new vendor projections even on pinned v1 drafts."""
    for key in ("region", "postal_code", "city_region", "country", "ship_to", "bill_to",
                "contact_phone", "contact_email", "account_reference"):
        fields.pop(key, None)
    if not current(template):
        return fields
    if values.get("identity_mode") == "named_buyer":
        for key in ("organization", "contact_name"):
            if values.get(key):
                fields[key] = values[key]
    if template["subtype"] != "panel" and "quantity" not in fields:
        fields["quantity_request"] = "Please quote standard pack sizes and prices."
    if template["subtype"] == "panel" and "set_count" not in fields:
        fields["quantity_request"] = "Please quote the price per complete set."
    return fields

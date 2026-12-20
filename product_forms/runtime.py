"""Pure quote logic. The application supplies fresh, item-scoped listing decisions."""
import re

from cell_lines import runtime as forms
from cell_lines.runtime import active, matches, present


def _basis(data):
    return ("exact_catalog" if any(present(data.get(k)) for k in ("catalog_owner", "catalog_id"))
            else "description")


def _review(template, answers, context):
    if template["group"] == "service" or _basis(answers) != "exact_catalog":
        return "not_applicable"
    if not all(present(answers.get(k)) for k in ("catalog_owner", "catalog_id")):
        return "incomplete"
    if context.get("vendor_catalog.review") != "confirmed":
        return "unverified"
    if context.get("vendor_catalog.product_id") != template["product_id"]:
        return "conflict"
    for field in template["fields"]:
        k = field["key"]
        if field["section"] == "Product" and field["population"] == "LLM" and present(answers.get(k)):
            if answers[k] != context.get("vendor_catalog." + k):
                return "conflict"
    return "confirmed"


def prefill(template, answers, context):
    """Rebuild from separate buyer and trusted inputs on every edit."""
    status = _review(template, answers, context)
    values, origins = {}, {}
    for field in template["fields"]:
        k, src = field["key"], field["source"]
        if field["population"] == "LLM":
            value = answers.get(k)
        elif src == "app_data.template.subtype":
            value = template["product_id"]
        elif src == "app_data.item.identity_basis":
            value = _basis(answers)
        elif src == "vendor_catalog.review":
            value = status if status == "confirmed" else None
        else:
            if "fallback" in field and present(context.get(field["fallback"]["source"])):
                src = field["fallback"]["source"]
            value = context.get(src)
        if not present(value) and "default" in field:
            value, src = field["default"], "template.default"
        if present(value):
            values[k], origins[k] = value, src
    if present(answers.get("quote_reference")) and not present(answers.get("pricing_basis")):
        values["pricing_basis"], origins["pricing_basis"] = "previous_quote", "template.dependency"
    _, clean = active(template["fields"], values, "preview")
    return clean, {k: origins[k] for k in clean}, {"status": status}


def validate(template, values, stage="specification", today=None):
    fields, data = active(template["fields"], values, stage)
    errors = forms.validate(template, data, stage, today)
    if data.get("category") != template["product_id"]:
        errors["category"] = "template mismatch"
    if template["group"] != "service" and data.get("identity_basis") != _basis(data):
        errors["identity_basis"] = "rebuild identity after changes"
    for field in fields:
        k = field["key"]
        val = data.get(k)
        if k in errors or not present(val):
            continue
        if "integer_if" in field and matches(field["integer_if"], data) and int(val) != val:
            errors[k] = "whole count required"
        if field["type"] == "list" and len({s.strip().casefold() for s in val}) != len(val):
            errors[k] = "duplicate value"
        if field["type"] in ("text", "code") and field["population"] == "LLM":
            if val.casefold().strip() in {"unknown", "tbd", "n/a", "unspecified", "?"}:
                errors[k] = "please specify"
    if present(data.get("pack_unit")) and data.get("unit") == data["pack_unit"]:
        errors["pack_unit"] = "choose the contents of the container"
    if "capacity" in data and "capacity" not in errors:
        match = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(?:[-–]\s*(\d+(?:[.,]\d+)?)\s*)?"
                             r"(?:[nuµμm]?l|cc)", data["capacity"], re.I)
        if not match or not 0 < float(match[1].replace(",", ".")) <= float((match[2] or match[1]).replace(",", ".")):
            errors["capacity"] = "include a positive volume and unit"
    must = {s.strip().casefold() for s in data.get("requirements", [])} if "requirements" not in errors else set()
    if "preferences" not in errors and any(s.strip().casefold() in must for s in data.get("preferences", [])):
        errors["preferences"] = "also specified as required"
    if stage == "preview" and data.get("quote_reference") and data.get("identity_mode") != "named_buyer":
        errors["quote_reference"] = "an earlier quote could identify the buyer"
    return errors


def validate_items(items, stage="specification", today=None):
    """Apply shared request checks plus each family's own item rules."""
    from antibodies import runtime as antibodies

    items = list(items)
    errors = forms.validate_items(items, stage, today)
    for template, values in items:
        if template["category_id"] == "cell":
            continue  # The shared validator already applies cell rules.
        check = antibodies.validate if template["category_id"] == "ab" else validate
        for key, message in check(template, values, stage, today).items():
            errors[f"{values.get('item_id')}.{key}"] = message
    return errors


def vendor_fields(template, values):
    """Project validated fields for disclosure screening. No supplier authorization."""
    data = forms.vendor_fields(template, values)
    data["product"] = template["template_name"]
    if values.get("identity_mode") == "named_buyer":
        for key in ("organization", "contact_name"):
            if present(values.get(key)):
                data[key] = values[key]
    else:
        data.pop("quote_reference", None)
    if template["group"] == "service":
        data["price_request"] = ("Please refresh the referenced quote and confirm its validity."
                                 if "quote_reference" in data else
                                 "Please share indicative rates, minimum charges and standard lead times.")
    elif "quantity" not in data:
        data["quantity_request"] = "Please quote standard pack sizes, prices and lead times."
    else:
        data["price_request"] = "Please confirm the item, price and lead time for the requested amount."
    return data

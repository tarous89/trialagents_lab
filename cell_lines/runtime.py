"""Pure form logic for the web and MCP adapters. Never authorizes a submission."""
from datetime import date
import math
import re
from urllib.parse import urlsplit

from . import quote, registry


def present(v):
    return v is not None and (bool(v.strip()) if isinstance(v, str) else v != [])


def matches(expr, values):
    if "all" in expr:
        return all(matches(p, values) for p in expr["all"])
    if "any" in expr:
        return any(matches(p, values) for p in expr["any"])
    value = values.get(expr["field"])
    if "present" in expr:
        return present(value) == expr["present"]
    if "in" in expr:
        return value in expr["in"]
    if "contains" in expr:
        return isinstance(value, list) and expr["contains"] in value
    if "gt" in expr:
        return type(value) in (float, int) and value > expr["gt"]
    raise ValueError(f"Unknown predicate {expr}")


def active(fields, values, stage):
    """Prune hidden answers before evaluating conditions dependent on them."""
    if stage not in ("specification", "preview"):
        raise ValueError(stage)
    applicable = [f for f in fields if stage == "preview" or f["stage"] == stage]
    data = {f["key"]: values[f["key"]] for f in applicable if f["key"] in values}
    while True:
        visible = [f for f in applicable
                   if all(matches(f[k], data) for k in ("visible_if", "required_if") if k in f)]
        filtered = {f["key"]: data[f["key"]] for f in visible if f["key"] in data}
        if len(filtered) == len(data):
            return visible, filtered
        data = filtered


def prefill(template, answers, context, db=None):
    """Rebuild from buyer answers and trusted context. Never trust model-supplied facts."""
    fields = template["fields"]
    values, origins = {}, {}
    lookup = {"status": "not_applicable"}
    facts = {}
    lean = quote.current(template)
    if lean:
        lookup = quote.resolve(template, answers, context, db)
        facts["status"] = lookup["status"]
    if (any(f["source"] == "cellosaurus.AC" for f in fields)
            and not lean and answers.get("identity_basis") == "registry"):
        lookup = {"status": "unavailable" if db is None else "unresolved"}
        query = answers.get("original_name")
        selected = answers.get("selected_accession")
        if db is not None and isinstance(query, str) and query.strip():
            if selected is not None and not isinstance(selected, str):
                lookup = {"status": "conflict"}
            elif db.execute("SELECT 1 FROM sqlite_master WHERE name='registry_release'").fetchone():
                lookup = registry.identify(db, query, selected)
            else:
                lookup = {"status": "unavailable"}
    if lookup["status"] == "resolved":
        record = lookup["record"]
        release = db.execute("SELECT version FROM registry_release").fetchone()[0]
        facts.update(ID=record["name"], AC=record["cellosaurus_id"], OX=record["species"],
                     HI=record["parent_reference"], CA=record["registry_category"], version=release)

    for f in fields:
        key, src = f["key"], f["source"]
        if f["population"] == "LLM":
            value = answers.get(key)
        elif src.startswith("cellosaurus."):
            value = facts.get(src.split(".")[1])
            if "prefill_map" in f:
                value = f["prefill_map"]["values"].get(value)
        elif lean and src == "vendor_catalog.review":
            value = "confirmed" if quote.reviewed(template, answers, context) else None
            if value and facts.get("AC") and context.get("vendor_catalog.cellosaurus_id") != facts["AC"]:
                value = None
                lookup = {"status": "conflict"}
        elif src.startswith("app_data.template."):
            value = template[src.split(".")[-1]]
        else:
            value = context.get(src)
        if lean and f.get("fallback", {}).get("population") == "deterministic":
            alternate = f["fallback"]["source"]
            if present(context.get(alternate)):
                value, src = context[alternate], alternate
        elif "fallback" in f and present(answers.get(key)):
            if src.startswith("cellosaurus.") and present(value):
                if value != answers[key]:
                    lookup = {"status": "conflict"}
            else:
                value, src = answers[key], f["fallback"]["source"]
        if lean and not present(value) and "default" in f:
            value, src = f["default"], "template.default"
        if present(value):
            values[key], origins[key] = value, src
    if lean:
        for f in fields:
            for rule in f.get("derive_if_missing", []):
                if f["key"] not in values and matches(rule["when"], values):
                    values[f["key"]] = rule["value"]
                    origins[f["key"]] = "template.dependency"
    if lean and "lookup_status" in values:
        values["lookup_status"] = lookup["status"]
    _, clean = active(fields, values, "preview")
    return clean, {k: origins[k] for k in clean}, lookup


def acceptable(f, v, data):
    kind = f["type"]
    if kind in ("integer", "number"):
        if type(v) is not int and not (kind == "number" and type(v) is float and math.isfinite(v)):
            return False
        minimum = f.get("minimum", 0)
        if "min_if" in f and matches(f["min_if"]["when"], data):
            minimum = f["min_if"]["value"]
        return minimum <= v <= f.get("maximum", math.inf) and v > f.get("exclusive_minimum", -math.inf)
    if kind in ("list", "many", "integers", "records"):
        if not isinstance(v, list) or len(v) < f.get("min_items", 1):
            return False
        if kind == "records":
            return all(isinstance(row, dict) for row in v)
        if kind == "integers":
            if not all(type(x) is int and x > 0 for x in v):
                return False
        elif not all(isinstance(x, str) and x.strip() for x in v):
            return False
        return len(set(v)) == len(v) and (kind != "many" or all(x in f["choices"] for x in v))
    if not isinstance(v, str) or not v.strip():
        return False
    if "pattern" in f and not re.fullmatch(f["pattern"], v):
        return False
    if kind == "one":
        return v in f["choices"]
    if kind == "email":
        return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v))
    if kind in ("date", "url"):
        try:
            if kind == "date":
                return date.fromisoformat(v).isoformat() == v
            parts = urlsplit(v)
            return parts.scheme == "https" and bool(parts.hostname)
        except ValueError:
            return False
    return kind in ("text", "code")


def validate(template, values, stage="specification", today=None):
    """Return field errors, including errors inside repeated evidence entries."""
    fields, data = active(template["fields"], values, stage)
    errors = {}
    for f in fields:
        key = f["key"]
        v = data.get(key)
        if not present(v):
            if (f["required"] != "Optional" or ("require_when" in f and matches(f["require_when"], data))
                    or ("paired_with" in f and present(data.get(f["paired_with"])))):
                errors[key] = "required"
        elif not acceptable(f, v, data):
            errors[key] = "invalid"
        elif "min_items_if" in f and matches(f["min_items_if"]["when"], data) and len(v) < f["min_items_if"]["value"]:
            errors[key] = "more references required"
        elif f["type"] == "records":
            for i, row in enumerate(v):
                sub = validate(f, row, stage, today)
                errors.update({f"{key}.{i}.{k}": msg for k, msg in sub.items()})
    if not template.get("template_id"):
        return errors
    valid = {k: v for k, v in data.items() if k not in errors and present(v)}
    get = valid.get
    if get("passage_min", 0) > get("passage_max", math.inf):
        errors["passage_max"] = "below minimum"
    if get("quantity") in get("alternative_quantities", []):
        errors["alternative_quantities"] = "duplicates main quantity"
    for key in ("reply_by", "arrival_date"):
        if key in valid and get(key) < (today or date.today()).isoformat():
            errors[key] = "past date"
    if "reply_by" in valid and "arrival_date" in valid and get("reply_by") > get("arrival_date"):
        errors["reply_by"] = "later than arrival"
    if get("identity_mode") == "trialagents_intermediary" and (
            get("quote_type") == "formal" or get("discount_basis") in ("contract", "institutional")):
        errors["identity_mode"] = "named buyer needed"
    if get("allocation") == "per_pool" and get("donor_basis") != "pooled":
        errors["donor_basis"] = "pooled required"
    if get("allocation") == "per_donor" or get("matching") in ("distinct_donors", "same_donor_across_items"):
        if get("donor_basis") != "single_donor_per_lot":
            errors["donor_basis"] = "individual donors required"
    if get("matching") == "same_donor_across_items" and get("donor_count", 1) != 1:
        errors["donor_count"] = "same donor requires one"
    if "component_ids" in valid and get("set_type") == "matched_pair" and len(get("component_ids")) != 2:
        errors["component_ids"] = "exactly two required"
    for key in ("linked_item_ids", "component_ids"):
        if get("item_id") in get(key, []):
            errors[key] = "self-reference"
    if quote.current(template):
        quote.check(template, valid, errors, stage)
    return errors


def vendor_fields(template, values):
    """Positive projection for review. Free text still needs disclosure screening."""
    fields, data = active(template["fields"], values, "preview")
    result = {}
    for f in fields:
        k = f["key"]
        if f["sent_to_vendor"] and present(data.get(k)):
            result[k] = ([vendor_fields(f, row) for row in data[k]]
                         if f["type"] == "records" else data[k])
    if template.get("category_id") == "cell":
        return quote.project(template, data, result)
    return result


def validate_items(items, stage="specification", today=None):
    """Check a request containing (expanded template, prefilled values) pairs."""
    errors, indexed, by_id = {}, {}, {}
    if not items:
        return {"items": "at least one item required"}
    for i, (template, values) in enumerate(items):
        key = values.get("item_id")
        if not isinstance(key, str) or not key.strip() or key in indexed:
            errors[f"{i}.item_id"] = "missing or duplicate ID"
            continue
        indexed[key] = template["subtype"]
        by_id[key] = values
        errors.update({f"{key}.{k}": msg for k, msg in validate(template, values, stage, today).items()})
        if values.get("category") != template["subtype"]:
            errors[f"{key}.category"] = "template mismatch"
    count = sum(t["subtype"] != "panel" or (quote.current(t) and v.get("set_type") == "catalog_panel")
                for t, v in items)
    shared = {}
    for template, values in items:
        key = values.get("item_id")
        fields, data = active(template["fields"], values, stage)
        if data.get("item_count") != count:
            errors[f"{key}.item_count"] = "count each product once"
        for f in fields:
            k = f["key"]
            if f["scope"] == "request" and shared.setdefault(k, data.get(k)) != data.get(k):
                errors[f"{key}.{k}"] = "request field differs between items"
        for ref in ("component_ids", "linked_item_ids"):
            links = data.get(ref)
            if isinstance(links, list):
                for target in links:
                    kind = indexed.get(target) if isinstance(target, str) else None
                    if not kind or kind == "panel" or (ref == "linked_item_ids" and kind != "primary_cells"):
                        errors[f"{key}.{ref}"] = "unknown or incompatible target"
                    elif quote.current(template) and ref == "linked_item_ids":
                        other = by_id[target]
                        if (other.get("donor_basis") == "pooled" or other.get("donor_count", 1) != 1
                                or other.get("matching") == "distinct_donors"):
                            errors[f"{key}.{ref}"] = "incompatible donor constraints"
        if quote.current(template) and data.get("set_type") == "matched_pair":
            links = data.get("component_ids")
            if isinstance(links, list) and len(links) == 2 and all(isinstance(x, str) for x in links):
                a, b = [by_id.get(x, {}) for x in links]
                if ((a.get("cellosaurus_id") and a["cellosaurus_id"] == b.get("cellosaurus_id"))
                        or (a.get("catalog_id") and a["catalog_id"] == b.get("catalog_id")
                            and a.get("catalog_owner") == b.get("catalog_owner"))):
                    errors[f"{key}.component_ids"] = "choose two distinct products"
    return errors

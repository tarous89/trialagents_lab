"""Shared commercial intake using only the pinned local templates. No storage or network."""
import os
import json
from functools import lru_cache
from pathlib import Path
import quote_comment
import re
from antibodies import intake as antibodies
from cell_lines import intake as cells
from product_forms import intake as forms

SPECIAL = {
    "primary_antibody": (antibodies, ["primary", "exact"]),
    "secondary_antibody": (antibodies, ["secondary", "exact"]),
    "cell_line": (cells, ["established", "catalog_derivative", "hybridoma", "pluripotent_stem", "panel"]),
    "primary_cell": (cells, ["primary_cells", "panel"]),
    "custom_cell_line": (None, []), "derived_cell": (None, [])
}



@lru_cache(maxsize=1)
def countries():
    root = Path(__file__).parent
    if (root / "countries.json").exists():
        return json.loads((root / "countries.json").read_text(encoding="utf8"))
    data = json.loads((root / "cell_lines/vendors_v1/vendors.json").read_text(encoding="utf8"))
    return dict(data["country"]["rows"])


@lru_cache(maxsize=1)
def templates():
    return {t["subtype"]: t for family in (forms, cells, antibodies)
            for t in family.build.definitions()}


def commercial_form(product_id, base):
    """Project the active v3 definitions without changing any pinned template."""
    adapter, kinds = SPECIAL.get(product_id, (forms, [product_id]))
    fields = dict(base["fields"])
    if not adapter:
        fields["comment"] = {"type": "string", "description": "Optional commercial note for manual review only."}
    variants = {}
    keep = ("key", "label", "section", "type", "choices", "default", "required_if", "visible_if",
            "require_when", "paired_with", "integer_if", "placeholder")
    for kind in kinds or [product_id]:
        items = []
        if adapter:
            for field in templates()[kind]["fields"]:
                if field["key"] not in fields or not cells.extractable(field):
                    continue
                item = {key: field[key] for key in keep if key in field}
                item["mandatory"] = field["required"] != "Optional" or field["key"] in ("quantity", "unit", "set_count")
                items.append(item)
                if kind == "panel" and field["key"] == "set_type":
                    # The older flat form showed components as a string, but the
                    # existing panel validator expects individual catalogue records.
                    items.append(dict(key="components", label="Component catalogue references",
                                      section="Product", type="lines", mandatory=True,
                                      placeholder="One per line, e.g. Supplier name | Catalogue number",
                                      visible_if={"field":"set_type","in":["buyer_list","matched_pair"]}))
        else:
            items = [{"key":"quantity","label":"Item count","type":"integer","mandatory":True},
                     {"key":"comment","label":"Comment","type":"text","mandatory":False}]
        variants[kind] = items
    rule = ("Confirm the delivery country separately. Require a positive quantity and unit, "
            "or a set count for panels. Require pack contents for packs, boxes and racks. "
            "Manual reviews use an item count only. Ask for missing information, never guess. "
            "Comments are optional and cannot substitute for required answers.")
    return dict(base, fields=fields, variants=variants, instructions=rule+" "+base["instructions"])


def complete(draft, answers, country, kind):
    """Keep missing buyer input out of preview, including on the MCP path."""
    issues = {}
    if country not in countries():
        issues["country"] = "Select a valid delivery country."
    values = draft.get("values", {})
    if kind == "panel":
        if not cells.runtime.present(values.get("set_count")):
            issues["set_count"] = "How many complete sets do you need?"
    else:
        if not cells.runtime.present(values.get("quantity")):
            issues["quantity"] = "What quantity do you need?"
        if not cells.runtime.present(values.get("unit")):
            issues["unit"] = "Which unit should the supplier quote?"
        if values.get("unit") in ("pack", "box", "rack"):
            if any(f["key"] == "units_per_pack" for f in templates()[kind]["fields"]):
                if not cells.runtime.present(values.get("units_per_pack")):
                    issues["units_per_pack"] = "How many units are in each pack?"
            else:
                if not cells.runtime.present(values.get("pack_size")):
                    issues["pack_size"] = "How much should each container hold?"
                if not cells.runtime.present(values.get("pack_unit")):
                    issues["pack_unit"] = "Which unit describes the contents?"
        elif any(cells.runtime.present(answers.get(k)) for k in ("pack_size", "pack_unit", "units_per_pack")):
            issues["unit"] = "Choose a container unit or remove the pack details."
    if issues:
        errors = draft.setdefault("errors", {})
        for key, question in issues.items():
            if key not in errors:
                errors[key] = "required"
                draft.setdefault("questions", []).append(question)
        draft.update(status="review" if draft.get("status") == "review" else "clarify",preview=None)
    return draft


def build_draft(sentence, product_id, answers, country="", currency=""):
    adapter, kinds = SPECIAL.get(product_id, (forms, [product_id]))
    country = (os.getenv("LAB_COUNTRY") or country).strip().upper()
    if not adapter:
        count = answers.get("quantity")
        note = answers.get("comment")
        errors = {}
        if set(answers)-{"quantity","comment"}:
            raise ValueError("Manual review only")
        if type(count) is not int or count < 1:
            errors["quantity"] = "Enter a positive whole item count."
        if country not in countries():
            errors["country"] = "Select a valid delivery country."
        if note is not None and (not isinstance(note,str) or quote_comment.restricted(note, {})):
            errors["comment"] = "Remove private or confidential details."
        values = dict(quantity=count, pricing_basis="indicative_rates", country=country)
        if note and not errors:
            values["comment"] = note
        return dict(product_id=product_id, eligible_for_dispatch=False,
                    draft=dict(status="clarify" if errors else "manual specification review",
                               errors=errors, questions=list(errors.values()), preview=None,
                               values=values if not errors else {}))
    kind = answers.get("subtype", kinds[0])
    if kind not in kinds or (len(kinds)>1 and "subtype" not in answers):
        raise ValueError("Confirm the product subtype")
    if kind == "panel" and isinstance(answers.get("components"), list) and any(
            isinstance(x, str) for x in answers["components"]):
        refs = []
        for line in answers["components"]:
            parts = [s.strip() for s in line.split("|")] if isinstance(line, str) else []
            if len(parts) != 2 or not all(parts) or quote_comment.restricted(line, {}):
                return dict(product_id=product_id, eligible_for_dispatch=False,
                            draft=dict(status="clarify", preview=None,
                                       errors={"components":"Enter one public supplier name | catalogue number per line."}))
            refs.append(dict(subtype=kinds[0], catalog_owner=parts[0], catalog_id=parts[1]))
        answers = {**answers, "components":refs}
    context = {"app_data.request.identity_mode": "trialagents_intermediary"}
    for field in ("country", "currency"):
        value = os.getenv("LAB_"+field.upper()) or (country if field=="country" else currency)
        if value and not re.fullmatch("[A-Z]{2}" if field=="country" else "[A-Z]{3}", value):
            raise ValueError("Expected an ISO country or currency code")
        if value:
            context["app_data.organization."+field] = value
    if adapter is forms:
        context["app_data.item.product_id"] = product_id
    draft = adapter.draft(sentence, context, extracted={**answers, "subtype":kind, "anonymous":True})
    if draft.get("status") != "review" or draft.get("values"):
        complete(draft, answers, country, kind)
    result = dict(product_id=product_id, draft=draft, eligible_for_dispatch=False)
    return result


if __name__ == "__main__":
    import sys
    try:
        print(json.dumps(build_draft(**json.load(sys.stdin))))
    except (TypeError, ValueError, KeyError, AttributeError, IndexError):
        print('{"error":"Check the item and supplied fields."}')

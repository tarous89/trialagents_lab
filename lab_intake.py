"""Shared commercial intake using only the pinned local templates. No storage or network."""
import os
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


def build_draft(sentence, product_id, answers, country="", currency=""):
    adapter, kinds = SPECIAL.get(product_id, (forms, [product_id]))
    if not adapter:
        count = answers.get("quantity")
        if set(answers)-{"quantity"} or (count is not None and (type(count) is not int or count < 1)):
            raise ValueError("Manual review required. Only positive item counts supported.")
        return dict(product_id=product_id, eligible_for_dispatch=False,
                    draft=dict(status="manual specification review", preview=None,
                               values=dict(quantity=count, pricing_basis="indicative_rates")))
    kind = answers.get("subtype", kinds[0])
    if kind not in kinds or (len(kinds)>1 and "subtype" not in answers):
        raise ValueError("Confirm the product subtype")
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
    result = dict(product_id=product_id, draft=draft, eligible_for_dispatch=False)
    return result


if __name__ == "__main__":
    import json
    import sys
    try:
        print(json.dumps(build_draft(**json.load(sys.stdin))))
    except (TypeError, ValueError, KeyError, AttributeError, IndexError):
        print('{"error":"Check the item and supplied fields."}')

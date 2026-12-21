"""Buyer copy is maintained separately from the assistant's intake instructions."""

# Only the data the controls need. No scope, schema descriptions or extraction prompts.
CONTROL_KEYS = ("key", "type", "section", "mandatory", "choices", "default",
                "visible_if", "required_if", "require_when", "paired_with")

LABELS = {
    "product_name": "Product name or description", "enzyme_name": "Enzyme name or type",
    "bank": "Preferred supplier or cell bank", "catalog_owner": "Brand or supplier",
    "catalog_id": "Catalogue number", "quantity": "Quantity", "unit": "Unit",
    "pack_size": "Quantity per pack or box", "pack_unit": "Unit for pack contents",
    "units_per_pack": "Items per pack", "set_count": "Number of complete sets",
    "components": "Products in this set", "original_name": "Cell line name or reference number",
    "requested_rrid": "Research resource ID (RRID)", "agreement_status": "Do you have an access agreement?",
    "allocation": "How should the quantity be counted?", "alternatives": "Can the vendor offer alternatives?",
    "applications": "How will you use it?", "arrival_date": "Delivery by",
    "completion_rule": "Can the vendor quote part of the order?",
    "delivery": "Shipping preference", "documents": "Documents you need",
    "donor_basis": "Donor preference", "format": "Product format",
    "host": "Host species", "lot_rule": "Batch preference", "lot_reference": "Batch number",
    "matched_lot": "Supplier’s batch number", "matching": "How should the items match?",
    "measurement_basis": "When was this measured?", "measurement_note": "Other measurement details",
    "minimum_viable_cells": "Minimum number of viable cells", "preferences": "Other preferences",
    "pricing": "How should prices be shown?", "pricing_basis": "What price do you need?",
    "quote_reference": "Previous quote number", "requirements": "Other requirements",
    "third_party_access": "Will anyone else have access?", "capacity": "Capacity",
    "size_range": "Size range or product name", "compatibility": "What should it work with?",
    "recognized_class": "Antibody class or subclass", "set_type": "Type of set",
    "control_pricing": "How should the control be priced?", "control_reference": "Control product numbers",
}
# Context-sensitive fields keep their distinct labels.
PROMPTS = {
    "adsorption": "Enter any cross-adsorption preferences",
    "applications": "Describe the intended use",
    "assay_name": "Enter the assay name or what you want to measure",
    "bank": "Enter a supplier or cell bank",
    "capacity": "Include the amount and unit, e.g. 50 mL",
    "catalog_id": "Enter the supplier’s product code",
    "catalog_owner": "Enter the brand or supplier name",
    "cell_type": "Enter the type of cells you need",
    "clone_id": "Enter the clone name or number",
    "comment": "Anything else the vendor should know?",
    "compatibility": "Enter the equipment or product name and model",
    "components": "Use one line per product, e.g. Brand name | ABC-123",
    "conjugate": "Enter the label you need, if any",
    "control_reference": "Enter the supplier’s product numbers",
    "donor_count": "How many donors?",
    "enzyme_name": "Describe the enzyme you need",
    "fit": "Enter a size or the name of the matching product",
    "format": "Describe the type you need",
    "formulation": "Describe your preferences",
    "host": "Enter the host species",
    "lot_reference": "Enter the number printed on the batch label",
    "matched_lot": "Enter the batch number to match",
    "material": "What should the product be made of?",
    "measurement_note": "Describe when the measurement was taken",
    "minimum_viability_pct": "Enter a percentage without the % sign",
    "minimum_viable_cells": "Enter the lowest acceptable count",
    "original_name": "Enter a name, description or reference",
    "pack_size": "How much is in each pack or box?",
    "passage_max": "Enter the highest acceptable number",
    "passage_min": "Enter the lowest acceptable number",
    "platform": "Enter the name of the system you use",
    "pool_count": "How many pools?",
    "pool_size": "How many donors per pool?",
    "preferences": "What else would you prefer?",
    "product_name": "Describe what you need, or enter a name",
    "quantity": "How much do you need?",
    "quote_reference": "Enter the number on your earlier quote",
    "reactivity": "Enter the species your samples come from",
    "recognized_class": "Enter the class or subclass you need",
    "recognized_species": "Enter the species of the primary antibody",
    "requested_rrid": "Enter the RRID shown in the product listing",
    "requirements": "What else should the vendor include in the quote?",
    "sample_type": "What kind of sample is this for?",
    "set_count": "How many sets do you need?",
    "size": "Enter a glove size, e.g. M or L",
    "size_range": "Enter the range or the supplier’s product name",
    "source_material": "What is the product made from?",
    "source_tissue": "Which tissue should the cells come from?",
    "species": "Enter the species name",
    "target": "Enter the target name or identifier",
    "units_per_pack": "How many items should each pack contain?",
    "variant": "Enter the version or pack code",
    "variant_id": "Enter the clone or subline name",
    "well_count": "How many wells should each plate have?",
}


def buyer_field(field):
    item = {key: field[key] for key in CONTROL_KEYS if key in field}
    key, kind = field["key"], field["type"]
    label = field["label"]
    if key != "format" or label == "Format":
        label = LABELS.get(key, label)
    if kind == "one":
        hint = "Choose an option"
    elif kind == "many":
        hint = "Choose one or more options"
    elif kind == "date":
        hint = "Choose a date"
    elif key == "quantity" and kind == "integer":
        hint = "How many do you need?"
    else:
        hint = PROMPTS[key]
        if kind == "list":
            hint += " (use commas for lists)"
    return dict(item, label=label, placeholder=hint)


def buyer_form(form):
    return {"manualReview": bool(form.get("status")),
            "variants": {kind: [buyer_field(f) for f in fields]
                         for kind, fields in form["variants"].items()}}

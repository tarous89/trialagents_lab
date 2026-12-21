# Product quote forms v3

The [base manifest](../product_forms/v2/templates.json) defines 40 new templates across seven categories. The [product master](VENDOR_PRODUCTS.md) supplies stable product IDs. Each line stores its product ID, template ID and version. Keep [antibodies](ANTIBODIES.md) and [cells](CELL_LINES.md) on their existing routes, including their review limits. The three families now have 49 current definitions for 46 products. Several templates can describe one product.

The goal is a useful first supplier reply from a short buyer request. All templates produce a reviewable draft. They do not establish availability, suitability, seller eligibility or permission to send.

## Optional supplier comment

The [v3 extension](../quote_comment.py) adds one multiline `comment` input to each of the 49 templates. The buyer view renders this field once, in its own final section, outside the optional details disclosure. The buyer can write it directly. The assistant may capture explicit details missing from the structured fields. Leave it empty by default and never ask a follow-up solely for a comment. A comment cannot satisfy a required field, change a selection, authorize contact or replace a confidential project specification.

The comment is visible in the supplier preview. Exclude contact details, identity, budgets, addresses and confidential information. The draft screens common patterns before storing the text. Require human disclosure review for other sensitive details. A changed comment is a revision that needs renewed approval before sending. Use the expanded definition from the builder so the comment is included. Saved v1 and v2 definitions remain unchanged.

## Minimum information by group

Use an exact reviewed catalogue reference in place of descriptive requirements for any of the 38 goods. Otherwise collect the following details only when missing. Each row represents a shared block, independent of the menu category.

| Group | Products | Minimum for a first inquiry |
|---|---|---|
| Named products and references (7) | Plasmids, DNA and RNA oligonucleotides, DNA fragments, cDNA clones, mRNA, siRNA | Existing public name or product reference |
| Source materials (2) | Genomic DNA, extracted RNA | Source species. Preserve a specified source material |
| Size markers (2) | DNA and RNA ladders | Named marker or size range |
| Service pricing (2) | Gene synthesis, custom peptides | Indicative rates by default. A renewal needs the previous quote number and a named preview |
| Named proteins and peptides (3) | Recombinant and native proteins, catalogue peptides | Named product. Preserve stated species |
| Named enzymes (7) | DNA and RNA polymerases, reverse transcriptases, restriction enzymes, other nucleases, ligases, proteases | Enzyme or commercial variant name |
| Assay kits (6) | ELISA, other immunoassay, cell-based, reporter, biochemical and nucleic acid kits | Assay or target. Both immunoassay routes also need sample species. Other immunoassays need the format |
| Capacity and vessel type (5) | Pipette tips, disposable pipettes, laboratory tubes, sample vials, laboratory flasks | Capacity with units. Add type for disposable pipettes, tubes and flasks |
| Plate formats (2) | Microplates, PCR plates | Wells per plate |
| Format and fit (3) | Cell culture vessels and inserts, filtration supplies, caps, seals and septa | Product form and size or compatibility reference |
| Glove sizes (1) | Laboratory gloves | Glove size |

## Simplification decisions

- **Before finalizing**, require a positive quantity, a supported unit and a valid delivery country. Require the contents of a pack, box or rack separately from the container count. The low-level template can still represent incomplete intake. Both deployed interfaces apply the [commercial requirements](../lab_intake.py) before releasing a preview.
- **Preserve buyer constraints.** Keep firm conditions and requested documents in `requirements`. Use `preferences` for explicitly flexible details. Ask for alternatives separately only on request. Do not infer a product from a broad category or turn a missing listing into a custom order.
- **Named catalogue items can bypass questions.** Use the exact brand and code together. Leave descriptive fields visible to preserve additional requirements. Require a new listing check if an identifier or any supplied identity detail changes. Do not ask the buyer to verify an internal catalogue check.
- **Initial service prices are indicative.** Keep new designs, sequences, attachments and detailed project specifications outside these forms. A prior number could identify the buyer. Allow it only in a named preview and restrict renewal to the issuing supplier at recipient review. Do not compare indicative rates as firm offers.
- **Limited specificity is intentional.** A size, name or species may yield multiple options. Ask a supplier to identify its proposed item and exceptions. Hold ambiguous intent, unresolved identifiers and nonstandard work for review. Where brand, fit, source or material is essential, retain it without treating it as a universal requirement.

## One-sentence intake

ChatGPT or Claude can supply structured answers directly. Use [the extraction instructions and schema](../product_forms/intake.py). Prefer `schema(product_id)` after a selection, or `schema()` when routing a single item from scratch. Use the existing `product_index.resolve_product` on known labels or aliases. A category alone is insufficient. Supply the selected product as `app_data.item.product_id`. A conflicting extraction goes to review.

```python
from product_forms.intake import draft

result = draft(
    "Please quote two boxes of 100 medium nitrile gloves, anonymously.",
    {"app_data.item.product_id": "lab_glove", "app_data.item.id": "line-1",
     "app_data.organization.country": "DE"},
    extracted={"subtype": "lab_glove", "size": "M", "material": "nitrile",
               "quantity": 2, "unit": "box", "pack_size": 100, "pack_unit": "item",
               "anonymous": True},
)
assert result["status"] == "preview"
assert "country" not in result["preview"]
```

The optional model adapter needs an explicit client and model. It passes the input sentence to that client. Use an approved, screened input and keep private profile data and confidential specifications out of it. There is no model call when `extracted` is supplied.

1. Rebuild with [prefill](../product_forms/runtime.py) on each edit. Retain the item ID across revisions. Trust only declared buyer inputs. Apply saved request and profile fields, the country override from `user_selection.country` and recorded defaults. Store active values and origins with the pinned definition.
2. Run `validate` at specification and preview. Apply `require_when` to visible fields, `required_if` to mandatory conditional fields and `visible_if` to optional dependent fields. Validate paired fields, date order and whole counts. For a batch, set the shared count and run `validate_items` on all template and value pairs, including antibody and cell lines.
3. For an exact reference, supply trusted item-scoped `vendor_catalog.review` set to `confirmed`, `vendor_catalog.product_id`, `vendor_catalog.catalog_owner`, `vendor_catalog.catalog_id` and the matching `vendor_catalog.<field>` for each supplied Product detail. Preserve code case and leading zeros. Missing or conflicting checks block the preview. The reference code performs no live catalogue lookup.
4. Ask only the returned questions for `clarify`. Resolve `review` before proceeding. Show only the screened `preview`. Default to anonymous. Named previews use saved sender and organization names. Country is internal. Exclude addresses, contacts, private budgets, internal IDs and raw messages. Review free text separately because pattern checks cannot guarantee anonymity.
5. Apply [seller and delivery checks](VENDORS.md), recipient-specific disclosure review and explicit batch approval in the live application. The offline implementation includes no recipient selection, dispatch or live integration.

## Build and verify

Use Python 3.11+ and SQLite JSON support. Choose an unused database path and export directory.

```sh
python -m product_forms.build build/products.sqlite --export build/products
python -m unittest discover -s tests -v
```

The [builder](../product_forms/build.py) composes the [groups](../product_forms/v2/groups.json) with product-specific fields and the pinned antibody v2 item, request and profile blocks. It produces 40 self-contained JSON definitions and a SQLite `template_version` table. To seed all three families in one existing forms database, call `antibodies.build.install(db, 3)`, `cell_lines.build.install(db, 3)` and `product_forms.build.install(db, 3)`. Identical installs are safe to repeat. Conflicting definitions roll back the family installation. Preserve old versions and publish a new version for future rule changes. Keep generated databases and exports outside Git.

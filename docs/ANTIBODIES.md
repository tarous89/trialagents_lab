# Antibody quotes and Registry data

New requests use version 3. The builder adds an [optional supplier comment](../quote_comment.py) to the [v2 blocks](../antibodies/v2/templates.json). Screen comments for sensitive data before preview. The goal is a useful first reply. Accept one sentence and ask only about missing essentials or conflicts. Leave the seller room to propose pack sizes, confirm availability or request additional details. Preserve existing revisions on their saved version.

Use the [shared product index](VENDOR_PRODUCTS.md) for directory matching. The primary and secondary routes use `primary_antibody` and `secondary_antibody`. Exact SKU and RRID lookups keep their own identity path. A broad antibody listing or a Registry attribution never establishes a specific role, an active seller or stock. Preserve ambiguous attributions in the discovery queue.

## 1. One-sentence intake

For the web and MCP preview, add quantity, unit, pack contents when applicable, and delivery country to the minimum product information below. An initial partial draft can omit these while the assistant asks for clarification.

| Route | Minimum product information | What can wait |
|---|---|---|
| `ab.exact` | One unambiguous product name, RRID, or brand and catalog number | Variant and acceptable alternatives unless specified |
| `ab.primary` | Target, sample species and intended application | Host, clonality, clone, label, formulation and supporting documents |
| `ab.secondary` | Species of the primary antibody, class or subclass, and intended application | Conjugate, host, adsorption and formulation unless specified |

These are alternative routes for a single item. A request by specification seeks an existing product. Route custom development, unclear intent and unsplit multi-product text to review. A missing catalog entry alone does not imply a custom project.

**Example**

> Please quote two packs of 50 µg of Millipore AB1542, anonymously.

Extract the exact catalog reference, two packs, 50 µg per pack and anonymity. Resolve the product against the local Registry. Request a price for the stated packs and a lead time. If the quantity is omitted, ask the supplier for standard pack sizes and prices. Omit delivery and billing details.

### How to use the contract

1. Give ChatGPT the [intake instructions and schema](../antibodies/intake.py) from `INSTRUCTIONS` and `schema()`. The schema exposes only the buyer's product information, requested timing and anonymous preference. Use `draft(sentence, context, refs, extracted=arguments)` with the tool's arguments. Alternatively pass an approved Responses client and model using `client=` and `model=`. This sends the buyer sentence to the configured model. Keep saved profiles, seller information and Registry records local. No live credentials are bundled.
2. Load the item and request IDs from the server. Reuse the generated item ID on edits. `app_data.request.item_count` defaults to one. For a batch, set the count and call `runtime.validate_items` on all prefilled items before preview. Interpret the [field metadata](../antibodies/v2/) for visible controls, allowed choices, suggestions, source, AI instructions, dependencies and follow-up questions. The [dictionary](../antibodies/v2/dictionary.json) normalizes units and familiar labels. Preserve custom values on open lists. Leave unspecified preferences blank.
3. [Prefill](../antibodies/runtime.py) resolves exact identities locally. Never infer scientific performance from a name. On multiple matches show the returned candidates and retain the buyer's choice in trusted `user_selection.selected_reference`. A changed query or release invalidates the selection. Missing or conflicting identifiers need clarification. A missing catalog match can proceed through a separate reviewed listing using `vendor_catalog.review=confirmed` and matching `vendor_catalog.catalog_owner` and `vendor_catalog.catalog_id`. This alone gives no shipping permission.
4. Only ask the buyer the targeted questions in `questions`. Quantities and units go together. Pack and vial counts must be whole. Preserve explicit constraints and quote alternatives separately only on request. Internal checks go to review. Do not present an order form or prompt for optional fields.
5. Present the proposed product, pack, terms, recipient list, sender choice and final message for approval. Ask suppliers to confirm the exact item, offered pack, availability, price, lead time and deviations. Only use the `preview` projection for drafting vendor text. Keep the raw sentence, lookup evidence, IDs, field origins and all private data internal. Screen all free text before approval. The built-in checks catch some identifying text and cannot guarantee anonymization. A preview never authorizes sending.

### Profile and privacy

- Load the sender from `app_data.organization.sender_name` and `user_data.name` for named requests only. Use `app_data.request.identity_mode` from the saved preference or preview switch. Default to `trialagents_intermediary` if absent. A request for anonymity removes both names. The model cannot opt a buyer into a named request.
- Use `app_data.organization.country` or a confirmed country override from `user_selection.country` for eligibility only. When absent, ask for the country before seller selection. Never request a street address, postal code, billing information, personal email or phone in these forms.
- Use the saved organization currency and request reply deadline when available. Skip missing defaults. Additional procurement details belong in a later, separately approved follow-up if relevant.

### Build and test

Use Python 3.11 or later with a fresh target path.

```sh
python -m antibodies.build build/ab-templates.sqlite --export build/ab-templates
python -m unittest discover -s tests -v
```

The [builder](../antibodies/build.py) compiles three active definitions into the shared SQLite `template_version` schema. Call `antibodies.build.install(db)` to install v3 alongside v1, v2 and cell-line definitions. For pinned requests use `definitions(version=1)` or the saved definition. Export v1 to a separate directory with `--version 1`. The [intake tests](../tests/test_antibody_intake.py) use a simulated model response. No live form, seller outreach or model deployment is included.

### One catalog and seller availability

Use one logical antibody catalog grouped by RRID. Retain every reference and its issuing brand and code. Availability belongs to individual seller listings. Use [catalog.install](../antibodies/catalog.py) on the writable unified vendor database after installing the vendor dictionary. Keep the central Registry snapshot read-only. No seller statuses are inferred from the six-column export.

- Record reviewed observations through `catalog.record`. It resolves existing vendor IDs to their canonical seller. A listing is scoped by RRID, seller, SKU, pack and country. Retain evidence, observation date and expiry. Never create a seller from an unverified Registry label.
- `catalog.product(refs, vendors, rrid, country)` returns one product, all source references, current offers and the union of their status tags. An unlisted product or expired observation has unknown availability. A discontinued listing never removes the product or invalidates other suppliers.
- The status tags are `unknown`, `in_stock`, `available_to_order`, `production_possible`, `made_to_order`, `backordered`, `unavailable` and `discontinued`. Production possible means a supplier still needs to confirm feasibility. Made to order means an existing offering produced on request. Keep new development separate.
- Availability is independent of permission to ship. Require current seller, listing and destination checks before outreach. This layer contains no new vendor normalization or live availability feed.


## 2. Data sources and permissions

The authenticated [download page](https://www.antibodyregistry.org/download) labels the weekly export CC-0. Its December 20, 2026 CSV contains six fields. The [Registry FAQ](https://www.antibodyregistry.org/faq) lists four open fields and the [Registry paper](https://doi.org/10.1093/nar/gkac927) describes an older four-field format. Use the actual release header and license notice. Check both again if the format changes.

| CSV header in source order | SQLite field in `ab_reference` | Interpretation |
|---|---|---|
| `rrid` | `rrid` | Registry identifier. Preserve multiple rows per ID. |
| `ab_name` | `ab_name` | Free-text name. May be blank or include specifications. |
| `catalog_num` | `catalog` | Primary catalog number as text. |
| `cat_alt` | `cat_alt` | Optional alternative numbers, sometimes several per cell. Preserve the text and verify pack variants separately. |
| `vendor_name` | `vendor` | Registry label. Resolve to an actual seller before shortlisting. |
| `proper_citation` | `citation` | Formatted product citation. |

The [release manifest](../antibodies/release-2026-12-20.json) records the source digest, header and audit counts. Compare the digest against the uncompressed CSV for this release. `source_rows` counts all input records. `unique_rows` counts retained tuples. `distinct_rrids` counts identifiers. `ambiguous_vendor_catalog_keys` counts pairs of case-folded vendor and exact primary code mapping to multiple RRIDs. Show these for review and never auto-pick the first result. Vendor labels include noncommercial sources and aliases.

Credit the source as Antibody Registry, antibodyregistry.org, retrieved December 20, 2026, RRID:SCR_006397. For later releases use the actual retrieval date.

| Source | Fields | Use in Lab |
|---|---|---|
| [Bulk CSV](https://www.antibodyregistry.org/download) | Six fields above | Local lookup by RRID, exact name or vendor and primary code. Names and alternate codes are returned as evidence. |
| [SciCrunch resolver example](https://scicrunch.org/resolver/RRID:AB_90755.json) or authorized search API | Targets, host, reactive species, clonality, clone, isotype, conjugate, form, epitope, validation and mentions where populated | Optional enrichment subject to rights. Application information can be free text. Empty values mean unknown. |
| Buyer and permitted vendor data | Product requirements, actual sellable variant, pack, documents and available destinations | Capture preferences and verify each proposed listing and seller independently. |
| Vendor response | Price, freight, stock, lead time, validity and alternatives | Compare current offers for the requested quantity and destination. |

The Registry applies noncommercial restrictions to additional company-supplied metadata. API access alone grants no commercial reuse permission. Keep this data out of Lab search, storage, prefilling and ranking until appropriate rights are confirmed. Contact abr-help@scicrunch.org for terms. For specification matching use buyer inputs and permitted supplier catalogs. Do not infer verified targets, reactivity, host, application, or formulation from the name alone. An exact catalog quote needs no enrichment API.

For authorized evaluation, use the public RRID resolver for a known ID. Request indexed search access through SciCrunch under My Account → API. A resolver response can have several entries under `hits.hits[]._source`. Check `rrid.curie`, `rrid.properCitation` and `vendors[].name` and `catalogNumber` per entry. Additional fields can appear under `item.name`, `antibodies.primary[]`, `organisms.source[]`, `organisms.target[]`, `item.notes[]`, `validation` and `mentions[]`. Avoid treating text mentions as validated applications. Never crawl the resolver to reconstruct a bulk file.

## 3. Download, build and review

Use Python 3.11 or later. Sign in at the [Registry download page](https://www.antibodyregistry.org/download) and save the complete CC0 export under ignored `build/`. Keep bulk data, credentials and generated databases out of Git. The importer accepts UTF-8 CSV, gzip CSV or ZIP with one CSV. Use a fresh output filename and the actual retrieval date.

```sh
python -m antibodies.registry build/registry.csv build/antibodies-candidate.sqlite \
  --origin registry-export --retrieved "$(date -u +%F)"
```

For a reproducible offline check, the [sample](../antibodies/resolver_sample.csv) contains the four shared fields from two hits for one RRID in the linked resolver example. Its column labels are local. It is never a production release.

```sh
python -m antibodies.registry antibodies/resolver_sample.csv build/ab-sample.sqlite \
  --origin resolver-sample --retrieved 2026-12-20
python -m unittest discover -s tests -v
```

- The [importer](../antibodies/registry.py) streams records, rejects unknown headers or malformed identifiers and runs SQLite integrity checks before publishing a new file. Preserve catalog punctuation, case, suffixes and leading zeros. Only exact duplicate six-field tuples after trimming and RRID normalization collapse.
- Review `ab_release` for origin, retrieval date, source SHA-256, header, input count, unique tuples, distinct RRIDs and tuples with missing vendor, primary code or citation. Count blank names and optional alternate codes separately. Investigate discrepancies, missing fields, collisions and large changes before promotion. Reject sample or test origins for production. Check for new weekly exports on a monthly schedule or before a coverage-sensitive release, switch the read-only snapshot atomically and retain prior evidence for approved requests.
- Open the approved snapshot with SQLite `mode=ro`. Use `antibodies.registry.references(db, rrid=...)` or `references(db, vendor=..., catalog=...)` or `references(db, name=...)`. New builds index names. Existing snapshots still support exact name scans. Vendor comparison uses SQLite ASCII case folding. Catalog comparison is exact. One RRID can have multiple vendors, and a product can have multiple pack sizes. Show all matching rows as unverified. Missing or incomplete rows require review. No hit leaves coverage unknown.

## 4. From reference to quote

1. **Finalize the item.** Confirm the buyer's selection, any explicit constraints and alternatives. Let sellers propose standard packs when quantity is open. Save the template version, original reference, evidence digest and request revision. Never infer a substitution or an orderable pack from an RRID.
2. **Verify the offer.** Resolve vendor labels through the [vendor dictionary](VENDORS.md). Review ambiguous aliases, discontinued entries, kits and unsupported formats. Verify the current product, pack, seller, channel, rights and delivery eligibility for this item and destination. Keep mandatory regional distributors linked to the source. Never inherit cell-line delivery evidence for antibodies.
3. **Preview and approve.** Exclude unknown or negative delivery decisions. Deduplicate eligible recipients, apply the shared evidence ranking and preselect up to 100. Show other eligible recipients for review. Unverified references do not count as offers. Recheck eligibility before approval and dispatch. Bind approval to the revision, recipients and message. Require new approval for changes.
4. **Compare replies.** Separate alternatives from exact matches. Compare equivalent quantities, delivered totals, lead times and validity. Flag missing costs and expired offers. A request for quotation places no order.

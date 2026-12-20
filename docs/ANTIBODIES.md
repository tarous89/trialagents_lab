# Antibody quotes and Registry data

TrialAgents Lab supports two buyer intents in this specification. An exact-product request identifies an existing catalog item. A specification request describes requirements for suppliers to match. Both use the [shared quote and approval workflow](IMPLEMENTATION_SCOPE.md).

**Implementation status.** The offline importer and reference lookups are implemented. A complete authenticated CSV was imported and checked. Store the generated database outside Git. Only a small resolver fixture is tracked here. The form, vendor qualification and dispatch rules below describe the application contract. Importing data cannot enable outreach.

## 1. What the buyer fills in

Start with “Do you have a specific product in mind?” Save one versioned item per product. Keep the original value alongside any normalized identifier.

| Buyer field | Exact product | Search by specification |
|---|---|---|
| Product reference | Require RRID or vendor and catalog number. Confirm the intended listing and pack where ambiguous. | Optional reference or example. Mark any mandatory clone explicitly. |
| Target and species reactivity | Ask only for constraints on alternatives. | Require target and reactive species. For a secondary antibody capture the recognized immunoglobulin species and class or subclass where relevant. |
| Application | Ask if needed for alternatives. | Require the intended application and any validation requirement. |
| Host and clonality | Inherit only from a confirmed listing if needed. | Require a choice for each. Allow “No preference”. |
| Clone, conjugate, formulation | Confirm variant when the identifier is ambiguous. | Optional. Mark each supplied value required or preferred. Distinguish unconjugated from no preference. |
| Quantity | Positive amount and unit, or pack size and number of packs. | Same. |
| Alternatives | Default to exact item only. Record allowed differences if enabled. | Enforce all required constraints. Ask whether deviations may be quoted separately. |
| Documents | Select required documents or none. | Same. |
| Delivery | Country, region or postal code as needed for shipping, and needed-by date or flexible. | Same. |
| Quote settings | Currency and respond-by date from request defaults. Confirm anonymity at approval. | Same. |
| Budget | Optional and private. Exclude from every vendor-facing payload. | Same. |

**Vendor-facing request**

> Please quote [vendor and catalog number, RRID if known, or product specification] for [quantity and unit or pack count × pack size]. Required features include [mandatory constraints]. Preferences include [optional preferences]. Alternatives are [policy]. Please supply [documents] and deliver to [destination] by [date or flexible]. Please respond by [deadline] in [currency] with the exact product, pack size, item price, freight and fees, lead time and quote validity. Identify any deviations separately.

Omit unused clauses. For anonymous requests disclose only the approved delivery region and review free text for identifying details. Display the exact message and recipient list before sending.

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
| [Bulk CSV](https://www.antibodyregistry.org/download) | Six fields above | Local RRID and vendor plus primary catalog lookup. Names and alternate codes are returned as evidence. |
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
- Open the approved snapshot with SQLite `mode=ro`. Use `antibodies.registry.references(db, rrid=...)` or `references(db, vendor=..., catalog=...)`. Vendor comparison uses SQLite ASCII case folding. Catalog comparison is exact. One RRID can have multiple vendors, and a product can have multiple pack sizes. Show all matching rows as unverified. Missing or incomplete rows require review. No hit leaves coverage unknown.

## 4. From reference to quote

1. **Finalize the item.** Confirm the buyer's selection, specification and alternatives. Save the template version, original reference, evidence digest and request revision. Never infer a substitution or an orderable pack from an RRID.
2. **Verify the offer.** Resolve vendor labels through the [vendor dictionary](VENDORS.md). Review ambiguous aliases, discontinued entries, kits and unsupported formats. Verify the current product, pack, seller, channel, rights and delivery eligibility for this item and destination. Keep mandatory regional distributors linked to the source. Never inherit cell-line delivery evidence for antibodies.
3. **Preview and approve.** Exclude unknown or negative delivery decisions. Deduplicate eligible recipients, apply the shared evidence ranking and preselect up to 100. Show other eligible recipients for review. Unverified references do not count as offers. Recheck eligibility before approval and dispatch. Bind approval to the revision, recipients and message. Require new approval for changes.
4. **Compare replies.** Separate alternatives from exact matches. Compare equivalent quantities, delivered totals, lead times and validity. Flag missing costs and expired offers. A request for quotation places no order.

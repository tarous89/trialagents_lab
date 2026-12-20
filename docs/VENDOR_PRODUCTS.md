# Shared supplier directory

The web app, ChatGPT and Claude share one directory across every product type. The original catalogue, source names, sellers, country policies and recipient reviews keep their own keys. A catalogue change or a new product family adds evidence to an existing vendor whenever possible.

## Directory coverage on 20 December 2026

Release 2026-12-20.2 contains 5,189 directory records and 42 explicit alias mappings, giving 5,147 canonical IDs. These include provisional organizations. The migration retains the first 4,292 records and adds 183 sponsor leads and 714 Registry leads. Of 23 new identity mappings, 15 consolidate reviewed SelectScience name variants. Other mappings join institutions, brand portfolios or company profiles. Preserve distinct source IDs for routes, ownership checks and delivery.

| Source | Input | Matched labels or profiles | Distinct IDs | Existing or primary | Custom only | Any listed cells | Any listed product |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cellosaurus | 259 | 225 | 220 | 86 | 17 | 103 | 106 |
| SelectScience | 3,853 | 3,853 | 3,823 | 45 | 11 | 56 | 173 |
| Scientist.com | 275 | 275 | 272 | 21 | 8 | 29 | 48 |
| Antibody Registry | 4,704 | 917 | 902 | 43 | 4 | 47 | 82 |
| Initial directory | 500 | 500 | 493 | 122 | 28 | 150 | 156 |
| All sources combined | | | **5,147** | **128** | **29** | **157** | **291** |

Rows overlap. An organization gets credit for all evidence on its canonical ID. Membership in a source does not establish that the source documented the offer. Where different banks have separate catalogues and distribution processes, keep them distinct. A listing may require licensing or material transfer approval. No item, stock, price, buyer, shipping, recipient or dispatch approval follows from these counts.

The cell catalogue has 276 IDs. Of the 157 documented suppliers, 89 list existing lines, 65 list primary cells and 26 list both. Of 60 custom services, 31 also offer existing lines or primary cells. Another 117 IDs have only Cellosaurus evidence for cells, including 11 with structured references and 106 with web references alone. Two more have only indexed cell leads. Counts cover every species in the release. Review the requested product scope before use.

The prior 139 listed suppliers are retained. Among 131 restored Cellosaurus IDs, 13 gained listing evidence and Ximbio mapped to the existing CancerTools identity. Another four additions came from previously unlinked Scientist.com profiles and one from SelectScience. The 34 archived-only labels remain in a separate table. Use distinct previous IDs for reconciliation because FCDI and Fujifilm CDI share one ID.

Across the eight other planned families, 193 organizations have documented offerings, including 62 cell suppliers. This gives 288 distinct IDs plus three with only differentiated models. Across all twelve types, 517 listed pairs represent 291 organizations. Of those, 101 list multiple categories.

### Profile classification

All 4,128 public profiles are evaluated against all 12 product types. Each profile links to a directory ID. A match can come from documented evidence, an organization-level Registry label, a provider reference or an indexed title. Unresolved pairs stay unknown. A title can refer to a compatible instrument, a reagent or an old brand. An indexed title cannot establish a listed offer. The public sitemaps have no reliable item-to-seller key. Screening uses the available evidence and selected public catalogue checks. It is not a full website review.

| Profiles | At least one listed type | Leads only | Unknown |
|---|---:|---:|---:|
| SelectScience | 188 | 119 | 3,546 |
| Scientist.com | 50 | 9 | 216 |
| Of which newly processed Scientist.com | 18 | 3 | 171 |

### Rebuild and reconcile

Run the standard installer on a new file or a copy of the preceding release. It loads the pinned [organization data](../vendor_data/coverage.json) and creates the [coverage views](../vendor_data/coverage.sql). The optional second command restores the excluded credits from the private antibody snapshot. It validates every label and frequency against the source digest. Keep this database outside Git. The CSV command expects a new output path.

```sh
python -m cell_lines.vendors vendors.sqlite
python -m vendor_coverage vendors.sqlite TrialAgentsLab-Antibodies.sqlite
python -m export_cell_catalogue vendors.sqlite cells.csv
```

| Relation | Purpose |
|---|---|
| `cell_catalogue` | All 276 IDs, with separate listing, product and source flags. |
| `cell_suppliers` | The documented subset of 157. |
| `cellosaurus_coverage`, `cellosaurus_archive` | Label counts, original IDs and archived-only labels. |
| `restored_provider_review` | Trace each prior candidate through evidence and alias changes. |
| `scientist_profile` | All sponsor slugs with source members and mapping provenance. |
| `registry_label` | Organization labels and optional local credits with reference counts. |
| `profile_classification`, `profile_screen` | Per-category status and per-profile summaries. Unknown means evidence is insufficient. |

The Registry has 4,704 labels across 2,924,896 distinct records. Keep all 167 prior mappings. Of 4,537 additional labels, 750 map to organizations. Normalize case, punctuation, spacing and legal suffixes, then review collisions and explicit aliases. The release pins these decisions. The 917 mapped labels represent 902 IDs and 2,917,607 records. The remaining 3,787 labels include citation-like strings, personal credits, institutional attributions and ambiguous names. Preserve them locally without supplier IDs. Their reference counts sum to 7,289. A Registry label alone never establishes an offer.

## How we screened SelectScience

Keep all 3,853 company profiles in discovery. Review the 48 companies linked from the cell category individually. 25 profiles mapped to 24 suppliers with an in-scope offer, including four custom-only suppliers. 23 profiles remain on hold. Preserve the reason for each decision in `selectscience_cell_review`. A historical profile can point to a successor. For example, Cisbio and Revvity count once.

Search outside the category using other company matches, source names, product listings and supplier websites. This identified 32 additional SelectScience suppliers, including 25 listing existing lines or primary cells. Record missing evidence as unknown. Do not equate media, instruments, cell-based kits, differentiated cell models, microbial products or manufacturing-only development with a qualifying cell offer. Use the same evidence standard for single-source profiles. Scientist.com overlap affects priority after eligibility checks.

The screening uses a snapshot of public listings and previously collected capability evidence. It does not establish that every company in the wider directory has been individually checked. Keep adding sources for unresolved entries. Search results and registry matches alone stay out of listed counts.

## Read the shared index

Run `python -m cell_lines.vendors path/to/directory.sqlite` on a fresh database or the prior dictionary. It installs the source tables and then applies the [shared migration](../vendor_products.py) in its own transaction. Repeat runs validate the release. Preserve the [Cellosaurus attribution and route rules](VENDORS.md). Changes to the pinned reference data require a new version and migration. Store live reviews separately.

| Relation | Use |
|---|---|
| `vendor_directory` | One canonical entry, with a display name and source flags. Unresolved leads remain provisional. |
| `vendor_member` and `vendor_identity` | Resolve a source ID to one supplier. Keep the original label, rationale and identity evidence. |
| `product_type` | Stable product codes and buyer-facing labels. |
| `vendor_product` | One row per canonical supplier and product type. Require `listed = 1` for discovery of documented offers. |
| `vendor_product_evidence` | Source-specific URL, date, detail and basis. Follow the actual source member for catalogue and route checks. |
| `cell_suppliers` | One row per listed cell supplier with independent flags for the three offer types. |

`published` means a public product, catalogue, order form, service page or product document. `directory` means a product-specific directory listing. `indexed` and `registry` are leads only. The [Antibody Registry](https://www.antibodyregistry.org/download) provides CC0 identity references. Of 902 linked IDs, 52 have separate antibody listings. This index stores no duplicate antibody catalogue. Look up individual records through the [antibody workflow](ANTIBODIES.md).

Use the appropriate cell subtype or the other requested product code for each item. For example, find listed primary cell suppliers that also list antibodies.

```sql
SELECT s.vendor_id, s.display_name, s.in_selectscience
FROM cell_suppliers s JOIN vendor_product p USING (vendor_id)
WHERE s.primary_cell AND p.product_code='antibody' AND p.listed
ORDER BY s.display_name;
```

Retrieve the supporting offer and responsible source separately.

```sql
SELECT m.member_id, m.display_name, e.product_code, e.url, e.basis, e.checked_on
FROM vendor_member m JOIN vendor_product_evidence e USING (member_id)
WHERE m.vendor_id = ? AND e.product_code = ?
  AND e.basis IN ('published','directory');
```

A multi-product supplier may receive one combined request only if the specific recipient and route are eligible for every included item. Check each product, format, destination, end use and seller separately. Never inherit a price, contact, shipping decision or approval from a related brand or a different product. Apply the existing shortlist and full-batch authorization rules. Importing the dictionary grants no permission to contact anyone.

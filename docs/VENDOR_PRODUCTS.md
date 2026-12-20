# Unified vendor and product directory

Release `2026-12-20.4` covers 5,146 canonical IDs from 5,189 source members and 43 alias mappings. This includes provisional organizations. The additional alias joins Jackson ImmunoResearch Labs to the SelectScience record for Jackson ImmunoResearch Laboratories Inc. Both original IDs, their evidence and their routes remain available.

App clients call `product_index.menu(db)` for the nine selection groups and 46 individual products. Store the selected `product_id` on the item. Use `product_index.listed_vendors(db, product_id)` to read the indexed list of canonical IDs. Selecting a category never qualifies a vendor. Look up item identity, seller, buyer, availability, shipping, rights and quote approval separately. The offline directory grants no RFQ authority.

## Normalization

The menu covers the nine current Lab categories. Sixteen prior product IDs remain stable. The broad enzyme, assay kit and consumable entries became 24 distinct products. Four DNA and two RNA entries account for the remaining additions. The three retired IDs resolve only through the historical category mapping. Never expand broad evidence to all products in the category.

Use `product_index.resolve_product(db, value)` for a known ID, label or curated alias. It normalizes Unicode, case, punctuation and spacing. A category, ambiguous phrase or unknown term returns `None`. Ask for clarification when selection is ambiguous. Keep quantity, pack, size, seller availability and delivery conditions on the item or offer. Apply the [scope rules](../vendor_data/product_terms.json) to distinguish overlapping descriptions. A dedicated PCR plate belongs under PCR plates even if its description also says microplate.

The master lists 40 products with documented suppliers. RNA ladders, pipette tips, laboratory flasks and laboratory gloves have leads only. Native proteins and mRNA have no specific evidence. Product coverage is independent of request readiness. The [40 additional v2 templates](PRODUCT_FORMS.md) complement the four cell and two antibody products. All 46 product IDs have an intake path. Preserve the existing review limits for custom work and the separate checks for each seller.

## Product breakdown

Each row counts a canonical ID once. Listed means documented in a public catalogue, service page or product-specific directory. An additional lead has product evidence from an index or registry only. A zero means the snapshot has no supporting assignment. Suppliers can appear in several rows.

| Category | Product | Product ID | Listed | Additional leads |
|---|---|---|---:|---:|
| Cells | Established cell lines | `cell_line` | 89 | 1 |
| Cells | Primary cells | `primary_cell` | 65 | 0 |
| Cells | Custom cell lines | `custom_cell_line` | 60 | 2 |
| Cells | Differentiated cell models | `derived_cell` | 6 | 1 |
| Antibodies | Primary antibodies | `primary_antibody` | 20 | 11 |
| Antibodies | Secondary antibodies | `secondary_antibody` | 7 | 42 |
| DNA | Plasmids | `plasmid` | 2 | 0 |
| DNA | DNA oligonucleotides | `dna_oligo` | 9 | 0 |
| DNA | Gene synthesis | `gene_synthesis` | 1 | 0 |
| DNA | DNA fragments | `dna_fragment` | 1 | 0 |
| DNA | Genomic DNA | `genomic_dna` | 1 | 0 |
| DNA | cDNA clones | `cdna_clone` | 1 | 0 |
| DNA | DNA ladders | `dna_ladder` | 1 | 1 |
| RNA | mRNA | `mrna` | 0 | 0 |
| RNA | siRNA | `sirna` | 3 | 0 |
| RNA | RNA oligonucleotides | `rna_oligo` | 8 | 0 |
| RNA | Extracted RNA | `extracted_rna` | 2 | 0 |
| RNA | RNA ladders | `rna_ladder` | 0 | 1 |
| Proteins | Recombinant proteins | `recombinant_protein` | 28 | 0 |
| Proteins | Native proteins | `native_protein` | 0 | 0 |
| Peptides | Catalogue peptides | `catalogue_peptide` | 6 | 0 |
| Peptides | Custom peptides | `custom_peptide` | 4 | 0 |
| Enzymes | DNA polymerases | `dna_polymerase` | 12 | 1 |
| Enzymes | RNA polymerases | `rna_polymerase` | 1 | 0 |
| Enzymes | Reverse transcriptases | `reverse_transcriptase` | 3 | 0 |
| Enzymes | Restriction enzymes | `restriction_enzyme` | 4 | 0 |
| Enzymes | Other nucleases | `nonrestriction_nuclease` | 3 | 0 |
| Enzymes | Ligases | `ligase` | 1 | 0 |
| Enzymes | Proteases | `protease` | 4 | 0 |
| Assay kits | ELISA kits | `elisa_kit` | 26 | 0 |
| Assay kits | Other immunoassay kits | `non_elisa_immunoassay` | 3 | 0 |
| Assay kits | Cell-based assay kits | `cell_assay_kit` | 5 | 1 |
| Assay kits | Reporter assay kits | `reporter_kit` | 2 | 0 |
| Assay kits | Biochemical assay kits | `biochemical_kit` | 5 | 1 |
| Assay kits | Nucleic acid assay kits | `nucleic_acid_kit` | 2 | 0 |
| Consumables | Pipette tips | `pipette_tip` | 0 | 1 |
| Consumables | Disposable pipettes | `disposable_pipette` | 1 | 0 |
| Consumables | Laboratory tubes | `lab_tube` | 17 | 0 |
| Consumables | Sample vials | `sample_vial` | 9 | 1 |
| Consumables | Microplates | `microplate` | 15 | 3 |
| Consumables | PCR plates | `pcr_plate` | 6 | 0 |
| Consumables | Cell culture vessels and inserts | `cultureware` | 5 | 1 |
| Consumables | Filtration supplies | `filter_supply` | 2 | 0 |
| Consumables | Caps, seals and septa | `lab_closure` | 5 | 1 |
| Consumables | Laboratory flasks | `lab_flask` | 0 | 1 |
| Consumables | Laboratory gloves | `lab_glove` | 0 | 1 |

The 445 listed vendor-product pairs cover 274 organizations. Of these, 193 have one listed product and 81 have more than one. There are another 71 product leads. Twenty-three suppliers have listed antibody roles, including four offering both. The Cells category includes differentiated models and has 160 listed organizations. The existing `cell_suppliers` view still covers the original three cell products and has 157.

## Category coverage and discovery

The first two count columns include evidence from every product in that category. An organization appears once per category. The last column counts suppliers with only broad evidence and no specific assignment, even as a lead. Unclassified profiles remain in the directory.

| Category | Any evidence | Documented category or product | Documented individual product | Category only |
|---|---:|---:|---:|---:|
| Cells | 279 | 160 | 160 | 116 |
| Antibodies | 920 | 66 | 23 | 852 |
| DNA | 29 | 28 | 16 | 12 |
| RNA | 21 | 21 | 11 | 9 |
| Proteins | 28 | 28 | 28 | 0 |
| Peptides | 13 | 13 | 10 | 3 |
| Enzymes | 32 | 31 | 25 | 6 |
| Assay kits | 51 | 49 | 39 | 10 |
| Consumables | 68 | 61 | 56 | 5 |

Across categories, 291 vendors have documented offerings. Seventeen of these have no documented individual product. The previous index counted 282 vendors with specific listings. Splitting broad products and reclassifying the evidence reduced this by eight on balance. All vendor IDs and all 1,538 underlying evidence records remain. For antibodies, 43 of the 66 documented suppliers still lack a documented role. A Registry label does not promote a category listing into a primary or secondary antibody listing. A category lead can coexist with a narrower signal. Use `category_only=1` for the 1,013 vendor-category pairs with no product signal and `has_listed_product=0` for all broad leads still awaiting a documented individual product.

## Database contract

| Relation | Purpose |
|---|---|
| `vendors` | Read-only view over the canonical vendor directory. Use `vendor_member` to resolve source IDs. |
| `product_categories`, `products` | Ordered menu and stable product codes. Categories are for navigation and reporting. |
| `product_master` | One row per product, with its definition, aliases and counts. |
| `product_scope`, `product_alias` | Definitions and unique normalized lookup keys. |
| `legacy_product_category` | Broad source codes retained for historical interpretation. |
| `vendor_products` | Primary key on vendor and product. Index on product, listing flag and vendor for matching. |
| `product_evidence` | Source member, original URL, basis, date and detail behind a product assignment. |
| `category_lead_evidence`, `category_leads` | Broad source evidence and the deduplicated review queue. |
| `product_counts`, `category_counts` | Reproducible coverage reports. Zero-count menu entries are retained. |

```sql
SELECT v.vendor_id, v.display_name
FROM vendor_products p JOIN vendors v USING (vendor_id)
WHERE p.product_id = ? AND p.listed = 1;

SELECT category_id, vendor_id, category_listed
FROM category_leads WHERE category_only = 1;

SELECT * FROM product_counts;
SELECT * FROM category_counts;
```

A multi-product supplier can receive one combined request only if the specific recipient and route qualify for every item. The matching index never copies availability, shipping, contract terms or permissions between brands or products. Recheck the source member behind every offer.

## Rebuild or upgrade

Run these commands from the repository root. Start with a new database or a copy of the preceding snapshot. The second and third commands are optional. They restore private attribution labels and audit role signals against the matching local Registry file. Keep SQLite and raw Registry exports outside Git.

```sh
python -m cell_lines.vendors vendors.sqlite
python -m vendor_coverage vendors.sqlite TrialAgentsLab-Antibodies.sqlite
python -m registry_role_audit vendors.sqlite TrialAgentsLab-Antibodies.sqlite
python -m export_product_master vendors.sqlite products.csv
python -m export_vendor_products vendors.sqlite directory.csv
python -m unittest discover -s tests -v
```

The [migration](../product_index.py) loads the [product menu](../vendor_data/products.json), [reviewed source assignments](../vendor_data/product_review.jsonl), [Registry role signals](../vendor_data/registry_roles.jsonl) and [schema](../vendor_data/products.sql) inside the product transaction. Published and directory evidence can support a listed assignment. A reviewed record can support several product codes. The [additional schema](../vendor_data/product_terms.sql) provides the product master. Upgrades from 2026-12-20.3 check the previous derived rows before replacing the index and roll back on a validation error. Neither native protein nor mRNA coverage is inferred from broader product families.

The 54 [Registry signals](../registry_role_audit.py) come from mapped labels with an explicit primary or secondary antibody phrase in the reference name, excluding ambiguous roles, controls, kits and accessory wording. Counts represent observations. These signals can only add leads. Cellosaurus provider references stay at category level unless separate product evidence exists. Preserve [Cellosaurus attribution](VENDORS.md) on export.

For refreshes, review the source mappings, issue a new version and digest, rebuild a copy and reconcile the reports before switching. The singular `product_type`, `vendor_product`, `vendor_product_evidence` and `profile_classification` objects preserve the twelve original source classifications for historical reports. Use the plural `vendor_products` for all new matching.

## Historical source audit for release 2026-12-20.2

The numbers below describe the previous snapshot before product separation and the additional alias. The original source tables and reports remain available for comparison.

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

The Registry has 4,704 labels across 2,924,896 distinct records. Keep all 167 prior mappings. Of 4,537 additional labels, 750 map to organizations. Normalize case, punctuation, spacing and legal suffixes, then review collisions and explicit aliases. The release pins these decisions. The 917 mapped labels represent 902 IDs and 2,917,607 records. The remaining 3,787 labels include citation-like strings, personal credits, institutional attributions and ambiguous names. Preserve them locally without supplier IDs. Their reference counts sum to 7,289. A Registry label alone never establishes an offer.

## How we screened SelectScience

Keep all 3,853 company profiles in discovery. Review the 48 companies linked from the cell category individually. 25 profiles mapped to 24 suppliers with an in-scope offer, including four custom-only suppliers. 23 profiles remain on hold. Preserve the reason for each decision in `selectscience_cell_review`. A historical profile can point to a successor. For example, Cisbio and Revvity count once.

Search outside the category using other company matches, source names, product listings and supplier websites. This identified 32 additional SelectScience suppliers, including 25 listing existing lines or primary cells. Record missing evidence as unknown. Do not equate media, instruments, cell-based kits, differentiated cell models, microbial products or manufacturing-only development with a qualifying cell offer. Use the same evidence standard for single-source profiles. Scientist.com overlap affects priority after eligibility checks.

The screening uses a snapshot of public listings and previously collected capability evidence. It does not establish that every company in the wider directory has been individually checked. Keep adding sources for unresolved entries. Search results and registry matches alone stay out of listed counts.


For audit work, `restored_provider_review` records outcomes for the 131 prior candidates, `scientist_profile` preserves sponsor links and `registry_label` retains the attribution frequencies. Use `profile_screen` for broad source-level coverage. The legacy export command `python -m export_cell_catalogue vendors.sqlite cells.csv` retains its three-product scope.

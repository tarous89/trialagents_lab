# Unified vendor and product directory

See the [25-vendor enrichment pilot](ENRICHMENT_PILOT.md) for frozen search profiles, contact leads and on-demand price checks.
See [search enrichment](VENDOR_ENRICHMENT.md) for all 996 subsequent profiles. Search leads require independent seller and route checks.

Release `2026-12-22.17` covers 5,536 canonical IDs from 5,584 source members and 48 alias mappings. This includes provisional organizations. Regional sellers remain separate unless identity evidence supports a merge.

App clients call `product_index.menu(db)` for the nine selection groups and 46 individual products. Store the selected `product_id` on the item. Use `product_index.listed_vendors(db, product_id)` to read the indexed list of canonical IDs. Selecting a category never qualifies a vendor. Look up item identity, seller, buyer, availability, shipping, rights and quote approval separately. The offline directory grants no RFQ authority.

## Normalization

The menu covers the nine current Lab categories. Sixteen prior product IDs remain stable. The broad enzyme, assay kit and consumable entries became 24 distinct products. Four DNA and two RNA entries account for the remaining additions. The three retired IDs resolve only through the historical category mapping. Never expand broad evidence to all products in the category.

Use `product_index.resolve_product(db, value)` for a known ID, label or curated alias. It normalizes Unicode, case, punctuation and spacing. A category, ambiguous phrase or unknown term returns `None`. Ask for clarification when selection is ambiguous. Keep quantity, pack, size, seller availability and delivery conditions on the item or offer. Apply the [scope rules](../vendor_data/product_terms.json) to distinguish overlapping descriptions. A dedicated PCR plate belongs under PCR plates even if its description also says microplate.

All 46 products have at least one catalogue listing in this release. The [40 additional intake forms](PRODUCT_FORMS.md) complement four cell and two antibody products. Product coverage is independent of request readiness.

## Directory discovery

Batches 01–05 added 57 suppliers and 83 consumable listings. Subsequent batches cover the other eight categories. The screens used public search results and product pages. The catalogues have not been exhausted.

## Directory batch 01

[Batch 01](../vendor_data/directory_01.json) adds 14 supplier identities and 21 listings across seven consumable types. Release .8 contained 2,594 pairs including 419 leads. This is a targeted sample. Directory coverage remains open.

Biocompare led to ADS Biotec and Labome to Aurora Microplates. Both have first-party catalogue evidence. Fisher product pages identified five more suppliers. UK distributor and supplier catalogues yielded seven, including Supertouch and Unigloves via Marken Chemicals. Keep each reseller separate from its represented brands. Existing names such as ABDOS, SHOWA and Halyard were excluded. Sentinel and Marken were held for identity review.

New vendors have no shipping or contact permissions.

## Directory batch 02

[Batch 02](../vendor_data/directory_02.json) adds 15 suppliers and 15 listings. Fisher listings, UK distributor portfolios and Malaysian manufacturer catalogues document disposable gloves. Bodyguards and Aurelia are assigned to Polyco Healthline and Supermax respectively.

## Directory batch 03

[Batch 03](../vendor_data/directory_03.json) adds 10 suppliers and 11 listings. Fisher, distributor listings and manufacturer catalogues support ten flask listings and one tube listing. Vitrify uses the Perfect Glass Instrument Co identity. SIMAX is indexed under Kavalierglass.

## Directory batch 04

[Batch 04](../vendor_data/directory_04.json) adds 13 suppliers and 13 listings. The [Fisher A–Z directory](https://www.fishersci.com/us/en/browse/brands) supplied 432 brand entries for name screening. Individual catalogue checks covered selected consumable suppliers. Dynalon was excluded because Calibre Scientific is already present. The directory includes manufacturers, product brands and unrelated industries.

## Directory batch 05

[Batch 05](../vendor_data/directory_05.json) adds 5 suppliers and 23 listings. Name screening covered 87 distinct labels on the [Biocompare consumables page](https://www.biocompare.com/23218-Supplies-Consumables/) and 98 domain labels from the [Labome consumables list](https://www.labome.com/method/Consumables-Companies.html). These overlap and include brands. Supplier pages document individual products. Quality Biological distributes ten product types and GenFollower lists eight. AutoGen sells LVL tubes. LVL remains a separate existing supplier. Bento Bio was found through follow-up searches.

## December 20 cross-directory reconciliation

Batches 06 and 07 added 84 unique vendor-product pairs across all 35 products outside consumables. The 18 new identities account for 54 pairs. The other 30 are new associations for existing identities. Bioss, MatTek and BioLegend now have their first listed product. The earlier discovery audits remain unchanged. In particular, Fisher supplied new evidence for BioLegend after its original search returned no product. The number of suppliers with a documented product rose from 985 to 1,006.

Each product was searched in Biocompare, Labome, Fisher Scientific and distributor portfolios. Results may overlap between sources. A retained evidence URL documents a listing and does not guarantee current stock, supply eligibility or a quote.

## Directory batch 06

[Batch 06](../vendor_data/directory_06.json) adds 10 supplier identities and 40 listings. The 18 product searches for cells, antibodies, DNA and RNA each covered Biocompare, Labome, Fisher Scientific and distributor portfolios. New evidence includes Labome antibody roles, Biocompare differentiated models, Fisher catalogue entries and distributor listings from LabForce, Abyntek and Nucleus Biotech. Historical cell supplier routing is unchanged.

## Directory batch 07

[Batch 07](../vendor_data/directory_07.json) adds 8 supplier identities and 44 listings. The other 17 product searches covered proteins, peptides, enzymes and assay kits across Biocompare, Labome, Fisher Scientific and distributor portfolios. A separate ligase kit was excluded from standalone enzyme counts. Two additional Bon Opus listings cover primary antibodies and gene synthesis. The totals count supplier identities separately from the brands they carry only when both have product evidence.

## Directory batch 08

[Batch 08](../vendor_data/directory_08.json) adds 0 supplier identities and 5 listings. Enrichment added two recombinant protein listings, one DNA ladder, one cultureware listing and one protease from indexed catalogue evidence.

## Directory batch 09

[Batch 09](../vendor_data/directory_09.json) adds 0 supplier identities and 162 listings. The [search enrichment](VENDOR_ENRICHMENT.md) screened product titles on vendor domains. Check exact items and packs on demand.

## Directory batch 10

[Batch 10](../vendor_data/directory_10.json) adds 18 primary cell listings on 22 December 2026. Searches covered blood, skin, liver, kidney and neural cells. We checked seller names, brands and domains against existing records. We counted a supplier once even when it listed several cell types. The 92 listed IDs have 92 distinct domains and 73 distinct email leads. This is a targeted catalogue review. It does not certify corporate independence, current stock or delivery.

| Evidence | New directory entries | Existing IDs with a new listing |
|---|---|---|
| Blood | First Choice Bio, Bloodworks Bio, Cell Generation, HumanCells Bio, Research Donors | CGT Global (StemExpress) |
| Skin | Preci | Cells Online, Life Technologies India, BioFargo |
| Liver | Primacyt, TriDix Bio, MB Biosciences, Novabiosis | 3H Biomedical |
| Renal, neural and endothelial | Helier Scientific, QBM Cell Science | Caltag Medsystems |

[First Choice Bio](https://www.firstchoicebio.com/human-primary-cells-normal-human-donor-mnc/fresh-healthy-human-donor-peripheral-blood-mono-nuclear-cells) and QuickCells count once. [CGT Global](https://cgt.global/awards-recognition/) retains the StemExpress ID `lead-028`. Cells Online, Life Technologies India and StemExpress gain their first individual product listing. The remaining three existing vendors already had other products. Independent distributors with their own offers remain distinct from the original manufacturer.

We held AnaBios and BeCytes out of the incremental count because of overlap with [Cell Systems](https://anabios.com/anabios-acquires-cell-systems-expands-human-cell-portfolio-for-drug-discovery/) and [BioIVT](https://becytes.com/). We excluded an assay-only result and avoided counting Creative Bioarray's cellstrains.com catalogue twice. Earlier source audits retain their original counts.

## Targeted web searches (historical release .7)

All 4,581 remaining IDs were searched in [31 batches](WEB_SCREEN.md). The release adds 356 documented listings and 41 leads. The 2,573 indexed pairs include 2,154 listings and 419 leads. There are 4,373 canonical vendors without a product match. The [importer](../web_screen.py) preserves original IDs and validates the saved cohort. Use the vendor export to see unresolved records and the offerings export to follow source links.

## Second discovery pass (historical release .6)

All 4,731 canonical IDs without a product match in release .5 were screened against 40,554 SelectScience titles. We tokenized names and slugs using lowercase ASCII letters and digits, looked for a shared token of at least five characters unique to one vendor ID across names and aliases in `vendor_member`, then required a contiguous product label or alias in the slug. This flagged 72 candidates. Common words, compatibility mentions and unlinked titles cannot establish an offer. We also compared normalized names across the directory, ignoring punctuation and common legal suffixes. Regional companies and ambiguous matches remain separate.

Targeted public searches covered 150 vendor IDs selected using registry frequency, name, category and title signals. We reviewed indexed supplier catalogue text, product pages and documents. This is a selective web review. An attempted domain search may return no results. A search domain is a candidate, not an approved supplier website. The [screening snapshot](../vendor_data/discovery2.json) retains the candidate IDs, queried domains, alias decision and accepted evidence. The [importer](../discovery2.py) pins the input population and reconstructs the audit in `discovery_pass2`. Join on `member_id` to preserve the original population.

| Outcome | IDs |
|---|---:|
| Newly listed | 80 |
| Additional leads only | 4 |
| Merged into an already listed ID | 1 |
| Unknown after targeted web search | 65 |
| Unknown after directory screen alone | 4,581 |

The second pass added 131 listed pairs and six leads, including two new listings under the existing USBio ID. All 2,039 prior pairs remain unchanged. The .6 exports contained 2,176 pairs with 1,798 listings and 378 leads. Of 5,453 vendors, 4,646 lack product-specific evidence. Use `outcome='unknown' AND searched_domain IS NULL` to reconstruct the 4,581 inputs for the next release. Blank fields mean unknown.

## First catalogue expansion (release .5)

The previous snapshot had 274 vendors with 445 listed product relationships. This pass screened 1,908 distinct public result URLs across all nine categories. It retained 717 source URLs covering 482 vendor IDs, including 308 new identities. The [evidence snapshot](../vendor_data/catalogue.json) includes 1,624 observations. It adds 1,222 listed relationships, including ten upgrades from lead status. All previous assignments remain represented.

- Product names, catalogue headings and matching product terms in indexed supplier pages and brochures informed classification. The screening combined product-term rules and review of domains and product groups. It did not include a manual audit of every page or a stock check. Some listings are distributor portfolios. Check the original source before relying on a match.
- Direct supplier product or catalogue evidence can be classified as `published`. Weaker indications, including historical or indirect material, remain `indexed` for review. The date records screening time. The vendor may have changed the page or discontinued the product. A single word match can be ambiguous, especially in kit contents and compatibility text.
- Map recognized regional domains and brands to existing vendor IDs where supported. New `web-` records use public trading names or website identifiers and remain provisional until the exact legal seller and route are verified. No stock, contact, shipping, territory or permission conclusion follows from a listing.

## Product breakdown

Each row counts a canonical ID once. Listed means documented in a public catalogue, service page or product-specific directory. Additional leads have only indirect, indexed or registry evidence. A zero means the snapshot has no supporting assignment. Suppliers can appear in several rows.

| Category | Product | Product ID | Listed | Additional leads |
|---|---|---|---:|---:|
| Cells | Established cell lines | `cell_line` | 116 | 4 |
| Cells | Primary cells | `primary_cell` | 92 | 0 |
| Cells | Custom cell lines | `custom_cell_line` | 65 | 3 |
| Cells | Differentiated cell models | `derived_cell` | 24 | 1 |
| Antibodies | Primary antibodies | `primary_antibody` | 141 | 31 |
| Antibodies | Secondary antibodies | `secondary_antibody` | 151 | 53 |
| DNA | Plasmids | `plasmid` | 19 | 9 |
| DNA | DNA oligonucleotides | `dna_oligo` | 21 | 7 |
| DNA | Gene synthesis | `gene_synthesis` | 22 | 7 |
| DNA | DNA fragments | `dna_fragment` | 11 | 9 |
| DNA | Genomic DNA | `genomic_dna` | 19 | 1 |
| DNA | cDNA clones | `cdna_clone` | 16 | 3 |
| DNA | DNA ladders | `dna_ladder` | 57 | 8 |
| RNA | mRNA | `mrna` | 15 | 0 |
| RNA | siRNA | `sirna` | 14 | 4 |
| RNA | RNA oligonucleotides | `rna_oligo` | 22 | 7 |
| RNA | Extracted RNA | `extracted_rna` | 13 | 5 |
| RNA | RNA ladders | `rna_ladder` | 26 | 2 |
| Proteins | Recombinant proteins | `recombinant_protein` | 144 | 11 |
| Proteins | Native proteins | `native_protein` | 31 | 5 |
| Peptides | Catalogue peptides | `catalogue_peptide` | 37 | 3 |
| Peptides | Custom peptides | `custom_peptide` | 41 | 4 |
| Enzymes | DNA polymerases | `dna_polymerase` | 51 | 8 |
| Enzymes | RNA polymerases | `rna_polymerase` | 26 | 6 |
| Enzymes | Reverse transcriptases | `reverse_transcriptase` | 22 | 6 |
| Enzymes | Restriction enzymes | `restriction_enzyme` | 23 | 6 |
| Enzymes | Other nucleases | `nonrestriction_nuclease` | 23 | 4 |
| Enzymes | Ligases | `ligase` | 22 | 20 |
| Enzymes | Proteases | `protease` | 26 | 18 |
| Assay kits | ELISA kits | `elisa_kit` | 248 | 28 |
| Assay kits | Other immunoassay kits | `non_elisa_immunoassay` | 26 | 6 |
| Assay kits | Cell-based assay kits | `cell_assay_kit` | 25 | 8 |
| Assay kits | Reporter assay kits | `reporter_kit` | 15 | 3 |
| Assay kits | Biochemical assay kits | `biochemical_kit` | 31 | 6 |
| Assay kits | Nucleic acid assay kits | `nucleic_acid_kit` | 14 | 1 |
| Consumables | Pipette tips | `pipette_tip` | 123 | 15 |
| Consumables | Disposable pipettes | `disposable_pipette` | 69 | 9 |
| Consumables | Laboratory tubes | `lab_tube` | 155 | 12 |
| Consumables | Sample vials | `sample_vial` | 62 | 10 |
| Consumables | Microplates | `microplate` | 66 | 11 |
| Consumables | PCR plates | `pcr_plate` | 68 | 6 |
| Consumables | Cell culture vessels and inserts | `cultureware` | 61 | 10 |
| Consumables | Filtration supplies | `filter_supply` | 76 | 15 |
| Consumables | Caps, seals and septa | `lab_closure` | 65 | 21 |
| Consumables | Laboratory flasks | `lab_flask` | 53 | 6 |
| Consumables | Laboratory gloves | `lab_glove` | 59 | 7 |

The 2,506 listed vendor-product pairs cover 1,021 organizations. Of these, 480 have one listed product and 541 have more than one. There are another 147 vendors with only product leads. Among 201 suppliers with documented antibody roles, 91 have both roles. The Cells group has 210 listed organizations. The historical `cell_suppliers` view retains the earlier three-product scope and 157 listed organizations.

## Category coverage and discovery

The first two count columns include evidence from every product in that category. An organization appears once per category. The last column counts suppliers with only broad evidence and no specific assignment, even as a lead. Unclassified profiles remain in the directory.

| Category | Any evidence | Documented category or product | Documented individual product | Category only |
|---|---:|---:|---:|---:|
| Cells | 323 | 210 | 210 | 106 |
| Antibodies | 972 | 235 | 201 | 709 |
| DNA | 149 | 125 | 117 | 8 |
| RNA | 97 | 86 | 78 | 7 |
| Proteins | 162 | 151 | 151 | 0 |
| Peptides | 60 | 56 | 54 | 2 |
| Enzymes | 118 | 103 | 99 | 3 |
| Assay kits | 317 | 284 | 280 | 4 |
| Consumables | 352 | 311 | 308 | 3 |

Across categories, 1,030 vendors have documented offerings. Of those, 9 lack specific product listings. Use `category_only=1` for the 842 vendor-category pairs with no specific product signal. A category signal never establishes an individual product or a seller’s eligibility.

## Database contract

| Relation | Purpose |
|---|---|
| `vendor_web_screen` | Original ID, batch, priority, search count, distinct returned URL count and evidence outcome. |
| `vendors` | Read-only view over the canonical vendor directory. Use `vendor_member` to resolve source IDs. |
| `product_categories`, `products` | Ordered menu and stable product codes. Categories are for navigation and reporting. |
| `product_master` | One row per product, with its definition, aliases and counts. |
| `product_scope`, `product_alias` | Definitions and unique normalized lookup keys. |
| `legacy_product_category` | Broad source codes retained for historical interpretation. |
| `vendor_products` | Primary key on vendor and product. Index on product, listing flag and vendor for matching. |
| `catalogue_evidence` | Additional dated public sources and matched terms. One retained source per vendor and product for this expansion. |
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
python -m export_vendor_products vendors.sqlite offerings.csv --offerings
python -m unittest discover -s tests -v
```

The [migration](../product_index.py) loads the [product menu](../vendor_data/products.json), [reviewed source assignments](../vendor_data/product_review.jsonl), [Registry role signals](../vendor_data/registry_roles.jsonl) and [schema](../vendor_data/products.sql) inside the product transaction. Published and directory evidence can support a listed assignment. A reviewed record can support several product codes. The [additional schema](../vendor_data/product_terms.sql) provides the product master. Upgrades from 2026-12-20.3 check the previous derived rows before replacing the index and roll back on a validation error. The [catalogue importer](../catalogue.py) extends the previous release inside the same transaction. The new [views](../vendor_data/catalogue.sql) combine historical and additional evidence. Neither native protein nor mRNA coverage is inferred from broader product families.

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

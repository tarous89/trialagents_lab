# Vendor dictionary and delivery checks

See the [25-vendor enrichment pilot](ENRICHMENT_PILOT.md) for frozen search profiles, contact leads and on-demand price checks.
See [search enrichment](VENDOR_ENRICHMENT.md) for all 996 subsequent profiles. Search leads require independent seller and route checks.

Use the [shared supplier index](VENDOR_PRODUCTS.md) for all product families, counts and source evidence. The directory statistics below include discovery leads. For new matching select a product from `product_index.menu(db)` and call `product_index.listed_vendors(db, product_id)`. The Cells group includes four products. The historical `cell_suppliers` view covers three. Category leads are for review only.

This contract applies to the web view, ChatGPT and Claude. The shared server owns identity resolution, eligibility, ranking, batch approval and sending. The dictionary is an offline reference. Importing it creates **zero approved recipients**.

## What the buyer can request

| Request | Include when the seller can deliver |
|---|---|
| Existing cell line | A verified listing for the exact eligible identity and requested format |
| Primary cells | A verified primary cell offering covering the requested characteristics and format |
| Custom research model | A verified external service with a defined cell deliverable, documentation and rights |

Keep the six scientific templates. The three choices above describe sourcing needs. Buyers can use a research model in a company. Record buyer type, intended use and license rights separately. Keep academic banks and university facilities if external buyers of this type can obtain the requested cells. Exclude research groups with no external supply and consulting without a cell deliverable. Defer manufacturing cell line development. Ordering additional vials remains an ordinary quantity request.

## How to build the shortlist

1. Validate the request and its scope under [the cell contract](CELL_LINES.md). Use the confirmed delivery country and applicable postal code from the request. Preserve leading zeros. Ask for the minimum missing destination detail. Never use IP location, language or billing address as a substitute.
2. Resolve products and services first. Map Cellosaurus provider IDs through `vd_provider`. Use the source vendor, actual seller and legal recipient as separate identifiers. Respect buyer lists and eligibility restrictions. A listed partner cannot inherit every product of its supplier.
3. Check direct and authorized regional routes. Enforce mandatory channels. Prefer direct supply when both routes qualify. Keep an optional partner when direct delivery fails or the buyer elects a better verified local offer. Keep the original source visible. One original source per item gets one default route. Count the same seller once across items and combine its approved lines. Preserve each alternative for comparison.
4. Require a current positive delivery decision for that seller, item or service, format, country, applicable postal area, timing and buyer. Conflicts, exclusions, stale, incomplete and unknown coverage produce no match. A seller can confirm coverage through a current first-party rule covering the entire scope or a recorded supplier confirmation. A freight rate, company address, worldwide claim, directory listing or adjacent product alone is insufficient. Maintain an internal queue for missing evidence across **all** vendors. No outreach to resolve uncertainty without separate authorization.
5. Apply the source priority below only after all hard checks. Within equivalent eligible offers, place joint SelectScience and Scientist.com matches first, then SelectScience plus another independent registry, then other corroborated sources, then single-source or remaining verified sellers. Use original supplier priority for partner routes. A sponsor listing has no independent paid boost. Record why each result qualifies. Apply the same rules to manually added vendors.
6. Default to the first **100 distinct eligible recipients** if the list exceeds 100. Treat 100 as a configurable preview size, independent of plan limits. Show the total, selected count, overflow and exclusions. Allow the buyer to inspect and change the selection. Never fill unused places with unverified candidates. For multi-item requests collect all qualifying alternatives before consolidating sellers and applying the batch limit.
7. Show one final preview with seller, original supplier, scope, destinations disclosed, identity mode, message, channel and attachments. One approval covers exactly that batch. Recheck all facts before dispatch. Stop affected recipients if a decision expires or a route changes. Replacements, new recipients or changed disclosures require approval. Never auto-send, silently substitute, or recontact an already submitted recipient. Rank replies by qualifying total delivered cost, including freight, fees and applicable duties. Missing charges remain unknown.

## Discovery and refresh

Keep every [SelectScience company profile](https://www.selectscience.net/sitemaps/company/sitemap/1.xml) regardless of its presence in any other source. Record product URLs separately. Never use an inner join to another platform as a discovery gate. A single-source seller can qualify on its own commercial evidence and remain selectable even when it falls outside the default preview. The 100-recipient preference applies only after eligibility and deduplication. Cross-check [Scientist.com](https://www.scientist.com/sitemap.xml) and appropriate independent registries such as [Cellosaurus](https://www.cellosaurus.org/) and [CorEuStem](https://database.coreustem.eu/). The Scientist.com public sponsor index has incomplete coverage. Treat presence as a discovery signal and absence as unknown. Keep one vote per platform, even with multiple pages, locales, aliases or products. Never count a supplier's own website, a mirrored listing or an article as a second independent directory. Directory overlap cannot certify quality or authorization.

Resolve exact source IDs first. Compare normalized names and website domains to propose aliases. Require evidence before merging. Distinguish a trading name, corporate parent, subsidiary, local office and authorized distributor. Preserve original names, source URLs and dates. Use `review_group` to avoid counting possibly related entities twice pending legal review. For example, Cell Systems and CellSystems GmbH have colliding lookup keys. An ambiguous key requires review.

Collect official ordering pages, terms, distributor directories and dispatch information for every record, starting with corroborated names. Check active site and product restrictions before promoting any record. Record conflicts and expired evidence. Refresh on policy or product changes and before expiry. Respect source access and reuse terms. Keep the prior snapshot for approved revisions.

## Snapshot of 22 December 2026

See the [31 batch checkpoints](WEB_SCREEN.md) for the name searches and review outcomes. Resolve original IDs through `vendor_member` before using the current product list.

Use the [coverage reconciliation](VENDOR_PRODUCTS.md) for canonical counts. The table below counts source records and the original profile cross-check separately.

| Evidence | Count |
|---|---:|
| Directory records, including provisional leads | 5,584 |
| Canonical IDs after 48 aliases | 5,536 |
| Vendors with a listed individual product | 1,021 |
| Additional vendors with product leads only | 147 |
| Without product-specific evidence | 4,368 |
| New catalogue identities, including provisional records | 395 |
| Original directory records retained | 500 |
| Newly indexed SelectScience profiles | 3,792 |
| Cellosaurus labels mapped to directory records | 225 to 224 source IDs, 220 canonical IDs |
| Earlier leads plus initial discovery leads | 56 + 7 |
| Additional channel records and additional facilities | 167 + 46 |
| Partner, affiliate, office and related route listings | 340 across 15 sources |
| Explicit countries or territories on those listings | 69 |
| SelectScience company URLs | 3,853 |
| Scientist.com profiles and canonical identities | 275 and 272 |
| Canonical identities on both platforms | 77 |
| SelectScience profiles without a sponsor link in the original import | 3,781 |
| Companies linked from the cell category | 48 |
| Cell category with and without a Scientist.com match | 10 and 38 |
| Published contact locations | 176 organizations |
| Order or delivery policy observations | 103 across 82 organizations |
| Without a separate policy observation | 5,415 |
| Named dispatch points | 7 organizations |

FCDI and Fujifilm CDI share a directory identity with both original keys retained. The 49 facility and 340 channel records include overlaps with the existing directory. An organization can play multiple roles. Several entries are review leads only. The snapshot does not contain approved email addresses, authorized form integrations, live prices or item-level delivery approvals.

Examples include [ATCC's mandatory distribution policy](https://www.atcc.org/support/order-support/how-to-order), [LGC's territory](https://www.atcc.org/about-us/who-we-are/our-partnerships/atcc-and-lgc-partnership), [ZenBio's optional partners](https://www.zen-bio.com/ordering/index.php), [PromoCell's format limits](https://promocell.com/us_en/frequently-asked-questions/) and [STEMCELL's fresh and frozen coverage](https://www.stemcell.com/primary-cells-faq.html). The [UN M49 geographic classification](https://unstats.un.org/unsd/methodology/m49/overview/) provides a conservative block for ATCC direct requests in Europe and Africa. Confirm contractual boundaries independently. Geography cannot authorize the partner.

## SelectScience discovery

The [directory supplement](../cell_lines/selectscience_v1/) retains all 3,853 profiles from the public company sitemap at snapshot time. The 61 already linked to the initial directory keep their original vendor IDs. Other records use provisional IDs prefixed with `ss-`. This count measures profiles, including historical brands and possible aliases. The 3,767 labels inferred from URL slugs require name verification. Keep the profile link and label provenance on review screens.

The [cell category](https://www.selectscience.net/products?techniques=cell-lines-stem-cells-and-primary-cells) had 54 result pages and 1,338 cards. Two cards had no company link. The rest pointed to 48 distinct profiles, of which 25 were missing from the first import. Category inclusion is a lead only. Listings include related equipment, media and services. A missing category link does not rule out a relevant supplier. Compare each request to capability evidence across all sources.

The original sponsor cross-check used 275 public Scientist.com sponsor URLs. We found 47 exact slug matches and 25 name variants. Both signal potential overlap. Confirm identity before relying on them for outreach. An absent sponsor link says nothing about whether an organization is active elsewhere or on the private marketplace. Among the 38 cell-category profiles without that link, 12 have additional registry support.

The two [product](https://www.selectscience.net/sitemaps/product/sitemap/1.xml) [sitemaps](https://www.selectscience.net/sitemaps/product/sitemap/2.xml) and [antibody sitemap](https://www.selectscience.net/sitemaps/antibody/sitemap/1.xml) yielded 34,218 distinct product URLs and 6,336 distinct antibody URLs. Keep their latest source modification date and occurrence count. These links cover all categories. They provide no automatic SKU, supplier, stock or shipping assertion. Link items to suppliers only with independently verified evidence.

The original `sponsor_url` and `match_basis` fields preserve the first import. Use `scientist_profile` and `vendor_member` to resolve additional matches. Use `vd_ss_discovery` without any overlap filter. This example starts a review of the cell category. For general discovery omit the category condition.

```sql
SELECT display_name, company_url, sponsor_url, match_basis, tier
FROM vd_ss_discovery
WHERE cell_category = 1
ORDER BY tier, vendor_id;
```

The [supplement importer](../cell_lines/selectscience.py) consumes XZ-compressed JSON Lines using Python's standard library. Company fields are slug, source modification date, optional sponsor slug, optional label from a public category card and observed page numbers. Item fields are URL kind, slug, latest modification date and occurrence count. Validate the digest, URL counts and category totals on refresh. Preserve profile IDs, resolve redirects explicitly and review possible duplicates before granting eligibility.

## Installation and data model

Use Python 3.11+ and SQLite. Build on a fresh copy of the matching [catalog](CATALOG.md) or supply a fresh standalone database path. The installer applies the shared product and coverage migrations after loading the base tables. It checks the bundled digest, key counts, foreign keys, integrity and the full provider ID set if present. It rolls back on error. The same command upgrades a copy of the original 500-record snapshot in a transaction. The original base release stays pinned and the supplemental snapshot is recorded in `vd_ss_release`. Repeating the same release is safe. Use a fresh copy of the base catalog for a new vendor release.

```sh
mkdir -p build
python -m cell_lines.vendors build/reference.sqlite
python -m unittest discover -s tests -v
```

[Schema and versioned data](../cell_lines/vendors_v1/) use named table sections, ordered columns and row arrays. Import in the order in [vendors.py](../cell_lines/vendors.py). IDs are opaque and stable for this release. Pin the version with each evidence reference. Carry forward vendor IDs and map retired IDs explicitly on refresh. Keep tenant data outside this dictionary.

| Tables or views | Meaning |
|---|---|
| `vd_ss_company`, `vd_ss_cell_page`, `vd_ss_discovery` | All company profiles, page observations and the complete prioritized discovery view. |
| `vd_ss_item`, `vd_ss_urls` | Deduplicated URL index, separate from verified products. |
| `vd_vendor`, `vd_alias`, `vd_domain`, `vd_provider` | Directory key, searchable names, observed hosts and 281 legacy mappings. A host may be shared or historical. |
| `vd_evidence`, `vd_profile`, `vd_priority` | Source, URL and review date, platform memberships and deterministic tier. Dates identify the review snapshot. Indexed evidence can be stale. |
| `vd_capability`, `vd_facility`, `vd_identity_review` | Separate capability observations, access and unresolved relationships. Missing facts remain unknown. |
| `vd_site`, `vd_policy`, `vd_policy_country` | Distinct contact, dispatch and network sites. Original policy scope plus explicitly named countries. |
| `vd_route`, `vd_route_country`, `vd_route_guard` | Supplier to seller relationships, named territories and regional restrictions. Regional and worldwide statements stay in their source wording. |
| `vd_country`, `vd_freight`, `vd_shipping_review` | ISO-based codes plus XK as a source extension, DSMZ freight indicators and queue covering all records. A missing positive rate proves neither free freight nor refusal. |

Example queries for the review team follow.

```sql
SELECT id, display_name, tier, policy_found, next_step
FROM vd_shipping_review ORDER BY tier, policy_found, id;

SELECT c.accession, c.provider_id, m.vendor_id, c.catalog_number, c.url
FROM catalog_candidate c JOIN vd_provider m USING (provider_id)
WHERE c.accession = ?;
```

## Boundary with the app database

Persist reviewed shipping facts separately by source, seller, channel, product or service scope, format, destination country, postal coverage, buyer eligibility and effective dates. Keep the decision, evidence URL or internal confirmation ID, restrictions, reviewer, checked date and expiry. Model broad coverage and exceptions separately. A verified exception takes precedence over a broader claim. Stop on unresolved conflicts. Keep dispatch sites distinct from registered offices.

The reference `shortlist` function consumes trusted server decisions for one item. The server must resolve every applicable policy, including region-only text and mandatory partners, before issuing a decision. Never accept review flags, source priority or recipient identity from the client or an LLM. Use a server-generated scope ID binding organization, revision, item, format, quantity, destination including postal area, use and deadline. Any change invalidates that scope. Provide one current effective review per route, with actual legal recipient, evidence and inclusive dates. Set `verified` only after all product, rights, buyer, contact, policy and routing checks pass. Set `shipping` to `confirmed` only with affirmative evidence. Unresolved mandatory routing uses `None`, an explicitly cleared mandate uses the empty string, and a required seller uses its directory ID on every review for that source. An intermediary also requires its exact route ID. Recompute the full batch on the server. The helper has no authority to send or approve.

Credit [Cellosaurus](https://www.cellosaurus.org/), SIB Swiss Institute of Bioinformatics, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The release 57 source labels have been normalized and linked to new evidence. Preserve this attribution when exporting. Other sites retain their own terms.

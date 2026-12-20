# Vendor web screening, 20 December 2026

Release `2026-12-20.7` covers 30 batches of 150 and a final batch of 81. Each batch was saved separately before consolidation. The [first 15 batches](../vendor_data/web_screen_1.jsonl) and [remaining 16 batches](../vendor_data/web_screen_2.jsonl) preserve one row per input ID. Fields in order are member ID, batch, priority, query count, distinct result URLs for that member and outcome. The [evidence file](../vendor_data/web_evidence.json) retains accepted sources and alias decisions. The repository excludes raw search snippets.

## Method and limitations

The input was the .6 discovery queue with unknown outcome and no searched domain. Search order used registry membership and reference frequency, then name and category keywords for molecular biology, other biological products, consumables and remaining records. Priority describes the search queue. It does not assign a product.

We submitted 7,063 search queries through the batch process. We combined quoted names with product terms and retried empty results with simpler wording, individual searches and selected spelling variants. We also queried 502 candidate domains. The process retained 23,355 distinct URLs before relevance filtering. Counts exclude separate identity and source checks. A returned URL may be unrelated to the organization. These searches used indexed titles and excerpts with selective review. They do not establish exhaustive catalogue coverage, stock or shipping eligibility.

Product terms across the 46-product menu and vendor names or domains highlighted candidate sources for review. We excluded incidental mentions, equipment compatibility and ambiguous identity matches. Supplier catalogues and distributor offers support listed status. Indirect evidence stays in the lead queue. Unknown means the screen did not establish a product match. It does not exclude future qualification.

## Reconciliation

Of 4,581 input IDs, 241 contributed a listing, 29 contributed only leads and 4,311 supplied no new product evidence. One name, Friendbio, returned no attributable result even after retries. Query outcomes refer to the original ID. Current counts use canonical IDs, including earlier evidence. Four mappings consolidate FineTest with Fine Biotech, Phoenix Pharmaceuticals with Phoenix Peptide, KPL with SeraCare Life Sciences and BioNova científica with bioNova. All 2,176 previous product associations remain unchanged.

| Batch | Searched | Queries | Listing | Lead only | Unknown |
|---:|---:|---:|---:|---:|---:|
| 1 | 150 | 227 | 39 | 6 | 105 |
| 2 | 150 | 245 | 33 | 5 | 112 |
| 3 | 150 | 236 | 28 | 6 | 116 |
| 4 | 150 | 228 | 22 | 4 | 124 |
| 5 | 150 | 261 | 9 | 1 | 140 |
| 6 | 150 | 248 | 7 | 2 | 141 |
| 7 | 150 | 256 | 21 | 2 | 127 |
| 8 | 150 | 266 | 4 | 0 | 146 |
| 9 | 150 | 236 | 2 | 0 | 148 |
| 10 | 150 | 261 | 3 | 0 | 147 |
| 11 | 150 | 279 | 4 | 1 | 145 |
| 12 | 150 | 264 | 8 | 0 | 142 |
| 13 | 150 | 267 | 16 | 0 | 134 |
| 14 | 150 | 270 | 10 | 1 | 139 |
| 15 | 150 | 190 | 6 | 0 | 144 |
| 16 | 150 | 213 | 3 | 0 | 147 |
| 17 | 150 | 214 | 2 | 0 | 148 |
| 18 | 150 | 218 | 4 | 1 | 145 |
| 19 | 150 | 227 | 0 | 0 | 150 |
| 20 | 150 | 228 | 0 | 0 | 150 |
| 21 | 150 | 202 | 1 | 0 | 149 |
| 22 | 150 | 217 | 2 | 0 | 148 |
| 23 | 150 | 228 | 4 | 0 | 146 |
| 24 | 150 | 217 | 1 | 0 | 149 |
| 25 | 150 | 204 | 2 | 0 | 148 |
| 26 | 150 | 209 | 2 | 0 | 148 |
| 27 | 150 | 218 | 0 | 0 | 150 |
| 28 | 150 | 217 | 5 | 0 | 145 |
| 29 | 150 | 213 | 1 | 0 | 149 |
| 30 | 150 | 196 | 1 | 0 | 149 |
| 31 | 81 | 108 | 1 | 0 | 80 |
| **Total** | **4,581** | **7,063** | **241** | **29** | **4,311** |

See the [current breakdown by product](VENDOR_PRODUCTS.md#product-breakdown).

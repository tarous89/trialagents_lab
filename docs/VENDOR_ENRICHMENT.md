# Frozen vendor search profiles

Release 2026-12-20.16 covers the remaining 981 vendors with a documented offering after the [25-vendor pilot](ENRICHMENT_PILOT.md). The [20 checkpoints](../vendor_data/enrichment) contain 19 groups of 50 and one of 31. Selection used the .15 snapshot, ordered by descending number of listed products and then canonical ID. Zero prices, messages, customer accounts or recipient approvals were created.

## Primary cells update, 22 December 2026

[Batch 21](../vendor_data/enrichment/21.jsonl) adds 15 profiles with vendor domains and website routes, including ten public business inboxes. Three other suppliers already had profiles. We omitted donor-only addresses and left cross-domain contacts for review. The current directory includes 996 search profiles and 25 pilot profiles. Of these, 1,004 have search domains covering 2,489 listed product pairs. No vendor was contacted.

## Results for batches 01–20

| Search evidence | Vendors |
|---|---:|
| Catalogue domain reused without a collision in this cohort | 883 |
| Other brand domain candidate | 70 |
| Shared domain requiring entity review | 11 |
| Unresolved identity | 17 |
| Email or route URL | 934 |
| Both email and route URL | 662 |
| Email only | 92 |
| Route URL only | 180 |
| Neither | 47 |
| Potential corporate name with a legal suffix | 555 |
| Single country hint from contact or location text | 374 |
| Manufacturer or distributor hint | 69 or 44 respectively |
| Distribution or regional information URL | 263 |

Search identified 754 vendor email leads, with 752 distinct strings. Of the 423 commercial or customer service inboxes, 322 start with sales@, order@, orders@ or quotes@. Another 321 are general inboxes. Ten addresses displayed on vendor sites use different domains and need review. The 842 preferred route URLs include 91 quote pages, 64 sales or ordering pages, 655 general contact pages and 32 distributor routes. These counts overlap the email results. A total of 468 vendors have a commercial inbox or quote page, including 426 on non-shared catalogue domains. Start review with those 426.

There are [162 new documented pairs](../vendor_data/directory_09.json) for 128 existing vendors. A product category counts once per vendor and product ID, even when several SKUs appear. Search returned evidence in eight categories. The enzyme count did not change. See [all product counts](VENDOR_PRODUCTS.md).

| Category | Added pairs |
|---|---:|
| Cells | 13 |
| Antibodies | 13 |
| DNA | 24 |
| RNA | 2 |
| Proteins | 9 |
| Peptides | 2 |
| Enzymes | 0 |
| Assay kits | 15 |
| Consumables | 84 |

## Evidence and limits

The searches used public vendor names and product types, then targeted likely domains for contact details, portfolio pages, quotation routes and company information. Some queries yielded no hits. The extraction used indexed titles and snippets. Email selection favored commercial role accounts and excluded named mailboxes. Domain differences and shared addresses require separate checks. Identity source links on unresolved rows are review leads only. Some regional pages describe a local affiliate. Corporate names, roles and locations are unverified hints. A location does not establish headquarters, a shipping country or a legal seller. No forms, email delivery or access permissions were tested.

New listings require an explicit vendor catalogue or product title matching the taxonomy. The published basis records a vendor page identified through its indexed title. Search indexing can lag. Reject accessory, service and near-match titles. Existing pairs, including prior leads, were left intact. This is a targeted pass, not an exhaustive catalogue. No listing verifies current availability.

## Application use

The [installer and CSV export](../vendor_enrichment.py) define the field order for each JSON line in FIELDS. Batch and date come from the file number and release. Source URLs accompany candidate fields. Import through the shared vendor installer. Do not copy search contacts to dispatch tables.

1. Select a listed product ID and query vendor_search. The view covers 2,471 listed pairs on 989 IDs including the pilot. Exclude unresolved rows. Prioritize catalogue domains and review other brands and shared domains before attributing results. Some product evidence comes from external directories. The search domain is a place to check.
2. Use vendor_lookup.lookup with a trusted search provider and only public catalogue terms. Keep request context private. Confirm the exact seller, product, variant and pack. A provider for automated page verification remains an application dependency.
3. Check identity, rights, delivery, regional distribution and route scope before offering a quote preview. A service-specific quote link may exclude other products. Reconcile aliases, shared mailboxes and duplicate sellers. Recheck the approved batch before dispatch under the [vendor rules](VENDORS.md).

The pilot records stay in vendor_retrieval_profile. Use vendor_enrichment for subsequent search evidence. No scheduled refresh runs. Reproduce the CSV from the matching database.

```sh
python vendor_enrichment.py TrialAgentsLab-Vendors.sqlite TrialAgentsLab-Vendor-Enrichment.csv
python -m unittest discover -s tests -v
```

## Batch ledger

| Batch | Vendors | Domain | Email | Route URL | Either contact | Added pairs |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 50 | 50 | 37 | 43 | 48 | 10 |
| 2 | 50 | 50 | 41 | 44 | 50 | 5 |
| 3 | 50 | 50 | 39 | 47 | 50 | 3 |
| 4 | 50 | 50 | 40 | 45 | 49 | 15 |
| 5 | 50 | 50 | 43 | 46 | 50 | 15 |
| 6 | 50 | 50 | 38 | 39 | 47 | 5 |
| 7 | 50 | 50 | 38 | 44 | 50 | 3 |
| 8 | 50 | 50 | 41 | 47 | 50 | 12 |
| 9 | 50 | 50 | 41 | 45 | 50 | 15 |
| 10 | 50 | 50 | 43 | 39 | 49 | 6 |
| 11 | 50 | 50 | 40 | 44 | 49 | 3 |
| 12 | 50 | 50 | 38 | 38 | 45 | 6 |
| 13 | 50 | 49 | 30 | 40 | 46 | 2 |
| 14 | 50 | 50 | 46 | 44 | 50 | 3 |
| 15 | 50 | 45 | 32 | 39 | 41 | 7 |
| 16 | 50 | 45 | 33 | 42 | 42 | 10 |
| 17 | 50 | 46 | 38 | 43 | 46 | 3 |
| 18 | 50 | 48 | 37 | 44 | 47 | 19 |
| 19 | 50 | 50 | 33 | 43 | 47 | 12 |
| 20 | 31 | 31 | 26 | 26 | 28 | 8 |

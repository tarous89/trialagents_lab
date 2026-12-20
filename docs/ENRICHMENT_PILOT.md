# On-demand catalogue pilot

Release 2026-12-20.15, checked 20 December 2026. A purposive sample of 25 existing vendors with listings covered all nine groups. Each received one public catalogue query in the test. No vendors were contacted.

| Category | Checked | Live offering | Pack price | Clear currency |
|---|---:|---:|---:|---:|
| Cells | 3 | 3 | 3 | 0 |
| Antibodies | 3 | 2 | 1 | 1 |
| DNA | 3 | 3 | 3 | 3 |
| RNA | 3 | 3 | 3 | 3 |
| Proteins | 2 | 1 | 1 | 1 |
| Peptides | 2 | 1 | 1 | 1 |
| Enzymes | 2 | 1 | 0 | 0 |
| Assay kits | 3 | 2 | 1 | 0 |
| Consumables | 4 | 4 | 2 | 1 |
| Total | 25 | 20 | 15 | 10 |

## What was measured

Domain searches located candidates. Direct browser checks yielded 20 live matches in 22 attempts. Two sites denied access. Of the three remaining cases, one had only a technical sheet and two returned a different variant or target. A live match means a page offered the requested item at the specificity of the query. A broad request can match a family with several grades. Stock, buyer eligibility and destination remain unchecked.

A reviewer normalized titles, checked variants and selected one clearly attributable pack where possible. Prices include nine EUR, one PLN and five ambiguous dollar symbols. Storefronts varied by region. Exclude cached amounts, related products, unassigned multi-size prices and stock counts. Do not rank offers across currencies, regions or pack sizes. A missing amount leaves pricing unknown.

Median initial search time was 425 ms across 25 queries. Rendering, redirects, retries and review were separate. Some page checks took several seconds or timed out. No end-to-end speed or autonomous extraction accuracy was established.

## Data boundary

The [frozen profiles](../vendor_data/retrieval_profiles.json) seed vendor_retrieval_profile for one listed product per vendor. There are 23 catalogue examples, nine quote-specific channel labels, 15 other contact leads and one unverified route. Use contact_url as the source where route_source is empty. A contact lead grants no permission to submit a form or disclose user data. Check local distribution and any required identity fields separately.

[Five additional listings](../vendor_data/directory_08.json) cover Proteintech and AnaSpec recombinant proteins, Bento Bio DNA ladders, GenFollower cultureware and Sigma-Aldrich protease. The last uses indexed public evidence only. These additions did not create any supplier identities. Snapshot amounts and raw observations stay outside Git and the database.

## Runtime integration

1. Resolve the product ID and query listed vendors locally. Restrict on-demand checks to the shortlist. Missing profiles require review. Keep private comments, buyer details and addresses out of searches.
2. Call vendor_lookup.lookup with public catalogue terms and a trusted provider. Pass exact sku and pack constraints separately when known. The provider receives a domain query and must bound concurrency and time, enforce destination restrictions before each request and redirect, and respect site access controls. Return partial results on timeout.
3. The provider must isolate a single current item, check the requested variant, and supply state, url, title, sku, pack and variant_checked. Supply offer only for a verified row with its own title, sku, pack and display. The helper validates the returned host, query terms, constraints and price binding. Token overlap alone cannot verify a variant.
4. Present source, check time, pack and original price in request context. Check buyer country, seller, rights and delivery in the existing workflow. Leave uncertain prices blank and offer buyer-approved quote review. No scheduled refresh or writeback.

The app still needs a live search and page extraction provider. The replay uses human-reviewed observations and checks decision consistency only. Run locally with the matching private exports.

```sh
python replay_vendor_pilot.py TrialAgentsLab-Vendors.sqlite TrialAgentsLab-Enrichment-Pilot.csv
python -m unittest discover -s tests -v
```

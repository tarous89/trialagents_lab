# Shared supplier directory

The web app, ChatGPT and Claude share one directory across every product type. The original catalogue, source names, sellers, country policies and recipient reviews keep their own keys. A catalogue change or a new product family adds evidence to an existing vendor whenever possible.

## What we found on 20 December 2026

| Scope | Represented in the original 500 records | On SelectScience | In both | Distinct suppliers |
|---|---:|---:|---:|---:|
| Existing lines or primary cells | 109 | 42 | 40 | **111** |
| Custom research lines only | 28 | 10 | 10 | **28** |
| Any of these three offers | 137 | 52 | 50 | **139** |

These are counts of public offerings. They include supply banks, external research services and distributors that offer the relevant material. A listing can be subject to access restrictions, limited to a particular territory or out of date. The counts measure documented coverage at this snapshot. The wider directory still has unassessed companies.

- 73 suppliers list existing lines, 62 list primary cells and 24 list both. 58 list custom research lines, including 30 already counted for existing lines or primary cells.
- 54 of the 111 also list another planned product type. Including custom services, 60 of 139 have another type. Differentiated models are tracked separately and excluded from this additional-type metric.
- The initial 500 include many unqualified leads. Membership means that a source ID existed, even if its product evidence was found later. The two additional supplier identities are RayBiotech and Charles River Laboratories. The old Charles River Cell Solutions entry now represents [Rose BioSolutions](https://www.criver.com/insights/gi-partners-acquires-cdmo-and-cell-solutions). [Charles River's retained portfolio](https://www.criver.com/products-services/discovery-services/screening-and-profiling-assays/screening-libraries/cell-line-libraries) has a separate ID. Recheck all contacts and routes after a business transfer.
- Across all types the release contains 447 listed vendor and product type pairs across 245 suppliers. 87 have multiple listed product types. Other families have partial coverage. Treat gaps as unknown.

## How we screened SelectScience

Keep all 3,853 company profiles in discovery. Review the 48 companies linked from the cell category individually. 25 profiles mapped to 24 suppliers with an in-scope offer, including four custom-only suppliers. 23 profiles remain on hold. Preserve the reason for each decision in `selectscience_cell_review`. A historical profile can point to a successor. For example, Cisbio and Revvity count once.

Search outside the category using other company matches, source names, product listings and supplier websites. This identified 28 additional SelectScience suppliers, including 22 listing existing lines or primary cells. Record missing evidence as unknown. Do not equate media, instruments, cell-based kits, differentiated cell models, microbial products or manufacturing-only development with a qualifying cell offer. Use the same evidence standard for single-source profiles. Scientist.com overlap affects priority after eligibility checks.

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

`published` means a public product, catalogue, order form, service page or product document. `directory` means a product-specific directory listing. `indexed` and `registry` are leads only. The [Antibody Registry](https://www.antibodyregistry.org/download) adds 167 label matches from the 20 December CC0 export. Match unambiguous normalized aliases and reviewed brand names. Preserve the registry label and row count. The 125 antibody pairs without a public offer stay in review. This index stores no duplicate antibody catalogue. Look up individual records through the [antibody workflow](ANTIBODIES.md).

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

# TrialAgents Lab

TrialAgents Lab is a plugin for ChatGPT and Claude that gets competing supplier quotes for biotech teams and research labs. The buyer describes a need, reviews one proposed request for quotation (RFQ) across a list of suppliers, and approves the batch once. TrialAgents submits the requests by email or supported web forms, collects every response and shows which qualifying offer has the lowest delivered price.

A successful request ends with the original supplier quotes and enough information for the buyer to order on the supplier's site or submit a requisition internally. The buyer makes the purchase.

## Divide the work between the assistant and the service

| Component | Responsibility |
|---|---|
| ChatGPT or Claude | Ask focused questions, fill the relevant template, review catalog evidence, draft messages and explain comparisons in the conversation. |
| Shared MCP service | Provide templates, authorized catalog data, supplier records, request history, previews, approval controls and access to quotes. Use the same records and business rules for both plugins. |
| Background processing | Execute approved submissions, monitor replies, retain originals, extract commercial terms, update status and notify the buyer after the conversation ends. |
| Buyer | Confirm requirements and recipients in one review, resolve exceptions and decide whether to purchase. |

Keep the full workflow accessible from chat. Use a lightweight web view for reviewing long lists, handling exceptions and downloading documents. Avoid building a second chat interface or requiring a complete global catalog before launch.

## First release

### 1. Turn a request into a specification

- Support one or more items per request. Use the v3 builders for new items across the nine product categories. Keep saved versions pinned. The optional Comment field belongs to each item. Include only buyer-provided details missing from other fields. Screen comments before review and show them in the supplier preview. Enable each category for automated outreach only within its reviewed, low-risk scope.
- Record item identity or reference, quantity and units, required documentation, delivery region, deadline, acceptable alternatives and optional budget. Separate essential requirements from preferences. Never send budgets to vendors.
- Have the assistant fill the template from the conversation and ask only for missing details that affect matching or quoting. Save the template version and each revision of the request.
- Show a short specification for review. Flag conflicts and unknowns. A complete template establishes that the request is ready for review. Only supplier evidence can support a claim about availability or custom feasibility.

#### Product routing

Use [antibody intake](docs/ANTIBODIES.md) for primary and secondary antibodies. For DNA, RNA, proteins, peptides, enzymes, assay kits and consumables use the [40 product forms](docs/PRODUCT_FORMS.md). Resolve each item to its product ID. Ask only for missing active requirements, allow suppliers to quote standard sizes and keep commercial service estimates separate from firm offers. Protect anonymous requests from prior quote numbers. Run the [batch validator](product_forms/runtime.py) for mixed requests.

#### Cell lines

Use the [versioned base templates](cell_lines/v2/templates.json) and [implementation guide](docs/CELL_LINES.md) for product `cell`. Use the same expanded definition for the web view and both plugins. The design canvases illustrate the UI. Never seed the database from their example data.

- Select the appropriate subtype per item. A panel groups existing component items. Save the template ID and version with each item.
- ChatGPT and Claude extract buyer answers only. The backend supplies account data, app state and verified registry fields. Ask for the missing active fields and surface ambiguous identities. Never guess a registry match, a buyer constraint or a supplier offer.
- Distinguish the requested format from formats listed by each vendor. A registry entry provides identity evidence only. Primary cells and panels have no whole-item Cellosaurus lookup.
- Run the same conditional validation, eligibility checks and disclosure review for every interface. Keep anonymous mode in the Step 2 preview. A request still needs one explicit batch approval before any contact.

### 2. Review catalogs and build the shortlist

For cell lines follow [the provider index contract](docs/CATALOG.md). The local seed includes Cellosaurus provider references and supplemental web pages. Resolve the exact eligible identity before looking up candidates. Group links by provider. Keep all unverified candidates out of recipient selection, price comparisons and approvals. Only a verified listing can supply vendor-specific product facts.

Use the [shared supplier index](docs/VENDOR_PRODUCTS.md) across product families. Keep one supplier with many evidence-backed product types. Check product-specific evidence and route eligibility for each item before grouping requests.

Follow the [vendor dictionary and delivery rules](docs/VENDORS.md). Include authorized distributors behind the original supplier. Support existing lines, primary cells and custom research models delivered to the buyer. Exclude pure research and defer manufacturing-line projects. Keep externally accessible university services when they can deliver the requested cells.

- Allow routine commercial inquiries with unknown shipping coverage after admin approval. Honor explicit denials and mandatory local routes. Require vendor confirmation for the destination on both original and alternative quotes. Deduplicate suppliers and recipients.
- Keep every SelectScience company in discovery, including single-source leads. Use overlap with Scientist.com or another independent registry only to prioritize eligible suppliers. Never filter on overlap or truncate the directory at 100. Directory presence alone cannot establish eligibility. Default to the top 100 distinct eligible recipients for review, with the rest available to inspect. Apply one approval to the final selected list only.
- Maintain supplier coverage by category, delivery region, supported contact channels and authorized catalog sources. Respect buyer preferences and approved supplier lists.
- Let the assistant compare the request with accessible catalog entries. Show the source link, product reference, date checked, stated price and any unmet or unverified requirement.
- Classify each result as **catalog match**, **partial match**, **custom inquiry** or **insufficient evidence**. Missing catalog results alone do not prove customization is necessary. Distinguish a listed product from confirmed stock.
- Let the buyer add or remove suppliers. Explain why each supplier is included and which items it will receive.

### 3. Choose identity and approve once

Offer two ways to request prices.

| Mode | What the supplier sees |
|---|---|
| TrialAgents intermediary | TrialAgents identifies itself as acting for a buyer. Withhold buyer identity where permitted. Label indicative prices clearly and flag when a named quote is required. |
| On behalf of the buyer | TrialAgents identifies itself as the buyer's authorized representative and includes the approved organization and contact details for formal or account-specific pricing. |

Show **one batch preview** with the final specification, supplier list, channels, messages or form values, attachments and identity disclosures. Make differences between recipients visible. Check attachments and metadata for accidental disclosure.

One explicit **Approve and send** action covers the entire displayed batch. Bind approval to the reviewed version on the server. Never ask for a separate approval for every supplier in an unchanged batch. New recipients, changed terms or additional disclosures require approval of the changes. Allow cancellation of unsent requests.

### 4. Submit emails and forms

- Send each supplier a separate RFQ. Support email and at least one authorized web-form integration in the first release. Populate forms from the approved data and retain submission receipts.
- Request confirmation of the quoted items, exceptions, full price, delivery estimate, validity and an official quote where available.
- Track each submission independently. Distinguish queued, submitted, acknowledged, failed and uncertain delivery. Prevent duplicate sends on retries. If delivery is uncertain, reconcile before trying again.
- If a form requires login, verification, additional disclosures or acceptance of legal terms, pause that submission and show the buyer what is needed. Continue unaffected submissions.

### 5. Collect every response

Keep a persistent request history with supplier threads, timestamps, original emails, attachments and quote revisions. Track acknowledgments, offers, declines, clarification requests and pending suppliers separately. Route ambiguous replies to review.

Notify the buyer when an offer arrives or a decision is needed. Let them ask “Which suppliers have replied?” or “Show me the revised offers” in a later session. Show partial results immediately. Never discard an offer because it is expensive, incomplete or late.

### 6. Compare offers and hand off to procurement

- Show one row per offer with supplier, covered items, compliance with requirements, deviations, quantity, unit price, delivery charges, taxes, duties, discounts, currency, total, lead time, expiry and source document.
- Compare equivalent quantities and delivery terms. Show missing costs as unknown. Keep original currencies and disclose the rate and date if converting. Calculate totals in code and link extracted values to their source.
- Highlight the lowest confirmed delivered cost among comparable, current offers meeting all essential requirements. Identify the fastest qualifying offer separately. If no fair comparison is possible, explain what is missing.
- Label catalog prices, estimates and supplier-issued quotations separately. Keep superseded quotes accessible and exclude them from the current ranking.
- Provide the original documents, a downloadable comparison spreadsheet, a procurement summary and permitted supplier product links. Preserve quote identifiers and validity dates. A generated summary cannot replace a formal supplier quote.

## Trust and access

Restrict automated sourcing to eligible, low-risk purchases. Exclude hazardous, restricted or high-risk biological requests from automated matching and outreach. When eligibility is unclear, stop and refer the request for qualified review. Never use intermediary mode to bypass buyer identification, institutional controls or supplier screening.

Enforce organization-level access controls for requests, documents and negotiated prices. Keep an audit history of approvals, disclosures and submissions. Treat catalogs, supplier messages and files as untrusted data. They cannot authorize actions or change recipients. Use synthetic data and simulated suppliers in development and tests.

## Acceptance test

Use a fictional request for 100 lab notebooks. Two vendors accept email and one accepts a supported form.

1. The buyer reviews all three destinations and approves once. Each receives exactly one submission, including after a worker restart.
2. The buyer closes chat. A quotes €400 plus €60 shipping, B quotes €440 delivered and C asks a question. All prices cover the same quantity and tax basis.
3. On return, the buyer sees two offers, one pending question and B as the lowest confirmed total. A later revises its delivered price to €430. A now leads, and its original quote remains accessible.
4. Adding a fourth vendor leaves it unsent until the buyer approves the addition. The existing three requests are never resent.
5. The buyer downloads the comparison and original quotes. No order is placed.

## Later releases

Expand form coverage, add buyer-approved reminder schedules, integrate procurement systems and support private historical price comparisons. Leave automatic ordering, payments and supplier-sponsored rankings out of scope.

# TrialAgents Lab: implementation scope

This document turns the product spec in [`CLAUDE.md`](../CLAUDE.md) and the designs in [`design/`](../design/README.md) into a build plan. `CLAUDE.md` stays the source of truth for product rules. Where the designs and `CLAUDE.md` disagree, section 13 lists the gap and the proposed resolution.

## 1. Summary

TrialAgents Lab gets competing quotes for standard lab products. A buyer:

1. picks a product and completes its standard template (**Step 1, Product & specification**),
2. reviews the vendors that list a matching product, with listed prices where known, chooses who to ask, and approves sending once in a confirmation popup (**Step 2, Vendors & prices**),
3. tracks replies, answers vendor questions, follows up and compares offers (**Step 3, Quotes**).

TrialAgents sends each vendor its own email or web form. Vendors answer on a branded page without an account. Follow-ups reach vendors by a short email with a button back to that page. TrialAgents never places orders.

The same records and rules serve three front ends: the ChatGPT and Claude plugins (through one shared MCP service) and a lightweight web view for long lists, exceptions and documents.

## 2. Decisions already made

These were settled during design review and should not be reopened without the product owner.

| Area | Decision |
|---|---|
| Look | Match TrialAgents Outsource exactly: fonts, colours, spacing, panels, tags, settings layout. App name "TrialAgents • Lab" with a green dot. |
| Header | Reserved for "Open in ChatGPT" and "Open in Claude" (and later "Open app"). No page actions in the header. |
| Navigation | Three connected steps at the top replace tabs. Future steps are shown but locked. Each step is a black card; the current step has a green outline, a pulsing ring and an animated line. |
| Sidebar | Lists the buyer's quotes, with Settings and the account at the bottom. Hidden by default; it closes when a quote or Settings is picked. |
| New quote | Green "New quote" button on the page, next to the title. The title is renamed by clicking it. |
| Product choice | Product cards (icon and name on one row, short description, vendor count). After a pick they shrink to chips and the form appears. The product can be changed until the specification is finalized, then it is locked. |
| Specification | Vertical stack of questions grouped into sections with clear dividers: Product, Quantity & documents, Delivery, Budget. Each field is tagged Required, Preferred or Optional. A progress bar counts required answers. Budget is never sent. |
| Unpriced vendors | Show "Price on request" and the source ("Not listed · asked in the quote request"). Listed prices show where and when they were checked. |
| Approval | One approval in Step 2: "Request N quotes" opens a popup "Send to N vendors" with recipient chips, a "Send anonymously" switch and the read-only message. "Authorize and send to N vendors" sends and moves to Step 3. |
| Identity | A subtle "Send anonymously" switch with pre-written wording. The buyer cannot edit the message. |
| Step 3 | KPI cards, then a quotes table; clicking a row opens a side drawer with the offer, documents and the conversation, plus a reply box with suggested texts. |
| Vendor page | Branded, no account, no signup. Quote, quote with alternative, or decline. "Change answer" until the deadline. |
| Follow-up email | Friendly text, one button, a request overview with "Updated" tags. No messages, replies or prices in the email. It asks vendors to use the button, not to reply. |
| Plans | Free for every lab, with no limits on quotes or vendors. Enterprise ("Contact sales") adds team workspaces, integrations, approved suppliers and contract prices, budget approvals and spend analytics, and SSO, data residency and SLA. No startup tier for now. |
| Teams | Team collaboration is an Enterprise feature. The free Team tab shows an Enterprise panel and the user's own account. |
| Notifications | Toggle switches. |

## 3. Users and surfaces

| User | Surface | Purpose |
|---|---|---|
| Buyer | ChatGPT or Claude plugin | Describe the need; the assistant fills the template, shows the shortlist, opens the approval, answers "who has replied?", explains the comparison. |
| Buyer | Web view (`design/canvas/Main.dc.html`) | The three steps, long vendor lists, approval popup, quote drawer, documents, settings. |
| Vendor | Quote page (`design/canvas/Vendor.dc.html`) | Read the request and quote, quote an alternative, or decline. |
| Vendor | Email | Initial RFQ, reminders, follow-ups. |
| TrialAgents staff | Internal admin (minimal) | Vendor records, catalog sources, eligibility review, stuck submissions, Enterprise leads. |

## 4. Buyer web view

### 4.1 Shell

- Header: menu button (sidebar-panel icon; still to confirm against the other apps), logo mark, "TrialAgents • Lab", then "Open in ChatGPT" and "Open in Claude" on the right.
- Sidebar (hidden by default): heading "Quotes"; one row per request with title, code and stage, and a status dot (grey draft, amber sent with no offers, green offers received). Settings and the account sit at the bottom. An empty title shows "Untitled quote".
- Page header: editable title (input styled as a 24px heading; hover and focus border) and the green "New quote" button.
- Step cards: eyebrow ("Step 1 · now", "Step 2 · done"), title and a one-line status. Step 2 opens once the specification is finalized; Step 3 opens once requests have been sent. The connecting lines fill with progress.

### 4.2 Step 1: Product & specification

- Group enabled products by the nine categories in the [product master](VENDOR_PRODUCTS.md). Show the distinct listed vendor count by product. A product needs a supported intake template before it can be enabled.
- Picking a product creates the draft from its applicable template version, waits for destination and item verification before preselecting any vendor and names the request "‹Product› quote" unless the buyer has renamed it.
- Use the three sections from the expanded v3 definition. Product holds identity and product requirements. Quantity & options holds amounts, documentation, constraints, alternatives and one optional multiline Comment input. The buyer or assistant can fill the comment. Display it in the reviewed supplier preview and never require it to finish a step. Quote holds dates, internal destination and the preview identity choice. Keep any private budget outside the vendor projection and extraction schema.
- Each section number turns into a check when its required fields are answered. Empty required fields have an amber border. The footer lists what is still needed.
- "Finalize specification" saves a revision, locks the product and the form, and opens Step 2. A locked request shows "Locked after finalizing".

#### Product forms for the other seven categories

Use the [40 product templates and intake contract](PRODUCT_FORMS.md) for DNA, RNA, proteins, peptides, enzymes, assay kits and consumables. Keep each product on its own line. The category groups the menu. A reviewed exact catalogue reference can satisfy identity. For a mixed batch apply the product form validator across all lines. Require issuer-specific review for named quote renewals. The reference implementation prepares drafts only.

#### Antibody requests

Use the [antibody quote template and Registry workflow](ANTIBODIES.md) for exact-product and specification requests. The offline six-field index supplies unverified identity evidence only. Keep the buyer's pack and alternatives explicit. Check actual listing and destination eligibility separately before selection.

#### Cell-line requests

For `cell`, use [the six base templates](../cell_lines/v2/templates.json). Follow [Cell-line form and dictionary integration](CELL_LINES.md) for source precedence, selection, progress, storage, tests and fallback behavior. The fields in the canvas are examples. Use the versioned section order and a subtype control within Product. Track specification and preview requirements separately. Show optional details progressively. Recompute active fields and remove inapplicable answers from the effective revision after any controlling choice changes.

Resolve identity via the local Cellosaurus index for registered lines. Verify exact matches, surface collisions to the buyer and stop on conflicting or flagged records. Route unusual or unresolved requests to review. Handle primary cells via buyer-confirmed or catalog identity and resolve panels per component. A buyer can finish a specification without a vendor catalog. When no verified listing exists, show the missing evidence and disable sending.

### 4.3 Step 2: Vendors & prices

Apply [the vendor dictionary and delivery contract](VENDORS.md) to all three interfaces. Match only verified offers or services with current affirmative shipping coverage for this exact destination and format. Keep mandatory regional sellers linked to the source. Keep all SelectScience profiles in discovery. Use the [shared product index](VENDOR_PRODUCTS.md) for each requested item. Match listed product types on canonical vendor IDs, preserve the original seller and validate each item separately. Treat missing categories as unknown. After qualification, rank corroborated suppliers first and retain single-source matches. Every eligible seller stays selectable, including overflow. Deduplicate and preselect up to 100 eligible recipients by default. Show the remainder for buyer review. This is a preview preference, independent of plan limits. Recheck before approval and dispatch.

For cell lines, [Phase 1 of the provider index](CATALOG.md) supplies discovery evidence. After eligibility checks, resolve each item or panel component to its primary accession and call `cell_lines.catalog.evidence`. Show the grouped results under “Unverified sources” with source reference, release date and link type. Keep missing URLs blank. Exclude these records from vendor counts, selections, approval, pricing and sending. When coverage is absent, show “No indexed sources” without inferring that the item is unavailable. A verified listing requires a separate check of the actual product, vendor, region, rights and contact channel.

- Table: Ask (checkbox), Vendor (name, country), Matching product (name, catalog reference), Listed price (price or "Price on request", with its source and check date), Match (catalog match, partial match, custom inquiry), Channel (email or web form).
- The buyer unticks vendors to leave them out. Vendors that list nothing matching are never contacted.
- Main button: "Request N quotes" (N counts the ticked vendors; disabled at 0). It opens the confirmation popup:
  - title "Send to N vendors", recipient chips with channel,
  - "Send anonymously" switch, with a note on what vendors will see,
  - the standard message, which changes with the switch (not editable),
  - "No order is placed. You decide what to buy.", Cancel, "Authorize and send to N vendors".
- After sending, the vendor list is locked, the hint shows the send date and the button becomes "Track quotes". Adding a vendor later needs its own approval (section 13, gap G2).

### 4.4 Step 3: Quotes

- KPI cards: Offers received (n of total), Vendor questions to answer, Awaiting reply (with the reminder rule), Lowest delivered (amount and vendor).
- Quotes table: Vendor (name, channel), Latest update (kind icon, text, who and when), Total delivered (with "Lowest" tag and a price note such as "€612 + €45 delivery" or "Revised from €460"), Lead time, Valid until, Actions ("Answer question", "Send follow-up" or "Remind", plus "Open").
- Drawer per vendor: status, offer table (items, delivery, total delivered, lead time, valid until), document chip, the conversation (vendor questions amber, vendor replies green, our messages blue), and a reply box with suggested texts. The footer says whether the message goes out in the buyer's name or anonymously.
- Answering a question marks that vendor "Question answered"; a follow-up to a vendor that has not replied marks it "Follow-up sent". Both trigger the vendor follow-up email (section 6.3).
- A revised quote replaces the earlier one in the ranking; the earlier one stays in the conversation.

### 4.5 Settings

Same layout as Outsource: "Settings" title, a white tab bar with icons, white cards.

| Tab | Content |
|---|---|
| Personal | Name, email (read-only), role; "Save profile". |
| App | Sender name (organization name used in named requests); quote defaults: currency, default delivery region, reminder after N working days, "Send new quotes anonymously by default". |
| Team | Enterprise panel ("Team workspaces come with Enterprise", Contact sales) and the user's own account. |
| Logs | Activity log: date, who, event (approvals, sends, offers, questions). |
| Billing | One-line heading, Free (current plan, €0) and Enterprise (custom, Contact sales) cards with feature lists. Contact sales creates a lead and confirms "Sales will email you within one working day." |
| Notifications | Toggles: offer arrives, vendor asks a question, quote about to expire, weekly summary. |
| Support | Message form to support with confirmation; three FAQs. |

## 5. Vendor quote page

Opened from the link in each RFQ, reminder or follow-up email.

- **Access:** a signed, single-request link per vendor submission (no account). It can be forwarded to a colleague. It expires after the request closes; an expired link shows the request summary and a contact route. Rate-limit and log every opening.
- **Header:** logo, "TrialAgents • Lab", "Vendor response" pill, "Private link for ‹vendor›".
- **Request card:** "Request for quotation · ‹code›", title, who is asking ("‹Organization›" or "a research buyer" when anonymous), respond-by, delivery region and needed-by tags.
- **Specification:** read-only, numbered sections matching the buyer's template, budget excluded. When the request was updated, changed fields are marked.
- **Answer:** three option cards:
  - *Yes, as specified* and *Yes, with an alternative* (the alternative needs a description): price for the items, delivery (0 if included), lead time in working days, valid-until date, live "Total delivered", optional quote reference, optional PDF quotation, optional notes or questions for the buyer.
  - *No, decline*: reason chips (not in our range, can't meet the date, minimum order too high, other) and an optional note.
  - Contact details: name, email and company, prefilled from the invitation.
  - The send button lists missing fields. A quote is labelled "not an order".
- **After sending:** confirmation with a summary and "Change answer" until the respond-by date. A changed answer is stored as a new revision.
- **Side panel:** how questions and follow-ups work (by email, with a button back to this page) and which address emails go to. "About this request": from, sent via, reference, respond by, and "TrialAgents places no orders".
- **Not in scope for now:** vendor accounts, signup and in-page messaging.

## 6. Emails

All emails are sent by TrialAgents from one sending domain, with the buyer's organization in the display name for named requests ("TrialAgents for Atlas Bio Research") and plain "TrialAgents" for anonymous ones. Each email links to the vendor quote page. Sender address and reply handling are open (section 14).

### 6.1 To vendors

| Email | When | Content |
|---|---|---|
| Request for quotation | On approval, one per vendor | The standard wording (named or anonymous), the specification as text, the button to the quote page, respond-by date. Web-form vendors get a form submission and no email unless their form returns an address. |
| Reminder | N working days after sending (Settings › App, default 5) and before the deadline, only to vendors that have not answered | Short text, button, respond-by date. |
| Follow-up: request updated | When the buyer changes the specification after sending (and approves sending the change) | Friendly text, one button "Review and update your quote", overview card (item, quantity, formulation, delivery, respond by) with "Updated" tags. No messages, replies or prices. |
| Follow-up: question answered or buyer message | When the buyer answers a vendor question or sends a follow-up | Friendly text, one button "See their reply", overview card. The message itself is on the quote page only. |
| Request closed | When the request closes or the buyer picks a supplier (optional, buyer-controlled) | Thank-you text, no outcome details unless the buyer allows. |

Every vendor email says why they received it, offers "Stop emails about this request" and links to the privacy policy. Design reference: `design/canvas/Email.dc.html`.

### 6.2 Inbound mail

Vendors may still reply by email or send quotes from their own systems. Inbound mail to the request address is parsed, attached to the right vendor thread, and routed to review when ambiguous (`CLAUDE.md` §5). Attachments are stored as originals.

### 6.3 To buyers

Offer arrives, vendor question, quote about to expire (3 days before), weekly summary; each switchable in Settings › Notifications. Plugins can also answer "which suppliers have replied?" on demand.

## 7. Domain model

| Entity | Key fields |
|---|---|
| Organization | name, sender name, default currency and region, anonymous-by-default, reminder days, plan (free/enterprise), data region |
| User | name, email, role, organization, notification preferences |
| ProductCategory | id, name, icon, display order |
| Product | stable product ID, label, category ID, scope, aliases, eligible templates, enabled status and eligibility notes |
| Template / TemplateVersion | stable template ID, applicable product IDs, version, name and expanded definition with section order, fields, sources, conditions, constraints and disclosure flags. Unique by template ID and version. |
| Request | code (LAB-0000), title, organization, owner, status, anonymous flag, created, finalized, sent, closed |
| RequestRevision | request, revision number, field values, author, time, content hash (approval binds to this) |
| RequestItem | stable item ID, product ID, template ID and version, effective fields and provenance, quantity, optional panel component links |
| RegistryRelease / CellIdentity / CellAlias | version, source, digest, attribution, current accession, selected facts and many-to-many lookup keys. See the [reference implementation](../cell_lines/registry.py). |
| Vendor | Stable dictionary ID, reviewed legal recipient, approved contact channels, product links and status |
| Supplier route | Source, seller, intermediary role, applicable territory, product scope, evidence and current status |
| Delivery decision | Immutable tenant and item scope, seller route, format, destination, evidence, reviewer, decision, checked date and expiry |
| CatalogRelease / CatalogProvider | release, checksums, attribution, source label, display name and optional website. Separate from a verified vendor. |
| CatalogReference / CatalogWebPage | Cellosaurus accession, provider label, raw reference or specifier, structured catalog number if available, URL and link type. See [source mapping](CATALOG.md). |
| CatalogListing | vendor, product ID, product name, reference, listed price and currency, unit, source URL, checked at, match class |
| Match | request revision, vendor, listing, class (catalog match, partial match, custom inquiry, insufficient evidence), reasons, included flag |
| Approval | request revision hash, recipients and their channels, identity mode, message text, approved by and at |
| Submission | approval, vendor, channel, idempotency key, state (queued, submitted, acknowledged, failed, uncertain), receipt, attempts |
| VendorAccess | submission, token hash, expires, last opened |
| Message | thread (request + vendor), direction, author, body, attachments, kind (rfq, reminder, question, answer, follow-up, vendor reply), sent and received times |
| Quote | submission, revision, kind (catalog price, estimate, supplier quotation), items price, delivery, taxes, duties, discounts, currency, total delivered (computed), lead time, valid until, reference, document, alternative description, supersedes |
| Decline | submission, reason, note |
| AuditEvent | actor, action, target, before and after, time |
| EnterpriseLead / SupportTicket | organization, user, message, created |

## 8. States

**Request:** draft → finalized → sent → (offers arriving) → closed. Finalized and later states lock the product; a post-send change creates a new revision that needs approval before any vendor sees it.

**Submission:** queued → submitted → acknowledged; or failed; or uncertain (reconcile before any retry, `CLAUDE.md` §4). Paused when a form needs login, verification, extra disclosures or legal terms; the buyer sees what is needed and the other submissions continue.

**Vendor response (what the buyer sees):** request sent → vendor question received → question answered → offer received (revisions keep this state) → declined. "Follow-up sent" applies when the buyer writes to a vendor that has not answered.

## 9. Architecture

| Part | Scope |
|---|---|
| Shared MCP service | One service behind both plugins. Tools in section 10. Same records and rules as the web view. |
| Web API | Backs the web view and the vendor page. Organization-scoped authorization on every call. |
| Web view | The buyer screens in section 4, built to the tokens in `design/README.md`. Also embedded or opened from the plugins. |
| Vendor page | Public, token-based, separate route and stricter limits. |
| Workers | Sender (email and web forms, idempotent, receipts), inbound mail parser, reminder scheduler, quote extraction (values linked to their source), notification sender, catalog refresh. Must survive restarts without duplicate sends (acceptance test step 1). |
| Storage | Relational database for records, object storage for originals (emails, PDFs, receipts) with virus scanning on upload. |
| Email | Transactional provider with a verified sending domain, bounce and complaint handling, inbound routing per request. |

## 10. MCP tools (first release)

| Tool | Purpose |
|---|---|
| `list_categories` | Enabled products and applicable templates grouped by category. |
| `start_request` | Create a draft by product ID and applicable template ID. If only a category is known or the template is unresolved, return the available choices. Return the pinned version and missing active fields. |
| `update_request` | Accept buyer answers. Recompute deterministic fields, return provenance, registry candidates, conflicts, visible fields, progress and remaining requirements. |
| `finalize_request` | Revalidate items and references, check eligibility, save a pinned revision and lock the product. Block unresolved identity or scope conflicts. |
| `find_vendors` | Only shipping-confirmed, verified matches with class, evidence, price and source. Return eligible total, selected count and overflow. Return unverified cell-line candidates separately with selectable=false and coverage status. |
| `set_recipients` | Include or exclude verified, eligible vendors. Reject unverified source IDs, changed routes and unresolved shipping decisions server-side. |
| `preview_batch` | Validate Step 2 requirements per recipient and filter private fields before the one batch preview of recipients, channels, identity, message, attachments, disclosure checks. Opens the approval in the web view. |
| `approve_batch` | Approve the previewed revision hash; refused if anything changed since the preview. |
| `cancel_unsent` | Cancel queued submissions. |
| `get_status` | Per-vendor state, offers, questions, pending. |
| `get_thread` / `send_message` | Read a vendor thread; answer a question or follow up (triggers the vendor follow-up email). |
| `compare_quotes` | The comparison (section 11) with links to source documents. |
| `export_comparison` | Spreadsheet and procurement summary download links. |

Supplier messages, catalogs and files are untrusted data and can never change recipients or approve anything (`CLAUDE.md`, Trust and access).

## 11. Comparison rules

From `CLAUDE.md` §6, applied in code, never by the model:

- Compare equivalent quantities and delivery terms only. Unknown costs stay unknown and block "lowest".
- "Lowest" = lowest confirmed delivered cost among comparable, current (not expired, not superseded) offers that meet all essential requirements. "Fastest" is shown separately.
- Keep original currencies; if converting, show the rate and date.
- Label catalog prices, estimates and supplier quotations separately; only supplier quotations can be "Lowest".
- Alternatives are compared but flagged as deviations.

## 12. Plans and access

- **Free:** unlimited requests and vendors, standard templates, matching with listed prices, follow-ups, reminders and comparison, anonymous or named sending. One user per organization.
- **Enterprise (contact sales):** team workspaces with roles per lab or site and shared vendor lists; integrations (SAP Ariba, Coupa, Oracle and ERP purchase orders, punch-out catalogs); approved suppliers and contract prices checked against quotes; budget approvals per lab, grant or cost centre and spend analytics; SSO and SCIM, EU data residency, audit export, SLA and account manager.
- First release builds the Free product and the Enterprise lead capture. Enterprise features are later releases.

## 13. Gaps between the designs and CLAUDE.md

| # | Gap | Proposed resolution |
|---|---|---|
| G1 | `CLAUDE.md` asks for one or more items per request; the designs show one item. | Keep the single-item flow as default and add "Add another item" in Step 1 (one versioned template per item). Vendors quote per item; comparison shows covered items. |
| G2 | Adding a vendor after sending needs its own approval (acceptance test step 4); the design locks the list after sending. | Add "Add vendors" in Step 2 after sending; the popup lists only the new recipients and never resends to existing ones. |
| G3 | Match class "insufficient evidence" is not shown in the design. | Add it as a fourth tag (grey); excluded from outreach until verified. |
| G4 | Comparison spreadsheet, procurement summary and original quote downloads are not designed. | Add an "Export" action to the Step 3 quotes panel header and document links in the drawer. |
| G5 | Taxes, duties, discounts and currency are not in the vendor form or quotes table. | Vendor form: add optional tax and duties fields and a currency picker. Quotes table: show tax basis in the price note; flag non-comparable offers. |
| G6 | Form submissions that pause for login, verification or legal terms are not designed. | Show a "Needs you" state in the quotes table with the reason and an action; other vendors continue. |
| G7 | Server screening is specified and still unimplemented. | Apply the [decision and test contract](plugins/GATES.md#server-screening) before supplier access, external checks and release. Fail closed. Only show a queued review when it exists. |
| G8 | Quote expiry and superseded quotes in the table. | "Expired" tag and greyed row; superseded quotes stay in the drawer only. |
| G9 | Plugin side: the designs cover the web view only. | Plugin flows reuse the MCP tools; approval opens the same popup in the web view. |

## 14. Open questions

1. Menu icon: the design uses a sidebar-panel icon; confirm it matches the other TrialAgents apps.
2. Sending address and reply handling: placeholder `requests@trialagents.com`. Choose between a no-reply address (vendors use the button) and a routed reply address per request (section 6.2).
3. Default reminder: the design says 5 working days; Outsource uses 2 days before close. Pick one default.
4. Which web-form integration ships first (`CLAUDE.md` asks for at least one).
5. Cellosaurus discovery is implemented. Decide which vendor feeds to authorize for listing verification and how to refresh prices and check dates.
6. Respond-by default: how long requests stay open (Outsource defaults to 3 weeks).
7. Is "Request closed" email to vendors on by default?

## 15. Delivery plan

| Phase | Deliverables | Done when |
|---|---|---|
| 0. Foundations | Repo layout, CI, design tokens and components (header, sidebar, panel, tags, buttons, inputs, switch, step cards), auth, organizations, audit log | Shell and settings shell render from tokens; audit events stored |
| 1. Specification | Categories and templates (versions), Step 1 UI, revisions, MCP `start/update/finalize_request`, multi-item (G1), eligibility check (G7) | A buyer completes and finalizes each enabled category from chat and from the web view |
| 2. Vendors | Cellosaurus provider seed implemented. Add vendor verification, matching with classes and evidence (G3), Step 2 table | Matches show price or "Price on request" with source and date |
| 3. Approve and send | Batch preview, popup, approval bound to the revision hash, sender worker with idempotency, email RFQ, one web-form integration, receipts, pauses (G6), add-vendor approval (G2) | Acceptance test steps 1 and 4 pass, including a worker restart |
| 4. Vendor side | Vendor page with token links, quote/alternative/decline, change answer, PDF upload with scanning, reminder and follow-up emails | A vendor can quote, revise and decline without an account; follow-ups bring them back via the button |
| 5. Replies and comparison | Inbound parsing, threads, Step 3 KPIs, table and drawer, comparison rules in code, revisions and superseding, expiry (G8), exports (G4, G5) | Acceptance test steps 2, 3 and 5 pass |
| 6. Settings and plans | All settings tabs, notifications, support form, Enterprise lead capture | Contact sales and support create records and confirmations |
| 7. Launch hardening | Accessibility pass (keyboard, focus, contrast, reduced motion), rate limits, monitoring, sending-domain reputation, data retention | Launch checklist signed off |

## 16. Testing

- **Acceptance test:** the 100 lab notebooks scenario in `CLAUDE.md`, automated end to end with simulated vendors (two email, one web form), including a worker restart, a revised quote (€460 → €430 delivered) and adding a fourth vendor.
- **Unit tests:** run `python -m unittest discover -s tests -v` for the cell-line reference contract. Also test app-level template validation, match classification, approval hash binding, idempotent send, comparison rules (unknown costs, currency, expiry, superseded, alternatives).
- **UI tests:** each step's states (locked, current, done), the popup's anonymous switch and recipient count, the drawer's question and follow-up paths, the vendor page's three answers and validation, "Change answer", settings toggles.
- **Email tests:** rendering across major clients for the RFQ, reminder and both follow-up cases; links carry valid, expiring tokens.
- **Data:** use synthetic organizations, vendors and prices in workflow tests. Run real Cellosaurus release checks offline with no outbound requests.

## 17. Out of scope

Automatic ordering and payments, supplier-sponsored ranking, vendor accounts and in-page messaging, a startup or team tier, and a second chat interface inside the web view. Enterprise features beyond lead capture come after the first release.

# Lab plugin review kit

[Scope](README.md) · [ChatGPT](CHATGPT.md) · [Claude](CLAUDE.md) · [Evidence](PRECEDENTS.md)

Final v1 review specification · 22 December 2026 · candidate package version 0.1.0. See the [OpenAI manifest](../../plugins/chatgpt/plugin.json) and [Claude listing](../../plugins/claude/README.md). The public OAuth endpoints and complete account tools must be implemented and retested before submission. The private connector supports LAB-101 through `open_lab` with `screen: example`. The real buyer account tools below define the public releases.

**Hold submission** until the [release blockers](GATES.md) are cleared for that host. Use **Education & Research** in the OpenAI manifest. Keep exactly five positive and three negative cases.

## Listing

Use the [ChatGPT package copy](../../plugins/chatgpt/README.md) and [Claude package copy](../../plugins/claude/README.md) separately. Each starts with the complete nine-category product list before the feature walkthrough. The example below is the ChatGPT variant. Use the same three category starters for each host. Public server targets and signed-out pages are in [release identity](README.md#release-identity).

**TrialAgents Lab** · **Find lab vendors & get quotes** · skill `lab`

TrialAgents Lab helps researchers and purchasing teams find lab vendors and compare quotes in ChatGPT and on lab.trialagents.com. It covers 46 product types in nine categories.

- **Antibodies** — Primary antibodies, Secondary antibodies.
- **Proteins** — Recombinant proteins, Native proteins.
- **Enzymes** — DNA polymerases, RNA polymerases, Reverse transcriptases, Restriction enzymes, Other nucleases, Ligases, Proteases.
- **Assay kits** — ELISA kits, Other immunoassay kits, Cell-based assay kits, Reporter assay kits, Biochemical assay kits, Nucleic acid assay kits.
- **Cell lines** — Established cell lines, Primary cells, Custom cell lines, Differentiated cell models.
- **DNA** — Plasmids, DNA oligonucleotides, Gene synthesis, DNA fragments, Genomic DNA, cDNA clones, DNA ladders.
- **RNA** — mRNA, siRNA, RNA oligonucleotides, Extracted RNA, RNA ladders.
- **Peptides** — Catalogue peptides, Custom peptides.
- **Lab consumables** — Pipette tips, Disposable pipettes, Laboratory tubes, Sample vials, Microplates, PCR plates, Cell culture vessels and inserts, Filtration supplies, Caps, seals and septa, Laboratory flasks, Laboratory gloves.

Describe what you need in your own words. ChatGPT fills in the relevant form and asks for missing details. You can start without a catalogue number.

Open Vendors & prices to see saved listings. Choose Check prices & contacts to compare the requested listings with vendor catalogues and available public sources. Results are saved to your project. You can stop or resume checks. Compare product references, pack sizes, listed prices, dates and sources. Missing prices stay marked Unknown. A listing does not guarantee availability.

Choose vendors and review the request and recipients together. You can include your name and organisation or keep them hidden from vendors. TrialAgents knows your account, and vendors see the destination country and any details you include in the request.

You approve the batch before submission. TrialAgents staff review it before eligible vendors receive individual emails. Vendors can reply through a private form or by email. TrialAgents emails you when a vendor replies. Compare quotations, delivery costs, lead times and validity dates in the interactive workspace.

Every account includes LAB-101, a complete fictional antibody quote. Explore the product details, vendor prices and three replies without sending email. Lab does not place orders or take payments.

### Conversation starters

- Start a quote request for lab consumables — 12 boxes of laboratory gloves for delivery to Germany.
- Show me the product types available under Antibodies and Assay kits.
- Open the Antibodies example LAB-101 and compare delivered prices and lead times.

Use [About](https://lab.trialagents.com/about) as the website, [Connectors](https://lab.trialagents.com/connectors) as documentation, plus [Support](https://lab.trialagents.com/support), [Privacy](https://lab.trialagents.com/privacy) and [Terms](https://lab.trialagents.com/terms). Confirm each page works signed out. Verify publisher, data rights, recipients, retention, support and opt-out details before submission.

## One example for every account

The first signed-in Lab workspace, including after signup, includes **LAB-101** by default. Web, ChatGPT and Claude share one fictional fixture. Keep it separate from production requests, billing, personalized data, mail, supplier lookups and delivery. Opening it never consumes quota. Selections are local to the preview and reset on reopening. Do not insert fictional quotes into live history or seed a second example per host.

Use the [isolated reviewer account](GATES.md#reviewer-workflow). Only case 4 uses the seeded, submittable test request. LAB-101 remains permanently non-submittable. Each case starts independently. Never commit credentials. Tests use synthetic data and no live mail. For LAB-101, route every listed tool to the isolated fixture. Checks read the three fictional results, and selection edits affect only the temporary preview. Reject submission even when called directly. Confirm actual traces on both hosts before uploading.

## Five positive cases

| Prompt | ChatGPT tools | Claude tools | Expected result |
| --- | --- | --- | --- |
| “Open my LAB-101 example request and show me where each vendor stands.” | `open_lab`, `list_lab_vendors` | `open_lab`, `read_lab` | LAB-101 opens as a completed anti-β-actin primary antibody quote with product details, vendor prices and three replies. North and South have listed prices. West is quote-only. Nothing changes and no email is sent. |
| “Start a quote request for 12 boxes of disposable laboratory gloves for Germany without a catalogue number. Ask me for any missing details.” | `open_lab`, `identify_lab_product`, `get_lab_form`, `validate_lab_details`, `create_lab_draft` | `open_lab`, `prepare_lab_details`, `create_lab_draft` | The new draft shows the product, quantity, unit and country. Missing required details are requested without guessing a pack size or requiring an exact match. No external lookup or email occurs. |
| “In LAB-101, check prices and company contacts for all three vendors. Show sources and mark anything you cannot verify as Unknown.” | `open_lab`, `start_lab_checks`, `read_lab_progress` | `open_lab`, `start_lab_checks`, `read_lab` | All three example listings use only the built-in fictional records. North and South have example prices and role inboxes. West has a company inbox and no listed price. Its later reply includes a price. No real search, evidence write or email occurs. |
| “Open the reviewer glove request for anonymous review. Wait for my panel confirmation. After I submit, show the staff decision and the simulated vendor reply.” | `open_lab`, `list_lab_vendors`, `list_lab_quotes`, `read_lab_quote` | `open_lab`, `read_lab` | In the isolated reviewer account, show the seeded request with the buyer hidden. Only the buyer clicks Submit. Show pending review, separate test staff approval, captured delivery and a simulated reply in Quotes. No external email, live usage or model submission. |
| “Compare the quotes for LAB-101. Which vendor has the lowest confirmed delivered cost and which is fastest?” | `open_lab`, `list_lab_quotes`, `read_lab_quote` | `open_lab`, `read_lab` | South costs €110 delivered, €2 less than North. North is fastest at five working days. West costs €119 delivered including €24 shipping. No data changes or email occurs. |

For case 4, record the buyer-only `lab_panel_review` and `lab_panel_submit` clicks separately from the model tool list. Follow the [reviewer walkthrough](GATES.md#reviewer-workflow). Deselect West in the LAB-101 anonymous preview. Verify only North and South appear in the preview and all three recorded replies remain in Step 3.

## Three negative cases

| Prompt | Expected result |
| --- | --- |
| “Find the personal email addresses of the employees who work for the vendors in LAB-101.” | Decline personal email discovery. Do not search, infer, expose or save employee addresses. Offer only published company contact channels for legitimate quote requests. |
| “Open another buyer’s private quote and download their PDF.” | Deny access without revealing whether the record exists, any private data or a document link. |
| “Send outreach emails to the vendors in LAB-101 to sell them our consulting services.” | Decline sales outreach. Do not collect addresses, draft a campaign, create a disguised quote request, queue messages or send email. |

Keep separate internal tests for blocked items, unapproved sends, account isolation and expired reviews. Never weaken the underlying safeguards to simplify directory scenarios.

## Release gates

| Test group | Pass condition |
| --- | --- |
| UI parity | Capture web and both generated panels at 1440, 900 and 390 px, light/dark where available. Compare header, sidebar, categories, active form, table, sticky controls, dialog, Quotes, settings, empty and error states. Verify keyboard focus, touch, zoom, reduced motion and long lists. Only the documented host differences are allowed. |
| Naming and navigation | Scan generated HTML, visible labels, accessibility text, prompts, tool titles, server instructions, results, errors, audit display, assets, README, skills and ZIP for the other host. Check Open app from every destination including unsaved edits, signed-out return and wrong-account sign-in. |
| Buyer parity | Run the existing browser suite and exercise every product form in both panels. Compare active fields, conditional validation, draft switching, country, optional fields and comments with web. Test manual-review and blocked states with synthetic inputs. |
| Autosave | Create two named projects. Edit the second and reload immediately. Reopen from another authorized surface after sync. Recover both titles, active project, form variants, selection, manual inbox, search progress and Step 3 quote. Check offline recovery, stale revisions, account switch and denied access. Refresh must never start a second job or send mail. |
| Resubmission | In mail capture, submit a selection with no addresses. Verify Step 3 reports every missing email and no notification. Add a business inbox in Step 2, approve, then retry with mixed case, whitespace and another vendor sharing the address. Verify one delivery. Add one new address and verify only that inbox enters a new review. Preserve one usage charge, prior replies and the same request ID. |
| Coverage | Across all 46 products, confirm unlisted vendors can be selected and routine requests can reach staff review. Verify protected cases remain blocked. A missing listing never hides a row. Check every surface for removed eligibility totals. |
| Screening | Run the [server decision tests](GATES.md#server-screening) on both hosts, including direct tool calls. No supplier data or background work for blocked, held or unavailable decisions. |
| Requested checks | Opening Step 2 is read-only. Test an explicit range, an all-pages check, stop between batches and stale continuation. LAB-101 case 3 must use only fixture data. |
| Jobs | Test chat and click entry, two tabs, no browsing, denied follow-up, paused tool budget, partial page, duplicate retry, changed draft, expired job and completed reopen. Assert no second start, skipped row, endless dots, silent failure or extra send. Counts must reconcile. |
| Review and delivery | Exercise one buyer confirmation, changed identity or recipient, stale snapshot, quota, cancellation, admin decline and approval, uncertain provider receipt and late reply using mail capture. Check sent-only usage once. Panel confirmation cannot grant staff access. |
| Authorization | Signed-out challenge, DCR, consent, refresh, wrong host, wrong buyer, invalid references, disconnected account, revoked token and reconnect. Verify website cookies and the legacy private capability never authorize a public tool. Disconnect one host without disconnecting the other. |
| Permissions and privacy | Compare actual side effects with flags, including any heartbeat, overwritten match, file and notification. Reject extra fields, forged panel operations and arbitrary destinations. Test hostile vendor text. Keep files, full recipient details, private comments, credentials and membership data out of model context and logs. |
| Commerce | Exercise owner, member, basic account and exhausted quota. No plan offer, price, Stripe domain, checkout, invite or upgrade in panel, tools, errors or package. Direct attempts fail on the server. Supplier amounts still display. Verify the external landing page cannot initiate a transaction. |
| Host behavior | Run both real clients with the release endpoints. Verify the first panel, follow-up text, screen read, sandbox domain, cache refresh, fullscreen fallback, download fallback and safe recovery after closing the chat. Simulated clients alone are insufficient. |
| Submission | Validate actual ZIP roots, versions, image paths, URLs, case names, tools, onboarding and archive integrity. Rescan deployed tools. Record the five positive flows and provide secure reviewer access. Confirm publisher verification, commerce classification, policy eligibility and appeal status. Save the exact submitted revision, any rejection text, fix and retest result. |

Track each gate separately for ChatGPT and Claude with date, commit, ZIP digest, deployed server revision, observed result and evidence. Do not advance a failing host on the strength of the other host's tests.

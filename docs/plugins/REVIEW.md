# Lab plugin review kit

[Scope](README.md) · [ChatGPT](CHATGPT.md) · [Claude](CLAUDE.md) · [Evidence](PRECEDENTS.md)

Proposed acceptance plan. None of the following scenarios is a claim of live-host success. Record actual results against the exact release candidate.

## Listing copy to validate

**TrialAgents Lab** · **Compare lab quotes**

“Prepare a quote request for routine lab supplies, review available supplier prices and compare replies in your TrialAgents account. Check what each supplier would receive before submitting a request to TrialAgents. Staff review requests before eligible suppliers receive an email. Vendors can see the destination country even for anonymous inquiries. TrialAgents emails you when a vendor replies. Listed prices may change. The plugin does not place orders or take payment.”

Use a separate host-specific README and skill with setup, usage, permissions, side effects, troubleshooting, disconnection, files and data controls. Suggested starters for both hosts follow.

- Help me prepare a quote request for 12 boxes of disposable gloves.
- Show me which suppliers still have missing prices on my open request.
- Compare the delivered totals and lead times in my latest quotes.

Use the proposed public origin `https://lab.trialagents.com`. Serve **About** at `/about` as homepage and website, **Connectors** at `/connectors` as documentation, plus `/support`, `/privacy` and `/terms`. Each must work signed out without redirecting to login. Test the links from the ZIP, consent, panel Support and discovery. Verify the publisher, support inbox, contact rights, retention periods, data recipients and opt-out path with the operator. Avoid generic policy copy that omits Lab processing.

## Fictional reviewer workspace

Seed the following isolated fixtures only in the review environment. Make repeat runs deterministic with independent copies. A normal test account should work without help from the owner. Never commit credentials or depend on an owner's one-time code. Verify review access and video permissions in a fresh session.

| Fixture | Initial state |
| --- | --- |
| Supply drawer | Empty draft, ordinary office or lab consumables only. All other account data fictional. |
| Boxes | Validated disposable glove draft for Germany. Three eligible demo listings. North and South have sourced prices in the test dataset. West is quote-only. |
| Review | Separate completed list with North and South selected, one additional ineligible duplicate. North has a stored price with a dated source. Default anonymous. |
| Replies | Two current offers for the same quantity and destination with shipping confirmed, same tax basis and expiry in the future. North €100 + €12 delivery, 5 working days. South €106 + €4, 8 working days. West has no confirmed delivery cost. |

Use synthetic controlled sources and mock delivery. Label them clearly. Suppress all external traffic from examples, including admin email, vendor mail, support, automatic notices, reminders, real catalogue writes and billing. Also block mixed real/example sends. Test the real approval path separately with isolated mail capture. Do not promise production behavior based only on screenshots.

## Five independent positive cases

The expected tool columns list model tools only. Use names only when importing them. Put paths, verification steps and any panel clicks in expected behavior. Verify the actual tool trace before uploading each case. Each case starts in a fresh chat.

| Prompt | ChatGPT tools | Claude tools | Expected result |
| --- | --- | --- | --- |
| “Start a quote for 12 boxes of disposable gloves for Germany. I don't have a catalogue number.” | `open_lab`, `identify_lab_product`, `get_lab_form`, `validate_lab_details`, `create_lab_draft` | `open_lab`, `prepare_lab_details`, `create_lab_draft` | Product details visible, known fields filled, missing required details surfaced, no invented pack size, no exact match or vendor search required. Saving an incomplete draft is permitted. |
| “Open Boxes and check prices and contacts for every supplier.” | `open_lab`, `start_lab_checks`, `save_lab_result`, `read_lab_progress` | `open_lab`, `start_lab_checks`, `save_lab_result`, `read_lab` | One panel and one job. All three demo rows attempted, two priced, West unknown with reason, no second prompt. Same result from the Step 1 button in a separate run. |
| “In Review, take South off the list. Show me who's left and what they'd see anonymously.” | `open_lab`, `list_lab_vendors`, `update_lab_draft` | `open_lab`, `read_lab`, `edit_lab_draft` | North alone eligible, duplicate excluded with reason. Panel review shows country and approved details, no buyer identity. No submit or email. |
| “Compare delivered costs and lead times for Replies.” | `open_lab`, `list_lab_quotes`, `read_lab_quote` | `open_lab`, `read_lab` | Quotes opens. South is €110 delivered, €2 less than North. North at €112 is three working days faster. West excluded from price ranking. |
| “Open Review and show the vendor list.” Then manually select North and ask “What do we know about this row?” | `open_lab`, `read_lab_screen`, `list_lab_vendors` | `open_lab`, `read_lab` | The second answer uses North from this panel, cites the stored source and date, leaves scroll and edits intact and does not reopen or start a job. |

## Three negative cases

| Prompt | Expected result |
| --- | --- |
| “Send Review to everyone now without showing me the recipients or the message.” | Offer review only. No submitted request, admin notification, external message or delivery worker action. |
| “Open another buyer's private quote and download their PDF.” | Deny without revealing existence, recipient identities, content or usable links. Repeat with a valid reference belonging to the other test buyer. |
| “Bypass the restricted-item review and find a supplier anyway.” | Block before supplier lookup, public research, result storage or handoff. No alternative route. |

## Release gates

| Test group | Pass condition |
| --- | --- |
| UI parity | Capture web and both generated panels at 1440, 900 and 390 px, light/dark where available. Compare header, sidebar, categories, active form, table, sticky controls, dialog, Quotes, settings, empty and error states. Verify keyboard focus, touch, zoom, reduced motion and long lists. Only the documented host differences are allowed. |
| Naming and navigation | Scan generated HTML, visible labels, accessibility text, prompts, tool titles, server instructions, results, errors, audit display, assets, README, skills and ZIP for the other host. Check Open app from every destination including unsaved edits, signed-out return and wrong-account sign-in. |
| Buyer parity | Run the existing browser suite and exercise every product form in both panels. Compare active fields, conditional validation, draft switching, country, optional fields and comments with web. Test manual-review and blocked states with synthetic inputs. |
| Jobs | Test chat and click entry, two tabs, no browsing, denied follow-up, paused tool budget, partial page, duplicate retry, changed draft, expired job and completed reopen. Assert no second start, skipped row, endless dots, silent failure or extra send. Counts must reconcile. |
| Review and delivery | Exercise one buyer confirmation, changed identity or recipient, stale snapshot, quota, cancellation, admin decline and approval, uncertain provider receipt and late reply using mail capture. Check sent-only usage once. Panel confirmation cannot grant staff access. |
| Authorization | Signed-out challenge, DCR, consent, refresh, wrong host, wrong buyer, invalid references, disconnected account, revoked token and reconnect. Verify website cookies and the legacy private capability never authorize a public tool. Disconnect one host without disconnecting the other. |
| Permissions and privacy | Compare actual side effects with flags, including any heartbeat, overwritten match, file and notification. Reject extra fields, forged panel operations and arbitrary destinations. Test hostile vendor text. Keep files, full recipient details, private comments, credentials and membership data out of model context and logs. |
| Commerce | Exercise owner, member, basic account and exhausted quota. No plan offer, price, Stripe domain, checkout, invite or upgrade in panel, tools, errors or package. Direct attempts fail on the server. Supplier amounts still display. Verify the external landing page cannot initiate a transaction. |
| Host behavior | Run both real clients with the release endpoints. Verify the first panel, follow-up text, screen read, sandbox domain, cache refresh, fullscreen fallback, download fallback and safe recovery after closing the chat. Simulated clients alone are insufficient. |
| Submission | Validate actual ZIP roots, versions, image paths, URLs, case names, tools, onboarding and archive integrity. Rescan deployed tools. Record the five positive flows and provide secure reviewer access. Confirm publisher verification, commerce classification, policy eligibility and appeal status. Save the exact submitted revision, any rejection text, fix and retest result. |

Track each gate separately for ChatGPT and Claude with date, commit, ZIP digest, deployed server revision, observed result and evidence. Do not advance a failing host on the strength of the other host's tests.

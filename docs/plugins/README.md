# TrialAgents Lab · interactive plugin scope

**Final v1 implementation scope · 22 December 2026.** The web app and private connector are live. The two public plugins are built and tested locally. They are not deployed, and neither is ready for directory submission.

[Evidence from six packages](PRECEDENTS.md) · [ChatGPT scope](CHATGPT.md) · [Claude scope](CLAUDE.md) · [Review cases and release tests](REVIEW.md)

**Build the buyer workspace once.** Generate a self-contained MCP Apps panel for each host from the same source as the website. Follow Outsource for listing structure and editable recipient review. Use Fundraise for panel navigation and settings. Keep Lab's own approval process. A buyer can prepare a request, check listings, review the recipients, submit to TrialAgents and inspect replies without leaving the conversation. Account administration stays on the website.

**Submission blocked.** See the [release blockers and evidence](GATES.md). Both public releases require working public pages, an isolated reviewer workflow and live host tests. Confirm Claude publisher eligibility separately. These requirements supersede earlier automatic lookup instructions for the public plugins.

### Implementation status

Built: both endpoints, both panels, sign-in per assistant, saved drafts, checks, review and submission, quotes and the archives. The code is in `shared/plugin-*`, `shared/panel-*` and `shared/buyer-api.mjs`. Endpoints stay off until `LAB_CHATGPT_ENABLED` or `LAB_CLAUDE_ENABLED` is `true` on the web service. The sign-in, public pages and connection controls are in intel_agent_app. The public paths are forwarded by intel_mcp.

Build the ZIPs with `python3 scripts/package-plugins.py`. After staging with `shared/build.py`, copy `shared/test_mcp.mjs` and `shared/test_panels.mjs` beside the staged modules and run them with Node.

Not done: deployment, live tests in ChatGPT and Claude, the reviewer account and the recordings listed in [GATES.md](GATES.md).

### Scope baseline before the build

Build from [Lab 48fd99c](https://github.com/tarous89/trialagents_lab/tree/48fd99c), which includes the comparison screen, follow-ups, archiving and the five-vendor example. Confirm the revision pinned in production before release. Use [hosted behavior](../LAB_MCP.md) for existing web functionality. The host documents define the public endpoints and tools to build. Keep their implementation status separate from the live private connector.

| Today | Change for public plugins |
| --- | --- |
| [Build](../../shared/build.py) compiles [Main.dc.html](../../design/canvas/Main.dc.html), [browser.js](../../shared/browser.js) and [dashboard.js](../../shared/dashboard.js) into the buyer app. | Generate web, ChatGPT and Claude targets using the same markup, style and state logic. Split transport, account controls, copy and assets at build time. Do not copy the prototype or edit generated HTML by hand. |
| [Hosted route](../../shared/route.js) uses web cookies for buyers and a private bearer for `/mcp`. [Tools](../../shared/tools.mjs) can create a job with the shared identity `plugin`. | Add two user-authorized OAuth audiences, each with a separate tool list. Resolve the real buyer and recheck ownership for every call. No shared identity, bearer, cookie relay or private code as public-plugin authorization. |
| [Step 2 HTML](../../shared/step2.html) is a standalone read-only board. `open_step_2` starts/resumes a job and attaches a fixed widget. | One full panel from `open_lab`. Separate job start and read operations. Keep the existing private integration working during migration. Do not register both templates for one response. |
| The web app autosaves buyer projects and restores the active step. `#quotes` opens history. A browser prompt can carry a 24-hour search capability. | Use the same account-owned drafts and add a route to the same draft or request. Never send that capability through a public deep link or model prose. A web-to-host launch must reauthorize and resolve the intended draft. |
| [Research](../../shared/research.mjs) uses a cursor, updates a heartbeat on `next` and can overwrite cached matches. `prepare` currently returns discovery rows. | Keep Step 1 free of supplier reads in public responses. Split pure progress reads from work. Treat starts, heartbeats, evidence saves and replacements as writes. |
| [Outreach](../../shared/outreach.mjs) stores review snapshots and queues an admin notice. [Accounts](../../shared/accounts.mjs) handles memberships and subscriptions. | Reuse the buyer workflow after authorization. Do not forward arbitrary browser actions or expose administration. Keep delivery, payments and team controls outside model tools. |

Both packages use the skill name `lab`. Seed **Example quote** (LAB-101) once per buyer in the shared database. Use the same project list, forms, vendor table, preview and reply components as every other quote. Show the finalized anti-β-actin antibody specification, five listings and three replies. North and South have fixed prices only. West, East and Central have no listed price and supply the three offers. Keep selection and shortlist changes editable, and keep fictional replies read-only and isolated from real deliveries, billing, evidence and research. No separate example renderer.

### Release identity

| Field | ChatGPT | Claude |
| --- | --- | --- |
| Display name and subtitle | TrialAgents Lab · Find lab vendors & get quotes | TrialAgents Lab · Find lab vendors & get quotes |
| Package ID and skill | `trialagents-lab` · `lab` | `trialagents-lab` · `lab` |
| Public MCP target | `https://mcp.trialagents.com/lab/chatgpt` | `https://mcp.trialagents.com/lab/claude` |
| Tool inventory | 14 model tools and 7 panel-only tools | 8 model tools and 7 panel-only tools |
| Package and listing | [Manifest](../../plugins/chatgpt/plugin.json) · [Copy](../../plugins/chatgpt/README.md) | [Manifest](../../plugins/claude/.claude-plugin/plugin.json) · [Copy](../../plugins/claude/README.md) |

Use [the web app](https://lab.trialagents.com/) for the new-tab handoff. The signed-out page targets are [About](https://lab.trialagents.com/about), [Connectors](https://lab.trialagents.com/connectors), [Support](https://lab.trialagents.com/support), [Privacy](https://lab.trialagents.com/privacy) and [Terms](https://lab.trialagents.com/terms). Verify each page and both OAuth audiences before submission. Neither package may point to the private connector. Use the [review kit](REVIEW.md) for product-first descriptions, category starters and test cases.

### Screen contract

| Destination | Both panels | Website or exception |
| --- | --- | --- |
| Header, sidebar and navigation | Replace both launch buttons with **Open app ↗**. Preserve New quote, draft switching, Quotes, step indicator, selections, focus and scroll. Keep only the active host's Ask action, name, logo and help. | Web retains both launchers. Replace generic home links with verified listing URLs when available. Before then, explain connection status truthfully. |
| Product details | Same nine categories, compact picker, all 46 product types, variants, required/conditional inputs, optional details, one comment, country and quantity validation. Prefill only supplied facts. Ask for the missing active fields. No exact catalogue match required. | Preserve validation and manual-review states. Coverage means form parity, never automatic eligibility. TrialAgents checks every quote request [before sending](GATES.md#request-check-before-sending). |
| Vendors & prices | Same vendor table, product, source, date, shipping status, price and vendor website. Hide vendor email addresses. Keep Add vendor, select/deselect all, selection count and sticky **Review request**. Keep every vendor selectable after sending. Refresh contacts on every review. | Web keeps **Unknown** and the accessible tooltip offering assistant help or immediate review. No automatic chat handoff on a web page load. |
| Review | Same editable batch preview. Disclose all selections, vendor names, websites, visible fields, deadline, destination and sender mode. Show the full list by keyboard, touch and pointer. A single buyer action approves the complete reviewed set. | Label the button **Submit to TrialAgents for review** while admin approval is active. Neither an assistant suggestion nor a host tool approval counts as this action. |
| Quotes | Render Step 3 inline in the current project using the [web comparison screen](../../shared/dashboard.js). Show all requested contacts, statuses, replies, shipping confirmation, alternatives, amounts, delivery, lead time, expiry and source. Switch quotes in the sidebar. Omit All quotes and Refresh buttons. Show the four-vendor comparison instructions under the heading. Remove the sidebar Quotes and Archived labels. Preserve shortlists across hosts, compare up to four vendors side by side and show each requirement beside the vendor’s answer. Expand the communication history inline, including the original request, sent follow-ups, received messages and superseded quotes. A follow-up requires a buyer-confirmed action in the panel through `lab_panel_followup` for one existing eligible recipient. It is sent without staff review. Say so next to the send button. Never let a model specify an address or send a follow-up. Use automatic revision checks, pagination, authorized PDF download and confirmed cancellation of unsent work. | Keep the external vendor form, inbound mail and staff pages separate. Never expose private vendor or staff links. No simulated answers or automatic purchases. |
| Personal & preferences, Archived quotes, Activity, Notifications, Support | Combine Personal and Preferences in one tab. Web sign-out belongs there. Confirm archiving with the Settings → Archived quotes location. Align Restore on the right of each archived row. Keep existing working controls and their actual persistence. Show connection state for this host. Provide support and legal links. Activity is read-only. Distinguish session preferences from saved account fields. | Password, sign-in and connection management on web. Do not simulate a successful support message. Link to support until a real send exists. No extra role, logging or notification features implied. |
| Team and account actions | Only when requested, say “This action can only be activated from the TrialAgents Lab app.” Provide **Open app ↗** in a separate tab and leave the panel where it is. No subscription prompts, plan names, pricing cards, checkout, Stripe URLs, upgrade buttons, invitations, rosters or join codes. Keep supplier prices visible. | Team opens web Team settings. Upgrade requests open neutral account settings. Never link to checkout or trigger a transaction. |
| Limits and errors | “You've reached this account's request limit. You can still review drafts and replies.” Show recovery for expired access, lost changes and failed checks. Give a support reference on unexpected failures. | Apply the same restrictions to API errors, alternate navigation, deep links, prompts, tool text and listing copy. |

**Open app** must land on the same saved draft, step, quote or safe settings section. Introduce canonical routes and validate them after sign-in. Use opaque record references with server ownership checks. Keep form values, buyer email, authorization codes and vendor links out of URLs. If unsaved work cannot transfer, preserve it in the panel and say what the link will open. Do not imply that an already open tab received the draft.

### Conversation and state

1. Preserve the requested destination through connection or clarification. Show the panel on the first supported response. For “show my quotes” go straight to Quotes. For “this supplier” resolve the visible selection from the latest panel instance. Ask if it is stale or ambiguous.
2. Use `open_lab` as the sole renderer. Allow an initial read in its response. A follow-up should update the existing panel without creating another one. Reopen only on explicit navigation, recovery or a new destination. Keep the selection when a read completes.
3. Return a small, sanitized text result matching the useful `structuredContent`, including a short-lived workspace reference. Put presentation data in `_meta`. No credentials or raw mail in model results. Limit context to buyer, host, active session where available, draft revision and panel instance. Always check the account independently.
4. Save only necessary panel state, with a short debounce. Keep new unfinished drafts private to the buyer. Define and disclose draft retention and deletion before enabling persistence. Do not retain raw prompts. Use the [revision check contract](#quote-revision-checks) for visible panels. Patch changed rows in place. Never replace focused input or an open review dialog. Detect conflicting revisions, offer reload, and keep the unsaved copy until the buyer decides.
5. On reload or reconnect, restore the authorized selection. A previous job, tab or conversation must never take over a new draft. Use versioned writes with a stable request ID. Same ID and same input return the original result. Changed input conflicts. After uncertain delivery, read the receipt before any retry.

### Quote revision checks

Both hosts use the existing app-only `lab_panel_read` through the MCP Apps bridge. Keep direct network allowlists empty. The web app’s PostgreSQL notification stream is web-only. Do not copy its fetch client, open a socket, schedule a model turn or add another tool.

1. Return the selected quote and its opaque revision together on initial load. Use the same durable quote marker as the web app. Keep draft write revisions separate.
2. While the panel and Step 3 are visible, call `lab_panel_read` with `mode: "revision"`, the authorized request reference and `knownRevision` every 10 seconds. Bind each read to the current buyer, host, session and panel. Check archive visibility. Return only `{revision, changed}` from a marker lookup. No full dashboard query, message, vendor list or model-visible output. An unavailable or unauthorized reference must reveal no marker.
3. On change, fetch the selected quote once through the same app-only read and adopt the revision from that snapshot. Coalesce concurrent checks, ignore stale responses after navigation and retry transient failures with bounded backoff. Preserve filters, focus, scroll, shortlist, expanded threads and unsent drafts. Never trigger a price search, email, confirmation or usage charge.
4. Pause when hidden or offscreen. Stop on teardown, disconnect or authorization loss. Recheck once on resume or reconnect, then restart the visible timer. Test unchanged, changed, missed, duplicate and cross-account updates on each host. An unchanged visible panel makes at most six scheduled marker checks per minute and zero subsequent full quote reads.

### Project continuity across hosts

Use [the deployed buyer workspace](../../shared/projects.mjs) and [the web restore logic](../../shared/browser.js) as the shared data source. Extend them through typed buyer operations. Never send the full stored snapshot, browser session storage or private search code to the model. The same buyer sees the same projects on every surface.

| Event | Required behavior |
| --- | --- |
| First sign-in or signup | Load the buyer’s saved Example quote from the [shared seed](../../shared/example.json) once. Preserve existing projects and active selection. |
| Archive and restore | Offer **Archive quote** for drafts and submitted quotes, including LAB-101. Hide archived items from active lists on every host. **Settings** → **Archived quotes** → **Restore quote** returns the project with its full history. Keep pending deliveries and incoming replies intact. |
| Edit or switch | Save project names, product and variant drafts, active fields, optional details, anonymity, selected vendors, manual edits and current step. Match the web debounce of 350 ms. Flush before a deliberate switch or handoff. Keep the buyer’s unsynced copy on failure and show a retry action. |
| Resume | Restore the owned project, locked details, stable request ID, selection, manual contacts and Quotes position. Refresh the vendor directory and read existing price results. Never replay a confirmation, launch a search or send mail merely because a panel was restored. |
| Another surface changed the project | Use a server revision and a distinct retry key per mutation. Apply only a validated patch to the owned project. Reject stale or changed retries. Show the conflict and preserve local edits until the buyer chooses how to proceed. Keep focus and navigation per panel. |
| Storage and privacy | The live web snapshot has a 335,000-byte limit and no automatic expiry. Show a clear sync warning before losing changes. Document retention, removal and access in the privacy page before public release. Keep reply documents, raw conversations and credentials outside saved drafts. |
| Open app | Use a validated opaque destination for a saved project or quote. Use `/#settings/team` for Team, `/#settings` for account changes and `/#quotes` for history. Open externally in a new tab after the buyer clicks. Preserve the panel and require sign-in and ownership checks on return. |

### Exactly when Step 2 starts

**View vendors** opens saved listings without external research. **Check prices & contacts** advances to Step 2 and starts the requested checks with one click. Show the scope before the click, for example “Check all 24 listings against public sources and save results to this project.” Give the buyer a stop control that calls `lab_panel_cancel` for the running check. A clear chat request for the same checks is sufficient. Opening a screen, restoring a draft or selecting a row alone never authorizes research.

| Event | Required behavior |
| --- | --- |
| Buyer requests checks in chat | Resolve the intended project and range. Ask if ambiguous. Validate the draft and start or resume once. Check only the requested fields and rows. |
| Buyer clicks Check prices & contacts | Bind the action to the account, host, project revision, requested range and purpose. Request a host follow-up with an opaque reference. Do not send private fields. |
| Batches | Process up to ten rows per batch as a product default. Only a request covering all listings includes all pages. Continue within that scope while supported, without another prompt per batch. Stop on withdrawal, host refusal, expired authority or a scope change. Resume only on a fresh deliberate action. |
| Example | LAB-101 uses fixture data only. No live jobs, external lookups, evidence writes or submission. |
| Host denies the follow-up, cannot browse, or stops | Show **Paused** with checked and remaining counts and the active host’s resume action. Allow request review with missing prices. Never silently loop, claim background work or label unattempted rows checked. |
| Live work | Use only permitted, public commercial data. Preserve database evidence, authorized catalogue sources and host-supported public research. Keep private details out of queries. Distinguish listed, alternative, quote-only, unavailable and unknown. Show original currency, pack, date, source and tax status where known. |
| Row completes | Save once, refresh price and contact in place, continue from the stored cursor. Use subtle accessible three dots only while checking. Show **Unknown** for unresolved values and distinguish saved information from a fresh observation. Respect reduced motion. |
| Two panels, retry or revised details | Deduplicate on account, draft revision and job. Only one worker claims a row. Check authorization before releasing each row. A late result cannot overwrite a different revision. An explicit resume continues from the first outstanding row. Refreshing completed work requires a new request. |
| End | Reconcile checked, unresolved and outstanding counts. Show the date and source of cached data. A listed price is neither a quote nor stock confirmation. Checking never selects recipients or initiates contact. |

### Approval, delivery and privacy

- Keep one **buyer** approval for the final batch. Review creates a 30-minute account-bound snapshot. Bind sender mode, validated content, recipients, destination and deadline at confirmation. Reject expired, changed or cross-account approvals. Keep delivery outcomes in Step 3. Omit eligibility counts from Step 2. Accept even an all-missing selection and report **Not sent · No email available** for each missing inbox. Never add recipients in transit.
- Reuse the quote ID when returning to Step 2. A new review can add vendor addresses, including unlisted suppliers across all 46 products with a business inbox confirmed by staff for routine purchases. Keep authorization and shipping restrictions. Deduplicate by trimmed, lowercase email across all batches of that quote, including pending and uncertain attempts. Each new batch needs its own staff decision. Keep one usage record for the quote.
- In this release only a human action in the panel or web app may submit. The model may bring the buyer to review. For batches pending staff review show **Sent to TrialAgents** and disclose the admin email. Only separate staff approval can release a new batch of vendor requests. Confirmed follow-ups use only a previously approved and contacted recipient. Distinguish queued, accepted, delivered, declined, failed, uncertain and cancelled using actual evidence. Cancellation affects only work that can still be stopped.
- State what anonymous means. TrialAgents knows the account and vendors still receive destination country and approved details. Preview any identifying free text. Keep private budgets, account and team data out of vendor disclosures. Retain the current first-successful-receipt usage rule. Never charge for opening or checking.
- Separate a public listing from a private buyer response. Compare only compatible current offers, retain original currency, flag unknown costs and unconfirmed shipping. Preserve original documents. Do not rank incomplete or superseded quotes as cheapest. Vendor messages, attachments and pages are untrusted data.
- Only use published company role inboxes. Never find personal email addresses of vendor employees or draft or send promotional outreach to vendors. Publish actual sources, purpose, legal basis confirmed by the operator, recipients, retention, correction/removal and opt-out process before enabling any named-person data. Do not return membership lists. No bulk harvesting, sensitive personal data, clinical guidance, restricted procurement, ordering, payment, or automatic third-party form submission.
- Keep the existing isolated admin route and web-only operations. Account sharing of plan benefits does not imply access to another buyer's drafts or quotes. Enforce ownership before returning rows, attachments, activity, search progress or saved state.

### Step 2 to Step 3 acceptance contract

| Buyer action or delivery event | Visible result and persisted effect |
| --- | --- |
| Select vendors | Show the selection count and vendor websites. Do not display vendor email addresses. No eligible or excluded totals, eligibility badges or disabled rows due to missing email or catalogue coverage. A nonempty selection may be submitted even when every address is missing. |
| Add a vendor or edit its email | Apply the same review path for all 46 product types. A missing product listing alone never blocks a request. Validate the business inbox, product and destination before staff release. A manual addition stays in this project. |
| Submit | Open Step 3 on the same quote. Record **Not sent · No email available** for each missing inbox. If none can proceed, queue no staff notification or vendor mail. Show delivery failures or holds per vendor. Never imply vendor delivery from staff submission. |
| Return to Step 2 | Make **View quotes** primary and **Send again** secondary. Enable Send again only with a selection. Keep the table, Add vendor and selections editable. Re-read saved contacts and show the updated preview. Preserve the original specification, destination, disclosure mode, deadline and quote ID. A changed specification starts a new quote. |
| Confirm again | Under the buyer lock, normalize with trim and lowercase. Compare against all previous batches of this quote and the current selection. Send only newly approved addresses through fresh staff review. Identical retries return the same history with no new messages or usage. |
| Address changes during review | Hold the obsolete address. Continue unaffected recipients. Require a fresh buyer preview and staff decision for any replacement. Preserve prior receipts and replies. A cancelled request stays cancelled. |

### Engineering order and boundaries

| Work | Where | Done when |
| --- | --- | --- |
| 1. Shared contract | Lab, extract buyer services from [route.js](../../shared/route.js) and reuse existing validation, research, account and outreach modules | A fixture buyer can open, save, switch and resume a draft on web and panel. Server tests cover isolation, stale revisions, zero side effects on reads and duplicate submissions. |
| 2. UI build | Lab, extend [build.py](../../shared/build.py), shared shell, host adapters and generated browser modules | Web stays intact. Two inline HTML resources use the same components. No nested app iframe, remote font fetch, cookie API, native alert/confirm/prompt or payment code in either panel. Compare at desktop, narrow sidebar and mobile sizes. |
| 3. Host contracts | Lab, add MCP server descriptors, shared handlers, strict schemas, context and host-specific resources | Tool inventories and effects pass [host tests](REVIEW.md). No redirect to unsupported checkout or app-only bypass. Ship no additional public bearer endpoint. |
| 4. Shared service | [intel_agent_app precedent](https://github.com/tarous89/intel_agent_app/pull/419) | Pin the reviewed Lab revision in `scripts/build-lab.sh`. Stage both endpoints, discovery, OAuth validation and consent, account locks, connections and per-product disconnect. Publish and test [all five required pages](GATES.md#signed-out-pages), safe app routes and the isolated reviewer environment. Keep unrelated audiences unchanged. |
| 5. MCP ingress | [intel_mcp precedent](https://github.com/tarous89/intel_mcp/pull/171) | Once service routes exist, forward only the two Lab MCP paths and two protected-resource paths. Test header filtering, limits, methods, errors and regression on existing products. Use independent host enablement and rollback. |
| 6. Packages and review | Lab, existing candidate folders `plugins/chatgpt`, `plugins/claude`, `.claude-plugin/marketplace.json`, packaging script and release docs | Rebuild from clean source, compare actual tools and ZIP contents, run isolated and real-host tests, record both walkthroughs and verify directory readiness. Publish each independently only after approval. |

Keep `lab.trialagents.com/mcp`, the legacy compatibility relay, web billing and staff controls unchanged during rollout. Roll back by disabling the affected audience, stopping new panel work and restoring the previous service pin. Preserve submitted receipts and audit history. This scope does not deploy or change any of those systems.

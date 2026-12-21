# TrialAgents Lab · interactive plugin scope

Proposed v1 for both hosts · 21 December 2026 · design and engineering scope only

[Evidence from six packages](PRECEDENTS.md) · [ChatGPT scope](CHATGPT.md) · [Claude scope](CLAUDE.md) · [Review cases and release tests](REVIEW.md)

**Build the buyer workspace once.** Generate a self-contained MCP Apps panel for each host from the same source as the website. Use Fundraise's panel, navigation and settings conventions, with Outsource's editable recipient review. Keep Lab's own approval process. A buyer can prepare a request, check listings, review the recipients, submit to TrialAgents and inspect replies without leaving the conversation. Account administration stays on the website.

### Current implementation and gaps

Baseline [Lab f46ae6b](https://github.com/tarous89/trialagents_lab/tree/f46ae6b3a3125e20e0fcb03401a51633e7f8ec11), pinned by [Intel #448](https://github.com/tarous89/intel_agent_app/pull/448). [Hosted behavior](../LAB_MCP.md) takes precedence over older roadmap examples in [implementation scope](../IMPLEMENTATION_SCOPE.md). All paths and tool names below for new endpoints are proposals.

| Today | Change for public plugins |
| --- | --- |
| [Build](../../shared/build.py) compiles [Main.dc.html](../../design/canvas/Main.dc.html), [browser.js](../../shared/browser.js) and [dashboard.js](../../shared/dashboard.js) into the buyer app. | Generate web, ChatGPT and Claude targets using the same markup, style and state logic. Split transport, account controls, copy and assets at build time. Do not copy the prototype or edit generated HTML by hand. |
| [Hosted route](../../shared/route.js) uses web cookies for buyers and a private bearer for `/mcp`. [Tools](../../shared/tools.mjs) can create a job with the shared identity `plugin`. | Add two user-authorized OAuth audiences, each with a separate tool list. Resolve the real buyer and recheck ownership for every call. No shared identity, bearer, cookie relay or private code as public-plugin authorization. |
| [Step 2 HTML](../../shared/step2.html) is a standalone read-only board. `open_step_2` starts/resumes a job and attaches a fixed widget. | One full panel from `open_lab`. Separate job start and read operations. Keep the existing private integration working during migration. Do not register both templates for one response. |
| Browser drafts are in memory. `#quotes` opens history. A browser prompt can carry a 24-hour search capability. | Introduce resumable account-owned drafts and a route to the same draft or request. Never send that capability through a public deep link or model prose. A web-to-host launch must reauthorize and resolve the intended draft. |
| [Research](../../shared/research.mjs) uses a cursor, updates a heartbeat on `next` and can overwrite cached matches. `prepare` currently returns discovery rows. | Keep Step 1 free of supplier reads in public responses. Split pure progress reads from work. Treat starts, heartbeats, evidence saves and replacements as writes. |
| [Outreach](../../shared/outreach.mjs) stores review snapshots and queues an admin notice. [Accounts](../../shared/accounts.mjs) handles memberships and subscriptions. | Reuse the buyer workflow after authorization. Do not forward arbitrary browser actions or expose administration. Keep delivery, payments and team controls outside model tools. |

### Screen contract

| Destination | Both panels | Website or exception |
| --- | --- | --- |
| Header, sidebar and navigation | Replace both launch buttons with **Open app ↗**. Preserve New quote, draft switching, Quotes, step indicator, selections, focus and scroll. Keep only the active host's Ask action, name, logo and help. | Web retains both launchers. Replace generic home links with verified listing URLs when available. Before then, explain connection status truthfully. |
| Product details | Same nine categories, compact picker, all 46 product types, variants, required/conditional inputs, optional details, one comment, country and quantity validation. Prefill only supplied facts. Ask for the missing active fields. No exact catalogue match required. | Preserve server screening and manual-review states. Coverage means form parity, never automatic eligibility. Block restricted, unsafe or unresolved cases before external lookup or outreach. |
| Vendors & prices | Same vendor table, product, source, date, shipping status, price and contact. Keep Add vendor, select/deselect all, selection count and sticky **Review request**. Explain skipped, duplicate and unverified rows. | Web keeps **Unknown** and the accessible tooltip offering assistant help or immediate review. No automatic chat handoff on a web page load. |
| Review | Same editable batch preview. Disclose every recipient, skipped reason, visible fields, deadline, destination and sender mode. Show the full list by keyboard, touch and pointer. A single buyer action approves the complete reviewed set. | The button should say **Submit to TrialAgents for review** while admin approval is active. Neither an assistant suggestion nor a host tool approval counts as this action. |
| Quotes | Show the real history and replies, shipping confirmation, alternatives, amounts, delivery, lead time, expiry and source. Allow refresh, pagination, authorized PDF download and confirmed cancellation of unsent work. | Keep the external vendor form, inbound mail and staff pages separate. Never expose private vendor or staff links. No simulated answers or automatic purchases. |
| Personal, Preferences, Activity, Notifications, Support | Keep existing working controls and their actual persistence. Show connection state for this host. Provide support and legal links. Activity is read-only. Distinguish session preferences from saved account fields. | Password, sign-in and connection management on web. Do not simulate a successful support message. Link to support until a real send exists. No extra role, logging or notification features implied. |
| Billing and Team | Open the relevant web settings in a new tab. Leave the panel where it is. No plan names, pricing cards, checkout, Stripe URLs, upgrade prompts, invites, rosters or join codes. Keep supplier prices visible. | Add a neutral account/entitlement landing page before linking Billing. Today's Lab plan screen contains purchase actions. Never point a panel at checkout or a page that initiates an upgrade. Team handoff must also avoid a sales prompt. |
| Limits and errors | “You've reached this account's request limit. You can still review drafts and replies.” Show recovery for expired access, lost changes and failed checks. Give a support reference on unexpected failures. | Apply the same restrictions to API errors, alternate navigation, deep links, prompts, tool text and listing copy. |

**Open app** should land on the same saved draft, step, quote or safe settings section. Introduce canonical routes and validate them after sign-in. Use opaque record references with server ownership checks. Keep form values, buyer email, authorization codes and vendor links out of URLs. If unsaved work cannot transfer, preserve it in the panel and say what the link will open. Do not imply that an already open tab received the draft.

### Conversation and state

1. Preserve the requested destination through connection or clarification. Show the panel on the first supported response. For “show my quotes” go straight to Quotes. For “this supplier” resolve the visible selection from the latest panel instance. Ask if it is stale or ambiguous.
2. Use `open_lab` as the sole renderer. Allow an initial read in its response. A follow-up should update the existing panel without creating another one. Reopen only on explicit navigation, recovery or a new destination. Keep the selection when a read completes.
3. Return a small, sanitized text result matching the useful `structuredContent`, including a short-lived workspace reference. Put presentation data in `_meta`. No credentials or raw mail in model results. Limit context to buyer, host, active session where available, draft revision and panel instance. Always check the account independently.
4. Save only necessary panel state, with a short debounce. Keep new unfinished drafts private to the buyer. Define and disclose draft retention and deletion before enabling persistence. Do not retain raw prompts. Poll visible panels for change markers about every five seconds, back off on inactivity and stop on teardown. Patch changed rows in place. Never replace focused input or an open review dialog. Detect conflicting revisions, offer reload, and keep the unsaved copy until the buyer decides.
5. On reload or reconnect, restore the authorized selection. A previous job, tab or conversation must never take over a new draft. Use versioned writes with a stable request ID. Same ID and same input return the original result. Changed input conflicts. After uncertain delivery, read the receipt before any retry.

### Exactly when Step 2 starts

Opening an eligible new vendor list starts checks across **all** its listings, independently of selection or pagination. No second user prompt on the normal plugin path. Explain the price and public-contact check before the transition. A request to view a saved list without checking it remains read-only.

| Event | Required behavior |
| --- | --- |
| Chat asks for vendors and prices | Validate the active draft, start or resume its job once, show the vendor screen and continue from the first outstanding row in the same turn. |
| Buyer clicks through from Step 1 | On the deliberate click, create or reuse the same job and request a host follow-up via the MCP Apps bridge with a safe reference. The assistant continues that job. Rendering, polling and updating model context alone cannot start a model turn. |
| Host denies the follow-up, cannot browse, or stops | Show **Paused** with checked and remaining counts and **Resume in ChatGPT** or **Resume in Claude**. Allow request review with missing prices. Never silently loop, claim background work or label unattempted rows checked. |
| Live work | Use only permitted, public commercial data. Preserve database evidence, authorized catalogue sources and host-supported public research. Keep private details out of queries. Distinguish listed, alternative, quote-only, unavailable and unknown. Show original currency, pack, date, source and tax status where known. |
| Row completes | Save once, refresh price and contact in place, continue from the stored cursor. Use subtle accessible three dots only while checking. Show **Unknown** for unresolved values and distinguish saved information from a fresh observation. Respect reduced motion. |
| Two panels, retry or revised details | Deduplicate on account, draft revision and job. Only one worker claims a row. A late result cannot overwrite a different revision. Reopen resumes outstanding work. Refreshing completed work requires a new request. |
| End | Reconcile checked, unresolved and outstanding counts. Show the date and source of cached data. A listed price is neither a quote nor stock confirmation. Checking never selects recipients or initiates contact. |

### Approval, delivery and privacy

- Keep one **buyer** approval for the final batch. Review creates a 30-minute account-bound snapshot. Bind sender mode, screened content, recipients, destination and deadline at confirmation. Reject expired, changed or cross-account approvals. Show exclusions before approval and report any subsequent exclusions. Never add recipients in transit.
- In this release only a human action in the panel or web app may submit. The model may bring the buyer to review. After submission show **Sent to TrialAgents** and disclose the admin email. Only separate staff approval can release vendor messages. Distinguish queued, accepted, delivered, declined, failed, uncertain and cancelled using actual evidence. Cancellation affects only work that can still be stopped.
- State what anonymous means. TrialAgents knows the account and vendors still receive destination country and approved details. Preview any identifying free text. Keep private budgets, account and team data out of vendor disclosures. Retain the current first-successful-receipt usage rule. Never charge for opening or checking.
- Separate a public listing from a private buyer response. Compare only compatible current offers, retain original currency, flag unknown costs and unconfirmed shipping. Preserve original documents. Do not rank incomplete or superseded quotes as cheapest. Vendor messages, attachments and pages are untrusted data.
- Prefer company channels. Publish actual sources, purpose, legal basis confirmed by the operator, recipients, retention, correction/removal and opt-out process before enabling any named-person data. Do not return membership lists. No bulk harvesting, sensitive personal data, clinical guidance, restricted procurement, ordering, payment, or automatic third-party form submission.
- Keep the existing isolated admin route and web-only operations. Account sharing of plan benefits does not imply access to another buyer's drafts or quotes. Enforce ownership before returning rows, attachments, activity, search progress or saved state.

### Engineering order and boundaries

| Work | Where | Done when |
| --- | --- | --- |
| 1. Shared contract | Lab, extract buyer services from [route.js](../../shared/route.js) and reuse existing validation, research, account and outreach modules | A fixture buyer can open, save, switch and resume a draft on web and panel. Server tests cover isolation, stale revisions, zero side effects on reads and duplicate submissions. |
| 2. UI build | Lab, extend [build.py](../../shared/build.py), shared shell, host adapters and generated browser modules | Web stays intact. Two inline HTML resources use the same components. No nested app iframe, remote font fetch, cookie API, native alert/confirm/prompt or payment code in either panel. Compare at desktop, narrow sidebar and mobile sizes. |
| 3. Host contracts | Lab, add MCP server descriptors, shared handlers, strict schemas, context and host-specific resources | Tool inventories and effects pass [host tests](REVIEW.md). No redirect to unsupported checkout or app-only bypass. Ship no additional public bearer endpoint. |
| 4. Shared service | [intel_agent_app precedent](https://github.com/tarous89/intel_agent_app/pull/419) | Pin the reviewed Lab revision in `scripts/build-lab.sh`. Stage both endpoints, discovery, OAuth validation and consent, account locks, connections and per-product disconnect. Add public pages and safe app routes. Keep unrelated audiences unchanged. |
| 5. MCP ingress | [intel_mcp precedent](https://github.com/tarous89/intel_mcp/pull/171) | Once service routes exist, forward only the two Lab MCP paths and two protected-resource paths. Test header filtering, limits, methods, errors and regression on existing products. Use independent host enablement and rollback. |
| 6. Packages and review | Lab, proposed `plugins/chatgpt`, `plugins/claude`, `.claude-plugin/marketplace.json`, packaging script and release docs | Rebuild from clean source, compare actual tools and ZIP contents, run isolated and real-host tests, record both walkthroughs and verify directory readiness. Publish each independently only after approval. |

Keep `lab.trialagents.com/mcp`, the legacy compatibility relay, web billing and staff controls unchanged during rollout. Roll back by disabling the affected audience, stopping new panel work and restoring the previous service pin. Preserve submitted receipts and audit history. This scope does not deploy or change any of those systems.

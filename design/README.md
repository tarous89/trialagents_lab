# TrialAgents Lab design

Clickable designs for the TrialAgents Lab web view, the vendor quote page and the vendor follow-up email. They were made in a Claude design canvas and are kept here as the reference for implementation. The full build plan is in [`docs/IMPLEMENTATION_SCOPE.md`](../docs/IMPLEMENTATION_SCOPE.md).

Live canvas (private to its owner): https://claude.ai/artifact/8nSgeBEMuV4UYAFcnqEVM3

## Screens

| File | Screen | Who sees it |
|---|---|---|
| `canvas/Main.dc.html` | Buyer web app: quote list, the three steps (product and specification, vendors and prices, quotes), the send confirmation, the vendor panel and Settings (Personal, App, Team, Logs, Billing, Notifications, Support) | Buyer |
| `canvas/Vendor.dc.html` | External quote page opened from the RFQ email: request, specification and a quick quote or decline form. No account. | Vendor |
| `canvas/Email.dc.html` | Follow-up email with two cases: request updated, question answered. Short text, one button, request overview. | Vendor |
| `canvas/canvas.json` | Canvas layout: board positions and sizes, launch screen | – |
| `assets/trialagents-mark-white-112.png` | White TrialAgents mark used in headers | – |

## Reading the files

The `.dc.html` files use the canvas's own format and do not run on their own in a browser:

- `<x-dc>` holds the markup, and `{{name}}` placeholders take their values from `renderVals()` in the `<script type="text/x-dc">` block at the bottom.
- `<sc-for>` repeats markup and `<sc-if>` shows it conditionally.
- `./support.js` and `/_blob/…` are served by the canvas. `/_blob/a6531536f2afdcf0bc260ad9000d8aab` is `assets/trialagents-mark-white-112.png`.

Treat them as specifications for layout, copy, states and behaviour, not as production code. All data in them (requests, vendors, prices, people, email addresses) is fictional.

## Design tokens

Taken from TrialAgents Outsource so the apps look like one family.

| Token | Value |
|---|---|
| Font | Inter 400/500/600/650 |
| Page background | `#f4f6fa` |
| Text / muted text | `#172638` / `#536478` |
| Header, sidebar, step cards | `#0d1110` (78px header) |
| Brand green (primary buttons) | `#14644e`, hover `#0f5341` |
| Accent green (on black) | `#36a16d`, `#5fd394`, logo dot `#91d7a4` |
| Panel | white, border `#d4dce4`, radius 12px, heading 16px/600 |
| Input | border `#bcc9d7`, radius 7px, focus ring `rgba(20,100,78,.16)` |
| Tags | good `#d8f3e6/#115735`, warn `#fff0c5/#785000`, plain `#e5ebf1/#344559` |
| Primary button | 40px high, radius 7px, 14px text |

All animation (step ring, flowing line, sweep) is switched off under `prefers-reduced-motion`.

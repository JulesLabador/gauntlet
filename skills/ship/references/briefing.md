# Briefing

The briefing is the first thing the user reads when a run ends. It sits above the evidence on `index.html` and gives them a working understanding of the change before they open the proof. Write it for a reader who saw none of the session: plain, common words; short sentences; behaviour and outcomes, not files and functions. Name a file or command only when the user needs it to act.

Write it to `<evidence folder>/briefing.json` from `state.md`, `decisions.md`, `questions.md`, `qa.md` and the PR. Every key is optional except `summary`:

| Key | Shape | What goes in it |
|---|---|---|
| `summary` | string | Two or three sentences: what the change does for the user. |
| `status` | `[{label, value}]` | One pill each for the PR, the ticket, live QA, CI and merge readiness. State them as they are: "CI: not run" rather than leaving the pill out. |
| `actions` | `[{when, title, text}]` | Every step only the user can take, in the order they need doing: fix a blocker, set secrets, apply for access, run a migration, merge. `when` is a short tag such as "Now", "Before release" or "Merge". |
| `changes` | `[{title, text}]` | What changed for the people using the product, two to six tiles. |
| `diagrams` | `[{title, caption, before, after}]` | One before-and-after diagram per flow or boundary the change moves, with no cap, shown above `how_it_works`. See **Diagrams** below. |
| `how_it_works` | `[string]` | The change traced end to end, one step per entry: what the user does, what each part of the system then does, where data is stored, and what the user sees. This is how the reader learns how the change works. Write the real path, including the checks and the failure behaviour. |
| `for_developers` | `[{title, text}]` | What an engineer touching this code next must know: the new pattern to copy (and the old one it replaces), new routes, helpers or components others will reuse, and every changed contract, URL format, schema or config. Name the file or function here; this section is for the person who writes the next change. |
| `risks` | `[{title, text}]` | What could bite after merge: overlap with other open branches or PRs touching the same files (name them), browser, OS or platform limits, behaviour that ships knowingly imperfect, and anything that needs watching in production. Say who or what it affects and the mitigation. |
| `decisions` | `[{decision, why}]` | Every decision that shapes behaviour, especially the ones the user made. Leave out internal mechanics. |
| `verified` | `[string]` | What was proven and how: live, by tests, by review. |
| `not_verified` | `[string]` | Everything not proven. Include any Acceptance item not tested live, anything changed after the final live run, and checks that never ran. |
| `followups` | `[{title, text, ticket, url}]` | Work left for later, and costs that were accepted. `ticket` is the tracker id the work is filed as (for example "ROM-2172") and `url` links to it; look up or file the ticket before writing the entry. An entry without `ticket` is marked "No ticket" on the page. Shown right under `actions`. |
| `links` | `[{label, url}]` | The PR, the ticket, and any spec or doc the reader needs. Shown as a row right under the status pills, with the final round's walkthrough videos added automatically. |

## Diagrams

A diagram carries the flow; `how_it_works` adds the detail a picture can't. Every diagram is a **before and after**: write the two panels as separate SVGs in `before` and `after`, starting from the same point. The page sets them side by side under "Before" and "After" labels, so don't draw those labels or a dividing line yourself. Draw one per thing the reader must understand:
- **The main flow**: the user's action, each part of the system it passes through, and what the user sees. For something new, "before" is how the user managed without it, or the dead end they hit.
- **A boundary map** when the change moves work between places, for example what ran on the server before and what runs in the browser now.

Each panel is an inline `<svg>` string with a `viewBox`, no fixed width or height, and no scripts or external references. The page scales each panel to half the content width, so draw it narrower than wide or keep the labels large, and give both panels the same `viewBox` so their boxes line up. Use the page's colour tokens so it reads in light and dark mode: `var(--card)` for box fills, `var(--line)` for borders and arrows, `currentColor` for text, `var(--ok)` for what improved and `var(--mark)` for what was wrong or removed. Keep labels to a few words per box, and give each diagram a one-line `caption` that says what to notice.

## Done

The briefing is done when:
- every step only the user can take is in `actions`;
- every Acceptance item appears in `verified` or `not_verified`;
- `diagrams` holds a before-and-after of the change's main flow, and of each other flow or boundary the change moves;
- `how_it_works` covers the path from the user's first action to the result they see;
- `for_developers` names every new reusable piece and every changed contract, or the run changed none and the section says so;
- `risks` names every open branch or PR found touching the same files, and every platform limit the run met.

# Briefing

The briefing is the first thing the user reads when a run ends. It sits above the evidence on `index.html` and gives them a working understanding of the change before they open the proof. Write it for a reader who saw none of the session: plain, common words; short sentences; behaviour and outcomes, not files and functions. Name a file or command only when the user needs it to act.

Write it to `<evidence folder>/briefing.json` from `state.md`, `decisions.md`, `questions.md`, `qa.md` and the PR. Every key is optional except `summary`:

| Key | Shape | What goes in it |
|---|---|---|
| `summary` | string | Two or three sentences: what the change does for the user. |
| `status` | `[{label, value}]` | One pill each for the PR, the ticket, live QA, CI and merge readiness. State them as they are: "CI: not run" rather than leaving the pill out. |
| `actions` | `[{when, title, text}]` | Every step only the user can take, in the order they need doing: fix a blocker, set secrets, apply for access, run a migration, merge. `when` is a short tag such as "Now", "Before release" or "Merge". |
| `changes` | `[{title, text}]` | What changed for the people using the product, two to six tiles. |
| `how_it_works` | `[string]` | The change traced end to end, one step per entry: what the user does, what each part of the system then does, where data is stored, and what the user sees. This is how the reader learns how the change works. Write the real path, including the checks and the failure behaviour. |
| `decisions` | `[{decision, why}]` | Every decision that shapes behaviour, especially the ones the user made. Leave out internal mechanics. |
| `verified` | `[string]` | What was proven and how: live, by tests, by review. |
| `not_verified` | `[string]` | Everything not proven. Include any Acceptance item not tested live, anything changed after the final live run, and checks that never ran. |
| `followups` | `[{title, text}]` | Work left for later, and costs that were accepted. |
| `links` | `[{label, url}]` | The PR and the ticket. Walkthrough videos from the final round are linked automatically. |

The briefing is done when:
- every step only the user can take is in `actions`;
- every Acceptance item appears in `verified` or `not_verified`;
- `how_it_works` covers the path from the user's first action to the result they see.

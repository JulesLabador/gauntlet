# Briefing

The briefing is the first thing the user reads when a run ends. It sits above the evidence on `index.html` and gives them a working understanding of the change before they open the proof. Write it for a reader who saw none of the session: plain, common words; short sentences; behaviour and outcomes, not files and functions. Name a file or command only when the user needs it to act.

Write it to `<evidence folder>/briefing.json` from `state.md`, `decisions.md`, `questions.md`, `qa.md` and the PR. Every key is optional except `summary`:

| Key | Shape | What goes in it |
|---|---|---|
| `summary` | string | Two or three sentences: what the change does for the user. |
| `status` | `[{label, value}]` | One pill each for the PR, the ticket, live QA, CI and merge readiness. State them as they are: "CI: not run" rather than leaving the pill out. |
| `feedback` | `[{date, asked, changed, proof}]` | One entry per **Late feedback** request (`delivery-rules.md`), newest first. `asked`: the request in one plain line. `changed`: what the product does now, then what it did before. `proof`: a list of the headings of the images that show it (`["Heading one", "Heading two"]`). |
| `pull_requests` | `[{title, url, base, code_lines, test_lines, acceptance, ci}]` | A stacked delivery only (`stacked.md`): each PR in merge order, with the Acceptance items it delivers. |
| `actions` | `[{when, title, text}]` | Every step only the user can take, in the order they need doing: fix a blocker, set secrets, apply for access, run a migration, merge. `when` is a short tag such as "Now", "Before release" or "Merge". |
| `changes` | `[{title, text}]` | What changed for the people using the product, two to six tiles. |
| `diagrams` | `[{title, caption, before, after}]` | One before-and-after data-flow diagram per flow or boundary the change moves: services as lanes, numbered arrows for what moves between them, and where data is stored. No cap; shown above `how_it_works`. See **Diagrams** below. |
| `how_it_works` | `[string]` | The change traced end to end, one step per entry: what the user does, what each part of the system then does, where data is stored, and what the user sees. This is how the reader learns how the change works. Write the real path, including the checks and the failure behaviour. |
| `schema_map` | `{caption, areas: [{name, tables}]}` | Every table in the database, grouped by area, with the tables this change adds, alters or drops highlighted. Required whenever `schema` is. See **Schema** below. |
| `schema` | `[{table, change, purpose, columns, rules}]` | Every table the change adds, alters or drops, column by column. Required whenever the diff has a migration. See **Schema** below. |
| `for_developers` | `[{title, text, files, attention, diagrams, code}]` | One card per thing an engineer touching this code next must know: the new pattern to copy (and the old one it replaces), new routes, helpers or components others will reuse, and every changed contract, URL format, schema or config. See **For developers** below. |
| `risks` | `[{title, text}]` | What could bite after merge: overlap with other open branches or PRs touching the same files (name them), browser, OS or platform limits, behaviour that ships knowingly imperfect, and anything that needs watching in production. Say who or what it affects and the mitigation. |
| `decisions` | `[{decision, why}]` | Every decision that shapes behaviour, especially the ones the user made. Leave out internal mechanics. |
| `verified` | `[string]` | What a person can now do or see, proven working. See **Verified, and not** below. |
| `verified_how` | string | One sentence on how the `verified` lines were proven, such as "Seen working on a running app; every screenshot is under Evidence." |
| `also_checked` | `[string]` | Checks with no screen, one short line each: tests, error logging, analytics events, the database migration, code review. Shown small under Verified as "Behind the scenes". |
| `not_verified` | `[string]` | What a person could still run into that nobody saw working. See **Verified, and not** below. |
| `followups` | `[{title, text, ticket, url}]` | Work left for later, and costs that were accepted. `ticket` is the tracker id the work is filed as (for example "ROM-2172") and `url` links to it; look up or file the ticket before writing the entry. An entry without `ticket` is marked "No ticket" on the page. Shown right under `actions`. |
| `links` | `[{label, url}]` | The PR, the ticket, and any spec or doc the reader needs. Shown as a row right under the status pills. The walkthrough videos from each surface's newest round are embedded as players in their own section right under the summary, automatically. |

## For developers

Write each card for an engineer who has never seen this part of the system: they scan the page, they do not read it. A card is one idea, shown, with a little text.

| Key | What goes in it |
| --- | --- |
| `title` | The idea in a few words: "How a rate's total is decided", not "The reader". |
| `text` | One or two sentences. Say what each named thing is the first time it appears ("Sabre is the supplier we get hotel prices from"). Put every function, field, column and file name in `backticks`; the page colors them. |
| `files` | The paths to open, as a list. They show as chips, so keep paths out of `text`. |
| `attention` | The one thing that will bite the next person, in a sentence. Shown as an amber "Watch out" strip. Leave it out when nothing will. |
| `diagrams` | One to three per card. Anything with a sequence, a rule or a list of fields goes here, not in `text`. |
| `code` | `{lang, title, text}`: a command or query to run, `lang` `sql` or `ts`. |

Diagram kinds:

- `{"kind": "flow", "title", "nodes": [{"label", "sub", "mark"}]}`: boxes joined by arrows, five or fewer, for where something happens or how data moves. `mark` is `new`, `changed` or `old`.
- `{"kind": "table", "title", "head": [..], "rows": [[..]], "highlight": [row index]}`: for a rule decided top to bottom ("first row that matches wins"), a list of changed fields, or real rows from the database. `highlight` marks the rows that are new or that matter most.
- `{"kind": "svg", "svg"}`: a drawn diagram, when neither fits.

A card whose `text` runs past two sentences is carrying a diagram: move the sequence, rule or list into one.

## Verified, and not

Write this section for someone deciding whether to trust the change, from the point of view of the people who use the product. The Evidence section below already lists every Acceptance item with its proof, so do not repeat them here.

- **`verified`**: a few lines (about four to eight), each one thing a person can now do or see, in their words, naming who: "An advisor can offer two to four options on a day and mark one as recommended." Group several Acceptance items into one line. No test names, round numbers, file paths, or the Acceptance item's own wording.
- **`verified_how`**: one plain sentence for all of them, so no line has to say it.
- **`also_checked`**: everything proven that has no screen, one short line each and no more than a sentence: "Backend and frontend tests pass (3,683 and 3,902).", "Every new action sends an analytics event; failures are logged with ids, no personal text.", "The database migration runs forward and back on a fresh database.", "Four code review rounds; every fix has a test that fails without it." Leave out counts nobody acts on.
- **`not_verified`**: the same plain voice. Lead with what a person could hit ("Photo upload was not tried; option photos showed as placeholders."). Put each gap with no screen in one short line, the way `also_checked` does. Name anything changed after the final live round, and say how it was checked instead.

## Diagrams

A diagram carries the flow; `how_it_works` adds the detail a picture can't. Every diagram is a **before and after**: write the two panels as separate SVGs in `before` and `after`, starting from the same point. The page sets them side by side under "Before" and "After" labels, so don't draw those labels or a dividing line yourself.

Draw each flow as a **data flow between services**, not as a list of what the user does. The reader must be able to see which services the change uses, what moves between them, and where each piece of data ends up:
- **One lane per service** the flow touches, named as the service: the browser, the frontend server, the API, each job or worker, the database, object storage, and every outside service (a model API, a mail provider, a payment provider). Read the code to list them; never guess one.
- **One numbered arrow per hop**, in order, labelled with what moves: "PUT the file bytes", "row: name, size, storage key", "booking as JSON". Say what the payload is, not the function that sends it.
- **Show where data is stored.** A write to the database and a write to object storage are separate arrows to separate lanes, each naming what is written. When large or sensitive data goes to one store and only a pointer to the other, both arrows say so.
- **Colour by change**: `ok` for a hop that is new or improved, `bad` for one that was wrong or is removed, plain for unchanged. A service the "before" flow never used gets a note on its lane ("not used").
- For something new, "before" is how the data moved without it, or the dead end it hit.

Draw one per flow the change adds or moves: the main flow, and each other trigger (a second entry point such as an inbound email or a scheduled job). Add a **boundary map** when the change moves work between places, for example what ran on the server before and what runs in the browser now.

Build each panel with `python3 ${CLAUDE_PLUGIN_ROOT}/skills/deliver/scripts/sequence_svg.py`: give it `{"lanes": [...], "steps": [{"from", "to", "label", "tone"}], "rows": N}` on stdin and it prints the `<svg>` string. Give both panels the same `rows` (the larger step count) so they line up. Keep to six lanes or fewer and about five words per label; split a flow that needs more.

**Say how to check it.** For every claim a diagram makes about where data lives ("bytes go to object storage, not the database"), put one `for_developers` entry titled "Where the data lives, and how to check it": a `flow` diagram of the services and stores, a `table` of what each store holds, and in `code` a command the reader can run to see it (the column types of the tables involved, and for one real record the size of its database row beside the size of its stored object). Run the command yourself during the final pass and put its result in the entry as a `table` diagram; if you could not run it for one path, say so there and in `not_verified`.

A panel you draw by hand (a boundary map) is an inline `<svg>` string with a `viewBox`, no fixed width or height, and no scripts or external references. The page scales each panel to half the content width, so draw it narrower than wide or keep the labels large, and give both panels the same `viewBox` so their boxes line up. Use the page's colour tokens so it reads in light and dark mode: `var(--card)` for box fills, `var(--line)` for borders and arrows, `currentColor` for text, `var(--ok)` for what improved and `var(--mark)` for what was wrong or removed. Keep labels to a few words per box, and give each diagram a one-line `caption` that says what to notice.

## Schema

Whenever the change adds, alters or drops a table, `schema` outlines it so the reader can judge the data model without opening a migration. One entry per table:
- `table`: its real name. `change`: `new`, `changed` or `dropped`.
- `purpose`: one or two sentences. What one row is, what creates it and what deletes it. For a new table, also why an existing table could not hold it: name the tables that were considered.
- `columns`: `[{name, type, null, note, change}]`. A new table lists every column. A changed table lists the columns that are new, altered or dropped, each with `change` set, plus the key columns needed to read them. `type` is the database type, `null` is true when the column allows null, and `note` says in plain words what it holds. When a column points at data kept elsewhere (a storage key for a file in object storage), the note says so.
- `rules`: one line each for the primary key, every unique rule and what it prevents, every foreign key with its ON DELETE rule, every check, and every index with the query it serves.

Above the per-table entries, `schema_map` shows where the change sits in the whole data model. List **every** table in the database after the migrations have run (from the schema file or `information_schema.tables`; count them and check the count matches), each in exactly one area. An area is a part of the product ("Clients", "Bookings", "Email and sync"), and tables that do similar jobs sit next to each other inside it, so a reader can see at a glance whether a new table has a near-twin. A table is a plain name, or `{name, change}` with `change` set to `new`, `changed` or `dropped`; the page draws new tables in green. Keep area names stable between runs: reuse the areas of the last briefing in the repo when there is one. The `caption` says in one line what to notice, including any existing table that looks like a new one and why it was not reused.

Read the columns from the migration and the schema file on the branch, never from memory, and check them against the real database after the migration has run (`\d <table>` in psql or the same from `information_schema`). A change with no migration has no `schema` key, and `for_developers` says "No schema change".

## Done

The briefing is done when:
- every step only the user can take is in `actions`;
- every Acceptance item is covered by a line in `verified` or `not_verified` (one line may cover several), and both read as what a person can do or see, with checks that have no screen in `also_checked`;
- `diagrams` holds a before-and-after data flow between services for the change's main flow and for each other trigger or boundary the change moves, with every service as a lane and every store's writes shown;
- `for_developers` says where the data lives and gives a command that shows it, with the result of running it;
- `schema_map` lists every table in the database, grouped by area, with every table from `schema` highlighted;
- `schema` has an entry for every table a migration in the diff adds, alters or drops, with every column of a new table and every key, cascade and index, checked against the migrated database;
- `how_it_works` covers the path from the user's first action to the result they see;
- `for_developers` names every new reusable piece and every changed contract, or the run changed none and the section says so;
- every `for_developers` card has at most two sentences of `text`, its files in `files`, and at least one diagram;
- `risks` names every open branch or PR found touching the same files, and every platform limit the run met.

# Spec explainer

One self-contained HTML page that teaches a reader the spec's decisions by picture: a diagram or mockup per decision, each with the reason under it. It is for the person who approves and later reviews the work; the spec stays the source of truth.

Start from `explainer-template.html` in this folder: copy it to `.context/grill/<feature>/explainer.html` and replace its placeholder sections. The page is dark mode: keep its CSS, its dark palette and its two-column layout: a sticky contents sidebar on the left (one link per section), the content on the right, and Before | After panels side by side inside sections. Restyle only the mockup classes (`.frame`, `.list`, `.row`, `.link`, `.toolbar`) to look like the product; the earlier mockups in `.context/grill/<feature>/` show its styling.

## Sections, in order

1. **At a glance**: one diagram of the whole design (what goes in, the parts, what comes out), with a one-line caption.
2. **Schema and architecture**: two diagrams of the system as it will be after this spec, built from the real code. Read the schema, routes and services on the branch the work builds on; never guess a table, column or file name.
   - **Schema**: every table the flow reads or writes, with its key columns. Mark new columns green (`--good`), removed ones red and struck through (`--bad`), and columns that stay but are no longer read or written gray. Draw every foreign key with its ON DELETE rule. Label what each table means in the design (for example "one item's mention of a person" vs "the person"). When the spec changes no stored data, skip this diagram and say so.
   - **Architecture**: the end-to-end path as lanes, one per trigger (for example "email arrives", "page loads", "advisor acts", "filing"). Each lane is a row of boxes with arrows through every route, service, job, model call and table it touches. Show what is written where, inside which transaction or lock, and the failure path. Name the real file or module in small text under each box, and outline new pieces green with a "NEW" tag.
   Keep labels from overlapping: boxes wide enough for their text, and at most about four short lines per box.
3. **UI architecture** (any spec that changes UI, on any platform: React, Next.js, SwiftUI, UIKit): two diagrams, built from the real code. `ui-architecture-example.html` in this folder is a worked example.
   - **The whole page or screen**: a tree of every section from the route or screen down to the leaf views, nested as they render (header above body, not inside it; the layout around everything). Each box names its real file and says where its data comes from: a server loader, a query hook, an observable model, a prop. Mark red a view that takes data it only passes on, logic in a route or view that belongs in a loader or model, and the same rule written in several places.
   - **The part being changed**: the same tree, Before | After, zoomed in to the sections the spec touches, with how data reaches each one. When there are two reasonable shapes, draw one panel per option, with its cost under it.
   Skip this section only when the spec changes no UI, and say so.
4. **Context**: the facts the decisions rest on, found while grilling (the current behaviour, the cases a design must cover), as a table or a before diagram.
5. **One section per Decision**, numbered and titled as in the spec, tagged `Decision N` (and `your pick` where the user overrode the recommendation). Each holds:
   - the picture that explains it: a Before | After diagram for a change in flow or behaviour, a worked example (code, a request and response, a decoded value) for a mechanism, a flowchart for a rule with outcomes;
   - a `.why` line: the reason from the spec, plus the cost when the decision has one.
   Related decisions may share a section, titled with both numbers.
6. **What users see**: Before | After mockups of every screen the spec changes, with each new control outlined (`.link.new`). Say which screens look unchanged.
7. **Rollout**: a timeline of this work and its related tickets, with what each one deletes or depends on.
8. **Out of scope**: a table of every Out of scope line and where it goes (a ticket, or "not planned").

## Drawing

- Diagrams are inline `<svg>` with a `viewBox` and no fixed width, text in the page font. Red (`--bad`) marks what was wrong or removed, green (`--good`) what improves.
- Color SVG only through the template's classes, never a hex `fill` or `stroke`: `box` (main node), `soft` (plain node), `new` (added, green outline), `gone` (removed, red dashed), `wire` (arrow, with `good` or `bad` for a colored path), and `dim`, `good`, `bad` on text. Unclassed text is light ink. A light hex such as `#fff` turns into a white block on the dark page.
- Mockups of the product use the product's own dark theme where it has one; otherwise the template's `--card`, `--soft` and `--line` colors.
- Each picture has a one-line `.caption` saying what to notice. Prose carries only what a picture can't.
- Mockups show real-looking content from the product's domain, never lorem ipsum.

## Done

The explainer is done when every Decision in the spec has a section with a picture and a reason, the Schema and architecture section shows every table the flow touches (or says no stored data changes) and every lane from trigger to result, the UI architecture section shows the whole page and the changed part (or says no UI changes), every screen the spec changes has a Before | After mockup, every Out of scope line is in the table, and the page is open in the browser.

# Spec explainer

One self-contained HTML page that teaches a reader the spec's decisions by picture: a diagram or mockup per decision, each with the reason under it. It is for the person who approves and later reviews the work; the spec stays the source of truth.

Start from `explainer-template.html` in this folder: copy it to `.context/grill/<feature>/explainer.html` and replace its placeholder sections. Keep its CSS and its two-column layout: a sticky contents sidebar on the left (one link per section), the content on the right, and Before | After panels side by side inside sections. Restyle only the mockup classes (`.frame`, `.list`, `.row`, `.link`, `.toolbar`) to look like the product; the earlier mockups in `.context/grill/<feature>/` show its styling.

## Sections, in order

1. **At a glance**: one diagram of the whole design (what goes in, the parts, what comes out), with a one-line caption.
2. **Context**: the facts the decisions rest on, found while grilling (the current behaviour, the cases a design must cover), as a table or a before diagram.
3. **One section per Decision**, numbered and titled as in the spec, tagged `Decision N` (and `your pick` where the user overrode the recommendation). Each holds:
   - the picture that explains it: a Before | After diagram for a change in flow or behaviour, a worked example (code, a request and response, a decoded value) for a mechanism, a flowchart for a rule with outcomes;
   - a `.why` line: the reason from the spec, plus the cost when the decision has one.
   Related decisions may share a section, titled with both numbers.
4. **What users see**: Before | After mockups of every screen the spec changes, with each new control outlined (`.link.new`). Say which screens look unchanged.
5. **Rollout**: a timeline of this work and its related tickets, with what each one deletes or depends on.
6. **Out of scope**: a table of every Out of scope line and where it goes (a ticket, or "not planned").

## Drawing

- Diagrams are inline `<svg>` with a `viewBox` and no fixed width, text in the page font. Red (`--bad`) marks what was wrong or removed, green (`--good`) what improves.
- Each picture has a one-line `.caption` saying what to notice. Prose carries only what a picture can't.
- Mockups show real-looking content from the product's domain, never lorem ipsum.

## Done

The explainer is done when every Decision in the spec has a section with a picture and a reason, every screen the spec changes has a Before | After mockup, every Out of scope line is in the table, and the page is open in the browser.

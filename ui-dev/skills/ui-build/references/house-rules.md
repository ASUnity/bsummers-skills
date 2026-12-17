# House rules

Standing UI rules, taken from about 250 corrections made while reviewing Claude-built screens on three projects (October to December 2026). Each rule is something Claude got wrong at least once and had to be told. Apply all of them by default, without being asked. A project's own DESIGN.md or decision records override a rule here when they disagree; say so in the hand-over.

Rule ids (A1, B3...) are stable: ui-check cites them, ui-learn adds to them.

## A. Clickable things look and act clickable

- **A1. One target per thing.** Anything that opens, selects or toggles something is one hit area over its whole visible shape: a whole table row, a whole card, a whole home tile, a whole disclosure header. Nested links and buttons inside keep their own action. Never only the title text.
- **A2. Every action looks like a control at rest.** A fill or a 1px border, padding, and a pointer cursor. Never bare or underlined text for an action. Small side actions can be small buttons, but they are still buttons.
- **A3. Hover changes colour or background clearly.** Never an underline alone ("a 90s hover state"). Use one hover treatment for links and one for rows across the project. Put hover styles inside `@media (hover: hover)` so they don't stick after a click or tap.
- **A4. Focus and press states.** Every control has a `:focus-visible` ring (never on mouse click), a pressed state, and a disabled look that still reads.
- **A5. Chips are not buttons.** Status pills, tags and counts never look pressable, and buttons never look like chips.
- **A6. Never white on white.** A clickable surface differs from what it sits on: a tint, a border or a shadow. Controls on a coloured bar are white or outlined, never a near-shade of the bar. Controls on photographs sit on a translucent ground (about 30 to 40% white or dark, with blur, no outline), checked on the darkest and lightest photo.
- **A7. Hit area equals the drawn area.** Clicking beside an image does nothing. Icons get at least a 24px target.
- **A8. Hover never opens, reveals or moves anything.** No hover-only buttons, labels or previews, and no hover-triggered scrolling. Click or keyboard does it. Images enlarge on click, with a zoom cursor.
- **A9. What opens also closes.** One click never both toggles a panel and navigates. A pin, tab or row clicked again closes what it opened.
- **A10. Every choice can be undone where it was made.** "None" is a valid choice. Picking one option never silently removes others.
- **A11. Key icon actions carry a word.** Undo, Remove and Edit have a text label, not an icon alone.
- **A12. Prevent rather than scold.** A control that depends on another is disabled until its prerequisite is set, with a short reason, instead of an error afterwards.

## B. Layout, separation and alignment

- **B1. Use the width.** Desktop work screens use a content width of about 1280 to 1440px (lists may go wider). Tables and previews fill it. No thin text columns, no character cap on working text, and no emails, dates or IDs wrapping while there is spare width.
- **B2. Separate, don't float.** Groups sit in containers with headers. Rows have visible boundaries (dividers or padding, about 12px vertical). Content shown inside a tinted card sits in its own inset panel (white or translucent, soft ring, rounded) with divided rows. Text placed straight onto a coloured tile looks unfinished.
- **B3. One left edge.** A heading, its body, its buttons and its meta lines share one left edge unless an indent means something. A miss of 1 to 4px is a bug: measure it, don't eyeball it.
- **B4. Centre rows.** A row that mixes a checkbox, icon, label and value is vertically centred. An icon aligns with the first line of its label.
- **B5. Space from the scale.** Use the project's spacing scale (4, 8, 12, 16, 24, 32px). Siblings get equal gaps. Gaps between sections are at least 1.5 times the gaps inside them. At least 12 to 16px between a control and the text above it, and 24px around photographs and large blocks. Nothing touches or nearly touches. A scroll area ends with breathing room.
- **B6. Sets match.** Cards in a set share size, padding, structure and height. One component has one size everywhere: in every row, skin and breakpoint. Secondary media is never larger than the primary media it sits under.
- **B7. One primary action.** Each view has one filled primary button, in a colour nothing else on the screen uses, placed right after the facts it acts on. Optional and navigation actions are outlined or text-weight and compact.
- **B8. Nothing covers anything.** Floating, sticky and fixed elements never cover content or a call to action at any width, and they reserve their own height. Never fix an overlap by nudging pixels; find a slot that is clear everywhere.
- **B9. Nothing shifts.** Switching tabs or toggling a filter never moves the content below. Header changes on scroll never shift layout.
- **B10. One header.** One header bar per page. The logo goes home. Page actions sit in a thin bar under the header. Secondary pages reuse the main pages' header, back control, spacing and footer.
- **B11. No scroll inside scroll.** Text panels don't scroll internally on desktop, and cards never contain their own scroll box. More than about eight options becomes a searchable multi-select.
- **B12. Corners agree.** A framed element has the same radius on every corner, and radii follow one scale by role.

## C. States

- **C1. Every screen has all its states.** Populated, longest and most (the worst real record), sparse (each optional field missing in turn), empty, loading, error and success. Build and look at each one before calling the screen done.
- **C2. Loading is calm and honest.**
  - One indicator per wait, never two spinners.
  - Placeholders mirror the final layout, and sections known to exist render disabled rather than vanishing.
  - Every image slot reserves its box with a tint or shimmer, then fades the image in. Nothing pops in from blank white.
  - No wait cursor, and no "13 seconds so far" counters.
  - A progress bar is timed from durations measured in the running app, never guessed or taken from a message. The typical job ends at about 85 to 92%. It never stalls, never shows 100% early, and fills to 100% over about half a second when done.
  - Add the loading state to every comparable action in the same change, not just the one named.
- **C3. Empty says why.** An empty list says why and how to widen it. A search page shows recent or suggested items before any query, and an empty search gives feedback. Never render a label with no value ("Dates ·"), an empty heading, an empty chip or an empty frame: leave it out.
- **C4. Errors in plain words.** Say what failed and what to do next, where the data belongs, never as a pop-up on page load. Technical detail goes behind a toggle. Never show raw codes ("ContainerNotFound", "Failed to fetch", "Error 500"). Validation turns red only after the first submit attempt, sits next to the field, lists each problem once, and scrolls to the first one.
- **C5. Every action shows its result where the user is looking.** A status change is acknowledged in place: a changed row, an Undo toast, or a move to a Done section. A row never vanishes silently. Save is truthful: enabled only with changes, reading "Saved" otherwise, and "Saved" appears only once the server accepts it.
- **C6. Notices leave.** Toasts dismiss themselves after about 4 seconds (errors after about 10), clear on navigation, have a close button, and never repeat themselves.
- **C7. Colour means consequence.** Red blocks the next step. Amber means worth a check. A green tick means done. Grey or neutral means optional or for information. Optional items never wear warning colours. Non-blocking warnings fold under one line with a count, duplicates group with a count, and blockers sit open at the top with how to fix each. One validation component, in one place.
- **C8. Steps unlock in order.** A step with no input yet is locked and points to what unlocks it. No step shows content that was never generated. In a flow over several items (a batch of records, a group), each item keeps its own step and status.
- **C9. Sensible open states.** Content to read or approve starts open, and secondary tools start closed. Of several collapsed items, open the first. Long lists grow with a plain "Show more" (and "Show fewer"), not a count in the label.

## D. Motion

- **D1. Calm, smooth, functional.** Expand and collapse animate height over about 300 to 450ms (longer for long distances, never a snap under 200ms) on an ease-out or ease-in-out curve. The content and borders below move with it, and opened content stays in view. Overlays ease in over 150 to 250ms. Nothing flashes or pops in one frame. Live previews are debounced and update in place.
- **D2. The user owns scrolling.** No auto-scroll or focus jump after an action, unless the action is "go to". A "go to" is one eased scroll that lands below any sticky header and briefly highlights its target. No wheel hijacking, no scroll smoothing, no holds. Scroll-linked effects follow scroll position, never timers.
- **D3. Reduced motion removes animation, never layout.**
- **D4. A feel change ships everywhere.** A motion or feel improvement goes to every breakpoint and every screen that shares the pattern in the same change.
- **D5. Restraint.** Animate only to show cause and effect. If Apple wouldn't ship it, leave it out.

## E. Words

- **E1. Plain user words.** Use the project glossary's terms, sentence case, and short labels with no explanatory tail. Headings are nouns, not questions. Avoid "AI" in user copy.
- **E2. No instruction paragraphs on work screens.** Explain through labels and layout. Put a rare explanation behind an info icon. Never invent guidance, policy or help text nobody asked for: propose it in the hand-over instead.
- **E3. Buttons name the outcome.** "Finish and transcribe", "Remove note" (not "Clear", which only empties). A confirmation names its exact effect: "Archive all 43 selected orders?".
- **E4. Labels match behaviour.** "Optional" means the form works without it. Mark required items in words ("Required", or "Always written" with a lock), never a red asterisk. Don't call an encouraged field optional.
- **E5. Say it once.** Each status appears once per level, no fact repeats between parent and child, there are no eyebrow labels above headings, and plurals are right ("1 experience", "2 experiences").
- **E6. No prototype talk in the product.** No "fake", "sample", "stored in this browser", "for illustrative purposes" or "TEMPORARY" on screen. A draft says it isn't final only through its draft marker (a corner ribbon and a faint watermark behind the content are fine). Simulation controls live in the Prototype menu. <!-- 2026-11-24: asked for the word "fake" to come off every screen; 2026-12-15: "with the effect of a watermark or red text etc making it clear this is not final" -->

## F. Data on screen

- **F1. Every value has a source.** Every field, limit, format, filter and threshold comes from the API, the source system, the brief or a decision record. Never invent a limit, format, cap or rule, and declare anything you had to assume. A missing value shows as missing; it's never defaulted. Placeholders are generic, never one sample record's data.
- **F2. Lists are built for volume.**
  - A list has a deliberate default sort tied to the task, and says what it is.
  - Past about 20 rows it gets search, filters and paging, with filters that combine.
  - A default filter is a visible, labelled chip that can be removed.
  - Columns fit their content, and each record shows its status.
  - A tool that creates records gives the user a "Your X" list to find, reopen and delete them.
- **F3. Images keep their frame.** Each slot has a fixed `aspect-ratio` with `object-fit: cover` and a focal point. Images are never stretched, blurred, letterboxed or sized by the source file. Test with portrait, panorama and people. Brand graphics are SVG or 2x.
- **F4. Numbers read cleanly.** Use tabular numerals in columns, one date format across the app, money and dates that never break across lines, and locale-aware formatting.

## G. Scope and consistency

- **G1. Build exactly what was asked, everywhere it applies.** "Move X" means remove it from the old place. "Minimise" means collapse, not delete. Never remove a control, option, filter or block as a side effect. Never add a visible feature, option, toggle, button or text nobody asked for. Offer your ideas as one-line suggestions, or build them on an experiment branch labelled as yours.
- **G2. Improve the thing named.** Asked to fix a progress bar, fix the bar; don't swap it for a timer. If the literal ask looks worse than an alternative, build the ask and show the alternative beside it.
- **G3. Fix the class, not the instance.** After any fix or correction, search every screen, sibling component, breakpoint, skin and surface (web page, PDF, email, preview) for the same pattern. Fix them all and list them.
- **G4. Reuse what exists.** Build from the project's existing components, spacing, radii and states. A new item type reuses the nearest existing card's layout. Equivalent flows get the same controls. Paired views offer the same actions. A preview renders the real page at real device sizes, never a second copy.
- **G5. Protect what was agreed.** Before changing a component, list its agreed behaviours (decision records, the last approved screenshot, things the user praised) and re-check every one afterwards. Never bring back something removed on purpose, and never undo something the user liked.
- **G6. Finished, not wireframe.** The first delivery looks designed: brand accent used beyond the logo, a clear focal element, a visible type scale, the width used. "Make it look better" must be visibly better side by side.
- **G7. Know the devices.** Staff tools (internal work screens used at a desk) are desktop only: check 1366×768 and 1920×1080 and don't spend time on phones or tablets. Customer-facing pages are desktop-first and must also work at 390px. A portrait tablet is a big phone.

## H. Look and feel

What "looks great" means here. Sections A to G stop the faults; this section sets the aim. The `ui-polish` skill works from it.

- **H1. The aim.** The calm, precise look of a top product team's UI (Meta's product UI and Apple were the references), in the product's brand colour. A top UX designer would be proud of it, and nobody could tell it was a draft except for the marker. <!-- 2026-10, 2026-12-03: "the calm, precise look of Meta's product UI"; "make it look like apple made it" -->
- **H2. Brand colour does the work.** The brand's main colour (taken from the project's tokens) for the masthead, headings, key text and primary actions. Colour beyond that carries meaning: status (C7), or flat, familiar tints that tell sets apart (green, blue, yellow, red). No gradients, stripes or glows, and no glass panels or bars (the blurred ground behind controls on a photograph, A6, is the one exception). <!-- 2026-12-03: "needs more text [in the brand colour]"; 2026-12-16: "should not have gradient or the top border ... more common happy colors" -->
- **H3. Quiet depth.** White panels with a soft ring or shadow on a quiet page, one elevation style per surface, and photographs sharp, never blurred. <!-- "none of the pics should have any blur and be as hd as possible" -->
- **H4. One focal point and a visible type scale.** Each screen leads with one thing: page title, then section, row title and metadata in clearly different sizes and weights. Key facts are bold; metadata is quieter but never below AA contrast.
- **H5. Compact, never cramped.** Staff screens are dense enough to scan, tight inside a group and generous between groups. When space is short, shrink spacing before text, and never grow fine print. <!-- "I like the shrinks you did but not the growths" -->
- **H6. Consistency is the polish.** The same spacing, border colour, corner radius and padding for the same kind of element everywhere. <!-- style brief, Oct 2026 -->
- **H7. Minimal means fewer things, not paler things.** Cut what doesn't help the task: instructions, eyebrows, repeated facts, unused options. What remains is confident, with full-strength text and clear containers. <!-- "it should be as minimalist as possible"; "make use of headers and boxes or containers or colors even if subtle" -->
- **H8. Quiet status.** Status chips have pastel grounds and written labels. They inform without shouting.
- **H9. Motion finishes it.** Every change of state (expand, open, load complete, a row moving to Done) has a short, smooth, restrained transition (D1 to D5), built with the `animate` skill. <!-- "using top tier animations styling, accent colors and arrangement" -->

# Design decisions

Why the steering committee update is built the way it is. Each entry is a choice between real
alternatives.

1. **The team owns the plan; a refresh only ticks it.** Kept from the old skill. Refreshes that
   rebuilt the structure from Linear titles dropped agreed items and reworded them, and the client
   relies on the update keeping its shape from week to week. Linear issues are mapped to client-facing
   sub-tasks; a new or changed item is proposed in the grilling and never applied silently.

2. **The plan carries real dates, and a moved date keeps its old dates and the reason.** The old
   timeline needed a relative-week table in a Linear document, and without one it showed no
   timeline at all. The plan the client is given has calendar dates; recording each move with
   its reason is what lets the History tab show slippage honestly.

3. **Git is the store, not a database.** The pages are static files on Folio and cannot read a
   database while open; the data is a few small files. Git gives the history, review in pull
   requests, and the same copy on every machine. Published updates are written once and never
   changed, as before.

4. **The data lives in the project's repository; the plugin holds none.** Any of the team can run
   the update from the project they are working in, and the skills repository is public. The
   project's client can read its repository, so nothing goes in the data that the client should
   not see: the internal page differs only in Linear links, reasons for manual statuses, and drafts.

5. **The decision record is part of this plugin and lives beside the project's other records.**
   Client decisions are made and reported through the steering committee, and the page is where the
   client reads them. One CSV register, like the design decision register, filters well and stays
   reviewable. A decision is never deleted; a reversed one is marked `reopened` and replaced by a new
   row. The record holds decisions to account, because decisions that were reversed after the
   work was built, and decisions made by someone other than the agreed owner, have cost delivery
   time that looked like slow development: each row names one owner and who decided, and a
   reversal records who asked, when and the extra days it caused, totalled on the page. Extra work
   is counted in days, not money, because the client can read the record. An open decision may
   have no options yet: a steering committee usually agrees which decisions
   are due, and when, before anyone has set out the options, so the old tool's rule that every open
   decision lists its options is dropped and the page says they are not set out yet.

6. **Two pages from one build: internal and client.** The separation is about timing and
   traceability, not secrecy, since the client can read the repository (4). The client page is built
   only from a published update, so an unapproved draft never reaches the client; and it leaves out
   issue IDs, Linear addresses and the reasons for hand-set statuses, which are working notes for
   the team rather than secrets. The internal page says "Internal" so it is never screen-shared by
   mistake.

7. **The skill reads Linear, the main branch and the meetings.** Linear sets the ticks. The main
   branch and the meeting transcripts only supply candidates for the grilling (finished work,
   decisions, dates, blockers), because they are evidence, not status. Feature branches are not
   read: they are split across people and misled past refreshes.

8. **Waiting on the client is shown once, on the deliverable it waits for.** Waiting on the client's
   teams has been the most common blocker. A client blocker names the client deliverable, what it
   holds up and since when, so the page says "Blocking us for 3 weeks, holding up X" on that
   deliverable instead of listing it twice as both a blocker and client work.

9. **Delivered through Folio and Unity OS.** Unity OS shows a Folio page to the client as a
   deliverable on their service, with its own version history. Until Folio deliverables reach Unity
   OS in production, the client page is shared as a Folio link that sends each reader a code by
   email.

10. **No third-party chart library.** The Gantt chart is plain HTML and CSS, as the old research
    recommended: a few dozen bars against week columns, read-only, with every date repeated as text.
    The page is one self-contained file with no build step, so Folio can host it as it is.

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
   its reason is what lets the Timeline show slippage honestly.

3. **Git is the store, not a database.** The pages are static files on Folio and cannot read a
   database while open; the data is a few small files. Git gives the history, review in pull
   requests, and the same copy on every machine. Published updates are written once and never
   changed, as before.

4. **The data lives in the project's repository; the plugin holds none.** Any of the team can run
   the update from the project they are working in, and the skills repository is public. The
   project's client can read its repository, so nothing goes in the data that the client should
   not see: the internal page differs only in Linear links, reasons for manual statuses, the CDRs'
   tracker issues and DDR ids, and drafts.

5. **Client decisions and key dates live in the mattpocock-skills registers; this tool only reads
   them.** The client decision register (`docs/cdr/register.csv`, format in `CDR-FORMAT.md`) and the
   key dates register (`docs/cdr/key_dates.csv`, format in `KEY-DATES-FORMAT.md`), both under
   mattpocock-skills' `design-decision`, are written by other skills where the project keeps
   its records, so there is one writer and nothing to reconcile. Each week the agent fetches them from
   there and passes them to `progress-updates records`, which checks them against their
   formats and keeps a snapshot in the update, with the production build state of each DDR a CDR
   names. The tool never writes a register and needs no git, and the snapshot is frozen with the
   update, so a past update shows the decisions as they stood. This replaces the tool's own
   decision record: the registers are design records, not build plans, so they carry no rework
   estimate in days.

6. **The client's pages and the internal page come from one build.** The separation is about timing and
   traceability, not secrecy, since the client can read the repository (4). The client page is built
   only from a published update, so an unapproved draft never reaches the client; and it leaves out
   issue IDs, Linear addresses, the reasons for hand-set statuses and the CDRs' tracker issues and
   DDR ids, which are working notes for the team rather than secrets. The internal page says "Internal" so it is never screen-shared by
   mistake.

7. **The skill reads Linear, the main and test branches and the meetings.** Linear sets the ticks. The main
   branch and the meeting transcripts only supply candidates for the grilling (finished work,
   decisions, dates, blockers), because they are evidence, not status. Feature branches are not
   read: they are split across people and misled past refreshes.

8. **Waiting on the client is shown once, on the deliverable it waits for.** Waiting on the client's
   teams has been the most common blocker. A client blocker names the client deliverable, what it
   holds up and since when. The page asks for it once, as "Needed now", at the
   top of the list of what the client owes, and leaves the deliverable out of the rest of that list.

9. **Delivered through Folio and Unity OS.** Unity OS shows a Folio page to the client as a
   deliverable on their service, with its own version history. It goes there through Unity OS's MCP
   where that is connected and through its portal otherwise; a Folio link that sends each reader a
   code by email is only for a client who has no Unity OS service.

10. **No third-party chart library.** The Gantt chart is plain HTML and CSS, as the old research
    recommended: a few dozen bars against week columns, read-only, with every date repeated as text.
    The page is one self-contained file with no build step, so Folio can host it as it is.

11. **Leave is asked in the weekly grilling and kept in the update.** It is the one thing on the
    pages that people would enter themselves, and the grilling already asks about what the sources
    cannot show. Kept in the update, it is frozen with each publication like the rest, and `start`
    carries forward leave that has not ended. Clashes with reviews and decisions are found by
    matching names with the registers' reviewers and deciders.

12. **Updated once a week, by a person.** The page matches the weekly client meeting. A daily or
    automatic refresh was considered and turned down: left alone the agent can get a status wrong,
    and answering its questions every day would cost about half an hour a day. Because the link can
    be opened at any time in between, the page says at the top when it was last updated and how long
    ago that was.

13. **A presentation in five steps, in the order a steering committee takes them.** Summary (how is it
    going), Timeline (when), Progress (what has been done), Risks (what could go wrong), Decisions and
    actions (what do you need from us). Each is one item on the meeting's agenda, and the asks come
    last so the meeting ends on them. Back and Next stay in one place, and the arrow keys work, because
    someone is presenting it. The first version followed the spec's two pages, and its delivery page
    ran to eighteen screens in Unity OS's frame; on 23 December the team asked for the Gantt chart to
    stand alone and for more room. The chart starts with review dates, decision points, handovers and leave
    so the client can see upcoming commitments before the detailed plan. Decisions due on one day
    share a mark and count. Selecting the mark clears any filters that could hide a decision.

14. **Past updates is an archive in the header, not a step.** Nobody presents the history. Each week's
    presentation is kept whole, from its frozen file, and opens in the same page with its own steps, so
    the client keeps one link and what they see of a past week is what they were shown. Folio and Unity
    OS keep versions of a page, but the client cannot open an old one there. A week adds about 50 KB.
    It is drawn with today's design; only what it says is frozen.

15. **The brief is a separate file, not a setting.** It is for a reader who should not open the rest.
    Hiding steps would leave everything readable in the page's source, so the brief is built with only
    the data it shows. Its own renderer follows the original delivery plan. Stage boxes show status
    and counts, and open to their steps' names: one stage, a phase, or the whole plan. Opening details keeps the stage headings aligned,
    the text at reading size and the client requests in place. Scroll for longer lists. Only on paper,
    fully opened phases can run down columns so the plan fits on one landscape A4 sheet.
    The client page's header also opens it, over the whole window and apart from the steps, so whoever is
    presenting has it to hand. The link points one way: the separate file never leads to the presentation.

16. **Export uses the browser's own printing, with ready-made PDFs beside it.** No library is needed and
    the text stays selectable. Unity OS's frame does not allow printing or downloads, so the button
    says to open the page full screen there, and `build --pdf` makes the files for whoever sends them.

17. **On track, at risk or off track is the team's to say.** Steering committees expect it, but a
    colour worked out from late dates would be wrong as often as right. It is optional, needs a reason,
    and is asked again each week.

18. **Stage cards line up and stay compact.** Every phase uses the same columns, chosen to give the fewest rows,
    so cards line up down the page. Cards in a row share one height, but a card's list ends with its last
    step. Measure the section before and after any redesign: it may not get taller. Rows instead of cards
    were tried on 24 December and read as loose text without the cards' borders and banding.

19. **Distinguish revisions from changes after agreement.** The team sees one revision for every
    replacement in the register. Client totals match the history they can read, excluding drafts of
    questions they never received. A revised deadline for an open question leaves the count of
    changes after agreement untouched. This keeps the full count without implying that the client
    reversed a decision.

21. **What a rule cannot judge is asked, not refused.** `check` lists hand-set statuses nobody has touched
    since the last update, milestones whose date has come, milestones and deliverables that moved, a draft more than
    six days old, other trackers' ticket numbers and amounts of money, for the person running it to confirm. Refusing them would block a real "COVID-19" or a finance project; saying nothing let last
    week's statuses go out as this week's.

20. **Compare progress beside the report.** Each archive row shows the number of steps complete,
    the size of the plan at that time, the percentage and the change in completed steps. This keeps
    multiple reports in one week visible and avoids drawing empty weeks before the first report.

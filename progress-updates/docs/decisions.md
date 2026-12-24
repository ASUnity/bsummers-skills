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

13. **One tab for each question a reader brings.** Summary (how is it going), Timeline (when), Plan
    (what is being done), Decisions and actions (what do you need from us), Risks, History. The first
    version followed the spec's two pages, and its delivery page ran to eighteen screens in Unity OS's
    frame; on 23 December the team asked for the Gantt chart to have a tab of its own and for more
    room. On the chart, dates that several decisions share take one mark with a count, because a line
    each took more height than every stage of the plan.

14. **One link, with every past week inside it.** The client keeps one address for the whole project.
    Folio and Unity OS keep versions of a page, but the client cannot open an old one there, so the
    page carries each published update's own data and draws it again on request. About 50 KB a week, it
    stays well inside what Folio accepts for a project of a year. A past week is built from its frozen
    file, so it shows what was said then, not what is known now.

15. **The summary page is a separate file, not a setting.** It is for a reader who should not open the
    rest. Hiding tabs would leave everything readable in the page's source, so the page is built with
    only the data it shows. It is the same Summary tab, so there is one design to keep.

16. **Export uses the browser's own printing, with ready-made PDFs beside it.** No library is needed and
    the text stays selectable. Unity OS's frame does not allow printing or downloads, so the button
    says to open the page full screen there, and `build --pdf` makes the files for whoever sends them.

17. **On track, at risk or off track is the team's to say.** Steering committees expect it, but a
    colour worked out from late dates would be wrong as often as right. It is optional, needs a reason,
    and is asked again each week.

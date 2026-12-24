# progress-updates

A project's steering committee update, kept as data in the project's own repository and built into
pages: one for the client, a one-screen brief, and one for the team. Before each steering committee, someone asks
the agent for the update. It reads Linear, the project's main branch and the meetings since the
last update, works out where the agreed plan stands, grills the person running it on anything
unclear and on how to present it, then builds the pages. Publishing freezes that week's update, so
the next one can show what moved.

It replaces the local Progress Updates app, which ran on one laptop and showed one screen. The
skill's core is unchanged: the team owns the plan's shape and wording, and a refresh only ticks it.

## The page

A presentation of where the project stands, on one link for the whole project. It is talked through in
five steps, with Back and Next always in the same place (the left and right arrow keys work too), and
it ends on what the client is asked for.

| Step | Answers | Shows |
| --- | --- | --- |
| Summary | How is it going? | The headline, the team's verdict when it gives one, the week, stages complete, the next milestone and decisions needed; a row per phase; what changed since the last update; what comes next, beside what we need from the client in a calm blue |
| Timeline | When? | A weekly Gantt starting with delivery and review dates, decision deadlines, handovers and leave clashes. Milestones and phases follow. A line marks the reporting date. The tables show the dates first agreed, how far they moved and any recorded reason. |
| Progress | What has been done? | Every stage as a compact card tinted by its state (green complete, amber in progress, red blocked, grey not started), opening to its ticked steps, one at a time or all together with "Show every step". Then what each side hands over |
| Risks | What could go wrong? | Our own blockers, then the risks and what we are doing about them. Left out when there are none |
| Decisions and actions | What do you need from us? | Open, due within two weeks, decided, and changed after deciding. Filter the register by decider or milestone. Open questions show their options, recommendation and deadline. Decided records show the choice, reason, author, evidence, build status and history. A shortcut leads to the client's other actions. |

**Past updates**, in the header, is the archive and not a step: every week's presentation saved whole.
Opening one gives that week's own steps, dates and decisions as they were given. It also shows the completed steps and total for each report, with a bar and a percentage. Two reports in one week each have their own row.

**Export as PDF** saves the summary, or the whole update, whatever is filtered or folded on screen. A
frame that blocks printing, such as Unity OS's, says to open the page full screen first.

Every status is written in words as well as its colour.

- The **client** page shows the latest published update. Issue IDs, Linear links and the reasons a
  status was set by hand are left out of the page and its data.
- The **brief** is a one-page delivery plan. It is a file of its own, to send to someone who needs nothing else,
  and the client page's header has a **One-page version** button that opens the same page over the presentation. Each phase groups small boxes showing each stage's
  name, status and completed step count. A box, a phase or the whole plan opens to its steps, made smaller so that
  it still fits the window. It lists up to four client requests, and holds none of the presentation's other data.
- The **internal** page shows this week's draft, links every step to its Linear issues, and says why
  any status was set by hand.

## How it works

```text
project repository
└── docs/progress/            plan.json, updates/   (the data contract; decisions and key dates are read from docs/cdr/)
        │
        │  the skill: read Linear, main and meetings → tick → grill → write
        ▼
progress-updates check │ start │ records │ tick │ moved │ build │ publish        (app/, Python)
        │
        ▼
<id>-client.html, <id>-brief.html, <id>-internal.html → Folio → Unity OS (client portal)
```

- [`docs/data-contract.md`](docs/data-contract.md) defines every file and how each status is
  worked out.
- [`skills/progress-updates/SKILL.md`](skills/progress-updates/SKILL.md) is what the agent follows.
- [`docs/decisions.md`](docs/decisions.md) records why it is built this way.

## Set up

**Once per machine**

| Needed | For |
| --- | --- |
| This plugin, and mattpocock-skills beside it | The skill, and the way it asks its questions |
| [uv](https://docs.astral.sh/uv/) and Python 3.13 | Running the app, which has no dependencies |
| The Unity Credentials plugin | Unity's brand fonts, which are licensed and never kept here |
| Google Chrome or Microsoft Edge | PDFs only |
| Connectors, signed in | Only for what a project uses: Linear for the ticks, Microsoft 365 or Notion for meetings and email, Folio to put the page online |

**Once per project:** ask the agent to "set up progress updates for this project". It asks where the plan, work, meetings
and emails are, proposes the plan for you to correct, and writes the project's folder. Nothing is filled in by hand.

**Every week:** ask it to "prepare this week's progress update". It reads the project's sources, asks one round of
questions, builds the pages and shows you a preview. Say yes, and it publishes, makes the PDFs and uploads them.

No source is required. A project with no Linear, no code or no recorded meetings is simply asked more.

## Development

From `app/`:

```
uv run python -m unittest discover -s tests
uv tool run ruff check progress_updates tests
uv tool run ty check --extra-search-path tests progress_updates tests
```

The tests use a made-up project (`tests/fixture.py`) and need no network. Check a change to the page
in a browser at 1140 wide (Unity OS's frame), 1440, 1920 and 390, on every page and step, with every
stage open, and in the printed PDF.

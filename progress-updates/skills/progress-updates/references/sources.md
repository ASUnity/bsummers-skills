# Reading the sources

Read only the sources listed in the project's `sources.md`, within the scope given there.
For `ask`, ask the person running the update instead of searching. Skip `none` and unlisted sources.
The examples below describe how to read a source once it is in scope. **None of them is required.** The grilling alone can fill an update: each
source only means the person running it is asked less and reminded of more.

| Source | Gives | Without it |
| --- | --- | --- |
| Linear | The ticks, worked out from issue states | Every status is asked in the grilling and kept as an override. Another tracker (Jira, Azure DevOps, Planner, a spreadsheet) is read as evidence for those answers |
| The project's repository | What was merged, deployed or is being tested | Skipped |
| The decision, key date and design registers | Client decisions, what the client will be shown and when, what is built | `--no-cdr`, `--no-key-dates`, `--no-ddr`; the page leaves those parts out |
| Meetings | Decisions, actions, dates that moved, blockers | Ask what was agreed since the last update |
| Email and chat with the client | The same, when it was settled in writing | Ask |
| Documents: the steering deck, the engagement letter, a plan | The agreed plan at Setup, and changes to it | Ask |

A source that exists but cannot be reached (a transcript the connector refuses, a repository that is not
on this machine, a connector not signed in) is skipped too: carry on with the rest, and in the grilling
name each one not read and why, so the user can supply it or accept the gap. Linear sets the ticks.
Everything else only produces candidate items for the grilling; nothing from it reaches the page until
the user confirms it.

"Since the last update" means since `generated_at` in the latest file in `updates/published/`: when its
sources were last read, so nothing falls between two updates.

## Linear

Through the Linear MCP, whose tool names change, so read its list and use what does each of these:

- The project, with its milestones and documents, for milestone target dates and any risks document.
- Every issue in the project, archived ones included, with each state's **type**, to the last page.
  Finished issues get archived, and the plan still points at them. A default listing may leave out
  archived issues and give only the state's display name, which `tick` must not be given.
  Read large results from the saved file with a short script; never guess at what was not read.
- One by one, with relations: any issue labelled as a dependency or decision, and any issue the plan
  names that the listing did not return. One Linear cannot find, or shows as trashed, has been deleted:
  give it to `tick` as `deleted`, and `tick` names it for the grilling.
- Every open issue labelled as a decision, a dependency or waiting on a person is a candidate for the
  grilling: a client decision the register lacks (for the user to record with `design-decision`), a
  blocker or a question for the client. Propose each one.

The state type (`completed`, `started`, `unstarted`, `backlog`, `triage`, `canceled`, `duplicate`,
or `deleted` for an issue Linear no longer has) is what `tick` takes, not the state's display name.
Open issues the plan does not name are proposed in the grilling: they belong to an existing sub-task,
a new one, or nowhere on the page. Propose only those created or changed since the last update,
grouped by subject, one line a group; the first update proposes them all, grouped the same way.

If the project uses Linear and it cannot be read, say so and stop, unless the user chooses to set the
statuses by hand this week. Never tick from an older update.

## The code

Read the default branch of the project's repository, and its test branch (such as `staging`) where it
has one. Feature branches are split across people and have misled past updates, so work that sits
only on one, a design review for example, is something to ask about in the grilling.

```
git -C <repo> fetch --quiet origin
git -C <repo> log origin/<default branch> --first-parent --since=<last generated_at> --format="%ad %s" --date=short
git -C <repo> log origin/<default branch>..origin/<test branch> --first-parent --format="%ad %s" --date=short
```

The second lists what is built and being tested but not live. Say it in those words, and never as
finished.

Look for finished work a sub-task describes, releases and deployments, and anything that suggests a
Linear state is stale. A merge is evidence for the grilling, not a tick.

## Meetings

Read the meetings with the client since the last update, and the team's own stand-ups if they record
decisions:

- **Teams transcripts**, through the Microsoft 365 connector: `outlook_calendar_search` with query
  `*` over the date range, picking the project's meetings from the results (a query by client name can
  return nothing), then `read_resource` on each event's URI to get its
  `meetingTranscriptUrl` (the search result does not carry it), then `read_resource` on that link
  with `brief: true`. For a recurring meeting, add the occurrence's `start` and `end` to the link so
  it returns that meeting's transcript. A meeting hosted in the client's tenant often refuses its
  transcript (an HTTP 403): list it as not read, as above.
- **Notion meeting notes**, through Notion search, for meetings recorded there.

Look for decisions the client made or deferred, actions either side took on, dates that moved, and
anything blocking. Give the meeting and date with a short paraphrase so the user can check it.
Keep private remarks and guest details out of the questions and the page.

If meetings are not transcribed, or a transcript cannot be read, ask for any notes, and otherwise what
was agreed since the last update. Never treat a meeting without a transcript as one where nothing was decided.

## Email and chat

Clients often decide things in writing. Through the Microsoft 365 connector, or whichever the team uses
(Slack, Google), read what was sent since the last update in the chats and channels `sources.md` names, and emails
with the people it names. Never search every chat for the client's name: that brings in private messages and other
clients' work. If something seems to be missing, ask. Look for the same things as in the meetings, and propose
each find with who said it and when. A decision made by email is recorded with the email's subject and date.

**Nothing is copied from a message onto the page.** The team's own chats are only a reason to ask a question. Write what the
user confirms in plain words of your own, leaving out who said it, opinions about people, fees, staffing, health and
any guest's details.

## Anything else

`sources.md` can name any other place worth reading: a SharePoint or Notion page, a shared spreadsheet, a
risk log. Read it the same way, as evidence for the grilling.

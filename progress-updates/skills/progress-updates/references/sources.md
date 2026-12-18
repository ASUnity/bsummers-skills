# Reading the sources

Read every source the project has before the grilling: always Linear, and the code and the meetings
where there are any (a project with no repository, or no recorded meetings, skips that source and says
so in the grilling). Linear sets the ticks. The code and the meetings only produce
candidate items for the grilling; nothing from them reaches the page until the user confirms it.

"Since the last update" means since the `as_of` date of the latest file in `updates/published/`.

## Linear

Through the Linear MCP:

- `get_project` with milestones and documents, for milestone target dates and any risks document.
- `list_issues` for the project with `includeArchived: true` and `fields` including `statusType`,
  every page until `hasNextPage` is false. Finished issues get archived, and the plan still points at
  them. The default response gives only the state's display name, which `tick` must not be given.
  Read large results from the saved file with a short script; never guess at what was not read.
- `get_issue` with relations for any issue labelled as a dependency or decision, and for any issue
  the plan names that the list did not return.
- Every open issue labelled as a decision, a dependency or waiting on a person is a candidate for the
  grilling: a client decision the register lacks (for the user to record with `design-decision`), a
  blocker or a question for the client. Propose each one.

The state type (`completed`, `started`, `unstarted`, `backlog`, `triage`, `canceled`, `duplicate`)
is what `tick` takes, not the state's display name. Open issues the plan does not name are proposed
in the grilling: they belong to an existing sub-task, a new one, or nowhere on the page.

If Linear cannot be read, stop and report the error. Never tick from an older update.

## The code

Read only the default branch of the project's repository. Feature branches are split across people
and have misled past updates.

```
git -C <repo> fetch --quiet origin
git -C <repo> log origin/<default branch> --first-parent --since=<last as_of> --format="%ad %s" --date=short
```

Look for finished work a sub-task describes, releases and deployments, and anything that suggests a
Linear state is stale. A merge is evidence for the grilling, not a tick.

## Meetings

Read the meetings with the client since the last update, and the team's own stand-ups if they record
decisions:

- **Teams transcripts**, through the Microsoft 365 connector: `outlook_calendar_search` for the
  project's meetings in the date range, then `read_resource` on each event's URI to get its
  `meetingTranscriptUrl` (the search result does not carry it), then `read_resource` on that link
  with `brief: true`. For a recurring meeting, add the occurrence's `start` and `end` to the link so
  it returns that meeting's transcript.
- **Notion meeting notes**, through Notion search, for meetings recorded there.

Look for decisions the client made or deferred, actions either side took on, dates that moved, and
anything blocking. Quote the line and the meeting when proposing it in the grilling, so the user can
check it.

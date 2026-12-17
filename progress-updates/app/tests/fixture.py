"""A made-up project for the tests: Harbour & Vale Hotels' booking assistant.

`make_folder` writes a valid progress folder with two published updates and a draft, so each test
can break one thing and check that it is caught.
"""

from __future__ import annotations

import csv
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from progress_updates.model import DECISION_COLUMNS

PROJECT: dict[str, Any] = {
    "schema_version": 2,
    "id": "booking-assistant",
    "name": "Booking assistant",
    "client": "Harbour & Vale",
    "start": "2027-01-04",
    "end": "2027-04-30",
    "linear_workspace_url": "https://linear.app/example-workspace",
    "linear_project_url": "https://linear.app/example-workspace/project/booking-assistant",
}

PLAN: dict[str, Any] = {
    "schema_version": 2,
    "groups": [
        {"id": "data", "name": "Data", "tasks": [
            {"id": "map-booking-data", "name": "Map booking data", "start": "2027-01-04",
             "end": "2027-01-29", "subtasks": [
                 {"id": "list-sources", "name": "List every booking source", "issues": ["BA-1"]},
                 {"id": "field-map", "name": "Map each field the assistant needs", "issues": ["BA-2", "BA-3"]},
             ]},
        ]},
        {"id": "assistant", "name": "Assistant", "tasks": [
            {"id": "answer-engine", "name": "Answer engine", "start": "2027-01-18", "end": "2027-03-12",
             "subtasks": [
                 {"id": "answer-rules", "name": "Agree what the assistant may answer", "issues": ["BA-4"]},
                 {"id": "answer-tests", "name": "Test answers against past enquiries", "issues": ["BA-5"]},
             ]},
            {"id": "staff-screen", "name": "Staff screen", "start": "2027-02-15", "end": "2027-04-09",
             "subtasks": [
                 {"id": "first-designs", "name": "First screen designs", "issues": []},
             ]},
        ]},
    ],
    "milestones": [
        {"id": "release-1", "name": "Release 1", "detail": "Answer engine", "date": "2027-03-15",
         "when": "Mid-March"},
        {"id": "handover", "name": "Handover", "date": "2027-04-30"},
    ],
    "deliverables": [
        {"id": "data-map", "name": "Booking data map", "from": "unity", "due": "2027-01-29",
         "task": "map-booking-data", "issues": ["BA-2", "BA-3"]},
        {"id": "test-accounts", "name": "Test accounts for the booking system", "from": "client",
         "owner": "IT team", "due": "2027-01-15", "issues": []},
        {"id": "testers-named", "name": "Early testers named", "from": "client", "owner": "Team leads",
         "due": "2027-02-05", "issues": []},
    ],
}

DECISIONS: list[dict[str, str]] = [
    {"id": "CDR-1", "status": "decided", "title": "Which booking details the assistant may show",
     "decision_owner": "Head of guest services", "consulted": "Data protection lead",
     "needed_by": "2027-01-15",
     "unlocks": "The answer rules", "options": "", "decision": "Dates, rooms and prices only.",
     "decided_on": "2027-01-12", "decided_by": "Head of guest services", "locks_at": "release-1",
     "reopen_if": "A regulator asks for a change", "source": "Steering committee, 12 Jan 2027",
     "supersedes": "", "requested_by": "", "requested_on": "", "rework_days": ""},
    {"id": "CDR-2", "status": "open", "title": "Whether staff can edit an answer before it is sent",
     "decision_owner": "Operations director", "consulted": "", "needed_by": "2027-02-12",
     "unlocks": "The staff screen design", "options": "Always;Only for complaints;Never",
     "decision": "", "decided_on": "", "decided_by": "", "locks_at": "", "reopen_if": "",
     "source": "Design workshop, 20 Jan 2027", "supersedes": "",
     "requested_by": "", "requested_on": "", "rework_days": ""},
]

# A change to CDR-1, asked for after Release 1 fixed it: CDR-1 is reopened and CDR-3 replaces it.
REVERSAL: list[dict[str, str]] = [
    DECISIONS[0] | {"status": "reopened"},
    DECISIONS[1],
    DECISIONS[0] | {"id": "CDR-3", "status": "decided", "decision": "Dates, rooms, prices and transfers.",
                    "decided_on": "2027-03-19", "decided_by": "Operations director", "locks_at": "",
                    "source": "Email from the operations director, 19 Mar 2027", "supersedes": "CDR-1",
                    "requested_by": "Operations director", "requested_on": "2027-03-18", "rework_days": "4.5"},
]

FIRST: dict[str, Any] = {
    "schema_version": 2, "kind": "progress-update", "state": "published",
    "as_of": "2027-01-08", "generated_at": "2027-01-08T09:00:00Z",
    "published_at": "2027-01-08T15:00:00Z", "compared_to": None,
    "headline": "Booking data mapping has started; test accounts are needed by 15 January.",
    "changes": [],
    "issue_states": {"BA-1": "started", "BA-2": "unstarted", "BA-3": "backlog", "BA-4": "backlog",
                     "BA-5": "backlog"},
    "overrides": {
        "first-designs": {"status": "not_started", "reason": "Planned; not yet in Linear", "since": "2027-01-08"},
        "test-accounts": {"status": "not_started", "reason": "Requested from IT", "since": "2027-01-08"},
        "testers-named": {"status": "not_started", "reason": "Asked at kick-off", "since": "2027-01-08"},
    },
    "blockers": [], "risks": [], "questions": [],
}

SECOND: dict[str, Any] = deepcopy(FIRST) | {
    "as_of": "2027-01-22", "generated_at": "2027-01-22T09:00:00Z",
    "published_at": "2027-01-22T15:00:00Z",
    "compared_to": {"id": "20270108T150000Z", "published_at": "2027-01-08T15:00:00Z"},
    "headline": "Every booking source is listed; the answer engine is waiting on test accounts.",
    "changes": [{"summary": "Every booking source is listed.",
                 "why_it_matters": "The field map can now be finished on time."}],
    "issue_states": {"BA-1": "completed", "BA-2": "started", "BA-3": "unstarted", "BA-4": "started",
                     "BA-5": "backlog"},
    "blockers": [{"id": "test-accounts", "summary": "Test accounts for the booking system",
                  "side": "client", "owner": "IT team", "since": "2027-01-15",
                  "holds_up": ["answer-engine"], "deliverable": "test-accounts",
                  "why_it_matters": "Answers cannot be tested against real booking screens without them."}],
}

DRAFT: dict[str, Any] = deepcopy(SECOND) | {
    "state": "draft", "as_of": "2027-02-05", "generated_at": "2027-02-05T09:00:00Z",
    "published_at": None,
    "compared_to": {"id": "20270122T150000Z", "published_at": "2027-01-22T15:00:00Z"},
    "headline": "The booking data map is delivered; the answer engine moves two weeks later.",
    "changes": [{"summary": "The booking data map is delivered.",
                 "why_it_matters": "Every answer now traces back to a booking field."}],
    "issue_states": {"BA-1": "completed", "BA-2": "completed", "BA-3": "completed", "BA-4": "started",
                     "BA-5": "unstarted"},
}


def plan_with_slip() -> dict[str, Any]:
    """The plan after the answer engine moved two weeks later, as the draft is written against."""
    plan = deepcopy(PLAN)
    engine = plan["groups"][1]["tasks"][0]
    engine["changes"] = [{"on": "2027-02-05", "start_was": "2027-01-18", "end_was": "2027-03-12",
                          "reason": "Test accounts arrived three weeks late."}]
    engine["end"] = "2027-03-26"
    return plan


def write_decisions(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DECISION_COLUMNS, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)


def dump(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def make_folder(root: Path, *, draft: bool = True) -> Path:
    """Write the project with two published updates (and the draft, unless draft=False)."""
    folder = root / "progress"
    published = folder / "updates" / "published"
    published.mkdir(parents=True)
    dump(folder / "project.json", PROJECT)
    dump(folder / "plan.json", plan_with_slip())
    write_decisions(folder / "decisions.csv", DECISIONS)
    dump(published / "20270108T150000Z.json", FIRST | {"plan": PLAN, "decisions": DECISIONS[:1]})
    dump(published / "20270122T150000Z.json", SECOND | {"plan": PLAN, "decisions": DECISIONS[:1]})
    if draft:
        dump(folder / "updates" / "draft.json", DRAFT)
    return folder

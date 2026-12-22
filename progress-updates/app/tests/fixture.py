"""A made-up project for the tests: Harbour & Vale Hotels' booking assistant.

`make_folder` writes a valid progress folder with two published updates and a draft, so each test
can break one thing and check that it is caught. Every person named here is invented.
"""

from __future__ import annotations

import csv
import json
from copy import deepcopy
from pathlib import Path
from typing import Any

from progress_updates.model import CDR_COLUMNS, KEY_DATE_COLUMNS

PROJECT: dict[str, Any] = {
    "schema_version": 3,
    "id": "booking-assistant",
    "name": "Booking assistant",
    "client": "Harbour & Vale",
    "start": "2027-01-04",
    "end": "2027-04-30",
    "linear_workspace_url": "https://linear.app/example-workspace",
    "linear_project_url": "https://linear.app/example-workspace/project/booking-assistant",
}

PUBLISHED_PROJECT = {key: PROJECT[key] for key in ("name", "client", "start", "end")}

PLAN: dict[str, Any] = {
    "schema_version": 3,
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

ROLES = {"Robin Harbour": "Head of guest services", "Kit Vale": "Operations director",
         "Lee Moor": "IT manager", "Sam Pier": "Finance director"}


def people(*names: str) -> str:
    """A register cell listing people, each with their role in the made-up project."""
    return json.dumps([{"name": name, "role": ROLES[name]} for name in names])


BLANK_CDR = dict.fromkeys(CDR_COLUMNS, "") | {"raised": "planned", "deciders": "[]", "decided_by": "[]"}
C1_OPEN = BLANK_CDR | {
    "id": "C1", "status": "open", "subject": "Booking details shown",
    "question": "Which booking details may the assistant show a guest?",
    "options": "Dates and rooms: no rate feed needed. Dates, rooms and prices: needs the rate feed, no effect on fees.",
    "recommendation": "Dates, rooms and prices, since guests ask about price most.",
    "deciders": people("Robin Harbour"), "decide_by": "2027-01-15", "milestone": "Release 1",
    "tracker_issue": "BA-20"}
C1_DECIDED = C1_OPEN | {
    "status": "decided", "decision": "Dates, rooms and prices only.", "rationale": "Guests ask about price most.",
    "decided": "2027-01-12", "decided_by": people("Robin Harbour"), "evidence": "Steering committee, 12 Jan 2027",
    "ddrs": "D2"}
C2 = BLANK_CDR | {
    "id": "C2", "status": "open", "subject": "Staff editing of answers",
    "question": "Can staff edit an answer before it is sent?",
    "options": "Always; only for complaints; never.", "deciders": people("Kit Vale"), "decide_by": "2027-02-12",
    "milestone": "Release 1", "tracker_issue": "BA-21"}
C3 = BLANK_CDR | {
    "id": "C3", "status": "open", "raised": "requested", "subject": "Answer language",
    "question": "Does the assistant answer in the guest's language?", "deciders": people("Lee Moor"),
    "decide_by": "2027-01-29", "tracker_issue": "BA-22"}
# A reversal of C1, decided with someone outside the agreed deciders.
C4 = C1_DECIDED | {
    "id": "C4", "options": "Keep dates, rooms and prices: no change. Add transfers: three days of rework, no effect on fees.",
    "recommendation": "Add transfers, since guests ask for them at check-in.",
    "deciders": people("Robin Harbour", "Kit Vale"), "decide_by": "2027-02-05",
    "decision": "Dates, rooms, prices and transfers.", "rationale": "Transfers are the most asked-about extra.",
    "decided": "2027-02-03", "decided_by": people("Kit Vale", "Sam Pier"),
    "evidence": "Email from the operations director, 3 Feb 2027", "tracker_issue": "BA-23", "ddrs": "D2;D5",
    "supersedes": "C1"}
C5 = BLANK_CDR | {
    "id": "C5", "status": "decided", "subject": "Greeting wording", "question": "How does the assistant greet a guest?",
    "deciders": people("Robin Harbour"), "decide_by": "2027-02-01",
    "decision": "Good morning, then the guest's first name.", "rationale": "It matches the front desk.",
    "decided": "2027-02-01", "decided_by": people("Robin Harbour"), "evidence": "Design review, 1 Feb 2027",
    "milestone": "Release 1", "tracker_issue": "BA-24", "ddrs": "D7"}

KEY_DATES: list[dict[str, str]] = [
    {"id": "K1", "deliverable": "Booking data map walkthrough", "planned_on": "2027-01-29",
     "deliver_on": "2027-01-29", "review_by": "2027-02-03", "reviewers": people("Robin Harbour"),
     "status": "delivered"},
    {"id": "K2", "deliverable": "Answer engine prototype", "planned_on": "2027-02-12", "deliver_on": "2027-02-26",
     "review_by": "2027-03-05", "reviewers": people("Robin Harbour", "Kit Vale"), "status": "planned"},
    {"id": "K3", "deliverable": "Staff screen designs", "planned_on": "2027-03-19", "deliver_on": "2027-03-19",
     "review_by": "2027-03-26", "reviewers": people("Kit Vale"), "status": "planned"},
]
PLANNED_DATES = [KEY_DATES[0] | {"status": "planned"}, KEY_DATES[1] | {"deliver_on": "2027-02-12"}, KEY_DATES[2]]

RECORDS: dict[str, Any] = {
    "cdrs": [C1_DECIDED | {"status": "superseded", "superseded_by": "C4"}, C2, C3, C4, C5],
    "key_dates": KEY_DATES,
    "ddr_built": {"D2": "yes", "D5": "partial", "D7": "yes"},
}
DDR_COLUMNS = ("id", "status", "built_prototype", "built_production", "supersedes")
DDRS: list[dict[str, str]] = [
    {"id": "D2", "status": "accepted", "built_prototype": "yes", "built_production": "yes"},
    {"id": "D5", "status": "accepted", "built_prototype": "yes", "built_production": "partial"},
    {"id": "D7", "status": "accepted", "built_prototype": "no", "built_production": "yes"},
    {"id": "D9", "status": "proposed", "built_prototype": "no", "built_production": "no"},
]

ROBIN_AWAY = {"id": "robin-feb", "name": "Robin Harbour", "side": "client", "start": "2027-02-22",
              "end": "2027-03-02"}
LEAVE: list[dict[str, str]] = [
    ROBIN_AWAY,
    {"id": "kit-half-term", "name": " kit vale", "side": "client", "start": "2027-02-10", "end": "2027-02-12"},
    {"id": "jo-may", "name": "Jo Tern", "side": "unity", "start": "2027-05-03", "end": "2027-05-07"},
]

FIRST: dict[str, Any] = {
    "schema_version": 3, "kind": "progress-update", "state": "published",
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
    "records": {"cdrs": [C1_OPEN, C2], "key_dates": PLANNED_DATES, "ddr_built": {}},
    "leave": [],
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
    "records": {"cdrs": [C1_DECIDED, C2, C3], "key_dates": PLANNED_DATES, "ddr_built": {"D2": "partial"}},
    "leave": [{"id": "dana-jan", "name": "Dana Quay", "side": "client", "start": "2027-01-25", "end": "2027-01-29"},
              ROBIN_AWAY],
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
    "records": RECORDS,
    "leave": LEAVE,
}


def plan_with_slip() -> dict[str, Any]:
    """The plan after the answer engine moved two weeks later, as the draft is written against."""
    plan = deepcopy(PLAN)
    engine = plan["groups"][1]["tasks"][0]
    engine["changes"] = [{"on": "2027-02-05", "start_was": "2027-01-18", "end_was": "2027-03-12",
                          "reason": "Test accounts arrived three weeks late."}]
    engine["end"] = "2027-03-26"
    return plan


def write_register(path: Path, columns: tuple[str, ...], rows: list[dict[str, str]]) -> Path:
    """Write a register CSV as the mattpocock-skills formats do: every field double-quoted."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_registers(root: Path, cdrs: list[dict[str, str]], key_dates: list[dict[str, str]] = KEY_DATES,
                    ddrs: list[dict[str, str]] = DDRS) -> tuple[Path, Path, Path]:
    """The three registers as the records branch holds them, written beside the progress folder."""
    return (write_register(root / "register.csv", CDR_COLUMNS, cdrs),
            write_register(root / "key_dates.csv", KEY_DATE_COLUMNS, key_dates),
            write_register(root / "ddr_register.csv", DDR_COLUMNS, ddrs))


def dump(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, indent=2), encoding="utf-8")


def make_folder(root: Path, *, draft: bool = True) -> Path:
    """Write the project with two published updates (and the draft, unless draft=False)."""
    folder = root / "progress"
    published = folder / "updates" / "published"
    published.mkdir(parents=True)
    dump(folder / "project.json", PROJECT)
    dump(folder / "plan.json", plan_with_slip())
    dump(published / "20270108T150000Z.json", FIRST | {"plan": PLAN, "project": PUBLISHED_PROJECT})
    dump(published / "20270122T150000Z.json", SECOND | {"plan": PLAN, "project": PUBLISHED_PROJECT})
    if draft:
        dump(folder / "updates" / "draft.json", DRAFT)
    return folder

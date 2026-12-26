"""Offline tests for the progress folder: checks, statuses, the weekly steps, the views and the pages.

Run from progress-updates/app: uv run python -m unittest discover -s tests
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from copy import deepcopy
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

from fixture import (
    C2,
    C3,
    DDRS,
    DRAFT,
    KEY_DATES,
    PLAN,
    RECORDS,
    make_folder,
    people,
    write_register,
    write_registers,
)

from progress_updates.build import render, write_pages, write_pdf, write_preview
from progress_updates.cli import main, moved_in_draft
from progress_updates.folder import ProgressFolder
from progress_updates.model import DataError, read_json
from progress_updates.status import resolve
from progress_updates.view import brief_view, build_view

NOW = datetime(2027, 2, 5, 16, 0, tzinfo=UTC)


class FolderTest(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.root = Path(self._temp.name)
        self.folder = ProgressFolder(make_folder(self.root))

    def tearDown(self) -> None:
        self._temp.cleanup()

    def edit(self, name: str, change: Any) -> None:
        path = self.folder.root / name
        value = json.loads(path.read_text(encoding="utf-8"))
        change(value)
        path.write_text(json.dumps(value), encoding="utf-8")

    def asked(self) -> list[str]:
        return self.folder.to_confirm(NOW.date())

    def fonts(self) -> Path:
        """Stand-in font files: the tests check the page, not the brand fonts themselves."""
        folder = self.root / "fonts"
        folder.mkdir(exist_ok=True)
        for name in ("UASaansSaansVF.ttf", "UASaansMono-Medium.otf"):
            (folder / name).write_bytes(b"font")
        return folder

    def problems(self) -> str:
        with self.assertRaises(DataError) as caught:
            self.folder.check()
        return str(caught.exception)


class CheckTest(FolderTest):
    def test_the_fixture_matches_the_contract(self) -> None:
        self.folder.check()

    def test_a_plan_issue_with_no_linear_state_is_reported(self) -> None:
        self.edit("updates/draft.json", lambda d: d["issue_states"].pop("BA-5"))
        self.assertIn("has no state for BA-5", self.problems())

    def test_a_sub_task_without_issues_needs_an_override(self) -> None:
        self.edit("updates/draft.json", lambda d: d["overrides"].pop("first-designs"))
        self.assertIn("sub-task 'first-designs': has no Linear issues", self.problems())

    def test_an_item_whose_issues_are_all_cancelled_is_reported(self) -> None:
        self.edit("updates/draft.json", lambda d: d["issue_states"].update({"BA-4": "canceled"}))
        self.assertIn("sub-task 'answer-rules': every issue is cancelled", self.problems())

    def test_an_override_must_name_a_plan_item(self) -> None:
        override = {"status": "completed", "reason": "Done", "since": "2027-02-01"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"no-such-item": override}))
        self.assertIn("overrides.no-such-item: is not a sub-task", self.problems())

    def test_a_project_without_linear_sets_every_status_by_hand(self) -> None:
        for key in ("linear_workspace_url", "linear_project_url"):
            self.edit("project.json", lambda p, key=key: p.pop(key))
        self.assertIn("names Linear issues, but project.json has no linear_workspace_url", self.problems())
        for path in (self.folder.root / "updates" / "published").glob("*.json"):
            path.unlink()

        def no_issues(plan: dict[str, Any]) -> None:
            for item in [s for g in plan["groups"] for t in g["tasks"] for s in t["subtasks"]] + plan["deliverables"]:
                item["issues"] = []

        self.edit("plan.json", no_issues)
        items = ("list-sources", "field-map", "answer-rules", "answer-tests", "data-map")
        said = {"status": "completed", "reason": "Confirmed in the weekly questions", "since": "2027-02-05"}
        self.edit("updates/draft.json", lambda d: d.update(
            {"compared_to": None, "issue_states": {}, "overrides": d["overrides"] | dict.fromkeys(items, said)}))
        self.folder.publish(NOW)
        for audience in ("client", "internal"):
            view = build_view(self.folder, audience)
            self.assertEqual(view["groups"][0]["tasks"][0]["status"], "completed")
        self.assertIsNone(view["project"]["linear_project_url"])

    def test_plan_dates_must_be_ordered_and_inside_the_engagement(self) -> None:
        def break_dates(plan: dict[str, Any]) -> None:
            plan["groups"][0]["tasks"][0]["end"] = "2027-01-01"
            plan["milestones"][1]["date"] = "2027-06-01"

        self.edit("plan.json", break_dates)
        found = self.problems()
        self.assertIn("tasks[0].end: must not be before start", found)
        self.assertIn("milestones[1].date: 2027-06-01 is outside the engagement", found)

    def test_ids_are_unique_across_the_plan(self) -> None:
        self.edit("plan.json", lambda p: p["deliverables"][0].update({"id": "list-sources"}))
        self.assertIn("'list-sources' is used twice", self.problems())

    def test_unknown_fields_are_refused(self) -> None:
        self.edit("project.json", lambda p: p.update({"colour": "green"}))
        self.assertIn("project.json.colour: is not part of the data contract", self.problems())

    def test_an_update_holds_at_most_three_changes(self) -> None:
        change = {"summary": "A change.", "why_it_matters": "It matters."}
        self.edit("updates/draft.json", lambda d: d.update({"changes": [change] * 4}))
        self.assertIn("holds at most three changes", self.problems())

    def test_a_client_blocker_can_point_only_at_a_client_deliverable(self) -> None:
        self.edit("updates/draft.json", lambda d: d["blockers"][0].update({"deliverable": "data-map"}))
        self.assertIn("only a client blocker can point at a client deliverable", self.problems())

    def test_the_register_snapshot_in_each_update_is_checked(self) -> None:
        self.edit("updates/published/20270122T150000Z.json",
                  lambda u: u["records"]["cdrs"][2].update({"decided": "soon"}))
        self.assertIn("20270122T150000Z.json.records.cdrs C3.decided: must be a date", self.problems())
        self.edit("updates/published/20270122T150000Z.json", lambda u: u["records"]["cdrs"][2].update({"decided": ""}))
        self.edit("updates/draft.json", lambda d: d["records"]["ddr_built"].update({"D9": "yes"}))
        self.edit("updates/draft.json", lambda d: d["records"]["key_dates"][0].pop("status"))
        found = self.problems()
        self.assertIn("draft.json.records.ddr_built.D9: is not named by any CDR in force", found)
        self.assertIn("draft.json.records.key_dates: each row must have exactly the register's columns", found)

    def test_no_update_loses_a_decision_the_one_before_it_holds(self) -> None:
        self.edit("updates/draft.json", lambda d: d["records"]["cdrs"].pop(1))
        self.assertIn("updates/draft.json.records.cdrs: lacks C2, which the previous update holds", self.problems())
        self.edit("updates/published/20270122T150000Z.json", lambda u: u["records"]["cdrs"].pop(1))
        self.assertIn("20270122T150000Z.json.records.cdrs: lacks C2, which the previous update holds", self.problems())

    def test_leave_is_checked(self) -> None:
        def bad_leave(d: dict[str, Any]) -> None:
            d["leave"][0].update({"side": "third_party", "end": "2027-02-01"})
            d["leave"][1]["id"] = d["leave"][0]["id"]

        self.edit("updates/draft.json", bad_leave)
        found = self.problems()
        self.assertIn("leave[0].side: must be one of unity, client", found)
        self.assertIn("leave[0].end: must not be before start", found)
        self.assertIn("leave[1].id: 'robin-feb' is used twice", found)

    def test_a_published_update_is_checked_against_its_own_plan(self) -> None:
        # The draft's plan has moved the answer engine; the published updates keep the old dates.
        self.folder.check()
        first = self.folder.publications()[0][1]
        self.assertEqual(first["plan"]["groups"][1]["tasks"][0]["end"], "2027-03-12")


    def test_a_rule_made_later_never_locks_a_published_update(self) -> None:
        first = self.folder.publications()[0][0]
        self.edit(f"updates/published/{first}.json", lambda d: d.update({"headline": "See BA-31"}))
        self.folder.check()

    def test_other_trackers_and_costs_are_asked_about_and_not_refused(self) -> None:
        words = ("TEAM-123", "£50k", "£5m", "GBP 2,500", "300 USD", "40k pounds", "D365")
        self.edit("updates/draft.json", lambda d: d.update({"headline": f"Review {', then '.join(words)}"}))
        self.folder.check()
        self.assertEqual([f"updates/draft.json.headline says {word}: is the client meant to read it?" for word in words],
                         [note for note in self.asked() if "headline" in note])

    def test_a_milestone_whose_date_has_come_is_asked_about_until_it_is_complete(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"as_of": "2027-03-15"}))
        self.assertIn("Release 1: reached?", " ".join(self.asked()))
        reached = {"status": "completed", "reason": "Live on 12 March", "since": "2027-03-12"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"release-1": reached}))
        self.assertNotIn("Release 1", " ".join(self.asked()))

    def test_a_new_key_date_already_showing_a_slip_needs_confirmation(self) -> None:
        self.edit("updates/draft.json", lambda d: d["records"]["key_dates"].append(
            KEY_DATES[1] | {"id": "K4", "deliverable": "Second preview"}))
        self.folder.check()
        notes = [note for note in self.asked() if "agreed with the client" in note]
        self.assertEqual(len(notes), 1)
        self.assertIn("Second preview", notes[0])
        self.assertIn("2027-02-12", notes[0])
        self.assertIn("2027-02-26", notes[0])

    def test_a_change_since_publication_asks_why_once(self) -> None:
        self.assertIn("Answer engine prototype", " ".join(self.asked()))
        self.edit("updates/draft.json", lambda d: d["records"]["key_dates"][1].update(deliver_on="2027-02-12"))
        self.assertNotIn("Answer engine prototype", " ".join(self.asked()))

    def test_open_decisions_without_deciders_are_one_question(self) -> None:
        def unassigned(draft: dict[str, Any]) -> None:
            for row in draft["records"]["cdrs"]:
                if row["status"] == "open":
                    row["deciders"] = "[]"
        self.assertNotIn("Who decides", " ".join(self.asked()))
        self.edit("updates/draft.json", unassigned)
        self.folder.check()
        notes = [note for note in self.asked() if "Who decides" in note]
        self.assertEqual(len(notes), 1)
        self.assertIn("C2, C3", notes[0])

    def test_a_draft_left_for_a_week_is_asked_about(self) -> None:
        self.assertNotIn("This update is dated", " ".join(self.asked()))
        self.assertIn("This update is dated 2027-02-05, 14 days ago", self.folder.to_confirm(date(2027, 2, 19))[0])

    def test_a_moved_milestone_or_deliverable_is_asked_about(self) -> None:
        def move(plan: dict[str, Any]) -> None:
            plan["milestones"][0]["date"] = "2027-04-19"
            plan["deliverables"][2]["due"] = "2027-03-05"
        self.edit("plan.json", move)
        self.assertEqual([note for note in self.asked() if "moved from" in note],
                         ["Release 1: moved from 2027-03-15 to 2027-04-19. Does the update say why?",
                          "Early testers named: moved from 2027-02-05 to 2027-03-05. Does the update say why?"])

    def test_a_status_nobody_has_looked_at_again_is_asked_about(self) -> None:
        asked = [note.split(":")[0] for note in self.asked() if "set by hand" in note]
        self.assertEqual(asked, ["First screen designs", "Test accounts for the booking system", "Early testers named"])
        fresh = {"status": "in_progress", "reason": "Two of three named", "since": "2027-02-04"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"testers-named": fresh}))
        self.assertNotIn("Early testers named", " ".join(self.asked()))
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            main(["check", str(self.folder.root)])
        self.assertRegex(said.getvalue(), r"(?s)Confirm with the person running this before it is published:\n.*First screen designs")

    def test_internal_references_are_refused_in_words_the_client_reads(self) -> None:
        def leak(d: dict[str, Any]) -> None:
            d["headline"] = "Accounts arrived, see BA-77."
            d["questions"] = [{"id": "q", "question": "Is https://linear.app/x right?"}]
            d["records"]["cdrs"][0]["rationale"] = "As D2 says"
            d["overrides"]["first-designs"]["reason"] = "Held for BA-9"  # the team's page only

        self.edit("updates/draft.json", leak)
        found = self.problems()
        for text in ("draft.json.headline: names BA-77", "questions[0].question: names linear.app", "rationale: names D2"):
            self.assertIn(text, found)
        self.assertNotIn("BA-9,", found)

    def test_a_published_replanning_entry_stays_and_a_task_may_move_twice(self) -> None:
        self.folder.publish(NOW)
        (self.folder.root / "updates" / "draft.json").write_text(json.dumps(DRAFT), encoding="utf-8")
        latest = self.folder.publications()[-1]
        self.edit("updates/draft.json", lambda d: d.update({
            "compared_to": {"id": latest[0], "published_at": latest[1]["published_at"]}}))

        def twice(plan: dict[str, Any]) -> None:
            task = plan["groups"][1]["tasks"][0]
            task["changes"] += [
                {"on": "2027-02-06", "start_was": task["start"], "end_was": task["end"], "reason": "Accounts late again."},
                {"on": "2027-02-07", "start_was": task["start"], "end_was": "2027-04-02", "reason": "Review moved."}]
            task["end"] = "2027-04-09"

        self.edit("plan.json", twice)
        self.folder.check()
        self.edit("plan.json", lambda plan: plan["groups"][1]["tasks"][0]["changes"].pop(0))
        self.assertIn("its published changes entries were edited or removed", self.problems())


class StatusTest(unittest.TestCase):
    def update(self, states: dict[str, str], overrides: dict[str, Any] | None = None) -> dict[str, Any]:
        return {"issue_states": states, "overrides": overrides or deepcopy(DRAFT["overrides"])}

    def test_items_roll_up_from_their_issues(self) -> None:
        states = {"BA-1": "completed", "BA-2": "completed", "BA-3": "started", "BA-4": "backlog",
                  "BA-5": "triage"}
        result = resolve(PLAN, self.update(states))
        self.assertEqual(result["list-sources"]["status"], "completed")
        self.assertEqual(result["field-map"]["status"], "in_progress")
        self.assertEqual(result["map-booking-data"]["status"], "in_progress")
        self.assertEqual(result["answer-rules"]["status"], "not_started")
        self.assertEqual(result["data-map"]["status"], "in_progress")
        self.assertIsNone(result["release-1"]["status"])

    def test_an_override_wins_over_linear(self) -> None:
        states = {issue: "completed" for issue in ("BA-1", "BA-2", "BA-3", "BA-4", "BA-5")}
        overrides = deepcopy(DRAFT["overrides"]) | {
            "answer-engine": {"status": "blocked", "reason": "Waiting on accounts", "since": "2027-02-01"}}
        result = resolve(PLAN, self.update(states, overrides))
        self.assertEqual(result["answer-engine"]["status"], "blocked")
        self.assertEqual(result["map-booking-data"]["status"], "completed")


class StepsTest(FolderTest):
    def test_start_carries_forward_and_compares_with_the_last_publication(self) -> None:
        (self.folder.root / "updates" / "draft.json").unlink()
        draft = self.folder.start(date(2027, 2, 5), NOW)
        self.assertEqual(draft["compared_to"]["id"], "20270122T150000Z")
        self.assertEqual(draft["blockers"][0]["id"], "test-accounts")
        self.assertEqual((draft["headline"], draft["changes"], draft["issue_states"]), ("", [], {}))
        self.assertIn("headline: must be non-empty text", self.problems())

    def test_start_carries_leave_not_yet_over_but_never_last_weeks_decisions(self) -> None:
        (self.folder.root / "updates" / "draft.json").unlink()
        draft = self.folder.start(date(2027, 2, 5), NOW)
        self.assertEqual([entry["id"] for entry in draft["leave"]], ["robin-feb"])
        self.assertIsNone(draft["records"])
        self.folder.tick(DRAFT["issue_states"], NOW)
        self.edit("updates/draft.json", lambda d: d.update({"headline": "Accounts have arrived."}))
        self.assertIn("draft.json.records: is empty: run `progress-updates records`", self.problems())
        # A forgotten path is still caught, against what the last published update holds.
        _, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"])
        with self.assertRaises(DataError) as caught:
            self.folder.records(None, key_dates, ddr, NOW)
        self.assertIn("--cdr: is not given, but this project's updates hold", str(caught.exception))

    def test_the_first_draft_needs_the_registers(self) -> None:
        for path in (self.folder.root / "updates" / "published").glob("*.json"):
            path.unlink()
        (self.folder.root / "updates" / "draft.json").unlink()
        draft = self.folder.start(date(2027, 1, 8), NOW)
        self.assertEqual((draft["records"], draft["leave"]), (None, []))
        self.assertIn("updates/draft.json.records: is empty: run `progress-updates records`", self.problems())

    def test_start_refuses_to_replace_a_draft(self) -> None:
        with self.assertRaises(FileExistsError):
            self.folder.start(date(2027, 2, 5), NOW)

    def test_tick_keeps_only_plan_issues_and_refuses_gaps(self) -> None:
        states = dict(DRAFT["issue_states"]) | {"BA-99": "started"}
        self.folder.tick(states, NOW)
        draft = self.folder.draft()
        assert draft is not None
        self.assertNotIn("BA-99", draft["issue_states"])
        states.pop("BA-2")
        with self.assertRaises(DataError):
            self.folder.tick(states, NOW)

    def test_tick_flags_overrides_whose_issues_moved(self) -> None:
        override = {"status": "completed", "reason": "Signed off in the meeting", "since": "2027-02-04"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"answer-rules": override}))
        notes = self.folder.tick(DRAFT["issue_states"] | {"BA-4": "completed"}, NOW)
        self.assertEqual(notes, ["Review override 'answer-rules': its Linear issues have moved since the last update."])

    def test_tick_takes_deleted_issues_and_names_them_for_the_grilling(self) -> None:
        notes = self.folder.tick(DRAFT["issue_states"] | {"BA-3": "deleted"}, NOW)
        self.assertIn("Linear no longer has BA-3: propose removing them from the plan.", notes)
        # BA-2 still counts, so the step keeps a status, but the grilling is told what it now rests on.
        self.assertIn("Check 'field-map': BA-3 no longer counts (deleted), so its other issues decide its status.", notes)
        self.folder.check()

    def test_tick_names_an_override_its_issues_contradict(self) -> None:
        held = {"status": "in_progress", "reason": "Waiting for sign-off", "since": "2027-02-01"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"list-sources": held}))
        notes = self.folder.tick(DRAFT["issue_states"], NOW)
        self.assertIn("Review override 'list-sources': it holds in_progress, but its Linear issues say completed.", notes)
        # Linear cannot show blocked, so a blocked override is never contradicted.
        self.edit("updates/draft.json", lambda d: d["overrides"]["list-sources"].update({"status": "blocked"}))
        self.assertFalse([n for n in self.folder.tick(DRAFT["issue_states"], NOW) if "list-sources" in n])

    def test_tick_names_a_task_override_its_steps_contradict(self) -> None:
        held = {"status": "completed", "reason": "Signed off", "since": "2027-02-01"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"staff-screen": held}))
        self.edit("updates/draft.json", lambda d: d["overrides"]["first-designs"].update({"status": "in_progress"}))
        self.assertIn("Review override 'staff-screen': it holds completed, but its steps say in_progress.",
                      self.folder.tick(DRAFT["issue_states"], NOW))

    def test_a_published_page_never_changes_when_the_project_does(self) -> None:
        self.folder.publish(NOW)
        before = build_view(self.folder, "client")
        self.edit("project.json", lambda project: project.update({"name": "Renamed", "end": "2027-06-25"}))
        self.assertEqual(build_view(self.folder, "client"), before)

    def test_publish_freezes_the_plan_registers_and_leave(self) -> None:
        publication_id = self.folder.publish(NOW)
        self.assertEqual(publication_id, "20270205T160000Z")
        self.assertIsNone(self.folder.draft())
        frozen = self.folder.publications()[-1][1]
        self.assertEqual(frozen["state"], "published")
        self.assertEqual(frozen["plan"]["groups"][1]["tasks"][0]["end"], "2027-03-26")
        self.assertEqual((frozen["records"], frozen["leave"]), (RECORDS, DRAFT["leave"]))
        self.folder.check()

    def test_publish_refuses_a_time_before_the_last_publication(self) -> None:
        with self.assertRaisesRegex(DataError, "check its clock"):
            self.folder.publish(datetime(2027, 1, 20, 9, 0, tzinfo=UTC))
        self.assertIsNotNone(self.folder.draft())

    def test_giving_the_same_states_again_keeps_when_the_sources_were_read(self) -> None:
        def read_at() -> str:
            return json.loads(self.folder.draft_path.read_text(encoding="utf-8"))["generated_at"]
        before = read_at()
        self.folder.tick(DRAFT["issue_states"], NOW)
        self.assertEqual(read_at(), before)
        self.folder.tick(DRAFT["issue_states"] | {"BA-5": "started"}, NOW)
        self.assertEqual(read_at(), "2027-02-05T16:00:00Z")

    def test_a_file_in_another_encoding_is_named(self) -> None:
        path = self.root / "states.json"
        path.write_text('{"BA-1": "completed"}', encoding="utf-16")
        with self.assertRaisesRegex(DataError, "is not saved as UTF-8"):
            read_json(path, "states.json")
        path.write_text('{"BA-1": "completed"}', encoding="utf-8-sig")
        self.assertEqual(read_json(path, "states.json"), {"BA-1": "completed"})

    def test_publish_refuses_an_unfinished_draft(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"headline": ""}))
        with self.assertRaises(DataError):
            self.folder.publish(NOW)
        self.assertIsNotNone(self.folder.draft())


class ViewTest(FolderTest):
    def test_the_client_view_carries_no_linear_detail(self) -> None:
        text = json.dumps(build_view(self.folder, "client"))
        for leak in ("linear.app", "BA-1", "Requested from IT", "override"):
            self.assertNotIn(leak, text)

    def test_the_internal_view_shows_the_draft_with_its_sources(self) -> None:
        view = build_view(self.folder, "internal")
        self.assertEqual(view["update"]["state"], "draft")
        self.assertEqual(view["update"]["compared_to"], "2027-01-22")
        subtask = view["groups"][0]["tasks"][0]["subtasks"][0]
        self.assertEqual(subtask["source"]["issues"][0]["url"], "https://linear.app/example-workspace/issue/BA-1")
        self.assertEqual([entry["id"] for entry in view["history"]],
                         ["draft", "20270122T150000Z", "20270108T150000Z"])

    def test_the_client_view_shows_the_latest_publication(self) -> None:
        view = build_view(self.folder, "client")
        self.assertEqual(view["update"]["as_of"], "2027-01-22")
        self.assertEqual(view["history"][0]["id"], "20270122T150000Z")

    def test_flags_come_from_the_dates(self) -> None:
        view = build_view(self.folder, "internal")
        accounts = next(d for d in view["deliverables"] if d["id"] == "test-accounts")
        self.assertTrue(accounts["overdue"])
        self.assertEqual([b["waiting_days"] for b in view["blockers"]], [21])
        engine = view["groups"][1]["tasks"][0]
        self.assertEqual(engine["waiting_on_client"], ["Test accounts for the booking system"])
        self.assertEqual(engine["baseline"], {"start": "2027-01-18", "end": "2027-03-12"})
        self.assertEqual((engine["changed"], view["groups"][0]["tasks"][0]["changed"]), ("replanned", "completed"))

    def test_items_with_no_agreed_date_are_kept_and_listed_last(self) -> None:
        self.edit("plan.json", lambda p: p["deliverables"][1].update({"due": None}))
        self.edit("updates/draft.json", lambda d: d["records"]["cdrs"][2].update({"decide_by": ""}))
        view = build_view(self.folder, "internal")
        accounts = view["deliverables"][-1]
        self.assertEqual((accounts["id"], accounts["due"], accounts["overdue"]), ("test-accounts", None, False))
        undated = view["cdrs"][1]["current"]
        self.assertEqual((undated["id"], undated["decide_by"], undated["overdue"]), ("C3", None, False))

    def test_a_display_form_needs_a_date(self) -> None:
        self.edit("plan.json", lambda p: p["deliverables"][1].update({"due": None, "when": "Soon"}))
        self.assertIn("deliverables[1].when: needs a due date to stand for", self.problems())

    def test_the_chart_covers_key_dates_decisions_and_leave(self) -> None:
        view = build_view(self.folder, "internal")
        # Jo's leave runs past the engagement's end, so the chart runs to the end of that week.
        self.assertEqual((view["grid"]["start"], view["grid"]["end"]), ("2027-01-04", "2027-05-09"))
        self.assertEqual(view["grid"]["weeks"][-1], "2027-05-03")

    def test_history_reports_what_moved(self) -> None:
        history = build_view(self.folder, "internal")["history"]
        moved = history[0]["moved"]
        self.assertEqual([i["id"] for i in moved["completed"]], ["map-booking-data", "field-map", "data-map"])
        self.assertEqual(moved["replanned"][0]["reason"], "Test accounts arrived three weeks late.")
        # Each CDR row under one kind: C4 is a reversal, C5 arrived already decided.
        self.assertEqual(moved["decided"], [{"id": "C5", "subject": "Greeting wording",
                                             "decision": "Good morning, then the guest's first name."}])
        self.assertEqual(moved["new_decisions"], [])
        self.assertEqual(moved["changed"], [{"id": "C4", "subject": "Booking details shown", "supersedes": "C1",
                                             "decision": "Dates, rooms, prices and transfers."}])
        earlier = history[1]["moved"]
        self.assertEqual([d["id"] for d in earlier["decided"]], ["C1"])
        self.assertEqual(earlier["new_decisions"], [{"id": "C3", "subject": "Answer language", "decide_by": "2027-01-29"}])
        self.assertNotIn("reopened", moved)

    def test_history_reports_key_dates_that_moved_or_changed_status(self) -> None:
        self.edit("updates/draft.json", lambda d: d["records"]["key_dates"].append(
            KEY_DATES[2] | {"id": "K4", "deliverable": "Training guide"}))
        history = build_view(self.folder, "internal")["history"]
        self.assertEqual(history[0]["moved"]["key_dates"], [
            {"id": "K1", "deliverable": "Booking data map walkthrough", "was_deliver_on": "2027-01-29",
             "deliver_on": "2027-01-29", "was_status": "planned", "status": "delivered"},
            {"id": "K2", "deliverable": "Answer engine prototype", "was_deliver_on": "2027-02-12",
             "deliver_on": "2027-02-26", "was_status": "planned", "status": "planned"},
            {"id": "K4", "deliverable": "Training guide", "was_deliver_on": None, "deliver_on": "2027-03-19",
             "was_status": None, "status": "planned"},
        ])
        self.assertEqual(history[1]["moved"]["key_dates"], [])


    def test_every_earlier_update_can_be_opened_as_it_stood(self) -> None:
        view = build_view(self.folder, "internal")
        self.assertEqual(list(view["past"]), ["20270108T150000Z", "20270122T150000Z"])
        first = view["past"]["20270108T150000Z"]
        self.assertEqual((first["update"]["headline"], first["cdr_summary"]["open"]),
                         ("Booking data mapping has started; test accounts are needed by 15 January.", 2))
        self.assertEqual([entry["progress"] for entry in view["history"]], [
            {"steps": 5, "steps_done": 2, "stages": 3, "stages_done": 1, "decisions_open": 2},
            {"steps": 5, "steps_done": 1, "stages": 3, "stages_done": 0, "decisions_open": 2},
            {"steps": 5, "steps_done": 0, "stages": 3, "stages_done": 0, "decisions_open": 2}])
        # The page takes a past update's history from this one's, so it is not carried twice.
        self.assertNotIn("history", first)
        client = build_view(self.folder, "client")
        self.assertEqual(list(client["past"]), ["20270108T150000Z"])

    def test_the_summary_says_where_things_stand(self) -> None:
        summary = build_view(self.folder, "internal")["summary"]
        self.assertEqual(summary["stages"], {"total": 3, "done": 1, "under_way": 1, "blocked": 0, "late": 0})
        self.assertEqual([(p["name"], p["status"], p["start"], p["end"]) for p in summary["phases"]],
                         [("Data", "completed", "2027-01-04", "2027-01-29"), ("Assistant", "in_progress", "2027-01-18", "2027-04-09")])
        self.assertEqual(summary["next_milestone"]["name"], "Release 1")
        self.assertEqual(summary["decisions"], {"recorded": 4, "open": 2, "overdue": 1, "next_due": "2027-02-12", "due_then": 1})
        self.assertEqual([(item["kind"], item["date"]) for item in summary["coming_up"]], [
            ("key_date", "2027-02-26"), ("milestone", "2027-03-15"), ("key_date", "2027-03-19"), ("stage", "2027-03-26"),
            ("stage", "2027-04-09"), ("milestone", "2027-04-30")])
        # What holds work up first, then by date; the test accounts are listed once, as the blocker, still late.
        self.assertEqual([(item["kind"], item["date"], item["late"]) for item in summary["asks"]], [
            ("blocker", None, True), ("decision", "2027-01-29", True), ("review", "2027-02-03", True),
            ("work", "2027-02-05", False), ("decision", "2027-02-12", False)])
        self.assertEqual(summary["asks"][0]["since"], "2027-01-15")
        self.assertEqual(summary["asks"][0]["note"],
                         "Unlocks Answer engine. Answers cannot be tested against real booking screens without them.")

    def test_what_is_late_is_counted_and_never_listed_as_coming_up(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"as_of": "2027-04-12"}))
        summary = build_view(self.folder, "internal")["summary"]
        self.assertEqual((summary["late"], [item["name"] for item in summary["coming_up"]]), (5, ["Handover"]))

    def test_a_stage_that_ends_with_a_handover_is_listed_once(self) -> None:
        self.edit("plan.json", lambda p: p["deliverables"].append(
            {"id": "engine-live", "name": "The answer engine, live", "from": "unity", "due": "2027-03-26",
             "task": "answer-engine", "issues": ["BA-5"]}))
        ahead = build_view(self.folder, "internal")["summary"]["coming_up"]
        self.assertEqual([item["name"] for item in ahead if item["date"] == "2027-03-26"], ["The answer engine, live"])

    def test_deciders_nobody_has_agreed_are_asked_for_once(self) -> None:
        self.edit("updates/draft.json", lambda d: d["records"]["cdrs"][1].update({"deciders": "[]"}))
        asks = build_view(self.folder, "internal")["asks"]
        self.assertEqual([(a["kind"], a["name"]) for a in asks[:2]], [
            ("blocker", "Test accounts for the booking system"), ("deciders", "Agree who decides 1 of the 2 open decisions")])

    def test_the_summary_knows_when_work_moved_without_a_headline_change(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"changes": []}))
        self.assertTrue(build_view(self.folder, "internal")["summary"]["moved"])
        self.assertFalse(build_view(self.folder, "client")["past"]["20270108T150000Z"]["summary"]["moved"])

    def test_a_long_list_of_asks_is_cut_and_counted(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update(
            {"questions": [{"id": f"q{n}", "question": f"Question {n}"} for n in range(4)]}))
        summary = build_view(self.folder, "internal")["summary"]
        self.assertEqual((len(summary["asks"]), summary["asks_more"]), (6, 3))

    def test_the_brief_holds_only_what_it_shows(self) -> None:
        full = build_view(self.folder, "client")
        brief = brief_view(full)
        self.assertEqual(set(brief), {"page", "preview", "project", "update", "phases", "asks", "ask_count"})
        self.assertEqual(set(brief["project"]), {"client", "name"})
        self.assertEqual(set(brief["update"]), {"headline", "as_of", "week", "weeks"})
        self.assertEqual(brief["ask_count"], len(full["asks"]))
        self.assertEqual([a["name"] for a in brief["asks"]], [a["name"] for a in full["asks"][:4]])
        for ask in brief["asks"]:
            self.assertLessEqual(set(ask), {"kind", "name", "date", "when", "who"})
        for group, phase in zip(full["groups"], brief["phases"], strict=True):
            self.assertEqual(set(phase), {"name", "stages"})
            self.assertEqual(phase["name"], group["name"])
            for task, stage in zip(group["tasks"], phase["stages"], strict=True):
                self.assertEqual(stage, {
                    "name": task["name"], "status": task["status"],
                    "steps": [{"name": step["name"], "status": step["status"]} for step in task["subtasks"]],
                })
        text = json.dumps(brief)
        for absent in ("20270108T150000Z", "Dates, rooms and prices only."):
            self.assertNotIn(absent, text)

    def test_the_teams_own_verdict_is_shown_only_when_given_with_its_reason(self) -> None:
        self.assertIsNone(build_view(self.folder, "internal")["update"]["health"])
        health = {"status": "at_risk", "reason": "The test accounts are three weeks late."}
        self.edit("updates/draft.json", lambda d: d.update({"health": health}))
        self.assertEqual(build_view(self.folder, "internal")["update"]["health"], health)
        self.folder.publish(NOW)
        self.assertNotIn("health", self.folder.start(date(2027, 2, 12), NOW))
        path = self.folder.root / "updates" / "draft.json"
        path.unlink()
        path.write_text(json.dumps(DRAFT | {"health": {"status": "fine", "reason": ""}}), encoding="utf-8")
        self.assertIn("health.status: must be one of on_track, at_risk, off_track", self.problems())


class RecordsTest(FolderTest):
    def refused(self, cdr: Path | None, key_dates: Path | None, ddr: Path | None, **flags: bool) -> str:
        """The problems the records step reports, which leave the draft as it was."""
        with self.assertRaises(DataError) as caught:
            self.folder.records(cdr, key_dates, ddr, NOW, **flags)
        self.assertEqual(self.folder.draft(), DRAFT)
        return str(caught.exception)

    def unpublish(self) -> None:
        """Remove the publications, so the draft is the first update and no published decision binds it."""
        for path in (self.folder.root / "updates" / "published").glob("*.json"):
            path.unlink()
        self.edit("updates/draft.json", lambda d: d.update({"compared_to": None}))

    def test_the_registers_are_snapshot_into_the_draft(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"records": None}))
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            code = main(["records", str(self.folder.root), "--cdr", str(cdr), "--key-dates", str(key_dates),
                         "--ddr", str(ddr)])
        self.assertEqual((code, out.getvalue()), (0, "Recorded 5 client decision rows and 3 key dates.\n"))
        draft = self.folder.draft()
        assert draft is not None
        # D9 is in the DDR register, but no CDR names it, so the snapshot leaves it out.
        self.assertEqual(draft["records"], RECORDS)
        self.folder.check()

    def test_a_dropped_register_and_a_header_only_file_are_fine_before_the_first_publication(self) -> None:
        self.unpublish()
        cdr, _, _ = write_registers(self.root, [])
        self.assertEqual(self.folder.records(cdr, None, None, NOW, no_key_dates=True),
                         {"cdrs": [], "key_dates": [], "ddr_built": {}})
        self.folder.check()

    def test_no_cdr_drops_the_decisions_the_draft_holds(self) -> None:
        self.unpublish()
        _, key_dates, _ = write_registers(self.root, [])
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["records", str(self.folder.root), "--no-cdr", "--key-dates", str(key_dates)])
        draft = self.folder.draft()
        assert draft is not None
        self.assertEqual((code, draft["records"]["cdrs"], draft["records"]["key_dates"]), (0, [], KEY_DATES))

    def test_a_register_the_draft_holds_is_dropped_only_when_asked(self) -> None:
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"])
        self.assertIn("--key-dates: is not given, but this project's updates hold 3 rows from that register",
                      self.refused(cdr, None, ddr))
        self.assertIn("--cdr: is not given, but this project's updates hold 5 rows from that register",
                      self.refused(None, key_dates, None))
        self.unpublish()
        self.assertEqual(self.folder.records(cdr, None, ddr, NOW, no_key_dates=True)["key_dates"], [])

    def test_a_published_key_date_never_disappears_or_loses_its_slip(self) -> None:
        dates = deepcopy(RECORDS["key_dates"])
        dates[1]["planned_on"] = dates[1]["deliver_on"]
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"], dates[1:])
        found = self.refused(cdr, key_dates, ddr)
        self.assertIn("lacks K1, which the previous update holds", found)
        self.assertIn("K2.planned_on was 2027-02-12 in the previous update", found)

    def test_a_review_due_before_delivery_is_refused(self) -> None:
        dates = deepcopy(RECORDS["key_dates"])
        dates[2]["deliver_on"] = "2027-04-20"
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"], dates)
        self.assertIn("K3.review_by: is before deliver_on", self.refused(cdr, key_dates, ddr))

    def test_a_replaced_ddr_takes_its_replacements_build_state_and_a_lost_one_is_named(self) -> None:
        # C4 names D2 and D5. D5 became D30, then D31 and D32; C5's D7 is in the register no longer, and nothing replaced it.
        rows = [DDRS[0], {"id": "D30", "built_production": "yes", "supersedes": "D5"},
                {"id": "D31", "built_production": "yes", "supersedes": "D30"},
                {"id": "D32", "built_production": "no", "supersedes": "D30"}]
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"], ddrs=rows)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main(["records", str(self.folder.root), "--cdr", str(cdr), "--key-dates", str(key_dates), "--ddr", str(ddr)])
        self.assertIn("Not in the DDR register, so their decisions show no build state: D7", out.getvalue())
        draft = self.folder.draft()
        assert draft is not None
        self.assertEqual(draft["records"]["ddr_built"], {"D2": "yes", "D5": "partial"})
        cdrs = build_view(self.folder, "internal")["cdrs"]
        self.assertEqual((cdrs[2]["current"]["built"], cdrs[3]["current"]["built"]), ("partly", "untracked"))
        # One DDR built and the other lost is not "built".
        self.edit("updates/draft.json", lambda d: d["records"]["ddr_built"].pop("D5"))
        self.assertEqual(build_view(self.folder, "internal")["cdrs"][2]["current"]["built"], "untracked")

    def test_a_register_that_lost_a_published_decision_is_refused(self) -> None:
        cdr, key_dates, ddr = write_registers(self.root, [row for row in RECORDS["cdrs"] if row["id"] != "C2"])
        self.assertIn("register.csv: lacks C2, which the previous update holds", self.refused(cdr, key_dates, ddr))
        self.assertIn("--no-cdr: lacks C1, C2, C3, which the previous update holds",
                      self.refused(None, key_dates, None, no_cdr=True))

    def test_a_byte_order_mark_is_accepted(self) -> None:
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"])
        cdr.write_bytes(b"\xef\xbb\xbf" + cdr.read_bytes())
        self.assertEqual(self.folder.records(cdr, key_dates, ddr, NOW), RECORDS)

    def test_blank_lines_in_a_register_are_skipped(self) -> None:
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"])
        header, rows = cdr.read_bytes().split(b"\r\n", 1)
        # A blank line, a row of empty fields as Excel leaves them, and blank lines at the end.
        cdr.write_bytes(header + b"\r\n\r\n" + b"," * 18 + b"\r\n" + rows + b"\r\n\r\n")
        self.assertEqual(self.folder.records(cdr, key_dates, ddr, NOW), RECORDS)

    def test_a_register_that_is_not_utf8_is_reported(self) -> None:
        cdr, key_dates, ddr = write_registers(self.root, RECORDS["cdrs"])
        cdr.write_bytes(cdr.read_bytes().replace(b"Greeting", "Gr\u00e9eting".encode("cp1252")))
        self.assertIn("register.csv: is not UTF-8 text", self.refused(cdr, key_dates, ddr))

    def test_only_ddrs_still_in_the_register_and_named_by_a_cdr_in_force_are_read(self) -> None:
        rows = deepcopy(RECORDS["cdrs"])
        rows[0]["ddrs"] = "D1;D2"  # C1 is superseded, so D1 is never looked up
        cdr, key_dates, ddr = write_registers(self.root, rows, ddrs=DDRS[:2])
        self.assertIn("--ddr: is needed, since the CDRs name D2, D5, D7", self.refused(cdr, key_dates, None))
        # D7 was replaced and so deleted from the DDR register: nothing says how far C5 is built.
        self.assertEqual(self.folder.records(cdr, key_dates, ddr, NOW)["ddr_built"], {"D2": "yes", "D5": "partial"})
        self.folder.check()
        greeting = build_view(self.folder, "internal")["cdrs"][3]["current"]
        self.assertEqual((greeting["id"], greeting["built"], greeting["ddrs"]), ("C5", "untracked", ["D7"]))

    def test_a_project_without_a_ddr_register_shows_build_state_as_not_tracked(self) -> None:
        cdr, key_dates, _ = write_registers(self.root, RECORDS["cdrs"])
        self.assertIn("or --no-ddr if the project keeps none", self.refused(cdr, key_dates, None))
        self.assertIsNone(self.folder.records(cdr, key_dates, None, NOW, no_ddr=True)["ddr_built"])
        self.folder.check()
        cdrs = build_view(self.folder, "internal")["cdrs"]
        self.assertEqual((cdrs[2]["current"]["built"], cdrs[3]["current"]["built"]), ("untracked", "untracked"))

    def test_a_missing_file_or_a_wrong_header_is_reported(self) -> None:
        old = write_register(self.root / "old.csv", ("id", "status", "title"), [])
        self.assertIn("old.csv: the header must be: id,status,raised,", self.refused(old, None, None, no_key_dates=True))
        self.assertIn("nowhere.csv: is missing", self.refused(None, self.root / "nowhere.csv", None, no_cdr=True))

    def test_malformed_cdr_rows_are_reported(self) -> None:
        rows = deepcopy(RECORDS["cdrs"])
        rows[0]["superseded_by"] = "C2"
        rows[1] |= {"decision": "Always.", "decided_by": people("Kit Vale")}
        rows[2] |= {"status": "closed", "raised": "asked", "decide_by": "29/01/2027"}
        rows[3] |= {"deciders": "Robin Harbour", "decided_by": '[{"name": "Kit Vale"}]'}
        rows[4] |= {"deciders": "[]", "ddrs": "D7, D9", "decided": ""}
        rows.append(C3 | {"id": "C2"})
        rows.append(C3 | {"id": "c7"})
        found = self.refused(*write_registers(self.root, rows))
        for problem in ("C1.superseded_by: 'C2' must name C1 in its supersedes",
                        "C4.supersedes: 'C1' must name C4 in its superseded_by",
                        "C2.decision: must be empty while the decision is open",
                        "C2.decided_by: must be [] while the decision is open",
                        "C3.status: must be one of open, decided, superseded",
                        "C3.raised: must be one of planned, requested",
                        "C3.decide_by: must be a date",
                        'C4.deciders: must be a JSON list of {"name": ..., "role": ...}',
                        "C4.decided_by[0].role: is missing",
                        "C5.deciders: must name the agreed deciders before the decision is made",
                        "C5.ddrs: must be DDR ids separated by semicolons",
                        "C5.decided: must be a date",
                        " C2: id is used twice",
                        " c7: id must look like C1"):
            self.assertIn(problem, found)

    def test_rows_that_supersede_each_other_in_a_loop_are_reported(self) -> None:
        rows = [C2 | {"status": "superseded", "supersedes": "C3", "superseded_by": "C3"},
                C3 | {"status": "superseded", "supersedes": "C2", "superseded_by": "C2"}]
        cdr, _, _ = write_registers(self.root, rows)
        self.assertIn("C2.supersedes: is part of a loop that never reaches a current row",
                      self.refused(cdr, None, None, no_key_dates=True))

    def test_malformed_key_dates_are_reported(self) -> None:
        dates = deepcopy(KEY_DATES)
        dates[0] |= {"id": "KD1", "deliver_on": "next week", "status": "late"}
        dates[1] |= {"deliverable": " ", "reviewers": '[{"name": "Kit Vale"}]'}
        dates[2]["id"] = "K2"
        found = self.refused(*write_registers(self.root, RECORDS["cdrs"], dates))
        for problem in (" KD1: id must look like K1", "KD1.deliver_on: must be a date",
                        "KD1.status: must be one of planned, delivered, reviewed", "K2.deliverable: must be non-empty text",
                        "K2.reviewers[0].role: is missing", " K2: id is used twice"):
            self.assertIn(problem, found)


class RegisterViewTest(FolderTest):
    def test_cdrs_are_chains_open_by_due_date_then_decided_latest_first(self) -> None:
        cdrs = build_view(self.folder, "internal")["cdrs"]
        self.assertEqual([ch["current"]["id"] for ch in cdrs], ["C3", "C2", "C4", "C5"])
        self.assertEqual([[row["id"] for row in ch["history"]] for ch in cdrs], [[], [], ["C1"], []])
        overdue, due_soon = cdrs[0]["current"], cdrs[1]["current"]
        self.assertEqual((overdue["overdue"], overdue["due_soon"]), (True, False))
        self.assertEqual((due_soon["overdue"], due_soon["due_soon"]), (False, True))
        self.assertEqual((overdue["decision"], overdue["deciders"]), (None, [{"name": "Lee Moor", "role": "IT manager"}]))

    def test_a_decided_cdr_shows_how_far_it_is_built_and_who_decided_outside_the_list(self) -> None:
        cdrs = build_view(self.folder, "internal")["cdrs"]
        reversal, greeting = cdrs[2], cdrs[3]["current"]
        self.assertEqual((reversal["current"]["built"], greeting["built"]), ("partly", "yes"))
        self.assertEqual((reversal["history"][0]["built"], cdrs[0]["current"]["built"]), (None, None))
        self.assertEqual((reversal["current"]["outside_deciders"], greeting["outside_deciders"]), (["Sam Pier"], []))
        self.edit("updates/draft.json", lambda d: d["records"]["ddr_built"].update({"D7": "no"}))
        self.assertEqual(build_view(self.folder, "internal")["cdrs"][3]["current"]["built"], "not_yet")

        def no_ddrs(d: dict[str, Any]) -> None:
            d["records"]["cdrs"][4]["ddrs"] = ""
            d["records"]["ddr_built"].pop("D7")

        self.edit("updates/draft.json", no_ddrs)
        self.assertEqual(build_view(self.folder, "internal")["cdrs"][3]["current"]["built"], "untracked")

    def test_moving_an_open_questions_date_is_not_a_reversal(self) -> None:
        self.folder.publish(NOW)
        latest = self.folder.publications()[-1]
        rows = deepcopy(RECORDS["cdrs"])
        rows[1] |= {"status": "superseded", "superseded_by": "C6"}
        rows.append(RECORDS["cdrs"][1] | {"id": "C6", "decide_by": "2027-02-26", "supersedes": "C2"})
        draft = DRAFT | {"compared_to": {"id": latest[0], "published_at": latest[1]["published_at"]},
                         "records": RECORDS | {"cdrs": rows}}
        (self.folder.root / "updates" / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
        view = build_view(self.folder, "internal")
        self.assertEqual(view["cdr_summary"]["revisions"], 2)
        self.assertEqual(view["cdr_summary"]["reversals"], 1)  # still only C4, which changed a decided C1
        self.assertEqual((view["history"][0]["moved"]["changed"], [r["id"] for r in view["history"][0]["moved"]["restated"]]),
                         ([], ["C6"]))

    def test_a_question_replaced_before_the_client_saw_it_is_theirs_only_as_it_now_stands(self) -> None:
        # Since the last update C2 was reworded as C6 and again as C7, and C8 was asked and reworded as C9.
        self.folder.publish(NOW)
        latest = self.folder.publications()[-1]
        rows = deepcopy(RECORDS["cdrs"])
        asked = rows[1]
        rows[1] = asked | {"status": "superseded", "superseded_by": "C6"}
        rows += [asked | {"id": "C6", "status": "superseded", "supersedes": "C2", "superseded_by": "C7"},
                 asked | {"id": "C7", "supersedes": "C6"},
                 asked | {"id": "C8", "status": "superseded", "superseded_by": "C9"}, asked | {"id": "C9", "supersedes": "C8"}]
        draft = DRAFT | {"compared_to": {"id": latest[0], "published_at": latest[1]["published_at"]},
                         "records": RECORDS | {"cdrs": rows}}
        (self.folder.root / "updates" / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
        team = build_view(self.folder, "internal")
        self.folder.publish(NOW.replace(hour=17))
        client = build_view(self.folder, "client")
        histories = [{ch["current"]["id"]: [h["id"] for h in ch["history"]] for ch in view["cdrs"]} for view in (client, team)]
        self.assertEqual([v["cdr_summary"]["revisions"] for v in (client, team)], [2, 4])
        self.assertEqual([v["cdr_summary"]["reversals"] for v in (client, team)], [1, 1])
        self.assertEqual([(h["C7"], h["C9"]) for h in histories], [(["C2"], []), (["C2", "C6"], ["C8"])])
        moved = client["history"][0]["moved"]
        self.assertEqual([(row["id"], row["supersedes"]) for row in moved["restated"]], [("C7", "C2")])
        self.assertEqual([row["id"] for row in moved["new_decisions"]], ["C9"])

    def test_a_decision_is_listed_as_decided_even_when_reworded_first_or_changed_again(self) -> None:
        self.folder.publish(NOW)
        latest = self.folder.publications()[-1]
        rows = deepcopy(RECORDS["cdrs"])
        asked = rows[1]
        made = {"status": "decided", "decision": "Always.", "decided": "2027-02-10", "decided_by": people("Kit Vale")}
        rows[1] = asked | {"status": "superseded", "superseded_by": "C6"}
        rows += [asked | made | {"id": "C6", "supersedes": "C2"},
                 asked | made | {"id": "C7", "status": "superseded", "superseded_by": "C8"},
                 asked | made | {"id": "C8", "decision": "Never.", "supersedes": "C7"}]
        draft = DRAFT | {"compared_to": {"id": latest[0], "published_at": latest[1]["published_at"]},
                         "records": RECORDS | {"cdrs": rows}}
        (self.folder.root / "updates" / "draft.json").write_text(json.dumps(draft), encoding="utf-8")
        moved = build_view(self.folder, "internal")["history"][0]["moved"]
        self.assertEqual({key: [row["id"] for row in moved[key]] for key in ("decided", "changed", "restated", "new_decisions")},
                         {"decided": ["C6", "C7"], "changed": ["C8"], "restated": [], "new_decisions": []})

    def test_a_key_date_may_have_no_review_date_or_reviewers_yet(self) -> None:
        dates = [row | {"review_by": "", "reviewers": "[]", "status": "delivered"} for row in RECORDS["key_dates"]]
        self.folder.records(*write_registers(self.root, RECORDS["cdrs"], dates), NOW)
        shown = build_view(self.folder, "internal")["key_dates"]
        self.assertEqual({(k["review_by"], k["review_overdue"]) for k in shown}, {(None, False)})

    def test_the_summary_counts_current_decisions_and_every_reversal(self) -> None:
        self.assertEqual(build_view(self.folder, "internal")["cdr_summary"],
                         {"open": 2, "due_soon": 1, "decided": 2, "revisions": 1, "reversals": 1, "outside": 1})

    def test_key_dates_show_their_slip_and_late_reviews(self) -> None:
        dates = build_view(self.folder, "internal")["key_dates"]
        self.assertEqual([(k["id"], k["slip_days"], k["review_overdue"], k["delivery_overdue"]) for k in dates],
                         [("K1", 0, True, False), ("K2", 14, False, False), ("K3", 0, False, False)])
        self.assertEqual(dates[1]["reviewers"][1], {"name": "Kit Vale", "role": "Operations director"})
        self.edit("updates/draft.json", lambda d: d["records"]["key_dates"][1].update({"deliver_on": "2027-02-04"}))
        late = build_view(self.folder, "internal")["key_dates"][1]
        self.assertEqual((late["id"], late["delivery_overdue"]), ("K2", True))

    def test_our_own_leave_clashes_with_deliveries_and_milestones(self) -> None:
        away = {"id": "jo-march", "name": "Jo Tern", "side": "unity", "start": "2027-02-24", "end": "2027-03-15"}
        self.edit("updates/draft.json", lambda d: d["leave"].extend([away, away | {"id": "lee-march",
                                                                                   "name": "Lee Moor", "side": "client"}]))
        leave = {entry["id"]: entry["clashes"] for entry in build_view(self.folder, "internal")["leave"]}
        self.assertEqual(leave["jo-march"], [
            {"kind": "key_date", "id": "K2", "text": "Delivery of Answer engine prototype"},
            {"kind": "milestone", "id": "release-1", "text": "Milestone: Release 1"},
        ])
        self.assertEqual(leave["lee-march"], [])

    def test_leave_shows_the_reviews_and_decisions_it_clashes_with(self) -> None:
        leave = build_view(self.folder, "internal")["leave"]
        self.assertEqual([entry["id"] for entry in leave], ["kit-half-term", "robin-feb", "jo-may"])
        self.assertEqual([entry["clashes"] for entry in leave], [
            [{"kind": "decision", "id": "C2", "text": "Decision due: Staff editing of answers"}],
            [{"kind": "key_date", "id": "K2", "text": "Review of Answer engine prototype"}],
            [],
        ])

    def test_the_client_view_carries_no_tracker_issues_or_ddr_ids(self) -> None:
        client = build_view(self.folder, "client")
        self.assertEqual([ch["current"]["id"] for ch in client["cdrs"]], ["C3", "C2", "C1"])
        text = json.dumps(client)
        for leak in ("tracker_issue", '"ddrs"', "BA-20", "BA-21", "BA-22", "D2"):
            self.assertNotIn(leak, text)
        decided = build_view(self.folder, "internal")["cdrs"][2]["current"]
        self.assertEqual((decided["tracker_issue"], decided["ddrs"]), ("BA-23", ["D2", "D5"]))


class PageTest(FolderTest):
    def test_embedded_data_cannot_open_or_close_a_tag(self) -> None:
        headline = "Ends </script><b>early <!--<script>"
        self.edit("updates/draft.json", lambda d: d.update({"headline": headline}))
        page = render(build_view(self.folder, "internal"), self.fonts())
        self.assertNotIn("</script><b>", page)
        self.assertNotIn("<!--<script>", page)
        self.assertIn("\\u003c/script>\\u003cb>early \\u003c!--\\u003cscript>", page)

    def test_template_slots_are_filled_once(self) -> None:
        self.edit("project.json", lambda p: p.update({"name": "Assistant {{data}}"}))
        page = render(build_view(self.folder, "internal"), self.fonts())
        self.assertIn("<title>Harbour &amp; Vale: Assistant {{data}} - progress</title>", page)

    def test_the_build_refuses_a_fonts_folder_without_the_brand_fonts(self) -> None:
        empty = self.root / "no-fonts"
        empty.mkdir()
        with self.assertRaises(DataError) as caught:
            write_pages(self.folder, self.root / "pages", empty)
        self.assertIn("UASaansSaansVF.ttf, UASaansMono-Medium.otf", str(caught.exception))

    def test_the_page_carries_the_brand_fonts(self) -> None:
        page = render(build_view(self.folder, "internal"), self.fonts())
        self.assertIn('font-family: "UA Saans"; src: url(data:font/ttf;base64,', page)

    def test_the_client_page_opens_the_same_one_page_version_and_the_internal_page_has_none(self) -> None:
        client = build_view(self.folder, "client")
        def held(page: str) -> dict[str, Any]:
            return json.loads(page.split('type="application/json">')[1].split("</script>")[0])
        inside = held(render(client, self.fonts()))["one_page"]
        self.assertNotIn("@font-face", inside)
        self.assertEqual(held(inside), brief_view(client) | {"inside": True})
        self.assertNotIn("one_page", held(render(build_view(self.folder, "internal"), self.fonts())))

    def test_the_brief_includes_only_the_standalone_renderer(self) -> None:
        page = render(brief_view(build_view(self.folder, "client")), self.fonts())
        self.assertIn('class="tile"', page)
        self.assertIn("Export as PDF", page)
        for hidden in ("Past updates", "data-tab", "data-step", "<nav", "<details", "subtasks",
                       "linear.app", "BA-1", "override", "tracker_issue", "ddrs", "cdrs", "gantt"):
            self.assertNotIn(hidden, page)

    def test_both_pages_are_written_once_an_update_is_published(self) -> None:
        written, problems = write_pages(self.folder, self.root / "pages", self.fonts())
        self.assertEqual(problems, [])
        self.assertEqual([p.name for p in written],
                         ["booking-assistant-client.html", "booking-assistant-brief.html", "booking-assistant-internal.html"])

    def test_a_preview_shows_the_draft_as_published_and_publishes_nothing(self) -> None:
        written = write_preview(self.folder, self.root / "pages", self.fonts(), NOW)
        self.assertEqual([p.name for p in written],
                         ["booking-assistant-client-preview.html", "booking-assistant-brief-preview.html"])
        self.assertIn(DRAFT["headline"], written[0].read_text(encoding="utf-8"))
        self.assertEqual(len(self.folder.publications()), 2)
        self.assertEqual(self.folder.draft(), DRAFT)

    def test_a_preview_says_so_and_a_published_page_does_not(self) -> None:
        preview = write_preview(self.folder, self.root / "pages", self.fonts(), NOW)
        written, _ = write_pages(self.folder, self.root / "pages", self.fonts())
        self.assertEqual(['"preview": true' in page.read_text(encoding="utf-8") for page in [*preview, *written]],
                         [True, True, False, False, False])

    def test_the_codes_own_notes_stay_out_of_the_page(self) -> None:
        page = render(build_view(self.folder, "client"), self.fonts())
        self.assertNotRegex(page, r"(?m)^\s*//|/\*")

    def test_a_pdf_that_fails_still_leaves_the_pages_listed(self) -> None:
        out, err = io.StringIO(), io.StringIO()
        with patch("shutil.which", return_value=None), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["build", str(self.folder.root), "--fonts", str(self.fonts()), "--out", str(self.root / "pages"), "--pdf"])
        self.assertEqual((code, out.getvalue().count(".html")), (1, 3))
        self.assertIn("booking-assistant-client.pdf was not written", err.getvalue())

    def test_a_browser_that_hangs_is_passed_over_for_the_next(self) -> None:
        page = self.root / "page.html"
        page.write_text("<p>Hello</p>", encoding="utf-8")
        used = []

        def run(command: list[str], **_: Any) -> None:
            used.append(command[0])
            if len(used) == 1:
                raise subprocess.TimeoutExpired(command, 40)
            page.with_suffix(".pdf").write_bytes(b"%PDF")

        with patch("shutil.which", side_effect=lambda name: name if name in ("chromium", "microsoft-edge") else None), \
                patch("subprocess.run", run):
            self.assertEqual(write_pdf(page), page.with_suffix(".pdf"))
        self.assertEqual(used, ["chromium", "microsoft-edge"])

    def test_a_machine_with_no_browser_is_told_so(self) -> None:
        with patch("shutil.which", return_value=None), self.assertRaises(DataError) as caught:
            write_pdf(self.root / "page.html")
        self.assertIn("Google Chrome or Microsoft Edge is needed, and neither was found", str(caught.exception))

    def test_an_unfinished_draft_stops_only_the_internal_page(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"headline": ""}))
        written, problems = write_pages(self.folder, self.root / "pages", self.fonts())
        self.assertEqual([p.name for p in written], ["booking-assistant-client.html", "booking-assistant-brief.html"])
        self.assertIn("internal page not built: updates/draft.json.headline: must be non-empty text", problems)

    def test_an_unfinished_plan_stops_only_the_internal_page(self) -> None:
        self.edit("plan.json", lambda plan: plan["groups"][0]["tasks"][0].update({"end": "2030-01-01"}))
        written, problems = write_pages(self.folder, self.root / "pages", self.fonts())
        self.assertEqual([p.name for p in written], ["booking-assistant-client.html", "booking-assistant-brief.html"])
        self.assertIn("internal page not built", problems[0])

    def test_no_client_page_before_the_first_publication(self) -> None:
        for path in (self.folder.root / "updates" / "published").glob("*.json"):
            path.unlink()
        self.edit("updates/draft.json", lambda d: d.update({"compared_to": None}))
        written, _ = write_pages(self.folder, self.root / "pages", self.fonts())
        self.assertEqual([p.name for p in written], ["booking-assistant-internal.html"])


class EdgeTest(FolderTest):
    def test_only_plain_dates_are_accepted(self) -> None:
        self.edit("plan.json", lambda p: p["milestones"][0].update({"date": "20270315"}))
        self.assertIn("milestones[0].date: must be a date, YYYY-MM-DD", self.problems())

    def test_malformed_and_misshapen_files_are_reported_not_raised(self) -> None:
        (self.folder.root / "plan.json").write_text("{ not json", encoding="utf-8")
        self.assertIn("plan.json: is not valid JSON", self.problems())
        (self.folder.root / "project.json").write_text("[]", encoding="utf-8")
        self.assertIn("project.json: must be an object", self.problems())

    def test_moving_the_engagement_leaves_published_updates_valid(self) -> None:
        self.edit("project.json", lambda p: p.update({"start": "2027-01-11"}))
        self.edit("plan.json", lambda p: p["groups"][0]["tasks"][0].update({"start": "2027-01-11"}))
        self.edit("updates/draft.json", lambda d: d.update({"compared_to": d["compared_to"]}))
        found = self.problems()
        self.assertNotIn("published", found)
        self.assertIn("task 'map-booking-data': moved from 2027-01-04 - 2027-01-29", found)

    def test_a_moved_task_needs_its_reason(self) -> None:
        self.edit("plan.json", lambda p: p["groups"][1]["tasks"][1].update({"end": "2027-04-16"}))
        self.assertIn("task 'staff-screen': moved from 2027-02-15 - 2027-04-09", self.problems())

    def test_updates_must_chain_to_the_publication_before_them(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"compared_to": None}))
        self.assertIn("updates/draft.json.compared_to: must be {", self.problems())

    def test_a_publication_must_match_its_file_name(self) -> None:
        self.edit("updates/published/20270122T150000Z.json",
                  lambda u: u.update({"published_at": "2027-01-23T15:00:00Z"}))
        self.assertIn("20270122T150000Z.json.published_at: must match the file name", self.problems())

    def test_blockers_must_be_current(self) -> None:
        self.edit("updates/draft.json", lambda d: d["blockers"][0].update({"since": "2027-03-01"}))
        self.assertIn("blockers[0].since: 2027-03-01 is after the update's date", self.problems())

    def test_a_blocker_and_a_question_need_only_what_the_old_tool_asked_for(self) -> None:
        def bare(d: dict[str, Any]) -> None:
            d["blockers"] = [{"id": "go-live", "summary": "The client coordinates the go-live", "side": "client"}]
            d["questions"] = [{"id": "intro-line", "question": "Approve the intro line"}]

        self.edit("updates/draft.json", bare)
        self.folder.check()
        view = build_view(self.folder, "internal")
        blocker = view["blockers"][0]
        self.assertEqual({k: blocker[k] for k in ("owner", "since", "waiting_days", "holds_up", "why_it_matters")},
                         {"owner": None, "since": None, "waiting_days": None, "holds_up": [], "why_it_matters": None})
        self.assertEqual([(a["kind"], a["name"], a["who"], a["note"]) for a in (view["asks"][0], view["asks"][-1])],
                         [("blocker", "The client coordinates the go-live", None, None),
                          ("question", "Approve the intro line", None, None)])

    def test_an_owner_given_only_as_an_organisation_is_allowed_and_listed_for_naming(self) -> None:
        for owner in ("Harbour & Vale", "Unity and Harbour & Vale", "unity advisory"):
            with self.subTest(owner=owner):
                self.edit("plan.json", lambda p, owner=owner: p["deliverables"][1].update({"owner": owner}))
                self.folder.check()
                self.assertEqual(self.folder.unnamed_owners(), [f"plan.json deliverable test-accounts.owner: {owner}"])
        self.edit("plan.json", lambda p: p["deliverables"][1].update({"owner": "IT manager and Harbour & Vale IT"}))
        self.assertEqual(self.folder.unnamed_owners(), [])
        self.edit("updates/draft.json", lambda d: d["blockers"][0].update({"owner": "Harbour & Vale"}))
        self.assertEqual(self.folder.unnamed_owners(), ["updates/draft.json blockers test-accounts.owner: Harbour & Vale"])

    def test_a_blocker_cannot_wait_for_a_finished_deliverable(self) -> None:
        done = {"status": "completed", "reason": "Accounts arrived", "since": "2027-02-04"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"test-accounts": done}))
        self.assertIn("the deliverable it waits for is complete", self.problems())

    def test_two_client_blockers_on_one_deliverable_both_show_in_its_place(self) -> None:
        second = DRAFT["blockers"][0] | {"id": "second-wait", "summary": "VPN access for the booking system"}
        self.edit("updates/draft.json", lambda d: d["blockers"].append(second))
        asks = build_view(self.folder, "internal")["asks"]
        self.assertEqual([(a["kind"], a["name"]) for a in asks if a["kind"] in ("blocker", "work")], [
            ("blocker", "Test accounts for the booking system"), ("blocker", "VPN access for the booking system"),
            ("work", "Early testers named")])

    def test_a_changed_id_kind_is_a_removal_and_an_addition(self) -> None:
        def promote(plan: dict[str, Any]) -> None:
            task = plan["groups"][1]["tasks"][1]
            task["subtasks"] = []
            plan["groups"][1]["tasks"].append({"id": "first-designs", "name": "First designs",
                                               "start": "2027-02-15", "end": "2027-03-05", "subtasks": []})

        self.edit("plan.json", promote)
        override = {"status": "not_started", "reason": "Planned", "since": "2027-02-05"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"staff-screen": override}))
        moved = build_view(self.folder, "internal")["history"][0]["moved"]
        self.assertIn("first-designs", [i["id"] for i in moved["added"]])
        self.assertIn("first-designs", [i["id"] for i in moved["removed"]])

    def test_going_backwards_is_reported(self) -> None:
        self.edit("updates/draft.json", lambda d: d["issue_states"].update({"BA-1": "started"}))
        moved = build_view(self.folder, "internal")["history"][0]["moved"]
        self.assertIn("list-sources", [i["id"] for i in moved["went_back"]])

    def test_a_blocked_step_blocks_its_task(self) -> None:
        blocked = {"status": "blocked", "reason": "Waiting on accounts", "since": "2027-02-01"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"answer-tests": blocked}))
        engine = build_view(self.folder, "internal")["groups"][1]["tasks"][0]
        self.assertEqual(engine["status"], "blocked")

    def test_moved_needs_this_weeks_linear_states(self) -> None:
        (self.folder.root / "updates" / "draft.json").unlink()
        self.folder.start(date(2027, 2, 5), NOW)
        self.folder.records(*write_registers(self.root, RECORDS["cdrs"]), NOW)
        with self.assertRaises(DataError) as caught:
            moved_in_draft(self.folder)
        self.assertIn("run tick first", str(caught.exception))

    def test_tick_flags_task_overrides_too(self) -> None:
        override = {"status": "blocked", "reason": "Waiting on accounts", "since": "2027-02-01"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"answer-engine": override}))
        notes = self.folder.tick(DRAFT["issue_states"], NOW)
        self.assertIn("Review override 'answer-engine': its Linear issues have moved since the last update.", notes)

    def test_a_publication_is_never_replaced(self) -> None:
        draft = (self.folder.root / "updates" / "draft.json").read_text(encoding="utf-8")
        self.folder.publish(NOW)
        (self.folder.root / "updates" / "draft.json").write_text(draft, encoding="utf-8")
        self.edit("updates/draft.json", lambda d: d.update({"compared_to": {
            "id": "20270205T160000Z", "published_at": "2027-02-05T16:00:00Z"}}))
        with self.assertRaises(FileExistsError):
            self.folder.publish(NOW)
        self.assertEqual(list((self.folder.root / "updates" / "published").glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()

"""Offline tests for the progress folder: checks, statuses, the weekly steps, the views and the pages.

Run from progress-updates/app: uv run python -m unittest discover -s tests
"""

from __future__ import annotations

import json
import tempfile
import unittest
from copy import deepcopy
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from fixture import DECISIONS, DRAFT, PLAN, REVERSAL, make_folder, write_decisions

from progress_updates.build import render, write_pages
from progress_updates.cli import moved_in_draft
from progress_updates.folder import ProgressFolder
from progress_updates.model import DataError
from progress_updates.status import resolve
from progress_updates.view import build_view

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

    def test_decision_rows_follow_their_status(self) -> None:
        rows = deepcopy(DECISIONS)
        rows[0]["decision"] = ""
        rows[1]["decided_by"] = "Operations director"
        rows[1]["locks_at"] = "release-9"
        write_decisions(self.folder.root / "decisions.csv", rows)
        found = self.problems()
        self.assertIn("CDR-1.decision: must be non-empty text", found)
        self.assertIn("CDR-2.decided_by: must be empty while the decision is open", found)
        self.assertIn("CDR-2.locks_at: 'release-9' is not a milestone", found)

    def test_a_published_update_is_checked_against_its_own_plan(self) -> None:
        # The draft's plan has moved the answer engine; the published updates keep the old dates.
        self.folder.check()
        first = self.folder.publications()[0][1]
        self.assertEqual(first["plan"]["groups"][1]["tasks"][0]["end"], "2027-03-12")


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
        moved = self.folder.tick(DRAFT["issue_states"] | {"BA-4": "completed"}, NOW)
        self.assertEqual(moved, ["answer-rules"])

    def test_publish_freezes_the_plan_and_decisions(self) -> None:
        publication_id = self.folder.publish(NOW)
        self.assertEqual(publication_id, "20270205T160000Z")
        self.assertIsNone(self.folder.draft())
        frozen = self.folder.publications()[-1][1]
        self.assertEqual(frozen["state"], "published")
        self.assertEqual(frozen["plan"]["groups"][1]["tasks"][0]["end"], "2027-03-26")
        self.assertEqual([row["id"] for row in frozen["decisions"]], ["CDR-1", "CDR-2"])
        self.folder.check()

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
        self.assertEqual([b["waiting_days"] for b in accounts["blockers"]], [21])
        engine = view["groups"][1]["tasks"][0]
        self.assertEqual(engine["waiting_on_client"], ["Test accounts for the booking system"])
        self.assertEqual(engine["baseline"], {"start": "2027-01-18", "end": "2027-03-12"})
        self.assertTrue(engine["changed"])

    def test_items_with_no_agreed_date_are_kept_and_listed_last(self) -> None:
        self.edit("plan.json", lambda p: p["deliverables"][1].update({"due": None}))
        rows = deepcopy(DECISIONS)
        rows[1]["needed_by"] = ""
        write_decisions(self.folder.root / "decisions.csv", rows)
        view = build_view(self.folder, "internal")
        accounts = view["deliverables"][-1]
        self.assertEqual((accounts["id"], accounts["due"], accounts["overdue"]), ("test-accounts", None, False))
        self.assertEqual(view["decisions"][1]["needed_by"], None)

    def test_a_display_form_needs_a_date(self) -> None:
        self.edit("plan.json", lambda p: p["deliverables"][1].update({"due": None, "when": "Soon"}))
        self.assertIn("deliverables[1].when: needs a due date to stand for", self.problems())

    def test_coming_up_covers_four_weeks_from_the_update(self) -> None:
        weeks = build_view(self.folder, "internal")["coming_up"]
        self.assertEqual([w["start"] for w in weeks], ["2027-02-01", "2027-02-08", "2027-02-15", "2027-02-22"])
        self.assertEqual([i["kind"] for i in weeks[1]["items"]], ["decision"])
        self.assertEqual([i["text"] for i in weeks[2]["items"]], ["Staff screen"])

    def test_history_reports_what_moved(self) -> None:
        moved = build_view(self.folder, "internal")["history"][0]["moved"]
        self.assertEqual([i["id"] for i in moved["completed"]], ["map-booking-data", "field-map", "data-map"])
        self.assertEqual(moved["replanned"][0]["reason"], "Test accounts arrived three weeks late.")
        self.assertEqual([d["id"] for d in moved["new_decisions"]], ["CDR-2"])


class PageTest(FolderTest):
    def test_embedded_data_cannot_open_or_close_a_tag(self) -> None:
        headline = "Ends </script><b>early <!--<script>"
        self.edit("updates/draft.json", lambda d: d.update({"headline": headline}))
        page = render(build_view(self.folder, "internal"))
        self.assertNotIn("</script><b>", page)
        self.assertNotIn("<!--<script>", page)
        self.assertIn("\\u003c/script>\\u003cb>early \\u003c!--\\u003cscript>", page)

    def test_template_slots_are_filled_once(self) -> None:
        self.edit("project.json", lambda p: p.update({"name": "Assistant {{data}}"}))
        page = render(build_view(self.folder, "internal"))
        self.assertIn("<title>Harbour &amp; Vale: Assistant {{data}} - progress</title>", page)

    def test_both_pages_are_written_once_an_update_is_published(self) -> None:
        written, problems = write_pages(self.folder, self.root / "pages")
        self.assertEqual(problems, [])
        self.assertEqual([p.name for p in written],
                         ["booking-assistant-client.html", "booking-assistant-internal.html"])

    def test_an_unfinished_draft_stops_only_the_internal_page(self) -> None:
        self.edit("updates/draft.json", lambda d: d.update({"headline": ""}))
        written, problems = write_pages(self.folder, self.root / "pages")
        self.assertEqual([p.name for p in written], ["booking-assistant-client.html"])
        self.assertIn("internal page not built: updates/draft.json.headline: must be non-empty text", problems)

    def test_no_client_page_before_the_first_publication(self) -> None:
        for path in (self.folder.root / "updates" / "published").glob("*.json"):
            path.unlink()
        self.edit("updates/draft.json", lambda d: d.update({"compared_to": None}))
        written, _ = write_pages(self.folder, self.root / "pages")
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

    def test_the_decision_record_is_required(self) -> None:
        (self.folder.root / "decisions.csv").unlink()
        self.assertIn("decisions.csv: is missing", self.problems())

    def test_a_byte_order_mark_in_the_decision_record_is_accepted(self) -> None:
        path = self.folder.root / "decisions.csv"
        path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
        self.folder.check()

    def test_every_decision_date_is_checked_and_replacements_point_at_reopened_rows(self) -> None:
        rows = deepcopy(DECISIONS)
        rows[1] |= {"status": "withdrawn", "decided_on": "soon"}
        rows.append(DECISIONS[1] | {"id": "CDR-3", "supersedes": "CDR-1"})
        rows.append(DECISIONS[1] | {"id": "CDR-4", "supersedes": "CDR-4"})
        write_decisions(self.folder.root / "decisions.csv", rows)
        found = self.problems()
        self.assertIn("CDR-2.decided_on: must be a date", found)
        self.assertIn("CDR-3.supersedes: 'CDR-1' must be marked reopened", found)
        self.assertIn("CDR-4.supersedes: 'CDR-4' is not another row in the record", found)

    def test_a_change_records_who_asked_and_when(self) -> None:
        rows = deepcopy(REVERSAL)
        rows[2] |= {"requested_by": "", "requested_on": "", "rework_days": "a lot"}
        rows[1] |= {"requested_by": "Operations director"}
        write_decisions(self.folder.root / "decisions.csv", rows)
        found = self.problems()
        self.assertIn("CDR-3.requested_by: must be non-empty text", found)
        self.assertIn("CDR-3.requested_on: must be non-empty text", found)
        self.assertIn("CDR-3.rework_days: must be a number of working days", found)
        self.assertIn("CDR-2.requested_by: belongs only on a row that changes an earlier decision", found)

    def test_a_change_shows_its_cost_its_timing_and_who_decided(self) -> None:
        write_decisions(self.folder.root / "decisions.csv", REVERSAL)
        view = build_view(self.folder, "internal")
        change = view["decisions"][2]["change"]
        self.assertEqual((change["reverses"], change["requested_by"], change["rework_days"], change["late"]),
                         ("CDR-1", "Operations director", 4.5, True))
        self.assertTrue(view["decisions"][2]["decided_by_someone_else"])
        self.assertFalse(view["decisions"][0]["decided_by_someone_else"])
        self.assertEqual(view["decisions"][0]["consulted"], ["Data protection lead"])
        self.assertEqual(view["decisions"][0]["replaced_by"], "CDR-3")
        self.assertEqual(view["decision_summary"], {"made": 2, "changed": 1, "late_changes": 1, "rework_days": 4.5,
                                                    "rework_unknown": 0, "decided_by_someone_else": 1})

    def test_who_decides_what_is_shown_and_checked(self) -> None:
        owners = [{"area": "Screen designs", "owner": "Operations director", "consulted": ["Team leads"]}]
        self.edit("plan.json", lambda p: p.update({"decision_owners": owners}))
        self.assertEqual(build_view(self.folder, "client")["decision_owners"], [])
        self.assertEqual(build_view(self.folder, "internal")["decision_owners"], owners)
        self.edit("plan.json", lambda p: p.update({"decision_owners": [{"area": "Screens", "owner": ""}]}))
        found = self.problems()
        self.assertIn("decision_owners[0].owner: must be non-empty text", found)
        self.assertIn("decision_owners[0].consulted: is missing", found)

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
        self.assertEqual(view["questions"], [{"id": "intro-line", "question": "Approve the intro line",
                                              "answer_owner": None, "unlocks": None}])

    def test_an_owner_given_only_as_an_organisation_is_allowed_and_listed_for_naming(self) -> None:
        for owner in ("Harbour & Vale", "Unity and Harbour & Vale", "unity advisory"):
            with self.subTest(owner=owner):
                write_decisions(self.folder.root / "decisions.csv", [dict(DECISIONS[1], decision_owner=owner)])
                self.folder.check()
                self.assertEqual(self.folder.unnamed_owners(), [f"decisions.csv CDR-2.decision_owner: {owner}"])
        named = dict(DECISIONS[1], decision_owner="Operations director and Harbour & Vale IT")
        write_decisions(self.folder.root / "decisions.csv", [named])
        self.assertEqual(self.folder.unnamed_owners(), [])
        self.edit("updates/draft.json", lambda d: d["blockers"][0].update({"owner": "Harbour & Vale"}))
        self.assertEqual(self.folder.unnamed_owners(), ["updates/draft.json blockers test-accounts.owner: Harbour & Vale"])

    def test_a_blocker_cannot_wait_for_a_finished_deliverable(self) -> None:
        done = {"status": "completed", "reason": "Accounts arrived", "since": "2027-02-04"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"test-accounts": done}))
        self.assertIn("the deliverable it waits for is complete", self.problems())

    def test_two_client_blockers_on_one_deliverable_both_show(self) -> None:
        second = DRAFT["blockers"][0] | {"id": "second-wait", "summary": "VPN access for the booking system"}
        self.edit("updates/draft.json", lambda d: d["blockers"].append(second))
        accounts = next(d for d in build_view(self.folder, "internal")["deliverables"] if d["id"] == "test-accounts")
        self.assertEqual([b["id"] for b in accounts["blockers"]], ["test-accounts", "second-wait"])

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
        with self.assertRaises(DataError) as caught:
            moved_in_draft(self.folder)
        self.assertIn("run tick first", str(caught.exception))

    def test_tick_flags_task_overrides_too(self) -> None:
        override = {"status": "blocked", "reason": "Waiting on accounts", "since": "2027-02-01"}
        self.edit("updates/draft.json", lambda d: d["overrides"].update({"answer-engine": override}))
        moved = self.folder.tick(DRAFT["issue_states"], NOW)
        self.assertIn("answer-engine", moved)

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

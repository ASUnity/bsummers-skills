"""Shape a progress folder into the data one page renders.

The internal page shows the draft if there is one and keeps Linear links, override reasons and the
CDRs' tracker issues and DDR ids. The client page shows the latest published update only, and those
fields are never added to it, so they cannot leak through the page's embedded data.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any, Literal

from .folder import ProgressFolder
from .history import Snapshot, drift, moved
from .model import DataError, cdr_chains, cdr_ddrs

Audience = Literal["internal", "client"]
_WEEKS_AHEAD = 4
_DUE_SOON_DAYS = 14
_CHANGED_KEYS = ("completed", "started", "blocked", "unblocked", "went_back", "replanned", "added")


def build_view(folder: ProgressFolder, audience: Audience) -> dict[str, Any]:
    internal = audience == "internal"
    # The client page needs only published updates, so an unfinished draft never blocks it.
    folder.check(include_draft=internal)
    project = folder.project()
    publications = folder.publications()
    draft = folder.draft() if internal else None
    if draft is None:
        if not publications:
            raise DataError(["there is no published update yet"])
        current = publications[-1][1]
    else:
        current = draft
    snapshots = [(pid, update, folder.snapshot(update)) for pid, update in publications]
    now = folder.snapshot(current)
    previous, previous_as_of = _previous(snapshots, current)
    changed = _changed_ids(moved(previous, now)) if previous else set()

    # A published update keeps the name and dates it was published with; only the addresses are today's.
    if current["state"] == "published":
        project = project | current["project"]
    as_of = date.fromisoformat(current["as_of"])
    start, end = date.fromisoformat(project["start"]), date.fromisoformat(project["end"])
    workspace = project["linear_workspace_url"].rstrip("/")
    blockers = current["blockers"]
    tasks_by_id = {t["id"]: t for g in now.plan["groups"] for t in g["tasks"]}

    def source(item_id: str) -> dict[str, Any] | None:
        if not internal:
            return None
        resolved = now.statuses[item_id]
        if "override" in resolved:
            override = resolved["override"]
            return {"override": {"reason": override["reason"], "since": override["since"]}}
        if "issues" in resolved:
            return {"issues": [{"id": i["id"], "state": i["state"], "url": f"{workspace}/issue/{i['id']}"}
                               for i in resolved["issues"]]}
        return None

    def blocker_view(blocker: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": blocker["id"], "summary": blocker["summary"], "side": blocker["side"],
            "owner": blocker.get("owner"), "since": blocker.get("since"),
            "waiting_days": (as_of - date.fromisoformat(blocker["since"])).days if "since" in blocker else None,
            "holds_up": [tasks_by_id[t]["name"] for t in blocker.get("holds_up", [])],
            "why_it_matters": blocker.get("why_it_matters"),
            "deliverable": blocker.get("deliverable"),
        }

    waiting_on_client: dict[str, list[str]] = {}
    blockers_by_deliverable: dict[str, list[dict[str, Any]]] = {}
    for blocker in blockers:
        if blocker["side"] == "client":
            for task_id in blocker.get("holds_up", []):
                waiting_on_client.setdefault(task_id, []).append(blocker["summary"])
        if "deliverable" in blocker:
            blockers_by_deliverable.setdefault(blocker["deliverable"], []).append(blocker_view(blocker))

    groups = []
    for group in now.plan["groups"]:
        tasks = []
        for task in group["tasks"]:
            status = now.statuses[task["id"]]["status"]
            changes = task.get("changes", [])
            tasks.append({
                "id": task["id"], "name": task["name"], "summary": task.get("summary"),
                "start": task["start"], "end": task["end"],
                "status": status,
                "late": status != "completed" and date.fromisoformat(task["end"]) < as_of,
                "waiting_on_client": waiting_on_client.get(task["id"], []),
                "baseline": ({"start": changes[0]["start_was"], "end": changes[0]["end_was"]}
                             if changes else None),
                "changed": task["id"] in changed,
                "source": source(task["id"]),
                "subtasks": [{
                    "id": s["id"], "name": s["name"], "status": now.statuses[s["id"]]["status"],
                    "changed": s["id"] in changed, "source": source(s["id"]),
                } for s in task["subtasks"]],
            })
        groups.append({"id": group["id"], "name": group["name"], "summary": group.get("summary"), "tasks": tasks})

    deliverables = []
    # Undated deliverables ("no date agreed") come after every dated one.
    for item in sorted(now.plan["deliverables"], key=lambda d: (d["due"] is None, d["due"] or "")):
        status = now.statuses[item["id"]]["status"]
        deliverables.append({
            "id": item["id"], "name": item["name"], "from": item["from"], "owner": item.get("owner"),
            "due": item["due"], "when": item.get("when"), "status": status,
            "overdue": (status != "completed" and item["due"] is not None
                        and date.fromisoformat(item["due"]) < as_of),
            "task": tasks_by_id[item["task"]]["name"] if "task" in item else None,
            "blockers": blockers_by_deliverable.get(item["id"], []),
            "changed": item["id"] in changed, "source": source(item["id"]),
        })

    milestones: list[dict[str, Any]] = [{
        "id": m["id"], "name": m["name"], "detail": m.get("detail"), "date": m["date"],
        "when": m.get("when"), "status": now.statuses[m["id"]]["status"],
        "overdue": now.statuses[m["id"]]["status"] != "completed" and date.fromisoformat(m["date"]) < as_of,
    } for m in sorted(now.plan["milestones"], key=lambda m: m["date"])]

    records = current["records"]
    due_soon_until = (as_of + timedelta(days=_DUE_SOON_DAYS)).isoformat()

    def cdr_view(row: dict[str, str]) -> dict[str, Any]:
        deciders, decided_by = json.loads(row["deciders"]), json.loads(row["decided_by"])
        agreed = {_name(person["name"]) for person in deciders}
        is_open, decide_by = row["status"] == "open", row["decide_by"] or None
        found = {
            "id": row["id"], "status": row["status"], "raised": row["raised"], "subject": row["subject"],
            "question": row["question"], "options": row["options"] or None,
            "recommendation": row["recommendation"] or None, "deciders": deciders, "decide_by": decide_by,
            "decision": row["decision"] or None, "rationale": row["rationale"] or None,
            "decided": row["decided"] or None, "decided_by": decided_by, "evidence": row["evidence"] or None,
            "milestone": row["milestone"] or None,
            "built": _built(row, records["ddr_built"]),
            "outside_deciders": [p["name"] for p in decided_by if _name(p["name"]) not in agreed],
            "overdue": is_open and decide_by is not None and decide_by < as_of.isoformat(),
            "due_soon": is_open and decide_by is not None and as_of.isoformat() <= decide_by <= due_soon_until,
        }
        if internal:
            found |= {"tracker_issue": row["tracker_issue"] or None, "ddrs": cdr_ddrs(row)}
        return found

    chains: list[dict[str, Any]] = [{"current": cdr_view(chain[-1]), "history": [cdr_view(row) for row in chain[:-1]]}
                                    for chain in cdr_chains(records["cdrs"])]
    # Open decisions by the date they are due, undated last; then decided ones, latest first.
    cdrs = sorted((ch for ch in chains if ch["current"]["status"] == "open"),
                  key=lambda ch: (ch["current"]["decide_by"] is None, ch["current"]["decide_by"] or ""))
    cdrs += sorted((ch for ch in chains if ch["current"]["status"] == "decided"),
                   key=lambda ch: ch["current"]["decided"], reverse=True)
    heads = [ch["current"] for ch in cdrs]
    decisions = {row["id"]: row["decision"] for row in records["cdrs"]}
    cdr_summary = {
        "open": sum(row["status"] == "open" for row in heads),
        "due_soon": sum(row["due_soon"] for row in heads),
        "decided": sum(row["status"] == "decided" for row in heads),
        # Only a change to something already decided: a new row that moves an open question's date reverses nothing.
        "reversals": sum(bool(row["supersedes"] and decisions[row["supersedes"]]) for row in records["cdrs"]),
        "outside": sum(row["status"] == "decided" and bool(row["outside_deciders"]) for row in heads),
    }

    key_dates: list[dict[str, Any]] = [{
        "id": row["id"], "deliverable": row["deliverable"], "planned_on": row["planned_on"],
        "deliver_on": row["deliver_on"], "review_by": row["review_by"] or None,
        "reviewers": json.loads(row["reviewers"]), "status": row["status"],
        "slip_days": (date.fromisoformat(row["deliver_on"]) - date.fromisoformat(row["planned_on"])).days,
        "review_overdue": row["status"] == "delivered" and "" < row["review_by"] < as_of.isoformat(),
        "delivery_overdue": row["status"] == "planned" and row["deliver_on"] < as_of.isoformat(),
    } for row in sorted(records["key_dates"], key=lambda row: row["deliver_on"])]

    def clashes(entry: dict[str, str]) -> list[dict[str, Any]]:
        """Reviews and open decisions that fall while this person is away, and for our team, deliveries."""
        name = _name(entry["name"])
        # A review already done cannot clash with anyone's leave.
        found = [{"kind": "key_date", "id": k["id"], "text": f"Review of {k['deliverable']}"} for k in key_dates
                 if k["status"] != "reviewed" and k["deliver_on"] <= entry["end"] and entry["start"] <= (k["review_by"] or k["deliver_on"])
                 and name in {_name(p["name"]) for p in k["reviewers"]}]
        found += [{"kind": "decision", "id": row["id"], "text": f"Decision due: {row['subject']}"} for row in heads
                  if row["status"] == "open" and row["decide_by"] and entry["start"] <= row["decide_by"] <= entry["end"]
                  and name in {_name(p["name"]) for p in row["deciders"]}]
        if entry["side"] == "unity":
            # Only what is still to be delivered or reached can clash, as with reviews above.
            found += [{"kind": "key_date", "id": k["id"], "text": f"Delivery of {k['deliverable']}"} for k in key_dates
                      if k["status"] == "planned" and entry["start"] <= k["deliver_on"] <= entry["end"]]
            found += [{"kind": "milestone", "id": m["id"], "text": f"Milestone: {m['name']}"} for m in milestones
                      if m["status"] != "completed" and entry["start"] <= m["date"] <= entry["end"]]
        return found

    leave = [entry | {"clashes": clashes(entry)} for entry in sorted(current["leave"], key=lambda e: e["start"])]

    # The chart spans the engagement and every key date, open decision and leave it shows.
    shown = [project["start"], project["end"]]
    shown += [k[key] for k in key_dates for key in ("planned_on", "deliver_on", "review_by") if k[key]]
    shown += [row["decide_by"] for row in heads if row["status"] == "open" and row["decide_by"]]
    shown += [entry[key] for entry in leave for key in ("start", "end")]
    grid = _grid(date.fromisoformat(min(shown)), date.fromisoformat(max(shown)))

    history = [_history_entry(pid, update, snap, before)
               for (pid, update, snap), before in zip(snapshots, [None] + [s for _, _, s in snapshots])]
    history.reverse()
    if draft is not None:
        history.insert(0, _history_entry("draft", draft, now, previous))

    view: dict[str, Any] = {
        "audience": audience,
        "project": {"name": project["name"], "client": project["client"],
                    "start": project["start"], "end": project["end"]},
        "update": {
            "state": current["state"], "as_of": current["as_of"],
            "generated_at": current["generated_at"], "published_at": current["published_at"],
            "compared_to": previous_as_of,
            "headline": current["headline"], "changes": current["changes"],
            # Weeks of the engagement, counted from its first day, as the client was told the length.
            "week": (as_of - start).days // 7 + 1, "weeks": (end - start).days // 7 + 1,
            # The last day of the four weeks starting with this one.
            "window_end": (as_of + timedelta(days=7 * _WEEKS_AHEAD - 1 - as_of.weekday())).isoformat(),
        },
        "grid": grid,
        "groups": groups,
        "milestones": milestones,
        "deliverables": deliverables,
        "cdrs": cdrs,
        "cdr_summary": cdr_summary,
        "key_dates": key_dates,
        "leave": leave,
        "blockers": [blocker_view(b) for b in blockers],
        "risks": current["risks"],
        "questions": [{"id": q["id"], "question": q["question"], "answer_owner": q.get("answer_owner"),
                       "unlocks": q.get("unlocks")} for q in current["questions"]],
        "history": history,
        "drift": drift(now.plan),
    }
    if internal:
        view["project"]["linear_project_url"] = project["linear_project_url"]
    return view


def _previous(snapshots: list[tuple[str, dict[str, Any], Snapshot]],
              current: dict[str, Any]) -> tuple[Snapshot | None, str | None]:
    """The update this one is compared with, and its as-of date for "since <date>" wording."""
    compared = current["compared_to"]
    if compared is None:
        return None, None
    for pid, update, snap in snapshots:
        if pid == compared["id"]:
            return snap, update["as_of"]
    raise DataError([f"compared_to names {compared['id']}, which is not in updates/published"])


def _history_entry(pid: str, update: dict[str, Any], snap: Snapshot,
                   before: Snapshot | None) -> dict[str, Any]:
    return {"id": pid, "state": update["state"], "as_of": update["as_of"],
            "published_at": update["published_at"], "headline": update["headline"],
            "changes": update["changes"], "moved": moved(before, snap) if before else None}


def _changed_ids(changes: dict[str, list[dict[str, Any]]]) -> set[str]:
    return {item["id"] for key in _CHANGED_KEYS for item in changes[key]}


def _grid(start: date, end: date) -> dict[str, Any]:
    """Week columns from the Monday on or before the start, through the end date."""
    first = start - timedelta(days=start.weekday())
    weeks = []
    day = first
    while day <= end:
        weeks.append(day.isoformat())
        day += timedelta(days=7)
    last = date.fromisoformat(weeks[-1]) + timedelta(days=6)
    return {"start": first.isoformat(), "end": last.isoformat(), "weeks": weeks}


def _name(value: str) -> str:
    """A person's name as compared: trimmed and case-folded."""
    return value.strip().casefold()


def _built(row: dict[str, str], ddr_built: dict[str, str] | None) -> str | None:
    """How far a decided CDR is built in production, from every DDR it names; null until decided.

    "untracked" when the registers do not say: no DDR register, no DDRs named, or one of them lost from
    it. The page never claims "built" or "not yet" on part of the evidence.
    """
    if row["status"] != "decided":
        return None
    named = cdr_ddrs(row)
    if not named or ddr_built is None or any(ddr_id not in ddr_built for ddr_id in named):
        return "untracked"
    states = [ddr_built[ddr_id] for ddr_id in named]
    if all(state == "yes" for state in states):
        return "yes"
    if any(state in ("yes", "partial") for state in states):
        return "partly"
    return "not_yet"

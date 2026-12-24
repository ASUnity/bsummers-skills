"""Shape a progress folder into the data one page renders.

The internal page shows the draft if there is one and keeps Linear links, override reasons and the
CDRs' tracker issues and DDR ids. The client page shows the latest published update only, and those
fields are never added to it, so they cannot leak through the page's embedded data. Either page
also holds every earlier published update as it stood, so one link shows this week and any week
before it. The brief is cut from the client page's data and holds only what it shows.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from typing import Any, Literal

from .folder import ProgressFolder
from .history import Snapshot, drift, moved
from .model import DataError, cdr_chains, cdr_ddrs

Audience = Literal["internal", "client"]
_DUE_SOON_DAYS = 14
# How many dates and asks the summary lists; the rest are counted, and shown in full on their own tabs.
_SUMMARY_ITEMS = 6
_BRIEF_ITEMS = 4
_CHANGED_KEYS = ("completed", "started", "blocked", "unblocked", "went_back", "replanned", "added")


def build_view(folder: ProgressFolder, audience: Audience) -> dict[str, Any]:
    internal = audience == "internal"
    # The client page needs only published updates, so an unfinished draft never blocks it.
    folder.check(include_draft=internal)
    updates = folder.publications()
    draft = folder.draft() if internal else None
    if draft is not None:
        updates.append(("draft", draft))
    if not updates:
        raise DataError(["there is no published update yet"])
    snapshots = [(pid, update, folder.snapshot(update)) for pid, update in updates]
    project = folder.project()
    view = _view(project, snapshots, internal)
    # Each earlier update as it stood. Its history is the tail of this one's, so it is not repeated.
    past = {snapshots[at - 1][0]: _view(project, snapshots[:at], internal) for at in range(1, len(snapshots))}
    for earlier in past.values():
        del earlier["history"]
    return view | {"past": past}


def brief_view(view: dict[str, Any]) -> dict[str, Any]:
    """Only visible fields: each stage with its steps' names and states, and nothing else about them."""
    phases = []
    for group in view["groups"]:
        stages = []
        for task in group["tasks"]:
            steps = task["subtasks"]
            stages.append({
                "name": task["name"], "status": task["status"],
                "steps": [{"name": step["name"], "status": step["status"]} for step in steps],
            })
        phases.append({"name": group["name"], "stages": stages})

    asks = []
    for item in view["asks"][:_BRIEF_ITEMS]:
        request = {key: item[key] for key in ("kind", "name", "date", "when")}
        # The heading already names the client. Keep individual owners and teams.
        if item["who"] and item["who"] != view["project"]["client"]:
            request["who"] = item["who"]
        asks.append(request)

    return {
        "page": "brief", "preview": view["preview"],
        "project": {key: view["project"][key] for key in ("name", "client")},
        "update": {key: view["update"][key] for key in ("headline", "as_of", "week", "weeks")},
        "phases": phases,
        "asks": asks,
        "ask_count": len(view["asks"]),
    }


def _view(project: dict[str, Any], snapshots: list[tuple[str, dict[str, Any], Snapshot]],
          internal: bool) -> dict[str, Any]:
    """One update's page data: the last of `snapshots`, with the updates before it as its history."""
    _, current, now = snapshots[-1]
    previous, previous_as_of = _previous(snapshots[:-1], current)
    since = moved(previous, now) if previous else {}
    changed = _changed(since)

    # A published update keeps the name and dates it was published with; only the addresses are today's.
    if current["state"] == "published":
        project = project | current["project"]
    as_of = date.fromisoformat(current["as_of"])
    start, end = date.fromisoformat(project["start"]), date.fromisoformat(project["end"])
    # Left out by a project that is not tracked in Linear, whose plan then names no issues to link.
    workspace = project.get("linear_workspace_url", "").rstrip("/")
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
    for blocker in blockers:
        if blocker["side"] == "client":
            for task_id in blocker.get("holds_up", []):
                waiting_on_client.setdefault(task_id, []).append(blocker["summary"])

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
                "changed": changed.get(task["id"]),
                "source": source(task["id"]),
                "subtasks": [{
                    "id": s["id"], "name": s["name"], "status": now.statuses[s["id"]]["status"],
                    "changed": changed.get(s["id"]), "source": source(s["id"]),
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
            "task": tasks_by_id[item["task"]]["name"] if "task" in item else None, "task_id": item.get("task"),
            "changed": changed.get(item["id"]), "source": source(item["id"]),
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
        if not internal and found["built"] == "untracked":
            found["built"] = None  # the client page says nothing about it, so neither does its data
        if internal:
            found |= {"tracker_issue": row["tracker_issue"] or None, "ddrs": cdr_ddrs(row)}
        return found

    # A question replaced before any update showed it was never put to the client, so only the team sees it.
    shown_before = {row["id"] for _, update, _ in snapshots[:-1] for row in update["records"]["cdrs"]
                    if row["status"] != "superseded"}
    chains: list[dict[str, Any]] = [{
        "current": cdr_view(chain[-1]),
        "history": [cdr_view(row) for row in chain[:-1] if internal or row["decision"] or row["id"] in shown_before],
    } for chain in cdr_chains(records["cdrs"])]
    # Open decisions by the date they are due, undated last; then decided ones, latest first.
    cdrs = sorted((ch for ch in chains if ch["current"]["status"] == "open"),
                  key=lambda ch: (ch["current"]["decide_by"] is None, ch["current"]["decide_by"] or ""))
    cdrs += sorted((ch for ch in chains if ch["current"]["status"] == "decided"),
                   key=lambda ch: ch["current"]["decided"], reverse=True)
    heads = [ch["current"] for ch in cdrs]
    decided = {row["id"]: row["decision"] for row in records["cdrs"]}
    cdr_summary = {
        "open": sum(row["status"] == "open" for row in heads),
        "due_soon": sum(row["due_soon"] for row in heads),
        "decided": sum(row["status"] == "decided" for row in heads),
        # Only a change to something already decided: a new row that moves an open question's date reverses nothing.
        "reversals": sum(bool(row["supersedes"] and decided[row["supersedes"]]) for row in records["cdrs"]),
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
    shown = [project["start"], project["end"], current["as_of"]]
    shown += [d["due"] for d in deliverables if d["due"]]
    shown += [task["changes"][0][key] for task in tasks_by_id.values() if task.get("changes")
              for key in ("start_was", "end_was")]
    shown += [k[key] for k in key_dates for key in ("planned_on", "deliver_on", "review_by") if k[key]]
    shown += [row["decide_by"] for row in heads if row["status"] == "open" and row["decide_by"]]
    shown += [entry[key] for entry in leave for key in ("start", "end")]
    grid = _grid(date.fromisoformat(min(shown)), date.fromisoformat(max(shown)))

    history = [_history_entry(pid, update, snap, before)
               for (pid, update, snap), before in zip(snapshots, [None] + [s for _, _, s in snapshots])]
    history.reverse()
    questions = [{"id": q["id"], "question": q["question"], "answer_owner": q.get("answer_owner"),
                  "unlocks": q.get("unlocks")} for q in current["questions"]]
    asks = _asks([blocker_view(b) for b in blockers if b["side"] == "client"], key_dates, heads, deliverables, questions)

    summary = _summary(groups, milestones, key_dates, deliverables, heads, asks, as_of)
    summary["moved"] = any(since.values())
    summary["progress"] = _progress(now)
    summary["previous_progress"] = _progress(previous) if previous else None

    view: dict[str, Any] = {
        "page": "full", "preview": False,
        "audience": "internal" if internal else "client",
        "project": {"name": project["name"], "client": project["client"],
                    "start": project["start"], "end": project["end"]},
        "update": {
            "state": current["state"], "as_of": current["as_of"],
            "generated_at": current["generated_at"], "published_at": current["published_at"],
            "compared_to": previous_as_of,
            "headline": current["headline"], "changes": current["changes"], "health": current.get("health"),
            # Weeks of the engagement, counted from its first day, as the client was told the length.
            "week": (as_of - start).days // 7 + 1, "weeks": (end - start).days // 7 + 1,
        },
        "summary": summary,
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
        "asks": asks,
        "history": history,
        "drift": drift(now.plan),
    }
    if internal:
        view["project"]["linear_project_url"] = project.get("linear_project_url")
    return view


def _asks(client_blockers: list[dict[str, Any]], key_dates: list[dict[str, Any]], decisions: list[dict[str, Any]],
          deliverables: list[dict[str, Any]], questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Everything the client owes, in one list: what is holding work up, then by date, undated last."""
    def ask(kind: str, name: str, who: str | None, day: str | None, **more: Any) -> dict[str, Any]:
        return {"kind": kind, "name": name, "who": who, "date": day, "when": None, "late": False, "since": None,
                "note": None} | more

    def names(people: list[dict[str, str]]) -> str | None:
        return ", ".join(person["name"] for person in people) or None

    waited_for = {d["id"]: d for d in deliverables}
    blocking = {b["deliverable"] for b in client_blockers}
    open_decisions = [d for d in decisions if d["status"] == "open"]
    nobody = sum(not d["deciders"] for d in open_decisions)
    dated = [ask("review", k["deliverable"], names(k["reviewers"]), k["review_by"], late=k["review_overdue"])
             for k in key_dates if k["status"] == "delivered"]
    dated += [ask("decision", d["subject"], names(d["deciders"]), d["decide_by"], late=d["overdue"]) for d in open_decisions]
    # A deliverable that is holding work up is already listed as the blocker, which says when it was due.
    dated += [ask("work", d["name"], d["owner"], d["due"], when=d["when"], late=d["overdue"])
              for d in deliverables if d["from"] == "client" and d["status"] != "completed" and d["id"] not in blocking]
    dated.sort(key=lambda item: (item["date"] is None, item["date"] or ""))
    return ([ask("blocker", b["summary"], b["owner"], None, note=_waiting_for(b), since=b["since"],
                 late=b["deliverable"] is not None and waited_for[b["deliverable"]]["overdue"]) for b in client_blockers]
            # No decision can be made until it is agreed who makes it, so that is asked for once and first.
            + ([ask("deciders", f"Agree who decides {nobody} of the {len(open_decisions)} open decisions"
                    if len(open_decisions) > 1 else "Agree who makes the open decision", None, None)] if nobody else [])
            + dated
            + [ask("question", q["question"], q["answer_owner"], None,
                   note=f"Unlocks: {q['unlocks']}" if q["unlocks"] else None) for q in questions])


def _waiting_for(blocker: dict[str, Any]) -> str | None:
    """What a client blocker unlocks and why it matters, in one line."""
    parts = [f"Unlocks {', '.join(blocker['holds_up'])}."] if blocker["holds_up"] else []
    parts += [blocker["why_it_matters"]] if blocker["why_it_matters"] else []
    return " ".join(parts) or None


def _summary(groups: list[dict[str, Any]], milestones: list[dict[str, Any]], key_dates: list[dict[str, Any]],
             deliverables: list[dict[str, Any]], decisions: list[dict[str, Any]], asks: list[dict[str, Any]],
             as_of: date) -> dict[str, Any]:
    """What the summary shows: where each phase stands, what comes next and what the client owes."""
    stages = [task for group in groups for task in group["tasks"]]
    ahead = [{"kind": "milestone", "name": m["name"], "detail": m["detail"], "date": m["date"], "when": m["when"],
              "late": m["overdue"]} for m in milestones if m["status"] != "completed"]
    ahead += [{"kind": "key_date", "name": k["deliverable"], "detail": None, "date": k["deliver_on"], "when": None,
               "late": k["delivery_overdue"]} for k in key_dates if k["status"] == "planned"]
    ahead += [{"kind": "deliverable", "name": d["name"], "detail": None, "date": d["due"], "when": d["when"],
               "late": d["overdue"]} for d in deliverables
              if d["from"] == "unity" and d["status"] != "completed" and d["due"]]
    # A stage that ends with something handed over is one event, named by what is handed over.
    handed_over = {(d["task_id"], d["due"]) for d in deliverables if d["from"] == "unity" and d["status"] != "completed"}
    ahead += [{"kind": "stage", "name": t["name"], "detail": None, "date": t["end"], "when": None, "late": t["late"]}
              for t in stages if t["status"] != "completed" and (t["id"], t["end"]) not in handed_over]
    late = sum(bool(item["late"]) for item in ahead)
    ahead = sorted((item for item in ahead if not item["late"]), key=lambda item: item["date"])
    upcoming = next((m for m in milestones if m["status"] != "completed" and m["date"] >= as_of.isoformat()), None)
    open_decisions = [d for d in decisions if d["status"] == "open"]
    due = sorted(d["decide_by"] for d in open_decisions if d["decide_by"] and not d["overdue"])
    return {
        "phases": [{
            "id": g["id"], "name": g["name"], "status": _phase_status([t["status"] for t in g["tasks"]]),
            "stages": [t["status"] for t in g["tasks"]], "late": sum(t["late"] for t in g["tasks"]),
            "start": min(t["start"] for t in g["tasks"]), "end": max(t["end"] for t in g["tasks"]),
        } for g in groups],
        "stages": {"total": len(stages), "done": sum(t["status"] == "completed" for t in stages),
                   "under_way": sum(t["status"] == "in_progress" for t in stages),
                   "blocked": sum(t["status"] == "blocked" for t in stages), "late": sum(t["late"] for t in stages)},
        "next_milestone": {key: upcoming[key] for key in ("name", "detail", "date", "when")} if upcoming else None,
        "decisions": {"recorded": len(decisions), "open": len(open_decisions), "overdue": sum(d["overdue"] for d in open_decisions),
                      "next_due": due[0] if due else None, "due_then": due.count(due[0]) if due else 0},
        "late": late, "coming_up": ahead[:_SUMMARY_ITEMS], "coming_up_more": len(ahead[_SUMMARY_ITEMS:]),
        "asks": asks[:_SUMMARY_ITEMS], "asks_more": len(asks[_SUMMARY_ITEMS:]),
    }


def _phase_status(stages: list[str]) -> str:
    """A phase is complete when every stage is, blocked when any is, and under way once any has started."""
    if all(status == "completed" for status in stages):
        return "completed"
    if "blocked" in stages:
        return "blocked"
    return "in_progress" if any(status != "not_started" for status in stages) else "not_started"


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
            "changes": update["changes"], "moved": moved(before, snap) if before else None,
            "progress": _progress(snap)}


def _progress(snap: Snapshot) -> dict[str, int]:
    """How far the plan had got at one update, for the week-by-week view."""
    stages = [task for group in snap.plan["groups"] for task in group["tasks"]]
    # A stage with no steps of its own counts as one step.
    steps = [item["id"] for task in stages for item in (task["subtasks"] or [task])]
    done = {item_id for item_id, found in snap.statuses.items() if found["status"] == "completed"}
    return {"steps": len(steps), "steps_done": sum(step in done for step in steps),
            "stages": len(stages), "stages_done": sum(task["id"] in done for task in stages),
            "decisions_open": sum(row["status"] == "open" for row in snap.cdrs)}


def _changed(moves: dict[str, list[dict[str, Any]]]) -> dict[str, str]:
    """What happened to each item since the last update: the first of _CHANGED_KEYS that holds it."""
    return {item["id"]: key for key in reversed(_CHANGED_KEYS) for item in moves.get(key, [])}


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

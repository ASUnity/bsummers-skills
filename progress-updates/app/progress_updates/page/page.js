(() => {
  "use strict";

  const data = JSON.parse(document.getElementById("progress-data").textContent);
  const app = document.getElementById("app");
  const internal = data.audience === "internal";
  // Unity OS and Folio show the page in a frame that blocks printing, so Print is offered only once it is opened full screen.
  const framed = window.parent !== window;
  const client = data.project.client;
  const update = data.update;
  const isDraft = update.state === "draft";

  // --- Text helpers --------------------------------------------------------------------------

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  // Optional fields arrive as null and print as nothing; a missing field is a bug, so it throws.
  const esc = (value) => {
    if (value === undefined) throw new Error("A value the page needs is missing from its data.");
    return String(value ?? "").replace(/[&<>"']/g, (ch) => ESCAPES[ch]);
  };
  const DAY = 86400000;
  const toDay = (iso) => Date.parse(`${iso}T00:00:00Z`);
  const format = (iso, options) =>
    new Intl.DateTimeFormat("en-GB", { timeZone: "UTC", ...options }).format(new Date(toDay(iso)));
  const longDate = (iso) => format(iso, { day: "numeric", month: "long", year: "numeric" });
  const midDate = (iso) => format(iso, { day: "numeric", month: "short", year: "numeric" });
  const shortDate = (iso) => format(iso, { day: "numeric", month: "short" });
  const moment = (stamp) => new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/London", day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  }).format(new Date(stamp));
  const span = (start, end) => `<span class="num">${shortDate(start)} to ${shortDate(end)}</span>`;
  const NO_DATE = "No date agreed";
  const due = (item, key) => {
    if (!item[key]) return NO_DATE;
    return item.when
      ? `${esc(item.when)} <span class="num">(${shortDate(item[key])})</span>`
      : `<span class="num">${midDate(item[key])}</span>`;
  };
  const dueLine = (label, item, key) => (item[key] ? `${label} ${due(item, key)}` : NO_DATE);
  // Sorts undated items ("no date agreed") after every dated one.
  const byDate = (iso) => (iso ? toDay(iso) : Number.MAX_SAFE_INTEGER);
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const howLong = (days) => (days < 14 ? plural(days, "day", "days") : plural(Math.floor(days / 7), "week", "weeks"));
  const caret = `<svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

  const STATUS = { not_started: "Not started", in_progress: "In progress", completed: "Complete", blocked: "Blocked" };
  const ICON = {
    completed: `<circle cx="8" cy="8" r="8" fill="currentColor"/><path d="M4.6 8.3l2.2 2.2 4.6-4.8" fill="none" stroke="#fff" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>`,
    in_progress: `<circle cx="8" cy="8" r="6.7" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 1.3a6.7 6.7 0 0 1 0 13.4z" fill="currentColor"/>`,
    not_started: `<circle cx="8" cy="8" r="6.7" fill="none" stroke="currentColor" stroke-width="1.6"/>`,
    blocked: `<circle cx="8" cy="8" r="8" fill="currentColor"/><path d="M4.6 8h6.8" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>`,
    // An ask of the client: a next step, never an alarm.
    ask: `<circle cx="8" cy="8" r="8" fill="currentColor"/><path d="M4.7 8h6.1M8.5 5.5L11 8l-2.5 2.5" fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`,
  };
  const icon = (status) => `<svg class="state-icon" data-status="${esc(status)}" viewBox="0 0 16 16" aria-hidden="true">${ICON[status]}</svg>`;
  const chip = (status) => (status ? `<span class="chip" data-status="${esc(status)}">${STATUS[status]}</span>` : "");
  const flag = (kind, text) => `<span class="chip" data-flag="${kind}">${esc(text)}</span>`;
  const changedFlag = (item) => (item.changed ? flag("changed", `Moved since ${shortDate(update.compared_to)}`) : "");
  // What the client owes is asked for warmly: their late items wear the ask colour, ours stay red.
  const lateFlag = (clientOwned) => (clientOwned ? flag("ask", "Past its date") : flag("overdue", "Overdue"));
  const DECISION = {
    open: ["in_progress", "Open"], decided: ["completed", "Decided"], superseded: ["not_started", "Replaced"],
  };
  const decisionChip = (status) => `<span class="chip" data-status="${DECISION[status][0]}">${DECISION[status][1]}</span>`;

  const sources = (source) => {
    if (!internal || !source) return "";
    if (source.override) {
      return `<p class="source-note">Status set by the team on <span class="num">${shortDate(source.override.since)}</span>: ${esc(source.override.reason)}</p>`;
    }
    const links = source.issues.map((issue) =>
      `<a class="issue-link" href="${esc(issue.url)}" target="_blank" rel="noopener" title="${esc(issue.state)} in Linear">${esc(issue.id)}</a>`);
    return links.length ? `<div class="sources">Linear: ${links.join("")}</div>` : "";
  };

  // A collapsible block: the heading is the button, so the whole header opens and closes it.
  const fold = (id, title, note, content, open = false) => `<section class="block fold" id="${id}">
      <h2 class="fold-title"><button class="fold-head" type="button" aria-expanded="${open}" aria-controls="${id}-body" data-fold>
        <span class="fold-text"><span class="fold-name">${title}</span>${note ? `<span class="fold-note">${note}</span>` : ""}</span>${caret}</button></h2>
      <div class="collapse" id="${id}-body" data-open="${open}"><div><div class="fold-body">${content}</div></div></div></section>`;

  // --- Derived lists -------------------------------------------------------------------------

  const asOf = toDay(update.as_of);
  const tasks = data.groups.flatMap((group) => group.tasks.map((task) => ({ ...task, group: group.name })));
  const fromUs = data.deliverables.filter((d) => d.from === "unity");
  const fromClient = data.deliverables.filter((d) => d.from === "client");
  // The client decision register arrives as chains: each decision's current row and the rows it replaced.
  const openDecisions = data.cdrs.map((chain) => chain.current).filter((d) => d.status === "open");
  const names = (people) => people.map((p) => p.name).join(", ");
  const KEY_DATE = { planned: "not_started", delivered: "in_progress", reviewed: "completed" };
  const nextMilestone = data.milestones.find((m) => m.status !== "completed" && toDay(m.date) >= asOf);
  const doneCount = (items) => items.filter((t) => t.status === "completed").length;
  // A set's state: complete when all are, blocked when any is, under way once any has started.
  const stateOf = (items) => {
    if (items.every((t) => t.status === "completed")) return "completed";
    if (items.some((t) => t.status === "blocked")) return "blocked";
    return items.some((t) => t.status !== "not_started") ? "in_progress" : "not_started";
  };

  // --- Top: headline, where each phase stands, what moved ------------------------------------

  // How old the page is on the day it is read, so a page left between weekly meetings is never taken for today's.
  function lastUpdated() {
    const at = update.published_at ?? update.generated_at;
    const midnight = (time) => new Date(time).setHours(0, 0, 0, 0);
    const days = Math.round((midnight(Date.now()) - midnight(at)) / DAY);
    const age = days < 0 ? "" : days === 0 ? ", today" : days === 1 ? ", yesterday" : `, ${days} days ago`;
    const said = `Last updated <strong>${midDate(at.slice(0, 10))}</strong>${age}`;
    // Updates are weekly, so past eight days a newer one is due.
    return days > 8 ? `<span class="chip" data-flag="check"><span>${said}</span></span>` : `<span>${said}</span>`;
  }

  function top() {
    const metaNext = nextMilestone
      ? `<span>Next milestone: <strong>${esc(nextMilestone.name)}</strong>${nextMilestone.detail ? `, ${esc(nextMilestone.detail)}` : ""}, ${due(nextMilestone, "date")}</span>`
      : "";
    const tiles = data.groups.map((group) => {
      const done = doneCount(group.tasks);
      const state = stateOf(group.tasks);
      const segments = group.tasks.map((t) => `<span class="seg" data-status="${esc(t.status)}"></span>`).join("");
      const count = done === group.tasks.length ? "Complete" : `${done} of ${plural(group.tasks.length, "stage", "stages")} complete`;
      return `<a class="phase-tile" data-status="${state}" href="#phase-${esc(group.id)}">
        <span class="phase-tile-name">${icon(state)}${esc(group.name)}</span>
        <span class="segbar" aria-hidden="true">${segments}</span><span class="phase-tile-count">${count}</span></a>`;
    }).join("");

    const since = update.compared_to ? longDate(update.compared_to) : null;
    // The first update has nothing to compare with, so its changes show as this week's news.
    const changes = !since && !update.changes.length ? "" : `<section class="this-week"><h2>${since ? `Since ${esc(since)}` : "This week"}</h2>${update.changes.length
      ? `<div class="change-list">${update.changes.map((c) => `<article class="card change"><strong>${esc(c.summary)}</strong><p>${esc(c.why_it_matters)}</p></article>`).join("")}</div>`
      : `<div class="card empty">${Object.values(data.history[0].moved).some((items) => items.length) ? "What moved is listed under Earlier updates." : "Nothing has moved since the last update."}</div>`}</section>`;

    return `<section class="hero"><h2 class="headline" data-length="${update.headline.length > 120 ? "long" : "short"}">${esc(update.headline)}</h2>
        <div class="hero-meta">${lastUpdated()}<span>Week <strong class="num">${update.week}</strong> of ${update.weeks}</span>
          <span><strong class="num">${doneCount(tasks)}</strong> of ${plural(tasks.length, "stage", "stages")} complete</span>${metaNext}<span>Handover ${midDate(data.project.end)}</span></div>
        <nav class="phase-tiles" aria-label="Phases">${tiles}</nav></section>${changes}`;
  }

  // --- The plan: every stage as a card, every step ticked ------------------------------------

  function plan() {
    const used = new Set(tasks.flatMap((t) => [t.status, ...t.subtasks.map((s) => s.status)]));
    const legend = ["completed", "in_progress", "blocked", "not_started"].filter((s) => used.has(s))
      .map((s) => `<span>${icon(s)}${STATUS[s]}</span>`).join("");
    const anySteps = tasks.some((t) => t.subtasks.length);
    const phases = data.groups.map((group) => {
      const done = doneCount(group.tasks);
      const state = stateOf(group.tasks);
      return `<section class="phase" id="phase-${esc(group.id)}"><div class="phase-head"><div><h3>${esc(group.name)}</h3>${group.summary ? `<p>${esc(group.summary)}</p>` : ""}</div>
          <span class="phase-count" data-status="${state}">${icon(state)}${done === group.tasks.length ? "Complete" : `${done} of ${group.tasks.length} complete`}</span></div>
        <div class="stage-grid">${group.tasks.map(stageCard).join("")}</div></section>`;
    }).join("");
    return `<section class="plan" id="plan"><div class="plan-head"><h2>Delivery plan</h2><div class="legend" aria-label="Key">${legend}</div>
        ${anySteps ? `<button class="button" type="button" data-action="expand-all" aria-pressed="true">Fold finished stages</button>` : ""}</div>${phases}</section>`;
  }

  function stageCard(task) {
    const n = task.subtasks.length;
    const done = doneCount(task.subtasks);
    const progress = n ? `<span class="progress" data-status="${esc(task.status)}" aria-hidden="true"><span style="width:${(done / n) * 100}%"></span></span><span class="num">${done} of ${n} done</span>` : "";
    const meta = [
      progress,
      task.status !== "completed" ? `<span>Due <span class="num">${shortDate(task.end)}</span></span>` : "",
      task.late ? flag("late", "Late") : "",
      task.waiting_on_client.length ? flag("ask", `Waiting on ${client}`) : "",
      changedFlag(task),
    ].join("");
    const title = `<span class="stage-title">${icon(task.status)}<span class="stage-name">${esc(task.name)}<span class="visually-hidden">, ${STATUS[task.status]}</span></span></span>`;
    const summary = task.summary ? `<p class="stage-summary">${esc(task.summary)}</p>` : "";
    if (!n) {
      return `<article class="stage" data-status="${esc(task.status)}"><div class="stage-head">${title}<span class="stage-meta">${meta}</span></div>
        ${summary || sources(task.source) ? `<div class="stage-body">${summary}${sources(task.source)}</div>` : ""}</article>`;
    }
    // Every card starts open, finished ones included; "Fold finished stages" folds the finished ones.
    const steps = task.subtasks.map((s) => `<li data-status="${esc(s.status)}">${icon(s.status)}<span class="step-name">${esc(s.name)}<span class="visually-hidden">, ${STATUS[s.status]}</span>${s.changed ? ` ${changedFlag(s)}` : ""}</span>${sources(s.source)}</li>`).join("");
    return `<article class="stage" data-status="${esc(task.status)}">
        <button class="stage-head" type="button" aria-expanded="true" aria-controls="steps-${esc(task.id)}" data-stage>${title}${caret}<span class="stage-meta">${meta}</span></button>
        <div class="collapse" id="steps-${esc(task.id)}" data-open="true"><div><div class="stage-body">${summary}<ul class="steps">${steps}</ul></div></div></div></article>`;
  }

  // --- The side column: blockers, what the client owes, questions, decisions -----------------

  // A client blocker says what it unlocks and since when; one of ours says what it holds up and for how long.
  function waitText(b) {
    const ask = b.side === "client";
    const parts = [];
    if (b.holds_up.length) parts.push(`${ask ? "Unlocks" : "Holding up"} ${esc(b.holds_up.join(", "))}.`);
    if (b.since) {
      parts.push(ask ? `Open since <span class="num">${shortDate(b.since)}</span>.`
        : `Blocking us ${b.waiting_days > 0 ? `for ${howLong(b.waiting_days)}` : "from today"}.`);
    }
    if (b.why_it_matters) parts.push(esc(b.why_it_matters));
    return parts.join(" ");
  }

  function railItem(status, title, meta, note, tone = "") {
    const metaLine = meta.filter(Boolean).join("");
    return `<li class="rail-item"${tone ? ` data-tone="${tone}"` : ""}>${icon(status)}<div class="rail-text"><span class="rail-title">${title}</span>
      ${metaLine ? `<span class="rail-meta">${metaLine}</span>` : ""}${note ? `<span class="rail-note">${note}</span>` : ""}</div></li>`;
  }

  function rail() {
    const owner = (b) => (b.owner ? `<span>${esc(b.owner)}</span>` : "");
    const askItems = data.blockers.filter((b) => b.side === "client")
      .map((b) => railItem("ask", esc(b.summary), [owner(b)], waitText(b), "ask"));
    // Open work first, soonest first; finished work folds into one ticked line, as finished stages do.
    const openWork = fromClient.filter((d) => d.status !== "completed")
      .sort((a, b) => Number(b.overdue) - Number(a.overdue) || byDate(a.due) - byDate(b.due))
      .map((d) => railItem(d.status, esc(d.name),
        [d.overdue ? lateFlag(true) : "", d.blockers.length ? flag("ask", "Needed now") : "",
          `<span>${esc(d.owner)}</span>`, `<span>${dueLine("Due", d, "due")}</span>`], ""));
    const doneWork = fromClient.filter((d) => d.status === "completed").map((d) => railItem("completed", esc(d.name), [], "", "done"));
    const workItems = doneWork.length
      ? openWork.concat(`<li class="rail-done">${finishedFold("client-done", `${plural(doneWork.length, "item", "items")} finished`, `<ul>${doneWork.join("")}</ul>`)}</li>`) : openWork;
    const questionItems = data.questions.map((q) => railItem("not_started", esc(q.question),
      [q.answer_owner ? `<span>Who can answer: ${esc(q.answer_owner)}</span>` : ""], q.unlocks ? `Unlocks: ${esc(q.unlocks)}` : ""));
    const decisionItems = openDecisions.map((d) => railItem("in_progress", esc(d.question),
      [d.overdue ? lateFlag(true) : d.due_soon ? flag("ask", "Due soon") : "",
        `<span>${d.deciders.length ? esc(names(d.deciders)) : "Who decides not agreed yet"}</span>`,
        `<span>${d.decide_by ? `Decide by <span class="num">${midDate(d.decide_by)}</span>` : NO_DATE}</span>`],
      d.milestone ? `Holds up ${esc(d.milestone)}` : ""));
    // A part the client has been given and not yet reviewed is waiting on them.
    const reviewItems = data.key_dates.filter((k) => k.status === "delivered").map((k) => railItem("in_progress", esc(k.deliverable),
      [k.review_overdue ? lateFlag(true) : "", k.reviewers.length ? `<span>${esc(names(k.reviewers))}</span>` : "",
        k.review_by ? `<span>Review by <span class="num">${midDate(k.review_by)}</span></span>` : "<span>No review date agreed</span>"], ""));

    const group = (title, items, count = items.length) => (items.length ? `<section class="rail-group"><h3>${title} <span class="rail-count num">${count}</span></h3><ul class="rail-list">${items.join("")}</ul></section>` : "");
    // The next few decisions sit beside the plan; the rest are one press away on their own page.
    const nextDecisions = decisionItems.slice(0, 5);
    if (decisionItems.length > 5) nextDecisions.push(`<li class="rail-more"><button class="text-link" type="button" data-tab="decisions">See all ${decisionItems.length} decisions</button></li>`);
    const asks = askItems.length + reviewItems.length + questionItems.length + decisionItems.length + fromClient.filter((d) => d.status !== "completed").length;
    return `<aside class="rail" aria-labelledby="rail-title"><h2 id="rail-title">What we need from ${esc(client)}</h2>
      ${asks ? "" : `<p class="rail-clear">${icon("completed")}Nothing is waiting on ${esc(client)} right now.</p>`}
      ${group("Blockers", askItems)}${group("Reviews due", reviewItems)}${group(`${esc(client)}'s work`, workItems, fromClient.length)}${group("Decisions needed", nextDecisions, decisionItems.length)}${group("Questions", questionItems)}
      </aside>`;
  }

  // Our own blockers and risks are not asks of the client, so they sit in their own full-width section.
  function risksFold() {
    const owner = (b) => (b.owner ? `<span>${esc(b.owner)}</span>` : "");
    const items = data.blockers.filter((b) => b.side !== "client").map((b) => railItem("blocked", esc(b.summary),
      [owner(b), `<span>${b.side === "unity" ? "On our side" : "Outside both teams"}</span>`], waitText(b), "blocked"))
      .concat(data.risks.map((r) => railItem("in_progress", esc(r.summary), [`<span>${esc(r.owner)}</span>`],
        `${esc(r.impact)} <strong>What we're doing:</strong> ${esc(r.mitigation)}`, "risk")));
    return items.length ? fold("risks", "Blockers and risks", plural(items.length, "item", "items"), `<ul class="rail-list risk-list">${items.join("")}</ul>`, true) : "";
  }

  // --- Timeline (Gantt) ----------------------------------------------------------------------

  const gridStart = toDay(data.grid.start);
  const gridSpan = toDay(data.grid.end) + DAY - gridStart;
  const pct = (iso, endOfDay = false) => (((toDay(iso) + (endOfDay ? DAY : 0)) - gridStart) / gridSpan) * 100;

  function timeline() {
    // A month label needs about ten days of grid after it, or it runs off the edge.
    const months = [];
    for (let t = gridStart; t < gridStart + gridSpan - 10 * DAY; t += DAY) {
      const iso = new Date(t).toISOString().slice(0, 10);
      if (iso.endsWith("-01") || t === gridStart) months.push(iso);
    }
    const monthLabels = months.map((iso) => `<span class="month" style="left:${pct(iso)}%">${format(iso, { month: "short" })}${iso.endsWith("-01-01") || iso === months[0] ? `<span class="month-year"> ${format(iso, { year: "numeric" })}</span>` : ""}</span>`).join("");
    const weekTicks = data.grid.weeks.map((iso) => `<span class="week-tick num" style="left:${pct(iso)}%">${format(iso, { day: "numeric" })}</span>`).join("");
    const todayAt = pct(update.as_of);
    const todayLeft = `calc(var(--label) + (100% - var(--label)) * ${todayAt / 100})`;

    const milestoneRow = data.milestones.length ? `<div class="g-row g-markers" data-markers>
        <div class="g-label"><span class="task-name">Milestones</span></div>
        <div class="g-time">${data.milestones.map((m) => `<span class="milestone" data-status="${esc(m.status)}" style="left:${pct(m.date)}%"></span><span class="marker-label" data-at="${pct(m.date)}"><strong>${esc(m.name)}</strong><small>${m.detail ? `${esc(m.detail)}, ` : ""}${m.status === "completed" ? (m.detail ? "reached" : "Reached") : `${m.when ? esc(m.when) : shortDate(m.date)}${m.overdue ? ", past its date" : ""}`}</small></span>`).join("")}</div></div>` : "";
    const heading = (title) => `<div class="g-row g-group"><div class="g-label"><h3>${esc(title)}</h3></div><div class="g-time"></div></div>`;
    const groups = data.groups.map((group) => `${heading(group.name)}${group.tasks.map(taskRow).join("")}`).join("");
    // What matters to the client comes first: what they will be shown and when, then who is away.
    const keyDates = data.key_dates.length ? `${heading("Key dates")}${data.key_dates.map(keyDateRow).join("")}` : "";
    const leave = data.leave.length ? `${heading("Leave")}${data.leave.map(leaveRow).join("")}` : "";
    const markers = (title, items) => (items.length ? `<div class="g-row g-markers" data-markers>
        <div class="g-label"><span class="task-name">${esc(title)}</span></div>
        <div class="g-time">${items.map((item) => `<span class="marker-dot" data-kind="${item.kind}" data-status="${esc(item.status)}" data-flag="${item.overdue ? (item.theirs ? "ask" : "overdue") : ""}" style="left:${pct(item.date)}%"></span><span class="marker-label" data-at="${pct(item.date)}">${esc(item.name)}<small>${item.when ? esc(item.when) : shortDate(item.date)}${item.overdue ? (item.theirs ? ", past its date" : ", overdue") : ""}</small></span>`).join("")}</div></div>` : "");
    // Only dated items can sit on the chart; undated ones are listed beside the plan and under Deliverables.
    const ourMarkers = fromUs.filter((d) => d.due).map((d) => ({ kind: "deliverable", name: d.name, date: d.due, when: d.when, status: d.status, overdue: d.overdue }));
    const clientMarkers = fromClient.filter((d) => d.due).map((d) => ({ kind: "deliverable", name: d.name, date: d.due, when: d.when, status: d.status, overdue: d.overdue, theirs: true }))
      .concat(openDecisions.filter((d) => d.decide_by).map((d) => ({ kind: "decision", name: d.subject, date: d.decide_by, status: null, overdue: d.overdue, theirs: true })))
      .sort((a, b) => toDay(a.date) - toDay(b.date));

    const used = new Set(tasks.map((t) => t.status));
    const legendItems = [
      used.has("completed") && `<span><span class="swatch" data-status="completed"></span>Complete</span>`,
      used.has("in_progress") && `<span><span class="swatch" data-status="in_progress"></span>In progress</span>`,
      used.has("blocked") && `<span><span class="swatch" data-status="blocked"></span>Blocked</span>`,
      used.has("not_started") && `<span><span class="swatch" data-status="not_started"></span>Not started</span>`,
      tasks.some((t) => t.late) && `<span><span class="swatch" data-late="true"></span>Late</span>`,
      tasks.some((t) => t.baseline) && `<span><span class="swatch" data-baseline="true"></span>Original dates</span>`,
      data.key_dates.some((k) => k.slip_days) && `<span><span class="legend-agreed"></span>Date agreed at the start</span>`,
      data.leave.length && `<span><span class="swatch" data-kind="leave"></span>Leave</span>`,
      data.milestones.length && `<span><span class="legend-diamond"></span>Milestone</span>`,
      (ourMarkers.length || clientMarkers.some((m) => m.kind === "deliverable")) && `<span><span class="legend-dot"></span>Deliverable</span>`,
      clientMarkers.some((m) => m.kind === "decision") && `<span><span class="legend-diamond" data-kind="decision"></span>Decision due</span>`,
    ].filter(Boolean).join("");

    // The subtitle names only what the chart holds this week.
    const sees = [data.key_dates.length && "see", clientMarkers.some((m) => m.kind === "decision") && "decide"].filter(Boolean);
    const parts = [sees.length && `what ${esc(client)} will ${sees.join(" and ")}`, data.leave.length && "who is away", "each stage"].filter(Boolean);
    const said = parts.length > 1 ? `${parts.slice(0, -1).join(", ")}, and ${parts.at(-1)}` : parts[0];
    return `<section class="block" id="timeline"><div class="block-head"><h2>Timeline</h2><p>${said.charAt(0).toUpperCase()}${said.slice(1)}, from ${midDate(data.project.start)} to handover on ${midDate(data.project.end)}.</p></div>
      <div class="legend timeline-legend" aria-label="Key">${legendItems}</div>
      <div class="gantt-wrap"><div class="gantt" style="--weeks:${data.grid.weeks.length}">
        <div class="g-row g-head" aria-hidden="true"><div class="g-label">Week of</div><div class="g-time">${monthLabels}${weekTicks}<span class="today-label" data-edge="${todayAt < 6 ? "start" : todayAt > 94 ? "end" : ""}" style="left:${todayAt}%">Today, <span class="num">${shortDate(update.as_of)}</span></span></div></div>
        ${milestoneRow}${keyDates}${markers(`${client} decisions and deliverables`, clientMarkers)}${leave}${groups}${markers("Our deliverables", ourMarkers)}
        <span class="today" style="left:${todayLeft}" aria-hidden="true"></span>
      </div></div></section>`;
  }

  // A key date's bar runs from delivery to the end of the client's review; a hollow mark shows the date first agreed.
  function keyDateRow(k) {
    const state = KEY_DATE[k.status];
    // A late delivery is ours, so it stays red; a slip agreed with the client is amber.
    const slip = [k.delivery_overdue ? lateFlag(false) : "", k.slip_days ? flag("check", `${k.slip_days > 0 ? "Later" : "Earlier"} than agreed by ${howLong(Math.abs(k.slip_days))}`) : ""].join("");
    const agreed = k.slip_days ? `<span class="agreed-mark" style="left:${pct(k.planned_on)}%" title="Agreed for ${shortDate(k.planned_on)}"></span>` : "";
    const said = `${{ planned: "Planned", delivered: "Delivered", reviewed: "Reviewed" }[k.status]}. Delivery ${shortDate(k.deliver_on)}, ${k.review_by ? `review by ${shortDate(k.review_by)}` : "no review date agreed"}${k.slip_days ? `, first agreed for ${shortDate(k.planned_on)}` : ""}.`;
    return `<div class="g-row g-task"><div class="g-label"><span class="task-name">${icon(state)}${esc(k.deliverable)}</span>${slip ? `<span class="task-meta">${slip}</span>` : ""}</div>
      <div class="g-time">${agreed}<span class="bar" data-status="${state}" style="left:${pct(k.deliver_on)}%;width:${pct(k.review_by ?? k.deliver_on, true) - pct(k.deliver_on)}%"><span class="bar-text">${k.review_by ? span(k.deliver_on, k.review_by) : shortDate(k.deliver_on)}</span></span><span class="visually-hidden">${esc(said)}</span></div></div>`;
  }

  // Leave sits on the chart so a clash with a review or a decision shows early.
  function leaveRow(l) {
    const who = l.side === "client" ? client : "Unity";
    const clash = l.clashes.length ? `<span class="task-meta" title="${esc(l.clashes.map((c) => c.text).join("; "))}">${flag("check", l.clashes.length === 1 ? `Clashes with: ${l.clashes[0].text}` : `Clashes with ${l.clashes.length} dates`)}</span>` : "";
    return `<div class="g-row g-task"><div class="g-label"><span class="task-name">${esc(l.name)} <span class="name-note">${esc(who)}</span></span>${clash}</div>
      <div class="g-time"><span class="bar" data-kind="leave" style="left:${pct(l.start)}%;width:${pct(l.end, true) - pct(l.start)}%"><span class="bar-text">${span(l.start, l.end)}</span></span></div></div>`;
  }

  function taskRow(task) {
    const baseline = task.baseline
      ? `<span class="baseline" style="left:${pct(task.baseline.start)}%;width:${pct(task.baseline.end, true) - pct(task.baseline.start)}%"></span>` : "";
    const srWhen = `${STATUS[task.status]}${task.late ? ", late" : ""}. Planned ${shortDate(task.start)} to ${shortDate(task.end)}${task.baseline ? `, originally ${shortDate(task.baseline.start)} to ${shortDate(task.baseline.end)}` : ""}.`;
    return `<div class="g-row g-task"><div class="g-label"><span class="task-name">${icon(task.status)}${esc(task.name)}</span></div>
      <div class="g-time">${baseline}<span class="bar" data-status="${esc(task.status)}" data-late="${task.late}" style="left:${pct(task.start)}%;width:${pct(task.end, true) - pct(task.start)}%"><span class="bar-text">${span(task.start, task.end)}</span></span><span class="visually-hidden">${esc(srWhen)}</span></div></div>`;
  }

  // A bar too short for its dates shows them beside it, on whichever side has room.
  function fitBars(root) {
    root.querySelectorAll(".bar").forEach((bar) => {
      const text = bar.querySelector(".bar-text");
      delete bar.dataset.fit;
      if (!bar.clientWidth || text.scrollWidth <= bar.clientWidth) return;
      const room = bar.parentElement.clientWidth - bar.offsetLeft - bar.offsetWidth;
      bar.dataset.fit = room > text.scrollWidth + 8 ? "outside" : "outside-left";
    });
  }

  // Marker labels sit beside their mark and drop to a new line when they would touch another label or mark.
  function layoutMarkers(root) {
    fitBars(root);
    root.querySelectorAll("[data-markers] .g-time").forEach((lane) => {
      // Rows are packed for a lane no wider than paper, and labels hang off their marker's %, so print keeps them in place.
      const width = Math.min(lane.clientWidth, 800);
      if (!width) return;
      const rows = [];
      lane.querySelectorAll(".marker-label").forEach((label) => {
        const x = (Number(label.dataset.at) / 100) * width;
        const w = label.offsetWidth;
        const left = x + 12 + w > width ? x - 12 - w : x + 12;
        const from = Math.min(left, x - 9);
        const to = Math.max(left + w, x + 9);
        let row = rows.findIndex((spans) => spans.every(([a, b]) => to + 10 < a || from > b + 10));
        if (row === -1) { row = rows.length; rows.push([]); }
        rows[row].push([from, to]);
        label.style.left = left < x ? "auto" : `calc(${label.dataset.at}% + 12px)`;
        label.style.right = left < x ? `calc(${100 - label.dataset.at}% + 12px)` : "auto";
        label.style.top = `${10 + row * 40}px`;
        label.previousElementSibling.style.top = `${14 + row * 40}px`;
      });
      lane.style.minHeight = `${Math.max(rows.length, 1) * 40 + 14}px`;
    });
  }

  // --- Decision record -----------------------------------------------------------------------

  // The register's totals, as the spec asks: open, due soon, decided and reversals.
  function decisionSummary() {
    const s = data.cdr_summary;
    const facts = [["Open", s.open], ["Due in the next two weeks", s.due_soon], ["Decided", s.decided], ["Reversals", s.reversals]];
    if (s.outside) facts.push(["Decided outside the agreed list", s.outside]);
    return `<dl class="card decision-summary">${facts.map(([k, v]) => `<div><dt>${k}</dt><dd class="num">${v}</dd></div>`).join("")}</dl>`;
  }

  const people = (list) => list.map((p) => `${esc(p.name)}${p.role ? ` <span class="role">(${esc(p.role)})</span>` : ""}`).join(", ");
  // "untracked": no register says how far it is built, so the client page makes no claim and the team page says so.
  const BUILT = { yes: ["completed", "Built"], partly: ["in_progress", "Partly built"], not_yet: ["not_started", "Not built yet"], untracked: ["not_started", "Build not tracked"] };

  const facts = (rows, name) => (rows.length ? `<dl class="${name}">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>` : "");

  // One decision: its current row in full, the row it changed, and its history underneath.
  function decisionRecord(chain) {
    const d = chain.current;
    const open = d.status === "open";
    const before = chain.history[chain.history.length - 1];
    // An open question replaced word for word has only had its date moved, so say that and no more.
    const redated = before && !before.decision && before.question === d.question && before.decide_by && d.decide_by;
    const changeBox = redated ? `<div class="change-note"><strong>Date moved</strong> from <span class="num">${midDate(before.decide_by)}</span> to <span class="num">${midDate(d.decide_by)}</span></div>`
      : before ? `<div class="change-note"><strong>${before.decision ? "Changes" : "Replaces"} ${esc(before.id)}</strong>, which ${before.decision ? `had decided: ${esc(before.decision)}` : `asked: ${esc(before.question)}`}</div>` : "";
    const rows = [
      ["Who decides", d.deciders.length ? people(d.deciders) : "Not agreed yet"],
      open ? ["Decide by", d.decide_by ? `<span class="num">${midDate(d.decide_by)}</span>` : NO_DATE] : null,
      open && d.options ? ["Options", esc(d.options), "long"] : null,
      open && d.recommendation ? ["Our recommendation", esc(d.recommendation), "long"] : null,
      !open ? ["Decided by", `${d.decided_by.length ? people(d.decided_by) : "Not recorded"}${d.decided ? `, <span class="num">${midDate(d.decided)}</span>` : ""}`] : null,
      !open && d.rationale ? ["Why", esc(d.rationale), "long"] : null,
      !open && d.evidence ? ["Where it was agreed", esc(d.evidence)] : null,
      d.milestone ? [open ? "Holds up" : "Milestone", esc(d.milestone)] : null,
      ["Raised", d.raised === "planned" ? "In the plan from the start" : `By ${esc(client)} along the way`],
      internal && (d.tracker_issue || d.ddrs.length) ? ["Tracker and design records", esc([d.tracker_issue, ...d.ddrs].filter(Boolean).join(", "))] : null,
    ].filter(Boolean);
    const flags = [
      d.overdue ? lateFlag(true) : d.due_soon ? flag("ask", "Due soon") : "",
      chain.history.some((h) => h.decision) ? flag("check", "Changed after being decided") : "",
      d.outside_deciders.length ? flag("check", "Decided outside the agreed list") : "",
      d.built && (d.built !== "untracked" || internal) ? `<span class="chip" data-status="${BUILT[d.built][0]}">${BUILT[d.built][1]}</span>` : "",
    ].join("");
    const history = chain.history.length ? `<details class="chain-history"><summary>History: ${[...chain.history, d].map((h) => esc(h.id)).join(", then ")}</summary><ol>${chain.history.map((h) =>
      `<li><span class="record-id">${esc(h.id)}</span> ${h.decision ? `Decided: ${esc(h.decision)}` : `Asked: ${esc(h.question)}${h.decide_by ? ` Decide by <span class="num">${midDate(h.decide_by)}</span>` : ""}`}${h.decided ? `, <span class="num">${midDate(h.decided)}</span>` : ""}${h.decided_by.length ? `, by ${esc(names(h.decided_by))}` : ""}</li>`).join("")}</ol></details>` : "";
    return `<article class="record" data-status="${esc(d.status)}" data-deciders="${esc(d.deciders.map((p) => p.name).join("|"))}" data-milestone="${esc(d.milestone)}">
      <div class="record-head"><span class="record-id">${esc(d.id)}</span><span class="record-title">${esc(d.subject)}</span><span class="chips">${flags}${decisionChip(d.status)}</span></div>
      <p class="record-question">${esc(d.question)}</p>
      ${d.decision ? `<p class="decision-text">${esc(d.decision)}</p>` : ""}${changeBox}
      ${facts(rows.filter((row) => !row[2]), "record-body")}${facts(rows.filter((row) => row[2]), "record-body record-long")}${history}</article>`;
  }

  function decisionsBlock() {
    if (!data.cdrs.length) {
      return `<section class="block" id="decisions"><div class="block-head"><h2>Decision record</h2></div><div class="card empty">No client decisions have been recorded yet.</div></section>`;
    }
    // Settled decisions fold like finished work; open ones, changes and decisions made outside the agreed list stay in view.
    const shown = data.cdrs.filter((c) => c.current.status === "open" || c.history.length || c.current.outside_deciders.length);
    const settled = data.cdrs.filter((c) => !shown.includes(c));
    const deciders = [...new Set(data.cdrs.flatMap((c) => c.current.deciders.map((p) => p.name)))].sort();
    const milestones = [...new Set(data.cdrs.map((c) => c.current.milestone).filter(Boolean))];
    const select = (key, label, all, values) => `<label class="filter"><span>${label}</span><select data-filter="${key}"><option value="">${all}</option>${values.map((v) => `<option>${esc(v)}</option>`).join("")}</select></label>`;
    const filters = deciders.length > 1 || milestones.length > 1 ? `<div class="filters">${deciders.length > 1 ? select("decider", "Who decides", "Everyone", deciders) : ""}${milestones.length > 1 ? select("milestone", "Milestone", "Every milestone", milestones) : ""}<p class="filter-empty" hidden>No decisions match.</p></div>` : "";
    return `<section class="block" id="decisions"><div class="block-head"><h2>Decision record</h2><p>What ${esc(client)} has decided, who decided it and when, and what is still open.</p></div>
      ${decisionSummary()}
      </section>
      ${fold("decision-list", `Every decision <span class="num">(${data.cdrs.length})</span>`, "", `${filters}<div class="records">${shown.map(decisionRecord).join("")}
        ${settled.length ? `<div class="done-fold">${finishedFold("settled-decisions", plural(settled.length, "settled decision", "settled decisions"), settled.map(decisionRecord).join(""))}</div>` : ""}</div>`, true)}`;
  }

  // Finished items fold into one ticked line, everywhere, so what is left stands out.
  const finishedFold = (id, label, content) => `<button class="done-head" type="button" aria-expanded="false" aria-controls="${id}" data-fold>${icon("completed")}<span>${label}</span>${caret}</button>
    <div class="collapse" id="${id}" data-open="false"><div>${content}</div></div>`;

  // --- Deliverables and history (folded) -----------------------------------------------------

  function deliverablesFold() {
    const rows = (items, side) => items.map((d) => {
      const status = `<span class="chips">${chip(d.status)}${d.overdue ? lateFlag(side === "client") : ""}${changedFlag(d)}</span>`;
      const owner = d.owner ? `<span class="sub">${esc(d.owner)}</span>` : "";
      return `<tr><td class="name">${esc(d.name)}${owner}${d.task ? `<span class="sub">Part of ${esc(d.task)}</span>` : ""}${sources(d.source)}</td><td class="due">${due(d, "due")}</td><td>${status}</td></tr>`;
    }).join("");
    const head = `<thead><tr><th scope="col">Deliverable</th><th scope="col">Due</th><th scope="col">Status</th></tr></thead>`;
    const table = (items, side) => {
      const open = items.filter((d) => d.status !== "completed");
      const done = items.filter((d) => d.status === "completed");
      return `<div class="card table-card">${open.length ? `<table class="deliverable-table">${head}<tbody>${rows(open, side)}</tbody></table>` : ""}
        ${done.length ? `<div class="done-fold">${finishedFold(`done-${side}`, `${plural(done.length, "item", "items")} finished`, `<table class="deliverable-table">${head}<tbody>${rows(done, side)}</tbody></table>`)}</div>` : ""}</div>`;
    };
    // A side with nothing to hand over is left out, so the two are never set against each other as a score.
    const sides = [[fromUs, "unity", "Unity"], [fromClient, "client", client]].filter(([items]) => items.length);
    if (!sides.length) return "";
    const note = sides.map(([items, , name]) => `${items.length} from ${esc(name)}`).join(", ");
    const sections = sides.map(([items, side, name]) => `<section><h3>From ${esc(name)}</h3>${table(items, side)}</section>`).join("");
    return fold("deliverables", sides.length === 2 ? "Deliverables both ways" : "Deliverables", note,
      sides.length === 2 ? `<div class="two-col">${sections}</div>` : sections, true);
  }

  const MOVED = [
    ["completed", "Completed"], ["started", "Started"], ["blocked", "Blocked"], ["unblocked", "No longer blocked"],
    ["went_back", "Moved back"], ["replanned", "Dates moved"], ["added", "Added to the plan"], ["removed", "Removed from the plan"],
    ["decided", "Decided"], ["new_decisions", "New decisions to make"], ["changed", "Decisions changed"], ["restated", "Questions re-dated or reworded"], ["key_dates", "Key dates"],
    ["blockers_raised", "Blockers raised"], ["blockers_cleared", "Blockers cleared"],
  ];

  function movedItem(key, item) {
    if (key === "replanned") {
      const parts = Object.keys(item.now).filter((k) => item.now[k] !== item.was[k]).map((k) => {
        const word = { start: "Start", end: "End", due: "Due", date: "Date" }[k];
        return `${word} ${item.was[k] ? shortDate(item.was[k]) : NO_DATE.toLowerCase()} to ${item.now[k] ? shortDate(item.now[k]) : NO_DATE.toLowerCase()}`;
      });
      return `<li>${esc(item.name)} <span class="sub">${parts.join("; ")}${item.reason ? `: ${esc(item.reason)}` : ""}</span></li>`;
    }
    if (key === "went_back") return `<li>${esc(item.name)} <span class="sub">${STATUS[item.was]} to ${STATUS[item.now].toLowerCase()}</span></li>`;
    if (key === "decided") return `<li>${esc(item.subject)} <span class="sub">${esc(item.decision)}</span></li>`;
    if (key === "new_decisions") return `<li>${esc(item.subject)} <span class="sub">${item.decide_by ? `Decide by <span class="num">${shortDate(item.decide_by)}</span>` : NO_DATE}</span></li>`;
    if (key === "key_dates") {
      const moved = item.was_deliver_on && item.was_deliver_on !== item.deliver_on ? `Delivery ${shortDate(item.was_deliver_on)} to ${shortDate(item.deliver_on)}` : "";
      const status = item.was_status !== item.status ? (item.was_status ? `${item.was_status} to ${item.status}` : `Added, ${item.status}`) : "";
      return `<li>${esc(item.deliverable)} <span class="sub">${[moved, status].filter(Boolean).join("; ")}</span></li>`;
    }
    if (key === "changed" || key === "restated") return `<li>${esc(item.subject)} <span class="sub">${esc(item.id)} changes ${esc(item.supersedes)}${item.decision ? `: ${esc(item.decision)}` : ""}</span></li>`;
    if (key.startsWith("blockers")) return `<li>${esc(item.summary)}</li>`;
    return `<li>${esc(item.name)}${item.task ? ` <span class="sub">${esc(item.task)}</span>` : ""}</li>`;
  }

  function historyFold() {
    const entries = data.history.map((entry, index) => {
      const moved = entry.moved;
      const kinds = moved ? MOVED.filter(([key]) => moved[key].length) : [];
      const counts = kinds.map(([key, label]) => `<span class="chip" data-flag="count">${label} ${moved[key].length}</span>`).join("");
      const detail = !moved
        ? `<div class="moved"><p class="sub">The first update: the starting point later updates are compared with.</p></div>`
        : kinds.length
          ? `<div class="moved">${kinds.map(([key, label]) => `<div><h4>${label}</h4><ul>${moved[key].map((item) => movedItem(key, item)).join("")}</ul></div>`).join("")}</div>`
          : `<div class="moved"><p class="sub">Nothing in the plan moved.</p></div>`;
      const label = entry.state === "draft" ? "Draft" : shortDate(entry.as_of);
      return `<div class="update"><button class="update-head" type="button" aria-expanded="false" aria-controls="moved-${index}" data-update>
          <span class="update-date">${label}</span><span class="update-headline">${entry.headline ? esc(entry.headline) : "Headline not written yet"}</span><span class="chips">${counts}</span>${caret}</button>
        <div class="collapse" id="moved-${index}" data-open="false"><div>${detail}</div></div></div>`;
    }).join("");
    const drift = data.drift.length
      ? `<div class="card table-card"><table><thead><tr><th scope="col">Work</th><th scope="col">Originally</th><th scope="col">Now</th><th scope="col">Moved by</th><th scope="col">Why</th></tr></thead><tbody>${data.drift.map((row) => {
        const slip = row.slip_days === 0 ? "End date unchanged" : `${row.slip_days > 0 ? "Later by" : "Earlier by"} ${howLong(Math.abs(row.slip_days))}`;
        return `<tr><td class="name">${esc(row.name)}<span class="sub">${esc(row.group)}</span></td><td>${span(row.baseline.start, row.baseline.end)}</td><td>${span(row.current.start, row.current.end)}</td><td class="num">${slip}</td><td>${row.changes.map((ch) => `<span class="sub"><span class="num">${shortDate(ch.on)}</span>: ${esc(ch.reason)}</span>`).join("")}</td></tr>`;
      }).join("")}</tbody></table></div>`
      : `<div class="card empty">No stage dates have moved from the original plan.</div>`;
    return fold("history", "Earlier updates", `${plural(data.history.length, "update", "updates")}${data.drift.length ? `, ${plural(data.drift.length, "stage", "stages")} moved from the original dates` : ""}`,
      `<h3>Updates</h3><div class="card updates">${entries}</div><h3>How dates have moved</h3>${drift}`, true);
  }

  // --- Page ----------------------------------------------------------------------------------

  const stamp = update.published_at ? `Published ${moment(update.published_at)}` : `Draft, not yet shared. Sources read ${moment(update.generated_at)}`;
  const linearLink = internal
    ? `<a class="text-link" href="${esc(data.project.linear_project_url)}" target="_blank" rel="noopener">Open the project in Linear</a>` : "";
  const badges = [
    internal ? `<span class="mast-badge" data-kind="internal">Internal: not for ${esc(client)}</span>` : "",
    isDraft ? `<span class="mast-badge" data-kind="draft">Draft</span>` : "",
  ].join("");

  app.innerHTML = `
    <header class="masthead"><div class="masthead-inner">
      <div class="lockup"><span class="lockup-client">${esc(client)} × Unity Advisory</span><h1 class="lockup-name">${esc(data.project.name)}</h1></div>
      <div class="mast-meta">${badges}<span class="mast-date">Update for <strong>${longDate(update.as_of)}</strong></span>
        ${framed ? "" : `<button class="mast-button" type="button" data-action="print">Print or save as PDF</button>`}</div>
    </div></header>
    <nav class="tabbar" aria-label="Pages"><div class="tabbar-inner" role="tablist">
      <button class="tab" type="button" role="tab" id="tab-delivery" aria-controls="panel-delivery" aria-selected="true" data-tab="delivery">Delivery</button>
      <button class="tab" type="button" role="tab" id="tab-decisions" aria-controls="panel-decisions" aria-selected="false" tabindex="-1" data-tab="decisions">Decisions${openDecisions.length ? ` <span class="tab-count num">${openDecisions.length} open</span>` : ""}</button>
    </div></nav>
    <main>
      <section class="tab-panel" id="panel-delivery" role="tabpanel" aria-labelledby="tab-delivery">${top()}
        ${timeline()}
        <div class="layout">${plan()}${rail()}</div>
        ${risksFold()}${deliverablesFold()}${historyFold()}
        <div class="page-next"><button class="button" type="button" data-tab="decisions">Next: Decisions${openDecisions.length ? ` <span class="tab-count num">${openDecisions.length} open</span>` : ""} <span aria-hidden="true">→</span></button></div>
      </section>
      <section class="tab-panel" id="panel-decisions" role="tabpanel" aria-labelledby="tab-decisions" hidden>${decisionsBlock()}</section>
    </main>
    <footer class="footer"><span>${stamp}</span><span>${linearLink}</span></footer>`;
  document.title = `${client}: ${data.project.name} - ${isDraft ? "draft update" : "update"}, ${midDate(update.as_of)}`;

  // --- Behaviour -----------------------------------------------------------------------------

  function toggle(control, open) {
    control.setAttribute("aria-expanded", String(open));
    document.getElementById(control.getAttribute("aria-controls")).dataset.open = String(open);
  }

  // The decision filters: by who decides and by milestone, both at once.
  app.addEventListener("change", (event) => {
    if (!event.target.closest("[data-filter]")) return;
    const want = Object.fromEntries([...app.querySelectorAll("[data-filter]")].map((s) => [s.dataset.filter, s.value]));
    let matches = 0;
    app.querySelectorAll("#decision-list .record").forEach((record) => {
      const match = (!want.decider || record.dataset.deciders.split("|").includes(want.decider))
        && (!want.milestone || record.dataset.milestone === want.milestone);
      record.hidden = !match;
      if (match) matches += 1;
    });
    app.querySelector(".filter-empty").hidden = matches > 0;
    // A filtered list never hides a match: the settled fold opens, and its label counts only what matches.
    const settledHead = app.querySelector("[aria-controls=settled-decisions]");
    if (!settledHead) return;
    const settled = app.querySelectorAll("#settled-decisions .record:not([hidden])").length;
    settledHead.querySelector("span").textContent = plural(settled, "settled decision", "settled decisions");
    settledHead.parentElement.hidden = settled === 0;
    if (settled && (want.decider || want.milestone)) toggle(settledHead, true);
  });

  // Two pages, as the spec asks: delivery tracking, then the client's decisions.
  const tabs = [...app.querySelectorAll("[role=tab]")];
  function show(name, focus = false) {
    tabs.forEach((tab) => {
      const on = tab.dataset.tab === name;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      if (on && focus) tab.focus();
      document.getElementById(tab.getAttribute("aria-controls")).hidden = !on;
    });
    if (name === "delivery") layoutMarkers(app);
  }
  app.querySelector("[role=tablist]").addEventListener("keydown", (event) => {
    const step = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
    if (!step) return;
    const at = tabs.findIndex((tab) => tab.getAttribute("aria-selected") === "true");
    show(tabs[(at + step + tabs.length) % tabs.length].dataset.tab, true);
  });

  app.addEventListener("click", (event) => {
    const tab = event.target.closest("[data-tab]");
    if (tab) { show(tab.dataset.tab, true); window.scrollTo(0, 0); return; }
    const target = event.target.closest("[data-stage], [data-fold], [data-update], [data-action]");
    if (!target || event.target.closest("a.issue-link")) return;
    if (!target.dataset.action) { toggle(target, target.getAttribute("aria-expanded") !== "true"); return; }
    if (target.dataset.action === "print") window.print();
    if (target.dataset.action === "expand-all") {
      const open = target.getAttribute("aria-pressed") !== "true";
      target.setAttribute("aria-pressed", String(open));
      target.textContent = open ? "Fold finished stages" : "Show every step";
      app.querySelectorAll("[data-stage]").forEach((head) => {
        toggle(head, open || head.closest(".stage").dataset.status !== "completed");
      });
    }
  });

  // The PDF is the page as it stands on screen, so what was presented is what is sent; the chart's labels re-fit to the paper.
  window.addEventListener("beforeprint", () => layoutMarkers(app));
  window.addEventListener("afterprint", () => layoutMarkers(app));

  // The side column sticks below the tab bar, or, when taller than the window, with its foot just above the window's foot.
  const sideColumn = app.querySelector(".rail");
  const placeRail = () => {
    if (!sideColumn) return;
    const below = (document.querySelector(".tabbar")?.offsetHeight || 0) + 24;
    sideColumn.style.setProperty("--rail-top", `${Math.min(below, innerHeight - sideColumn.offsetHeight - 24)}px`);
  };
  if (sideColumn) new ResizeObserver(placeRail).observe(sideColumn);

  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { layoutMarkers(app); placeRail(); }, 120);
  });
  // A link to #decisions opens that page; anything else opens on delivery.
  show(location.hash === "#decisions" ? "decisions" : "delivery");
})();

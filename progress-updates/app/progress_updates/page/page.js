(() => {
  "use strict";

  const data = JSON.parse(document.getElementById("progress-data").textContent);
  const app = document.getElementById("app");
  const internal = data.audience === "internal";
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
  const chip = (status) => (status ? `<span class="chip" data-status="${esc(status)}">${STATUS[status]}</span>` : "");
  const flag = (kind, text) => `<span class="chip" data-flag="${kind}">${esc(text)}</span>`;
  const changedFlag = (item) => (item.changed ? flag("changed", "Updated") : "");
  const DECISION = {
    open: ["in_progress", "Open"], decided: ["completed", "Decided"],
    reopened: ["not_started", "Reopened"], withdrawn: ["not_started", "Withdrawn"],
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

  // --- Derived lists -------------------------------------------------------------------------

  const asOf = toDay(update.as_of);
  const windowEnd = toDay(update.window_end);
  const tasks = data.groups.flatMap((group) => group.tasks.map((task) => ({ ...task, group: group.name })));
  const anySteps = tasks.some((task) => task.subtasks.length);
  const fromUs = data.deliverables.filter((d) => d.from === "unity");
  const fromClient = data.deliverables.filter((d) => d.from === "client");
  const clientBlockers = data.blockers.filter((b) => b.side === "client");
  const otherBlockers = data.blockers.filter((b) => b.side !== "client");
  const openDecisions = data.decisions.filter((d) => d.status === "open");
  const needed = fromClient
    .filter((d) => d.status !== "completed" && (d.blockers.length || d.overdue || !d.due || toDay(d.due) <= windowEnd))
    .sort((a, b) => Number(b.blockers.length > 0) - Number(a.blockers.length > 0)
      || Number(b.overdue) - Number(a.overdue) || byDate(a.due) - byDate(b.due));
  const looseClientBlockers = clientBlockers.filter((b) => !b.deliverable);
  const laterFromClient = fromClient.filter((d) => d.status !== "completed" && !needed.includes(d)).length;
  const nextMilestone = data.milestones.find((m) => m.status !== "completed" && toDay(m.date) >= asOf);

  // --- Tabs ----------------------------------------------------------------------------------

  const TABS = [
    { id: "overview", label: "Overview", render: overview },
    { id: "plan", label: "Plan", render: plan },
    { id: "deliverables", label: "Deliverables", render: deliverables,
      count: data.deliverables.filter((d) => d.overdue).length, unit: "overdue", tone: "attention" },
    { id: "decisions", label: "Decisions", render: decisions,
      count: openDecisions.length, unit: "open", tone: openDecisions.some((d) => d.overdue) ? "attention" : "" },
    { id: "blockers", label: "Blockers and risks", render: blockers,
      count: data.blockers.length, unit: "blocking", tone: "attention" },
    { id: "history", label: "History", render: historyPanel },
  ];

  function tabButton(tab) {
    const count = tab.count
      ? `<span class="tab-count" data-tone="${tab.tone}">${tab.count}<span class="visually-hidden"> ${tab.unit}</span></span>` : "";
    return `<button class="tab" role="tab" id="tab-${tab.id}" aria-controls="panel-${tab.id}" aria-selected="false" tabindex="-1" data-tab="${tab.id}">${esc(tab.label)}${count}</button>`;
  }

  // --- Overview ------------------------------------------------------------------------------

  function overview() {
    const since = update.compared_to ? longDate(update.compared_to) : null;
    // The first update has nothing to compare with, so its changes show as this week's news.
    const changes = !since && !update.changes.length ? "" : `<section class="section"><h3>${since ? `What changed since ${esc(since)}` : "This week"}</h3>${update.changes.length
      ? `<div class="change-list">${update.changes.map((c) => `<article class="card change"><strong>${esc(c.summary)}</strong><p>${esc(c.why_it_matters)}</p></article>`).join("")}</div>`
      : `<div class="card empty">Nothing material has moved since the last update.</div>`}</section>`;

    const weeks = data.coming_up.map((week, index) => {
      const items = week.items.map((item) => `<li><span class="kind">${esc(comingKind(item))}</span>${esc(item.text)}${item.detail ? ` - ${esc(item.detail)}` : ""}</li>`).join("");
      return `<div class="week" data-current="${index === 0}"><h4>Week of <span class="num">${shortDate(week.start)}</span></h4>${items ? `<ul>${items}</ul>` : `<p class="none">Nothing due</p>`}</div>`;
    }).join("");

    const underWay = tasks.filter((t) => t.status === "in_progress" || t.status === "blocked");
    const underWayList = underWay.length
      ? `<ul class="card side-list">${underWay.map((t) => {
        const done = t.subtasks.filter((s) => s.status === "completed").length;
        return `<li><span class="item-title">${esc(t.name)}</span><span class="item-meta">${chip(t.status)}${t.late ? flag("late", "Late") : ""}<span>${esc(t.group)}</span><span>Due <span class="num">${shortDate(t.end)}</span></span>${t.subtasks.length ? `<span>${done} of ${plural(t.subtasks.length, "step", "steps")} done</span>` : ""}</span></li>`;
      }).join("")}</ul>`
      : `<div class="card empty">Nothing is under way this week.</div>`;

    const needList = needed.map(clientItem).concat(looseClientBlockers.map(blockerItem)).join("");
    const needSection = needList
      ? `<ul class="card side-list">${needList}</ul>`
      : `<div class="card empty">Nothing is needed from ${esc(client)} in the next four weeks.</div>`;
    const laterNote = laterFromClient
      ? `<p class="section-note later-note">${plural(laterFromClient, "more item is", "more items are")} due later. <a class="text-link" href="#deliverables" data-goto="deliverables">See all deliverables</a></p>`
      : "";

    const decisionList = openDecisions.length
      ? `<ul class="card side-list">${openDecisions.slice().sort((a, b) => byDate(a.needed_by) - byDate(b.needed_by)).map((d) =>
        `<li><span class="item-title">${esc(d.title)}</span><span class="item-meta">${d.overdue ? flag("overdue", "Overdue") : ""}<span>${esc(d.decision_owner)}</span><span>${dueLine("Needed by", d, "needed_by")}</span></span><span class="item-note">Unlocks: ${esc(d.unlocks)}</span></li>`).join("")}</ul>`
      : `<div class="card empty">No decisions are waiting on ${esc(client)}.</div>`;

    const metaNext = nextMilestone
      ? `<span>Next milestone: <strong>${esc(nextMilestone.name)}</strong>${nextMilestone.detail ? `, ${esc(nextMilestone.detail)}` : ""}, ${due(nextMilestone, "date")}</span>`
      : "";

    return `<section class="hero"><h2 class="headline" data-length="${update.headline.length > 120 ? "long" : "short"}">${esc(update.headline)}</h2>
      <div class="hero-meta"><span>Week <strong class="num">${update.week}</strong> of ${update.weeks}</span>${metaNext}<span>Handover ${midDate(data.project.end)}</span></div></section>
      <div class="overview-grid">
        <div class="overview-story">
          ${changes}
          <section class="section"><h3>Under way</h3>${underWayList}</section>
          <section class="section"><h3>The next four weeks</h3><div class="card weeks">${weeks}</div></section>
        </div>
        <div class="overview-asks">
          <section class="section"><h3>What we need from ${esc(client)}</h3>${needSection}${laterNote}</section>
          <section class="section"><h3>Decisions needed</h3>${decisionList}</section>
        </div>
      </div>`;
  }

  function comingKind(item) {
    switch (item.kind) {
      case "milestone": return "Milestone";
      case "deliverable": return item.side === "client" ? `Due from ${client}${item.owner ? ` (${item.owner})` : ""}` : "Due from Unity";
      case "decision": return `Decision needed${item.owner ? ` (${item.owner})` : ""}`;
      case "task_starts": return "Starts";
      default: return "Due to finish";
    }
  }

  function clientItem(d) {
    return `<li><span class="item-title">${esc(d.name)}</span>
      <span class="item-meta">${chip(d.status)}${d.overdue ? flag("overdue", "Overdue") : ""}<span>${esc(d.owner)}</span><span>${dueLine("Due", d, "due")}</span></span>
      ${d.blockers.map(waitingBox).join("")}</li>`;
  }

  function blockerItem(b) {
    return `<li><span class="item-title">${esc(b.summary)}</span><span class="item-meta"><span>${esc(b.owner)}</span></span>${waitingBox(b)}</li>`;
  }

  function waitingBox(b) {
    const holds = b.holds_up.length ? `, holding up ${esc(b.holds_up.join(", "))}` : "";
    const waited = b.waiting_days > 0 ? ` for ${howLong(b.waiting_days)}` : " from today";
    return `<div class="waiting"><strong>Blocking us</strong>${waited}${holds}. ${esc(b.why_it_matters)}</div>`;
  }

  // --- Plan ----------------------------------------------------------------------------------

  const gridStart = toDay(data.grid.start);
  const gridSpan = toDay(data.grid.end) + DAY - gridStart;
  const pct = (iso, endOfDay = false) => (((toDay(iso) + (endOfDay ? DAY : 0)) - gridStart) / gridSpan) * 100;

  function plan() {
    // A month label needs about ten days of grid after it, or it runs off the edge.
    const months = [];
    for (let t = gridStart; t < gridStart + gridSpan - 10 * DAY; t += DAY) {
      const iso = new Date(t).toISOString().slice(0, 10);
      if (iso.endsWith("-01") || t === gridStart) months.push(iso);
    }
    const monthLabels = months.map((iso) => `<span class="month" style="left:${pct(iso)}%">${format(iso, { month: "short" })}${iso.endsWith("-01-01") || iso === months[0] ? ` ${format(iso, { year: "numeric" })}` : ""}</span>`).join("");
    const weekTicks = data.grid.weeks.map((iso) => `<span class="week-tick num" style="left:${pct(iso)}%">${format(iso, { day: "numeric" })}</span>`).join("");
    const todayAt = pct(update.as_of);
    const todayLeft = `calc(var(--label) + (100% - var(--label)) * ${todayAt / 100})`;

    const milestoneRow = data.milestones.length ? `<div class="g-row g-markers" data-markers>
        <div class="g-label"><span class="task-name">Milestones</span></div>
        <div class="g-time">${data.milestones.map((m) => `<span class="milestone" data-status="${esc(m.status)}" style="left:${pct(m.date)}%"></span><span class="marker-label" data-at="${pct(m.date)}"><strong>${esc(m.name)}</strong>${m.detail ? `<small>${esc(m.detail)}</small>` : ""}${m.status === "completed" ? "<small>Reached</small>" : ""}</span>`).join("")}</div></div>` : "";

    const groups = data.groups.map((group) => `<div class="g-row g-group"><div class="g-label"><h3>${esc(group.name)}</h3></div><div class="g-time"></div></div>${group.tasks.map(taskRow).join("")}`).join("");

    const markers = (title, items) => (items.length ? `<div class="g-row g-markers" data-markers>
        <div class="g-label"><span class="task-name">${esc(title)}</span></div>
        <div class="g-time">${items.map((item) => `<span class="marker-dot" data-kind="${item.kind}" data-status="${esc(item.status)}" data-flag="${item.overdue ? "overdue" : ""}" style="left:${pct(item.date)}%"></span><span class="marker-label" data-at="${pct(item.date)}">${esc(item.name)}<small>${item.when ? esc(item.when) : shortDate(item.date)}${item.overdue ? ", overdue" : ""}</small></span>`).join("")}</div></div>` : "");
    // Only dated items can sit on the chart; undated ones are listed on the Deliverables and Decisions tabs.
    const ourMarkers = fromUs.filter((d) => d.due).map((d) => ({ kind: "deliverable", name: d.name, date: d.due, when: d.when, status: d.status, overdue: d.overdue }));
    const clientMarkers = fromClient.filter((d) => d.due).map((d) => ({ kind: "deliverable", name: d.name, date: d.due, when: d.when, status: d.status, overdue: d.overdue }))
      .concat(openDecisions.filter((d) => d.needed_by).map((d) => ({ kind: "decision", name: d.title, date: d.needed_by, status: null, overdue: d.overdue })))
      .sort((a, b) => toDay(a.date) - toDay(b.date));

    const used = new Set(tasks.map((t) => t.status));
    const legendItems = [
      used.has("completed") && `<span><span class="swatch" data-status="completed"></span>Complete</span>`,
      used.has("in_progress") && `<span><span class="swatch" data-status="in_progress"></span>In progress</span>`,
      used.has("blocked") && `<span><span class="swatch" data-status="blocked"></span>Blocked</span>`,
      used.has("not_started") && `<span><span class="swatch" data-status="not_started"></span>Not started</span>`,
      tasks.some((t) => t.late) && `<span><span class="swatch" data-late="true"></span>Late</span>`,
      tasks.some((t) => t.baseline) && `<span><span class="swatch" data-baseline="true"></span>Original dates</span>`,
      data.milestones.length && `<span><span class="legend-diamond"></span>Milestone</span>`,
      (ourMarkers.length || clientMarkers.some((m) => m.kind === "deliverable")) && `<span><span class="legend-dot"></span>Deliverable</span>`,
      clientMarkers.some((m) => m.kind === "decision") && `<span><span class="legend-diamond" data-kind="decision"></span>Decision due</span>`,
    ].filter(Boolean).join("");
    const expandAll = anySteps ? `<button class="button" type="button" data-action="expand-all" aria-pressed="false">Show all steps</button>` : "";

    return `<div class="panel-head"><div><h2>Plan</h2><p>Each piece of work from ${midDate(data.project.start)} to handover on ${midDate(data.project.end)}.</p></div></div>
      <div class="plan-tools"><div class="legend" aria-label="Key">${legendItems}</div>${expandAll}</div>
      <div class="gantt-wrap"><div class="gantt" style="--weeks:${data.grid.weeks.length}">
        <div class="g-row g-head" aria-hidden="true"><div class="g-label">Week of</div><div class="g-time">${monthLabels}${weekTicks}<span class="today-label" data-edge="${todayAt < 6 ? "start" : todayAt > 94 ? "end" : ""}" style="left:${todayAt}%">Today, <span class="num">${shortDate(update.as_of)}</span></span></div></div>
        ${milestoneRow}${groups}${markers("Our deliverables", ourMarkers)}${markers(`${client} deliverables and decisions`, clientMarkers)}
        <span class="today" style="left:${todayLeft}" aria-hidden="true"></span>
      </div></div>`;
  }

  function taskRow(task) {
    const flags = [
      task.late ? flag("late", "Late") : "",
      task.waiting_on_client.length ? flag("waiting", `Waiting on ${client}`) : "",
      changedFlag(task),
    ].join("");
    const baseline = task.baseline
      ? `<span class="baseline" style="left:${pct(task.baseline.start)}%;width:${pct(task.baseline.end, true) - pct(task.baseline.start)}%"></span>` : "";
    const srWhen = `${STATUS[task.status]}${task.late ? ", late" : ""}. Planned ${shortDate(task.start)} to ${shortDate(task.end)}${task.baseline ? `, originally ${shortDate(task.baseline.start)} to ${shortDate(task.baseline.end)}` : ""}.`;
    const label = `<div class="g-label"><span class="task-name">${task.subtasks.length ? caret : `<span class="caret-space"></span>`}${esc(task.name)}</span>
          <span class="task-meta">${chip(task.status)}${flags}</span>${task.subtasks.length ? "" : sources(task.source)}</div>`;
    const timeline = `<div class="g-time">${baseline}<span class="bar" data-status="${esc(task.status)}" data-late="${task.late}" style="left:${pct(task.start)}%;width:${pct(task.end, true) - pct(task.start)}%"><span class="bar-text">${span(task.start, task.end)}</span></span><span class="visually-hidden">${esc(srWhen)}</span></div>`;
    if (!task.subtasks.length) return `<div class="g-row g-task" data-steps="none">${label}${timeline}</div>`;
    const steps = `<ul class="subtasks">${task.subtasks.map((s) => `<li><span>${esc(s.name)}</span><span class="chips">${chip(s.status)}${changedFlag(s)}</span>${sources(s.source)}</li>`).join("")}</ul>`;
    return `<div class="g-row g-task" role="button" tabindex="0" aria-expanded="false" aria-controls="steps-${esc(task.id)}" data-task="${esc(task.id)}">${label}${timeline}</div>
      <div class="g-row g-detail" id="steps-${esc(task.id)}"><div class="collapse" data-open="false"><div>${steps}</div></div></div>`;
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
      const width = lane.clientWidth;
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
        label.style.left = `${left}px`;
        label.style.top = `${10 + row * 40}px`;
        label.previousElementSibling.style.top = `${14 + row * 40}px`;
      });
      lane.style.minHeight = `${Math.max(rows.length, 1) * 40 + 14}px`;
    });
  }

  // --- Deliverables --------------------------------------------------------------------------

  function deliverables() {
    const table = (items, side) => {
      if (!items.length) return `<div class="card empty">No deliverables are planned from ${side === "client" ? esc(client) : "Unity"}.</div>`;
      const rows = items.map((d) => {
        const status = `<span class="chips">${chip(d.status)}${d.overdue ? flag("overdue", "Overdue") : ""}${changedFlag(d)}</span>`;
        const owner = side === "client" ? `<span class="sub">${esc(d.owner)}</span>` : "";
        const waits = d.blockers.length ? `<tr class="blocker-row"><td colspan="3">${d.blockers.map(waitingBox).join("")}</td></tr>` : "";
        return `<tr><td class="name">${esc(d.name)}${owner}${d.task ? `<span class="sub">Part of ${esc(d.task)}</span>` : ""}${sources(d.source)}</td><td class="due">${due(d, "due")}</td><td>${status}</td></tr>${waits}`;
      }).join("");
      return `<div class="card table-card"><table><thead><tr><th scope="col">Deliverable</th><th scope="col">Due</th><th scope="col">Status</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    };
    return `<div class="panel-head"><div><h2>Deliverables</h2><p>What each side hands over, and when, in date order.</p></div></div>
      <div class="two-col">
        <section class="section"><h3>From Unity</h3>${table(fromUs, "unity")}</section>
        <section class="section"><h3>From ${esc(client)}</h3>${table(fromClient, "client")}</section>
      </div>`;
  }

  // --- Decisions -----------------------------------------------------------------------------

  let decisionFilter = openDecisions.length ? "open" : "all";

  function decisions() {
    const decided = data.decisions.filter((d) => d.status === "decided");
    const shown = decisionFilter === "open" ? openDecisions : decisionFilter === "decided" ? decided : data.decisions;
    // A filter with nothing in it is left out; "All" always stays.
    const choices = [["open", "Open", openDecisions.length], ["decided", "Decided", decided.length], ["all", "All", data.decisions.length]]
      .filter(([id, , n]) => n || id === "all");
    const filter = data.decisions.length ? `<div class="segmented" role="group" aria-label="Show decisions">
      ${choices.map(([id, label, n]) => `<button type="button" data-filter="${id}" aria-pressed="${decisionFilter === id}">${label} <span class="num">${n}</span></button>`).join("")}</div>` : "";
    const records = shown.length ? `<div class="records">${shown.map(decisionRecord).join("")}</div>`
      : `<div class="card empty">${data.decisions.length ? "No decisions match this filter." : "No decisions have been recorded yet."}</div>`;
    return `<div class="panel-head"><div><h2>Decisions</h2><p>${esc(client)}'s decision record: what has been decided, by whom, and what is still open.</p></div><div class="head-side">${filter}</div></div>${whoDecides()}${decisionSummary()}${records}`;
  }

  // Who to go to for each kind of decision, as agreed with the client.
  function whoDecides() {
    if (!data.decision_owners.length) return "";
    const rows = data.decision_owners.map((o) => `<tr><td class="name">${esc(o.area)}</td><td>${esc(o.owner)}</td><td>${o.consulted.length ? esc(o.consulted.join(", ")) : "No one else"}</td></tr>`).join("");
    return `<section class="section who-decides"><h3>Who decides what</h3><div class="card table-card"><table><thead><tr><th scope="col">Kind of decision</th><th scope="col">Owner</th><th scope="col">Consulted</th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
  }

  // The record's totals: how many decisions were made, and how many were changed afterwards and at what cost.
  function decisionSummary() {
    const s = data.decision_summary;
    if (!s.made && !s.changed) return "";
    const facts = [`<div><dt>Decisions made</dt><dd class="num">${s.made}</dd></div>`];
    if (s.changed) {
      facts.push(`<div><dt>Changed after being decided</dt><dd class="num">${s.changed}</dd></div>`);
      facts.push(`<div><dt>Extra work from changes</dt><dd class="num">${s.rework_days ? plural(s.rework_days, "day", "days") : "None recorded"}${s.rework_unknown ? `<span class="sub">${plural(s.rework_unknown, "change", "changes")} still to estimate</span>` : ""}</dd></div>`);
      if (s.late_changes) facts.push(`<div><dt>Changed after being fixed</dt><dd class="num">${s.late_changes}</dd></div>`);
    }
    if (s.decided_by_someone_else) facts.push(`<div><dt>Decided by someone other than the owner</dt><dd class="num">${s.decided_by_someone_else}</dd></div>`);
    return `<dl class="card decision-summary">${facts.join("")}</dl>`;
  }

  function decisionRecord(d) {
    const open = d.status === "open";
    const ch = d.change;
    const rows = [
      ["Owner", esc(d.decision_owner)],
      d.consulted.length ? ["Consulted", esc(d.consulted.join(", "))] : null,
      open ? ["Needed by", d.needed_by ? `<span class="num">${midDate(d.needed_by)}</span>` : NO_DATE] : null,
      ["What it unlocks", esc(d.unlocks)],
      open ? ["Options", d.options.length ? `<ul class="options">${d.options.map((o) => `<li>${esc(o)}</li>`).join("")}</ul>` : "To be set out"] : null,
      d.decided_on ? ["Decided by", `${esc(d.decided_by)}, <span class="num">${midDate(d.decided_on)}</span>`] : null,
      d.locks_at ? ["Fixed from", esc(d.locks_at)] : null,
      d.reopen_if ? ["Reopened only if", esc(d.reopen_if)] : null,
      ["Where it was agreed", esc(d.source)],
      d.replaced_by ? ["Replaced by", esc(d.replaced_by)] : null,
    ].filter(Boolean);
    const changeBox = ch ? `<div class="change-note">
        <strong>Changes ${esc(ch.reverses)}</strong>, which had decided: ${esc(ch.reversed_decision)}
        <dl class="record-body"><div><dt>Asked for by</dt><dd>${esc(ch.requested_by)}, <span class="num">${midDate(ch.requested_on)}</span></dd></div>
        <div><dt>Extra work</dt><dd>${ch.rework_days === null ? "Not yet estimated" : plural(ch.rework_days, "day", "days")}</dd></div>
        ${ch.late ? `<div><dt>Timing</dt><dd>After ${esc(ch.reverses)} was fixed at ${esc(ch.late_gate)}</dd></div>` : ""}</dl></div>` : "";
    const flags = [
      d.overdue ? flag("overdue", "Overdue") : "",
      ch && ch.late ? flag("late", "Late change") : "",
      d.decided_by_someone_else ? flag("waiting", "Not decided by its owner") : "",
    ].join("");
    return `<article class="card record"><div class="record-head"><span class="record-id">${esc(d.id)}</span><span class="record-title">${esc(d.title)}</span><span class="chips">${flags}${decisionChip(d.status)}</span></div>
      ${d.decision ? `<p class="decision-text">${esc(d.decision)}</p>` : ""}${changeBox}
      <dl class="record-body">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl></article>`;
  }

  // --- Blockers and risks --------------------------------------------------------------------

  function blockers() {
    const blockerRecord = (b) => `<article class="card record" data-tone="blocking"><div class="record-head"><span class="record-title">${esc(b.summary)}</span></div>
      <dl class="record-body"><div><dt>Owner</dt><dd>${esc(b.owner)}</dd></div>
      <div><dt>Blocking since</dt><dd><span class="num">${midDate(b.since)}</span>${b.waiting_days > 0 ? ` (${howLong(b.waiting_days)})` : ""}</dd></div>
      ${b.holds_up.length ? `<div><dt>Holds up</dt><dd>${esc(b.holds_up.join(", "))}</dd></div>` : ""}
      <div><dt>Why it matters</dt><dd>${esc(b.why_it_matters)}</dd></div></dl></article>`;
    const risk = (r) => `<article class="card record"><div class="record-head"><span class="record-title">${esc(r.summary)}</span></div>
      <dl class="record-body"><div><dt>Impact</dt><dd>${esc(r.impact)}</dd></div><div><dt>What we're doing</dt><dd>${esc(r.mitigation)}</dd></div><div><dt>Owner</dt><dd>${esc(r.owner)}</dd></div></dl></article>`;
    const question = (q) => `<article class="card record"><div class="record-head"><span class="record-title">${esc(q.question)}</span></div>
      <dl class="record-body"><div><dt>Who can answer</dt><dd>${esc(q.answer_owner)}</dd></div><div><dt>What it unlocks</dt><dd>${esc(q.unlocks)}</dd></div></dl></article>`;
    const sections = [
      [`Waiting on ${client}`, clientBlockers, blockerRecord, `nothing is waiting on ${client}`],
      ["Other blockers", otherBlockers, blockerRecord, "there are no other blockers"],
      ["Risks", data.risks, risk, "no risks are recorded"],
      ["Open questions", data.questions, question, "there are no open questions"],
    ];
    const filled = sections.filter(([, items]) => items.length);
    const empty = sections.filter(([, items]) => !items.length).map(([, , , none]) => esc(none));
    const emptyList = empty.join(", ").replace(/, ([^,]*)$/, " and $1");
    const clear = empty.length
      ? `<p class="all-clear">${filled.length ? emptyList.charAt(0).toUpperCase() + emptyList.slice(1) : `Nothing is blocking the plan: ${emptyList}`}.</p>` : "";
    return `<div class="panel-head"><div><h2>Blockers and risks</h2><p>What could slow the plan, and who is dealing with it.</p></div></div>
      ${filled.map(([title, items, render]) => `<section class="section"><h3>${esc(title)}</h3><div class="records">${items.map(render).join("")}</div></section>`).join("")}${clear}`;
  }

  // --- History -------------------------------------------------------------------------------

  const MOVED = [
    ["completed", "Completed"], ["started", "Started"], ["blocked", "Blocked"], ["unblocked", "No longer blocked"],
    ["went_back", "Moved back"], ["replanned", "Dates moved"], ["added", "Added to the plan"], ["removed", "Removed from the plan"],
    ["decided", "Decided"], ["new_decisions", "New decisions to make"], ["reopened", "Decisions reopened"],
    ["withdrawn", "Decisions withdrawn"], ["blockers_raised", "Blockers raised"], ["blockers_cleared", "Blockers cleared"],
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
    if (key === "decided") return `<li>${esc(item.title)} <span class="sub">${esc(item.decision)}</span></li>`;
    if (key === "new_decisions") return `<li>${esc(item.title)} <span class="sub">${item.needed_by ? `Needed by <span class="num">${shortDate(item.needed_by)}</span>` : NO_DATE}</span></li>`;
    if (key === "reopened" || key === "withdrawn") return `<li>${esc(item.title)}</li>`;
    if (key.startsWith("blockers")) return `<li>${esc(item.summary)}</li>`;
    return `<li>${esc(item.name)}${item.task ? ` <span class="sub">${esc(item.task)}</span>` : ""}</li>`;
  }

  function historyPanel() {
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
      const open = index === 0;
      return `<div class="update"><button class="update-head" type="button" aria-expanded="${open}" aria-controls="moved-${index}">
          <span class="update-date">${label}</span><span class="update-headline">${entry.headline ? esc(entry.headline) : "Headline not written yet"}</span><span class="chips">${counts}</span>${caret}</button>
        <div class="collapse" id="moved-${index}" data-open="${open}"><div>${detail}</div></div></div>`;
    }).join("");
    const drift = data.drift.length
      ? `<div class="card table-card"><table><thead><tr><th scope="col">Work</th><th scope="col">Originally</th><th scope="col">Now</th><th scope="col">Moved by</th><th scope="col">Why</th></tr></thead><tbody>${data.drift.map((row) => {
        const slip = row.slip_days === 0 ? "End date unchanged" : `${row.slip_days > 0 ? "Later by" : "Earlier by"} ${howLong(Math.abs(row.slip_days))}`;
        return `<tr><td class="name">${esc(row.name)}<span class="sub">${esc(row.group)}</span></td><td>${span(row.baseline.start, row.baseline.end)}</td><td>${span(row.current.start, row.current.end)}</td><td class="num">${slip}</td><td>${row.changes.map((ch) => `<span class="sub"><span class="num">${shortDate(ch.on)}</span>: ${esc(ch.reason)}</span>`).join("")}</td></tr>`;
      }).join("")}</tbody></table></div>`
      : `<div class="card empty">No dates have moved from the original plan.</div>`;
    return `<div class="panel-head"><div><h2>History</h2><p>Every update, and how the plan's dates have moved.</p></div></div>
      <section class="section"><h3>Updates</h3><div class="card updates">${entries}</div></section>
      <section class="section"><h3>How dates have moved</h3>${drift}</section>`;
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
        <div class="mast-actions"><button class="mast-button" type="button" data-action="present">Present</button><button class="mast-button" type="button" data-action="print">Print or save as PDF</button></div></div>
    </div></header>
    <nav class="tabbar" aria-label="Sections"><div class="tabbar-inner">
      <span class="present-title">${esc(data.project.name)}, ${midDate(update.as_of)}</span><span class="present-badges">${badges}</span>
      <div class="tabs" role="tablist">${TABS.map(tabButton).join("")}</div>
      <div class="present-nav"><span class="present-count" aria-live="polite"></span><button class="button" type="button" data-action="previous">Previous</button><button class="button" type="button" data-action="next">Next</button><button class="button" type="button" data-action="exit">Exit</button></div></div></nav>
    <main>${TABS.map((tab) => `<section class="tab-panel" role="tabpanel" id="panel-${tab.id}" aria-labelledby="tab-${tab.id}" tabindex="-1" hidden>${tab.render()}</section>`).join("")}</main>
    <footer class="footer"><span>${stamp}</span><span>${linearLink}</span></footer>`;
  document.title = `${client}: ${data.project.name} - ${isDraft ? "draft update" : "update"}, ${midDate(update.as_of)}`;

  // --- Behaviour -----------------------------------------------------------------------------

  const tabs = [...app.querySelectorAll(".tab")];
  const presentCount = app.querySelector(".present-count");
  let current = null;
  const presenting = () => document.body.classList.contains("presenting");

  function show(id, { focus = false } = {}) {
    // An unknown or empty address opens the first tab.
    if (!TABS.some((tab) => tab.id === id)) id = "overview";
    current = id;
    const index = TABS.findIndex((tab) => tab.id === id);
    tabs.forEach((tab) => {
      const selected = tab.dataset.tab === id;
      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      if (selected && focus) tab.focus();
    });
    app.querySelectorAll(".tab-panel").forEach((panel) => { panel.hidden = panel.id !== `panel-${id}`; });
    presentCount.textContent = `${index + 1} of ${TABS.length}`;
    if (location.hash !== `#${id}`) window.history.replaceState(null, "", `#${id}`);
    if (id === "plan") layoutMarkers(app);
  }

  function step(delta) {
    const index = TABS.findIndex((tab) => tab.id === current);
    // While presenting, focus stays where it is, so no focus ring flashes in front of the room.
    show(TABS[(index + delta + TABS.length) % TABS.length].id, { focus: !presenting() });
    window.scrollTo(0, 0);
  }

  function toggle(control, collapse, open) {
    control.setAttribute("aria-expanded", String(open));
    collapse.dataset.open = String(open);
  }

  function toggleTask(row) {
    const collapse = document.getElementById(row.getAttribute("aria-controls")).querySelector(".collapse");
    toggle(row, collapse, row.getAttribute("aria-expanded") !== "true");
  }

  function startPresenting() {
    document.body.classList.add("presenting");
    if (document.documentElement.requestFullscreen) {
      // The browser may refuse full screen (inside a frame, or by setting); presenting still works in the window.
      document.documentElement.requestFullscreen().catch(() => {});
    }
    window.scrollTo(0, 0);
    layoutMarkers(app);
  }

  function exitPresenting() {
    document.body.classList.remove("presenting");
    if (document.fullscreenElement) document.exitFullscreen();
    layoutMarkers(app);
  }

  app.addEventListener("click", (event) => {
    const target = event.target.closest("[data-tab], [data-goto], [data-action], [data-task], [data-filter], .update-head");
    if (!target || event.target.closest("a.issue-link")) return;
    if (target.dataset.tab) show(target.dataset.tab);
    else if (target.dataset.goto) { event.preventDefault(); show(target.dataset.goto); window.scrollTo(0, 0); }
    else if (target.dataset.task) toggleTask(target);
    else if (target.dataset.filter) {
      decisionFilter = target.dataset.filter;
      document.getElementById("panel-decisions").innerHTML = decisions();
    } else if (target.classList.contains("update-head")) {
      toggle(target, document.getElementById(target.getAttribute("aria-controls")), target.getAttribute("aria-expanded") !== "true");
    } else {
      const action = target.dataset.action;
      if (action === "print") window.print();
      if (action === "present") startPresenting();
      if (action === "exit") exitPresenting();
      if (action === "next") step(1);
      if (action === "previous") step(-1);
      if (action === "expand-all") {
        const open = target.getAttribute("aria-pressed") !== "true";
        target.setAttribute("aria-pressed", String(open));
        target.textContent = open ? "Hide all steps" : "Show all steps";
        app.querySelectorAll(".g-task[data-task]").forEach((row) => {
          toggle(row, document.getElementById(row.getAttribute("aria-controls")).querySelector(".collapse"), open);
        });
      }
    }
  });

  // One handler for every key, so a single press never moves two tabs.
  document.addEventListener("keydown", (event) => {
    const row = event.target.closest && event.target.closest(".g-task[data-task]");
    if (row && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); toggleTask(row); return; }
    const inTabs = event.target.closest && event.target.closest('[role="tablist"]');
    if (presenting() || inTabs) {
      if (["ArrowRight", "PageDown"].includes(event.key)) { event.preventDefault(); step(1); return; }
      if (["ArrowLeft", "PageUp"].includes(event.key)) { event.preventDefault(); step(-1); return; }
    }
    if (presenting() && event.key === "Escape") exitPresenting();
  });
  document.addEventListener("fullscreenchange", () => {
    if (!document.fullscreenElement && presenting()) exitPresenting();
  });

  // Printing shows every tab with every step open, then puts the screen back as it was.
  let beforePrint = [];
  window.addEventListener("beforeprint", () => {
    beforePrint = [...app.querySelectorAll(".collapse")].map((c) => [c, c.dataset.open]);
    app.querySelectorAll(".collapse").forEach((c) => { c.dataset.open = "true"; });
    app.querySelectorAll(".tab-panel").forEach((panel) => { panel.hidden = false; });
    layoutMarkers(app);
  });
  window.addEventListener("afterprint", () => {
    beforePrint.forEach(([c, open]) => { c.dataset.open = open; });
    show(current);
  });

  let resizeTimer;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { if (current === "plan") layoutMarkers(app); }, 120);
  });
  window.addEventListener("hashchange", () => show(location.hash.slice(1)));

  show(location.hash.slice(1));
})();

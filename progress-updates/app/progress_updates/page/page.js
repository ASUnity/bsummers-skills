(() => {
  "use strict";

  const latest = JSON.parse(document.getElementById("progress-data").textContent);
  const app = document.getElementById("app");
  // Unity OS and Folio show the page in a frame that blocks printing, so there Export says to open it full screen first.
  const framed = window.parent !== window;

  // --- Text helpers --------------------------------------------------------------------------

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  // A date written in a sentence never breaks between its day and its month.
  const DATE_IN_WORDS = /\b(\d{1,2}) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)/g;
  // Optional fields arrive as null and print as nothing; a missing field is a bug, so it throws.
  const esc = (value) => {
    if (value === undefined) throw new Error("A value the page needs is missing from its data.");
    return String(value ?? "").replace(/[&<>"']/g, (ch) => ESCAPES[ch]).replace(DATE_IN_WORDS, "$1\u00a0$2");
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
  const dayOf = (stamp) => new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/London" }).format(new Date(stamp));
  const span = (start, end) => `<span class="num">${shortDate(start)} to ${shortDate(end)}</span>`;
  const NO_DATE = "No date agreed";
  const due = (item, key) => {
    if (!item[key]) return NO_DATE;
    return item.when
      ? `${esc(item.when)} <span class="num">(${shortDate(item[key])})</span>`
      : `<span class="num">${midDate(item[key])}</span>`;
  };
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;
  const howLong = (days) => days >= 14 && days % 7 === 0 ? plural(days / 7, "week", "weeks") : plural(days, "day", "days");
  const names = (people) => people.map((p) => p.name).join(", ");
  const caret = `<svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M6 3l5 5-5 5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const arrow = `<svg class="arrow" viewBox="0 0 16 16" aria-hidden="true"><path d="M3 8h9.5M8.5 4l4 4-4 4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

  const STATUS = { not_started: "Not started", in_progress: "In progress", completed: "Complete", blocked: "Blocked" };
  const ICON = {
    completed: `<circle cx="8" cy="8" r="8" fill="currentColor"/><path d="M4.6 8.3l2.2 2.2 4.6-4.8" fill="none" stroke="#fff" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/>`,
    in_progress: `<circle cx="8" cy="8" r="6.7" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M8 1.3a6.7 6.7 0 0 1 0 13.4z" fill="currentColor"/>`,
    not_started: `<circle cx="8" cy="8" r="6.7" fill="none" stroke="currentColor" stroke-width="1.6"/>`,
    blocked: `<circle cx="8" cy="8" r="8" fill="currentColor"/><path d="M4.6 8h6.8" stroke="#fff" stroke-width="2.2" stroke-linecap="round"/>`,
  };
  const icon = (status) => `<svg class="state-icon" data-status="${esc(status)}" viewBox="0 0 16 16" aria-hidden="true">${ICON[status]}</svg>`;
  const chip = (status) => `<span class="chip" data-status="${esc(status)}">${STATUS[status]}</span>`;
  // What the client hands over is done or not yet; "not started" is a word for our own work.
  const clientChip = (status) => `<span class="chip" data-status="${esc(status)}">${{ not_started: "Not yet", completed: "Done" }[status] ?? STATUS[status]}</span>`;
  const flag = (kind, text) => `<span class="chip" data-flag="${kind}">${esc(text)}</span>`;
  // What the client owes is asked for warmly: their late items wear the ask colour, ours stay red.
  const lateFlag = (clientOwned) => (clientOwned ? flag("ask", "Past its date") : flag("late", "Late"));
  const CHANGED = { completed: "Done", started: "Started", blocked: "Blocked", unblocked: "Unblocked", went_back: "Moved back", replanned: "Dates moved", added: "Added" };
  const HEALTH = { on_track: ["completed", "On track"], at_risk: ["in_progress", "At risk"], off_track: ["blocked", "Off track"] };
  const doneCount = (items) => items.filter((t) => t.status === "completed").length;
  // A set's state: complete when all are, blocked when any is, under way once any has started.
  const stateOf = (items) => {
    if (items.every((t) => t.status === "completed")) return "completed";
    if (items.some((t) => t.status === "blocked")) return "blocked";
    return items.some((t) => t.status !== "not_started") ? "in_progress" : "not_started";
  };
  const segments = (states) => `<span class="segbar" aria-hidden="true">${states.map((s) => `<span class="seg" data-status="${esc(s)}"></span>`).join("")}</span>`;
  // Where space is short a key date goes by the words before its colon; the timeline's table says the whole of it.
  const shortName = (text) => text.split(": ")[0];
  const people = (list) => list.map((p) => `${esc(p.name)}${p.role ? ` <span class="role">(${esc(p.role)})</span>` : ""}`).join(", ");

  // Finished items fold into one ticked line, everywhere, so what is left stands out.
  const finishedFold = (id, label, content) => `<button class="done-head" type="button" aria-expanded="false" aria-controls="${id}" data-fold>${icon("completed")}<span>${label}</span>${caret}</button>
    <div class="collapse" id="${id}" data-open="false"><div>${content}</div></div>`;
  const section = (id, title, note, content, tools = "") => `<section class="block" id="${id}"><div class="block-head"><div><h2>${title}</h2>${note ? `<p>${note}</p>` : ""}</div>${tools}</div>${content}</section>`;

  // --- One update on the page ----------------------------------------------------------------

  // Opening an earlier update draws the page again from that update's own data; this ends the last drawing's listeners.
  let drawn = new AbortController();

  function open(id, tab) {
    const at = latest.history?.findIndex((entry) => entry.id === id) ?? 0;
    draw(at > 0 ? { ...latest.past[id], history: latest.history.slice(at) } : latest, at > 0 ? id : null, tab);
  }

  // Paper's own rules only apply while printing, so to measure a page they are switched on for a moment.
  function asPaper(measure) {
    const rules = [...document.styleSheets].flatMap((sheet) => [...sheet.cssRules]).filter((rule) => rule instanceof CSSMediaRule);
    const media = rules.map((rule) => rule.media.mediaText);
    rules.forEach((rule, at) => { rule.media.mediaText = media[at].includes("print") ? "all" : "not all"; });
    try { measure(); } finally { rules.forEach((rule, at) => { rule.media.mediaText = media[at]; }); }
  }
  // The summary is made smaller until it and the header fit one A4 sheet, 1032 by 710 pixels inside its margins.
  function fitSummary() {
    const summary = document.getElementById("panel-summary");
    if (!summary) return;
    asPaper(() => {
      app.style.width = "1032px";
      let size = 1;
      do { size -= .02; summary.style.zoom = size; }
      while (size > .6 && summary.getBoundingClientRect().bottom - app.getBoundingClientRect().top > 710);
      app.style.width = "";
    });
  }

  function draw(data, pastId, openingTab) {
    drawn.abort();
    drawn = new AbortController();
    const listen = (target, type, handler) => target.addEventListener(type, handler, { signal: drawn.signal });
    const full = data.page === "full";
    const internal = data.audience === "internal";
    const client = data.project.client;
    const update = data.update;
    const isDraft = update.state === "draft";
    const changedFlag = (item) => (item.changed ? flag("changed", `${CHANGED[item.changed]} since ${shortDate(update.compared_to)}`) : "");

    const sources = (source) => {
      if (!internal || !source) return "";
      if (source.override) {
        return `<p class="source-note">Status set by the team on <span class="num">${shortDate(source.override.since)}</span>: ${esc(source.override.reason)}</p>`;
      }
      const links = source.issues.map((issue) =>
        `<a class="issue-link" href="${esc(issue.url)}" target="_blank" rel="noopener" title="${esc(issue.state)} in Linear">${esc(issue.id)}</a>`);
      return links.length ? `<div class="sources">Linear: ${links.join("")}</div>` : "";
    };

    // --- Summary: the headline and where things stand ------------------------------------------

    // How old the page is on the day it is read, so a page left between weekly meetings is never taken for today's.
    function lastUpdated() {
      const at = update.published_at ?? update.generated_at;
      if (pastId) return `<span>Published <strong>${midDate(dayOf(at))}</strong></span>`;
      const midnight = (time) => new Date(time).setHours(0, 0, 0, 0);
      const days = Math.round((midnight(Date.now()) - midnight(at)) / DAY);
      const ago = days === 0 ? "today" : days === 1 ? "yesterday" : `${days} days ago`;
      const age = days < 0 ? "" : `<span class="age">, ${ago}</span>`;
      const said = `Last updated <strong>${midDate(dayOf(at))}</strong>${age}`;
      // Updates are weekly, so past eight days a newer one is due.
      return days > 8 ? `<span class="chip" data-flag="check"><span>${said}</span></span>` : `<span>${said}</span>`;
    }

    function facts() {
      const { stages, next_milestone: next, decisions } = data.summary;
      const moving = [stages.under_way && `${stages.under_way} under way`, stages.blocked && `${stages.blocked} blocked`,
        stages.late && `${stages.late} late`].filter(Boolean).join(", ");
      const waiting = decisions.overdue ? `${decisions.overdue} past ${decisions.overdue === 1 ? "its" : "their"} date`
        : decisions.next_due ? `${decisions.due_then} due by <span class="num">${shortDate(decisions.next_due)}</span>` : "";
      const share = stages.done / stages.total * 100;
      const dial = `<svg viewBox="0 0 48 48" class="dial" aria-hidden="true"><circle cx="24" cy="24" r="20"/>
        <circle cx="24" cy="24" r="20" pathLength="100" stroke-dasharray="${share} 100" transform="rotate(-90 24 24)"/></svg>`;
      const cells = [
        ["stages", "Stages complete", `${stages.done} of ${stages.total}`, moving],
        ["week", "Project week", `${update.week} of ${update.weeks}`, `Handover <span class="num">${midDate(data.project.end)}</span>`],
        next && ["milestone", "Next milestone", esc(next.name), `${next.detail ? `${esc(next.detail)}, ` : ""}${due(next, "date")}`],
        decisions.recorded ? ["needed", "Decisions needed", decisions.open ? `${decisions.open} open` : "None open", waiting || (decisions.open ? "No date agreed" : "")]
          : ["needed", `Needed from ${esc(client)}`, data.asks.length ? plural(data.asks.length, "item", "items") : "Nothing", ""],
      ].filter(Boolean);
      return `<dl class="card facts">${cells.map(([kind, name, value, note]) => `<div class="metric-${kind}"><dt>${name}</dt><dd>${kind === "stages" ? dial : ""}<strong>${value}</strong>${note ? `<span>${note}</span>` : ""}</dd></div>`).join("")}</dl>`;
    }

    function phaseSaid(phase) {
      const count = `${phase.stages.filter((s) => s === "completed").length} of ${phase.stages.length} complete`;
      return { completed: STATUS.completed, not_started: STATUS.not_started }[phase.status] ?? `${STATUS[phase.status]}, ${count}`;
    }

    function phaseRows() {
      const rows = data.summary.phases.map((phase) => {
        const row = `<span class="phase-name">${icon(phase.status)}<span>${esc(phase.name)}</span></span>${segments(phase.stages)}
          <span class="phase-said">${phaseSaid(phase)}${phase.late ? ` ${flag("late", `${phase.late} late`)}` : ""}</span><span class="phase-dates">${span(phase.start, phase.end)}</span>`;
        return `<li><a class="phase-row" href="#phase-${esc(phase.id)}" data-tab="progress" data-goto="phase-${esc(phase.id)}">${row}${arrow}</a></li>`;
      }).join("");
      return `<section class="part"><h2>Phase progress</h2><div class="card list-card"><div class="phase-row list-head" aria-hidden="true"><span>Phase</span><span>Stages</span><span>Progress</span><span>Dates</span></div><ol>${rows}</ol></div></section>`;
    }

    const AHEAD = { milestone: "Milestone", key_date: "Key date", deliverable: "We hand over", stage: "Stage due to finish" };
    const ASK = { deciders: "Decision owners", review: "Review", decision: "Decision", work: "To provide", question: "Question" };
    const NO_DAY = { blocker: "Now", deciders: "First", question: "Open" };
    const dayRow = (item, meta, note = "") => `<li class="day-row"><span class="day num">${item.date ? shortDate(item.date) : NO_DAY[item.kind] ?? "No date"}</span>
      <div><span class="row-title">${esc(item.kind === "key_date" ? shortName(item.name) : item.name)}</span><span class="row-meta">${meta.filter(Boolean).join("")}</span>${note ? `<span class="row-note">${note}</span>` : ""}</div></li>`;
    const askRow = (item) => dayRow(item, [item.late ? lateFlag(true) : "", item.kind === "blocker" ? "" : `<span>${ASK[item.kind]}</span>`, item.who ? `<span>${esc(item.who)}</span>` : "",
      item.when ? `<span>${esc(item.when)}</span>` : "", full && item.since ? `<span>Open since <span class="num">${shortDate(item.since)}</span></span>` : ""], full ? esc(item.note) : "");

    // The next few dates and asks, side by side; the rest are counted, and one press away on the full page.
    function nextUp() {
      const s = data.summary;
      // On paper there is nothing to press, so the rest is only counted.
      const more = (count, tab, words) => (!count || !full ? "" : `<button class="list-more" type="button" data-tab="${tab}">${words}${arrow}</button><p class="list-more" data-paper>And ${count} more</p>`);
      // The brief has no room for a line that says so, so its headings give the count.
      const of = (items, left) => (!full && left ? ` <span class="num">${items.length} of ${items.length + left}</span>` : "");
      const panel = (title, rows, empty, foot) => `<section class="card list-card"><h3 class="list-head">${title}</h3>${rows ? `<ol>${rows}</ol>` : `<p class="empty">${empty}</p>`}${foot}</section>`;
      const late = s.late ? `<li class="day-row"><span class="day" data-late>Late</span><div><span class="row-title">${plural(s.late, "date of ours has", "dates of ours have")} passed</span><span class="row-meta">${full ? "<span>Shown on the timeline</span>" : ""}</span></div></li>` : "";
      const ahead = late + s.coming_up.map((item) => dayRow(item, [`<span>${AHEAD[item.kind]}</span>`,
        item.detail ? `<span>${esc(item.detail)}</span>` : "", item.when ? `<span>${esc(item.when)}</span>` : ""])).join("");
      return `${panel(`Coming up${of(s.coming_up, s.coming_up_more)}`, ahead, "No further dates are scheduled.", more(s.coming_up_more, "timeline", "See the whole timeline"))}
        ${panel(`What we need from ${esc(client)}${of(s.asks, s.asks_more)}`, s.asks.map(askRow).join(""), "Nothing is waiting on you right now.",
          more(s.asks_more, "decisions", `See all ${s.asks.length + s.asks_more}`))}`;
    }

    const opening = () => {
      const health = update.health ? `<p class="health"><span class="chip" data-status="${HEALTH[update.health.status][0]}">${HEALTH[update.health.status][1]}</span>${esc(update.health.reason)}</p>` : "";
      return `<section class="hero"><p class="hero-meta">${lastUpdated()}</p><h2 class="headline">${esc(update.headline)}</h2>${health}${facts()}</section>`;
    };
    const sinceWhen = () => (update.compared_to ? `Since ${longDate(update.compared_to)}` : "This week");
    function progressChange() {
      const { progress: now, previous_progress: before } = data.summary;
      const total = `${now.steps_done} of ${now.steps} steps complete`;
      if (!before) return total;
      const previous = `${before.steps_done} of ${before.steps}`;
      return now.steps_done === before.steps_done && now.steps === before.steps
        ? `${total}, unchanged since the last update.`
        : `${total}, compared with ${previous} at the last update.`;
    }

    // The brief: the whole update on one screen, for someone with a minute. It is a page of its own, with nothing to open.
    function briefPanel() {
      const strip = data.summary.phases.map((phase) => `<li><span class="phase-name">${icon(phase.status)}<span>${esc(phase.name)}</span></span>${segments(phase.stages)}<span class="phase-said">${phaseSaid(phase)}${phase.late ? ` ${flag("late", `${phase.late} late`)}` : ""}</span></li>`).join("");
      const changes = update.changes.map((c) => `<li class="brief-change">${esc(c.summary)}</li>`).join("");
      return `${opening()}<ol class="card phase-strip">${strip}</ol>
        <div class="brief-columns"><section class="card list-card"><h3 class="list-head">${sinceWhen()}</h3>${changes ? `<ol>${changes}</ol>` : `<p class="empty">${progressChange()}</p>`}</section>${nextUp()}</div>`;
    }

    function summaryPanel() {
      // The first update has nothing to compare with, so its changes show as this week's news.
      const finished = data.history[0].moved?.completed ?? [];
      const done = finished.length ? `<ul class="recent-work">${finished.slice(0, 3).map((item) =>
        `<li>${icon("completed")}<span><strong>Completed</strong> · ${esc(item.name)}</span></li>`).join("")}</ul>` : "";
      const changes = !update.compared_to && !update.changes.length ? "" : `<section class="part"><h2>${sinceWhen()}</h2>${update.changes.length
        ? `<div class="change-list">${update.changes.map((c) => `<article class="card change"><h3>${esc(c.summary)}</h3><p>${esc(c.why_it_matters)}</p></article>`).join("")}</div>`
        : `<div class="card change progress-change"><p>${progressChange()}</p>${done}<button class="list-more" type="button" data-tab="past" data-goto="updates">Compare updates${arrow}</button></div>`}</section>`;
      return `${opening()}${phaseRows()}<div class="lower summary-lists">${changes}<div class="part pair">${nextUp()}</div></div>`;
    }

    // --- Timeline (Gantt) --------------------------------------------------------------------

    const grid = data.grid;
    const gridStart = full ? toDay(grid.start) : 0;
    const gridSpan = full ? toDay(grid.end) + DAY - gridStart : 1;
    const pct = (iso, endOfDay = false) => (((toDay(iso) + (endOfDay ? DAY : 0)) - gridStart) / gridSpan) * 100;
    const place = (start, end) => `left:${pct(start)}%;width:${pct(end, true) - pct(start)}%`;
    const KEY_DATE = { planned: ["not_started", "Planned"], delivered: ["in_progress", "Delivered"], reviewed: ["completed", "Reviewed"] };

    function timelinePanel() {
      const tasks = data.groups.flatMap((group) => group.tasks);
      const openDecisions = data.cdrs.map((chain) => chain.current).filter((d) => d.status === "open");
      // A month label needs about ten days of grid after it, or it runs off the edge.
      const months = [];
      for (let t = gridStart; t < gridStart + gridSpan - 10 * DAY; t += DAY) {
        const iso = new Date(t).toISOString().slice(0, 10);
        if (iso.endsWith("-01") || t === gridStart) months.push(iso);
      }
      const monthLabels = months.map((iso) => `<span class="month" style="left:${pct(iso)}%">${format(iso, { month: "short" })}${iso.endsWith("-01-01") || iso === months[0] ? `<span class="month-year"> ${format(iso, { year: "numeric" })}</span>` : ""}</span>`).join("");
      const weekTicks = grid.weeks.map((iso) => `<span class="week-tick num" data-tick style="left:${pct(iso)}%">${format(iso, { day: "numeric" })}</span>`).join("");
      const todayAt = pct(update.as_of);

      // One mark per date, so a date with nine decisions takes one short label, not nine lines; the label opens the full list.
      const lane = (title, kind, items, many, link) => {
        if (!items.length) return "";
        const dates = new Map();
        items.forEach((item) => dates.set(item.date, [...(dates.get(item.date) ?? []), item]));
        const marks = [...dates].sort(([a], [b]) => toDay(a) - toDay(b)).map(([date, here]) => {
          const [first] = here;
          const late = here.some((item) => item.late);
          const state = here.every((item) => item.status === "completed") ? "completed" : "not_started";
          const when = here.length === 1 && first.when ? esc(first.when) : shortDate(date);
          const words = `<strong>${here.length === 1 ? esc(first.name) : `${here.length} ${many}`}</strong><small>${[here.length === 1 && first.detail ? esc(first.detail) : "",
            state === "completed" && kind !== "decision" ? "done" : when].filter(Boolean).join(", ")}${late ? (kind === "decision" || kind === "client" ? ", past its date" : ", late") : ""}</small>${here.length > 1 ? `<span class="visually-hidden">: ${here.map((item) => esc(item.name)).join("; ")}</span>` : ""}`;
          const label = link ? `<button class="marker-label" type="button" data-at="${pct(date)}" data-tab="${link}" data-goto="${link === "progress" ? `handover-${kind}` : kind === "decision" ? `due-${date}` : "actions"}">${words}</button>`
            : `<span class="marker-label" data-at="${pct(date)}">${words}</span>`;
          return `<span class="marker" data-kind="${kind}" data-status="${state}" data-late="${late}" style="left:${pct(date)}%"></span>${label}`;
        }).join("");
        return `<div class="g-row g-markers" data-markers><div class="g-label"><span class="task-name">${title}</span></div><div class="g-time">${marks}</div></div>`;
      };
      const handed = (side) => data.deliverables.filter((d) => d.from === side && d.due)
        .map((d) => ({ name: d.name, detail: null, date: d.due, when: d.when, status: d.status, late: d.overdue }));
      const milestones = lane("Milestones", "milestone", data.milestones.map((m) => ({ ...m, late: m.overdue })), "milestones");
      const lanes = [
        lane("Decisions due", "decision", openDecisions.filter((d) => d.decide_by)
          .map((d) => ({ name: d.subject, detail: null, date: d.decide_by, when: null, status: "not_started", late: d.overdue })), "decisions", "decisions"),
        lane(`From ${esc(client)}`, "client", handed("client"), "items", "progress"),
        lane("From Unity", "unity", handed("unity"), "items", "progress"),
      ].join("");

      // The ids start with the kind, so a phase the plan calls "leave" is never mistaken for the leave rows.
      const group = (id, title, range, rows) => `<div class="g-row g-group"><div class="g-label"><button class="g-fold" type="button" aria-expanded="true" aria-controls="chart-${id}" data-fold data-chart-group>${caret}<span>${title}</span></button></div>
          <div class="g-time">${range ? `<span class="phase-bar" style="${place(range[0], range[1])}"></span>` : ""}</div></div>
        <div class="collapse g-rows" id="chart-${id}" data-open="true"><div>${rows}</div></div>`;
      const dates = lanes ? group("dates", "Decisions and deliverables", null, lanes) : "";
      const keyDates = data.key_dates.length ? group("key-dates", "Key dates · delivery to review", null, data.key_dates.map(keyDateRow).join("")) : "";
      const leave = data.leave.length ? group("leave", "Leave", null, data.leave.map(leaveRow).join("")) : "";
      const phases = data.groups.map((g) => group(`phase-${esc(g.id)}`, esc(g.name),
        [g.tasks.map((t) => t.start).sort()[0], g.tasks.map((t) => t.end).sort().at(-1)], g.tasks.map(taskRow).join(""))).join("");

      const used = new Set(tasks.map((t) => t.status));
      const legendItems = [
        ...["completed", "in_progress", "blocked", "not_started"].filter((s) => used.has(s)).map((s) => `<span><span class="swatch" data-status="${s}"></span>${STATUS[s]}</span>`),
        tasks.some((t) => t.late) && `<span><span class="swatch" data-late="true"></span>Late</span>`,
        tasks.some((t) => t.baseline) && `<span><span class="swatch" data-baseline="true"></span>Original dates</span>`,
        data.key_dates.some((k) => k.slip_days) && `<span><span class="legend-agreed"></span>Date agreed at the start</span>`,
        data.leave.length && `<span><span class="swatch" data-kind="leave"></span>Leave</span>`,
      ].filter(Boolean).join("");

      const chart = `<div class="chart-tools"><div class="legend" aria-label="Key">${legendItems}</div>
          <button class="button" type="button" data-action="chart-groups" aria-pressed="true">Show phases only</button></div>
        <div class="gantt-wrap"><div class="gantt" style="--weeks:${grid.weeks.length}">
          <div class="g-head" aria-hidden="true"><div class="g-row"><div class="g-label">Week of</div><div class="g-time">${monthLabels}${weekTicks}<span class="today-label" data-edge="${todayAt < 6 ? "start" : todayAt > 94 ? "end" : ""}" style="left:${todayAt}%">As of <span class="num">${shortDate(update.as_of)}</span></span></div></div></div>
          <div class="g-body">${keyDates}${dates}${leave}${milestones}${phases}</div>
          <span class="today" style="left:calc(var(--label) + (100% - var(--label)) * ${todayAt / 100})" aria-hidden="true"></span>
        </div></div>`;
      return `${section("timeline", "Timeline", `From ${midDate(data.project.start)} to handover on ${midDate(data.project.end)}.`, chart)}${keyDateTable()}${movedDates()}`;
    }

    // A key date's bar runs from delivery to the end of the client's review; a hollow mark shows the date first agreed.
    function keyDateRow(k) {
      const [state, word] = KEY_DATE[k.status];
      const agreed = k.slip_days ? `<span class="agreed-mark" style="left:${pct(k.planned_on)}%" title="Agreed for ${shortDate(k.planned_on)}"></span>` : "";
      const said = `${word}. Delivery ${shortDate(k.deliver_on)}, ${k.review_by ? `review by ${shortDate(k.review_by)}` : "no review date agreed"}${k.slip_days ? `, first agreed for ${shortDate(k.planned_on)}` : ""}.`;
      return `<div class="g-row g-task g-review"><div class="g-label"><span class="task-name">${icon(state)}${esc(shortName(k.deliverable))}</span>${k.slip_days ? `<span class="task-meta">${flag("check", `${howLong(Math.abs(k.slip_days))} ${k.slip_days > 0 ? "later" : "earlier"} than agreed`)}</span>` : ""}</div>
        <div class="g-time">${agreed}<span class="bar" data-status="${state}" data-late="${k.delivery_overdue}" style="${place(k.deliver_on, k.review_by ?? k.deliver_on)}"><span class="bar-text">${k.review_by ? span(k.deliver_on, k.review_by) : shortDate(k.deliver_on)}</span></span><span class="visually-hidden">${esc(said)}</span></div></div>`;
    }

    function keyDateTable() {
      if (!data.key_dates.length) return "";
      const rows = data.key_dates.map((k) => {
        const [state, word] = KEY_DATE[k.status];
        // A late delivery is ours, so it stays red; a slip agreed with the client is amber.
        const flags = [k.delivery_overdue ? lateFlag(false) : "", k.review_overdue ? lateFlag(true) : "",
          k.slip_days ? flag("check", `${k.slip_days > 0 ? "Later" : "Earlier"} than agreed by ${howLong(Math.abs(k.slip_days))}`) : ""].join("");
        return `<tr><td class="name">${esc(k.deliverable)}</td><td class="due" data-col="Delivery"><span class="num">${midDate(k.deliver_on)}</span>${k.slip_days ? `<span class="sub">Agreed for <span class="num">${midDate(k.planned_on)}</span></span>` : ""}</td><td data-col="Review by">${k.review_by ? `<span class="num">${midDate(k.review_by)}</span>` : "Not agreed"}${k.reviewers.length ? `<span class="sub">${esc(names(k.reviewers))}</span>` : ""}</td><td><span class="chips"><span class="chip" data-status="${state}">${word}</span>${flags}</span></td></tr>`;
      }).join("");
      return section("key-dates", "Key dates", `What ${esc(client)} will be shown, and when.`,
        `<div class="card table-card"><table class="key-date-table"><thead><tr><th scope="col">What you will see</th><th scope="col">Delivery</th><th scope="col">Review by</th><th scope="col">Status</th></tr></thead><tbody>${rows}</tbody></table></div>`);
    }

    // Leave sits on the chart so a clash with a review or a decision shows early.
    function leaveRow(l) {
      const who = l.side === "client" ? client : "Unity";
      const clash = l.clashes.map((c) => `<span class="task-meta">${flag("check", `Clash · ${c.text}`)}</span>`).join("");
      return `<div class="g-row g-task"><div class="g-label"><span class="task-name">${esc(l.name)} <span class="name-note">${esc(who)}</span></span>${clash}</div>
        <div class="g-time"><span class="bar" data-kind="leave" style="${place(l.start, l.end)}"><span class="bar-text">${span(l.start, l.end)}</span></span></div></div>`;
    }

    function taskRow(task) {
      const baseline = task.baseline ? `<span class="baseline" style="${place(task.baseline.start, task.baseline.end)}"></span>` : "";
      const said = `${STATUS[task.status]}${task.late ? ", late" : ""}. Planned ${shortDate(task.start)} to ${shortDate(task.end)}${task.baseline ? `, originally ${shortDate(task.baseline.start)} to ${shortDate(task.baseline.end)}` : ""}.`;
      return `<div class="g-row g-task"><div class="g-label"><span class="task-name">${icon(task.status)}${esc(task.name)}</span></div>
        <div class="g-time">${baseline}<span class="bar" data-status="${esc(task.status)}" data-late="${task.late}" style="${place(task.start, task.end)}"><span class="bar-text">${span(task.start, task.end)}</span></span><span class="visually-hidden">${esc(said)}</span></div></div>`;
    }

    // --- Progress: every stage as a card, every step ticked, then what each side hands over ----

    function progressPanel() {
      const tasks = data.groups.flatMap((group) => group.tasks);
      const used = new Set(tasks.flatMap((t) => [t.status, ...t.subtasks.map((s) => s.status)]));
      const legend = ["completed", "in_progress", "blocked", "not_started"].filter((s) => used.has(s)).map((s) => `<span>${icon(s)}${STATUS[s]}</span>`).join("");
      const folds = tasks.some((t) => t.subtasks.length);
      // The same columns for every phase, so cards line up down the page: as few rows as fit, then the widest cards.
      const rows = (cols) => data.groups.reduce((sum, group) => sum + Math.ceil(group.tasks.length / cols), 0);
      const columns = (most) => Array.from({ length: most }, (_, i) => i + 1).reduce((best, cols) => (rows(cols) < rows(best) ? cols : best));
      const grid = `--cols:${Math.max(3, columns(4))};--cols-wide:${Math.max(3, columns(5))}`;
      const phases = data.groups.map((group) => {
        const done = doneCount(group.tasks);
        const state = stateOf(group.tasks);
        return `<section class="phase" id="phase-${esc(group.id)}"><div class="phase-head"><div><h3>${esc(group.name)}</h3>${group.summary ? `<p>${esc(group.summary)}</p>` : ""}</div>
            <span class="phase-count" data-status="${state}">${icon(state)}${done === group.tasks.length ? "Complete" : `${done} of ${group.tasks.length} complete`}</span></div>
          <div class="stage-grid" style="${grid}">${group.tasks.map(stageCard).join("")}</div></section>`;
      }).join("");
      return `${section("plan", "Progress", "", phases, `<div class="block-tools"><div class="legend" aria-label="Key">${legend}</div>${folds
        ? `<button class="button" type="button" data-action="stages" aria-pressed="false">Show every step</button>` : ""}</div>`)}${deliverables()}`;
    }

    function stageCard(task) {
      const n = task.subtasks.length;
      const done = doneCount(task.subtasks);
      const meta = [
        n ? `<span class="progress" data-status="${esc(task.status)}" aria-hidden="true"><span style="width:${(done / n) * 100}%"></span></span><span class="num">${done} of ${n} done</span>` : "",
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
      // Every card starts folded, so a phase is taken in at a glance; "Show every step" opens them all.
      const steps = task.subtasks.map((s) => `<li data-status="${esc(s.status)}">${icon(s.status)}<span class="step-name">${esc(s.name)}<span class="visually-hidden">, ${STATUS[s.status]}</span>${s.changed ? ` ${changedFlag(s)}` : ""}</span>${sources(s.source)}</li>`).join("");
      return `<article class="stage" data-status="${esc(task.status)}">
          <button class="stage-head" type="button" aria-expanded="false" aria-controls="steps-${esc(task.id)}" data-fold data-stage>${title}${caret}<span class="stage-meta">${meta}</span></button>
          <div class="collapse" id="steps-${esc(task.id)}" data-open="false"><div><div class="stage-body">${summary}<ul class="steps">${steps}</ul></div></div></div></article>`;
    }

    function deliverables() {
      const head = `<thead><tr><th scope="col">Deliverable</th><th scope="col">Due</th><th scope="col">Status</th></tr></thead>`;
      const table = (items, side) => `<table class="deliverable-table">${head}<tbody>${items.map((d) => `<tr><td class="name">${esc(d.name)}${d.owner ? `<span class="sub">${esc(d.owner)}</span>` : ""}${d.task ? `<span class="sub">Part of ${esc(d.task)}</span>` : ""}${sources(d.source)}</td>
        <td class="due" data-col="Due">${due(d, "due")}</td><td><span class="chips">${side === "client" ? clientChip(d.status) : chip(d.status)}${d.overdue ? lateFlag(side === "client") : ""}${changedFlag(d)}</span></td></tr>`).join("")}</tbody></table>`;
      // A side with nothing to hand over is left out, so the two are never set against each other as a score.
      const sides = [["unity", "Unity"], ["client", client]].map(([side, name]) => {
        const items = data.deliverables.filter((d) => d.from === side);
        const [left, done] = [items.filter((d) => d.status !== "completed"), items.filter((d) => d.status === "completed")];
        return items.length ? `<section id="handover-${side}"><h3>From ${esc(name)}</h3><div class="card table-card">${left.length ? table(left, side) : ""}
          ${done.length ? `<div class="done-fold">${finishedFold(`done-${side}`, `${plural(done.length, "item", "items")} finished`, table(done, side))}</div>` : ""}</div></section>` : "";
      }).filter(Boolean);
      return sides.length ? section("deliverables", "Deliverables", "", `<div class="${sides.length === 2 ? "pair" : ""}">${sides.join("")}</div>`) : "";
    }

    // --- Decisions and actions: what the client owes, then their decision record ---------------

    const NOBODY = "Not agreed yet";
    // No build claim where the production register is missing or incomplete.
    const BUILT = { yes: ["completed", "Built"], partly: ["in_progress", "Partly built"], not_yet: ["not_started", "Not built yet"], untracked: ["not_started", "Build not tracked"] };
    const list = (rows, name) => (rows.length ? `<dl class="${name}">${rows.map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>` : "");

    // One decision: what is asked, who decides and what it holds up, then the options beside our recommendation.
    function decisionRecord(chain) {
      const d = chain.current;
      const open = d.status === "open";
      const before = chain.history[chain.history.length - 1];
      // An open question replaced word for word has only had its date moved, so say that and no more.
      const redated = before && !before.decision && before.question === d.question && before.decide_by && d.decide_by && before.decide_by !== d.decide_by;
      const changeBox = redated ? `<div class="change-note"><strong>Date moved</strong> from <span class="num">${midDate(before.decide_by)}</span> to <span class="num">${midDate(d.decide_by)}</span></div>`
        : before ? `<div class="change-note"><strong>${before.decision ? "Changes" : "Replaces"} ${esc(before.id)}</strong>, which ${before.decision ? `had decided: ${esc(before.decision)}` : `asked: ${esc(before.question)}`}</div>` : "";
      const reasons = [
        open && d.options ? ["Options", esc(d.options)] : null,
        open && d.recommendation ? ["Our recommendation", esc(d.recommendation)] : null,
        !open && d.rationale ? ["Why", esc(d.rationale)] : null,
        !open && d.evidence ? ["Where it was agreed", esc(d.evidence)] : null,
      ].filter(Boolean);
      const facts = [
        ["Who decides", d.deciders.length ? people(d.deciders) : "not agreed yet"],
        !open ? ["Decided by", `${d.decided_by.length ? people(d.decided_by) : "not recorded"}${d.decided ? `, <span class="num">${midDate(d.decided)}</span>` : ""}`] : null,
        d.milestone ? [open ? "Holds up" : "Milestone", esc(d.milestone)] : null,
        d.raised === "requested" ? ["Raised by", `${esc(client)}, along the way`] : null,
        internal && (d.tracker_issue || d.ddrs.length) ? ["Tracker and design records", esc([d.tracker_issue, ...d.ddrs].filter(Boolean).join(", "))] : null,
      ].filter(Boolean);
      const flags = [
        open && d.decide_by ? flag("ask", `${d.overdue ? "Due date" : "Decide by"} ${midDate(d.decide_by)}`) : "",
        d.overdue ? lateFlag(true) : "",
        chain.history.some((h) => h.decision) ? flag("check", "Changed after being decided") : "",
        d.outside_deciders.length ? flag("check", "Decided outside the agreed list") : "",
        // "Untracked" is a gap in our own records, so only the team's page says so.
        d.built ? `<span class="chip" data-status="${BUILT[d.built][0]}">${BUILT[d.built][1]}</span>` : "",
      ].join("");
      const history = chain.history.length ? `<details class="chain-history"><summary>History: ${[...chain.history, d].map((h) => esc(h.id)).join(", then ")}</summary><ol>${chain.history.map((h) =>
        `<li><span class="record-id">${esc(h.id)}</span> ${h.decision ? `Decided: ${esc(h.decision)}` : `Asked: ${esc(h.question)}${h.decide_by ? ` Decide by <span class="num">${midDate(h.decide_by)}</span>` : ""}`}${h.decided ? `, <span class="num">${midDate(h.decided)}</span>` : ""}${h.decided_by.length ? `, by ${esc(names(h.decided_by))}` : ""}${h.outside_deciders.length ? ` ${flag("check", "Outside the agreed list")}` : ""}
          ${h.rationale ? `<span class="sub">${esc(h.rationale)}</span>` : ""}${h.evidence ? `<span class="sub">${esc(h.evidence)}</span>` : ""}</li>`).join("")}</ol></details>` : "";
      return `<article class="record" data-status="${esc(d.status)}" data-deciders="${esc(d.deciders.map((p) => p.name).join("|") || NOBODY)}" data-milestone="${esc(d.milestone || "Not recorded")}">
        <div class="record-head"><span class="record-id">${esc(d.id)}</span><h4>${esc(d.subject)}</h4>${flags ? `<span class="chips">${flags}</span>` : ""}</div>
        <p class="record-question">${esc(d.question)}</p>${d.decision ? `<p class="decision-text">${esc(d.decision)}</p>` : ""}
        ${list(facts, "record-facts")}<div class="record-detail">${changeBox}${list(reasons, "record-reasons")}${history}</div></article>`;
    }

    function revisionNote({ revisions, reversals }) {
      if (!revisions) return `What ${esc(client)} has decided, and what is still open.`;
      const total = plural(revisions, "revision", "revisions");
      if (!reversals) return `${total} to open questions. No agreed decisions changed.`;
      if (revisions === reversals) return `${total} ${revisions === 1 ? "to an agreed decision" : "to agreed decisions"}.`;
      return `Of ${total}, ${revisions - reversals} came before a decision and ${reversals} came after.`;
    }

    function decisionsPanel() {
      const actions = data.asks.filter((item) => item.kind !== "decision");
      const actionList = section("actions", `Actions for ${esc(client)}`, "", actions.length
        ? `<ol class="card list-card">${actions.map(askRow).join("")}</ol>` : `<div class="card empty">Nothing else is needed from ${esc(client)} right now.</div>`);
      if (!data.cdrs.length) return actionList;

      const s = data.cdr_summary;
      const totals = [["Open", s.open], ["Due within 2 weeks", s.due_soon], ["Decided", s.decided], ["Changes after agreement", s.reversals]];
      const nobody = data.cdrs.filter((c) => c.current.status === "open" && !c.current.deciders.length).length;
      if (nobody) totals.push(["Decider not agreed yet", nobody]);
      if (s.outside) totals.push(["Outside the agreed list", s.outside]);
      const summary = `<dl class="card facts">${totals.map(([k, v]) => `<div><dt>${k}</dt><dd><strong>${v}</strong></dd></div>`).join("")}</dl>`;

      const open = data.cdrs.filter((c) => c.current.status === "open");
      const byDate = new Map();
      open.forEach((chain) => byDate.set(chain.current.decide_by, [...(byDate.get(chain.current.decide_by) ?? []), chain]));
      const group = (id, title, count, content) => `<section class="due-group" id="${id}"><h3>${title} <span class="count num">${count}</span></h3><div class="records">${content}</div></section>`;
      const openGroups = [...byDate].map(([date, chains]) => group(`due-${date ?? "undated"}`, date ? `Decide by ${longDate(date)}` : NO_DATE, chains.length, chains.map(decisionRecord).join(""))).join("");
      // Settled decisions fold like finished work; changes and decisions made outside the agreed list stay in view.
      const decided = data.cdrs.filter((c) => c.current.status === "decided");
      const shown = decided.filter((c) => c.history.length || c.current.outside_deciders.length);
      const settled = decided.filter((c) => !shown.includes(c));
      const decidedGroup = decided.length ? group("decided", "Decided", decided.length, `${shown.map(decisionRecord).join("")}${settled.length
        ? `<div class="done-fold">${finishedFold("settled-decisions", plural(settled.length, "settled decision", "settled decisions"), settled.map(decisionRecord).join(""))}</div>` : ""}`) : "";

      const deciders = [...new Set(data.cdrs.flatMap((c) => c.current.deciders.map((p) => p.name)))].sort();
      const milestones = [...new Set(data.cdrs.map((c) => c.current.milestone || "Not recorded"))];
      if (nobody) deciders.push(NOBODY);
      const select = (key, label, all, values) => (values.length > 1 ? `<label class="filter"><span>${label}</span><select data-filter="${key}"><option value="">${all}</option>${values.map((v) => `<option>${esc(v)}</option>`).join("")}</select></label>` : "");
      const tools = `<div class="filters">${select("decider", "Who decides", "Everyone", deciders)}${select("milestone", "Milestone", "Every milestone", milestones)}
        <button class="button reset-filters" type="button" data-reset hidden>Clear filters</button>
        <button class="button" type="button" data-action="decision-detail" aria-pressed="true">Hide details</button></div>`;
      const jump = actions.length ? `<button type="button" class="button jump-actions" data-tab="decisions" data-goto="actions">${plural(actions.length, "action", "actions")} for ${esc(client)}${arrow}</button>` : "";
      return section("decisions", "Decisions", revisionNote(s),
        `${summary}${tools}<p class="card empty filter-empty" role="status" hidden>No decisions match. Clear a filter to see more.</p><div id="decision-list">${openGroups}${decidedGroup}</div>`, jump) + actionList;
    }

    // --- Risks: our own blockers, then the risks -----------------------------------------------

    // The client's blockers are asks of them, so they are listed with their actions and not here.
    const ourBlockers = full ? data.blockers.filter((b) => b.side !== "client") : [];
    function risksPanel() {
      const table = (heads, rows) => `<div class="card table-card"><table class="risk-table"><thead><tr>${heads.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`;
      const blockers = ourBlockers.length ? section("blockers", "Blockers", "", table(["Blocker", "What it holds up", "Who is on it"], ourBlockers.map((b) =>
        `<tr><td class="name">${icon("blocked")}${esc(b.summary)}</td><td data-col="What it holds up">${[b.holds_up.length ? esc(b.holds_up.join(", ")) : "", esc(b.why_it_matters)].filter(Boolean).join(". ") || "Not known yet"}${b.since
          ? `<span class="sub">${b.waiting_days > 0 ? `For ${howLong(b.waiting_days)}, since` : "Since"} <span class="num">${shortDate(b.since)}</span></span>` : ""}</td><td data-col="Who is on it">${b.owner ? esc(b.owner) : "Not agreed yet"}<span class="sub">${b.side === "unity" ? "On our side" : "Outside both teams"}</span></td></tr>`))) : "";
      const risks = data.risks.length ? section("risks", "Risks", "", table(["Risk", "What it could mean", "What we're doing", "Owner"], data.risks.map((r) =>
        `<tr><td class="name">${esc(r.summary)}</td><td data-col="What it could mean">${esc(r.impact)}</td><td data-col="What we're doing">${esc(r.mitigation)}</td><td data-col="Owner">${esc(r.owner)}</td></tr>`))) : "";
      return blockers + risks;
    }

    // --- Past updates: every week's presentation, saved whole. An archive, so not one of the steps --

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
        const status = item.was_status !== item.status ? (item.was_status ? `${KEY_DATE[item.was_status][1]} to ${item.status}` : `Added, ${item.status}`) : "";
        return `<li>${esc(item.deliverable)} <span class="sub">${[moved, status].filter(Boolean).join("; ")}</span></li>`;
      }
      if (key === "changed" || key === "restated") return `<li>${esc(item.subject)} <span class="sub">${esc(item.id)} changes ${esc(item.supersedes)}${item.decision ? `: ${esc(item.decision)}` : ""}</span></li>`;
      if (key.startsWith("blockers")) return `<li>${esc(item.summary)}</li>`;
      // Stages and their steps share these lists, so each says which it is; only steps are counted beside the headline.
      const what = item.task ?? { task: "The whole stage", deliverable: "Deliverable", milestone: "Milestone" }[item.kind];
      return `<li>${esc(item.name)} <span class="sub">${esc(what)}</span></li>`;
    }

    // Two updates for one date are told apart by the time each was published.
    const entryName = (entry) => (entry.state === "draft" ? "This week's draft" : `${longDate(entry.as_of)}${latest.history.filter((e) => e.as_of === entry.as_of && e.published_at).length > 1
      ? `, ${moment(entry.published_at).split(", ").at(-1)}` : ""}`);

    function movedDates() {
      if (!data.drift.length) return "";
      return section("drift", "Dates that have moved", "Each stage's first agreed dates against today's, and why.",
        `<div class="card table-card"><table class="drift-table"><thead><tr><th scope="col">Stage</th><th scope="col">Originally</th><th scope="col">Now</th><th scope="col">Moved by</th><th scope="col">Why</th></tr></thead><tbody>${data.drift.map((row) => {
          const slip = row.slip_days === 0 ? "End date unchanged" : `${row.slip_days > 0 ? "Later by" : "Earlier by"} ${howLong(Math.abs(row.slip_days))}`;
          return `<tr><td class="name">${esc(row.name)}<span class="sub">${esc(row.group)}</span></td><td data-col="Originally">${span(row.baseline.start, row.baseline.end)}</td><td data-col="Now">${span(row.current.start, row.current.end)}</td><td class="num" data-col="Moved by">${slip}</td><td data-col="Why">${row.changes.map((ch) => `<p><span class="num">${shortDate(ch.on)}</span>: ${esc(ch.reason)}</p>`).join("")}</td></tr>`;
        }).join("")}</tbody></table></div>`);
    }

    // The whole project's updates, whichever week is open, so any week can be reached from any other.
    function pastPanel() {
      const { history } = latest;
      const share = (p) => Math.round((p.steps_done / p.steps) * 100);
      // Each point sits beside its report so two updates in the same week remain distinct.
      const entries = history.map((entry, index) => {
        const kinds = entry.moved ? MOVED.filter(([key]) => entry.moved[key].length) : [];
        const before = history[index + 1]?.progress;
        const more = before ? entry.progress.steps_done - before.steps_done : 0;
        const detail = [
          entry.changes.length ? `<div class="update-changes">${entry.changes.map((c) => `<p><strong>${esc(c.summary)}</strong> ${esc(c.why_it_matters)}</p>`).join("")}</div>` : "",
          !entry.moved ? `<p class="sub">The first update. Each one after it is compared with the one before.</p>`
            : kinds.length ? `<div class="moved">${kinds.map(([key, label]) => `<div><h4>${label} <span class="count num">${entry.moved[key].length}</span></h4><ul>${entry.moved[key].map((item) => movedItem(key, item)).join("")}</ul></div>`).join("")}</div>`
              : `<p class="sub">Nothing in the plan moved.</p>`,
        ].join("");
        const here = entry.id === (pastId ?? history[0].id);
        return `<article class="update"><div class="update-row"><h3 class="update-date">${entryName(entry)}${index === 0 ? ` <span class="chip" data-flag="plain">Latest</span>` : ""}</h3>
            <div class="update-headline"><p>${entry.headline ? esc(entry.headline) : "Headline not written yet"}</p>
              <button class="update-more" type="button" aria-expanded="false" aria-controls="moved-${index}" data-fold>${caret}<span>What moved that week</span></button></div>
            <div class="update-progress"><p class="num">${entry.progress.steps_done} of ${entry.progress.steps} steps <strong>${share(entry.progress)}%</strong></p>
              <span class="trend-track"><span style="width:${share(entry.progress)}%"></span></span>
              ${before ? `<span class="sub num">${more ? `${Math.abs(more)} ${more > 0 ? "more" : "fewer"} complete` : "Same number of steps complete"}</span>` : ""}</div>
            <button class="button" type="button" ${here ? `data-tab="summary"` : `data-open-update="${esc(entry.id)}"`}>Open<span class="visually-hidden">: the update for ${entryName(entry)}</span></button></div>
          <div class="collapse" id="moved-${index}" data-open="false"><div><div class="update-body">${detail}</div></div></div></article>`;
      }).join("");
      const updates = section("updates", "Past updates", history.length > 1 ? "Each update shows the steps completed against the plan at that date."
        : "This is the first update. Every future update will be saved here.", `<div class="card updates"><div class="update-row list-head" aria-hidden="true"><span>Update</span><span>Headline</span><span>Progress</span><span>Presentation</span></div>${entries}</div>`);

      return updates;
    }

    // --- Page --------------------------------------------------------------------------------

    const openCount = data.summary.decisions.open;
    // The steps of the presentation, in the order a steering committee takes them. It ends on what we need from
    // the client, so the meeting ends on it too. A step with nothing to say is left out.
    const pages = !full ? [] : [
      ["summary", "Summary", summaryPanel()],
      ["timeline", "Timeline", timelinePanel()],
      ["progress", "Progress", progressPanel()],
      ourBlockers.length || data.risks.length ? ["risks", ourBlockers.length ? "Blockers and risks" : "Risks", risksPanel()] : null,
      ["decisions", data.cdrs.length ? "Decisions and actions" : "Actions", decisionsPanel(), openCount],
    ].filter(Boolean);

    const badges = [
      internal ? `<span class="mast-badge" data-kind="internal">Internal: not for ${esc(client)}</span>` : "",
      isDraft || (latest.preview && !pastId) ? `<span class="mast-badge" data-kind="draft">${isDraft ? "Draft" : "Preview, not published"}</span>` : "",
    ].join("");
    const reportDate = full && !isDraft ? entryName(data.history[0]) : longDate(update.as_of);
    const dated = `<span class="mast-date">Update for <strong>${reportDate}</strong></span>`;
    // One link for the whole project: every week's presentation opens from here. It is an archive, so it sits apart from the steps.
    const toolIcon = (path) => `<svg viewBox="0 0 20 20" aria-hidden="true"><path d="${path}" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
    const archive = full ? `<button class="mast-button" type="button" data-archive>${toolIcon("M2 3v5h5 M2.5 8a7.6 7.6 0 1 1 .5 5 M10 6v4l3 2")}Past updates${latest.history.length > 1 ? ` <span class="num">(${latest.history.length - 1})</span>` : ""}</button>` : "";
    const exportMenu = framed ? `<p>This window can't save a PDF. Open the page full screen and choose Export as PDF there, or ask the team for the PDF.</p>`
      : `<button type="button" data-print="summary">Summary only<span>The summary for this update</span></button><button type="button" data-print="all">The whole update<span>All steps and decision records</span></button>`;
    const download = toolIcon("M10 2v10 M6 8l4 4 4-4 M3 12v5h14v-5");
    const exporter = full || framed ? `<button class="mast-button" type="button" popovertarget="export-menu">${download}Export as PDF</button><div class="export-menu" id="export-menu" popover>${exportMenu}</div>`
      : `<button class="mast-button" type="button" data-print="all">${download}Export as PDF</button>`;
    // A page of its own that opens over this one. A past week has none: this one shows the latest update.
    const onePage = data.one_page && !pastId ? `<button class="mast-button" type="button" data-one-page>${toolIcon("M5 2.5h10v15H5z M8 6.5h4 M8 10h4 M8 13.5h2")}One-page version</button>` : "";
    const stamp = latest.preview && !pastId ? `Preview, built ${moment(update.published_at)}` : update.published_at ? `Published ${moment(update.published_at)}` : `Draft, not yet shared. Sources read ${moment(update.generated_at)}`;
    const linearLink = internal && data.project.linear_project_url ? `<a class="text-link" href="${esc(data.project.linear_project_url)}" target="_blank" rel="noopener">Open the project in Linear</a>` : "";
    const count = (n) => (n ? ` <span class="tab-count num">${n} open</span>` : "");

    app.innerHTML = `
      <header class="masthead"><div class="masthead-inner">
        <div class="lockup"><span class="lockup-client">${esc(client)} × Unity Advisory</span><h1 class="lockup-name">${esc(data.project.name)}</h1></div>
        <div class="mast-meta">${badges}${dated}${archive}${onePage}${exporter}</div>
      </div></header>
      ${full ? `<nav class="tabbar" aria-label="Steps"><div class="tabbar-inner"><div class="tabs" role="tablist">${pages.map(([id, name, , n]) =>
        `<button class="tab" type="button" role="tab" id="tab-${id}" aria-controls="panel-${id}" data-tab="${id}">${name}${count(n)}</button>`).join("")}</div>
        <div class="pager"><button class="pager-button" type="button" data-step="-1">${arrow}<span>Back</span></button><span class="pager-info">${pastId ? `<span class="pager-past">Past · ${shortDate(update.as_of)}</span>` : ""}<span class="pager-place num" aria-live="polite"></span></span><button class="pager-button" type="button" data-step="1"><span>Next</span>${arrow}</button></div></div></nav>` : ""}
      ${pastId ? `<div class="past-bar"><p>Past update · <strong>${reportDate}</strong></p><button class="button" type="button" data-open-update="${esc(latest.history[0].id)}">Back to the latest</button></div>` : ""}
      <main>${full ? pages.map(([id, , content], index) => `<section class="tab-panel" id="panel-${id}" role="tabpanel" aria-labelledby="tab-${id}" hidden>${content}<div class="page-next">${pages[index - 1] ? `<button class="button" type="button" data-step="-1" data-back>${arrow}Back: ${pages[index - 1][1]}</button>` : ""}${pages[index + 1]
        ? `<button class="button" type="button" data-step="1">Next: ${pages[index + 1][1]}${arrow}</button>` : ""}</div></section>`).join("")
        + `<section class="tab-panel" id="panel-past" aria-label="Past updates" hidden>${pastPanel()}</section>` : `<section id="panel-brief">${briefPanel()}</section>`}</main>
      <footer class="footer"><span>${stamp}</span><span>${linearLink}</span></footer>`;
    // Every printed page says whose it is and which one it is.
    const foot = JSON.stringify(`${client} × Unity Advisory: ${data.project.name}. ${pastId ? "Past update" : "Update"} for ${reportDate}`);
    document.getElementById("page-foot").textContent = `@page { @bottom-left { content: ${foot}; } @bottom-right { content: "Page " counter(page) " of " counter(pages); } }`;
    document.title = `${client}: ${data.project.name} - ${isDraft ? "draft update" : full ? "update" : "brief"}, ${midDate(update.as_of)}`;

    // --- Behaviour ---------------------------------------------------------------------------

    function toggle(control, on) {
      control.setAttribute("aria-expanded", String(on));
      document.getElementById(control.getAttribute("aria-controls")).dataset.open = String(on);
    }

    // A bar too short for its dates shows them beside it, on whichever side has room.
    function fitBars() {
      app.querySelectorAll(".bar").forEach((bar) => {
        const text = bar.querySelector(".bar-text");
        delete bar.dataset.fit;
        if (!bar.clientWidth || (bar.dataset.kind !== "leave" && text.scrollWidth <= bar.clientWidth)) return;
        if (bar.dataset.kind === "leave" && text.scrollWidth > Math.max(bar.offsetLeft, bar.parentElement.clientWidth - bar.offsetLeft - bar.offsetWidth)) {
          bar.dataset.fit = "above";
          return;
        }
        const room = bar.parentElement.clientWidth - bar.offsetLeft - bar.offsetWidth;
        bar.dataset.fit = room > text.scrollWidth + 8 ? "outside" : "outside-left";
      });
    }

    // Marker labels sit beside their mark and drop to a new line when they would touch another label or mark.
    function layoutChart() {
      const wrap = app.querySelector(".gantt-wrap");
      if (!wrap || !wrap.clientWidth) return;
      const paper = document.querySelector(".printing-chart") !== null;
      const fit = paper ? 300 : wrap.clientWidth - wrap.querySelector(".g-label").offsetWidth - 20;
      fitBars();
      app.querySelectorAll("[data-markers] .g-time").forEach((lane) => {
        // Rows are packed for a lane no wider than paper, and labels hang off their marker's %, so print keeps them in place.
        const width = lane.clientWidth;
        const rows = [];
        const placed = [];
        lane.querySelectorAll(".marker-label").forEach((label) => {
          const x = (Number(label.dataset.at) / 100) * width;
          label.style.maxWidth = `${Math.min(300, Math.max(x, width - x) - 16, fit)}px`;
          const w = label.offsetWidth;
          const left = x + 12 + w > width ? x - 12 - w : x + 12;
          const from = Math.min(left, x - 9);
          const to = Math.max(left + w, x + 9);
          let row = rows.findIndex((spans) => spans.every(([a, b]) => to + 10 < a || from > b + 10));
          if (row === -1) { row = rows.length; rows.push([]); }
          rows[row].push([from, to]);
          rows[row].height = Math.max(rows[row].height ?? 0, label.offsetHeight);
          placed.push([label, row]);
          label.style.left = left < x ? "auto" : `calc(${label.dataset.at}% + 12px)`;
          label.style.right = left < x ? `calc(${100 - label.dataset.at}% + 12px)` : "auto";
        });
        // Each line is as tall as its tallest label, since a long name takes two or three.
        const tops = rows.map((_, row) => 10 + rows.slice(0, row).reduce((sum, above) => sum + above.height + 6, 0));
        placed.forEach(([label, row]) => { label.style.top = `${tops[row]}px`; label.previousElementSibling.style.top = `${tops[row] + 5}px`; });
        lane.style.minHeight = `${tops.at(-1) + rows.at(-1).height + 10}px`;
      });
      // Week dates need about 26px each, so on a long project only every second or third is written.
      let right = Infinity;
      [...app.querySelectorAll(".month")].reverse().forEach((label) => {
        label.hidden = false;
        label.hidden = label.offsetLeft + label.offsetWidth + 5 > right;
        if (!label.hidden) right = label.offsetLeft;
      });
      const week = app.querySelector(".g-head .g-time").clientWidth / grid.weeks.length;
      app.querySelectorAll("[data-tick]").forEach((tick, index) => { tick.hidden = index % Math.ceil(26 / week) !== 0; });
      // A chart that fits needs no sideways scrolling, which lets its week header follow the reader down the page.
      delete wrap.dataset.fits;
      wrap.dataset.fits = String(wrap.scrollWidth <= wrap.clientWidth);
    }

    const tabs = [...app.querySelectorAll("[role=tab]")];
    // The step on screen, or "past" for the archive, which is not one of them.
    let current = "summary";
    function show(name, { focus = false, goto = null } = {}) {
      current = name;
      const at = tabs.findIndex((tab) => tab.dataset.tab === name);
      app.querySelectorAll(".tab-panel").forEach((panel) => { panel.hidden = panel.id !== `panel-${name}`; });
      tabs.forEach((tab, index) => {
        tab.setAttribute("aria-selected", String(index === at));
        tab.tabIndex = index === Math.max(at, 0) ? 0 : -1;
        if (index === at && focus) tab.focus({ preventScroll: true });
        // On a phone the tabs scroll sideways, so the one just opened is brought into view.
        if (index === at) tab.parentElement.scrollLeft = tab.offsetLeft - tab.parentElement.offsetLeft - 16;
      });
      app.querySelector(".pager").hidden = at === -1;
      app.querySelector(".pager-place").textContent = `${at + 1} of ${tabs.length}`;
      app.querySelector('.pager [data-step="-1"]').disabled = at === 0;
      app.querySelector('.pager [data-step="1"]').disabled = at === tabs.length - 1;
      app.querySelector("[data-archive]").setAttribute("aria-pressed", String(at === -1));
      if (name === "timeline") {
        layoutChart();
        // A chart too wide for the window opens on the present, not on its first week.
        const wrap = app.querySelector(".gantt-wrap");
        wrap.scrollLeft = app.querySelector(".today").offsetLeft - app.querySelector(".g-head .g-label").offsetWidth - 80;
      }
      // A link from the timeline must never land on a decision hidden by an earlier filter.
      if (goto?.startsWith("due-")) resetFilters();
      if (goto?.startsWith("handover-")) {
        const fold = document.getElementById(goto)?.querySelector("[data-fold]");
        if (fold) toggle(fold, true);
      }
      if (goto?.startsWith("phase-")) {
        document.getElementById(goto)?.querySelectorAll("[data-stage]").forEach((head) => toggle(head, true));
        syncSwitch("stages", "[data-stage]");
      }
      const target = goto && document.getElementById(goto);
      if (target) {
        target.scrollIntoView({ block: "start" });
        // The keyboard goes where the reader was taken.
        target.tabIndex = -1;
        target.focus({ preventScroll: true });
      } else window.scrollTo({ top: 0, behavior: "instant" });
      try { window.history.replaceState(null, "", `#${name}`); } catch { /* A page held inside another has no address of its own; its tabs still work. */ }
    }
    function step(by, focus = false) {
      const to = tabs[tabs.findIndex((tab) => tab.dataset.tab === current) + by];
      if (to) show(to.dataset.tab, { focus });
    }

    // The left and right keys go back and on from anywhere on the page, as in any presentation.
    listen(document, "keydown", (event) => {
      const by = { ArrowRight: 1, ArrowLeft: -1 }[event.key];
      if (!by || !full || current === "past" || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.target.closest?.("select, input, [popover]")) return;
      event.preventDefault();
      step(by, event.target.matches?.("[role=tab]"));
    });

    listen(app, "change", (event) => {
      if (event.target.matches("[data-filter]")) filterDecisions(Object.fromEntries([...app.querySelectorAll("[data-filter]")].map((s) => [s.dataset.filter, s.value])));
    });

    // By who decides and by what it holds up, both at once. A group with no match is left out.
    function resetFilters() {
      app.querySelectorAll("[data-filter]").forEach((select) => { select.value = ""; });
      filterDecisions({});
    }

    function filterDecisions(want) {
      if (!data.cdrs?.length) return;
      app.querySelector("[data-reset]").hidden = !(want.decider || want.milestone);
      app.querySelectorAll("#decision-list .record").forEach((record) => {
        record.hidden = !((!want.decider || record.dataset.deciders.split("|").includes(want.decider))
          && (!want.milestone || record.dataset.milestone === want.milestone));
      });
      const matching = (root) => root.querySelectorAll(".record:not([hidden])").length;
      app.querySelectorAll(".due-group").forEach((group) => {
        group.hidden = !matching(group);
        group.querySelector("h3 .count").textContent = matching(group);
      });
      app.querySelector(".filter-empty").hidden = matching(app.querySelector("#decision-list")) > 0;
      // A filtered list never hides a match: the settled fold opens, and its label counts only what matches.
      const settledHead = app.querySelector("[aria-controls=settled-decisions]");
      if (!settledHead) return;
      const settled = matching(app.querySelector("#settled-decisions"));
      settledHead.querySelector("span").textContent = plural(settled, "settled decision", "settled decisions");
      settledHead.parentElement.hidden = settled === 0;
      if (settled && (want.decider || want.milestone)) toggle(settledHead, true);
    }

    // Each button here turns one thing off and back on, and says what pressing it will do next.
    const SWITCHES = {
      stages: ["Show stages only", "Show every step", (on) => app.querySelectorAll("[data-stage]").forEach((head) => toggle(head, on))],
      "chart-groups": ["Show phases only", "Show every stage", (on) => app.querySelectorAll("[data-chart-group]").forEach((head) => toggle(head, on))],
      "decision-detail": ["Hide details", "Show details", (on) => { app.querySelector("#decision-list").dataset.detail = String(on); }],
    };

    function syncSwitch(action, selector) {
      const button = app.querySelector(`[data-action="${action}"]`);
      if (!button) return;
      const all = !app.querySelector(`${selector}[aria-expanded="false"]`);
      button.setAttribute("aria-pressed", String(all));
      button.textContent = SWITCHES[action][all ? 0 : 1];
    }

    function openOnePage() {
      const sheet = document.createElement("dialog");
      sheet.className = "one-page";
      sheet.setAttribute("aria-label", "One-page version");
      const frame = document.createElement("iframe");
      frame.title = "One-page version";
      const faces = document.querySelector("style").textContent.match(/@font-face \{[^}]*\}/g).join("\n");
      frame.srcdoc = data.one_page.replace("<style>", () => `<style>${faces}`);
      sheet.append(frame);
      document.body.append(sheet);
      const onMessage = (event) => {
        if (event.source !== frame.contentWindow || !sheet.open) return;
        if (event.data === "close-one-page") sheet.close();
        if (event.data === "show-requests") {
          sheet.close();
          resetFilters();
          show("decisions", { focus: true });
        }
      };
      window.addEventListener("message", onMessage);
      sheet.addEventListener("close", () => { window.removeEventListener("message", onMessage); sheet.remove(); });
      sheet.showModal();
    }

    listen(app, "click", (event) => {
      if (event.target.closest("[data-reset]")) {
        resetFilters();
        app.querySelector("[data-filter]")?.focus({ preventScroll: true });
        return;
      }
      const row = event.target.closest(".update-row");
      if (row && !event.target.closest("button") && window.getSelection().isCollapsed) {
        row.querySelector(".button")?.click();
        return;
      }
      const tab = event.target.closest("[data-tab]");
      if (tab) {
        event.preventDefault();
        if (tab.classList.contains("list-more") && tab.dataset.tab === "decisions") resetFilters();
        show(tab.dataset.tab, { focus: !tab.dataset.goto, goto: tab.dataset.goto });
        return;
      }
      const stepper = event.target.closest("[data-step]");
      if (stepper) { step(Number(stepper.dataset.step)); return; }
      if (event.target.closest("[data-archive]")) { show(current === "past" ? "summary" : "past"); return; }
      if (event.target.closest("[data-one-page]")) { openOnePage(); return; }
      const past = event.target.closest("[data-open-update]");
      if (past) {
        open(past.dataset.openUpdate, "summary");
        app.querySelector("[role=tab][aria-selected=true]").focus({ preventScroll: true });
        return;
      }
      const printing = event.target.closest("[data-print]");
      if (printing) {
        app.querySelector("#export-menu")?.hidePopover();
        document.documentElement.dataset.printing = printing.dataset.print;
        window.print();
        return;
      }
      // A phase's whole band on the chart folds it, not only its name.
      const target = event.target.closest("[data-fold], [data-action]") ?? event.target.closest(".g-group, .stage")?.querySelector("[data-fold]");
      if (!target || event.target.closest("a.issue-link") || (!event.target.closest("button") && !window.getSelection().isCollapsed)) return;
      if (!target.dataset.action) {
        toggle(target, target.getAttribute("aria-expanded") !== "true");
        if (target.matches("[data-stage]")) syncSwitch("stages", "[data-stage]");
        if (target.matches("[data-chart-group]")) syncSwitch("chart-groups", "[data-chart-group]");
        return;
      }
      const [shown, hidden, apply] = SWITCHES[target.dataset.action];
      const on = target.getAttribute("aria-pressed") !== "true";
      target.setAttribute("aria-pressed", String(on));
      target.textContent = on ? shown : hidden;
      apply(on);
    });

    // The export menu opens under its button, wherever the header has put it.
    const menu = app.querySelector("#export-menu");
    if (menu) {
      listen(menu, "toggle", (event) => {
        if (event.newState !== "open") return;
        const button = app.querySelector("[popovertarget]").getBoundingClientRect();
        menu.style.top = `${button.bottom + 8}px`;
        menu.style.left = `${Math.max(16, button.right - menu.offsetWidth)}px`;
      });
    }

    // Paper shows everything, whatever is filtered or folded on screen. The chart can only be laid out while
    // it is on screen, so its tab is brought in first and put back after.
    let closedHistory = [];
    listen(window, "beforeprint", () => {
      closedHistory = [...app.querySelectorAll("details:not([open])")];
      closedHistory.forEach((detail) => { detail.open = true; });
      filterDecisions({});
      fitSummary();
      const timeline = app.querySelector("#panel-timeline");
      // Use the printable chart width for measuring dates, even when exporting from a phone.
      if (!timeline) return;
      timeline.hidden = false;
      timeline.classList.add("printing-chart");
      layoutChart();
    });
    listen(window, "afterprint", () => {
      closedHistory.forEach((detail) => { detail.open = false; });
      delete document.documentElement.dataset.printing;
      app.querySelector("#panel-summary")?.style.removeProperty("zoom");
      app.querySelector("[data-filter]")?.dispatchEvent(new Event("change", { bubbles: true }));
      app.querySelector("#panel-timeline")?.classList.remove("printing-chart");
      tabs.forEach((tab) => { document.getElementById(tab.getAttribute("aria-controls")).hidden = tab.dataset.tab !== current; });
      layoutChart();
    });
    if (full) {
      const nav = app.querySelector(".tabbar");
      const height = new ResizeObserver(() => document.documentElement.style.setProperty("--nav-height", `${nav.offsetHeight}px`));
      height.observe(nav);
      drawn.signal.addEventListener("abort", () => height.disconnect());
    }
    let resizeTimer;
    listen(window, "resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(layoutChart, 120); });
    // Labels are measured in the brand font, so they are placed again once it has loaded.
    document.fonts.ready.then(() => { if (current === "timeline") layoutChart(); });

    if (full) show(openingTab === "past" || tabs.some((tab) => tab.dataset.tab === openingTab) ? openingTab : "summary");
  }

  // A link can end in a step's name, such as #decisions, or in #past; anything else opens on the summary.
  draw(latest, null, location.hash.slice(1));
})();

(() => {
  "use strict";

  const data = JSON.parse(document.getElementById("progress-data").textContent);
  const { project, update, phases, asks, ask_count: count } = data;
  const esc = (value) => String(value).replace(/[&<>"]/g, (ch) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[ch]);
  const date = (day, long = false) => new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: long ? "long" : "short", year: long ? "numeric" : undefined, timeZone: "UTC",
  }).format(new Date(day));
  const status = { completed: "Complete", in_progress: "In progress", blocked: "Blocked", not_started: "Not started" };
  const completed = (stages) => stages.filter((s) => s.status === "completed").length;
  const all = phases.flatMap((phase) => phase.stages);
  const reportDate = date(update.as_of, true);

  const symbols = {
    completed: '<circle cx="8" cy="8" r="8"/><path d="M4 8l2.6 2.6L12 5" stroke="white" stroke-width="1.8" fill="none"/>',
    in_progress: '<circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.7" fill="none"/><path d="M8 1a7 7 0 0 1 0 14z"/>',
    blocked: '<circle cx="8" cy="8" r="8"/><path d="M4 8h8" stroke="white" stroke-width="2"/>',
    not_started: '<circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.7" fill="none"/>',
  };

  const icon = (state) => `<svg viewBox="0 0 16 16" aria-hidden="true">${symbols[state]}</svg>`;
  const caret = '<svg class="caret" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 6l4 4 4-4"/></svg>';

  // Each stage opens in place to its steps, so everything stays on the one page.
  function tile(stage, id) {
    const { name, steps } = stage;
    const progress = steps.length ? `${completed(steps)} of ${steps.length} done` : "No steps listed";
    const state = `<div class="state"><span>${icon(stage.status)}${status[stage.status]}</span><span>${progress}</span></div>`;
    if (!steps.length) return `<div class="tile" role="listitem" data-status="${esc(stage.status)}"><div class="stage-head"><h3>${esc(name)}</h3>${state}</div></div>`;
    return `<div class="tile" role="listitem" data-status="${esc(stage.status)}">
      <div class="stage-head"><h3><button type="button" data-open="${id}" aria-expanded="false" aria-controls="steps-${id}">${esc(name)}${caret}</button></h3>${state}</div>
      <ul class="steps" id="steps-${id}" hidden>${steps.map((step) => `<li data-status="${esc(step.status)}">${icon(step.status)}<span>${esc(step.name)}<span class="unseen">, ${status[step.status]}</span></span></li>`).join("")}</ul>
    </div>`;
  }

  // One set of columns for the whole plan, so boxes line up from phase to phase.
  const columns = Math.min(4, Math.max(...phases.map((phase) => phase.stages.length)));

  function phaseBox({ name, stages }, at) {
    return `<section class="phase">
      <div class="band"><h2>${stages.some((s) => s.steps.length) ? `<button type="button" data-open-phase="${at}" aria-expanded="false">${esc(name)}${caret}</button>` : esc(name)}</h2><span>${completed(stages)} of ${stages.length} complete</span></div>
      <div class="tiles" role="list"><div class="column">${stages.map((stage, n) => tile(stage, `${at}-${n}`)).join("")}</div></div>
    </section>`;
  }

  const labels = { blocker: "Needed now", deciders: "Decision owners", decision: "Decision",
    review: "Review", work: "To provide", question: "Question" };
  function ask(item) {
    const due = item.date ? date(item.date) : "";
    const timing = item.when ? `${esc(item.when)}${due ? ` (${due})` : ""}` : due;
    return `<li><div class="kind">${labels[item.kind]}${timing ? `<span>${timing}</span>` : ""}</div>
      <p>${esc(item.name)}</p>${item.who ? `<span class="owner">${esc(item.who)}</span>` : ""}</li>`;
  }

  // Only the presentation has the rest of the requests. The standalone file stays self-contained.
  const more = `<p class="more">Showing ${asks.length} of ${count} requests</p>`
    + (data.inside ? `<button type="button" class="more" data-requests>See all ${count} requests</button>` : "");

  // Opened from the presentation, this page sits in a frame of the presentation's own, which can print.
  const host = data.inside ? window.parent : window;
  const print = host.parent === host
    ? `<button type="button" data-print><svg aria-hidden="true" viewBox="0 0 20 20"><path d="M10 2v10 M6 8l4 4 4-4 M3 12v5h14v-5"/></svg>Export as PDF</button>`
    : '<span class="frame-note">Open full screen to export as PDF</span>';

  document.title = `${project.name} · ${reportDate}${data.preview ? " · Preview" : ""}`;
  const root = document.getElementById("app");
  root.classList.toggle("dense", phases.length > 3 || all.length > 16);
  root.innerHTML = `
    <header><div class="wrap">
      <h1>${esc(project.name)}</h1><span class="client">${esc(project.client)} × Unity Advisory</span>
      ${data.preview ? '<strong class="preview">Preview, not published</strong>' : ""}
      <time datetime="${esc(update.as_of)}">${reportDate}</time>${print}
      ${data.inside ? '<button type="button" data-close><svg aria-hidden="true" viewBox="0 0 20 20"><path d="M5 5l10 10 M15 5L5 15"/></svg>Close</button>' : ""}
    </div></header>
    <main class="wrap">
      <div class="intro">
        <div><p class="headline">${esc(update.headline)}</p>
        <p class="totals"><span>Week <strong>${update.week} of ${update.weeks}</strong></span>
          <span><strong>${completed(all)} of ${all.length}</strong> stages complete</span></p></div>
        ${all.some((s) => s.steps.length) ? '<button type="button" data-open-all aria-expanded="false">Show every step</button>' : ""}
      </div>
      <div class="board">
        <div class="plan" style="--cols:${columns}">${phases.map(phaseBox).join("")}</div>
        <aside><div class="band"><h2>What we need from ${esc(project.client)}</h2></div>
          ${count ? `<ol>${asks.map(ask).join("")}</ol>` : '<p class="empty">Nothing needed at this update.</p>'}
          ${count > asks.length ? more : ""}
        </aside>
      </div>
    </main>`;
  root.querySelector("[data-print]")?.addEventListener("click", () => window.print());

  const main = root.querySelector("main");
  const stageButtons = [...root.querySelectorAll("[data-open]")];
  const inPhase = (at) => stageButtons.filter((button) => button.dataset.open.startsWith(`${at}-`));
  const isOpen = (button) => button.getAttribute("aria-expanded") === "true";

  // On paper only, try different column counts for each phase with every step open.
  // The screen grid never changes when a stage opens or closes.
  const plan = root.querySelector(".plan");
  const shares = [1, 2, 3, 4, 5, 6, 7, 8].map((most) => phases.map((phase) => Math.max(1, Math.ceil(phase.stages.length / most))))
    .filter((share, at, all) => share.reduce((a, b) => a + b, 0) <= 8 && all.findIndex((other) => other.join() === share.join()) === at);
  const allOpen = () => root.classList.contains("all-open");
  // Real columns, since a browser's own multi-column layout can drop a box when it prints.
  const boxes = [...plan.children].map((phase) => [...phase.querySelectorAll(".tile")]);
  const weigh = (box) => 3 + box.querySelectorAll(".steps li").length;
  // In order, into at most `into` columns, with the tallest as short as it can be.
  function split(list, into) {
    for (let most = Math.max(...list.map(weigh)); ; most += 1) {
      const columns = [[]];
      let height = 0;
      list.forEach((box) => {
        if (height && height + weigh(box) > most) { columns.push([]); height = 0; }
        columns.at(-1).push(box);
        height += weigh(box);
      });
      if (columns.length <= into) return columns;
    }
  }
  function arrange(share) {
    const focused = document.activeElement;
    plan.style.gridTemplateColumns = share ? share.map((n) => `minmax(0, ${n}fr)`).join(" ") : "";
    [...plan.children].forEach((phase, at) => phase.querySelector(".tiles").replaceChildren(...split(boxes[at], share ? share[at] : 1).map((list) => {
      const column = document.createElement("div");
      column.className = "column";
      column.append(...list);
      return column;
    })));
    if (focused !== document.activeElement) focused.focus({ preventScroll: true });
  }

  // The arrangement and size that fit, as [size, share]: the fewest, widest columns whose type is nearly as large as
  // any arrangement's. Size is 0 when nothing fits at `smallest`.
  function best(fits, smallest) {
    const sized = (allOpen() ? shares : [null]).map((share) => {
      if (share) arrange(share);
      for (let size = 1; size >= smallest; size = Math.round((size - .02) * 100) / 100) if (fits(size)) return [size, share];
      return [0, share];
    });
    const largest = Math.max(...sized.map(([size]) => size));
    return sized.filter(([size]) => size >= largest * .9).at(-1);
  }

  function open(buttons, on) {
    buttons.forEach((button) => {
      button.setAttribute("aria-expanded", String(on));
      document.getElementById(button.getAttribute("aria-controls")).hidden = !on;
    });
    root.querySelectorAll("[data-open-phase]").forEach((button) => button.setAttribute("aria-expanded", String(inPhase(button.dataset.openPhase).every(isOpen))));
    const every = root.querySelector("[data-open-all]");
    every.setAttribute("aria-expanded", String(stageButtons.every(isOpen)));
    every.textContent = isOpen(every) ? "Hide steps" : "Show every step";
    root.classList.toggle("all-open", isOpen(every) && phases.length > 2 && phases.length < 7 && shares.length > 0);
  }

  main.addEventListener("click", (event) => {
    const button = event.target.closest("[data-open], [data-open-phase], [data-open-all]");
    if (!button) return;
    const group = button.dataset.open ? [button] : button.dataset.openPhase ? inPhase(button.dataset.openPhase) : stageButtons;
    const opening = !isOpen(button);
    open(group, opening);
    // At the foot of the window the new list can be entirely out of sight. Keep its heading in view.
    if (opening && button.dataset.open) {
      const steps = document.getElementById(button.getAttribute("aria-controls"));
      if (steps.firstElementChild.getBoundingClientRect().bottom > innerHeight) {
        const head = button.closest(".stage-head").getBoundingClientRect();
        const offset = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
        const reveal = Math.min(head.top - offset, steps.getBoundingClientRect().bottom - innerHeight + 12);
        if (reveal > 0) window.scrollBy(0, reveal);
      }
    }
  });

  // Paper's own rules only apply while printing, so to measure a page they are switched on for a moment.
  function asPaper(measure) {
    const rules = [...document.styleSheets].flatMap((sheet) => [...sheet.cssRules]).filter((rule) => rule instanceof CSSMediaRule);
    const media = rules.map((rule) => rule.media.mediaText);
    rules.forEach((rule, at) => { rule.media.mediaText = media[at].includes("print") ? "all" : "not all"; });
    try { measure(); } finally { rules.forEach((rule, at) => { rule.media.mediaText = media[at]; }); }
  }
  // A long plan or list is made smaller until it fits one A4 sheet, 1054 by 725 pixels inside its margins, with a little to spare.
  let screenY;
  window.addEventListener("beforeprint", () => {
    screenY = window.scrollY;
    asPaper(() => {
      const [size, share] = best((at) => { root.style.width = `${1054 / at}px`; return root.offsetHeight * at <= 716; }, .5);
      if (share) arrange(share);
      root.style.width = "";
      root.style.zoom = size || .5;
    });
  });
  window.addEventListener("afterprint", () => {
    root.style.zoom = "";
    if (allOpen()) arrange(null);
    window.scrollTo(0, screenY);
  });
  if (data.inside) {
    root.querySelector("[data-requests]")?.addEventListener("click", () => window.parent.postMessage("show-requests", "*"));
    const close = () => window.parent.postMessage("close-one-page", "*");
    root.querySelector("[data-close]").addEventListener("click", close);
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") close(); });
  }
})();

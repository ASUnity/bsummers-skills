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
    const state = `<div class="state"><span>${icon(stage.status)}<span class="word">${status[stage.status]}</span></span><span>${progress}</span></div>`;
    if (!steps.length) return `<li class="tile" data-status="${esc(stage.status)}"><h3>${esc(name)}</h3>${state}</li>`;
    return `<li class="tile" data-status="${esc(stage.status)}">
      <h3><button type="button" data-open="${id}" aria-expanded="false" aria-controls="steps-${id}">${esc(name)}${caret}</button></h3>${state}
      <ul class="steps" id="steps-${id}" hidden>${steps.map((step) => `<li data-status="${esc(step.status)}">${icon(step.status)}<span>${esc(step.name)}<span class="unseen">, ${status[step.status]}</span></span></li>`).join("")}</ul>
    </li>`;
  }

  function phaseBox({ name, stages }, at) {
    // Balance rows (e.g. six stages become two rows of three, not four and two).
    const cols = Math.ceil(stages.length / Math.ceil(stages.length / 4));
    return `<section class="phase">
      <div class="band"><h2>${stages.some((s) => s.steps.length) ? `<button type="button" data-open-phase="${at}" aria-expanded="false">${esc(name)}${caret}</button>` : esc(name)}</h2><span>${completed(stages)} of ${stages.length} complete</span></div>
      <ol class="tiles" style="--cols:${cols}">${stages.map((stage, n) => tile(stage, `${at}-${n}`)).join("")}</ol>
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
        <div class="plan">${phases.map(phaseBox).join("")}</div>
        <aside><div class="band"><h2>What we need from ${esc(project.client)}</h2></div>
          ${count ? `<ol>${asks.map(ask).join("")}</ol>` : '<p class="empty">Nothing needed at this update.</p>'}
          ${count > asks.length ? `<p class="more">Showing ${asks.length} of ${count} requests</p>` : ""}
        </aside>
      </div>
    </main>`;
  root.querySelector("[data-print]")?.addEventListener("click", () => window.print());

  const main = root.querySelector("main");
  const stageButtons = [...root.querySelectorAll("[data-open]")];
  const inPhase = (at) => stageButtons.filter((button) => button.dataset.open.startsWith(`${at}-`));
  const isOpen = (button) => button.getAttribute("aria-expanded") === "true";

  // Opening steps makes everything a little smaller so that the plan still fits the window. In a window too short
  // for that, such as a small frame, it stays at full size and scrolls.
  function fitWindow() {
    const scale = (size) => { main.style.zoom = size === 1 ? "" : size; main.style.maxWidth = size === 1 ? "" : `${1500 / size}px`; };
    scale(1);
    if (!stageButtons.some(isOpen) || window.innerWidth < 1080) return;
    const over = () => document.documentElement.scrollHeight > window.innerHeight;
    let size = 1;
    while (over() && size > .7) scale(size -= .02);
    if (over()) scale(1);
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
    root.classList.toggle("opened", stageButtons.some(isOpen));
    root.classList.toggle("all-open", isOpen(every));
    fitWindow();
  }

  main.addEventListener("click", (event) => {
    const button = event.target.closest("[data-open], [data-open-phase], [data-open-all]");
    if (!button) return;
    const group = button.dataset.open ? [button] : button.dataset.openPhase ? inPhase(button.dataset.openPhase) : stageButtons;
    open(group, !isOpen(button));
  });
  window.addEventListener("resize", fitWindow);

  // Paper's own rules only apply while printing, so to measure a page they are switched on for a moment.
  function asPaper(measure) {
    const rules = [...document.styleSheets].flatMap((sheet) => [...sheet.cssRules]).filter((rule) => rule instanceof CSSMediaRule);
    const media = rules.map((rule) => rule.media.mediaText);
    rules.forEach((rule, at) => { rule.media.mediaText = media[at].includes("print") ? "all" : "not all"; });
    try { measure(); } finally { rules.forEach((rule, at) => { rule.media.mediaText = media[at]; }); }
  }
  // A long plan or list is made smaller until it fits one A4 sheet, 1054 by 725 pixels inside its margins, with a little to spare.
  window.addEventListener("beforeprint", () => asPaper(() => {
    let size = 1;
    const fits = () => { root.style.width = `${1054 / size}px`; return root.offsetHeight * size <= 716; };
    main.style.zoom = main.style.maxWidth = "";
    while (!fits() && size > .5) size -= .02;
    root.style.width = "";
    root.style.zoom = size;
  }));
  window.addEventListener("afterprint", () => { root.style.zoom = ""; fitWindow(); });
  if (data.inside) {
    const close = () => window.parent.postMessage("close-one-page", "*");
    root.querySelector("[data-close]").addEventListener("click", close);
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") close(); });
  }
})();

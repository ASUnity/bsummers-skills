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

  function tile(stage) {
    const progress = stage.total ? `${stage.done} of ${stage.total} done` : "No steps listed";
    return `<li class="tile" data-status="${esc(stage.status)}">
      <h3>${esc(stage.name)}</h3>
      <div class="state"><span><svg viewBox="0 0 16 16" aria-hidden="true">${symbols[stage.status]}</svg>${status[stage.status]}</span><span>${progress}</span></div>
    </li>`;
  }

  function phaseBox({ name, stages }) {
    // Balance rows (e.g. six stages become two rows of three, not four and two).
    const cols = Math.ceil(stages.length / Math.ceil(stages.length / 4));
    return `<section class="phase">
      <div class="band"><h2>${esc(name)}</h2><span>${completed(stages)} of ${stages.length} complete</span></div>
      <ol class="tiles" style="--cols:${cols}">${stages.map(tile).join("")}</ol>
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
        <p class="headline">${esc(update.headline)}</p>
        <p class="totals"><span>Week <strong>${update.week} of ${update.weeks}</strong></span>
          <span><strong>${completed(all)} of ${all.length}</strong> stages complete</span></p>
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
    while (!fits() && size > .62) size -= .02;
    root.style.width = "";
    root.style.zoom = size;
  }));
  window.addEventListener("afterprint", () => { root.style.zoom = ""; });
  if (data.inside) {
    const close = () => window.parent.postMessage("close-one-page", "*");
    root.querySelector("[data-close]").addEventListener("click", close);
    document.addEventListener("keydown", (event) => { if (event.key === "Escape") close(); });
  }
})();

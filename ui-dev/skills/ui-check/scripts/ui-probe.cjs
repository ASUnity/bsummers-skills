#!/usr/bin/env node
// ui-probe: open one page state in a real browser, screenshot it, and list the leads a reviewer
// would otherwise find by hand. Every finding is a lead to confirm by eye, never a verdict.
//
//   node ui-probe.cjs <url> [--out <dir>] [--name <label>] [--size 1366x768,1920x1080]
//                     [--scale 1] [--cookie name=value]... [--wait <css selector>] [--max 150]
//                     [--shots-only] [--hover <css selector>]
//
// --shots-only takes the full-page screenshots and skips the checks (for "before" captures).
// --hover holds the pointer over the first element matching the selector while screenshotting,
// so the evidence shows a hover state.
// Screenshots are named <name>-<width>x<height>.png in --out (default ./ui-probe-out).
//
// Checks, per viewport size:
//   no-hover        a control whose look does not change at all on hover
//   underline-hover a control whose only hover change is an underline
//   no-pointer      a link or button that keeps the arrow cursor
//   no-focus        a control that shows no change when it takes keyboard focus
//   part-row        a repeated row with one link or button that covers under half of the row
//   div-click       an element with a React click handler that is not a control (no keyboard access)
//   fake-pointer    a non-control with a pointer cursor and no click handler
//   near-edge       stacked siblings whose left edges miss each other by 1 to 4 px
//   off-centre      side-by-side items in a row whose vertical centres miss by 2 to 6 px
//   empty-value     a label that ends in ":" or "·" with nothing after it
// plus layout.js (sideways scroll, clipped text, covered controls, targets under 24 px, focus).
//
// Playwright is resolved from the current folder, ./frontend, or this script's folder, so run it
// from the project. It never clicks, types or submits: hover, focus and Tab only.
"use strict";
const fs = require("fs");
const path = require("path");

function loadPlaywright() {
  const roots = [process.cwd(), path.join(process.cwd(), "frontend"), __dirname];
  for (const root of roots) {
    try {
      return require(require.resolve("playwright", { paths: [root] }));
    } catch {
      // Not installed under this root: try the next one.
    }
  }
  console.error("ui-probe: Playwright not found. Run from a project that has it (npm i -D playwright).");
  process.exit(2);
}

function parseArgs(argv) {
  const opts = { url: null, out: null, name: "page", sizes: ["1366x768", "1920x1080"], scale: 1, cookies: [], wait: null, max: 150, shotsOnly: false, hover: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    const next = () => {
      if (i + 1 >= argv.length) throw new Error(`${a} needs a value`);
      return argv[++i];
    };
    if (a === "--out") opts.out = next();
    else if (a === "--name") opts.name = next();
    else if (a === "--size") opts.sizes = next().split(",");
    else if (a === "--scale") opts.scale = Number(next());
    else if (a === "--cookie") opts.cookies.push(next());
    else if (a === "--wait") opts.wait = next();
    else if (a === "--max") opts.max = Number(next());
    else if (a === "--shots-only") opts.shotsOnly = true;
    else if (a === "--hover") opts.hover = next();
    else if (!opts.url) opts.url = a;
    else throw new Error(`Unexpected argument ${a}`);
  }
  if (!opts.url) throw new Error("Give the page URL as the first argument");
  opts.out = opts.out || path.join(process.cwd(), "ui-probe-out");
  return opts;
}

// Runs in the page: tag every visible control and return what it looks like at rest.
const TAG_CONTROLS = (max) => {
  const sel = 'a[href],button:not(:disabled),summary,select:not(:disabled),input:not([type=hidden]):not(:disabled),textarea:not(:disabled),[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=switch],[role=option]';
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) return false;
    return el.checkVisibility ? el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : true;
  };
  // Skip links and other screen-reader-only controls appear only on keyboard focus: not hover targets.
  const els = [...document.querySelectorAll(sel)].filter((el) => shown(el) && !el.closest('[aria-hidden="true"],[inert],.sr-only'));
  // Rows and cards made clickable with a React click handler are hover-tested like controls.
  const handler = (el) => {
    const key = Object.keys(el).find((k) => k.startsWith("__reactProps$"));
    return key && el[key] && typeof el[key].onClick === "function";
  };
  const clickable = [...document.querySelectorAll("body *")].filter((el) => !el.matches(sel) && !el.closest(sel) && shown(el) && handler(el));
  return [...clickable, ...els].slice(0, max).map((el, i) => {
    el.setAttribute("data-uiprobe", String(i));
    const text = (el.getAttribute("aria-label") || el.innerText || el.getAttribute("title") || el.getAttribute("placeholder") || "").trim().replace(/\s+/g, " ").slice(0, 50);
    return { id: i, tag: el.tagName.toLowerCase(), text, field: el.matches("input,textarea,select"), handlerOnly: !el.matches(sel) };
  });
};

// Runs in the page: a fingerprint of how an element and its first descendants are painted.
const LOOK = (id) => {
  const el = document.querySelector(`[data-uiprobe="${id}"]`);
  if (!el) return null;
  const props = ["color", "backgroundColor", "backgroundImage", "borderTopColor", "borderBottomColor", "borderLeftColor", "boxShadow", "outlineStyle", "outlineColor", "outlineWidth", "opacity", "transform", "filter", "fill", "stroke"];
  const nodes = [el, ...[...el.querySelectorAll("*")].slice(0, 12)];
  const look = nodes.map((n) => {
    const s = getComputedStyle(n);
    return props.map((p) => s[p]).join("|");
  });
  const deco = nodes.map((n) => getComputedStyle(n).textDecorationLine).join("|");
  return { look: look.join("#"), deco, cursor: getComputedStyle(el).cursor };
};

// Runs in the page: structural leads that need no interaction.
const STRUCTURE = () => {
  const control = 'a[href],button,summary,select,input:not([type=hidden]),textarea,[role=button],[role=link],[role=tab],[role=menuitem],[role=checkbox],[role=switch],[role=option],label';
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    return el.checkVisibility ? el.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : true;
  };
  const label = (el) => {
    const t = (el.getAttribute("aria-label") || el.innerText || "").trim().replace(/\s+/g, " ").slice(0, 50);
    const cls = typeof el.className === "string" && el.className.trim() ? "." + el.className.trim().split(/\s+/).slice(0, 2).join(".") : "";
    return el.tagName.toLowerCase() + cls + (t ? ` "${t}"` : "");
  };
  const reactProps = (el) => {
    const key = Object.keys(el).find((k) => k.startsWith("__reactProps$"));
    return key ? el[key] : null;
  };
  const out = { partRow: [], divClick: [], fakePointer: [], nearEdge: [], offCentre: [], emptyValue: [] };
  const all = [...document.querySelectorAll("body *")].filter(shown);

  // Repeated rows with exactly one control that covers less than half the row.
  const seen = new Set();
  for (const parent of new Set(all.map((el) => el.parentElement))) {
    if (!parent) continue;
    const kids = [...parent.children].filter(shown);
    const groups = {};
    for (const k of kids) {
      const sig = k.tagName + "|" + (typeof k.className === "string" ? k.className : "");
      (groups[sig] = groups[sig] || []).push(k);
    }
    for (const rows of Object.values(groups)) {
      if (rows.length < 2) continue;
      for (const row of rows) {
        // A row with its own click handler is clickable all over; its hover is tested separately.
        const rp = reactProps(row);
        // Table cells are not rows: the row they sit in is checked instead.
        if (row.matches(control) || row.matches("td,th") || seen.has(row) || (rp && typeof rp.onClick === "function")) continue;
        const r = row.getBoundingClientRect();
        if (r.height < 28) continue;
        const inner = [...row.querySelectorAll(control)].filter(shown);
        if (inner.length !== 1) continue;
        // Only rows that open something: the one control is a link, or is the row's own title.
        // A trailing action button ("Correct", "Remove") on a field row is not a row that opens.
        const ctext = (inner[0].innerText || "").trim();
        const opens = inner[0].matches("a[href]") || (ctext.length > 1 && (row.innerText || "").trim().startsWith(ctext));
        if (!opens) continue;
        const c = inner[0].getBoundingClientRect();
        if ((c.width * c.height) / (r.width * r.height) < 0.5) {
          seen.add(row);
          if (out.partRow.length < 15) out.partRow.push({ row: label(row), control: label(inner[0]), share: Math.round((100 * c.width * c.height) / (r.width * r.height)) + "%" });
        }
      }
    }
  }

  // Click handlers and pointer cursors on things that are not controls.
  for (const el of all) {
    if (el.matches(control) || el.closest(control)) continue;
    const p = reactProps(el);
    const s = getComputedStyle(el);
    if (p && typeof p.onClick === "function") {
      // A clickable row that holds a real control (the keyboard path) is the accepted pattern.
      const keyboardPath = [...el.querySelectorAll(control)].some(shown);
      if (!keyboardPath && el.tabIndex < 0 && out.divClick.length < 15) out.divClick.push({ el: label(el), cursor: s.cursor, role: el.getAttribute("role") });
    } else if (s.cursor === "pointer" && !(el.parentElement && getComputedStyle(el.parentElement).cursor === "pointer")) {
      const hasHandler = (() => {
        for (let a = el; a && a !== document.body; a = a.parentElement) {
          const q = reactProps(a);
          if (q && typeof q.onClick === "function") return true;
        }
        return false;
      })();
      if (!hasHandler && out.fakePointer.length < 15) out.fakePointer.push({ el: label(el) });
    }
  }

  // Near-miss alignment between siblings.
  for (const parent of new Set(all.map((el) => el.parentElement))) {
    if (!parent) continue;
    const kids = [...parent.children].filter(shown).filter((k) => getComputedStyle(k).position !== "absolute" && getComputedStyle(k).position !== "fixed");
    if (kids.length < 2) continue;
    const rects = kids.map((k) => k.getBoundingClientRect());
    const stacked = rects.every((r, i) => i === 0 || r.top >= rects[i - 1].bottom - 1);
    const sideBySide = rects.every((r, i) => i === 0 || r.left >= rects[i - 1].right - 1);
    if (stacked) {
      for (let i = 1; i < rects.length; i++) {
        const d = Math.abs(rects[i].left - rects[i - 1].left);
        if (d >= 1 && d <= 4 && out.nearEdge.length < 15) out.nearEdge.push({ a: label(kids[i - 1]), b: label(kids[i]), missBy: Math.round(d * 10) / 10 + "px" });
      }
    } else if (sideBySide && getComputedStyle(parent).display.includes("flex")) {
      const centres = rects.map((r) => r.top + r.height / 2);
      for (let i = 1; i < centres.length; i++) {
        const d = Math.abs(centres[i] - centres[i - 1]);
        if (d >= 2 && d <= 6 && out.offCentre.length < 15) out.offCentre.push({ a: label(kids[i - 1]), b: label(kids[i]), missBy: Math.round(d * 10) / 10 + "px" });
      }
    }
  }

  // Labels with nothing after them.
  for (const el of all) {
    if (el.children.length > 0 || el.matches("label,option,button")) continue;
    const t = (el.textContent || "").trim();
    if (t.length > 1 && t.length < 60 && /[:·]$/.test(t)) {
      const next = el.nextElementSibling;
      const nextText = next ? (next.innerText || next.value || "").trim() : "";
      if (!nextText && out.emptyValue.length < 15) out.emptyValue.push({ el: label(el) });
    }
  }
  return out;
};

async function probeSize(browser, opts, size, layoutSrc) {
  const [width, height] = size.split("x").map(Number);
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: opts.scale });
  if (opts.cookies.length) {
    const origin = new URL(opts.url);
    await context.addCookies(opts.cookies.map((c) => {
      const eq = c.indexOf("=");
      return { name: c.slice(0, eq), value: c.slice(eq + 1), domain: origin.hostname, path: "/" };
    }));
  }
  const page = await context.newPage();
  await page.goto(opts.url, { waitUntil: "networkidle" });
  if (opts.wait) await page.waitForSelector(opts.wait, { timeout: 15000 });
  await page.mouse.move(1, 1);
  if (opts.hover) {
    await page.locator(opts.hover).first().hover();
    await page.waitForTimeout(350);
  }
  const shot = path.join(opts.out, `${opts.name}-${width}x${height}.png`);
  await page.screenshot({ path: shot, fullPage: true });
  if (opts.shotsOnly) {
    await context.close();
    return { size, screenshot: shot, shotsOnly: true };
  }

  const layout = await page.evaluate(layoutSrc);
  const structure = await page.evaluate(STRUCTURE);
  // An autofocused field would otherwise be captured "at rest" already wearing its focus ring.
  await page.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
  const controls = await page.evaluate(TAG_CONTROLS, opts.max);

  const rest = {};
  for (const c of controls) rest[c.id] = await page.evaluate(LOOK, c.id);

  const result = { size, screenshot: shot, controls: controls.length, noHover: [], underlineHover: [], noPointer: [], noFocus: [], layout, ...structure };
  for (const c of controls) {
    if (c.field || !rest[c.id]) continue;
    const loc = page.locator(`[data-uiprobe="${c.id}"]`);
    try {
      await loc.scrollIntoViewIfNeeded({ timeout: 2000 });
      await page.mouse.move(1, 1);
      await page.waitForTimeout(60);
      const before = await page.evaluate(LOOK, c.id);
      await loc.hover({ timeout: 2000, force: true });
      await page.waitForTimeout(320);
      const after = await page.evaluate(LOOK, c.id);
      const name = `${c.tag} "${c.text}"`;
      if (before.look === after.look && before.deco === after.deco) result.noHover.push(name);
      else if (before.look === after.look) result.underlineHover.push(name);
      if ((c.handlerOnly || ["a", "button", "summary"].includes(c.tag)) && before.cursor !== "pointer") result.noPointer.push(`${name} (${before.cursor})`);
    } catch {
      // Hidden behind an overlay or detached while scrolling: hover can't be tested here.
    }
  }

  // Keyboard focus: Tab through the page and compare each stop with how it looked at rest.
  await page.mouse.move(1, 1);
  await page.evaluate(() => { window.scrollTo(0, 0); document.activeElement && document.activeElement.blur(); });
  const visited = new Set();
  for (let i = 0; i < Math.min(80, controls.length + 5); i++) {
    await page.keyboard.press("Tab");
    await page.waitForTimeout(120);
    const id = await page.evaluate(() => document.activeElement && document.activeElement.getAttribute("data-uiprobe"));
    if (id === null || visited.has(id)) continue;
    visited.add(id);
    const now = await page.evaluate(LOOK, id);
    const c = controls[Number(id)];
    if (now && rest[id] && now.look === rest[id].look) result.noFocus.push(`${c.tag} "${c.text}"`);
  }
  await context.close();
  return result;
}

function summarise(r) {
  if (r.shotsOnly) return `## ${r.size}  screenshot: ${r.screenshot}`;
  const lines = [`## ${r.size}  (${r.controls} controls)  screenshot: ${r.screenshot}`];
  const list = (title, items, fmt = (x) => (typeof x === "string" ? x : JSON.stringify(x))) => {
    if (items && items.length) lines.push(`- ${title} (${items.length}): ${items.slice(0, 8).map(fmt).join("; ")}${items.length > 8 ? "; …" : ""}`);
  };
  list("no hover change", r.noHover);
  list("hover is only an underline", r.underlineHover);
  list("arrow cursor on a link or button", r.noPointer);
  list("no visible keyboard focus", r.noFocus);
  list("only part of a repeated row is clickable", r.partRow, (x) => `${x.row} → ${x.control} covers ${x.share}`);
  list("click handler on a non-control", r.divClick, (x) => x.el);
  list("pointer cursor on a non-control", r.fakePointer, (x) => x.el);
  list("stacked siblings' left edges nearly line up", r.nearEdge, (x) => `${x.a} / ${x.b} by ${x.missBy}`);
  list("row items nearly centred", r.offCentre, (x) => `${x.a} / ${x.b} by ${x.missBy}`);
  list("label with no value", r.emptyValue, (x) => x.el);
  const L = r.layout || {};
  if (L.sideways && L.sideways !== "none") lines.push(`- sideways: ${L.sideways}`);
  list("clipped text", L.clipped, (x) => x.el);
  list("scrolls inside itself", L.scrollsInside, (x) => `${x.el} (${x.axis})`);
  list("covered by a layer", L.covered, (x) => `${x.under} under ${x.over}`);
  list("targets under 24px", L.smallTargets, (x) => x.el);
  if (lines.length === 1) lines.push("- no leads");
  return lines.join("\n");
}

(async () => {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (e) {
    console.error(`ui-probe: ${e.message}`);
    process.exit(2);
  }
  fs.mkdirSync(opts.out, { recursive: true });
  const layoutSrc = fs.readFileSync(path.join(__dirname, "layout.js"), "utf8");
  const { chromium } = loadPlaywright();
  const browser = await chromium.launch();
  const results = [];
  try {
    for (const size of opts.sizes) results.push(await probeSize(browser, opts, size, layoutSrc));
  } finally {
    await browser.close();
  }
  const report = path.join(opts.out, `${opts.name}-probe.json`);
  fs.writeFileSync(report, JSON.stringify({ url: opts.url, results }, null, 2));
  console.log(`# ui-probe ${opts.url}\n`);
  for (const r of results) console.log(summarise(r) + "\n");
  console.log(`Full report: ${report}`);
})().catch((e) => {
  console.error(`ui-probe failed: ${e.stack || e}`);
  process.exit(1);
});

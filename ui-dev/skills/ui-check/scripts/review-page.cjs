#!/usr/bin/env node
// review-page: build one HTML page that shows matched screenshots side by side, so a reviewer
// compares before and after (and any variants) at the same size without opening files one by one.
//
//   node review-page.cjs <folder> [--title "What changed"] [--notes notes.md]
//
// It groups PNGs named <screen>-<kind>-<width>x<height>.png, where <kind> is before, after,
// trial or variant-<x> (the names ui-probe.cjs writes with --name <screen>-<kind>). Each group
// becomes one row: before on the left, then trials and variants, then after. Files that don't
// match the pattern are listed at the end. Optional notes (plain text or markdown) go at the top.
// Writes <folder>/index.html and prints its path.
"use strict";
const fs = require("fs");
const path = require("path");

const args = process.argv.slice(2);
const folder = args[0];
if (!folder || !fs.existsSync(folder)) {
  console.error("review-page: give the folder of screenshots as the first argument");
  process.exit(2);
}
const flag = (name) => {
  const i = args.indexOf(name);
  return i > 0 && i + 1 < args.length ? args[i + 1] : null;
};
const title = flag("--title") || "Review";
const notesFile = flag("--notes");
if (notesFile && !fs.existsSync(notesFile)) {
  console.error(`review-page: notes file not found: ${notesFile}`);
  process.exit(2);
}
const notes = notesFile ? fs.readFileSync(notesFile, "utf8") : "";

const escape = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
const order = (kind) => (kind === "before" ? 0 : kind === "after" ? 9 : kind === "trial" ? 1 : 2);
const pattern = /^(.*)-(before|after|trial|variant-[a-z0-9]+)-(\d+x\d+)\.png$/i;

const groups = new Map();
const loose = [];
for (const file of fs.readdirSync(folder).sort()) {
  if (!file.toLowerCase().endsWith(".png")) continue;
  const m = file.match(pattern);
  if (!m) {
    loose.push(file);
    continue;
  }
  const key = `${m[1]} · ${m[3]}`;
  if (!groups.has(key)) groups.set(key, []);
  groups.get(key).push({ kind: m[2].toLowerCase(), file });
}

const figure = (f, label) =>
  `<figure><figcaption>${escape(label)}</figcaption><a href="${encodeURI(f)}" target="_blank"><img src="${encodeURI(f)}" loading="lazy" alt="${escape(label)}"></a></figure>`;

let body = "";
for (const [key, shots] of groups) {
  shots.sort((a, b) => order(a.kind) - order(b.kind) || a.kind.localeCompare(b.kind));
  body += `<section><h2>${escape(key)}</h2><div class="row" style="--n:${shots.length}">${shots.map((s) => figure(s.file, s.kind)).join("")}</div></section>`;
}
if (loose.length) {
  body += `<section><h2>Other screenshots</h2><div class="row" style="--n:2">${loose.map((f) => figure(f, f)).join("")}</div></section>`;
}

const html = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>${escape(title)}</title>
<style>
  body { font: 15px/1.5 system-ui, sans-serif; margin: 0; padding: 24px 32px 64px; background: #f4f5f4; color: #1a1a1a; }
  h1 { font-size: 22px; margin: 0 0 8px; }
  .notes { white-space: pre-wrap; background: #fff; border: 1px solid #dde2df; border-radius: 8px; padding: 12px 16px; margin: 0 0 24px; max-width: 1100px; }
  section { margin: 0 0 40px; }
  h2 { font-size: 16px; margin: 0 0 10px; color: #00402e; }
  .row { display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 16px; align-items: start; }
  figure { margin: 0; background: #fff; border: 1px solid #dde2df; border-radius: 8px; overflow: hidden; }
  figcaption { font-weight: 600; padding: 8px 12px; border-bottom: 1px solid #dde2df; text-transform: capitalize; }
  img { display: block; width: 100%; height: auto; }
  a:hover img { opacity: .92; }
</style></head>
<body><h1>${escape(title)}</h1>${notes ? `<div class="notes">${escape(notes)}</div>` : ""}${body || "<p>No screenshots found.</p>"}</body></html>`;

const out = path.join(folder, "index.html");
fs.writeFileSync(out, html);
console.log(out);

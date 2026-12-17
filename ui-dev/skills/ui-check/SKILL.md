---
name: ui-check
description: Look at screens the way a careful reviewer does, before the user does. It runs a browser probe on each page and state at the project's viewports (hover changes, keyboard focus, whole-row links, near-miss alignment, overflow, covered controls, labels with no value), takes screenshots, and reviews them against the house rules. Use it after building or changing UI, before handing UI work to anyone, to review a branch or someone else's screens, and when asked to check, double check or look over a screen. It reports findings, and fixes them when asked or when ui-build calls it.
---

# ui-check

A first look at a new screen used to find the same kinds of fault every time:
- rows that only opened from their title text;
- hover states that were missing, or only an underline;
- edges a few pixels apart;
- text touching its neighbour;
- white-on-white controls;
- a state nobody had opened.

This skill finds those faults first. The probe catches what can be measured, and you catch the rest by reading the screenshots against [the house rules](../ui-build/references/house-rules.md).

## 1. Scope

- **Screens and states:** the screens the change touches, in every state from house rule C1 (populated, longest and most, sparse, empty, loading, error, success). For a whole-journey review, use every screen on the main path.
- **Viewports:** from [projects.md](../ui-build/references/projects.md). Staff tools use 1366×768 and 1920×1080. Customer-facing pages add 390×844.
- **The baseline:** the before screenshots from ui-build step 3, or the last approved state. Without a before, you can't tell what changed.

## 2. Make sure you are looking at this build

Start or restart the app as the project's CLAUDE.md or README says, then confirm the page serves the change: the new text or style is there. A stale server or browser tab has caused "it's still broken" reports that weren't real, and real faults that weren't seen. Each state needs a URL, a Prototype menu path or numbered steps ([states.md](../ui-build/references/states.md)).

## 3. Probe each page and state

Run this from the project folder, so the script finds the project's Playwright:

```
node <this skill's base dir>/scripts/ui-probe.cjs <url> --out <capture folder> --name <screen>-<state>-after [--size 1366x768,1920x1080] [--cookie name=value]
```

Keep captures outside the repo, in one folder per review, for example `Downloads/ui-check/<project>-<date>/`. Add `--shots-only` for a quick capture, and `--hover "<css selector>"` to screenshot with the pointer held over an element, so the evidence shows a hover state.

It writes a full-page screenshot per size and lists **leads**:

| Lead | House rule |
|---|---|
| no hover change, or hover that is only an underline | A3 |
| a link or button with the arrow cursor | A2 |
| no visible keyboard focus | A4 |
| only part of a repeated row is clickable | A1 |
| a click handler on something that isn't a control, or a pointer cursor on a non-control | A1, A2 |
| stacked siblings whose left edges miss by 1 to 4px, or row items off-centre by 2 to 6px | B3, B4 |
| a label with no value | C3 |
| sideways scroll, clipped text, a scroll box inside the page, a layer covering a control, a target under 24px | B1, B8, B11, A7 |

A lead is a reason to look, not a verdict. Confirm each one on the screenshot or in the browser. A logo link with no hover change is usually fine; a list row that opens only from its name is not.

## 4. Read every screenshot

The probe can't judge these. Open each screenshot at full size and go section by section. Write down each fault you find:

- **Separation (B2):** do groups sit in containers? Do rows read as separate? Does any content look plopped onto a tile?
- **Contrast of controls (A6):** any white on white, a near-shade on a coloured bar, or a weak control over a photograph?
- **Hierarchy (B7):** is there exactly one primary action, and is it the most prominent control, placed after the facts it acts on?
- **Spacing (B5):** do any elements touch or nearly touch? Are any sibling gaps uneven? Are any section gaps no bigger than the gaps inside sections?
- **Sets (B6):** do cards and tiles in a set share size, padding and height? Is any component a different size somewhere else?
- **States (C1 to C9):** does each state look designed, with no blank areas, raw errors, labels without values, or warning colours on optional items?
- **Words (E1 to E6):** any instruction paragraphs, prototype talk, a heading phrased as a question, a wrong plural, or a status shown twice?
- **Scope (G1):** compare with the before shots side by side. List every visible difference, and mark each one asked or unasked. Anything new or removed that wasn't asked for is a finding.
- **Agreed behaviours (G5):** does each item on the ui-build list still hold?
- **Finish (G6):** does it look designed, or like a wireframe?

## 5. Use it like a user

Click through the changed flow in the browser:
- every toggle visibly changes what its label says;
- what opens also closes;
- Undo, Back, Cancel and retry work;
- focus lands somewhere sensible after each action;
- nothing flashes, jumps or scrolls on its own.

Resize without reloading. Zoom the main screen to 200%: nothing overlaps, clips or disappears (WCAG 1.4.4). Scroll fast through anything scroll-linked. For the error and slow states, use the Prototype menu or force the request to fail.

## 6. Measure, don't guess

For any suspected misalignment, gap or size difference, read `getBoundingClientRect()` and `getComputedStyle()` in the browser, and report the numbers: "the Recent box's left edge is at 412px and the heading's at 415px".

## 7. Read the code

Read the changed components against [Vercel's Web Interface Guidelines](references/web-interface-guidelines.md). It covers what the browser pass doesn't reach: labels and ARIA, form attributes, links that keep the address bar in step, hydration, `transition: all`, and hard-coded date formats. Where it clashes with the house rules (the bracketed notes), the house rules win.

## 8. Sweep

For each finding:
1. Name its class (for example, "the row opens only from its title").
2. Search every screen, sibling component, viewport and surface (web, PDF, email, preview) for other instances.
3. Report all of them together.

## 9. Report, or fix

Write findings most severe first, one line each:

`[rule] screen · state · viewport: what is wrong, with the measured value. Screenshot path. Fix: …`

Then list what was checked and found clean, and what couldn't be checked and why.

- **Called from ui-build, or asked to fix:** fix the findings, then go back to step 3 until a full pass finds nothing.
- **Reviewing someone else's branch:** report only. Don't change their code unless asked.

Build the review page, so whoever reads the report sees the evidence:

```
node <this skill's base dir>/scripts/review-page.cjs <capture folder> --title "<what changed>"
```

This pairs `<screen>-<state>-before-<size>.png` with the matching `-after-` file, and any `-variant-<x>-` files, side by side in `index.html`.

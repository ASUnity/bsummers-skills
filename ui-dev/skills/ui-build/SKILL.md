---
name: ui-build
description: The default way to build UI: any change to what a person sees or does on screen. That covers a new screen, a feature with a UI, a tweak to looks or behaviour, and a batch of UI feedback. It applies the house rules up front, makes every state reachable, checks the rendered result before the user sees it, and hands over with links and matched screenshots.
---

# ui-build

The house rules come from about 250 corrections made while reviewing Claude-built screens. Rows weren't clickable, hover was missing, spacing was cramped, only one state got checked, and things changed that nobody asked for. Most of those corrections were predictable. This skill applies the rules before building and makes Claude look at its own work before the user does.

It succeeds when the user's first look finds nothing a rule already covers.

Read [house-rules.md](references/house-rules.md) at the start of every task. Read [projects.md](references/projects.md), then the facts it lists from the project's own CLAUDE.md. Read [states.md](references/states.md) and [handover.md](references/handover.md) when you reach those steps.

## The loop

### 1. Read the ask

- Write the request as a numbered checklist, one line per item. Include every point of a batched message, every screenshot the user refers to, and every agreed action from a meeting or ticket they point to. You reconcile against this list at hand-over.
- Note what was not asked. Everything else stays as it is (rule G1).
- Read the project's design file and the decision records for the screens you will touch (the project's CLAUDE.md says where they are).
- For each component you will change, list its agreed behaviours (G5): what the records say, what it does now, and what the user has praised.
- Expand the unsaid. For each item, write down what the house rules imply. A list of records implies whole-row links, hover, sort, and empty and loading states (A1, A3, F2, C1). This is part of the job, not extra scope.

### 2. Decide, don't ask

- **Decide** anything that has a right answer: a bug, an inconsistency, anything a house rule, record, precedent or earlier version settles, standard UX practice, and anything local and reversible. Report it in one line.
- **Ask** only about:
  - what data, content or claims a screen shows;
  - choices owned by the brand or a stakeholder;
  - removing a feature;
  - pushes, deploys, messages, and anything else external or hard to undo.
- **Taste forks** (how strong a colour, how heavy an overlay, which of two layouts): don't ask, and don't nudge one value per round. Build two or three variants and show them side by side (step 4).
- Questions go at the end of the hand-over, numbered, each with your recommendation. Keep building everything that doesn't depend on them.

### 3. Take the baseline

Before editing, capture every screen and state you will change, at the project's viewports:

Run this from the project folder. The script sits beside this skill, at `../ui-check/scripts/` from this skill's base directory.

```
node <this skill's base dir>/../ui-check/scripts/ui-probe.cjs <url> --shots-only --out <capture folder> --name <screen>-<state>-before
```

Keep captures outside the repo, in one folder per change, for example `Downloads/ui-check/<project>-<date>/`. If the app isn't running, start it as the project's CLAUDE.md or README describes, and leave it running.

### 4. Build

- Reuse the project's components, tokens and patterns (G4). Fix the class, not the instance (G3): search for siblings, other breakpoints and other surfaces before you finish.
- Make every state reachable without editing code: realistic made-up data, mocked APIs with real latency, and a Prototype menu entry or URL flag for each state ([states.md](references/states.md)).
- For a taste fork, build the variants behind a Prototype menu switch or a query flag. Capture them side by side in one image, say which you would ship and why, then remove the losers once the user picks.
- Any transition, animation or easing value: build it with the `animate` skill in this plugin.
- A new screen, or an ask to make something look better: get it working and through ui-check, then run the `ui-polish` skill before hand-over. House rules section H sets the aim; correct but plain isn't finished.
- Your own ideas go on a separate experiment branch, labelled as yours, never into the requested change.
- Stay in your lane: front-end files unless the task says otherwise. List any other file you touched.

### 5. Look

This is the step that used to get skipped. Tests passing is not looking.

1. Confirm the running server serves this build: restart or rebuild if needed, and check that the changed text or style is actually on the page.
2. Run the ui-check skill on every changed screen, in every state from rule C1, at the project's viewports. It runs the browser probe and walks you through reading the screenshots against the house rules.
3. Fix what it finds, then look again. Repeat until a full pass finds nothing.
4. Re-check the agreed-behaviours list and the checklist from step 1. Every item is either done and visible on screen, or listed as not done with the reason.

If the screenshot tooling breaks, fix it. Never skip the look because a tool failed.

### 6. Test in proportion to the change

- A look-only change (spacing, colour, copy, layout) needs no test suite. The look step is the check.
- A behaviour change gets the unit tests and the one browser test it can affect.
- Run the full suites once, before a push or a merge to a shared branch.
- Don't hold back the preview URL while tests run.

### 7. Hand over

Follow [handover.md](references/handover.md): status, three buckets, plain-English changes from the diff, deep links, the review page, what wasn't checked, then questions.

### 8. Learn from every correction

When the user corrects something:
1. Fix it.
2. Fix its class everywhere (G3).
3. In the same turn, record the rule with the ui-learn skill, as a house rule or a project rule.

The reply says in one line which rule was added. The aim is never to need the same correction twice.

## Specialists, only when the task needs one

These never start by themselves. Read the one file the situation calls for, apply it within this loop and the house rules, and leave the others alone.

| Situation | Read |
|---|---|
| Content jumps as it loads (fonts, images, data, buttons changing width) | `../fix-layout-shift/SKILL.md` |
| An animation blocks clicks, restarts or jumps when interrupted | `../interrupt-ui/SKILL.md` |
| Several elements animate together (a staggered list, a view swap, an item leaving) | `../choreograph/SKILL.md` |
| Motion stutters or drops frames | `../animation-performance/SKILL.md` |
| Touch drag, swipe, drawers or pull-to-refresh | `../gestures/SKILL.md` |
| A customer-facing web page must feel native on a phone | `../mobile-native/SKILL.md` |
| React Native or Expo | `../animate-expo/SKILL.md` |
| Swift | `../write-swift/SKILL.md` |
| Adding, composing or restyling shadcn/ui components | `../shadcn/SKILL.md` |
| A page, interaction or bundle is measurably slow, or fetches run one after another | `../react-performance/SKILL.md` |
| A new dependency the project's component library doesn't cover | `../pick-ui-library/SKILL.md` |

## Never

- Never say "done", "checked", "works" or "matches" without screenshots of the running app from this build.
- Never push, merge to a shared branch or deploy a visible change before the user has looked at it, unless they said so for this change.
- Never ship something the user hasn't seen that changes how the product looks or behaves beyond the ask.

## Asking someone else to review

Sub-agents follow the same loop. Before asking anyone to review UI, run ui-check on the branch and attach its report and review page to the request.

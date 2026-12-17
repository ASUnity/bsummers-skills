---
name: ui-polish
description: Make a working screen look great, not just correct. Use it when a screen works but looks plain, unfinished or "AI-made", when the user asks to make something look better, more premium or "like Apple made it", and on every new screen once it works. It critiques the screen against the house look-and-feel rules with Impeccable's design critique, shows two or three directions side by side, applies the chosen one across every sibling screen, and proves the result is visibly better. It doesn't fix defects; ui-check does that.
---

# ui-polish

The house rules stop the faults that kept needing correction. This skill is for the other half: on recent builds, work that was correct still came back as "too plain", "so blank", or "make it look like Apple made it". Polish is a deliberate pass with its own steps, not a hope that the build comes out beautiful.

Work from [house rules section H](../ui-build/references/house-rules.md) (look and feel) and the project's design file. Every rule in sections A to G still holds: polish never removes a function, adds an unasked feature or breaks a fixed fault.

## 1. Start from a clean screen

Run ui-check first and fix what it finds. Polishing over defects hides them. Capture the before shots of every screen in scope, at the project's viewports.

## 2. Critique

Get two reads, then merge them:

- **Impeccable's critique.** Run the `impeccable` skill with `critique <screen or route>`. It's a design-director review with isolated assessments and scores, installed in `~/.claude/skills/impeccable`. Where its playbook would ask the user questions, write `Questions answered by the ui-polish request` and carry on. Treat its findings as leads.
- **Your own read against H1 to H9:**
  - Is there one focal point?
  - Is the type scale visible?
  - Is the brand colour doing the work?
  - Do the panels and depth read clearly?
  - Is it compact without being cramped?
  - Is it consistent?
  - Is anything there that doesn't help?
  - Do changes of state have motion?

Write down the three to six biggest gaps. For each, say what a top product team would do instead, in one line.

House rules and the brand win over Impeccable's advice and its bans. Don't let it write PRODUCT.md or DESIGN.md into a team repo, or switch on its hooks, without the user's go. Keep its `.impeccable/` folder out of commits.

## 3. Directions

A change bigger than a detail (layout, colour strategy, density, the treatment of a whole component type) gets two or three directions, built on one representative screen:

1. Put them behind a Prototype menu switch or a fake-mode query flag, so the user can flip between them in the running app.
2. Capture them side by side as `<screen>-variant-a-<size>.png` and so on, so the review page lines them up with the before.
3. Recommend one, and say why in a line.

The user picks. If they're away (overnight work), apply your recommendation and keep the others switchable until they have looked.

Small details (a radius, a gap, a weight) don't need directions. Apply them straight away.

## 4. Apply across the set

Roll the chosen direction out to every sibling screen and component in the same change (G3). Make each move with the right tool:

| Move | Use |
|---|---|
| Type scale, weights, line lengths | Impeccable `typeset` |
| Where colour goes, accents, tints | Impeccable `colorize` (house rule H2 limits it) |
| Spacing rhythm, grouping, alignment | Impeccable `layout` |
| Final details before hand-over | Impeccable `polish` |
| A small touch of character (an empty state, a completion moment) | Impeccable `delight`, sparingly (H7) |
| Any transition or animation | the `animate` skill in this plugin |

Change tokens and shared components rather than patching each screen. Remove the losing directions and their switches once the user has picked.

## 5. Prove it's better

- Run ui-check again on everything touched.
- Put each before beside its after at the same size and state (review-page.cjs). The after must be **clearly better at a glance**: more finished, easier to scan, no slower to use. Revert anything that only looks different.
- Count what each screen shows (sections, rows, controls) before and after. Explain any difference; polish doesn't remove function.

## 6. Hand over and learn

Hand over as ui-build describes, with the review page showing the before, the directions and the after. The user's pick, and anything they say about the look, goes into house rules section H with the ui-learn skill, so the next screen starts closer to their taste.

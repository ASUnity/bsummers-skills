---
name: ui-learn
description: Turn the user's UI corrections into written rules, so the same correction is never needed twice. Use it right after the user corrects how something looks, reads or behaves (ui-build calls it), when they say "always", "never", "I hate", "I like" or "from now on" about UI, and when asked to go back over a session's or a project's UI corrections. It writes to the house rules (every project) or to the project's own design rules (one project).
argument-hint: "[the correction, or 'session' to review this conversation, or 'prune']"
---

# ui-learn

Every correction the user makes is taste Claude didn't have. If it isn't written where the next session reads it, the next session makes the same mistake. This skill writes it down at the right level, in the right place, in a form the next Claude can't misread.

It writes rules. It never changes product code.

## 1. Collect

Find the corrections: the one just made, or every one in the conversation for `session`. Look for:

- **Explicit corrections:** "make the whole row clickable", "I hate that hover".
- **Repeats:** "still", "again", "I told you". The rule existed in the user's head and was missed twice. This is the strongest signal.
- **Reverts and rejections:** "undo that", picking variant B, deleting something you added.
- **The user's own edits** to a file you wrote: their value is the rule.
- **Confirmed non-obvious choices:** "yes, keep the icon outside the button". Record these only if a fresh Claude might do otherwise.

For each, keep the user's exact words, what Claude had done, and what they wanted.

Skip:
- one-off content ("the heading should say Pricing");
- misunderstandings of the task;
- functional bugs, which need a test instead (write the test).

## 2. Generalise to the right level

Pick the narrowest level that would have prevented the mistake on a *different* screen:

| Level | Example | Verdict |
|---|---|---|
| Instance | "The Recently viewed rows get a hover" | Too narrow: it protects one list |
| Class | "Any row that opens a record is one link over the whole row, with a hover background" | Write this |
| Universal | "Everything gets a hover" | Too broad: breaks static text |

Write the rule strictly, with the value where one is known (px, ms, token name), and "never" or "always" where the user was that firm.

Self-test: picture a Claude that has read only this rule, building a different screen. Would it produce what the user wanted? If not, add the missing value or exception.

## 3. Check what exists

Search [house-rules.md](../ui-build/references/house-rules.md) and the project's design rules:

- **A rule already covers it:** it failed. Make it stricter (add the number, the "never", or the case it missed) rather than adding a duplicate.
- **A rule contradicts it:** the newer correction wins. Rewrite the old rule and keep both dates in the provenance comment.
- **Nothing covers it:** add a new rule with the next id in the right section.

## 4. Choose where it goes

- **How things look and behave in general** (affordance, spacing, states, motion, words, scope): `house-rules.md` in this plugin. It applies to every project.
- **One product's taste or facts** (its brand colours, one tool's conventions, a device priority): the project's own CLAUDE.md or design file, never this plugin, which holds no client details. In a repo with a decision register, record a design decision there under that repo's rules. Don't commit to a team repo without the user's go.
- **Something code can find** (a banned class, underline-only hover, a missing aspect-ratio): add a check as well as the sentence. That could be a lead in `ui-check/scripts/ui-probe.cjs`, a lint rule or a test. A check runs every time; a sentence can be skipped.

## 5. Write it

Format, matching the existing entries:

```
- **B13. Short name.** The rule, with its value. <!-- 2026-12-16: "the user's words, quoted" -->
```

- **The user's explicit words, or a clear repeat:** write it straight away.
- **Inferred** (you are generalising beyond what the user said, or guessing their reason): write it with `(inferred)` after the name, and point it out in the reply so the user can veto it.

House-rule changes are edits to this repository (`~/.claude/skills`): commit them on a branch with a one-line message, and push or open a pull request only on the user's go.

## 6. Report

Give one line per rule in the reply: "Added B13 (house rules): rows that open a record are one link over the whole row." Mention any rule you made stricter or replaced.

## Prune

On `prune`, read house-rules.md and projects.md. Then propose:
- merges for duplicates;
- fixes for contradictions;
- stricter wording for vague rules;
- removal of rules no correction has needed for months.

Apply them when the user agrees.

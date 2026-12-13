## What it does

`implement` builds work that has already been decided. You point it at a [ticket](https://www.aihero.dev/ai-coding-dictionary/ticket), a [spec](https://www.aihero.dev/ai-coding-dictionary/spec), or the plan you just agreed in the conversation, and it writes the code, drives [tdd](https://aihero.dev/skills-tdd) at the seams, typechecks as it goes, commits to the current branch, and runs [code-review](https://aihero.dev/skills-code-review) on the result.

It never redesigns the plan, and it never fills a gap with a guess. It loads [grilling](https://aihero.dev/skills-grilling), explains the ticket back to you, and asks every point the ticket, the records and the code leave open, a whole round at a time and as many rounds as the answers open, before it writes any code. Whatever was settled upstream is the input, and the skill's whole job is to turn that into a commit. That is what separates it from typing "build this" at a fresh [agent](https://www.aihero.dev/ai-coding-dictionary/agent), which often redesigns the work while it builds it, or quietly decides whatever the ticket left open.

## When to reach for it

You can type `/implement` yourself, and the agent also reaches for it when you ask it to implement, build or fix a named tracker issue or a scope of tickets. Other skills call it too: [uat-tracker](https://aihero.dev/skills-uat-tracker) hands it each group's issue once the cause is known, so the build always runs through the same explain, grill, test-first and review steps.

Where the work currently lives decides whether this is the right skill:

| The work is… | Reach for |
| --- | --- |
| A ticket on the tracker | `/implement #42`, one ticket per [session](https://www.aihero.dev/ai-coding-dictionary/session), [clearing](https://www.aihero.dev/ai-coding-dictionary/clearing) context between tickets |
| A set of tickets under a label or milestone | `/implement <label or milestone>`, which takes the frontier: the open ticket whose blockers are all done |
| A spec, not yet split up, and the build spans sessions | [to-tickets](https://aihero.dev/skills-to-tickets) first, then `/implement` per ticket |
| A spec, and the build is small | `/implement` directly against the spec |
| Only in the conversation you just had, and it's still small | `/implement` right there, in the same window |
| Not written down anywhere yet | [grill-with-docs](https://aihero.dev/skills-grill-with-docs), or [grill-me](https://aihero.dev/skills-grill-me) if there's no codebase |
| One concrete behaviour you want test-first, with no spec | [tdd](https://aihero.dev/skills-tdd) directly |
| Already built, and you want it checked | [code-review](https://aihero.dev/skills-code-review) directly |

## Prerequisites

`implement` commits to the branch you are on. It does not create one, and it does not ask. Check you are on the branch you want the work on before you start.

If the tickets came from [to-tickets](https://aihero.dev/skills-to-tickets), [setup-matt-pocock-skills](https://aihero.dev/skills-setup-matt-pocock-skills) configured the tracker they live on. `code-review` reads the same configuration to find the originating spec at close-out.

## What one run does

A run has four parts, in order:

1. **Load the context.** It loads [grilling](https://aihero.dev/skills-grilling), [domain-modeling](https://aihero.dev/skills-domain-modeling) and [design-decision](https://aihero.dev/skills-design-decision), fetches the ticket (or the frontier of the scope you named) and its spec, if it has one, reads every ADR and DDR the ticket cites or touches, and finds the existing code to reuse.
2. **Explain, then grill.** It explains the ticket in plain terms, with each binding ADR and DDR in one line, then lists every choice the build needs that nothing settles yet and asks the whole list in one round. When the answers open more, it researches and asks again, a full round each time, aiming at facts that will hold for the whole session. When nothing is open, it says the ticket is detailed enough to build as written, and why. Each answer is recorded, usually as a DDR, before the edit that builds it.
3. **Set the rewind point.** It states it in the agent's last message before the build starts, on a line opening `**Rewind point.**` that [prepare-rewind](https://aihero.dev/skills-prepare-rewind) finds in the session log, so you can rewind to your message that follows it and carry on with a lighter context ([prepare-rewind](https://aihero.dev/skills-prepare-rewind) before the rewind, [carry-on-rewind](https://aihero.dev/skills-carry-on-rewind) after it), and splits the build into parts that each end in a commit. When the session already has a rewind point, set by you or by the skill that called it, it keeps that one if it clearly still holds and builds in one part; when it is unclear, it asks you whether to keep it or set a new one.
4. **Build.** It drives [tdd](https://aihero.dev/skills-tdd)'s holdout loop at the agreed seams: the `tester` agent writes tests the builder never sees, the builder works to their `seams.md`, and the `validator` agent runs them. It typechecks as it goes, runs the full suite once at the end and commits to the current branch. Then it runs [code-review](https://aihero.dev/skills-code-review), commits any fixes on top and validates again. Once you confirm the result meets the intent, the tester promotes the holdouts into the project's tests, and it commits those. You can opt out of holdouts for a ticket in the grilling round.

One run covers one ticket. The tickets [to-tickets](https://aihero.dev/skills-to-tickets) produces are tracer-bullet vertical slices sized to fit a single fresh [context window](https://www.aihero.dev/ai-coding-dictionary/context-window), so the intended rhythm is: clear context, implement one ticket, commit, clear again. Each run needs only its ticket and the spec, so you can discard the previous ticket's context.

## Pre-agreed seams

The skill's central idea is the **seam**, the public boundary you observe behaviour at without reaching inside. Tests live at seams. When the seam is agreed before any code exists, the tests last, and you can rewrite the implementation underneath without changing them.

The "pre-agreed" part matters. The agreement happens either upstream in the spec, or in the run's grilling round, where the seams to test are among the open choices it asks about. `tdd` then refuses to write a test at an unconfirmed seam. Naming the seams in the spec saves that question.

## Common questions

**It finished, but my ticket is still open and the acceptance criteria are still unchecked.**

Correct, and expected. `implement` has no completion step. It ends at the commit and never touches the work item. This is the same on GitHub Issues and on the local markdown tracker, so it is not a tracker integration problem. It also does not tick the `- [ ]` boxes on the originating issue. Close the ticket and reconcile the criteria yourself. This matters most on a dependency chain, because `to-tickets` defines the frontier as tickets whose blockers are all closed. If nothing gets closed, nothing ever becomes visibly unblocked.

**Can I point it at all my tickets at once, or run several in parallel?**

Not with `/implement`: one invocation, one ticket. For a whole spec in one run, use [implement-spec](https://aihero.dev/skills-implement-spec), which gives each ticket on the ready frontier to a [subagent](https://www.aihero.dev/ai-coding-dictionary/subagent) in its own worktree, then merges the results onto one integration branch. Running several `/implement` sessions side by side in one checkout is worse than unsupported. One field report describes a `git commit --amend` in one session landing on another session's commit, a stash vanishing from `refs/stash`, and commits landing on the wrong branch, all in a single afternoon across three issues. The sessions share one working directory, one index, and one HEAD. Users work around this with git worktrees, but `refs/stash` is shared across worktrees too, so worktrees alone do not fix the stash case.

**Can it open a pull request instead of committing?**

Not built in. It commits straight to the current branch. Several people find this too eager, because the code lands before they can verify it works. There is no configuration flag and no PR mode. People override it in the invocation ("commit to a branch and open a PR") or by editing their local copy of the skill. When the agent does write the PR, [pr](https://aihero.dev/skills-pr) shapes its body.

**Can I keep the review out of the run?**

Yes. Some people do not want it there, because an agent reviewing the code it just wrote is biased toward its own solution. Running [code-review](https://aihero.dev/skills-code-review) in a fresh session against a fixed point is a valid alternative. The same bias is why that skill runs its two axes in separate sub-agents.

**One ticket burned 150k tokens. Am I using it wrong?**

Probably not. The ticket is more likely too big. A run does codebase exploration, a red-green loop per seam, a full suite, and a review, so a non-trivial ticket exceeding 100k [tokens](https://www.aihero.dev/ai-coding-dictionary/token) is normal rather than a sign something broke. The fix is upstream. Right-size the tickets in [to-tickets](https://aihero.dev/skills-to-tickets) so each fits one fresh window. If a single ticket keeps going over, split it rather than raising the [effort](https://www.aihero.dev/ai-coding-dictionary/effort) level.

**`/implement #2` in a fresh session worked on something completely unrelated.**

The agent resolved `#2` against another numbered list in context, such as a todo file or checklist, rather than the configured tracker. `implement` now fetches a passed reference (and its spec, if any) from the issue tracker, states the ticket's title before starting, and asks when the reference is ambiguous. Check that title matches the ticket you meant; passing the issue URL or `owner/repo#2` removes the ambiguity entirely.

## It's working if

- The session opens by reading the ticket or spec and restating the ticket, each binding ADR and DDR, and every open choice.
- You can see an actual `tdd` Skill tool call in the trace, not just tests appearing in the diff.
- The `tester` agent writes holdouts before any code, and the `validator` agent's reports name missed behaviour without quoting a test.
- Typechecks run repeatedly during the run, and the full suite runs once near the end.
- The run reaches a commit on your current branch without you prompting it to carry on.
- The diff is one ticket's worth of change: a vertical slice through every layer, not several tickets swept together.

## Where it fits

`implement` is the build step of the main chain:

```txt
grill-with-docs → to-spec → to-tickets → implement → code-review → retro
```

Its neighbours are [to-tickets](https://aihero.dev/skills-to-tickets), which produces the tickets it consumes and declares the blocking edges that decide their order; [tdd](https://aihero.dev/skills-tdd), which it drives internally at each seam; and [code-review](https://aihero.dev/skills-code-review), which it runs after committing. It sits downstream of the planning skills and trusts them. It does not re-validate the shape of what it was handed, so a badly-structured map or a horizontally-layered ticket gets built as written.

That trust is why [wayfinder](https://aihero.dev/skills-wayfinder) merges onto the chain at [to-spec](https://aihero.dev/skills-to-spec) rather than looping its map straight into `implement`. Go straight to `implement` from a map only when the effort turned out small.

[ask-matt](https://aihero.dev/skills-ask-matt) is the router over the whole set when you are not sure which flow you are in.

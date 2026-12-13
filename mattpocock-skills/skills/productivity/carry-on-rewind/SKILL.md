---
name: carry-on-rewind
description: Re-orient after a context rewind and continue the work already agreed. Use it when the conversation has just been rewound and a rewind-status file waits at the top level of the repo.
---

# Carry on

The conversation you are reading has been **rewound** to save tokens. The user does this once a
chunk of work is done and committed, rewinding to a point where the two of you had just finished
agreeing what to build.

So the plan is **already above you in this conversation**: that is why the user rewound to here. Do
not go hunting for it in plan files, and do not re-plan it. Take it as settled.

What is missing is everything that happened *after* that agreement: the work you then did. Some or
all of it is already on disk and committed, and none of it is in your context.

## Find this stream's name first

Several streams of work can run in one repo at once, each with its own handover files. Learn which are
yours by running the prepare-rewind skill's script, which sits beside this skill's folder:

```bash
cd ../prepare-rewind/scripts && python -m rewind_point --agent <claude|codex|pi|opencode> --repo <repo root> --quote "<phrase>"
```

`--quote` is a distinctive phrase copied exactly from one of the user's messages still in your context,
never from a command. The script prints `Stream: <name>`, taken from the session's first message, which
the rewind did not remove. In this skill, `rewind-status.md` and `rewind-durable.md` mean
`rewind-status-<name>.md` and `rewind-durable-<name>.md`. Use the name exactly; never make one up.

If the script prints `REWIND POINT FAILED`, tell the user, quote its error, and ask which files are
yours. If an unnamed `rewind-status.md` or `rewind-durable.md` is at the top level instead, read it as
yours and tell the user it carries the old name.

## 0. Read rewind-durable.md whole, and keep it

If `rewind-durable.md` exists at the top level of the repo, read all of it first. It holds the durable
facts for this whole series of rewinds (how the user wants the work run, files to always load,
things never to run again), each in the user's own words. They bind every session. **Never delete
it**, and never reword it; `/prepare-rewind` only appends to it, or edits an entry when the user
explicitly changes their mind.

If it looks unrelated to the work above (another ticket, a finished series, nothing in it touching
this task), do not act on it. Stop and ask the user whether to delete it and rewind again, saying in
one line why it looks unrelated. Delete it only on their yes.

## 1. Read rewind-status.md next, then delete it

Before git, before anything else: read `rewind-status.md` at the top level of the repo. The
prepare-rewind skill wrote it in the messages that have just been discarded, and it holds the one
thing git cannot: **every decision taken in that stretch, with its reasoning and its rejected
alternatives**.

Read it whole. Then **delete the file**: it is scratch, it goes stale the moment you act on it,
and a second rewind writes a fresh one.

```bash
rm rewind-status-<name>.md
```

Treat what it says as settled. Its "DECISIONS LOCKED" list is exactly the set of arguments already
had: do not re-open one, do not re-derive one, and do not ask the user to confirm one. Its "FIRST
TASK ON RESUME" is what you do once you have oriented yourself below.

If the file is not there, carry on regardless: it only exists when `/prepare-rewind` ran.

## 2. Find out what you already built

Git is the only record of what happened in the gap, so start there and nowhere else.

```bash
git log --oneline -20
git status
git diff HEAD~1        # go further back to cover every commit since the plan above
```

Read the commit messages properly: they say what changed and why. If the working tree is dirty,
that uncommitted diff is where you stopped mid-task, and it is the most useful thing on screen.

## 3. Line it up against the plan above

Walk the agreed plan and mark each part:

- **Done and committed**: leave it alone. Do not re-do it, do not re-verify it out of habit.
- **Done but uncommitted**: finish it and commit it before starting anything new.
- **Not started**: this is the remaining work.
- **Half-applied**: a rename that landed in some files and not others, a test written but never
  run, a call site missed. The dangerous category: it still type-checks and now means the wrong
  thing. If the diffs suggest one, check it properly.

If the commits genuinely do not tell you what state something is in, send the harness's read-only
exploring subagent, with a fresh context window, to look rather than reading half the repo into this
context: keeping this context small is the entire point of the rewind.

## 4. Then carry on

Default to just continuing. Say in two or three lines where things stand and what you are doing
next, then do it.

Ask only what neither `rewind-durable.md`, `rewind-status.md` nor git can answer: something the two
of you settled in the messages that were discarded, that left no trace in the status file, the code
or the tracker issues. Ask it in prose, with your recommendation. Never ask the user to re-confirm a
decision the code or the status file already embodies, and never invent one you cannot find
evidence for.

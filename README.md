# Claude skills

Benedict's skills for [Claude Code](https://claude.com/claude-code). This repository is the global
skills folder itself: it is cloned to `~/.claude/skills/`, and Claude Code loads every skill in it on
every session, in every project.

## What is in it

| Folder | What it does |
|---|---|
| `anti-ai-slop-writing/` | the writing standard for anything a person reads as a finished piece |
| `maintain-mattpocock-fork/` | how to edit `mattpocock-skills/` and take Matt Pocock's updates into it |
| `video-digest/` | turn a recorded meeting or video into a timestamped evidence map of what was said and shown |
| `llm-as-judge/` | judge, label or score many items with one tightly scoped Claude sub-agent per item, run as a workflow |
| `marketing_materials/` | the design system for branded decks, one-pagers and documents |
| `ui-dev/` | a plugin, not a single skill: skills and a hook for designing and building interfaces. It has its own README. |
| `progress-updates/` | a plugin: any project's weekly steering committee update, built as a client presentation, a one-page version and an internal page, with or without Linear. It needs `uv`, and has its own README. |
| `mattpocock-skills/` | a plugin: Matt Pocock's engineering skills (grilling, implement, to-tickets, triage, tdd and the rest) with Benedict's changes, including the rewind skills `prepare-rewind` and `carry-on-rewind` |

A folder with a `SKILL.md` at its top is one skill. A folder with `.claude-plugin/plugin.json` is a
plugin, which Claude Code loads from here in the same way and lists as `<name>@skills-dir`.

## Install on a machine

Every command in this file runs as written in bash (Linux and macOS) and in PowerShell (Windows).

```
git clone https://github.com/sumdog-millionaire/bsummers-skills.git "$HOME/.claude/skills"
```

If `~/.claude/skills` already exists, back it up and install in place; this replaces only the folders
this repository holds:

```
cd "$HOME/.claude/skills"
git init -b main
git remote add origin https://github.com/sumdog-millionaire/bsummers-skills.git
git fetch origin
git checkout -f -B main --track origin/main
```

Restart Claude Code afterwards.

`.gitignore` is an allowlist: it ignores every top-level folder except this repository's own, so a
skill installed on one machine only (`data-model`, the Azure skills) is never committed. To add a
skill to the repository, add a `!/<folder>/` line for it.

Two folders need one more step each:

- `ui-dev/`: `npm ci --omit=dev`, again after a pull that changes its `package.json`, and a Stitch API
  key in `ui-dev/.env` (see its README).
- `video-digest/`: `uv` and `ffmpeg` on the path. `uv run` builds its Python environment on first use
  (see `video-digest/references/install.md`).

### Ponytail

[Ponytail](https://github.com/DietrichGebert/ponytail) keeps code changes small. It is a separate
plugin, installed beside this repository and never copied into it:

```
claude plugin marketplace add DietrichGebert/ponytail
claude plugin install ponytail@ponytail
```

Then turn on its automatic updates, which are off by default: in Claude Code, run `/plugin`, open the
Marketplaces tab, choose `ponytail` and enable auto-update.

### Skills also in the Claude account

`anti-ai-slop-writing` and `grilling` are also uploaded to the account, for Claude Desktop. Claude Code
downloads account plugins too, so switch off its second copies:

```
claude plugin disable anti-ai-slop-writing@synced
claude plugin disable grilling@synced
```

The account copies do not follow this repository: upload a new one after changing either skill. An
upload is a ZIP of a plugin folder: `.claude-plugin/plugin.json` and `skills/<name>/SKILL.md`.

## Use the same checkout in Pi

```
pi install "$HOME/.claude/skills"
```

Remove any separate `mattpocock/skills` or `ui-dev` package entries first to avoid duplicate skills.
Pi reads the installed skills directly, including the fork's engineering and productivity skills,
and loads the UI plugin's Pi extension. The fork's `prototype` takes precedence over the UI plugin's
same-named skill. Claude-only hooks and plugin agents are not installed in Pi by this package.
Run `/reload` in Pi after pulling changes.

## Change a skill

Ask the agent to edit the skill where it is installed. The edit is live in the next session. Then,
from `~/.claude/skills/`:

```
git add -A
git commit -m "what changed, and why"
git push
```

On another machine, `git pull` in `~/.claude/skills/` brings the change in.

The first pull after 13 December 2026 needs four more steps:

1. Use Claude Code 2.1.277 or later, which reads `AGENTS.md`.
2. Run `npm ci --omit=dev` in `ui-dev/`, and register Stitch again at its `/v1` address (see
   `ui-dev/README.md`).
3. Install Ponytail and switch off the account's second copies, as above.
4. Everyone who shares a project's decision records pulls on the same day, since an older copy puts
   deleted records back. Then, once per project, ask the agent to clean up its superseded records: no
   record edit reaches `main` until they are gone.

On a machine that cannot push to this repository (a work account, for example), fork it on GitHub,
clone the fork to `~/.claude/skills/`, push there, and open a pull request back to this repository.

### Take Matt Pocock's updates

`mattpocock-skills/` is Benedict's version of [`mattpocock/skills`](https://github.com/mattpocock/skills),
kept here as a git subtree. To take his updates, from `~/.claude/skills/` with nothing uncommitted under
it, run `git subtree pull --prefix=mattpocock-skills https://github.com/mattpocock/skills.git main --squash`.
The `maintain-mattpocock-fork` skill holds the rest: how to edit the fork, how to resolve a pull, and
which differences from his repository are deliberate.

## What is not here

`.env` files, `node_modules/`, `.venv/` and `synced/` (the skills Claude syncs from the account) stay
on each machine and are never committed.

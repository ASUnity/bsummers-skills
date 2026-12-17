# ui-dev

A Claude Code plugin for building and checking interfaces. It works from house rules: 55 rules
taken from about 250 corrections to Claude-built screens, and 9 more for the look and feel those
screens aimed for. Examples of the faults the rules prevent:

- rows that opened only from their title;
- hover missing, or only an underline;
- one state checked out of six;
- changes nobody asked for;
- "done" said without looking.

The build loop applies the rules before building, then checks the running app in a browser before
handing anything over.

This folder is the source. It is part of the skills repository (`sumdog-millionaire/bsummers-skills`),
which is cloned in place at `~/.claude/skills/`, and Claude Code loads this folder as a plugin on
every session. Edit here, then commit and push from `~/.claude/skills/`.

## Skills

**Core.** These start on their own for UI work.

| Skill | What it does |
|---|---|
| `ui-build` | The loop: read the ask as a checklist, apply the house rules, make every state reachable, build, check, hand over with links and matched before-and-after screenshots. |
| `ui-check` | Opens each screen and state in a browser at the project's sizes, runs a probe (hover, focus, whole-row links, alignment, overflow, covered controls), reads the screenshots against the house rules, and builds a before-and-after page. |
| `ui-polish` | For a screen that works but looks plain: a design critique, two or three directions side by side, then the chosen one applied across every similar screen. |
| `ui-learn` | Turns each correction into a house rule, or makes an existing rule stricter. |
| `animate` | Builds one animation: whether to animate at all, then the curve, duration and exit. |

**Specialists.** These never start by themselves. `ui-build` reads one when a task needs it, or you
can call one, for example `/ui-dev:mobile-native`.

| Skill | For |
|---|---|
| `fix-layout-shift` | Content that jumps as it loads |
| `interrupt-ui` | Animations that block clicks or jump when interrupted |
| `choreograph` | Several elements moving together |
| `animation-performance` | Motion that stutters or drops frames |
| `gestures` | Touch drag, swipe, drawers and pull-to-refresh |
| `mobile-native` | A web page that must feel native on a phone |
| `animate-expo` | Motion and gestures in React Native and Expo |
| `write-swift` | Swift code |
| `pick-ui-library` | Choosing a new dependency the project's component library doesn't cover |
| `shadcn` | Adding, composing and restyling shadcn/ui components |
| `react-performance` | A slow page, interaction or bundle in React or Next.js |

**Maintenance.** `/ui-dev:upstream-review` updates the adapted skills from their sources.

House rules live in `skills/ui-build/references/house-rules.md`. A project's own facts (who uses
it, viewports, how to run it) belong in that project's CLAUDE.md, not here.

## Install on a machine

The folder arrives with the skills repository (see the README one level up). `ui-polish` uses
Impeccable's design critique, installed separately at a pinned version with its usage reporting off:

```powershell
npx impeccable@4.13.11 install --providers=claude --scope=global --no-hooks -y
npx impeccable@4.13.11 telemetry off
```

Restart Claude Code. The plugin appears as `ui-dev@skills-dir`. `ui-check`'s scripts use the
project's own Playwright and Chromium, so run them from the project folder. There are no hooks, MCP
servers or API keys.

On a machine that had the previous version, delete `ui-dev/node_modules/` and `ui-dev/.env`, run
`claude mcp remove stitch -s user`, and remove `MCP_TOOL_TIMEOUT` from `settings.json` if only
Stitch needed it.

## Keeping up with upstream

`/ui-dev:upstream-review` fetches each repository in `upstream.json`, shows what changed in the
watched paths since the commit last reviewed, and waits for a choice per change. Nothing is
replaced wholesale; adapted copies keep their local edits.

## Sources

The core skills and house rules are new. `ui-check/scripts/layout.js` is the ux-pass skill's
`probe.js`, changed to skip screen-reader-only and `aria-hidden` elements. These parts are adapted
from public skills, each changed so the house rules come first; `upstream.json` records the commit
reviewed and every local change:

| Part | From | Licence |
|---|---|---|
| `animate`, the nine specialists from `fix-layout-shift` to `pick-ui-library`, and `ui-build/references/worst-case-data.md` | [Emil Kowalski's skills](https://github.com/emilkowalski/skills) | MIT |
| `shadcn` | [shadcn/ui's skill](https://github.com/shadcn-ui/ui/tree/main/skills/shadcn) | MIT |
| `react-performance` | [Vercel's react-best-practices](https://github.com/vercel-labs/agent-skills/tree/main/skills/react-best-practices) | MIT, declared in its SKILL.md |
| `ui-check/references/web-interface-guidelines.md` | [Vercel's Web Interface Guidelines](https://github.com/vercel-labs/web-interface-guidelines) | MIT |

The licence texts are in `licenses/`.

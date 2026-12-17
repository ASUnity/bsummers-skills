# Projects

A project's own facts live in the project, not here: its CLAUDE.md, its README and its design records. Claude reads them there, and so does everyone on the team who doesn't use this plugin.

## Before the first UI change in a project, find

- **Users and devices:** who uses it, and where. This sets the viewports (house rule G7). Staff tools used at a desk are checked at 1366×768 and 1920×1080 only. Customer-facing pages are desktop-first and also checked at 390px.
- **Running it:** how to run it on made-up data, and the URL.
- **Design rules:** where its tokens, design rules and decision records live.
- **States:** how to reach them, through a Prototype menu or fake-mode flags.
- **Repo rules:** branches, records and pushes, and who must approve what.

If any of these is missing from the project's CLAUDE.md, ask once. Then add the answer there, through the repo's own rules, so the next session doesn't need to ask. Ports and local paths are personal: they go in the user's own CLAUDE.md or `CLAUDE.local.md`, not the project's.

## Every project

- **Data:** made-up data only, never a real customer's details, in code, tests, screenshots or logs. Use reserved ranges: `example.com`, 07700 900xxx and 555-01xx.
- **Drafts:** a screen that isn't final carries the project's draft marker and nothing else that says fake, sample or demo (E6).

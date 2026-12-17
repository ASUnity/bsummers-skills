# Making every state reachable

Most of the defects found in review lived in a state nobody had opened: the unwritten draft, the empty list, the record with every field filled in, the cancelled order, the slow AI call. One set of home-page cards looked fine empty and bad with content. If a state can only be reached by editing code, it doesn't get checked. So every state gets a way in.

## Data

- **Made-up data only.** Never real customer data, in fixtures, tests or screenshots. Use reserved ranges: `example.com` emails, 07700 900xxx phone numbers (UK) and 555-01xx (US).
- **Realistic, not tidy.** Seed the extremes as well as the typical record:
  - the longest real names and text, and an unbroken email or URL;
  - the most items (50 or more rows, the busiest record);
  - one item, and none;
  - each optional field missing in turn;
  - images in portrait, panorama and with people in them;
  - every role, brand skin and market the screen serves.

  [worst-case-data.md](worst-case-data.md) lists realistic values that break UI (names, plurals, emails, numbers, dates, images), each with what it tends to break.
- **Fake mode looks like live.** It uses the same sign-in and layout, with no "fake", "sample" or "dev" text on screen apart from one small "Draft – not final" marker. A missing credential produces an error, never plausible stand-in output.

## APIs that don't exist yet

Mock each one with realistic JSON in the shape the real one will return, and realistic latency (AI calls take tens of seconds). Show its loading state, and give it a way to fail on demand, so the screen can be finished before the backend is.

Each section of a screen that loads its own data owns its own loading, error and retry. One failing request never blanks the whole page, and the sections that loaded stay usable. Anything still stubbed is named in the first line of the hand-over.

## The Prototype menu

This is a small menu in the header, shown only in fake or development mode and hidden live. It switches what the screen shows, without anyone opening DevTools:

- **View as:** each role or user type, plus "All roles" where people can hold several.
- **State:** empty, loading (held open), slow, error, and the long or busy record.
- **Reset:** clears local state, so a one-shot flow can be tried again.

If the project already has one (its CLAUDE.md says where), extend it. Don't scatter query-string hacks through product code. Where a URL flag is simpler (for example `?state=empty`), honour it only in fake mode.

## In the hand-over

Give a URL, or a menu path, for each state the change affects. If a state needs steps to reach, number them from a fresh browser.

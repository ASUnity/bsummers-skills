# Hand-over

The user reviews by clicking through the running app, not by reading. The hand-over gets them to the right screen in the right state in one click, and tells them what to look at. Keep it short and plain: no jargon ("chips", "docked", "hydration"), no padding, no repeated context.

Follow the user's own reply rules (their CLAUDE.md) first.

## Order

1. **Status, in one line:** done and checked, done but look first, or blocked on X.
2. **The three buckets.** Leave out any bucket that's empty.
   - **Ready:** done and checked by you; nothing for the user to judge.
   - **Ready, look first:** done and checked, but it changes how something looks or feels, so it's the user's call.
   - **Not ready:** what, and why. Say what it is waiting on (a person, access, a decision).
3. **What changed, in plain English.** Take it from `git diff`, not memory. Give one line per change, tied to the checklist item it answers. Then two lists, which should be empty unless the user asked for these:
   - **New on screen:** anything visible that wasn't there before, with its source (the user's ask, a record, a ticket).
   - **Removed from screen:** anything that was visible and isn't now, with the reason.
4. **Where to see it.** One local URL per change, opened on the record and in the state where the change shows, with the thing to look at:
   - `http://localhost:3000/orders`: the list rows (hover a row; the whole row opens the order).
   - How to reach states that have no URL, for example "Prototype menu, then View as, then Admin".
   - The fact that the server is running this build, and whether a hard refresh (Ctrl+F5) is needed.
5. **Evidence:** the path of the review page built by `review-page.cjs`. It holds matched before-and-after screenshots at the project's viewports for every changed screen and state, plus any variants, side by side. For a motion or scrolling change, add a short recording of the interaction before and after (Playwright's `recordVideo`). If a preview or capture couldn't be made, say which part is unverified.
6. **Not checked:** anything you couldn't verify, and why. Silence here means everything was checked.
7. **Questions:** numbered, each with your recommendation, so the user can answer "1 yes, 2 b".

## Screenshots

- Full screen at the real viewport, not a zoomed crop. Add a crop only next to its full-screen shot.
- The before and the after show the same record, state and viewport.
- Inspect every screenshot before you show it. If you can see a defect in your own evidence, fix it first.
- Refresh the screenshots after every fix. Stale evidence is worse than none.

## Messages to colleagues

Only when the work needs their answer or action. Keep it short, factual and in the user's voice, with no extra offers.

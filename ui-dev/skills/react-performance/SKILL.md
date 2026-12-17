---
name: react-performance
description: React and Next.js performance specialist, from Vercel Engineering's rules. Read from ui-build when a page, interaction or bundle is measurably slow, or data fetches run one after another when they could run together.
license: MIT
disable-model-invocation: true
---

<!-- Adapted from Vercel's react-best-practices skill (https://github.com/vercel-labs/agent-skills/tree/main/skills/react-best-practices, MIT per its SKILL.md and README). Local changes: 33 of the 70 rules kept. Cut: the JavaScript micro-optimisations, the advanced patterns, rules a reviewer found wrong for current React and Next.js (SWR dedup, localStorage schema, hydration no-flicker, useTransition loading, third-party deferral in the root layout), the cross-request LRU cache, the SVG rules (covered by animation-performance) and the memoisation rules the React Compiler now handles. -->

# React and Next.js performance

Performance rules for React and Next.js, ordered by impact. Apply them only to code the task touches, and only after measuring; never refactor beyond the ask (house rule G1). The house rules (`../ui-build/references/house-rules.md`) win wherever they differ.

## Rule categories by priority

| Priority | Category | Impact | Prefix |
|---|---|---|---|
| 1 | Eliminating waterfalls | Critical | `async-` |
| 2 | Bundle size | Critical | `bundle-` |
| 3 | Server-side performance | High | `server-` |
| 4 | Client-side events | Medium | `client-` |
| 5 | Re-renders | Medium | `rerender-` |
| 6 | Rendering | Medium | `rendering-` |

## Quick reference

### 1. Eliminating waterfalls (critical)

- `async-cheap-condition-before-await`: check cheap synchronous conditions before awaiting flags or remote values
- `async-defer-await`: move an await into the branch that uses it
- `async-parallel`: use `Promise.all()` for independent operations
- `async-dependencies`: start each task as soon as its inputs are ready
- `async-api-routes`: start promises early and await them late in API routes
- `async-suspense-boundaries`: use Suspense to stream content, with fallbacks that mirror the final layout

### 2. Bundle size (critical)

- `bundle-barrel-imports`: import directly, not through barrel files
- `bundle-analyzable-paths`: prefer statically analysable import and file paths
- `bundle-dynamic-imports`: use `next/dynamic` for heavy components
- `bundle-conditional`: load a module only when its feature is used
- `bundle-preload`: preload on hover or focus for perceived speed

### 3. Server-side performance (high)

- `server-auth-actions`: authenticate server actions like API routes
- `server-cache-react`: use `React.cache()` to deduplicate within a request
- `server-dedup-props`: avoid serialising the same data twice in server component props
- `server-hoist-static-io`: hoist static I/O (fonts, logos) to module level
- `server-no-shared-module-state`: no mutable request state at module level
- `server-serialization`: pass client components only the data they need
- `server-parallel-fetching`: arrange components so their fetches run in parallel
- `server-parallel-nested-fetching`: chain nested fetches per item inside `Promise.all`
- `server-after-nonblocking`: use `after()` for work the response doesn't wait for

### 4. Client-side events (medium)

- `client-event-listeners`: deduplicate global event listeners
- `client-passive-event-listeners`: use passive listeners for scroll and touch

### 5. Re-renders (medium)

- `rerender-derived-state-no-effect`: derive state during render, not in effects
- `rerender-functional-setstate`: use functional `setState` for stable callbacks
- `rerender-lazy-state-init`: pass a function to `useState` for expensive initial values
- `rerender-move-effect-to-event`: put interaction logic in event handlers
- `rerender-transitions`: use `startTransition` for non-urgent updates
- `rerender-use-deferred-value`: defer expensive renders to keep input responsive
- `rerender-no-inline-components`: don't define components inside components

### 6. Rendering (medium)

- `rendering-content-visibility`: use `content-visibility` for long lists
- `rendering-activity`: use the `Activity` component to show and hide
- `rendering-conditional-render`: use a ternary, not `&&`, for conditional rendering
- `rendering-resource-hints`: use React DOM resource hints for preloading

## How to use

Measure first (the browser's Performance panel, the Network panel for waterfalls, a bundle analyser for size). Then read the rule files for the cause you found, each with an incorrect and a correct example, in `rules/<rule-name>.md`. Fix the cause, measure again, and report the before and after numbers in the hand-over.

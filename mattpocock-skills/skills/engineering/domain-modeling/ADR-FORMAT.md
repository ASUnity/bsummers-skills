# ADR Format

ADRs live in `docs/adr/` and use sequential numbering: `0001-slug.md`, `0002-slug.md`, etc.

Create the `docs/adr/` directory lazily: only when the first ADR is needed.

## Template

```md
---
status: accepted
date: 2026-10-17
area: structure
sub_area: technology
project_taxonomy: billing
---

# {Short title of the decision}

{1-3 sentences: what's the context, what did we decide, and why.}
```

That's it. An ADR can be a single paragraph. The value is in recording *that* a decision was made and *why*, not in filling out sections.

The front matter is required, because the records check reads it. `status` is `proposed`, `accepted` or `deprecated`. `area`, `sub_area` and `project_taxonomy` are the same tags a register row carries ([DDR-FORMAT.md](./DDR-FORMAT.md), "Tags"); `project_taxonomy` is semicolon-separated and may be left out when the ADR touches no part in particular.

## Optional sections

Only include these when they add genuine value. Most ADRs won't need them.

- **Considered Options**: only when the rejected alternatives are worth remembering
- **Consequences**: only when non-obvious downstream effects need to be called out

## When a decision changes

The code says _what_ the app does, and stays the source of truth for it. An ADR adds _why_. When the code moves on from an ADR, write a new ADR for the new decision, list the old approach in its Considered Options ("we did this, and dropped it, because..."), name the old ADR in its front matter (`supersedes: ADR-0105`, semicolon-separated if several), and delete the old ADR. Git keeps it. Point any `adrs` cell that named the old ADR at the new one. An ADR that fails the bar below becomes a DDR, which names it in `supersedes` the same way; clear the `adrs` cells that named it.

The sync hook deletes a record from `main` only when an accepted record names it, so write `supersedes` and the deletion in the same turn.

## Numbering

Take the highest number among the files in `docs/adr/` and every `ADR-NNNN` named in a `supersedes`, in the register and the ADRs alike, and add one, so a deleted ADR's number is never reused.

## When to offer an ADR

An ADR records what the product is and why, or a choice you would pay to undo. That gives two cases.

**A decision about the product as a whole** is always an ADR, however cheaply its words could change: its purpose, who it is for, what it stands for, a concept everything else rests on. It never goes in the design decision register, which holds rules for how things are built.

**A decision on how to build** is an ADR when all three of these are true:

1. **Hard to reverse**: the cost of changing your mind later is meaningful
2. **Surprising without context**: a future reader will look at the code and wonder "why on earth did they do it this way?"
3. **The result of a real trade-off**: there were genuine alternatives and you picked one for specific reasons

If a decision is easy to reverse, skip it: you'll just reverse it. If it's not surprising, nobody will wonder why. If there was no real alternative, there's nothing to record beyond "we did the obvious thing."

A build decision that fails this test but is still a rule someone would build wrong without it is a DDR: hand it to `design-decision` ([DDR-FORMAT.md](./DDR-FORMAT.md)). The register holds DDRs only. An ADR stays in `docs/adr/` with its tags in its front matter, so a filter reads both, and a DDR row may name related ADRs in its `adrs` column.

### What qualifies

- **Purpose and founding concepts.** "The product exists to get small shops paid on time." "We serve the shop owner, not their accountant." What the product is, who it is for and why, even when no code depends on the wording.
- **Architectural shape.** "We're using a monorepo." "The write model is event-sourced, the read model is projected into Postgres."
- **Integration patterns between contexts.** "Ordering and Billing communicate via domain events, not synchronous HTTP."
- **Technology choices that carry lock-in.** Database, message bus, auth provider, deployment target. Not every library: just the ones that would take a quarter to swap out.
- **Boundary and scope decisions.** "Customer data is owned by the Customer context; other contexts reference it by ID only." The explicit no-s are as valuable as the yes-s.
- **Deliberate deviations from the obvious path.** "We're using manual SQL instead of an ORM because X." Anything where a reasonable reader would assume the opposite. These stop the next engineer from "fixing" something that was deliberate.
- **Constraints not visible in the code.** "We can't use AWS because of compliance requirements." "Response times must be under 200ms because of the partner API contract."
- **Rejected alternatives when the rejection is non-obvious.** If you considered GraphQL and picked REST for subtle reasons, record it; otherwise someone will suggest GraphQL again in six months.

---
name: shadcn
description: shadcn/ui specialist for component APIs, base versus Radix, forms, icons and theme tokens. Read from ui-build when composing, adding or restyling shadcn components in a project with a components.json.
disable-model-invocation: true
---

<!-- Adapted from shadcn/ui's official skill (https://github.com/shadcn-ui/ui/tree/main/skills/shadcn, MIT, licenses/shadcn-ui-MIT.txt). Local changes: no command runs on load and no commands are pre-approved; presets, design-system scaffolding, registries, chat UI and UI SDK are left out; hover cards are replaced by click-opened popovers; and nothing stops to ask. -->

# shadcn/ui

Components are added as source code to the project via the CLI. The house rules (`../ui-build/references/house-rules.md`) and the project's own design file win wherever this file disagrees.

Run CLI commands with the project's package runner: `npx shadcn@latest`, `pnpm dlx shadcn@latest` or `bunx --bun shadcn@latest`, as its `packageManager` says. Examples below use `npx`.

## Project context

Read `components.json` for the style (which names the base), icon library, aliases and Tailwind CSS file, and list the installed components in the `ui` alias folder. Run `npx shadcn@latest info --json` only if a field you need is missing.

## Principles

1. **Use the project's installed components first (house rule G4).** A new dependency goes through the `pick-ui-library` specialist.
2. **Compose, don't reinvent.** A settings page is Tabs, Card and form controls. A dashboard is Sidebar, Card, Chart and Table.
3. **Use built-in variants before custom styles.** `variant="outline"`, `size="sm"` and so on.
4. **Use semantic colours.** `bg-primary`, `text-muted-foreground`, never raw values like `bg-blue-500`. Status colours use the theme's status tokens (`--success`, `--warning`, `--destructive`), added as [customization.md](./customization.md) shows if missing (house rule C7).
5. **React 19:** `ref` is an ordinary prop; don't wrap components in `forwardRef`.

## Critical rules

Each links to a file with incorrect and correct code pairs.

### Styling and Tailwind → [styling.md](./rules/styling.md)

- **`className` for layout, not styling.** Never override component colours or typography.
- **No `space-x-*` or `space-y-*`.** Use `flex` with `gap-*`; for vertical stacks, `flex flex-col gap-*`.
- **Use `size-*` when width and height are equal.** `size-10`, not `w-10 h-10`.
- **Use the `truncate` shorthand.** Not `overflow-hidden text-ellipsis whitespace-nowrap`.
- **No manual `dark:` colour overrides.** Use semantic tokens (`bg-background`, `text-muted-foreground`).
- **Use `cn()` for conditional classes.** No hand-written template-literal ternaries.
- **No manual `z-index` on overlay components.** Dialog, Sheet, Popover and the rest handle their own stacking.

### Forms and inputs → [forms.md](./rules/forms.md)

- **Forms use `FieldGroup` and `Field`.** Never a raw `div` with `space-y-*` or `grid gap-*` for form layout.
- **`InputGroup` uses `InputGroupInput` and `InputGroupTextarea`.** Never a raw `Input` or `Textarea` inside `InputGroup`.
- **Buttons inside inputs use `InputGroup` and `InputGroupAddon`.**
- **Option sets of 2 to 7 choices use `ToggleGroup`.** Don't loop `Button` with manual active state.
- **`FieldSet` and `FieldLegend` group related checkboxes and radios.** Not a `div` with a heading.
- **Validation uses `data-invalid` on `Field` and `aria-invalid` on the control.** For disabled: `data-disabled` on `Field`, `disabled` on the control. Errors show after the first submit attempt (house rule C4).

### Component structure → [composition.md](./rules/composition.md)

- **Items always inside their group.** `SelectItem` in `SelectGroup`, `DropdownMenuItem` in `DropdownMenuGroup`, `CommandItem` in `CommandGroup`.
- **Custom triggers use `asChild` (Radix) or `render` (Base UI).** The base is the first part of `style` in `components.json` (`radix-nova` means Radix), or `base` in `info --json`. → [base-vs-radix.md](./rules/base-vs-radix.md)
- **Dialog, Sheet and Drawer always need a title** (`DialogTitle`, `SheetTitle`, `DrawerTitle`). Use `className="sr-only"` if it's visually hidden.
- **Use full Card composition:** `CardHeader`, `CardTitle`, `CardDescription`, `CardContent`, `CardFooter`. Use `CardDescription` only when it states a fact the user needs (house rules E2 and E5).
- **Button has no `isPending` or `isLoading`.** Compose `Spinner`, `data-icon` and `disabled`.
- **`TabsTrigger` must be inside `TabsList`.**
- **`Avatar` always needs `AvatarFallback`.**

### Use components, not custom markup → [composition.md](./rules/composition.md)

- **Check for a component before writing a styled `div`.**
- **Callouts use `Alert`. Empty states use `Empty`. Loading placeholders use `Skeleton`. Dividers use `Separator`. Status labels use `Badge`.**
- **Toasts follow the project's base:** `toast()` from `sonner` for Radix projects, the `toast` component for Base UI.

### Icons → [icons.md](./rules/icons.md)

- **Icons in `Button` use `data-icon`** (`inline-start` or `inline-end`).
- **No sizing classes on icons inside components.** The component sizes them.
- **Pass icons as objects, not string keys.** `icon={CheckIcon}`.

## Key patterns

```tsx
// Form layout: FieldGroup + Field, not div + Label.
<FieldGroup>
  <Field>
    <FieldLabel htmlFor="email">Email</FieldLabel>
    <Input id="email" />
  </Field>
</FieldGroup>

// Validation: data-invalid on Field, aria-invalid on the control.
<Field data-invalid>
  <FieldLabel>Email</FieldLabel>
  <Input aria-invalid />
  <FieldDescription>Enter an email address like name@example.com.</FieldDescription>
</Field>

// Icons in buttons: data-icon, no sizing classes.
<Button>
  <SearchIcon data-icon="inline-start" />
  Search
</Button>

// Spacing: gap-*, not space-y-*.
<div className="flex flex-col gap-4">  // correct
<div className="space-y-4">           // wrong

// Status: a Badge backed by a status token, not a raw colour.
<Badge variant="success">Contacted</Badge>          // correct (variant added to the theme)
<span className="text-emerald-600">Contacted</span> // wrong
```

## Component selection

| Need | Use |
| --- | --- |
| Button or action | `Button` with the right variant |
| Form inputs | `Input`, `Select`, `Combobox`, `Switch`, `Checkbox`, `RadioGroup`, `Textarea`, `Slider` |
| Toggle between 2 to 5 options | `ToggleGroup` and `ToggleGroupItem` |
| Data display | `Table`, `Card`, `Badge`, `Avatar` |
| Navigation | `Sidebar`, `NavigationMenu`, `Breadcrumb`, `Tabs`, `Pagination` |
| Overlays | `Dialog` (modal), `Sheet` (side panel), `Drawer` (bottom sheet), `AlertDialog` (confirmation) |
| Feedback | `sonner` or `toast`, `Alert`, `Progress`, `Skeleton`, `Spinner` |
| Command palette | `Command` inside `Dialog` |
| Charts | `Chart` (wraps Recharts) |
| Layout | `Card`, `Separator`, `Resizable`, `ScrollArea`, `Accordion`, `Collapsible` |
| Empty states | `Empty` |
| Menus | `DropdownMenu`, `ContextMenu`, `Menubar` |
| Extra information | `Popover` opened on click; `Tooltip` only to supplement a visible label, never to replace it (house rules A8 and A11) |

## Key fields in components.json

- **`aliases`:** use the project's real alias prefix for imports (such as `@/`), never a hard-coded path.
- **`rsc`:** when true, components using state, effects, event handlers or browser APIs need `"use client"` at the top of the file.
- **`tailwind.css`:** the global CSS file where theme variables live. Edit it; never create a second one. Tailwind v4 uses `@theme inline` blocks.
- **`style`:** the base and the visual treatment together, such as `radix-nova`: the first part is the primitive library (Radix or Base UI), which changes component APIs.
- **`iconLibrary`:** decides the icon imports. Never assume `lucide-react`.

## Docs

Run `npx shadcn@latest docs <component>` only for a component or prop not yet used in this project, or after a type error. Otherwise, read the installed component's source and the rule files here.

## Adding and updating components

1. Check the installed components first. Don't re-add one that exists.
2. Add from `@shadcn` by default (`npx shadcn@latest add <component>`). Use another registry only when it's named.
3. After adding, read the new files: check for missing sub-components and imports, swap icon imports to the project's `iconLibrary`, and fix anything that breaks the critical rules above or the house rules.
4. To take an upstream update, run `add <component> --dry-run`, then `--diff <file>` for each file. Never `--overwrite` a file with local changes; merge the upstream change into it (house rule G5).

```bash
npx shadcn@latest add button card dialog
npx shadcn@latest add button --dry-run
npx shadcn@latest add button --diff button.tsx
npx shadcn@latest view @shadcn/button
npx shadcn@latest search @shadcn -q "sidebar"
npx shadcn@latest docs button dialog select
npx shadcn@latest info --json
```

## References

- [rules/forms.md](./rules/forms.md): FieldGroup, Field, InputGroup, ToggleGroup, FieldSet, validation states
- [rules/composition.md](./rules/composition.md): groups, overlays, Card, Tabs, Avatar, Alert, Empty, Toast, Separator, Skeleton, Badge, Button loading
- [rules/icons.md](./rules/icons.md): data-icon, icon sizing, passing icons as objects
- [rules/styling.md](./rules/styling.md): semantic colours, variants, className, spacing, size, truncate, dark mode, cn(), z-index
- [rules/base-vs-radix.md](./rules/base-vs-radix.md): asChild versus render, Select, ToggleGroup, Slider, Accordion
- [customization.md](./customization.md): theming, CSS variables, extending components
- [cli.md](./cli.md): commands and flags

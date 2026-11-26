# UI refresh: state and handoff

- **Spec:** [UI_THEME_SPEC.md](UI_THEME_SPEC.md)
- **Implemented design system:** [DESIGN.md](DESIGN.md)
- **Branch:** `ui-refresh`, cut from `fix-batch-1`

## Stage status

| Stage | Status |
|---|---|
| UI-1 Foundations: tokens, shapes, chart and graph themes, contrast test, fonts | Done |
| UI-2 Shell and shared components | Not started (the navigation capsule was done first as UI-2a) |
| UI-2a Navigation capsule | Done |
| UI-3 Overview, Markets, landing, auth | Not started |
| UI-4 Company Intelligence, Stock page, Compare | Not started |
| UI-5 Financial Terms, Practice Portfolio | Not started |
| UI-6 Admin and remaining pages | Not started |
| UI-7 QA and polish | Not started |

## UI-1 notes for the next stage

- **Reference image:** not yet saved in `design/reference/dribbble-reference.png`. The folder
  is git-ignored. The palette follows the spec values, adjusted for AA (see DESIGN.md section 3).
- **Pages:** not re-laid out yet. They pick up the new colours, corner radii and flat cards
  through the tokens.
- **Dev server:** a change to `tailwind.config.ts` needs a restart of the Vite dev server;
  hot reload does not pick up new colour classes.
- **Chart theme:** components set chart colours from `tokens.ts` directly, and
  `echartsTheme.ts` is not registered with ECharts. Stage UI-2 or UI-3 can register it and
  simplify the chart options.
- **Screenshots:** `docs/screenshots/ui-1/` (design-system and Compare, dark and light, 1440
  and 1024).

## Known issues not fixed in UI-1

- **`frontend/e2e/theme-switching.spec.ts`:** step 5 clicks a "Design system" button that only
  exists in the admin shell, so it times out. It was already broken before UI-1; the rest of the
  spec passes.
- **Badge-style labels** that use uppercase micro text (for example LARGE) remain. Stage UI-2
  restyles badges.

## UI-2a notes

**Customer top bar** (`frontend/src/components/layout/CustomerShell.tsx`):
- Logo pill with our own `LogoMark` (`frontend/src/components/ui/LogoMark.tsx`).
- One navigation capsule: 56 px, 6 px padding, `--surface-raised` fill to match the
  sampled reference, `--border`. Items 44 px with 4 px gaps; the active item has the lime fill.
- Right cluster: the quiet demo chip, 44 px circular search and theme buttons, and the
  Sign in pill or the initials avatar menu.

**Responsive labels:**
- Full labels from 1600 px.
- Short labels below 1600 px.
- Below 1100 px the capsule scrolls, with arrow buttons.
- Below 768 px a menu button opens the same items.

**Behaviour:**
- `aria-current="page"` works on nested routes (`/compare?ids=...`; `/stock/...` counts as Markets).
- "Markets Overview" is now "Markets" (`features.ts`). Routes are unchanged.
- The search button opens the company search on `/intelligence`; there is no global search yet.

**Tests and screenshots:**
- Tests: `frontend/e2e/nav-capsule.spec.ts` (7). `auth-roles.spec.ts` now accepts the short or
  full label.
- Screenshots: `docs/screenshots/ui-2a/` (top bar, dark and light, 2560 / 1440 / 1280 / 1024 / 768).

**Spec revision:** you pasted a revised spec (sections 2.3–2.5, UI-1 step 7, UI-2a, UI-2b).
`docs/UI_THEME_SPEC.md` is still the earlier version; save the revised file over it. Its new
items are not implemented yet: the type-scale tokens, the revised spacing (24 px side
padding, 16 px rhythm) and Stage UI-2b.

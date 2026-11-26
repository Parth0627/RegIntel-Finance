# UI refresh: state and handoff

- **Spec:** [UI_THEME_SPEC.md](UI_THEME_SPEC.md)
- **Implemented design system:** [DESIGN.md](DESIGN.md)
- **Branch:** `ui-refresh`, cut from `fix-batch-1`

## Stage status

| Stage | Status |
|---|---|
| UI-1 Foundations: tokens, shapes, chart and graph themes, contrast test, fonts | Done |
| UI-2 Shell and shared components | Not started |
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
- **The header and navigation** still use the old layout (text tabs, square buttons). The pill
  navigation, logo pill and avatar menu are Stage UI-2.
- **Badge-style labels** that use uppercase micro text (for example LARGE) remain. Stage UI-2
  restyles badges.

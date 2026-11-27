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
| UI-2c Proportion and layout pass | Done |
| UI-2d Review fixes (home, markets, companies, terms, portfolio) | Done |
| UI-3 Overview, Markets, landing, auth | Not started |
| UI-4 Company Intelligence, Stock page, Compare | Not started |
| UI-5 Financial Terms, Virtual Portfolio | Not started |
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
- Right cluster: 44 px circular search and theme buttons, and the Sign in pill or the
  initials avatar menu (Account, Sign out, and Admin console for admins). The demo chip
  was removed in AUTH-4.

**Responsive labels:**
- Full labels from 1600 px (changed to 1360 px in UI-2c).
- Short labels below 1600 px (1100–1359 px since UI-2c).
- Below 1100 px the capsule scrolls, with arrow buttons.
- Below 768 px a menu button opens the same items.

**Behaviour:**
- `aria-current="page"` works on nested routes (`/compare?ids=...`; `/stock/...` counts as Markets).
- Module titles are "Market Overview" and "Virtual Portfolio" since UI-2c (`features.ts`). Routes are unchanged.
- The search button opens a global search since UI-2c (see below).

**Tests and screenshots:**
- Tests: `frontend/e2e/nav-capsule.spec.ts` (7). `auth-roles.spec.ts` now accepts the short or
  full label.
- Screenshots: `docs/screenshots/ui-2a/` (top bar, dark and light, 2560 / 1440 / 1280 / 1024 / 768).

**Spec revision:** you pasted a revised spec (sections 2.3–2.5, UI-1 step 7, UI-2a, UI-2b).
`docs/UI_THEME_SPEC.md` is still the earlier version; save the revised file over it. Its new
items are not implemented yet: the type-scale tokens, the revised spacing (24 px side
padding, 16 px rhythm) and Stage UI-2b.

## UI-2c notes (proportion and layout pass)

**Container and top bar:**
- One container for the top bar and all pages: max 1440 px, side padding 24 px (16 px at 1024 px
  and below). Admin, auth and the design-system page use it too.
- Top bar 72 px: logo pill 48, capsule 48 with 40 px items at 14 px, icon buttons 40.
- Demo notice: removed in AUTH-4 (real sign-in).
- Renamed in visible text and docs: "Practice Portfolio" to "Virtual Portfolio", "Markets
  Overview" to "Market Overview". Routes unchanged.
- Global search (`frontend/src/components/layout/GlobalSearch.tsx`): companies go to
  `/intelligence?company=<id>`, stocks to `/stock/<symbol>`.

**Company Intelligence:**
- The search bar and the long company chip strip are gone. Sector capsules with counts wrap; the
  selected sector's companies appear as a second wrapping row, folded behind "More" after two rows
  (`frontend/src/components/ui/WrappingCapsules.tsx`).
- Default company: `?company=` (id or name), then the last viewed company (localStorage
  `regintel_last_company`), then the first covered company. Selecting a company updates the URL.
- Compact header row, slim review strip, then graph (two thirds) and facts (one third) filling the
  viewport height, minimum 560 px; facts scroll inside their card.
- Graph: larger node cards and labels, more spacing, merged parallel edges, CEO/CFO kept in capitals.

**Virtual Portfolio:** tabs are a wrapping pill row (Holdings & Orders, Decisions, Analytics,
Behaviour, Return, Debrief) with a More menu (Goals & Stress, Report). The return formula moved
from visible text into a plain-words tooltip. KPI values are 32 px.

**Other pages:** Markets title is "Market Overview"; the three index cards share one height and the
"Not available" cards keep the same layout. The home hero is one primary card filling the
viewport. Financial Terms sits in a bordered card.

**Tests:**
- `frontend/e2e/proportions.spec.ts` (12 checks); `npm run verify` = build + proportions.
- Updated: `nav-capsule.spec.ts` (14 px items; the arrow test now uses 880 px because the six
  short labels fit at 1024 px), `graph-presentation.spec.ts` (live tests use `?company=`),
  `m4_4c_portfolio.spec.ts` (new tab names; order-ticket placeholder, which was already stale
  before UI-2c).
- Screenshots: `docs/screenshots/ui-2c/` (six pages, dark and light, 1440, 1280 and 1024).

**Open items:**
- Body text measures 13 px by character count on every page, so the navigation was set to 14 px
  to keep nav ≤ body + 1. Raising body text to 14 px would be a separate pass.
- At "fit" zoom the graph draws below 1:1, so graph text renders smaller than its 13–16 px design
  size on dense networks.

## UI-2d notes (review fixes)

- **Home:** four module cards (Market Overview, Company Intelligence, Compare & Ask, Virtual
  Portfolio) in one row from 1280 px, two by two below; slightly smaller hero.
- **Market Overview:**
  - The sector chart fills its card.
  - The Table view works. ECharts' dispose was clearing the reused container; the chart and
    table now have separate keys.
  - Browse lists only the 33 companies with filing data, and the "With filing data only"
    checkbox is gone.
- **Company Intelligence:** company title 18 px; the company row sits under a "Companies in
  <sector>" label in a smaller capsule size; small graphs are fitted at most at zoom 0.85.
- **Financial Terms, Browse:**
  - The cards were blank because `/v1/terms` returns `{term, matched_alias, relevance_score}`
    items. `learningApi.listApprovedTerms` now unwraps them, asks for all terms (78; the API
    default was 50) and lists beginner terms first.
  - Each card shows the word, its plain meaning and why it matters.
- **Virtual Portfolio:**
  - "Portfolio Breakdown" is now "Where your money is": a donut and plain sentences per sector
    (for example "21.8% of your money is in Oil, gas and coal (RELIANCE)") plus uninvested cash.
    The old labels were empty because the API field is `asset_name`, not `symbol`.
  - Goals & Stress and Report tabs removed. `ExtrasTab.tsx` and its widgets are unused but not
    deleted. The header's Printable Report button was removed as well.
- **Tests:**
  - `markets-browse-peers.spec.ts` updated for the 33-only list.
  - `m3_9_terms_chat.spec.ts` now finds term cards by test id; its old `div.grid > div` matched
    the UI-2c top bar.
- **Screenshots:** `docs/screenshots/ui-2d/`.

## Admin console status (2026-11-27)

All 12 admin pages load with no failed API calls. What was fixed:

- **Admin token.** Removed: since AUTH-4 admin pages send the signed-in admin's access token
  (`authFetch`). The token inputs on Coverage, Ingest and Data sources are gone.
- **Review queue.** `/v1/review/*` now requires the admin token; it had no check. Rows show the
  fact in words ("Swiggy Limited — subsidiary of — …") and the company, not a raw ID.
- **System health.** `/v1/health` reports the real stack: SQLite, the in-memory company graph,
  price freshness, and whether LLM calls are on or off. It no longer checks Postgres, Redis or
  Neo4j, which this app does not use.
- **Coverage.** The Filings column was blank (field name mismatch). Companies hidden from
  customers carry a badge, and the header shows real counts instead of "20".
- **Ingest.** The pipeline failed at the parse stage (outdated call to `ParsingService`).
  Re-uploading a file already stored for the company is now recognised as a duplicate under
  any document title.

**Users (2026-11-27):** real user management at `/admin/users` (see the section below). All 12 admin pages load for a signed-in admin with no failed calls (`frontend/e2e/admin-console.spec.ts`).
Admin sign-in is real since AUTH-4 (same `/signin` page; admins land on `/admin`).

## AUTH-4 notes (frontend authentication, 2026-11-27)

- Screens: sign in, sign up (policy checklist and strength hint), confirm email, forgot and
  reset password (six-box code input with paste, auto-advance, backspace, arrow keys,
  `one-time-code` autofill, auto-submit, masked email, 60-second resend countdown, "Use a
  different email", spam tip, wrong / expired / too-many-attempts states), account page
  (display name, change password, delete account) and a no-access page.
- Signed-out readers see "Sign in to use this" on the Compare AI summary, the stock filing
  Q&A and the Terms chat; Portfolio and Account redirect to `/signin?returnTo=`.
- **Screenshots:** `docs/screenshots/auth-4/` (16 screens, light and dark, 1440 x 900, scale 1).

## Admin user management (2026-11-27)

- `/admin/users`: summary tiles (accounts, administrators, unverified, disabled; click to filter),
  search by email or name, role and status filters, and a table with last sign-in, join date,
  portfolio and chat counts.
- A drawer per user shows account facts, actions and recent activity. The actions are: make admin
  or remove admin, disable or enable, clear the sign-in lock, send a verification code, mark the
  email verified, sign out everywhere, and delete the account (type the email to confirm).
  Each action asks for confirmation where it matters and shows a plain result message.
- Your own account shows no role, disable or delete actions. The API also refuses them, and it
  refuses to remove the last active admin.
- Overview: the "Manage Users" action shows the account count. The admin header shows your email
  instead of "Admin Operator". The leftover "ADMIN MODE" badges are gone.
- Screenshots: `docs/screenshots/admin-users/` (5 screens, light and dark, 1440 x 900, scale 1;
  test accounts only).

## Glossary editing (2026-11-27)

- Glossary Terms has an **Edit** button for every term: name, category (now including
  "Technical analysis"), level, definition, plain meaning, why it matters, how to read it,
  limitations, simple analogy, other names and common misconceptions. Fields that still hold
  draft placeholder text are highlighted.
- **Approve** is refused while any required field is empty or still placeholder text; the
  message lists the fields. Every edit is recorded in the term's audit trail.
- Drafting from Unknown Terms now drops question words ("explain", "what is", "define") from
  the name and ID, and the draft dialog shows that name and says what to do next.
- Screenshots: `docs/screenshots/glossary-editing/` (light and dark).

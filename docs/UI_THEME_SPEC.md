# RegIntel Finance: UI theme specification and Claude Code prompts

Reference: a dark finance dashboard shot from Dribbble ("FinWise"): near-black canvas, charcoal cards, one lime accent, a pill-shaped top navigation, a circular icon rail, large rounded cards, big numerals and olive-green charts. This file describes that visual language adapted to RegIntel Finance, with a matching light theme, and gives staged prompts for Claude Code.

Read section 1 first. It explains what we copy, what we change and why.

---

# 1. Verdict and decisions

## 1.1 Does it look good, and does it suit us?
Yes. The dark canvas with one accent colour, big rounded cards and a pill navigation is clean, modern and calm, and it fits a data-heavy product. It also maps well to your modules: Overview, Markets Overview, Company Intelligence, Compare and Ask, Financial Terms, Practice Portfolio. A pill navigation with these six items looks like the reference.

## 1.2 What we adapt (so it stays professional and original)
| Reference element | Decision | Reason |
|---|---|---|
| Lime accent (very bright) | Use a slightly softer lime and use it sparingly: active nav pill, primary buttons, focus ring, key highlights, one chart series | You asked for a professional look, not neon. A full-strength lime everywhere would become neon. |
| Green meaning "good" ("On track", green arrows, "Safe to spend") | Accent means "interactive or brand", never "good". No "On track", no success judgement on money values | Our product is educational and must not evaluate. Gains and losses use +/- signs and the muted semantic tokens. |
| Emoji greeting ("Good morning, Imran 👋") | Plain text greeting without emoji | Our design rule: no emoji. |
| Logo, avatar photo, merchant logos, copy text, exact layout | Do not reproduce them. Create a simple RegIntel logo mark, initials avatar, and our own content and layout | The designer keeps the rights to the shot. Dribbble says not to use shots without permission, even for personal use. We use the visual language (palette feel, shapes, nav pattern), not the artwork. |
| Dark only | Dark and light themes, same personality in both | Your requirement: theme toggle. Default theme: Dark (user can switch or follow the system). |
| Gradient fade on bars | Flat fills | Our rule: no gradients. |
| Cut-out notch on KPI cards | Simple circular arrow button in the corner | Keeps it easy to build and accessible. |

If you submit or publish the project, add a line in your report: "Visual style inspired by a Dribbble dashboard design (credit the designer)". If you ever want an exact copy, ask the designer for permission.

## 1.3 How to keep it from looking AI-generated
- One accent colour, used rarely. Everything else is neutral.
- Consistent spacing on an 8 px grid and one card radius.
- Hierarchy through type size and weight, not through colour or decoration.
- Real data, precise labels, no filler text, no emoji, no glow, no gradients, no purple or blue glass effects, no random icons, no decorative illustrations.
- Fewer, bigger cards with breathing room, instead of many small boxes.
- Details done right: tabular numerals, right-aligned numbers, units, aligned baselines, consistent chart styling.

## 1.4 Practical note on tokens (your budget)
UI first is a fine plan, because the design system is tokenised: changing tokens and shared components changes the whole app at once. Do the stages in order and stop when you run low. After stage 2 the whole app already looks like the new theme; later stages improve each page's layout. Use Sonnet, `/clear` between stages, and keep `docs/UI_STATE.md` as the handoff note.

---

# 2. Tokens

All values are starting points taken by eye from the reference. Claude Code should sample the reference image (see the prompts) and adjust to match, and the contrast tests must pass AA in both themes.

## 2.1 Colour tokens (keep the existing token names so components need few edits)

| Token | Dark | Light | Use |
|---|---|---|---|
| `--canvas` (new) | #0A0B0C | #E9EBE4 | Outer page frame behind the content area |
| `--bg` | #0F1012 | #F3F4EF | App background |
| `--surface` | #17191C | #FFFFFF | Cards |
| `--surface-raised` | #1F2226 | #F8F9F4 | Hover, inner panels, inputs |
| `--border` | #2B2E33 | #DDE0D6 | 1 px borders (no heavy shadows) |
| `--text` | #F3F4F1 | #14160F | Primary text |
| `--text-muted` | #A2A6AB | #53584B | Secondary text, labels |
| `--text-subtle` | #73787E | #82877A | Hints, axis labels |
| `--primary` | #BFE65A | #BFE65A | Accent fill: active nav pill, primary button, focus ring |
| `--primary-hover` | #CDEE78 | #B1DC47 | Hover state |
| `--on-primary` (new) | #11140A | #11140A | Text and icons on accent fill |
| `--accent-text` (new) | #C9EE6E | #4C6B12 | Links and accent-coloured text (must pass AA on its background) |
| `--primary-soft` | #232B14 | #EDF6D3 | Selected row, soft highlight |
| `--success` | #7DBE8A | #3F7F4B | Positive change text and small badges (never as "good" verdict) |
| `--warning` | #E2B25B | #9A6A12 | Warnings, stale data |
| `--danger` | #E1887A | #B04A3C | Negative change text, errors |
| `--info` | #86AEDC | #3F6EA3 | Neutral notices |
| `--highlight` | #6B5B00 | #FFF3C4 | PDF evidence highlight only |

## 2.2 Chart palette (ECharts and any chart)
| Series | Dark | Light |
|---|---|---|
| 1 (lead) | #BFE65A | #8DB52C |
| 2 | #7FA13A | #5E7F20 |
| 3 | #566B27 | #3F5616 |
| 4 | #E9F3C9 | #C9DCA0 |
| 5 | #8A8F94 | #7A7F73 |
| 6 | #86AEDC | #3F6EA3 |

Rules: flat fills, no gradients; always direct labels or a legend with values; never rely on colour alone (position, labels, patterns); a dashed accent reference line is allowed for one benchmark value with a tag; the lead series colour does not imply "good".

## 2.3 Typography
- Font: Inter (already in the project), tabular numerals for all figures.
- Page title 32 px, weight 500; card title 20 px, weight 500; KPI value 32 to 36 px, weight 600; body 15 px; label 13 to 14 px; micro 12 px.
- Sentence case everywhere. No all-caps paragraphs (small caps-style micro labels allowed at 12 px with letter spacing).

## 2.4 Shape, spacing and depth
- Radius: cards 24 px, inner panels 16 px, controls 12 px, pills and chips 999 px, small icon buttons circular.
- Spacing grid 8 px; card padding 24 px; gap between cards 16 to 24 px; content max width 1440 px, side padding 32 px (24 px on tablet).
- Depth: 1 px borders and surface contrast only. No drop shadows except popovers and drawers (one soft shadow level).
- Icons: Lucide, 1.75 px stroke, 20 px; circular icon buttons 40 to 44 px with the surface-raised background.
- Motion: 150 ms fade and slide only, respect reduced motion.

---

# 3. Component specifications

| Component | Specification |
|---|---|
| Top bar | Left: logo pill (rounded container with the RegIntel mark and name). Centre: pill navigation capsule (height 56, radius full, 1 px border, `--surface` background). Right: search icon button, theme toggle, user avatar menu (initials). On tablet the navigation collapses into a scrollable pill row; below 768 px it becomes a menu button. |
| Navigation item | 15 px medium, padding 10 x 20. Active item: `--primary` fill with `--on-primary` text, radius full. Inactive: `--text-muted`, hover `--text`. Focus ring 2 px `--primary` with offset. |
| Customer nav items | Overview, Markets, Company Intelligence, Compare and Ask, Financial Terms, Practice Portfolio |
| Admin shell | Same top bar with an "Administrator" badge, plus a left circular icon rail (44 px buttons, active = accent fill, tooltip labels) for: Overview, Review queue, Ingestion, Coverage, Requests, Data sources and health, Users, Glossary, Unknown terms, Feedback, Usage. Customer pages never contain admin items. |
| KPI card | `--surface`, radius 24, padding 24. Label 14 px muted; value 32 to 36 px semibold; one muted line below ("4.3% from last month" in plain text with a small arrow glyph in text colour, no green or red); a 40 px circular arrow button top right that links to the detail page. |
| Chart card | Title 20 px, a dropdown pill (for range or period) on the right, small segmented toggle chips under the title (selected chip = accent fill), chart below with light grid lines in `--border`, axis labels `--text-subtle`. |
| Donut card | Thick ring, centre label ("Largest sector" and its name), legend on the right with dot, name, value and percentage in aligned columns. |
| List card | Rows with a 40 px circular icon or initials, title and subtitle, date and amount right-aligned (tabular numerals), hairline separators, "View all" link. |
| Progress bar | 8 px track `--surface-raised`, fill `--primary`; the label states the measure, never "On track". |
| Buttons | Primary: accent fill, dark text, radius 12 (or pill in toolbars). Secondary: transparent with 1 px border. Ghost: text only. Danger: muted danger border and text. Min height 40, hit area 44. |
| Segmented control and chips | Pill group in a 1 px bordered container; selected = accent fill with dark text. Used inside cards for small switches (range, view, level). |
| Section tabs (page-level capsule) | The same capsule language as the top navigation, one size down: height 44, radius full, 1 px border, `--surface` background; items 14 px medium, padding 8 x 16; active = accent fill with `--on-primary` text; inactive `--text-muted`; optional small count chip on a tab (for example Orders 12). Sits directly under the page title on the left; page actions (buttons, dropdown pills) sit on the right of the same row. Behaviour: tabs are URL-synced (path segment or `?tab=`), so each tab is deep-linkable and the browser Back button works; the last tab is remembered per page; ARIA tablist with arrow-key navigation (roving tabindex, Home and End); each panel is lazy-loaded. Overflow: more than 6 tabs or not enough width puts the extra tabs in a "More" dropdown pill; on tablet the capsule scrolls horizontally with arrow buttons; below 768 px it becomes a dropdown. Hierarchy rule: at most two capsules are visible at once (the top navigation plus one section-tabs capsule per page). Controls inside cards stay as compact chips or dropdown pills, never another capsule. Tabs only reorganise content that already exists; they must not hide the primary content a beginner needs (for example the AI summary stays on the first tab of Compare). |
| Dropdown pill | Border pill with chevron, 40 px height, opens a card-style menu. |
| Inputs and selects | `--surface-raised` fill, 1 px border, radius 12, 44 px height, accent focus ring. |
| Tables | Transparent on card, sticky header, hairline rows, right-aligned numerals, hover row `--surface-raised`. |
| Badges and status pills | Radius full, tinted background plus text (provenance badges, coverage badges). Provenance badges use neutral tints, not the accent. |
| Drawer, popover, tooltip, toast | `--surface-raised`, 1 px border, radius 16, one soft shadow, accent focus ring. |
| Graph (Cytoscape) | Canvas on `--bg`; nodes as rounded rectangles on `--surface`; primary entity has an accent border and slightly larger size; related companies olive border; people grey border; investors soft blue border; lenders amber border; auditor cream border; always include the type label inside the node so colour is not the only cue; edge labels in pills as now. |
| Empty, loading, error states | Same card shell, skeletons in `--surface-raised`, plain-language message. |

---

# 4. Page templates (mapped to our pages)

| Page | Layout |
|---|---|
| Overview (signed-in home) | Title "Overview" and a plain greeting (no emoji). Row of 4 KPI cards: Nifty 50, Nifty Smallcap 250, Practice portfolio value, Companies with verified filings. Two chart cards: "Market overview" (index chart with range dropdown) and "Sector mix" donut (share of the companies you track, descriptive only). Bottom row: "Continue where you left off" list (last comparison, last company, last chat topic), "Portfolio snapshot" card, "Terms to explore" chips. Data source and as-of line under the title. |
| Markets | KPI row (indices, market status, last data date), sector bars card, movers lists (gainers and decliners with liquidity note), market status strip. |
| Company Intelligence | Header card with company name, CIN and ISIN chips, coverage badge; large graph card (view toggle chips: Standard, Expert); right column facts list card (rows with period, basis, "Inspect evidence"); evidence drawer. |
| Compare and Ask | Picker bar in a card; "At a glance" row of cards; summary card with Simple/Detailed segmented control; comparison table card; Ask panel. |
| Financial Terms | Two-column: left list card (starter questions, history), right chat card with message blocks and example cards. |
| Practice Portfolio | KPI row (value, cash, return since start, invested); equity curve card; allocation donut card; holdings list card; orders list; health and goals cards; replay controls in a toolbar pill. |
| Auth pages | Centred card on the canvas with the logo pill and one accent button. |
| Admin pages | Left icon rail, KPI row, tables in cards; the same components. |

## 4.1 Section tabs per page (the capsule inside each page)

The top capsule navigation moves between modules. Inside a module, a second, smaller capsule switches the sections of that page, as in the reference. The sets below are suggestions: Claude Code maps them onto content that already exists and does not add features. If a tab would be empty, drop it.

| Page | Tabs (first tab opens by default) | Notes |
|---|---|---|
| Overview (home) | none | Dashboard of cards only |
| Markets | Indices, Sectors, Movers | Market status strip stays above the tabs |
| Company Intelligence | Overview, Knowledge graph, Facts and evidence, Ask | Overview = header card, key facts and coverage; Ask only if the filing Q&A is already on this page |
| Compare and Ask | Overview, Full table, Price chart, Ownership, Ask | Overview contains the At a glance cards and the AI summary so beginners see them first; the picker bar stays above the tabs |
| Stock page | Overview, Price and returns, Fundamentals, Ownership, Ask | Same pattern as Compare |
| Financial Terms | Ask, Browse terms | Ask is the chat; Browse is the glossary list |
| Practice Portfolio | Overview, Holdings, Orders, Analytics, Behaviour, Debrief, More | More (dropdown pill) holds Goals and health, Understand your return, Decisions journal, Stress view, Report. Trade is a primary button on the right of the row, not a tab. Replay controls stay in a toolbar above the tabs. |
| Admin: Review queue | Pending, Accepted, Rejected, Conflicts | Counts on the tabs |
| Admin: Ingestion | Upload, Jobs, Requests | |
| Admin: Coverage | By company, By stage | |
| Admin: Data sources | Providers, Refresh runs, AI usage | |
| Admin: Glossary and chatbot (optional merge of four pages) | Terms, Drafts, Unknown terms, Feedback, Usage | If merged, keep redirects from the old routes; otherwise leave the pages separate |

---

# 5. Prompts for Claude Code

## 5.0 Before you start
1. Save the reference image as `design/reference/dribbble-reference.png` (untracked: add `design/reference/` to `.gitignore`; the image belongs to the designer and should not be committed or shared).
2. Make sure `docs/CODE_MAP.md` exists so Claude Code does not re-read the whole repo (ask it to save the earlier report if not).
3. New git branch: `git checkout -b ui-refresh`.
4. Model: Sonnet. Use plan mode for the plan and accept-edits for implementation. `/clear` between stages.
5. Run the app so screenshots can be taken (Docker or local).

## Common rules (paste once per session)

```text
Common rules for the UI refresh:
- This is a presentation-only task. Do not change business logic, API contracts, database, auth behaviour or test expectations, except tests that assert old class names or old labels.
- Read docs/CODE_MAP.md and docs/UI_STATE.md first (create UI_STATE.md if missing) and do not re-explore the repo. Read only the files you need.
- The visual reference is design/reference/dribbble-reference.png. Use it for the visual language only: palette feel, card shapes, pill navigation, circular icon buttons, big numerals, chart style. Do NOT copy its logo, name, avatar, merchant logos, icons as assets, text content or exact layout. Create our own simple RegIntel logo mark as an inline SVG.
- Follow UI_THEME_SPEC_AND_PROMPTS.md sections 1 to 4 exactly: tokens, shapes, components, page templates. Keep existing token NAMES, change values, and add the few new tokens (--canvas, --on-primary, --accent-text, --chart-1 to --chart-6, radius tokens).
- Hard rules: no gradients, no glow, no emoji, no drop shadows on cards, no raw colours outside src/design (the lint test must pass), no green or red used as a judgement, no "On track" or evaluative labels, accent colour only for interactive and brand elements, tabular numerals for figures.
- Both themes (dark default, light, system) and tablet width (1024 and 768) must work; AA contrast; keyboard focus rings; axe clean.
- Keep customer and admin shells separate; admin links never appear in the customer DOM.
- Page sections use the SectionTabs capsule described in sections 3 and 4.1: URL-synced, keyboard accessible, lazy-loaded, at most two capsules visible at once, overflow into a "More" pill, tabs only reorganise existing content (no new features), and the most important content for a beginner stays on the first tab.
- After each stage: run the frontend build and the affected unit and Playwright tests, take screenshots at 1440 and 1024 in dark and light of the pages changed, update docs/DESIGN.md and docs/UI_STATE.md, make one commit, and STOP. Report what changed, test results, anything not verified, and anything you noticed but did not fix. Do not start the next stage.
```

## Stage UI-1: Foundations (tokens, fonts, chart and graph themes)

```text
Stage UI-1: Foundations. Phase A (read-only, short): list the files that define tokens and themes (tokens.ts, index.css, tailwind config, theme.ts, echartsTheme.ts, graphStyle.ts, the contrast test, the raw-colour lint test, the design-system page) and how components consume tokens. View the reference image and write the palette you sample from it (hex values) next to my starting values in section 2 of the spec; propose final values and say where you adjusted. Propose the stage plan in at most 40 lines. Stop and wait for my approval.

Phase B (implement after approval):
1. Replace the dark and light token values (section 2.1), add new tokens, radius and spacing tokens, set the default theme to Dark (Light and System still available, choice persisted).
2. Update Tailwind config and CSS variables so cards use radius 24, controls 12, pills full; remove card shadows; add the chart palette tokens.
3. Update ECharts theme (flat fills, palette from 2.2, dashed reference line style, axis and grid colours, tooltips) and Cytoscape graph style (section 3, graph row) for both themes.
4. Update the contrast test to the new pairs and make it pass AA in both themes.
5. Update /design-system to show swatches, type scale, radii, chart palette and every existing component in both themes.
6. Self-host Inter if it is not already, tabular numerals globally for figures.
Do not restyle pages yet. Report, screenshots of /design-system in both themes, commit, STOP.
```

## Stage UI-2: Shell and shared components (the biggest visible change)

```text
Stage UI-2: Shell and shared components. Phase A (short): list the shell files (CustomerShell, AdminShell, header, nav, ThemeToggle, user menu) and the shared UI components that need restyling, with the files; propose a plan in at most 40 lines, including the new reusable components to add: KpiCard, ChartCard, DonutCard, ListCard, SegmentedControl, DropdownPill, ProgressBar, IconButton (circular), Avatar (initials), LogoMark, and SectionTabs (the page-level capsule: URL-synced via the router, ARIA tablist with arrow keys, count chips, overflow into a "More" dropdown pill, horizontal scroll with arrow buttons on tablet, dropdown below 768 px, lazy-loaded panels, with unit tests for keyboard navigation, URL sync and overflow). Stop and wait for approval.

Phase B (implement):
1. CustomerShell: top bar per section 3 (logo pill, centred pill navigation with the six customer items, search icon button, theme toggle, initials avatar menu). Active item uses the accent fill. Responsive collapse for tablet and mobile. No admin items in the DOM.
2. AdminShell: top bar with the Administrator badge and the left circular icon rail with tooltips (section 3).
3. Restyle all shared components in components/ui to the spec (cards, buttons, chips, segmented controls, dropdown pills, inputs, selects, tabs, tables, badges and status pills, tooltips, popovers, drawers, toasts, skeletons, progress bars). Provenance, coverage and data-freshness badges keep their meaning but use neutral tints.
4. Add the new reusable components listed above with props and states, and show them in /design-system.
5. Update every page minimally so it renders correctly in the new shell and components (spacing, headings), without re-laying out pages yet.
Report, screenshots of the landing, Company, Compare, Terms, Portfolio and one admin page in both themes and at 1440 and 1024, run the build and Playwright, commit, STOP.
```

## Stage UI-3: Overview, Markets, landing and auth pages

```text
Stage UI-3: Overview (signed-in home), Markets, landing (signed out) and auth pages. Plan briefly (max 30 lines) using the page templates in section 4 and wait for approval. Then implement:
1. Overview: title, plain greeting (no emoji), KPI row (Nifty 50, Nifty Smallcap 250, practice portfolio value, companies with verified filings), "Market overview" chart card with range dropdown, "Sector mix" donut card, bottom row cards (continue where you left off, portfolio snapshot, terms to explore). Use only real data from the existing APIs; where data is missing show designed unavailable states, and show the data as-of line and the demo-data notice where relevant.
2. Markets: KPI row, sector bars, movers lists with the liquidity note, market status strip, all with the new cards, organised with SectionTabs (Indices, Sectors, Movers) under the page title.
3. Landing: signed-out hero without gradients or illustrations (title, one sentence, two module cards, sign-in buttons), footer disclaimer.
4. Auth pages: centred card on the canvas.
Each KPI arrow button links to its detail page. Remove all evaluative wording. Screenshots in both themes and widths, tests, commit, STOP.
```

## Stage UI-4: Company Intelligence and Compare

```text
Stage UI-4: Company Intelligence, Stock page and Compare. Plan briefly and wait for approval. Implement per section 4:
1. Company: header card (name, CIN and ISIN chips, coverage badge), graph card with Standard/Expert segmented control and the restyled graph, facts list card with Inspect evidence links, evidence drawer in the new style. Keep graph counts and behaviour exactly as they are. Organise the page with SectionTabs (Overview, Knowledge graph, Facts and evidence, Ask) per section 4.1, mapping existing content only.
2. Compare: SectionTabs (Overview, Full table, Price chart, Ownership, Ask) under the picker bar, with the At a glance cards and the AI summary on the first tab; the Stock page uses the same pattern (Overview, Price and returns, Fundamentals, Ownership, Ask). Picker card, At a glance cards restyled with the chart palette and neutral colours, summary card with Simple and Detailed segmented control, comparison table card (sticky header, right-aligned numerals), source popovers in the new style.
3. Stock page uses the same cards.
Screenshots (both themes, 1440 and 1024), tests, commit, STOP.
```

## Stage UI-5: Financial Terms and Practice Portfolio

```text
Stage UI-5: Financial Terms and Practice Portfolio. Plan briefly and wait for approval. Implement per section 4:
1. Terms: SectionTabs (Ask, Browse terms); the Ask tab is a two-column layout with a list card (starter questions, history) and a chat card; message blocks, example cards, follow-up chips and the "What did the assistant use?" drawer restyled.
2. Portfolio: SectionTabs (Overview, Holdings, Orders, Analytics, Behaviour, Debrief, More with Goals and health, Understand your return, Decisions journal, Stress view, Report), a primary Trade button on the right of the tab row, replay controls in a toolbar above the tabs; Overview tab: KPI row, equity curve card (chart palette, dashed benchmark line), allocation donut card, holdings and orders list cards, health and goals as cards (neutral wording, no "On track"), replay controls in a toolbar pill, order ticket and impact preview restyled, debrief and behaviour tabs restyled. Gains and losses use +/- signs and the muted tokens only.
Screenshots (both themes, 1440 and 1024), tests, commit, STOP.
```

## Stage UI-6: Admin and remaining pages

```text
Stage UI-6: Admin pages and anything not yet restyled (glossary editor, unknown terms, feedback, usage, ingestion, coverage, requests, review queue, data sources and health, users, design-system page, 404 and access-denied pages). Plan briefly and wait for approval, then restyle them with the same components in the AdminShell. The review queue keeps its split view and keyboard shortcuts. Use SectionTabs per section 4.1 for Review (Pending, Accepted, Rejected, Conflicts with counts), Ingestion (Upload, Jobs, Requests), Coverage (By company, By stage) and Data sources (Providers, Refresh runs, AI usage); propose, but do not do without my approval, merging the four glossary and chatbot admin pages into one page with tabs and redirects from the old routes. Screenshots (both themes, 1440 and 1024), tests, commit, STOP.
```

## Stage UI-7: QA and polish

```text
Stage UI-7: QA and polish.
1. Run axe and the contrast test on every page in both themes; fix issues.
2. Check responsive behaviour at 1440, 1024, 768 and 390 for every page: no horizontal scroll except inside tables, nav collapse works, no overlap.
3. Search all source for raw colours, gradients, box-shadows on cards, emoji, "On track" or other evaluative labels, and leftover references to the old navy palette; fix them.
4. Verify keyboard focus order and visible focus rings on the nav, cards with buttons, dropdown pills and dialogs.
5. Update Playwright specs and screenshot baselines; make sure customer DOM has no admin links and admin pages work.
6. Update docs/DESIGN.md (tokens, components, rules), README screenshots section (placeholders only), and docs/UI_STATE.md with what is done.
Report all results and a list of anything not verified. Commit, STOP.
```

---

# 6. Checklist for you after each stage
1. Toggle Dark, Light and System: nothing unreadable, no flash on reload.
2. Look for the lime accent: it should appear only on the active nav pill, primary buttons, focus rings and one chart series.
3. Check for any green or red used as a verdict, any emoji, any gradient, any glow.
4. Resize to 1024 and 768 px.
5. Customer view contains no admin links.
6. Compare a few numbers on screen against the API (the refresh must not change data).

## Retest rows
From REGINTEL_MANUAL_TEST_PLAN.md: UI-01 to UI-16, ROL-04, ROL-08, M1-GRA-01 to M1-GRA-03, M2-CMP-04, M2-GLN-01, M4-UI-02, M4-UI-05, M3-UI-02. Add:

| ID | Pri | Check | Expected |
|---|---|---|---|
| UI-17 | P1 | Accent usage audit | Lime only on active nav, primary buttons, focus rings, one chart series |
| UI-18 | P1 | Top navigation at 1024 and 768 | Pills scroll or collapse, nothing clipped |
| UI-19 | P1 | Dark default on a clean browser profile | Dark applied with no flash; Light and System selectable |
| UI-20 | P1 | Rights check | No FinWise name, logo, avatar, merchant logo or copied text anywhere |
| UI-21 | P0 | Section tabs on Markets, Company, Compare, Terms, Portfolio and the admin pages | Each page shows one capsule under its title; the active tab is accent-filled; reloading keeps the tab; Back and Forward move between tabs; a tab URL opened directly works |
| UI-22 | P1 | Section tabs with the keyboard and a screen reader | Arrow keys move between tabs, Home and End work, Tab moves into the panel, the active tab is announced |
| UI-23 | P1 | Portfolio tabs at 1440, 1024 and 768 px | At 1024 the capsule scrolls or collapses extras into More; at 768 it becomes a dropdown; nothing clipped |
| UI-24 | P1 | No more than two capsules visible at once on any page | Top navigation plus one section capsule only |
| UI-25 | P1 | Compare Overview tab | At a glance cards and the AI summary are visible without opening another tab |

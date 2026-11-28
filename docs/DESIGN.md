# RegIntel Finance: design system

The full specification, including page templates and the staged plan, is in
[UI_THEME_SPEC.md](UI_THEME_SPEC.md). This file records what is implemented. Progress per stage
is in [UI_STATE.md](UI_STATE.md).

Visual style inspired by a Dribbble dashboard design ("FinWise"). Only the visual language is
used: palette feel, shapes, pill navigation. No logo, name, avatar, artwork or text is copied.

## 1. Principles

- One lime accent, used only for interactive and brand elements: the active navigation pill,
  primary buttons, focus rings, selected chips and one chart series. **Accent never means
  "good".**
- No evaluative wording ("On track", "Safe"). Gains and losses use +/- signs and the muted
  semantic colours.
- No gradients, glow, emoji or decorative illustrations. Depth comes from 1 px borders and
  surface contrast; cards have no shadow.
- Hierarchy through type size and weight, on an 8 px spacing grid.
- Tabular numerals for all figures.
- Dark is the default theme. Light and System are selectable, and the choice is saved.

## 2. Where the tokens live

| File | Role |
|---|---|
| `frontend/src/index.css` | CSS variables for both themes (the values the app renders) |
| `frontend/src/design/tokens.ts` | The same values in code, plus chart and graph colours (keep in sync) |
| `frontend/tailwind.config.ts` | Maps variables to classes; corner radius and shadow scales |
| `frontend/src/design/echartsTheme.ts` | Chart theme and the dashed reference-line style |
| `frontend/src/design/graphStyle.ts` | Knowledge-graph node cards and edge styles |
| `frontend/src/design/theme.ts`, `frontend/index.html` | Theme switching; the inline script prevents a flash on load |

## 3. Colour tokens

| Token | Dark | Light | Use |
|---|---|---|---|
| `--canvas` | #0A0B0C | #E9EBE4 | Outer frame |
| `--bg` | #0F1012 | #F3F4EF | App background |
| `--surface` | #17191C | #FFFFFF | Cards |
| `--surface-raised` | #1F2226 | #F8F9F4 | Hover, inner panels, inputs |
| `--border` | #2B2E33 | #DDE0D6 | 1 px borders |
| `--text` | #F3F4F1 | #14160F | Primary text |
| `--text-muted` | #A2A6AB | #53584B | Secondary text, labels |
| `--text-subtle` | #8A8F95 | #6B7064 | Hints, axis labels |
| `--primary` | #BFE65A | #BFE65A | Accent **fill** |
| `--primary-hover` | #CDEE78 | #B1DC47 | Hover |
| `--on-primary` | #11140A | #11140A | Text on the accent fill |
| `--accent-text` | #C9EE6E | #4C6B12 | Accent-coloured **text** and links |
| `--focus-ring` | #BFE65A | #4C6B12 | Keyboard focus |
| `--primary-soft` | #232B14 | #EDF6D3 | Selected row |
| `--success` | #7DBE8A | #377044 | Positive change (not a verdict) |
| `--warning` | #E2B25B | #855C0F | Warnings, stale data |
| `--danger` | #E1887A | #A64535 | Negative change, errors |
| `--info` | #86AEDC | #3A6596 | Neutral notices |
| `--highlight` | #6B5B00 | #FFF3C4 | PDF evidence highlight |

**Changes from the spec values:**
- Dark `--text-subtle` (#73787E) and light `--text-subtle`, success, warning, info and danger
  were adjusted to pass AA.
- Light `--focus-ring` uses the accent-text olive, because lime on white is 1.4:1.

**Accent-coloured text:** the Tailwind class `text-primary` resolves to `--accent-text`, so
components that colour text with the accent stay readable in light mode. `bg-primary`,
`border-primary` and rings keep the lime.

### Chart palette

| Series | Dark | Light |
|---|---|---|
| 1 (lead) | #BFE65A | #6E9220 |
| 2 | #7FA13A | #5E7F20 |
| 3 | #6F8A33 | #3F5616 |
| 4 | #E9F3C9 | #C9DCA0 |
| 5 | #8A8F94 | #7A7F73 |
| 6 | #86AEDC | #3A6596 |

Light series 1 and dark series 3 were adjusted from the spec to reach 3:1 against the card.

**Chart rules:**
- Flat fills only (area fills use a low, flat opacity).
- Label series directly or with a legend.
- At most one dashed accent reference line, with a tag (`referenceLineStyle()`).
- Candle up/down use the muted success/danger tokens.

## 4. Shapes, type and depth

**Radius:**
- Cards 24 px (`rounded-lg`, `rounded-card`)
- Inner panels 16 px (`rounded-md`)
- Controls 12 px (`rounded`)
- Pills and badges full

**Spacing:** 8 px grid. CSS variables in `index.css`, Tailwind names in brackets:
- Card padding 24 px (`p-card`)
- Gaps between cards 16 px and 24 px (`gap-card-gap`, `gap-card-gap-lg`)
- Content max width 1440 px (`max-w-content`)
- Side padding 24 px, 16 px at 1024 px and below (`px-gutter`)
- One page container for the top bar and every page, customer and admin: `w-full max-w-content mx-auto px-gutter`.
  The top bar and the page content therefore share their left and right edges.

**Shadows:**
- `shadow-xs`, `shadow-sm`, `shadow` and `shadow-md` render nothing, so cards are flat.
- `shadow-lg` and above give one soft shadow, for popovers, drawers and dialogs only.

**Type:** Inter, bundled through `@fontsource/inter` (400, 500, 600) with no external font
request.
- Tailwind sizes: `text-xs` 13 px, `text-sm` 14 px, `text-base` 16 px.
- Page title 24 px / 600 (the home hero 40 px)
- Card title 16–20 px / 600
- KPI 32 px / 600, marked `data-kpi`
- Body 13–14 px; nothing visible under 13 px (chart ticks on canvas excepted)
- Navigation 14 px, at most body + 1 px

**Focus and motion:**
- One global `:focus-visible` ring: 2 px `--focus-ring` with a 2 px offset.
- Reduced motion is respected.

**Top bar (max 72 px):** logo pill 48 px, navigation capsule 48 px with 40 px items, icon buttons
and Sign in 40 px. Full labels from 1360 px, short labels from 1100 px, a scrolling capsule with
arrows when the items overflow, a menu button below 768 px. The demo notice shows its text from
1500 px and an icon with a tooltip below that.

**Page proportions:** each main page marks its primary card with `data-primary-card`; it is at
least 560 px high and fills the viewport where the page allows. Cards in one row share a height.

**Graph nodes:**
- Cards 320 × 96 graph units (`NODE_CARD_WIDTH`, `NODE_CARD_HEIGHT` in `graphStyle.ts`), name 16,
  type and role 13; edge labels 13 px. Text is clipped to the card.
- Parallel edges between the same two nodes are merged into one edge with a combined label
  (for example "Promoter / CEO of"); the evidence ids of both are kept.
- Rounded cards on the surface colour.
- The primary entity has an accent border, drawn thicker.
- Borders by type: companies olive, people grey, investors blue, lenders amber, auditors cream.
- Each node shows a plain type label (no emoji), so colour is never the only cue.

## 5. Automated checks

| Test | What it checks |
|---|---|
| `backend/tests/unit/test_token_contrast.py` | Reads `index.css` and checks every text pair at 4.5:1 and graphic pairs (focus ring, chart series) at 3:1, in both themes. 82 checks. |
| `frontend/e2e/proportions.spec.ts` | Six main pages, dark and light, 1440 × 900 at scale 1: top bar ≤ 72 px, top bar edges = content edges (±1 px), no text under 13 px, nav font ≤ body + 1, KPI ≥ 32 px, no horizontal scroll, primary card ≥ 560 px. `npm run verify` runs the build and then these checks. |
| `backend/tests/unit/test_raw_color_lint.py` | No raw hex colours outside `tokens.ts`, `echartsTheme.ts` and `DesignSystem.tsx` |

`/design-system` shows the contrast table, swatches, chart palette, type scale, shapes and
components in the active theme.

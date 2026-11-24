# RegIntel Finance: Design System & Theming Specification (M1.14)

## 1. Design Language Principles (Part A7 & Part B Rule 11)
RegIntel Finance adopts an institutional financial research aesthetic:
- **Restraint**: Zero neon, zero arbitrary gradients, zero decorative glow effects.
- **Predictability**: Deterministic layout structure, uniform spacing, and strict WCAG AA contrast.
- **Documented Tokens**: Every color and visual attribute is derived from semantic CSS variables and design tokens (`src/design/tokens.ts`). No raw hex color literals in UI code.

---

## 2. Semantic Token Palette

### Light Theme (`html[data-theme="light"]`)
| Token | Hex Value | Semantic Usage |
| :--- | :--- | :--- |
| `--bg` | `#FFFFFF` | Application root viewport background |
| `--surface` | `#F7F8FA` | Cards, panels, sidebars, toolbars |
| `--surface-raised` | `#FFFFFF` | Inputs, dropdown menus, modals, active tabs |
| `--border` | `#E4E7EB` | Dividers, bounding frames, table borders |
| `--text` | `#1F2933` | Primary reading text, headers |
| `--text-muted` | `#52606D` | Subtitles, labels, secondary information |
| `--text-subtle` | `#7B8794` | Meta annotations, footnotes |
| `--primary` | `#1F4E79` | Brand primary, selected entities, focus rings |
| `--primary-hover` | `#183D5F` | Primary interactive hover state |
| `--primary-soft` | `#E8EFF6` | Primary badges, active pills |
| `--on-primary` | `#FFFFFF` | Text on filled primary backgrounds |
| `--success` | `#2E7D5B` | Verified facts, green status pills |
| `--success-soft` | `#E6F2EC` | Verified badge backgrounds |
| `--warning` | `#B7791F` | Auto-extracted facts, unverified warnings |
| `--warning-soft` | `#FBF3E2` | Warning banner backgrounds |
| `--danger` | `#B23A48` | Conflicts, rejected facts, errors |
| `--danger-soft` | `#F9E8EA` | Error alerts, conflict indicators |
| `--highlight` | `#FFF3C4` | PDF text citation highlights |
| `--on-highlight` | `#1F2933` | Text on highlighted citations |

### Dark Theme (`html[data-theme="dark"]`)
| Token | Hex Value | Semantic Usage |
| :--- | :--- | :--- |
| `--bg` | `#0F1419` | Application root viewport background |
| `--surface` | `#161B22` | Cards, panels, sidebars, toolbars |
| `--surface-raised` | `#1B222B` | Inputs, dropdown menus, modals, active tabs |
| `--border` | `#2A323C` | Dividers, bounding frames, table borders |
| `--text` | `#E6EAF0` | Primary reading text, headers |
| `--text-muted` | `#9AA5B1` | Subtitles, labels, secondary information |
| `--text-subtle` | `#7B8794` | Meta annotations, footnotes |
| `--primary` | `#6FA3D8` | Brand primary, selected entities, focus rings |
| `--primary-hover` | `#8DB6E2` | Primary interactive hover state |
| `--primary-soft` | `#1B2A3A` | Primary badges, active pills |
| `--on-primary` | `#0F1419` | Text on filled primary backgrounds |
| `--success` | `#5BB98C` | Verified facts, green status pills |
| `--success-soft` | `#14261F` | Verified badge backgrounds |
| `--warning` | `#D9A441` | Auto-extracted facts, unverified warnings |
| `--warning-soft` | `#2B2313` | Warning banner backgrounds |
| `--danger` | `#E07A87` | Conflicts, rejected facts, errors |
| `--danger-soft` | `#2D1A1D` | Error alerts, conflict indicators |
| `--highlight` | `#6B5B00` | PDF text citation highlights |
| `--on-highlight` | `#FFE877` | Text on highlighted citations |

---

## 3. WCAG AA Automated Contrast Verification
Calculated via W3C Relative Luminance Formula:
$$\text{Contrast Ratio} = \frac{L_1 + 0.05}{L_2 + 0.05}$$

| Combination | Mode | Ratio | WCAG AA Status |
| :--- | :--- | :---: | :---: |
| Primary Text on Background (`#E6EAF0` on `#0F1419`) | Dark | **15.33:1** | PASS (Target $\ge 4.5:1$) |
| Primary Text on Surface (`#E6EAF0` on `#161B22`) | Dark | **14.33:1** | PASS |
| Primary Text on Raised Surface (`#E6EAF0` on `#1B222B`) | Dark | **13.27:1** | PASS |
| Muted Text on Surface (`#9AA5B1` on `#161B22`) | Dark | **6.91:1** | PASS |
| Primary on Background (`#6FA3D8` on `#0F1419`) | Dark | **6.97:1** | PASS |
| On-Primary on Primary (`#0F1419` on `#6FA3D8`) | Dark | **6.97:1** | PASS |
| Success on Soft Success (`#5BB98C` on `#14261F`) | Dark | **6.60:1** | PASS |
| Warning on Soft Warning (`#D9A441` on `#2B2313`) | Dark | **6.90:1** | PASS |
| Danger on Soft Danger (`#E07A87` on `#2D1A1D`) | Dark | **5.72:1** | PASS |
| Highlight Text on Highlight (`#FFE877` on `#6B5B00`) | Dark | **5.47:1** | PASS |
| Primary Text on Background (`#1F2933` on `#FFFFFF`) | Light | **14.76:1** | PASS |
| Primary Text on Surface (`#1F2933` on `#F7F8FA`) | Light | **13.89:1** | PASS |
| Muted Text on Background (`#52606D` on `#FFFFFF`) | Light | **6.46:1** | PASS |

---

## 4. Theme Resolution & Zero-Flash Guarantee
1. **Immediate Execution**: An inline script in `index.html` inspects `localStorage.getItem('regintel_theme')` or `window.matchMedia('(prefers-color-scheme: dark)')` before React or CSS loads, immediately writing `data-theme="..."` to `document.documentElement` to eliminate FOUC (flash of unstyled content).
2. **Persistence**: Safe `try/catch` wrapper around `localStorage` prevents sandbox or private browsing crashes.
3. **OS Sync**: When set to `System`, changes to the OS color scheme update the UI in real time via `matchMedia.addEventListener('change')`.
4. **Paper Simulation Preservation**: In regulatory review and document reading modals, the PDF paper canvas intentionally stays paper-white (`bg-white` with dark text) to accurately reflect physical documents, while all surrounding toolbars, headers, and inputs switch to dark tokens.

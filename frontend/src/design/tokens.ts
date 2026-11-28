/**
 * RegIntel Finance design tokens (UI refresh, Stage 1).
 * Values follow docs/UI_THEME_SPEC.md section 2 (adjusted for WCAG AA where noted there)
 * and mirror the CSS variables in src/index.css. Keep the two in sync; the contrast test
 * in backend/tests/unit/test_token_contrast.py checks the CSS values.
 *
 * Rules: one lime accent for interactive and brand elements only; it never means "good".
 * Charts use flat fills; the lead series colour carries no judgement.
 */

export const lightTokens = {
  colors: {
    canvas: '#E9EBE4',
    bg: '#F3F4EF',
    surface: '#FFFFFF',
    surfaceRaised: '#F8F9F4',
    border: '#DDE0D6',
    text: '#14160F',
    textMuted: '#53584B',
    textSubtle: '#6B7064',
    primary: '#BFE65A',
    primaryHover: '#B1DC47',
    primarySoft: '#EDF6D3',
    onPrimary: '#11140A',
    accentText: '#4C6B12',
    focusRing: '#4C6B12',
    success: '#377044',
    successSoft: '#E4F0E6',
    warning: '#855C0F',
    warningSoft: '#F7EEDB',
    danger: '#A64535',
    dangerSoft: '#F8E6E2',
    info: '#3A6596',
    infoSoft: '#E3ECF6',
    highlight: '#FFF3C4',
    onHighlight: '#14160F',
  },
  chart: {
    // Lead series first; olive family, then neutral grey and a soft blue
    palette: ['#6E9220', '#5E7F20', '#3F5616', '#C9DCA0', '#7A7F73', '#3A6596'],
    candle: {
      // Price up/down use the muted semantic tokens, not a verdict
      up: '#377044',
      down: '#A64535',
    },
    reference: '#4C6B12',
    textColor: '#53584B',
    axisLabel: '#6B7064',
    splitLine: '#DDE0D6',
    tooltipBg: '#FFFFFF',
    tooltipBorder: '#DDE0D6',
  },
  graph: {
    canvasBg: '#F3F4EF',
    canvasDot: 'rgba(20, 22, 15, 0.07)',
    primaryBorder: '#6E9220',
    primaryBadge: '#4C6B12',
    personBorder: '#7A7F73',
    personBadge: '#53584B',
    subsidiaryBorder: '#5E7F20',
    subsidiaryBadge: '#3F5616',
    investorBorder: '#3A6596',
    investorBadge: '#3A6596',
    auditorBorder: '#C9B98A',
    auditorBadge: '#6B5A2A',
    lenderBorder: '#B8862B',
    lenderBadge: '#855C0F',
    defaultBorder: '#B5B9AE',
    defaultBadge: '#53584B',
    expanderBorder: '#6E9220',
    expanderBadge: '#4C6B12',
    cardBg: '#FFFFFF',
    cardBgRoot: '#F8F9F4',
    cardText: '#14160F',
    cardSubtext: '#53584B',
    edgeLine: '#C6CABD',
    edgeArrow: '#82877A',
    edgePill: '#FFFFFF',
    edgeBorder: '#DDE0D6',
    edgeText: '#14160F',
    edgeHighlight: '#6E9220',
    edgeHighlightText: '#4C6B12',
  },
  typography: {
    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
  },
} as const;

export const darkTokens = {
  colors: {
    canvas: '#0A0B0C',
    bg: '#0F1012',
    surface: '#17191C',
    surfaceRaised: '#1F2226',
    border: '#2B2E33',
    text: '#F3F4F1',
    textMuted: '#A2A6AB',
    textSubtle: '#8A8F95',
    primary: '#BFE65A',
    primaryHover: '#CDEE78',
    primarySoft: '#232B14',
    onPrimary: '#11140A',
    accentText: '#C9EE6E',
    focusRing: '#BFE65A',
    success: '#7DBE8A',
    successSoft: '#1C2A20',
    warning: '#E2B25B',
    warningSoft: '#2E2614',
    danger: '#E1887A',
    dangerSoft: '#2E1C19',
    info: '#86AEDC',
    infoSoft: '#1A2533',
    highlight: '#6B5B00',
    onHighlight: '#FFE877',
  },
  chart: {
    palette: ['#BFE65A', '#7FA13A', '#6F8A33', '#E9F3C9', '#8A8F94', '#86AEDC'],
    candle: {
      up: '#7DBE8A',
      down: '#E1887A',
    },
    reference: '#BFE65A',
    textColor: '#A2A6AB',
    axisLabel: '#8A8F95',
    splitLine: '#2B2E33',
    tooltipBg: '#1F2226',
    tooltipBorder: '#2B2E33',
  },
  graph: {
    canvasBg: '#0F1012',
    canvasDot: 'rgba(243, 244, 241, 0.07)',
    primaryBorder: '#BFE65A',
    primaryBadge: '#C9EE6E',
    personBorder: '#8A8F94',
    personBadge: '#A2A6AB',
    subsidiaryBorder: '#7FA13A',
    subsidiaryBadge: '#A9C964',
    investorBorder: '#86AEDC',
    investorBadge: '#86AEDC',
    auditorBorder: '#D9CDA8',
    auditorBadge: '#D9CDA8',
    lenderBorder: '#E2B25B',
    lenderBadge: '#E2B25B',
    defaultBorder: '#4A4E54',
    defaultBadge: '#A2A6AB',
    expanderBorder: '#7FA13A',
    expanderBadge: '#C9EE6E',
    cardBg: '#17191C',
    cardBgRoot: '#1F2226',
    cardText: '#F3F4F1',
    cardSubtext: '#A2A6AB',
    edgeLine: '#3A3E44',
    edgeArrow: '#73787E',
    edgePill: '#17191C',
    edgeBorder: '#2B2E33',
    edgeText: '#F3F4F1',
    edgeHighlight: '#BFE65A',
    edgeHighlightText: '#C9EE6E',
  },
  typography: {
    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
  },
} as const;

// Backward-compatible default export (light is the default theme)
export const tokens = lightTokens;

export type DesignTokens = typeof lightTokens;
export type ThemeTokens = typeof lightTokens;

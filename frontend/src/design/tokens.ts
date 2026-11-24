/**
 * RegIntel Finance Design Tokens
 * Single source of truth defined in Part A7 of the Build Guide and M1.14 specification.
 * Supports both Light and Dark semantic token sets.
 */

export const lightTokens = {
  colors: {
    bg: '#FFFFFF',
    surface: '#F7F8FA',
    surfaceRaised: '#FFFFFF',
    border: '#E4E7EB',
    text: '#1F2933',
    textMuted: '#52606D',
    textSubtle: '#7B8794',
    primary: '#1F4E79',
    primaryHover: '#183D5F',
    primarySoft: '#E8EFF6',
    onPrimary: '#FFFFFF',
    success: '#2E7D5B',
    successSoft: '#E6F2EC',
    warning: '#B7791F',
    warningSoft: '#FBF3E2',
    danger: '#B23A48',
    dangerSoft: '#F9E8EA',
    info: '#3B6EA5',
    infoSoft: '#E8F0F8',
    highlight: '#FFF3C4',
    onHighlight: '#1F2933',
  },
  chart: {
    palette: [
      '#2563EB', // 1. Royal Blue
      '#D97706', // 2. Amber / Gold
      '#059669', // 3. Emerald Green
      '#7C3AED', // 4. Violet / Purple
      '#DC2626', // 5. Crimson Red
      '#0891B2', // 6. Deep Cyan
      '#DB2777', // 7. Pink / Magenta
      '#4F46E5', // 8. Indigo
      '#65A30D', // 9. Lime / Olive
      '#EA580C', // 10. Bright Orange
      '#0D9488', // 11. Teal
      '#9333EA', // 12. Electric Purple
    ],
    candle: {
      up: '#059669',
      down: '#DC2626',
    },
    textColor: '#52606D',
    splitLine: '#E4E7EB',
    tooltipBg: '#FFFFFF',
    tooltipBorder: '#E4E7EB',
  },
  graph: {
    canvasBg: '#F8FAFC',
    canvasDot: 'rgba(0, 0, 0, 0.08)',
    primaryBorder: '#6366F1',
    primaryBadge: '#4F46E5',
    personBorder: '#10B981',
    personBadge: '#059669',
    subsidiaryBorder: '#A855F7',
    subsidiaryBadge: '#7C3AED',
    investorBorder: '#06B6D4',
    investorBadge: '#0891B2',
    auditorBorder: '#F59E0B',
    auditorBadge: '#D97706',
    lenderBorder: '#0284C7',
    lenderBadge: '#0369A1',
    defaultBorder: '#64748B',
    defaultBadge: '#475569',
    expanderBorder: '#3B82F6',
    expanderBadge: '#2563EB',
    cardBg: '#FFFFFF',
    cardBgRoot: '#F1F5F9',
    cardText: '#0F172A',
    cardSubtext: '#64748B',
    edgeLine: '#CBD5E1',
    edgeArrow: '#94A3B8',
    edgePill: '#FFFFFF',
    edgeBorder: '#CBD5E1',
    edgeText: '#1E293B',
    edgeHighlight: '#6366F1',
    edgeHighlightText: '#4F46E5',
  },
  typography: {
    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
  },
} as const;

export const darkTokens = {
  colors: {
    bg: '#0F1419',
    surface: '#161B22',
    surfaceRaised: '#1B222B',
    border: '#2A323C',
    text: '#E6EAF0',
    textMuted: '#9AA5B1',
    textSubtle: '#7B8794',
    primary: '#6FA3D8',
    primaryHover: '#8DB6E2',
    primarySoft: '#1B2A3A',
    onPrimary: '#0F1419',
    success: '#5BB98C',
    successSoft: '#14261F',
    warning: '#D9A441',
    warningSoft: '#2B2313',
    danger: '#E07A87',
    dangerSoft: '#2D1A1D',
    info: '#6FA3D8',
    infoSoft: '#1B2A3A',
    highlight: '#6B5B00',
    onHighlight: '#FFE877',
  },
  chart: {
    palette: [
      '#60A5FA', // 1. Sky Blue
      '#FBBF24', // 2. Bright Amber
      '#34D399', // 3. Bright Emerald
      '#A78BFA', // 4. Lavender / Purple
      '#F87171', // 5. Coral Red
      '#38BDF8', // 6. Electric Cyan
      '#F472B6', // 7. Flamingo Pink
      '#818CF8', // 8. Periwinkle Indigo
      '#A3E635', // 9. Bright Lime
      '#FB923C', // 10. Sunset Orange
      '#2DD4BF', // 11. Mint Teal
      '#C084FC', // 12. Orchid Purple
    ],
    candle: {
      up: '#34D399',
      down: '#F87171',
    },
    textColor: '#9AA5B1',
    splitLine: '#2A323C',
    tooltipBg: '#161B22',
    tooltipBorder: '#2A323C',
  },
  graph: {
    canvasBg: '#070B14',
    canvasDot: 'rgba(255, 255, 255, 0.12)',
    primaryBorder: '#6366F1',
    primaryBadge: '#818CF8',
    personBorder: '#10B981',
    personBadge: '#34D399',
    subsidiaryBorder: '#A855F7',
    subsidiaryBadge: '#C084FC',
    investorBorder: '#06B6D4',
    investorBadge: '#22D3EE',
    auditorBorder: '#F59E0B',
    auditorBadge: '#FBBF24',
    lenderBorder: '#38BDF8',
    lenderBadge: '#7DD3FC',
    defaultBorder: '#64748B',
    defaultBadge: '#94A3B8',
    expanderBorder: '#3B82F6',
    expanderBadge: '#60A5FA',
    cardBg: '#0B101D',
    cardBgRoot: '#101626',
    cardText: '#FFFFFF',
    cardSubtext: '#94A3B8',
    edgeLine: '#334155',
    edgeArrow: '#64748B',
    edgePill: '#0B101D',
    edgeBorder: '#27354F',
    edgeText: '#E2E8F0',
    edgeHighlight: '#6366F1',
    edgeHighlightText: '#818CF8',
  },
  typography: {
    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
  },
} as const;

// Backward-compatible default export
export const tokens = lightTokens;

export type DesignTokens = typeof lightTokens;
export type ThemeTokens = typeof lightTokens;

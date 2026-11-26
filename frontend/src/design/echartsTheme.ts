/**
 * ECharts theme for RegIntel Finance (UI refresh, Stage 1; docs/UI_THEME_SPEC.md 2.2).
 * Flat fills, the olive chart palette, light solid grid lines, muted axis labels and one
 * dashed accent reference line style for a single benchmark value. The lead series colour
 * carries no judgement.
 */

import { lightTokens, darkTokens } from './tokens';

type Tokens = typeof lightTokens | typeof darkTokens;

function buildTheme(t: Tokens) {
  const axisLabel = { color: t.chart.axisLabel, fontSize: 12 };
  return {
    color: [...t.chart.palette],
    backgroundColor: 'transparent',
    textStyle: {
      fontFamily: t.typography.fontFamily,
      color: t.colors.textMuted,
    },
    title: {
      textStyle: { color: t.colors.text, fontSize: 16, fontWeight: 500 },
      subtextStyle: { color: t.colors.textMuted, fontSize: 12 },
    },
    line: {
      itemStyle: { borderWidth: 2 },
      lineStyle: { width: 2 },
      symbolSize: 6,
      symbol: 'circle',
      smooth: false,
    },
    bar: {
      // Flat fills, slightly rounded tops, no gradients
      itemStyle: { borderRadius: [4, 4, 0, 0] },
    },
    pie: {
      itemStyle: { borderColor: t.colors.surface, borderWidth: 2 },
    },
    candlestick: {
      itemStyle: {
        color: t.chart.candle.up,
        color0: t.chart.candle.down,
        borderColor: t.chart.candle.up,
        borderColor0: t.chart.candle.down,
      },
    },
    categoryAxis: {
      axisLine: { show: true, lineStyle: { color: t.colors.border } },
      axisTick: { show: false },
      axisLabel,
      splitLine: { show: false },
    },
    valueAxis: {
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel,
      splitLine: { show: true, lineStyle: { color: t.chart.splitLine, type: 'solid' } },
    },
    legend: {
      textStyle: { color: t.colors.textMuted, fontSize: 12 },
      icon: 'circle',
    },
    tooltip: {
      backgroundColor: t.chart.tooltipBg,
      borderColor: t.chart.tooltipBorder,
      borderWidth: 1,
      textStyle: { color: t.colors.text, fontSize: 12 },
      extraCssText: 'border-radius: 16px; box-shadow: 0 8px 24px rgba(0,0,0,0.18);',
    },
  };
}

export const lightEChartsTheme = buildTheme(lightTokens);
export const darkEChartsTheme = buildTheme(darkTokens);

export function getEChartsTheme(theme: 'light' | 'dark' = 'dark') {
  return theme === 'dark' ? darkEChartsTheme : lightEChartsTheme;
}

/** Dashed accent line for one benchmark value, with its tag (use with series.markLine). */
export function referenceLineStyle(theme: 'light' | 'dark' = 'dark') {
  const t = theme === 'dark' ? darkTokens : lightTokens;
  return {
    symbol: 'none',
    lineStyle: { color: t.chart.reference, type: 'dashed' as const, width: 1.5 },
    label: { color: t.colors.text, backgroundColor: t.colors.surfaceRaised, padding: [2, 6], borderRadius: 999 },
  };
}

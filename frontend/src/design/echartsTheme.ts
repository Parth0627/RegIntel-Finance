/**
 * ECharts Theme Configuration for RegIntel Finance (M1.14)
 * Strict adherence to Part A7 categorical palette and muted dark tokens.
 */

import { lightTokens, darkTokens } from './tokens';

export const lightEChartsTheme = {
  color: [...lightTokens.chart.palette],
  backgroundColor: 'transparent',
  textStyle: {
    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
    color: lightTokens.colors.textMuted,
  },
  title: {
    textStyle: {
      color: lightTokens.colors.text,
      fontSize: 14,
      fontWeight: 'bold',
    },
    subtextStyle: {
      color: lightTokens.colors.textMuted,
      fontSize: 12,
    },
  },
  line: {
    itemStyle: {
      borderWidth: 2,
    },
    lineStyle: {
      width: 2,
    },
    symbolSize: 6,
    symbol: 'circle',
    smooth: false,
  },
  categoryAxis: {
    axisLine: {
      show: true,
      lineStyle: {
        color: lightTokens.colors.border,
      },
    },
    axisTick: {
      show: false,
    },
    axisLabel: {
      color: lightTokens.colors.textMuted,
      fontSize: 11,
    },
    splitLine: {
      show: false,
    },
  },
  valueAxis: {
    axisLine: {
      show: false,
    },
    axisTick: {
      show: false,
    },
    axisLabel: {
      color: lightTokens.colors.textMuted,
      fontSize: 11,
    },
    splitLine: {
      show: true,
      lineStyle: {
        color: lightTokens.colors.border,
        type: 'dashed',
      },
    },
  },
  tooltip: {
    backgroundColor: lightTokens.colors.surfaceRaised,
    borderColor: lightTokens.colors.border,
    borderWidth: 1,
    textStyle: {
      color: lightTokens.colors.text,
      fontSize: 12,
    },
    extraCssText: 'border-radius: 4px; box-shadow: 0 2px 4px rgba(0,0,0,0.06);',
  },
};

export const darkEChartsTheme = {
  color: [...darkTokens.chart.palette],
  backgroundColor: 'transparent',
  textStyle: {
    fontFamily: 'Inter, system-ui, -apple-system, sans-serif',
    color: darkTokens.colors.textMuted,
  },
  title: {
    textStyle: {
      color: darkTokens.colors.text,
      fontSize: 14,
      fontWeight: 'bold',
    },
    subtextStyle: {
      color: darkTokens.colors.textMuted,
      fontSize: 12,
    },
  },
  line: {
    itemStyle: {
      borderWidth: 2,
    },
    lineStyle: {
      width: 2,
    },
    symbolSize: 6,
    symbol: 'circle',
    smooth: false,
  },
  categoryAxis: {
    axisLine: {
      show: true,
      lineStyle: {
        color: darkTokens.colors.border,
      },
    },
    axisTick: {
      show: false,
    },
    axisLabel: {
      color: darkTokens.colors.textMuted,
      fontSize: 11,
    },
    splitLine: {
      show: false,
    },
  },
  valueAxis: {
    axisLine: {
      show: false,
    },
    axisTick: {
      show: false,
    },
    axisLabel: {
      color: darkTokens.colors.textMuted,
      fontSize: 11,
    },
    splitLine: {
      show: true,
      lineStyle: {
        color: darkTokens.colors.border,
        type: 'dashed',
      },
    },
  },
  tooltip: {
    backgroundColor: darkTokens.colors.surfaceRaised,
    borderColor: darkTokens.colors.border,
    borderWidth: 1,
    textStyle: {
      color: darkTokens.colors.text,
      fontSize: 12,
    },
    extraCssText: 'border-radius: 4px; box-shadow: 0 4px 12px rgba(0,0,0,0.3);',
  },
};

export function getEChartsTheme(theme: 'light' | 'dark' = 'light') {
  return theme === 'dark' ? darkEChartsTheme : lightEChartsTheme;
}

import React, { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts';
import { Table, LineChart, AlertCircle, HelpCircle } from 'lucide-react';
import { PortfolioAnalytics } from '../../api/portfolioApi';
import { apiClient } from '../../api/client';
import { useTheme } from '../../design/theme';
import { lightTokens, darkTokens } from '../../design/tokens';

interface AnalyticsTabProps {
  analytics: PortfolioAnalytics | null;
  onOpenExplain: (termId: string, title?: string) => void;
}

export const AnalyticsTab: React.FC<AnalyticsTabProps> = ({ analytics, onOpenExplain }) => {
  const { resolvedTheme } = useTheme();
  const currentTokens = (resolvedTheme === 'dark' ? darkTokens : lightTokens).colors;

  const [showTableView, setShowTableView] = useState(false);
  const chartRef = useRef<HTMLDivElement>(null);
  const chartInstance = useRef<echarts.ECharts | null>(null);

  const allocationChartRef = useRef<HTMLDivElement>(null);

  // Sector of each stock, from the instruments list (shared sector groups)
  const [sectorBySymbol, setSectorBySymbol] = useState<Record<string, string>>({});
  useEffect(() => {
    let alive = true;
    apiClient
      .searchInstruments({ limit: 200 })
      .then((res) => {
        if (!alive || !Array.isArray(res.data)) return;
        const map: Record<string, string> = {};
        res.data.forEach((i) => {
          map[i.symbol.toUpperCase()] = i.sector_group || i.sector || 'Other';
        });
        setSectorBySymbol(map);
      })
      .catch(() => undefined);
    return () => {
      alive = false;
    };
  }, []);

  // Money by sector: equities grouped by sector, plus cash that is not invested
  const sectorBreakdown = React.useMemo(() => {
    const rows = new Map<string, { name: string; value: number; pct: number; symbols: string[]; isCash: boolean }>();
    (analytics?.allocation || []).forEach((item: any) => {
      const isCash = item.asset_type === 'CASH';
      const symbol = String(item.asset_name || item.symbol || '').toUpperCase();
      const name = isCash ? 'Cash (not invested)' : sectorBySymbol[symbol] || 'Other';
      const row = rows.get(name) || { name, value: 0, pct: 0, symbols: [], isCash };
      row.value += Number(item.market_value) || 0;
      row.pct += Number(item.weight_pct) || 0;
      if (!isCash && symbol) row.symbols.push(symbol);
      rows.set(name, row);
    });
    return [...rows.values()]
      .map((r) => ({ ...r, pct: Math.round(r.pct * 100) / 100 }))
      .sort((a, b) => Number(a.isCash) - Number(b.isCash) || b.pct - a.pct);
  }, [analytics?.allocation, sectorBySymbol]);
  const allocationChartInstance = useRef<echarts.ECharts | null>(null);

  // Initialize or update Equity Curve Chart
  useEffect(() => {
    if (!chartRef.current || !analytics?.equity_curve || showTableView) return;

    if (!chartInstance.current) {
      chartInstance.current = echarts.init(chartRef.current);
    }
    const chart = chartInstance.current;

    const dates = analytics.equity_curve.map((pt) => pt.date);
    const equities = analytics.equity_curve.map((pt) => Number(pt.equity));
    const cashLevels = analytics.equity_curve.map((pt) => Number(pt.cash));

    const option: echarts.EChartsOption = {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        backgroundColor: currentTokens.surfaceRaised,
        borderColor: currentTokens.border,
        textStyle: { color: currentTokens.text, fontSize: 11 },
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return '';
          const p0 = params[0];
          const dateStr = p0.axisValue;
          const eqVal = p0.data;
          const pt = analytics.equity_curve.find((c) => c.date === dateStr);
          return `
            <div style="font-family: inherit; font-size: 11px; padding: 2px;">
              <div style="font-weight: 600; margin-bottom: 4px; border-bottom: 1px solid ${currentTokens.border}; padding-bottom: 2px;">
                Quote Date: ${dateStr}
              </div>
              <div style="display: flex; justify-content: space-between; gap: 12px;">
                <span style="color: ${currentTokens.textMuted};">Total Equity:</span>
                <span style="font-family: monospace; font-weight: 600;">₹${Number(eqVal).toLocaleString('en-IN', { minimumFractionDigits: 2 })}</span>
              </div>
              <div style="display: flex; justify-content: space-between; gap: 12px;">
                <span style="color: ${currentTokens.textMuted};">Available Cash:</span>
                <span style="font-family: monospace;">₹${Number(pt?.cash || 0).toLocaleString('en-IN', { minimumFractionDigits: 2 })}</span>
              </div>
              <div style="display: flex; justify-content: space-between; gap: 12px;">
                <span style="color: ${currentTokens.textMuted};">Peak Drawdown:</span>
                <span style="font-family: monospace; color: ${Number(pt?.drawdown_pct || 0) > 0 ? currentTokens.danger : currentTokens.text};">
                  ${Number(pt?.drawdown_pct || 0).toFixed(2)}%
                </span>
              </div>
            </div>
          `;
        },
      },
      legend: {
        data: ['Total Equity', 'Cash Reserve'],
        textStyle: { color: currentTokens.textMuted, fontSize: 11 },
        top: 0,
        right: 10,
      },
      grid: {
        top: 36,
        left: 55,
        right: 25,
        bottom: 30,
      },
      xAxis: {
        type: 'category',
        data: dates,
        axisLine: { lineStyle: { color: currentTokens.border } },
        axisLabel: { color: currentTokens.textSubtle, fontSize: 10 },
      },
      yAxis: {
        type: 'value',
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: currentTokens.border, type: 'dashed' } },
        axisLabel: {
          color: currentTokens.textSubtle,
          fontSize: 10,
          formatter: (v: number) => `₹${(v / 100000).toFixed(1)}L`,
        },
      },
      series: [
        {
          name: 'Total Equity',
          type: 'line',
          data: equities,
          smooth: true,
          showSymbol: dates.length <= 15,
          lineStyle: { color: currentTokens.primary, width: 2 },
          itemStyle: { color: currentTokens.primary },
          // Flat fill, no gradient (docs/UI_THEME_SPEC.md 2.2)
          areaStyle: { color: currentTokens.primary, opacity: 0.08 },
        },
        {
          name: 'Cash Reserve',
          type: 'line',
          data: cashLevels,
          smooth: true,
          showSymbol: false,
          lineStyle: { color: currentTokens.textSubtle, width: 1.5, type: 'dashed' },
          itemStyle: { color: currentTokens.textSubtle },
        },
      ],
    };

    chart.setOption(option);

    const handleResize = () => chart.resize();
    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
    };
  }, [analytics?.equity_curve, currentTokens, showTableView]);

  // Initialize or update Allocation Donut Chart
  useEffect(() => {
    if (!allocationChartRef.current || sectorBreakdown.length === 0) return;

    if (!allocationChartInstance.current) {
      allocationChartInstance.current = echarts.init(allocationChartRef.current);
    }
    const chart = allocationChartInstance.current;

    const palette = (resolvedTheme === 'dark' ? darkTokens : lightTokens).chart.palette;
    const data = sectorBreakdown.map((row, i) => ({
      name: row.name,
      value: row.pct,
      marketValue: row.value,
      symbols: row.symbols,
      itemStyle: { color: row.isCash ? currentTokens.border : palette[[0, 5, 3, 4, 2, 1][i % 6] % palette.length] },
    }));

    const option: echarts.EChartsOption = {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'item',
        backgroundColor: currentTokens.surfaceRaised,
        borderColor: currentTokens.border,
        textStyle: { color: currentTokens.text, fontSize: 11 },
        formatter: (params: any) => `
          <div style="font-size: 11px; padding: 2px;">
            <div style="font-weight: 600; margin-bottom: 2px;">${params.name}</div>
            <div>${params.value}% of your money</div>
            ${params.data.symbols?.length ? `<div style="color: ${currentTokens.textMuted};">${params.data.symbols.join(', ')}</div>` : ''}
            <div style="display: flex; justify-content: space-between; gap: 10px;">
              <span style="color: ${currentTokens.textMuted};">Value:</span>
              <span style="font-family: monospace;">₹${Number(params.data.marketValue).toLocaleString('en-IN', { minimumFractionDigits: 2 })}</span>
            </div>
          </div>
        `,
      },
      series: [
        {
          type: 'pie',
          radius: ['52%', '78%'],
          avoidLabelOverlap: false,
          itemStyle: {
            borderRadius: 4,
            borderColor: currentTokens.surface,
            borderWidth: 2,
          },
          label: { show: false },
          data,
        },
      ],
    };

    chart.setOption(option);
    const handleResize = () => chart.resize();
    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
    };
  }, [sectorBreakdown, currentTokens, resolvedTheme]);

  const volatility = analytics?.annualized_volatility;
  const isVolAvailable = volatility?.status === 'AVAILABLE' && volatility.value !== null;

  return (
    <div className="space-y-5">
      {/* Risk & Performance Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* Volatility Card */}
        <div className="p-4 rounded-lg bg-surface border border-border space-y-2">
          <div className="flex items-center justify-between text-xs text-text-subtle">
            <span className="font-medium text-text">Annualized Volatility</span>
            <button
              onClick={() => onOpenExplain('volatility', 'Annualized Daily Volatility')}
              className="text-text-subtle hover:text-primary transition-colors"
              title="Explain volatility formula and requirements"
            >
              <HelpCircle className="w-3.5 h-3.5" />
            </button>
          </div>
          {isVolAvailable ? (
            <div>
              <div className="text-xl font-semibold font-mono text-text">
                {Number(volatility.value).toFixed(2)}%
              </div>
              <div className="text-[13px] text-text-muted mt-1">
                Sample standard deviation annualized across 252 trading days
              </div>
            </div>
          ) : (
            <div className="space-y-1">
              <span className="inline-block px-2 py-0.5 rounded text-[13px] font-mono bg-surface-raised border border-border text-text-subtle font-medium">
                UNAVAILABLE
              </span>
              <p className="text-[13px] text-text-muted leading-tight">
                {volatility?.reason || 'Requires at least 3 daily return observations to compute.'}
              </p>
            </div>
          )}
        </div>

        {/* Maximum Drawdown Card */}
        <div className="p-4 rounded-lg bg-surface border border-border space-y-2">
          <div className="flex items-center justify-between text-xs text-text-subtle">
            <span className="font-medium text-text">Maximum Drawdown</span>
            <button
              onClick={() => onOpenExplain('drawdown', 'Maximum Peak-to-Trough Drawdown')}
              className="text-text-subtle hover:text-primary transition-colors"
              title="Explain maximum drawdown calculation"
            >
              <HelpCircle className="w-3.5 h-3.5" />
            </button>
          </div>
          <div>
            <div className="text-xl font-semibold font-mono text-text">
              {Number(analytics?.max_drawdown_pct || 0).toFixed(2)}%
            </div>
            <div className="text-[13px] text-text-muted mt-1">
              Largest historical peak-to-trough decline in simulated equity
            </div>
          </div>
        </div>

        {/* Invested vs Cash Split */}
        <div className="p-4 rounded-lg bg-surface border border-border space-y-2">
          <div className="flex items-center justify-between text-xs text-text-subtle">
            <span className="font-medium text-text">Asset Allocation</span>
            <button
              onClick={() => onOpenExplain('cash-allocation', 'Cash vs Equity Allocation')}
              className="text-text-subtle hover:text-primary transition-colors"
              title="Explain cash drag and position allocation"
            >
              <HelpCircle className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="flex items-baseline space-x-2">
            <div className="text-xl font-semibold font-mono text-text">
              ₹{Number(analytics?.invested_value || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })}
            </div>
            <span className="text-xs text-text-subtle">in equities</span>
          </div>
          <div className="text-[13px] text-text-muted">
            ₹{Number(analytics?.current_cash || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 })} unallocated cash
          </div>
        </div>
      </div>

      {/* Warnings Banner if any */}
      {analytics?.warnings && analytics.warnings.length > 0 && (
        <div className="p-3 rounded-lg bg-warning-soft border border-warning/20 text-warning text-xs flex items-start space-x-2">
          <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <strong className="block">Analytics Disclosures:</strong>
            {analytics.warnings.map((w, idx) => (
              <p key={idx} className="text-[13px]">{w}</p>
            ))}
          </div>
        </div>
      )}

      {/* Charts Section: Equity Curve & Allocation Donut */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Equity Curve (2 cols on large) */}
        <div className="lg:col-span-2 bg-surface border border-border rounded-lg p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <div>
              <h3 className="text-sm font-semibold text-text">Equity Valuation Curve</h3>
              <p className="text-[13px] text-text-muted">
                Dated daily mark-to-market trajectory (M4.3 deterministic series)
              </p>
            </div>
            <button
              onClick={() => setShowTableView(!showTableView)}
              className="px-2.5 py-1 rounded border border-border bg-surface-raised hover:bg-surface text-text text-xs flex items-center space-x-1.5 transition-colors font-medium"
            >
              {showTableView ? (
                <>
                  <LineChart className="w-3.5 h-3.5 text-primary" />
                  <span>Show Chart</span>
                </>
              ) : (
                <>
                  <Table className="w-3.5 h-3.5 text-primary" />
                  <span>Table View</span>
                </>
              )}
            </button>
          </div>

          {showTableView ? (
            <div className="max-h-[300px] overflow-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-border text-text-muted text-[13px] bg-surface-raised">
                    <th scope="col" className="px-3 py-2 font-medium">Quote Date</th>
                    <th scope="col" className="px-3 py-2 font-medium text-right">Total Equity</th>
                    <th scope="col" className="px-3 py-2 font-medium text-right">Cash</th>
                    <th scope="col" className="px-3 py-2 font-medium text-right">Invested</th>
                    <th scope="col" className="px-3 py-2 font-medium text-right">Daily Return</th>
                    <th scope="col" className="px-3 py-2 font-medium text-right">Drawdown</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border font-mono">
                  {analytics?.equity_curve.map((pt) => (
                    <tr key={pt.date} className="hover:bg-surface-raised transition-colors">
                      <td className="px-3 py-2 text-text font-sans">{pt.date}</td>
                      <td className="px-3 py-2 text-right font-medium text-text">
                        ₹{Number(pt.equity).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>
                      <td className="px-3 py-2 text-right text-text-muted">
                        ₹{Number(pt.cash).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>
                      <td className="px-3 py-2 text-right text-text-muted">
                        ₹{Number(pt.invested_value).toLocaleString('en-IN', { minimumFractionDigits: 2 })}
                      </td>
                      <td className="px-3 py-2 text-right">
                        {pt.daily_return_pct !== null ? (
                          <span className={Number(pt.daily_return_pct) >= 0 ? 'text-success' : 'text-danger'}>
                            {Number(pt.daily_return_pct) >= 0 ? '+' : ''}{Number(pt.daily_return_pct).toFixed(2)}%
                          </span>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="px-3 py-2 text-right text-text-subtle">
                        {Number(pt.drawdown_pct).toFixed(2)}%
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div ref={chartRef} className="w-full h-[300px]" />
          )}
        </div>

        {/* Allocation Donut (1 col) */}
        <div className="bg-surface border border-border rounded-lg p-5 shadow-sm space-y-3">
          <div className="pb-2 border-b border-border">
            <h3 className="text-sm font-semibold text-text">Where your money is</h3>
            <p className="text-[13px] text-text-muted">
              Share of your portfolio in each sector, and the cash not yet invested
            </p>
          </div>
          <div ref={allocationChartRef} className="w-full h-[220px]" />
          <ul className="space-y-2" data-testid="sector-breakdown">
            {sectorBreakdown.map((row, i) => {
              const palette = (resolvedTheme === 'dark' ? darkTokens : lightTokens).chart.palette;
              return (
                <li key={row.name} className="flex items-start gap-2 text-sm">
                  <span
                    className="mt-1.5 w-2.5 h-2.5 rounded-full shrink-0"
                    style={{ background: row.isCash ? currentTokens.border : palette[[0, 5, 3, 4, 2, 1][i % 6] % palette.length] }}
                    aria-hidden="true"
                  />
                  <span className="text-text-muted">
                    <span className="font-semibold text-text tabular-nums">{row.pct.toFixed(1)}%</span>
                    {row.isCash ? ' of your money is still cash, not invested' : ` of your money is in ${row.name}`}
                    {row.symbols.length > 0 && <span className="text-text-subtle"> ({row.symbols.join(', ')})</span>}
                  </span>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
    </div>
  );
};

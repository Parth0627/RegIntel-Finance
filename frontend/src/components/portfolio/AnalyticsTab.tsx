import React, { useEffect, useRef, useState } from 'react';
import * as echarts from 'echarts';
import { Table, LineChart, AlertCircle, HelpCircle } from 'lucide-react';
import { PortfolioAnalytics } from '../../api/portfolioApi';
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
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: `${currentTokens.primary}25` },
              { offset: 1, color: `${currentTokens.primary}00` },
            ]),
          },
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
    if (!allocationChartRef.current || !analytics?.allocation) return;

    if (!allocationChartInstance.current) {
      allocationChartInstance.current = echarts.init(allocationChartRef.current);
    }
    const chart = allocationChartInstance.current;

    const data = analytics.allocation.map((item) => ({
      name: item.asset_type === 'CASH' ? 'Cash' : item.symbol,
      value: Number(item.weight_pct),
      marketValue: Number(item.market_value),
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
            <div style="display: flex; justify-content: space-between; gap: 10px;">
              <span style="color: ${currentTokens.textMuted};">Weight:</span>
              <span style="font-family: monospace; font-weight: 600;">${params.value}%</span>
            </div>
            <div style="display: flex; justify-content: space-between; gap: 10px;">
              <span style="color: ${currentTokens.textMuted};">Market Value:</span>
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
          label: {
            show: true,
            position: 'outside',
            formatter: '{b}: {c}%',
            fontSize: 10,
            color: currentTokens.textMuted,
          },
          labelLine: {
            lineStyle: { color: currentTokens.border },
            smooth: 0.2,
            length: 8,
            length2: 12,
          },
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
  }, [analytics?.allocation, currentTokens]);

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
              <div className="text-[11px] text-text-muted mt-1">
                Sample standard deviation annualized across 252 trading days
              </div>
            </div>
          ) : (
            <div className="space-y-1">
              <span className="inline-block px-2 py-0.5 rounded text-[10px] font-mono bg-surface-raised border border-border text-text-subtle font-medium">
                UNAVAILABLE
              </span>
              <p className="text-[11px] text-text-muted leading-tight">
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
            <div className="text-[11px] text-text-muted mt-1">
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
          <div className="text-[11px] text-text-muted">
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
              <p key={idx} className="text-[11px]">{w}</p>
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
              <p className="text-[11px] text-text-muted">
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
                  <tr className="border-b border-border text-text-muted text-[11px] bg-surface-raised">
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
            <h3 className="text-sm font-semibold text-text">Portfolio Breakdown</h3>
            <p className="text-[11px] text-text-muted">
              Allocation weights summing strictly to 100%
            </p>
          </div>
          <div ref={allocationChartRef} className="w-full h-[300px]" />
        </div>
      </div>
    </div>
  );
};

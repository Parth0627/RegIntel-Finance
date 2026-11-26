import React, { useState, useEffect, useRef, useMemo } from 'react';
import * as echarts from 'echarts';
import {
  Activity,
  TrendingUp,
  TrendingDown,
  BarChart3,
  Table as TableIcon,
  Info,
  Clock,
  ShieldAlert,
  Filter,
  Layers,
  ChevronRight,
  RotateCcw,
  FileCheck,
} from 'lucide-react';
import { useTheme } from '../design/theme';
import { lightTokens, darkTokens } from '../design/tokens';
import {
  apiClient,
  IndexOverview,
  MarketStatus,
  SectorPerformance,
  StockMover,
  InstrumentItem,
} from '../api/client';
import { FreshnessBar } from '../components/domain/FreshnessBar';
import { MarketFooter } from '../components/domain/MarketFooter';
import { OTHER_SECTOR_GROUP, presentSectorGroups } from '../config/sectorGroups';

interface MarketsPageProps {
  onNavigate: (path: string) => void;
}

const toNum = (val: any, fallback = 0): number => {
  if (val === null || val === undefined) return fallback;
  const parsed = typeof val === 'number' ? val : parseFloat(String(val));
  return isNaN(parsed) ? fallback : parsed;
};

export const MarketsPage: React.FC<MarketsPageProps> = ({ onNavigate }) => {
  const { resolvedTheme } = useTheme();
  const isDark = resolvedTheme === 'dark';

  // Filters & State
  const [universe, setUniverse] = useState<string>('nifty500');
  const [windowPeriod, setWindowPeriod] = useState<string>('1D');
  const [sectorView, setSectorView] = useState<'chart' | 'table'>('chart');

  const universeLabels: Record<string, string> = {
    nifty500: 'Nifty 500',
    midcap150: 'Midcap 150',
    smallcap250: 'Smallcap 250',
    microcap250: 'Microcap 250',
  };
  const currentUniverseLabel = universeLabels[universe] || 'Market';

  // API Data
  const [marketStatus, setMarketStatus] = useState<MarketStatus | null>(null);
  const [indices, setIndices] = useState<IndexOverview[]>([]);
  const [sectors, setSectors] = useState<SectorPerformance[]>([]);
  const [gainers, setGainers] = useState<StockMover[]>([]);
  const [decliners, setDecliners] = useState<StockMover[]>([]);
  const [liquidityNote, setLiquidityNote] = useState<string>('');
  const [instruments, setInstruments] = useState<InstrumentItem[]>([]);

  // Browse by Sector/Size state
  const [selectedBrowseSector, setSelectedBrowseSector] = useState<string>('All');
  const [selectedBrowseBucket, setSelectedBrowseBucket] = useState<string>('ALL');
  const [filingOnly, setFilingOnly] = useState<boolean>(false);

  // Loading & Error
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // ECharts container ref
  const chartRef = useRef<HTMLDivElement>(null);
  const chartInstance = useRef<echarts.ECharts | null>(null);

  // Fetch initial and changed market data
  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [overviewRes, sectorsRes, moversRes, instRes] = await Promise.all([
        apiClient.getMarketOverview(),
        apiClient.getMarketSectors(universe, windowPeriod),
        apiClient.getMarketMovers(universe, windowPeriod),
        apiClient.searchInstruments({ limit: 200 }),
      ]);

      if (overviewRes.data) {
        setMarketStatus(overviewRes.data.market_status);
        setIndices(overviewRes.data.indices);
      }
      if (sectorsRes.data) {
        setSectors(sectorsRes.data.sectors);
      }
      if (moversRes.data) {
        setGainers(moversRes.data.gainers);
        setDecliners(moversRes.data.decliners);
        setLiquidityNote(moversRes.data.liquidity_filter_note);
      }
      if (instRes.data) {
        setInstruments(instRes.data);
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to load market dashboard data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [universe, windowPeriod]);

  // Render ECharts Sector Horizontal Bar Chart
  useEffect(() => {
    if (sectorView !== 'chart' || !chartRef.current || sectors.length === 0) return;

    if (!chartInstance.current) {
      chartInstance.current = echarts.init(chartRef.current);
    }

    const chart = chartInstance.current;
    // Sort sectors ascending for bottom-to-top rendering in horizontal bar
    const sorted = [...sectors].reverse();
    const sectorNames = sorted.map((s) => s.sector);
    const medianReturns = sorted.map((s) => toNum(s.median_return));

    const activeTokens = isDark ? darkTokens : lightTokens;
    const textColor = activeTokens.colors.textMuted;
    const axisLineColor = activeTokens.colors.border;
    const splitLineColor = activeTokens.chart.splitLine;

    const option: echarts.EChartsOption = {
      backgroundColor: 'transparent',
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'shadow' },
        backgroundColor: activeTokens.chart.tooltipBg,
        borderColor: activeTokens.chart.tooltipBorder,
        textStyle: { color: activeTokens.colors.text, fontSize: 12 },
        formatter: (params: any) => {
          const item = params[0];
          const sec = sorted[item.dataIndex];
          if (!sec) return '';
          const med = toNum(sec.median_return);
          return `
            <div style="font-weight: 600; margin-bottom: 4px;">${sec.sector}</div>
            <div>Median Return: <b>${med >= 0 ? '+' : ''}${med.toFixed(2)}%</b></div>
            <div>Constituents: <b>${sec.constituent_count}</b></div>
            <div>Advance / Decline: <span style="color:${activeTokens.colors.success}">${sec.positive_count}</span> / <span style="color:${activeTokens.colors.danger}">${sec.negative_count}</span></div>
          `;
        },
      },
      grid: {
        top: 20,
        right: 40,
        bottom: 20,
        left: 140,
        containLabel: false,
      },
      xAxis: {
        type: 'value',
        axisLabel: {
          color: textColor,
          fontSize: 11,
          formatter: '{value}%',
        },
        splitLine: {
          lineStyle: { color: splitLineColor, type: 'dashed' },
        },
        axisLine: { lineStyle: { color: axisLineColor } },
      },
      yAxis: {
        type: 'category',
        data: sectorNames,
        axisLabel: {
          color: textColor,
          fontSize: 11,
          width: 130,
          overflow: 'truncate',
        },
        axisLine: { lineStyle: { color: axisLineColor } },
        axisTick: { show: false },
      },
      series: [
        {
          name: 'Median Return',
          type: 'bar',
          data: medianReturns,
          barMaxWidth: 18,
          itemStyle: {
            color: (params: any) => {
              const val = params.value as number;
              return val >= 0
                ? activeTokens.colors.primary
                : activeTokens.colors.danger;
            },
            borderRadius: [0, 4, 4, 0],
          },
          label: {
            show: true,
            position: 'right',
            color: textColor,
            fontSize: 10,
            formatter: (params: any) => {
              const val = params.value as number;
              return `${val >= 0 ? '+' : ''}${val.toFixed(2)}%`;
            },
          },
        },
      ],
    };

    chart.setOption(option);

    const handleResize = () => chart.resize();
    window.addEventListener('resize', handleResize);
    return () => {
      window.removeEventListener('resize', handleResize);
      chart.dispose();
      chartInstance.current = null;
    };
  }, [sectorView, sectors, isDark]);

  // Browse by Sector and Size: listed stocks only (index rows such as NIFTY 50 are left out)
  const stocks = useMemo(
    () =>
      (Array.isArray(instruments) ? instruments : []).filter(
        (inst) => inst && !inst.symbol.toUpperCase().startsWith('NIFTY'),
      ),
    [instruments],
  );

  const groupOf = (inst: InstrumentItem) => inst.sector_group || inst.sector || OTHER_SECTOR_GROUP;

  // Sector dropdown uses the shared sector groups present in the data
  const uniqueSectors = useMemo(() => presentSectorGroups(stocks, groupOf), [stocks]);

  const filingCount = useMemo(() => stocks.filter((s) => s.has_filing_data).length, [stocks]);

  const filteredInstruments = useMemo(() => {
    return stocks.filter((inst) => {
      const matchSector = selectedBrowseSector === 'All' || groupOf(inst) === selectedBrowseSector;
      const matchBucket = selectedBrowseBucket === 'ALL' || inst.size_bucket === selectedBrowseBucket;
      const matchFiling = !filingOnly || !!inst.has_filing_data;
      return matchSector && matchBucket && matchFiling;
    });
  }, [stocks, selectedBrowseSector, selectedBrowseBucket, filingOnly]);

  // Compare covers the 33-company demo set (stocks with verified filing data)
  const inDemoSet = (symbol: string) => !!stocks.find((s) => s.symbol === symbol)?.has_filing_data;

  // Up to 2 peers from the same sector group within the demo set, same size first
  const peersFor = (symbol: string): InstrumentItem[] => {
    const self = stocks.find((s) => s.symbol === symbol);
    if (!self) return [];
    const group = groupOf(self);
    if (group === OTHER_SECTOR_GROUP) return [];
    return stocks
      .filter((s) => s.symbol !== symbol && s.has_filing_data && groupOf(s) === group)
      .sort(
        (a, b) =>
          Number(b.size_bucket === self.size_bucket) - Number(a.size_bucket === self.size_bucket) ||
          Number(!!b.has_filing_data) - Number(!!a.has_filing_data) ||
          a.symbol.localeCompare(b.symbol),
      )
      .slice(0, 2);
  };

  const compareWithPeers = (symbol: string) => {
    const ids = [symbol, ...peersFor(symbol).map((p) => p.symbol)];
    onNavigate(`/compare?ids=${ids.map(encodeURIComponent).join(',')}`);
  };

  const compareTitle = (symbol: string) => {
    const peers = peersFor(symbol);
    return peers.length
      ? `Compare with sector peers: ${peers.map((p) => p.symbol).join(', ')}`
      : 'Open in Stock Comparison';
  };

  return (
    <div className="w-full max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-8">
      {/* Top Breadcrumb & Freshness Bar */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center space-x-2 text-xs text-text-muted">
            <span className="cursor-pointer hover:underline" onClick={() => onNavigate('/')}>
              Home
            </span>
            <ChevronRight className="w-3.5 h-3.5" />
            <span className="font-semibold text-text">Markets Dashboard</span>
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-text mt-1">
            Indian Equity Markets Overview
          </h1>
          <p className="text-xs text-text-muted mt-0.5">
            Computed strictly from stored regulatory database records with liquidity screening and zero forward predictions.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          {marketStatus && (
            <div
              className={`flex items-center space-x-1.5 px-3 py-1.5 rounded-full text-xs font-medium border ${
                marketStatus.is_open
                  ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/30'
                  : 'bg-surface border-border text-text-muted'
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  marketStatus.is_open ? 'bg-emerald-500 animate-pulse' : 'bg-text-subtle'
                }`}
              />
              <span>{marketStatus.status_text}</span>
            </div>
          )}
          <button
            onClick={fetchData}
            title="Refresh market metrics"
            className="p-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-text-muted hover:text-text transition-colors"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <FreshnessBar />

      {error && (
        <div className="p-4 rounded border border-danger/30 bg-danger-soft text-danger text-xs flex items-center space-x-2">
          <ShieldAlert className="w-4 h-4 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Index Summary Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {indices.map((idx) => {
          if (idx.available === false || idx.level === null) {
            return (
              <div
                key={idx.symbol}
                data-testid={`index-unavailable-${idx.symbol}`}
                className="rounded-lg border border-border bg-surface p-5 space-y-3 shadow-xs"
              >
                <div>
                  <div className="text-[11px] font-mono uppercase tracking-wider text-text-muted">{idx.symbol}</div>
                  <div className="text-sm font-semibold text-text">{idx.name}</div>
                </div>
                <div className="text-sm font-medium text-text-muted">Not available</div>
                <div className="text-[11px] text-text-subtle">{idx.note || 'No stored price history for this index.'}</div>
              </div>
            );
          }
          const rawChange =
            windowPeriod === '1D'
              ? idx.change_1d
              : windowPeriod === '1W'
              ? idx.change_1w
              : windowPeriod === '1M'
              ? idx.change_1m
              : idx.change_1y;
          const changeVal = toNum(rawChange);
          const isPositive = changeVal >= 0;
          const levelNum = toNum(idx.level);
          const c1d = toNum(idx.change_1d);
          const c1w = toNum(idx.change_1w);
          const c1m = toNum(idx.change_1m);
          const c1y = toNum(idx.change_1y);

          return (
            <div
              key={idx.symbol}
              className="rounded-lg border border-border bg-surface p-5 space-y-3 shadow-xs hover:border-primary/40 transition-colors"
            >
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-[11px] font-mono uppercase tracking-wider text-text-muted">
                    {idx.symbol}
                  </div>
                  <div className="text-sm font-semibold text-text">{idx.name}</div>
                </div>
                <div
                  className={`flex items-center space-x-1 px-2 py-0.5 rounded text-xs font-semibold ${
                    isPositive
                      ? 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400'
                      : 'bg-rose-500/10 text-rose-600 dark:text-rose-400'
                  }`}
                >
                  {isPositive ? <TrendingUp className="w-3.5 h-3.5" /> : <TrendingDown className="w-3.5 h-3.5" />}
                  <span>
                    {isPositive ? '+' : ''}
                    {changeVal.toFixed(2)}%
                  </span>
                </div>
              </div>

              <div className="flex items-baseline space-x-2">
                <span className="text-2xl font-bold font-mono tracking-tight text-text">
                  {levelNum.toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
                <span className="text-[11px] text-text-muted">INR</span>
              </div>
              {idx.as_of_date && (
                <div className="text-[10px] text-text-subtle" data-testid={`index-as-of-${idx.symbol}`}>
                  End-of-day close, {idx.as_of_date}
                </div>
              )}

              <div className="pt-2 border-t border-border grid grid-cols-4 gap-1 text-[10px] font-mono text-center">
                <div>
                  <div className="text-text-subtle">1D</div>
                  <div className={c1d >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}>
                    {c1d >= 0 ? '+' : ''}{c1d.toFixed(1)}%
                  </div>
                </div>
                <div>
                  <div className="text-text-subtle">1W</div>
                  <div className={c1w >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}>
                    {c1w >= 0 ? '+' : ''}{c1w.toFixed(1)}%
                  </div>
                </div>
                <div>
                  <div className="text-text-subtle">1M</div>
                  <div className={c1m >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}>
                    {c1m >= 0 ? '+' : ''}{c1m.toFixed(1)}%
                  </div>
                </div>
                <div>
                  <div className="text-text-subtle">1Y</div>
                  <div className={c1y >= 0 ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400'}>
                    {c1y >= 0 ? '+' : ''}{c1y.toFixed(1)}%
                  </div>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Global Dashboard Controls: Universe & Window Period */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 p-4 rounded-lg bg-surface border border-border">
        <div className="flex items-center space-x-3">
          <Filter className="w-4 h-4 text-text-muted" />
          <span className="text-xs font-semibold text-text">Universe:</span>
          <div className="flex items-center space-x-1">
            {[
              { id: 'nifty500', label: 'Nifty 500' },
              { id: 'midcap150', label: 'Midcap 150' },
              { id: 'smallcap250', label: 'Smallcap 250' },
              { id: 'microcap250', label: 'Microcap 250' },
            ].map((u) => (
              <button
                key={u.id}
                onClick={() => setUniverse(u.id)}
                className={`text-xs px-3 py-1 rounded transition-colors ${
                  universe === u.id
                    ? 'bg-primary text-primary-contrast font-semibold shadow-xs'
                    : 'text-text-muted hover:bg-surface-raised hover:text-text'
                }`}
              >
                {u.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <Clock className="w-4 h-4 text-text-muted" />
          <span className="text-xs font-semibold text-text">Window:</span>
          <div className="flex items-center space-x-1">
            {['1D', '1W', '1M', '1Y'].map((w) => (
              <button
                key={w}
                onClick={() => setWindowPeriod(w)}
                className={`text-xs px-2.5 py-1 rounded transition-colors font-mono ${
                  windowPeriod === w
                    ? 'bg-primary text-primary-contrast font-semibold shadow-xs'
                    : 'text-text-muted hover:bg-surface-raised hover:text-text'
                }`}
              >
                {w}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Section 1: Sector Performance Overview */}
      <div className="rounded-lg border border-border bg-surface p-6 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <div className="flex items-center space-x-2">
              <BarChart3 className="w-4 h-4 text-primary" />
              <h2 className="text-base font-bold text-text">Sector Performance (Median Return)</h2>
            </div>
            <p className="text-xs text-text-muted mt-0.5">
              Ranked by median constituent return over the {windowPeriod} window across {universe.toUpperCase()}.
            </p>
          </div>

          <div className="flex items-center space-x-1 border border-border rounded p-0.5 bg-surface-raised">
            <button
              onClick={() => setSectorView('chart')}
              className={`p-1.5 rounded text-xs flex items-center space-x-1 transition-colors ${
                sectorView === 'chart'
                  ? 'bg-surface text-text shadow-2xs font-medium'
                  : 'text-text-muted hover:text-text'
              }`}
              title="Bar Chart view"
            >
              <BarChart3 className="w-3.5 h-3.5" />
              <span>Chart</span>
            </button>
            <button
              onClick={() => setSectorView('table')}
              className={`p-1.5 rounded text-xs flex items-center space-x-1 transition-colors ${
                sectorView === 'table'
                  ? 'bg-surface text-text shadow-2xs font-medium'
                  : 'text-text-muted hover:text-text'
              }`}
              title="Table view"
            >
              <TableIcon className="w-3.5 h-3.5" />
              <span>Table</span>
            </button>
          </div>
        </div>

        {loading && sectors.length === 0 ? (
          <div className="h-64 flex items-center justify-center text-xs text-text-muted font-mono animate-pulse">
            Computing sector medians from adjusted bars...
          </div>
        ) : sectorView === 'chart' ? (
          <div ref={chartRef} className="w-full h-80" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs border-collapse">
              <thead>
                <tr className="border-b border-border text-text-muted font-medium bg-surface-raised/50">
                  <th className="py-2.5 px-3">Sector</th>
                  <th className="py-2.5 px-3 text-right">Constituents</th>
                  <th className="py-2.5 px-3 text-right">Median Return</th>
                  <th className="py-2.5 px-3 text-right">Mean Return</th>
                  <th className="py-2.5 px-3 text-right">Adv / Dec</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {sectors.map((sec) => {
                  const med = toNum(sec.median_return);
                  const mean = toNum(sec.mean_return);
                  return (
                    <tr key={sec.sector} className="hover:bg-surface-raised/40 transition-colors">
                      <td className="py-2.5 px-3 font-medium text-text">{sec.sector}</td>
                      <td className="py-2.5 px-3 text-right font-mono text-text-muted">
                        {sec.constituent_count}
                      </td>
                      <td
                        className={`py-2.5 px-3 text-right font-mono font-semibold ${
                          med >= 0
                            ? 'text-emerald-600 dark:text-emerald-400'
                            : 'text-rose-600 dark:text-rose-400'
                        }`}
                      >
                        {med >= 0 ? '+' : ''}
                        {med.toFixed(2)}%
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-text-muted">
                        {mean >= 0 ? '+' : ''}
                        {mean.toFixed(2)}%
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-[11px]">
                        <span className="text-emerald-600 dark:text-emerald-400">{sec.positive_count}</span>
                        <span className="text-text-subtle"> / </span>
                        <span className="text-rose-600 dark:text-rose-400">{sec.negative_count}</span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Section 2: Liquidity-Screened Movers (Gainers and Decliners) */}
      <div className="rounded-lg border border-border bg-surface p-6 space-y-4">
        <div>
          <div className="flex items-center space-x-2">
            <Activity className="w-4 h-4 text-primary" />
            <h2 className="text-base font-bold text-text">{currentUniverseLabel} Movers &amp; Liquidity Screen</h2>
          </div>
          <p className="text-xs text-text-muted mt-0.5">
            Top return spread across {currentUniverseLabel} with mandatory liquidity cutoff. Thinnest 20% excluded to prevent volume distortions.
          </p>
        </div>

        {/* Prominent Liquidity Disclaimer Banner */}
        <div className="p-3.5 rounded border border-warning/30 bg-warning-soft text-warning text-xs flex items-start space-x-2.5">
          <Info className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <span className="font-semibold">Liquidity &amp; Volatility Notice: </span>
            {liquidityNote ||
              'Small-cap securities can move sharply on light trading volumes. A 20th percentile traded-value filter has been applied.'}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 pt-2">
          {/* Top Gainers Table */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-1.5 text-xs font-semibold text-emerald-600 dark:text-emerald-400">
                <TrendingUp className="w-4 h-4" />
                <span>Top Gainers ({windowPeriod})</span>
              </div>
              <span className="text-[11px] text-text-subtle font-mono">{gainers.length} screened</span>
            </div>

            <div className="border border-border rounded overflow-hidden">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border bg-surface-raised text-text-muted font-medium">
                    <th className="py-2 px-3">Symbol</th>
                    <th className="py-2 px-2 text-right">Price</th>
                    <th className="py-2 px-2 text-right">Return</th>
                    <th className="py-2 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {gainers.map((stock) => {
                    const price = toNum(stock.last_price);
                    const ret = toNum(stock.return_pct);
                    return (
                      <tr key={stock.instrument_id} className="hover:bg-surface-raised/40 transition-colors">
                        <td className="py-2.5 px-3">
                          <div className="font-semibold font-mono text-text">{stock.symbol}</div>
                          <div className="text-[10px] text-text-muted truncate max-w-[140px]">{stock.name}</div>
                        </td>
                        <td className="py-2.5 px-2 text-right font-mono text-text">
                          ₹{price.toFixed(2)}
                        </td>
                        <td className="py-2.5 px-2 text-right font-mono font-semibold text-emerald-600 dark:text-emerald-400">
                          +{ret.toFixed(2)}%
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          {inDemoSet(stock.symbol) && (
                          <button
                            onClick={() => compareWithPeers(stock.symbol)}
                            className="px-2 py-1 rounded bg-primary/10 hover:bg-primary/20 text-primary font-medium text-[11px] transition-colors"
                            title={compareTitle(stock.symbol)}
                          >
                            Compare
                          </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                  {gainers.length === 0 && (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-text-muted text-xs">
                        No gainers matching liquidity threshold.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* Top Decliners Table */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-1.5 text-xs font-semibold text-rose-600 dark:text-rose-400">
                <TrendingDown className="w-4 h-4" />
                <span>Top Decliners ({windowPeriod})</span>
              </div>
              <span className="text-[11px] text-text-subtle font-mono">{decliners.length} screened</span>
            </div>

            <div className="border border-border rounded overflow-hidden">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border bg-surface-raised text-text-muted font-medium">
                    <th className="py-2 px-3">Symbol</th>
                    <th className="py-2 px-2 text-right">Price</th>
                    <th className="py-2 px-2 text-right">Return</th>
                    <th className="py-2 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {decliners.map((stock) => {
                    const price = toNum(stock.last_price);
                    const ret = toNum(stock.return_pct);
                    return (
                      <tr key={stock.instrument_id} className="hover:bg-surface-raised/40 transition-colors">
                        <td className="py-2.5 px-3">
                          <div className="font-semibold font-mono text-text">{stock.symbol}</div>
                          <div className="text-[10px] text-text-muted truncate max-w-[140px]">{stock.name}</div>
                        </td>
                        <td className="py-2.5 px-2 text-right font-mono text-text">
                          ₹{price.toFixed(2)}
                        </td>
                        <td className="py-2.5 px-2 text-right font-mono font-semibold text-rose-600 dark:text-rose-400">
                          {ret.toFixed(2)}%
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          {inDemoSet(stock.symbol) && (
                          <button
                            onClick={() => compareWithPeers(stock.symbol)}
                            className="px-2 py-1 rounded bg-primary/10 hover:bg-primary/20 text-primary font-medium text-[11px] transition-colors"
                            title={compareTitle(stock.symbol)}
                          >
                            Compare
                          </button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                  {decliners.length === 0 && (
                    <tr>
                      <td colSpan={4} className="py-6 text-center text-text-muted text-xs">
                        No decliners matching liquidity threshold.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>

      {/* Section 3: Browse by Sector & Market Cap */}
      <div className="rounded-lg border border-border bg-surface p-6 space-y-4">
        <div>
          <div className="flex items-center space-x-2">
            <Layers className="w-4 h-4 text-primary" />
            <h2 className="text-base font-bold text-text">Browse by Sector and Size</h2>
          </div>
          <p className="text-xs text-text-muted mt-0.5">
            Filter by sector and size. Compare is available for the 33 companies with verified annual report data, and opens the stock with up to two peers from the same sector.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center space-x-2 text-xs">
            <span className="text-text-muted font-medium">Sector:</span>
            <select
              value={selectedBrowseSector}
              onChange={(e) => setSelectedBrowseSector(e.target.value)}
              className="bg-surface border border-border rounded px-2.5 py-1 text-xs text-text focus:outline-none focus:border-primary"
            >
              <option value="All">All Sectors ({uniqueSectors.length})</option>
              {uniqueSectors.map(({ group, count }) => (
                <option key={group} value={group}>
                  {group} ({count})
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center space-x-2 text-xs">
            <span className="text-text-muted font-medium">Market Cap:</span>
            <select
              value={selectedBrowseBucket}
              onChange={(e) => setSelectedBrowseBucket(e.target.value)}
              className="bg-surface border border-border rounded px-2.5 py-1 text-xs text-text focus:outline-none focus:border-primary"
            >
              <option value="ALL">All Market Caps</option>
              <option value="LARGE">Large Cap</option>
              <option value="MID">Mid Cap</option>
              <option value="SMALL">Small Cap</option>
              <option value="MICRO">Micro Cap</option>
              <option value="UNKNOWN">Not classified yet</option>
            </select>
          </div>

          <label className="flex items-center space-x-1.5 text-xs text-text-muted cursor-pointer select-none">
            <input
              type="checkbox"
              data-testid="filing-filter"
              checked={filingOnly}
              onChange={(e) => setFilingOnly(e.target.checked)}
              className="accent-primary"
            />
            <span>With filing data only ({filingCount})</span>
          </label>

          <span className="text-[11px] text-text-subtle font-mono ml-auto" data-testid="browse-count">
            Showing {filteredInstruments.length} stocks
          </span>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3 pt-2 max-h-72 overflow-y-auto pr-1">
          {filteredInstruments.map((inst) => (
            <div
              key={inst.instrument_id}
              data-testid="browse-card"
              data-symbol={inst.symbol}
              className="p-3 rounded border border-border bg-surface-raised/40 hover:border-primary/50 transition-colors flex flex-col justify-between space-y-2"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono font-bold text-xs text-text">{inst.symbol}</span>
                  <span
                    className="text-[9px] font-mono px-1 py-0.2 rounded bg-surface border border-border text-text-muted"
                    title={inst.size_bucket === 'UNKNOWN' ? 'Size not classified: not yet in an NSE size index list' : undefined}
                  >
                    {inst.size_bucket === 'UNKNOWN' ? 'SIZE N/A' : inst.size_bucket}
                  </span>
                </div>
                <div className="text-[11px] text-text-muted truncate mt-0.5">{inst.name}</div>
                <div className="text-[10px] text-text-subtle truncate mt-0.5">{groupOf(inst)}</div>
                {inst.has_filing_data && (
                  <div
                    data-testid="filing-badge"
                    className="mt-1.5 inline-flex items-center gap-1 text-[10px] px-1.5 py-0.5 rounded border border-success/30 bg-success-soft text-success font-medium"
                    title={`${inst.verified_fact_count ?? 0} verified facts from the company's own filing: ${(inst.filing_labels || []).join(', ')}`}
                  >
                    <FileCheck className="w-3 h-3" />
                    <span>Filing data · {(inst.filing_labels || []).join(' + ')}</span>
                  </div>
                )}
              </div>

              <div className="flex items-center gap-2 pt-1">
                <button
                  onClick={() => onNavigate(`/stock/${encodeURIComponent(inst.symbol)}`)}
                  className="flex-1 py-1 rounded bg-surface border border-border hover:bg-surface-raised text-[10px] font-medium text-text text-center transition-colors"
                >
                  View Stock
                </button>
                {inst.has_filing_data && (
                  <button
                    data-testid="compare-peers-btn"
                    onClick={() => compareWithPeers(inst.symbol)}
                    title={compareTitle(inst.symbol)}
                    className="flex-1 py-1 rounded bg-primary text-primary-contrast hover:bg-primary-hover text-[10px] font-medium text-center transition-colors"
                  >
                    Compare
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Explanatory Calculation & Anti-Recommendation Notice */}
      <div className="p-4 rounded-lg border border-border bg-surface text-xs text-text-muted space-y-2">
        <div className="flex items-center space-x-1.5 font-semibold text-text">
          <Info className="w-3.5 h-3.5 text-primary" />
          <span>Institutional Methodology &amp; Calculation Disclosures</span>
        </div>
        <p className="leading-relaxed">
          <b>Median Returns:</b> Calculated as the exact mathematical median of all constituents within each sector group over the specified trailing window. Unlike arithmetic means, medians resist severe distortion from extreme outliers or corporate action anomalies.
        </p>
        <p className="leading-relaxed">
          <b>Liquidity Exclusions:</b> Market movers exclude the lower 20th percentile of traded values to eliminate illiquid micro-caps where wide bid-ask spreads yield deceptive percentage moves.
        </p>
        <p className="leading-relaxed text-[11px] text-text-subtle">
          <b>Non-Advisory Mandate:</b> This platform produces strictly factual corporate analysis. Rankings, scores, verdicts, and directional investment recommendations are prohibited by institutional system design.
        </p>
      </div>

      <MarketFooter />
    </div>
  );
};

export default MarketsPage;

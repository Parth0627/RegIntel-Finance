import React, { useState, useMemo } from 'react';
import {
  ComparedInstrumentHeader,
  ComparisonMetricRow,
  ComparePricesResponseData,
  CompareShareholdingResponseData,
  ChatCitation,
} from '../../api/client';
import { useTheme } from '../../design/theme';
import { lightTokens, darkTokens } from '../../design/tokens';
import {
  Table,
  MessageCircle,
  ShieldCheck,
} from 'lucide-react';

interface AtAGlanceSectionProps {
  instruments: ComparedInstrumentHeader[];
  metricRows: ComparisonMetricRow[];
  pricesData: ComparePricesResponseData | null;
  shareholdingData?: CompareShareholdingResponseData | null;
  selectedRange: string;
  onRangeChange: (range: string) => void;
  onAskQuestion?: (termOrQuestion: string) => void;
  onOpenEvidence?: (citation: ChatCitation) => void;
}

// Indian Number Formatter
const formatIndianRupee = (val: number | null | undefined): string => {
  if (val === null || val === undefined || isNaN(val)) return '—';
  return Math.round(val).toLocaleString('en-IN');
};

const formatDecimal = (val: number | string | null | undefined, dec = 1): string => {
  if (val === null || val === undefined) return '—';
  const num = typeof val === 'number' ? val : parseFloat(String(val));
  if (isNaN(num)) return '—';
  return num.toFixed(dec);
};

const NOT_AVAILABLE_REASON =
  "No verified source is connected for this yet. It will come from each company's annual report.";

/** Shown instead of bars when none of the selected stocks has a real value. */
const NotAvailableYet: React.FC<{ reason?: string }> = ({ reason = NOT_AVAILABLE_REASON }) => (
  <div
    data-testid="card-not-available"
    className="p-3 rounded bg-surface-raised border border-dashed border-border text-xs text-text-muted space-y-1"
  >
    <div className="font-semibold text-text">Not available yet</div>
    <p className="leading-relaxed">{reason}</p>
  </div>
);

type Avail = { value: number | null; symbol: string };
/** Values that exist, whether any exist, and a sentence naming the stocks without one. */
const availability = <T extends Avail>(values: T[]) => {
  const shown = values.filter((v) => v.value !== null);
  const missing = values.filter((v) => v.value === null).map((v) => v.symbol);
  const missingNote = shown.length && missing.length ? ` Not available yet for ${missing.join(', ')}.` : '';
  return { shown, available: shown.length > 0, missingNote };
};

/** Company names end in "Ltd." so a sentence can end in "Ltd.."; collapse repeated full stops. */
const tidySentence = (text: string) => text.replace(/[.]{2,}/g, '.');

/** Upper end of the dividend-yield bar. */
const YIELD_SCALE_MAX = 5;

/** Upper end of the yearly-swing bar; most large Indian stocks swing 15–45% a year. */
const SWING_SCALE_MAX = 60;

export const AtAGlanceSection: React.FC<AtAGlanceSectionProps> = ({
  instruments,
  metricRows,
  pricesData,
  shareholdingData,
  selectedRange,
  onRangeChange,
  onAskQuestion,
  onOpenEvidence: _onOpenEvidence,
}) => {
  const { resolvedTheme } = useTheme();
  const currentTokens = resolvedTheme === 'dark' ? darkTokens : lightTokens;

  // Track table view toggle state for each of the 8 cards
  const [tableViews, setTableViews] = useState<Record<string, boolean>>({});

  const toggleTableView = (cardKey: string) => {
    setTableViews((prev) => ({ ...prev, [cardKey]: !prev[cardKey] }));
  };

  // Map each instrument to a stable, muted palette color
  const stockWithColors = useMemo(() => {
    const palette = currentTokens.chart.palette;
    return instruments.map((inst, idx) => ({
      ...inst,
      color: palette[idx % palette.length],
    }));
  }, [instruments, currentTokens]);

  const stockMap = useMemo(() => {
    const map = new Map<string, typeof stockWithColors[0]>();
    stockWithColors.forEach((s) => map.set(s.instrument_id, s));
    return map;
  }, [stockWithColors]);

  // Helper to extract metric values from metricRows
  const getMetricRow = (id: string) => metricRows.find((r) => r.metric_id === id);

  const getMetricValues = (metricId: string) => {
    const row = getMetricRow(metricId);
    if (!row) return [];
    return instruments.map((inst) => {
      const valObj = row.values[inst.instrument_id];
      const rawVal = valObj?.value;
      const num = rawVal !== null && rawVal !== undefined ? parseFloat(String(rawVal)) : null;
      return {
        instrument_id: inst.instrument_id,
        symbol: inst.symbol,
        name: inst.name,
        color: stockMap.get(inst.instrument_id)?.color || currentTokens.chart.palette[0],
        value: num,
        quality_flags: valObj?.quality_flags || [],
        source_name: valObj?.source_name || 'Not recorded',
        period: valObj?.period ?? null,
        provenance_class: valObj?.provenance_class ?? null,
        reason: valObj?.reason,
      };
    });
  };

  // Determine if lenders (banks, NBFCs)
  const isLenderComparison = useMemo(() => {
    return instruments.every((inst) => {
      const sec = (inst.sector || '').toLowerCase();
      const ind = ((inst as any).industry || '').toLowerCase();
      return (
        sec.includes('financial') ||
        sec.includes('bank') ||
        ind.includes('bank') ||
        ind.includes('nbfc') ||
        ind.includes('insurance')
      );
    });
  }, [instruments]);

  // ---------------------------------------------------------------------------
  // Card 1: How big is it? (Market Cap)
  // ---------------------------------------------------------------------------
  const mcapData = useMemo(() => {
    const values = getMetricValues('market_cap');
    const valid = values.filter((v) => v.value !== null && v.value > 0);
    const maxVal = valid.length > 0 ? Math.max(...valid.map((v) => v.value!)) : 1;

    // Plain reading line without derived gap numbers
    let readingLine = 'Comparison of total market capitalization across selected companies.';
    if (valid.length >= 2) {
      const sorted = [...valid].sort((a, b) => (b.value || 0) - (a.value || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      readingLine = `${top.name} is valued at ₹${formatIndianRupee(top.value)} crore versus ₹${formatIndianRupee(bot.value)} crore for ${bot.name}.`;
    }

    const av = availability(values);
    return {
      values,
      maxVal,
      ...av,
      readingLine: av.available ? readingLine + av.missingNote : '',
    };
  }, [instruments, metricRows, stockMap]);

  // ---------------------------------------------------------------------------
  // Card 2: How has the price moved? (1Y Rebased Line Chart)
  // ---------------------------------------------------------------------------
  const priceMoveData = useMemo(() => {
    if (!pricesData?.points || pricesData.points.length === 0) {
      return { available: false, readingLine: 'Historical price movement data is loading or unavailable.' };
    }
    const points = pricesData.points;
    const firstPt = points[0];
    const lastPt = points[points.length - 1];

    const returns = instruments.map((inst) => {
      const rawFirst = firstPt.raw_close?.[inst.instrument_id] ?? firstPt.rebased_prices?.[inst.instrument_id];
      const rawLast = lastPt.raw_close?.[inst.instrument_id] ?? lastPt.rebased_prices?.[inst.instrument_id];
      const firstPrice = rawFirst !== undefined && rawFirst !== null ? Number(rawFirst) : null;
      const lastPrice = rawLast !== undefined && rawLast !== null ? Number(rawLast) : null;
      const pct = firstPrice && lastPrice ? ((lastPrice - firstPrice) / firstPrice) * 100 : null;
      return {
        instrument_id: inst.instrument_id,
        symbol: inst.symbol,
        name: inst.name,
        color: stockMap.get(inst.instrument_id)?.color || currentTokens.chart.palette[0],
        pct,
        lastPrice,
      };
    });

    const validReturns = returns.filter((r) => r.pct !== null);
    let readingLine = 'Adjusted closing price performance over the selected duration.';
    if (validReturns.length >= 2) {
      const sorted = [...validReturns].sort((a, b) => (b.pct || 0) - (a.pct || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      const topStr = top.pct! >= 0 ? `+${top.pct!.toFixed(1)}%` : `${top.pct!.toFixed(1)}%`;
      const botStr = bot.pct! >= 0 ? `+${bot.pct!.toFixed(1)}%` : `${bot.pct!.toFixed(1)}%`;
      readingLine = `Over ${selectedRange}, ${top.name} moved ${topStr} versus ${botStr} for ${bot.name}.`;
    }

    return { available: true, points, returns, readingLine };
  }, [pricesData, instruments, selectedRange, stockMap]);

  // ---------------------------------------------------------------------------
  // Card 3: What do you pay for each ₹1 of yearly profit? (P/E Dot Strip)
  // ---------------------------------------------------------------------------
  const peData = useMemo(() => {
    const values = getMetricValues('pe_trailing');
    const valid = values.filter((v) => v.value !== null && v.value > 0);
    const lossMaking = values.filter((v) => v.value !== null && v.value <= 0);

    const minVal = valid.length > 0 ? Math.min(...valid.map((v) => v.value!)) : 0;
    const maxVal = valid.length > 0 ? Math.max(...valid.map((v) => v.value!)) : 50;
    const range = maxVal - minVal > 0 ? maxVal - minVal : 1;

    let readingLine = 'Shows how many rupees investors pay today for each rupee of annual earnings.';
    if (valid.length >= 2) {
      const sorted = [...valid].sort((a, b) => (b.value || 0) - (a.value || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      readingLine = `Investors pay ₹${formatDecimal(top.value, 1)} per rupee of profit for ${top.name}, versus ₹${formatDecimal(bot.value, 1)} for ${bot.name}.`;
    } else if (lossMaking.length > 0) {
      readingLine = `${lossMaking.map((l) => l.name).join(', ')} reported negative earnings (net loss), so P/E is not meaningful.`;
    }

    const av = availability(values);
    return {
      values,
      valid,
      lossMaking,
      minVal,
      maxVal,
      range,
      ...av,
      readingLine: av.available ? readingLine + av.missingNote : '',
    };
  }, [instruments, metricRows, stockMap]);

  // ---------------------------------------------------------------------------
  // Card 4: How much profit does it keep from sales? (Net Margin)
  // ---------------------------------------------------------------------------
  const marginData = useMemo(() => {
    const values = getMetricValues('net_profit_margin');
    const valid = values.filter((v) => v.value !== null);
    const maxVal = valid.length > 0 ? Math.max(25, ...valid.map((v) => v.value!)) : 25;

    let readingLine = 'Reflects how much profit each company retains out of every ₹100 of revenue.';
    if (valid.length >= 2) {
      const sorted = [...valid].sort((a, b) => (b.value || 0) - (a.value || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      const topPaise = Math.round(top.value || 0);
      const botPaise = Math.round(bot.value || 0);
      readingLine = `${top.name} retains ₹${topPaise} of every ₹100 in revenue versus ₹${botPaise} for ${bot.name}.`;
    }

    const av = availability(values);
    const period = av.shown.find((v) => v.period)?.period;
    const sourceNote = period ? ` (${period}, from company filings).` : '';
    return {
      values,
      maxVal,
      ...av,
      readingLine: av.available ? readingLine.replace(/\.$/, '') + sourceNote + av.missingNote : '',
    };
  }, [instruments, metricRows, stockMap]);

  // ---------------------------------------------------------------------------
  // Card 5: How much debt? (Debt-to-Equity / Lender Exclusions)
  // ---------------------------------------------------------------------------
  const debtData = useMemo(() => {
    if (isLenderComparison) {
      return {
        isLender: true,
        readingLine: 'Banks and financial institutions rely on customer deposits as operating funding liabilities rather than corporate debt.',
        values: [],
        maxVal: 1,
        shown: [],
        available: true,
        missingNote: '',
      };
    }
    const values = getMetricValues('debt_to_equity');
    const valid = values.filter((v) => v.value !== null);
    const maxVal = valid.length > 0 ? Math.max(1.5, ...valid.map((v) => v.value!)) : 1.5;

    let readingLine = 'Compares total borrowed funds relative to shareholder net worth.';
    if (valid.length >= 2) {
      const sorted = [...valid].sort((a, b) => (b.value || 0) - (a.value || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      readingLine = `${top.name} carries a debt-to-equity ratio of ${formatDecimal(top.value, 2)}x versus ${formatDecimal(bot.value, 2)}x for ${bot.name}.`;
    }

    const av = availability(values);
    return {
      isLender: false,
      values,
      maxVal,
      ...av,
      readingLine: av.available ? readingLine + av.missingNote : '',
    };
  }, [instruments, metricRows, isLenderComparison, stockMap]);

  // ---------------------------------------------------------------------------
  // Card 6: Who owns it? (Ownership Stacked Bar)
  // ---------------------------------------------------------------------------
  const ownershipData = useMemo(() => {
    const promoterVals = getMetricValues('promoter_holding');
    const fiiVals = getMetricValues('fii_holding');
    const diiVals = getMetricValues('dii_holding');
    const publicVals = getMetricValues('public_holding');

    // Prefer the shareholding endpoint (it carries every holding); fall back to metric rows
    const shItems = shareholdingData?.items || [];
    const num = (v: unknown) => (v === null || v === undefined || isNaN(Number(v)) ? null : Number(v));
    const items = instruments.map((inst) => {
      const sh = shItems.find((i) => i.instrument_id === inst.instrument_id);
      const get = (vals: typeof promoterVals) => vals.find((v) => v.instrument_id === inst.instrument_id)?.value ?? null;
      const p = num(sh?.promoter_pct?.value) ?? get(promoterVals);
      const f = num(sh?.fii_pct?.value) ?? get(fiiVals);
      const d = num(sh?.dii_pct?.value) ?? get(diiVals);
      const pub = num(sh?.public_pct?.value) ?? get(publicVals);
      // Whatever the report does not split out stays unlabelled instead of being guessed
      const known = [p, f, d, pub].reduce<number>((acc, v) => acc + (v ?? 0), 0);
      const notSplit = Math.max(0, 100 - known);

      return {
        instrument_id: inst.instrument_id,
        symbol: inst.symbol,
        name: inst.name,
        color: stockMap.get(inst.instrument_id)?.color || currentTokens.chart.palette[0],
        promoter: p,
        fii: f,
        dii: d,
        public: pub,
        notSplit,
        available: [p, f, d, pub].some((v) => v !== null),
      };
    });

    let readingLine = 'Ownership split among founders/promoters, foreign institutions, domestic funds, and retail public.';
    // Compare promoter holdings only where one is recorded; never print an empty value as "—%"
    const withPromoter = items.filter((i) => i.available && i.promoter !== null);
    const noPromoter = items.filter((i) => i.available && i.promoter === null).map((i) => i.name);
    const noPromoterNote = noPromoter.length
      ? ` No promoter holding is recorded for ${noPromoter.join(' and ')}.`
      : '';
    if (withPromoter.length >= 2) {
      const sorted = [...withPromoter].sort((a, b) => (b.promoter ?? 0) - (a.promoter ?? 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      readingLine = `${top.name} has ${formatDecimal(top.promoter, 1)}% promoter ownership versus ${formatDecimal(bot.promoter, 1)}% for ${bot.name}.${noPromoterNote}`;
    } else if (withPromoter.length === 1) {
      const only = withPromoter[0];
      readingLine = `${only.name} has ${formatDecimal(only.promoter, 1)}% promoter ownership.${noPromoterNote}`;
    } else if (items.some((i) => i.available)) {
      const withFii = items.filter((i) => i.fii !== null).sort((a, b) => (b.fii ?? 0) - (a.fii ?? 0));
      readingLine = withFii.length >= 2
        ? `Foreign institutions own ${formatDecimal(withFii[0].fii, 1)}% of ${withFii[0].name} versus ${formatDecimal(withFii[withFii.length - 1].fii, 1)}% of ${withFii[withFii.length - 1].name}.${noPromoterNote}`
        : `Ownership split from the latest shareholding filing.${noPromoterNote}`;
    }

    const shown = items.filter((i) => i.available);
    const missing = items.filter((i) => !i.available).map((i) => i.symbol);
    const available = shown.length > 0;
    const missingNote = available && missing.length ? ` Not available yet for ${missing.join(', ')}.` : '';
    return {
      items,
      shown,
      available,
      readingLine: available ? readingLine + missingNote : '',
    };
  }, [instruments, metricRows, stockMap, shareholdingData]);

  // ---------------------------------------------------------------------------
  // Card 7: How bumpy has the price been? (Volatility + 52W Range)
  // ---------------------------------------------------------------------------
  const volatilityData = useMemo(() => {
    const volVals = getMetricValues('volatility_1y');
    const betaVals = getMetricValues('beta_nifty');
    const rangeVals = getMetricValues('range_52w_position');

    const items = instruments.map((inst) => {
      const vol = volVals.find((v) => v.instrument_id === inst.instrument_id)?.value;
      const beta = betaVals.find((v) => v.instrument_id === inst.instrument_id)?.value;
      const pos = rangeVals.find((v) => v.instrument_id === inst.instrument_id)?.value ?? null;

      return {
        instrument_id: inst.instrument_id,
        symbol: inst.symbol,
        name: inst.name,
        color: stockMap.get(inst.instrument_id)?.color || currentTokens.chart.palette[0],
        volatility: vol,
        beta: beta,
        rangePosition: pos === null ? null : Math.min(100, Math.max(0, pos)),
      };
    });

    let readingLine = 'Annualized price volatility and 52-week price range position.';
    const valid = items.filter((i) => i.volatility !== null && i.volatility !== undefined);
    if (valid.length >= 2) {
      const sorted = [...valid].sort((a, b) => (b.volatility || 0) - (a.volatility || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      readingLine = `In a typical year, ${top.name} moves about ${formatDecimal(top.volatility, 1)}% up or down, versus ${formatDecimal(bot.volatility, 1)}% for ${bot.name}.`;
    }

    return { items, readingLine };
  }, [instruments, metricRows, stockMap]);

  // ---------------------------------------------------------------------------
  // Card 8: Does it pay dividends? (Dividend Yield)
  // ---------------------------------------------------------------------------
  const dividendData = useMemo(() => {
    const values = getMetricValues('dividend_yield');
    const valid = values.filter((v) => v.value !== null);
    const maxVal = valid.length > 0 ? Math.max(3.0, ...valid.map((v) => v.value!)) : 3.0;

    let readingLine = 'Annual dividend payout relative to current share price.';
    if (valid.length >= 2) {
      const sorted = [...valid].sort((a, b) => (b.value || 0) - (a.value || 0));
      const top = sorted[0];
      const bot = sorted[sorted.length - 1];
      readingLine = `${top.name} pays about ₹${Math.round((top.value || 0) * 100)} a year on every ₹10,000 invested, versus ₹${Math.round((bot.value || 0) * 100)} for ${bot.name}.`;
    }

    const av = availability(values);
    return {
      values,
      maxVal,
      ...av,
      readingLine: av.available ? readingLine + av.missingNote : '',
    };
  }, [instruments, metricRows, stockMap]);

  return (
    <section
      data-testid="at-a-glance-section"
      data-primary-card
      className="space-y-4 pt-2 min-h-[560px]"
      aria-label="At a glance visual comparison cards"
    >
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-base font-bold text-text flex items-center space-x-2">
            <span>At a Glance</span>
            <span className="text-[13px] font-normal text-text-subtle px-2 py-0.5 rounded bg-surface border border-border">
              Visual Quick Read
            </span>
          </h2>
          <p className="text-xs text-text-muted mt-0.5">
            Key beginner questions answered directly with visual bars and plain explanations. No complex arithmetic needed.
          </p>
        </div>
      </div>

      {/* Grid of 8 Visual Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* =================================================================== */}
        {/* Card 1: How big is it? (Market Cap) */}
        {/* =================================================================== */}
        <div
          data-testid="card-how-big"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">How big is it?</h3>
              <p className="text-[13px] text-text-subtle">Total Market Capitalization (Crore)</p>
            </div>
            <div className="flex items-center space-x-1.5">
              <button
                onClick={() => toggleTableView('how-big')}
                className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
                title="Toggle Table View"
                aria-label="Toggle table view for market cap"
              >
                <Table className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Visual or Table */}
          {!mcapData.available ? (
            <NotAvailableYet />
          ) : tableViews['how-big'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">Market Cap (₹ Cr)</th>
                  </tr>
                </thead>
                <tbody>
                  {mcapData.shown.map((v) => (
                    <tr key={v.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{v.symbol}</td>
                      <td className="py-1 text-right">₹{formatIndianRupee(v.value)} Cr</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-2.5 py-1">
              {mcapData.shown.map((item) => {
                const widthPct = item.value && mcapData.maxVal > 0 ? (item.value / mcapData.maxVal) * 100 : 0;
                const sizeLabel =
                  item.value && item.value > 50000
                    ? 'Large'
                    : item.value && item.value > 15000
                    ? 'Mid'
                    : item.value && item.value > 5000
                    ? 'Small'
                    : 'Micro';

                return (
                  <div key={item.instrument_id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center space-x-1.5">
                        <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                        <span className="font-semibold text-text">{item.symbol}</span>
                        <span className="text-[13px] px-1.5 py-0.2 rounded bg-surface-raised border border-border text-text-subtle font-mono">
                          {sizeLabel}
                        </span>
                      </div>
                      <span className="font-mono font-medium text-text">₹{formatIndianRupee(item.value)} Cr</span>
                    </div>
                    <div className="w-full h-2 rounded bg-surface-raised overflow-hidden">
                      <div
                        className="h-full rounded transition-all duration-500"
                        style={{ width: `${Math.max(4, widthPct)}%`, backgroundColor: item.color }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(mcapData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('What is market capitalization?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 2: How has the price moved? (1Y Rebased Line Chart) */}
        {/* =================================================================== */}
        <div
          data-testid="card-price-move"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">How has the price moved?</h3>
              <p className="text-[13px] text-text-subtle">
                Adjusted closing price performance ({selectedRange})
              </p>
            </div>
            <div className="flex items-center space-x-1">
              {['1M', '6M', '1Y', '3Y'].map((r) => (
                <button
                  key={r}
                  onClick={() => onRangeChange(r)}
                  className={`px-1.5 py-0.5 rounded text-[13px] font-mono transition-colors ${
                    selectedRange === r ? 'bg-primary text-primary-contrast' : 'text-text-muted hover:text-text'
                  }`}
                >
                  {r}
                </button>
              ))}
              <button
                onClick={() => toggleTableView('price-move')}
                className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border ml-1"
                title="Toggle Table View"
                aria-label="Toggle table view for price movement"
              >
                <Table className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Visual or Table */}
          {tableViews['price-move'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">{selectedRange} Move</th>
                    <th className="py-1 text-right">Latest Price</th>
                  </tr>
                </thead>
                <tbody>
                  {(priceMoveData.returns || []).map((r) => (
                    <tr key={r.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{r.symbol}</td>
                      <td className="py-1 text-right font-mono">
                        {r.pct !== null ? `${r.pct >= 0 ? '+' : ''}${r.pct.toFixed(1)}%` : '—'}
                      </td>
                      <td className="py-1 text-right font-mono">₹{formatDecimal(r.lastPrice, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-2 py-1">
              <div className="grid grid-cols-2 gap-2">
                {(priceMoveData.returns || []).map((r) => (
                  <div
                    key={r.instrument_id}
                    className="p-2 rounded bg-surface-raised border border-border flex items-center justify-between"
                  >
                    <div className="flex items-center space-x-1.5">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: r.color }} />
                      <span className="font-semibold text-xs text-text">{r.symbol}</span>
                    </div>
                    <span className="font-mono text-xs font-semibold text-text">
                      {r.pct !== null ? `${r.pct >= 0 ? '+' : ''}${r.pct.toFixed(1)}%` : '—'}
                    </span>
                  </div>
                ))}
              </div>
              <p className="text-[13px] text-text-subtle font-mono text-right" data-testid="price-adjustment-note">
                {pricesData?.adjusted === false
                  ? '* Some prices are from Angel One and not adjusted for splits or bonus issues'
                  : '* Prices adjusted for corporate actions & splits'}
              </p>
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(priceMoveData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('How are stock returns calculated?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 3: What do you pay for each ₹1 of yearly profit? (P/E Dot Strip) */}
        {/* =================================================================== */}
        <div
          data-testid="card-pe-ratio"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">
                What do you pay for each ₹1 of yearly profit?
              </h3>
              <p className="text-[13px] text-text-subtle">Price-to-Earnings Ratio (P/E)</p>
            </div>
            <button
              onClick={() => toggleTableView('pe-ratio')}
              className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
              title="Toggle Table View"
              aria-label="Toggle table view for P/E ratio"
            >
              <Table className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Visual or Table */}
          {!peData.available ? (
            <NotAvailableYet />
          ) : tableViews['pe-ratio'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">P/E Ratio</th>
                    <th className="py-1 text-right">Cost per ₹1 Profit</th>
                  </tr>
                </thead>
                <tbody>
                  {peData.shown.map((v) => (
                    <tr key={v.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{v.symbol}</td>
                      <td className="py-1 text-right font-mono">
                        {v.value !== null && v.value > 0 ? `${formatDecimal(v.value, 1)}x` : 'Loss-making'}
                      </td>
                      <td className="py-1 text-right font-mono">
                        {v.value !== null && v.value > 0 ? `₹${formatDecimal(v.value, 1)}` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-3 py-1">
              {/* Ranked rows, lowest P/E first; bars start at zero so close values never overlap */}
              <div className="space-y-2.5" data-testid="pe-rows">
                {[...peData.valid]
                  .sort((a, b) => (a.value ?? 0) - (b.value ?? 0))
                  .map((item) => {
                    const widthPct = peData.maxVal > 0 ? (item.value! / peData.maxVal) * 100 : 0;
                    return (
                      <div key={item.instrument_id} className="space-y-1">
                        <div className="flex items-center justify-between text-xs">
                          <div className="flex items-center space-x-1.5 min-w-0">
                            <span className="w-2.5 h-2.5 rounded-full shrink-0" style={{ backgroundColor: item.color }} />
                            <span className="font-semibold text-text truncate">{item.symbol}</span>
                          </div>
                          <span className="font-mono font-medium text-text whitespace-nowrap">
                            ₹{formatDecimal(item.value, 1)}
                            <span className="text-text-subtle font-normal"> per ₹1 profit</span>
                          </span>
                        </div>
                        <div className="w-full h-2 rounded bg-surface-raised overflow-hidden">
                          <div
                            className="h-full rounded transition-all duration-500"
                            style={{ width: `${Math.max(4, widthPct)}%`, backgroundColor: item.color }}
                          />
                        </div>
                      </div>
                    );
                  })}
              </div>
              <p className="text-[13px] text-text-subtle">
                Sorted from lowest to highest. A longer bar means investors pay more for each ₹1 of yearly profit.
              </p>

              {/* Loss-making note if any */}
              {peData.lossMaking.length > 0 && (
                <div className="p-2 rounded bg-surface-raised border border-border text-[13px] text-text-muted">
                  <strong>Loss notice:</strong> {peData.lossMaking.map((l) => l.name).join(', ')} reported negative earnings (net loss), so P/E is not meaningful.
                </div>
              )}
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(peData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('What does P/E mean?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 4: How much profit does it keep from sales? (Net Margin) */}
        {/* =================================================================== */}
        <div
          data-testid="card-net-margin"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">
                How much profit does it keep from sales?
              </h3>
              <p className="text-[13px] text-text-subtle">Net Profit Margin (₹ kept of every ₹100 revenue)</p>
            </div>
            <button
              onClick={() => toggleTableView('net-margin')}
              className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
              title="Toggle Table View"
              aria-label="Toggle table view for net profit margin"
            >
              <Table className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Visual or Table */}
          {!marginData.available ? (
            <NotAvailableYet />
          ) : tableViews['net-margin'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">Net Margin (%)</th>
                    <th className="py-1 text-right">Kept per ₹100 Sales</th>
                  </tr>
                </thead>
                <tbody>
                  {marginData.shown.map((v) => (
                    <tr key={v.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{v.symbol}</td>
                      <td className="py-1 text-right font-mono">{formatDecimal(v.value, 1)}%</td>
                      <td className="py-1 text-right font-mono">₹{Math.round(v.value || 0)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-2.5 py-1">
              {marginData.shown.map((item) => {
                const widthPct = item.value && marginData.maxVal > 0 ? (Math.max(0, item.value) / marginData.maxVal) * 100 : 0;
                const paise = Math.round(item.value || 0);

                return (
                  <div key={item.instrument_id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center space-x-1.5">
                        <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                        <span className="font-semibold text-text">{item.symbol}</span>
                      </div>
                      <span className="font-mono text-xs font-semibold text-text">
                        ₹{paise} of every ₹100 ({formatDecimal(item.value, 1)}%)
                      </span>
                    </div>
                    <div className="w-full h-2 rounded bg-surface-raised overflow-hidden">
                      <div
                        className="h-full rounded transition-all duration-500"
                        style={{ width: `${Math.max(4, widthPct)}%`, backgroundColor: item.color }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(marginData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('Why do profit margins matter?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 5: How much debt? (Debt-to-Equity / Lender Explainer) */}
        {/* =================================================================== */}
        <div
          data-testid="card-debt"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">How much debt?</h3>
              <p className="text-[13px] text-text-subtle">
                {debtData.isLender ? 'Institutional Banking Measure' : 'Total Debt-to-Equity Ratio'}
              </p>
            </div>
            {!debtData.isLender && (
              <button
                onClick={() => toggleTableView('debt')}
                className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
                title="Toggle Table View"
                aria-label="Toggle table view for debt"
              >
                <Table className="w-3.5 h-3.5" />
              </button>
            )}
          </div>

          {/* Visual or Lender Explainer */}
          {debtData.isLender ? (
            <div className="p-3.5 rounded bg-surface-raised border border-border space-y-2">
              <div className="flex items-center space-x-2 text-xs font-semibold text-text">
                <ShieldCheck className="w-4 h-4 text-primary" />
                <span>Not applicable for banking &amp; lending institutions</span>
              </div>
              <p className="text-xs text-text-muted leading-relaxed">
                Banks and NBFCs borrow money (via deposits and bonds) and lend it to earn an interest margin as their core business. Standard debt-to-equity ratios do not reflect commercial solvency for financial lenders.
              </p>
            </div>
          ) : !debtData.available ? (
            <NotAvailableYet />
          ) : tableViews['debt'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">Debt-to-Equity</th>
                  </tr>
                </thead>
                <tbody>
                  {debtData.shown.map((v) => (
                    <tr key={v.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{v.symbol}</td>
                      <td className="py-1 text-right font-mono">{formatDecimal(v.value, 2)}x</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-2.5 py-1">
              {debtData.shown.map((item) => {
                const widthPct = item.value && debtData.maxVal > 0 ? (item.value / debtData.maxVal) * 100 : 0;
                return (
                  <div key={item.instrument_id} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <div className="flex items-center space-x-1.5">
                        <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                        <span className="font-semibold text-text">{item.symbol}</span>
                      </div>
                      <span className="font-mono text-xs font-semibold text-text">
                        {formatDecimal(item.value, 2)}x
                      </span>
                    </div>
                    <div className="w-full h-2 rounded bg-surface-raised overflow-hidden">
                      <div
                        className="h-full rounded transition-all duration-500"
                        style={{ width: `${Math.max(4, widthPct)}%`, backgroundColor: item.color }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(debtData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('What is debt to equity ratio?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 6: Who owns it? (Ownership Stacked Bar) */}
        {/* =================================================================== */}
        <div
          data-testid="card-ownership"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">Who owns it?</h3>
              <p className="text-[13px] text-text-subtle">Shareholding Pattern (Latest Public Filing)</p>
            </div>
            <button
              onClick={() => toggleTableView('ownership')}
              className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
              title="Toggle Table View"
              aria-label="Toggle table view for ownership"
            >
              <Table className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Visual or Table */}
          {!ownershipData.available ? (
            <NotAvailableYet />
          ) : tableViews['ownership'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">Promoter</th>
                    <th className="py-1 text-right">FII</th>
                    <th className="py-1 text-right">DII</th>
                    <th className="py-1 text-right">Public</th>
                  </tr>
                </thead>
                <tbody>
                  {ownershipData.shown.map((i) => (
                    <tr key={i.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{i.symbol}</td>
                      <td className="py-1 text-right font-mono">{i.promoter !== null ? `${formatDecimal(i.promoter, 1)}%` : '—'}</td>
                      <td className="py-1 text-right font-mono">{i.fii !== null ? `${formatDecimal(i.fii, 1)}%` : '—'}</td>
                      <td className="py-1 text-right font-mono">{i.dii !== null ? `${formatDecimal(i.dii, 1)}%` : '—'}</td>
                      <td className="py-1 text-right font-mono">{i.public !== null ? `${formatDecimal(i.public, 1)}%` : '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-2.5 py-1">
              {ownershipData.shown.map((item) => (
                <div key={item.instrument_id} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <div className="flex items-center space-x-1.5">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} />
                      <span className="font-semibold text-text">{item.symbol}</span>
                    </div>
                    <span className="text-[13px] text-text-muted font-mono">
                      Promoter: {item.promoter !== null ? `${formatDecimal(item.promoter, 1)}%` : '—'} | FII:{' '}
                      {item.fii !== null ? `${formatDecimal(item.fii, 1)}%` : '—'}
                    </span>
                  </div>
                  {/* Multi-segment stacked bar */}
                  <div className="w-full h-2 rounded bg-surface-raised overflow-hidden flex">
                    {item.promoter !== null && (
                      <div style={{ width: `${item.promoter}%` }} className="h-full bg-primary" title={`Promoter: ${item.promoter}%`} />
                    )}
                    {item.fii !== null && (
                      <div style={{ width: `${item.fii}%` }} className="h-full bg-warning" title={`FII: ${item.fii}%`} />
                    )}
                    {item.dii !== null && (
                      <div style={{ width: `${item.dii}%` }} className="h-full bg-success" title={`DII: ${item.dii}%`} />
                    )}
                    {item.public !== null && (
                      <div style={{ width: `${item.public}%` }} className="h-full bg-text-subtle/40" title={`Public: ${item.public}%`} />
                    )}
                    {item.notSplit > 0.05 && (
                      <div
                        data-testid="ownership-not-split"
                        style={{ width: `${item.notSplit}%` }}
                        className="h-full bg-surface-raised border-l border-dashed border-border"
                        title={`Not split out in the annual report: ${formatDecimal(item.notSplit, 1)}%`}
                      />
                    )}
                  </div>
                </div>
              ))}
              <div className="flex items-center justify-between text-[13px] text-text-subtle pt-1 font-mono">
                <span className="flex items-center space-x-1">
                  <span className="w-2 h-2 rounded-xs bg-primary inline-block" />
                  <span>Promoter</span>
                </span>
                <span className="flex items-center space-x-1">
                  <span className="w-2 h-2 rounded-xs bg-warning inline-block" />
                  <span>Foreign (FII)</span>
                </span>
                <span className="flex items-center space-x-1">
                  <span className="w-2 h-2 rounded-xs bg-success inline-block" />
                  <span>Domestic (DII)</span>
                </span>
                <span className="flex items-center space-x-1">
                  <span className="w-2 h-2 rounded-xs bg-text-subtle/40 inline-block" />
                  <span>Public</span>
                </span>
                <span className="flex items-center space-x-1">
                  <span className="w-2 h-2 rounded-xs bg-surface-raised border border-dashed border-border inline-block" />
                  <span>Not split in report</span>
                </span>
              </div>
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(ownershipData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('Who are promoters and FIIs?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 7: How bumpy has the price been? (Volatility + 52W Range) */}
        {/* =================================================================== */}
        <div
          data-testid="card-volatility"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">How bumpy has the price been?</h3>
              <p className="text-[13px] text-text-subtle">Where today's price sits in its 52-week range, and how much it typically moves in a year</p>
            </div>
            <button
              onClick={() => toggleTableView('volatility')}
              className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
              title="Toggle Table View"
              aria-label="Toggle table view for volatility"
            >
              <Table className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Visual or Table */}
          {tableViews['volatility'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">Volatility (1Y)</th>
                    <th className="py-1 text-right">Beta to Nifty</th>
                  </tr>
                </thead>
                <tbody>
                  {volatilityData.items.map((i) => (
                    <tr key={i.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{i.symbol}</td>
                      <td className="py-1 text-right font-mono">
                        {i.volatility !== null && i.volatility !== undefined ? `${formatDecimal(i.volatility, 1)}%` : '—'}
                      </td>
                      <td className="py-1 text-right font-mono">
                        {i.beta !== null && i.beta !== undefined ? formatDecimal(i.beta, 2) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-4 py-1" data-testid="volatility-bars">
              {volatilityData.items.map((item) => {
                const hasVol = item.volatility !== null && item.volatility !== undefined;
                const vol = hasVol ? Number(item.volatility) : 0;
                const swingFill = Math.min(100, (vol / SWING_SCALE_MAX) * 100);
                return (
                  <div key={item.instrument_id} className="space-y-2.5">
                    <div className="flex items-center gap-1.5 text-sm">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} aria-hidden="true" />
                      <span className="font-semibold text-text">{item.symbol}</span>
                    </div>

                    {/* 1. Where the price is now, as a share of the 52-week range (0% = low, 100% = high) */}
                    <div className="space-y-1" data-testid={`range-${item.symbol}`}>
                      <div className="flex items-baseline justify-between gap-2 text-[13px]">
                        <span className="text-text-muted">Price now, within its 52-week range</span>
                        <span className="font-semibold text-text tabular-nums">
                          {item.rangePosition !== null ? `${formatDecimal(item.rangePosition, 0)}%` : 'Not available'}
                        </span>
                      </div>
                      <div
                        className="h-2.5 w-full rounded-full bg-surface-raised border border-border overflow-hidden"
                        role="meter"
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={item.rangePosition ?? undefined}
                        aria-label={`${item.symbol} price position in its 52-week range`}
                      >
                        {item.rangePosition !== null && (
                          <div className="h-full rounded-full" style={{ width: `${item.rangePosition}%`, backgroundColor: item.color }} />
                        )}
                      </div>
                      <div className="flex justify-between text-[13px] text-text-subtle">
                        <span>0% = 52-week low</span>
                        <span>100% = 52-week high</span>
                      </div>
                    </div>

                    {/* 2. Typical yearly swing (annualised volatility), on a 0 to 60% scale */}
                    <div className="space-y-1" data-testid={`swing-${item.symbol}`}>
                      <div className="flex items-baseline justify-between gap-2 text-[13px]">
                        <span className="text-text-muted">Typical yearly swing</span>
                        <span className="font-semibold text-text tabular-nums">
                          {hasVol ? `±${formatDecimal(vol, 1)}%` : 'Not available'}
                        </span>
                      </div>
                      <div
                        className="h-2.5 w-full rounded-full bg-surface-raised border border-border overflow-hidden"
                        role="meter"
                        aria-valuemin={0}
                        aria-valuemax={SWING_SCALE_MAX}
                        aria-valuenow={hasVol ? vol : undefined}
                        aria-label={`${item.symbol} typical yearly price swing`}
                      >
                        {hasVol && (
                          <div className="h-full rounded-full" style={{ width: `${swingFill}%`, backgroundColor: item.color }} />
                        )}
                      </div>
                      <div className="flex justify-between text-[13px] text-text-subtle">
                        <span>{hasVol ? `About ₹${Math.round(vol)} up or down on every ₹100` : 'No price history'}</span>
                        <span>scale 0–{SWING_SCALE_MAX}%</span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(volatilityData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('What is stock volatility and beta?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>

        {/* =================================================================== */}
        {/* Card 8: Does it pay dividends? (Dividend Yield) */}
        {/* =================================================================== */}
        <div
          data-testid="card-dividends"
          className="p-4 rounded-lg border border-border bg-surface flex flex-col gap-3"
        >
          <div className="flex items-start justify-between">
            <div>
              <h3 className="text-sm font-semibold text-text">Does it pay dividends?</h3>
              <p className="text-[13px] text-text-subtle">How much cash the company pays out each year, compared with its share price</p>
            </div>
            <button
              onClick={() => toggleTableView('dividends')}
              className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised border border-border"
              title="Toggle Table View"
              aria-label="Toggle table view for dividend yield"
            >
              <Table className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Visual or Table */}
          {!dividendData.available ? (
            <NotAvailableYet />
          ) : tableViews['dividends'] ? (
            <div className="overflow-x-auto text-xs font-mono py-1">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-subtle">
                    <th className="py-1">Company</th>
                    <th className="py-1 text-right">Dividend Yield</th>
                  </tr>
                </thead>
                <tbody>
                  {dividendData.shown.map((v) => (
                    <tr key={v.instrument_id} className="border-b border-border/50">
                      <td className="py-1 font-semibold text-text">{v.symbol}</td>
                      <td className="py-1 text-right font-mono">
                        {v.value !== null && v.value > 0 ? `${formatDecimal(v.value, 2)}%` : 'No dividend'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="space-y-4 py-1" data-testid="dividend-bars">
              {dividendData.shown.map((item) => {
                const y = item.value ?? 0;
                const paysDividend = item.value !== null && y > 0;
                const fill = Math.min(100, (y / YIELD_SCALE_MAX) * 100);
                return (
                  <div key={item.instrument_id} className="space-y-2.5">
                    <div className="flex items-center gap-1.5 text-sm">
                      <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.color }} aria-hidden="true" />
                      <span className="font-semibold text-text">{item.symbol}</span>
                    </div>

                    {/* Dividend yield on a 0 to 5% scale */}
                    <div className="space-y-1" data-testid={`yield-${item.symbol}`}>
                      <div className="flex items-baseline justify-between gap-2 text-[13px]">
                        <span className="text-text-muted">Dividend yield</span>
                        <span className="font-semibold text-text tabular-nums">
                          {paysDividend ? `${formatDecimal(y, 2)}%` : 'No dividend'}
                        </span>
                      </div>
                      <div
                        className="h-2.5 w-full rounded-full bg-surface-raised border border-border overflow-hidden"
                        role="meter"
                        aria-valuemin={0}
                        aria-valuemax={YIELD_SCALE_MAX}
                        aria-valuenow={y}
                        aria-label={`${item.symbol} dividend yield`}
                      >
                        {paysDividend && (
                          <div className="h-full rounded-full" style={{ width: `${Math.max(1.5, fill)}%`, backgroundColor: item.color }} />
                        )}
                      </div>
                      <div className="flex justify-between text-[13px] text-text-subtle">
                        <span>0%</span>
                        <span>scale 0–{YIELD_SCALE_MAX}%</span>
                      </div>
                    </div>

                    {/* What it means in rupees */}
                    <div
                      className="flex items-baseline justify-between gap-3 rounded-control bg-surface-raised border border-border px-3 py-2 text-[13px]"
                      data-testid={`dividend-rupees-${item.symbol}`}
                    >
                      <span className="text-text-muted">On ₹10,000 invested</span>
                      <span className="text-text">
                        <span className="font-semibold tabular-nums">
                          {paysDividend ? `about ₹${Math.round(y * 100).toLocaleString('en-IN')} a year` : '₹0 a year'}
                        </span>
                        {item.period && <span className="text-text-subtle"> · {item.period} dividend</span>}
                      </span>
                    </div>
                  </div>
                );
              })}
              <p className="text-[13px] text-text-subtle">
                Yield = yearly dividend per share ÷ today's share price. It changes when the price moves.
              </p>
            </div>
          )}

          {/* Reading line & Action Footer */}
          <div className="mt-auto pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-muted">
            <span className="leading-relaxed pr-2">{tidySentence(dividendData.readingLine)}</span>
            <button
              onClick={() => onAskQuestion && onAskQuestion('What is dividend yield?')}
              className="flex-shrink-0 text-primary hover:underline flex items-center space-x-0.5"
            >
              <span>Explain</span>
              <MessageCircle className="w-3 h-3" />
            </button>
          </div>
        </div>
      </div>
    </section>
  );
};

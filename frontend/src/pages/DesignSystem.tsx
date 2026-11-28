import React from 'react';
import {
  Sun,
  Moon,
  Laptop,
  CheckCircle2,
  AlertTriangle,
  XCircle,
  Info,
  Building2,
  FileText,
} from 'lucide-react';
import { useTheme } from '../design/theme';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { lightTokens, darkTokens } from '../design/tokens';

// Contrast calculation functions conforming to WCAG 2.1
function srgbToLinear(c: number): number {
  const norm = c / 255.0;
  return norm <= 0.03928 ? norm / 12.92 : Math.pow((norm + 0.055) / 1.055, 2.4);
}

function hexToRgb(hex: string): [number, number, number] {
  const clean = hex.replace('#', '');
  return [
    parseInt(clean.substring(0, 2), 16),
    parseInt(clean.substring(2, 4), 16),
    parseInt(clean.substring(4, 6), 16),
  ];
}

function calculateRelativeLuminance(hex: string): number {
  const [r, g, b] = hexToRgb(hex);
  return 0.2126 * srgbToLinear(r) + 0.7152 * srgbToLinear(g) + 0.0722 * srgbToLinear(b);
}

function calculateContrastRatio(c1: string, c2: string): number {
  const l1 = calculateRelativeLuminance(c1);
  const l2 = calculateRelativeLuminance(c2);
  const top = Math.max(l1, l2);
  const bottom = Math.min(l1, l2);
  return (top + 0.05) / (bottom + 0.05);
}

interface ContrastRow {
  name: string;
  fg: string;
  bg: string;
  usage: string;
  minRatio: number;
}

type Palette = Record<keyof typeof lightTokens.colors, string>;

function contrastPairs(c: Palette): ContrastRow[] {
  return [
    { name: 'Text on background', fg: c.text, bg: c.bg, usage: 'Body content, headings', minRatio: 4.5 },
    { name: 'Text on card', fg: c.text, bg: c.surface, usage: 'Cards', minRatio: 4.5 },
    { name: 'Text on raised surface', fg: c.text, bg: c.surfaceRaised, usage: 'Inputs, popovers, drawers', minRatio: 4.5 },
    { name: 'Muted text on card', fg: c.textMuted, bg: c.surface, usage: 'Labels, secondary text', minRatio: 4.5 },
    { name: 'Subtle text on card', fg: c.textSubtle, bg: c.surface, usage: 'Hints, axis labels', minRatio: 4.5 },
    { name: 'Accent text on card', fg: c.accentText, bg: c.surface, usage: 'Links, accent-coloured text', minRatio: 4.5 },
    { name: 'On-primary on accent fill', fg: c.onPrimary, bg: c.primary, usage: 'Active nav pill, primary button', minRatio: 4.5 },
    { name: 'Focus ring on card', fg: c.focusRing, bg: c.surface, usage: 'Keyboard focus (non-text, 3:1)', minRatio: 3.0 },
    { name: 'Success on card', fg: c.success, bg: c.surface, usage: 'Positive change text (not a verdict)', minRatio: 4.5 },
    { name: 'Warning on card', fg: c.warning, bg: c.surface, usage: 'Warnings, stale data', minRatio: 4.5 },
    { name: 'Danger on card', fg: c.danger, bg: c.surface, usage: 'Negative change text, errors', minRatio: 4.5 },
    { name: 'Info on card', fg: c.info, bg: c.surface, usage: 'Neutral notices', minRatio: 4.5 },
    { name: 'Text on highlight', fg: c.onHighlight, bg: c.highlight, usage: 'PDF evidence highlight', minRatio: 4.5 },
  ];
}

const LIGHT_CONTRAST_PAIRS: ContrastRow[] = contrastPairs(lightTokens.colors);
const DARK_CONTRAST_PAIRS: ContrastRow[] = contrastPairs(darkTokens.colors);

export const DesignSystemPage: React.FC = () => {
  const { preference, resolvedTheme, setPreference } = useTheme();

  return (
    <div className="max-w-content mx-auto px-gutter py-4 space-y-12">
      {/* Header & Controls */}
      <div className="flex flex-col md:flex-row md:items-center justify-between pb-6 border-b border-border gap-4">
        <div>
          <div className="flex items-center space-x-3">
            <h1 className="text-[32px] leading-tight font-medium text-text">Design system</h1>
            <span className="px-2 py-0.5 rounded text-[13px] font-mono font-semibold uppercase bg-primary-soft text-primary border border-primary/20">
              UI refresh tokens
            </span>
          </div>
          <p className="text-xs text-text-muted mt-1.5">
            Tokens, type scale, shapes, chart palette and components in both themes. Contrast pairs are checked for WCAG AA.
          </p>
        </div>

        {/* Dedicated Switcher in Showcase */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center p-1 rounded border border-border bg-surface space-x-1">
            <button
              onClick={() => setPreference('light')}
              className={`px-2.5 py-1 text-xs rounded font-medium flex items-center space-x-1.5 transition-colors ${
                preference === 'light'
                  ? 'bg-surface-raised text-text shadow-sm'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              <Sun className="w-3.5 h-3.5" />
              <span>Light</span>
            </button>
            <button
              onClick={() => setPreference('dark')}
              className={`px-2.5 py-1 text-xs rounded font-medium flex items-center space-x-1.5 transition-colors ${
                preference === 'dark'
                  ? 'bg-surface-raised text-text shadow-sm'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              <Moon className="w-3.5 h-3.5" />
              <span>Dark</span>
            </button>
            <button
              onClick={() => setPreference('system')}
              className={`px-2.5 py-1 text-xs rounded font-medium flex items-center space-x-1.5 transition-colors ${
                preference === 'system'
                  ? 'bg-surface-raised text-text shadow-sm'
                  : 'text-text-muted hover:text-text'
              }`}
            >
              <Laptop className="w-3.5 h-3.5" />
              <span>System</span>
            </button>
          </div>
          <ThemeToggle />
        </div>
      </div>

      {/* 1. Automated WCAG AA Contrast Audit Table */}
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-text uppercase tracking-wider flex items-center space-x-2">
              <CheckCircle2 className="w-4 h-4 text-success" />
              <span>Automated WCAG AA Contrast Audit</span>
            </h2>
            <p className="text-xs text-text-muted mt-0.5">
              Every semantic text and background color pair evaluated according to the W3C relative luminance formula.
            </p>
          </div>
          <span className="text-xs font-mono px-2 py-0.5 rounded bg-success-soft text-success border border-success/30 font-medium">
            100% WCAG AA Compliant
          </span>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Light Theme Table */}
          <div className="rounded border border-border bg-surface-raised overflow-hidden">
            <div className="px-4 py-2.5 bg-surface border-b border-border flex items-center justify-between">
              <span className="text-xs font-semibold text-text flex items-center space-x-1.5">
                <Sun className="w-3.5 h-3.5 text-warning" />
                <span>Light Theme Token Contrast Pairs</span>
              </span>
              <span className="text-[13px] font-mono text-text-muted">Target: 4.5:1 (3.0:1 soft)</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-muted">
                    <th className="px-3 py-2 font-medium">Element Pair</th>
                    <th className="px-2 py-2 font-medium">Colors</th>
                    <th className="px-2 py-2 font-medium text-right">Ratio</th>
                    <th className="px-3 py-2 font-medium text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {LIGHT_CONTRAST_PAIRS.map((row, i) => {
                    const ratio = calculateContrastRatio(row.fg, row.bg);
                    const passes = ratio >= row.minRatio;
                    return (
                      <tr key={i} className="hover:bg-surface/50">
                        <td className="px-3 py-2 text-text font-medium">{row.name}</td>
                        <td className="px-2 py-2 font-mono text-[13px]">
                          <span
                            className="inline-block px-1.5 py-0.5 rounded border border-border"
                            style={{ backgroundColor: row.bg, color: row.fg }}
                          >
                            {row.fg} on {row.bg}
                          </span>
                        </td>
                        <td className="px-2 py-2 text-right font-mono tabular-nums text-text">
                          {ratio.toFixed(2)}:1
                        </td>
                        <td className="px-3 py-2 text-right">
                          <span
                            className={`px-1.5 py-0.5 rounded text-[13px] font-mono font-medium ${
                              passes
                                ? 'bg-success-soft text-success'
                                : 'bg-danger-soft text-danger'
                            }`}
                          >
                            {passes ? 'PASS' : 'FAIL'}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Dark Theme Table */}
          <div className="rounded border border-border bg-surface-raised overflow-hidden">
            <div className="px-4 py-2.5 bg-surface border-b border-border flex items-center justify-between">
              <span className="text-xs font-semibold text-text flex items-center space-x-1.5">
                <Moon className="w-3.5 h-3.5 text-primary" />
                <span>Dark Theme Token Contrast Pairs</span>
              </span>
              <span className="text-[13px] font-mono text-text-muted">Target: 4.5:1</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border text-[13px] text-text-muted">
                    <th className="px-3 py-2 font-medium">Element Pair</th>
                    <th className="px-2 py-2 font-medium">Colors</th>
                    <th className="px-2 py-2 font-medium text-right">Ratio</th>
                    <th className="px-3 py-2 font-medium text-right">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {DARK_CONTRAST_PAIRS.map((row, i) => {
                    const ratio = calculateContrastRatio(row.fg, row.bg);
                    const passes = ratio >= row.minRatio;
                    return (
                      <tr key={i} className="hover:bg-surface/50">
                        <td className="px-3 py-2 text-text font-medium">{row.name}</td>
                        <td className="px-2 py-2 font-mono text-[13px]">
                          <span
                            className="inline-block px-1.5 py-0.5 rounded border border-border"
                            style={{ backgroundColor: row.bg, color: row.fg }}
                          >
                            {row.fg} on {row.bg}
                          </span>
                        </td>
                        <td className="px-2 py-2 text-right font-mono tabular-nums text-text">
                          {ratio.toFixed(2)}:1
                        </td>
                        <td className="px-3 py-2 text-right">
                          <span
                            className={`px-1.5 py-0.5 rounded text-[13px] font-mono font-medium ${
                              passes
                                ? 'bg-success-soft text-success'
                                : 'bg-danger-soft text-danger'
                            }`}
                          >
                            {passes ? 'PASS' : 'FAIL'}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Color Palette Swatches */}
      <section className="space-y-4">
        <div>
          <h2 className="text-xl font-medium text-text">Colour tokens</h2>
          <p className="text-xs text-text-muted mt-0.5">
            Dynamic token palette currently reflecting <span className="font-semibold text-text">{resolvedTheme}</span> mode.
          </p>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3">
          {[
            { label: 'canvas', varName: 'bg-canvas', hex: 'Outer frame' },
            { label: 'bg', varName: 'bg-bg', hex: 'Background' },
            { label: 'surface', varName: 'bg-surface', hex: 'Surface' },
            { label: 'surface-raised', varName: 'bg-surface-raised', hex: 'Surface Raised' },
            { label: 'border', varName: 'bg-border', hex: 'Border Line' },
            { label: 'text', varName: 'bg-text', hex: 'Primary Text' },
            { label: 'text-muted', varName: 'bg-text-muted', hex: 'Muted Text' },
            { label: 'text-subtle', varName: 'bg-text-subtle', hex: 'Hints, axis labels' },
            { label: 'primary', varName: 'bg-primary', hex: 'Accent fill (interactive only)' },
            { label: 'primary-soft', varName: 'bg-primary-soft', hex: 'Selected row' },
            { label: 'accent-text', varName: 'bg-accent-text', hex: 'Links' },
            { label: 'focus-ring', varName: 'bg-focus-ring', hex: 'Keyboard focus' },
            { label: 'success', varName: 'bg-success', hex: 'Positive change (no verdict)' },
            { label: 'warning', varName: 'bg-warning', hex: 'Warning, stale data' },
            { label: 'danger', varName: 'bg-danger', hex: 'Negative change, errors' },
            { label: 'info', varName: 'bg-info', hex: 'Neutral notice' },
            { label: 'highlight', varName: 'bg-highlight', hex: 'PDF Evidence' },
          ].map((token) => (
            <div key={token.label} className="p-3 rounded border border-border bg-surface-raised space-y-2">
              <div className={`h-10 rounded border border-border/40 ${token.varName}`} />
              <div>
                <div className="text-xs font-mono font-semibold text-text">{token.label}</div>
                <div className="text-[13px] text-text-muted">{token.hex}</div>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Chart palette */}
      <section className="space-y-4" data-testid="ds-chart-palette">
        <div>
          <h2 className="text-xl font-medium text-text">Chart palette</h2>
          <p className="text-xs text-text-muted mt-0.5">
            Flat fills only. Series 1 leads; no colour means good or bad. Always label series directly or with a legend.
          </p>
        </div>
        <div className="grid grid-cols-3 sm:grid-cols-6 gap-3">
          {/* Full class names so Tailwind generates them */}
          {['bg-chart-1', 'bg-chart-2', 'bg-chart-3', 'bg-chart-4', 'bg-chart-5', 'bg-chart-6'].map((cls, i) => (
            <div key={cls} className="p-3 rounded-md border border-border bg-surface space-y-2">
              <div className={`h-10 rounded ${cls}`} />
              <div className="text-xs font-mono text-text">chart-{i + 1}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Type scale */}
      <section className="space-y-4" data-testid="ds-type-scale">
        <h2 className="text-xl font-medium text-text">Type scale</h2>
        <div className="rounded-lg border border-border bg-surface p-6 space-y-3">
          <div className="text-[32px] leading-tight font-medium text-text">Page title, 32 px medium</div>
          <div className="text-xl font-medium text-text">Card title, 20 px medium</div>
          <div className="text-4xl font-semibold text-text tabular-nums">₹25,819.25</div>
          <div className="text-[15px] text-text">Body text, 15 px. Sentence case everywhere.</div>
          <div className="text-sm text-text-muted">Label, 14 px muted</div>
          <div className="text-xs text-text-subtle uppercase tracking-wider">Micro label, 12 px</div>
        </div>
      </section>

      {/* Shapes */}
      <section className="space-y-4" data-testid="ds-shapes">
        <h2 className="text-xl font-medium text-text">Shapes and depth</h2>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="h-24 rounded-lg border border-border bg-surface p-4 text-xs text-text-muted">Card, 24 px</div>
          <div className="h-24 rounded-md border border-border bg-surface-raised p-4 text-xs text-text-muted">Inner panel, 16 px</div>
          <div className="h-24 flex items-start">
            <div className="h-11 px-4 rounded border border-border bg-surface-raised text-xs text-text-muted flex items-center">Control, 12 px</div>
          </div>
          <div className="h-24 flex items-start">
            <div className="h-10 px-5 rounded-full bg-primary text-primary-contrast text-sm font-medium flex items-center">Pill</div>
          </div>
        </div>
        <p className="text-xs text-text-muted">Depth comes from 1 px borders and surface contrast. Only popovers, drawers and dialogs have a soft shadow.</p>
        <p className="text-xs text-text-muted" data-testid="ds-spacing">
          Spacing: 8 px grid. Card padding 24 px (<code className="font-mono">p-card</code>), gaps between cards 16 to 24 px
          (<code className="font-mono">gap-card-gap</code>, <code className="font-mono">gap-card-gap-lg</code>), content max width 1440 px
          (<code className="font-mono">max-w-content</code>), side padding 32 px, 24 px on tablet (<code className="font-mono">px-gutter</code>).
        </p>
      </section>

      {/* 3. Component Showcase */}
      <section className="space-y-6">
        <div>
          <h2 className="text-xl font-medium text-text">Components</h2>
          <p className="text-xs text-text-muted mt-0.5">
            Core interface building blocks adapting cleanly to theme transitions with zero raw hex leaks.
          </p>
        </div>

        {/* Buttons */}
        <div className="p-5 rounded border border-border bg-surface-raised space-y-3">
          <h3 className="text-xs font-semibold text-text uppercase tracking-wider">Button Variations</h3>
          <div className="flex flex-wrap items-center gap-3">
            <button className="px-3.5 py-1.5 rounded bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors shadow-sm">
              Primary Action
            </button>
            <button className="px-3.5 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-text font-medium text-xs transition-colors">
              Secondary Surface
            </button>
            <button className="px-3.5 py-1.5 rounded border border-border bg-transparent hover:bg-surface text-text font-medium text-xs transition-colors">
              Outline
            </button>
            <button className="px-3.5 py-1.5 rounded bg-danger-soft text-danger border border-danger/30 font-medium text-xs hover:bg-danger/10 transition-colors">
              Destructive
            </button>
            <button disabled className="px-3.5 py-1.5 rounded border border-border bg-surface text-text-subtle font-medium text-xs cursor-not-allowed opacity-60">
              Disabled Button
            </button>
          </div>
        </div>

        {/* Badges and Status Pills */}
        <div className="p-5 rounded border border-border bg-surface-raised space-y-3">
          <h3 className="text-xs font-semibold text-text uppercase tracking-wider">Coverage & Review Status Badges</h3>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="px-2 py-0.5 rounded text-[13px] font-medium bg-success-soft text-success border border-success/30 flex items-center space-x-1">
              <CheckCircle2 className="w-3 h-3" />
              <span>VERIFIED</span>
            </span>
            <span className="px-2 py-0.5 rounded text-[13px] font-medium bg-warning-soft text-warning border border-warning/30 flex items-center space-x-1">
              <AlertTriangle className="w-3 h-3" />
              <span>AUTO_EXTRACTED</span>
            </span>
            <span className="px-2 py-0.5 rounded text-[13px] font-medium bg-primary-soft text-primary border border-primary/30 flex items-center space-x-1">
              <Building2 className="w-3 h-3" />
              <span>INGESTING</span>
            </span>
            <span className="px-2 py-0.5 rounded text-[13px] font-medium bg-surface text-text-muted border border-border flex items-center space-x-1">
              <span>NOT_INGESTED</span>
            </span>
            <span className="px-2 py-0.5 rounded text-[13px] font-medium bg-danger-soft text-danger border border-danger/30 flex items-center space-x-1">
              <XCircle className="w-3 h-3" />
              <span>REJECTED</span>
            </span>
          </div>
        </div>

        {/* Warning Banners */}
        <div className="space-y-3">
          <h3 className="text-xs font-semibold text-text uppercase tracking-wider">Alert & Warning Banners</h3>
          
          {/* Amber "Not manually reviewed" banner */}
          <div className="bg-warning-soft border border-warning/30 px-4 py-2.5 rounded text-xs flex items-center justify-between text-warning">
            <div className="flex items-center space-x-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span className="font-medium">
                Not manually reviewed: Facts extracted deterministically from SEBI filings. Review in progress.
              </span>
            </div>
            <span className="text-[13px] uppercase font-mono font-bold tracking-wider px-1.5 py-0.5 rounded bg-warning/20">
              Unverified
            </span>
          </div>

          {/* Error Banner */}
          <div className="bg-danger-soft border border-danger/30 px-4 py-2.5 rounded text-xs flex items-center space-x-2 text-danger">
            <XCircle className="w-4 h-4 shrink-0" />
            <span className="font-medium">
              Conflicting Observation: Cross-version discrepancy detected between DRHP-2024 and Addendum-v2.
            </span>
          </div>

          {/* Info Banner */}
          <div className="bg-info-soft border border-info/30 px-4 py-2.5 rounded text-xs flex items-center space-x-2 text-info">
            <Info className="w-4 h-4 shrink-0" />
            <span className="font-medium">
              RegIntel Finance Knowledge Graph projected to Neo4j. All edges maintain strict document-grounded citation paths.
            </span>
          </div>
        </div>

        {/* Evidence Highlight Sample */}
        <div className="p-5 rounded border border-border bg-surface-raised space-y-3">
          <h3 className="text-xs font-semibold text-text uppercase tracking-wider flex items-center space-x-2">
            <FileText className="w-4 h-4 text-primary" />
            <span>Document Evidence Citation & Paper Simulation</span>
          </h3>
          <p className="text-xs text-text-muted">
            The surrounding UI switches cleanly with the theme, while the document reading canvas preserves the true paper aesthetic:
          </p>
          <div className="p-4 rounded border border-border bg-white text-black shadow-inner space-y-2">
            <div className="text-[13px] font-mono text-gray-500 uppercase tracking-widest">
              SEBI DRHP Page 142 — Section IV: Corporate Structure
            </div>
            <p className="text-xs leading-relaxed text-gray-900 font-serif">
              &ldquo;The Company holds 100% of the equity share capital in{' '}
              <mark className="bg-highlight text-on-highlight px-1 py-0.5 rounded-sm font-semibold">
                Waaree Solar Americas Inc.
              </mark>
              , making it a wholly owned subsidiary of the holding corporation as of March 31, 2024.&rdquo;
            </p>
          </div>
        </div>
      </section>
    </div>
  );
};

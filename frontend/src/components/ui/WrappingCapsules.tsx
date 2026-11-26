import React, { useLayoutEffect, useRef, useState } from 'react';

export interface CapsuleItem {
  key: string;
  label: React.ReactNode;
  title?: string;
  active?: boolean;
  onClick: () => void;
  testId?: string;
}

const pill = (active?: boolean, size: 'md' | 'sm' = 'md') =>
  `${size === 'sm' ? 'h-8 px-3 text-[13px]' : 'h-9 px-4 text-sm'} rounded-full border whitespace-nowrap inline-flex items-center gap-2 transition-colors focus-visible:outline-none ${
    active
      ? 'bg-primary text-primary-contrast border-primary font-medium'
      : 'bg-surface-raised text-text-muted border-border hover:text-text hover:bg-surface'
  }`;

/**
 * A flowing row of capsules that wraps instead of scrolling. With `maxRows`, items beyond that
 * many rows are folded behind a "More" pill (an invisible copy of the row is measured to decide).
 */
export const WrappingCapsules: React.FC<{
  items: CapsuleItem[];
  maxRows?: number;
  ariaLabel: string;
  testId?: string;
  /** sm: a quieter, smaller row (used for the companies under a sector) */
  size?: 'md' | 'sm';
}> = ({ items, maxRows, ariaLabel, testId, size = 'md' }) => {
  const [expanded, setExpanded] = useState(false);
  const [visibleCount, setVisibleCount] = useState(items.length);
  const measureRef = useRef<HTMLDivElement>(null);
  const signature = items.map((i) => i.key).join('|');

  useLayoutEffect(() => setExpanded(false), [signature]);

  useLayoutEffect(() => {
    if (!maxRows) return;
    const box = measureRef.current;
    if (!box) return;
    const measure = () => {
      const kids = [...box.children] as HTMLElement[];
      const tops = [...new Set(kids.map((k) => k.offsetTop))].sort((a, b) => a - b);
      if (tops.length <= maxRows) {
        setVisibleCount(items.length);
        return;
      }
      const limitTop = tops[maxRows - 1];
      const fit = kids.filter((k) => k.offsetTop <= limitTop).length;
      // The last item of the final row gives way to the More pill (which is the measured last child)
      setVisibleCount(Math.max(1, fit - 2));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(box);
    return () => ro.disconnect();
  }, [signature, maxRows, items.length]);

  const folded = Boolean(maxRows) && !expanded && visibleCount < items.length;
  const shown = folded ? items.slice(0, visibleCount) : items;
  // Keep the active item visible even when it falls past the fold
  const activeHidden = folded ? items.slice(visibleCount).find((i) => i.active) : undefined;

  const render = (i: CapsuleItem) => (
    <button
      key={i.key}
      type="button"
      onClick={i.onClick}
      title={i.title}
      aria-pressed={Boolean(i.active)}
      className={pill(i.active, size)}
      data-testid={i.testId}
    >
      {i.label}
    </button>
  );

  return (
    <div className="relative" data-testid={testId}>
      <div role="group" aria-label={ariaLabel} className="flex flex-wrap gap-2">
        {shown.map(render)}
        {activeHidden && render(activeHidden)}
        {folded && (
          <button type="button" className={pill(false, size)} onClick={() => setExpanded(true)} aria-expanded={false}>
            More ({items.length - visibleCount - (activeHidden ? 1 : 0)})
          </button>
        )}
        {maxRows && expanded && visibleCount < items.length && (
          <button type="button" className={pill(false, size)} onClick={() => setExpanded(false)} aria-expanded>
            Less
          </button>
        )}
      </div>
      {maxRows && (
        <div
          ref={measureRef}
          aria-hidden="true"
          className="flex flex-wrap gap-2 absolute inset-x-0 top-0 invisible pointer-events-none"
        >
          {items.map((i) => (
            <span key={i.key} className={pill(i.active, size)}>
              {i.label}
            </span>
          ))}
          <span className={pill(false, size)}>More (99)</span>
        </div>
      )}
    </div>
  );
};

import React from 'react';

/**
 * RegIntel Finance logo mark: our own simple mark (accent circle with an "R").
 * Colours come from the design tokens, so it follows the theme.
 */
export const LogoMark: React.FC<{ className?: string }> = ({ className = 'w-9 h-9' }) => (
  <svg viewBox="0 0 36 36" className={className} role="img" aria-hidden="true" focusable="false">
    <circle cx="18" cy="18" r="18" fill="var(--primary)" />
    {/* Stylised R: stem, bowl and leg */}
    <path
      d="M12.5 26V10h6.2c3.1 0 5.1 1.8 5.1 4.6 0 2.2-1.3 3.8-3.4 4.3L24 26"
      fill="none"
      stroke="var(--on-primary)"
      strokeWidth="2.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
    <path d="M12.5 18.9h6" fill="none" stroke="var(--on-primary)" strokeWidth="2.6" strokeLinecap="round" />
  </svg>
);

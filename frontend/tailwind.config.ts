import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        canvas: 'var(--canvas)',
        bg: 'var(--bg)',
        surface: 'var(--surface)',
        'surface-raised': 'var(--surface-raised)',
        border: 'var(--border)',
        text: {
          DEFAULT: 'var(--text)',
          muted: 'var(--text-muted)',
          subtle: 'var(--text-subtle)',
        },
        primary: {
          DEFAULT: 'var(--primary)',
          hover: 'var(--primary-hover)',
          soft: 'var(--primary-soft)',
          contrast: 'var(--on-primary)',
        },
        success: {
          DEFAULT: 'var(--success)',
          soft: 'var(--success-soft)',
        },
        warning: {
          DEFAULT: 'var(--warning)',
          soft: 'var(--warning-soft)',
        },
        danger: {
          DEFAULT: 'var(--danger)',
          soft: 'var(--danger-soft)',
        },
        info: {
          DEFAULT: 'var(--info)',
          soft: 'var(--info-soft)',
        },
        highlight: 'var(--highlight)',
        'on-highlight': 'var(--on-highlight)',
        'accent-text': 'var(--accent-text)',
        'focus-ring': 'var(--focus-ring)',
        chart: {
          1: 'var(--chart-1)',
          2: 'var(--chart-2)',
          3: 'var(--chart-3)',
          4: 'var(--chart-4)',
          5: 'var(--chart-5)',
          6: 'var(--chart-6)',
        },
      },
      // Accent-coloured TEXT uses --accent-text, which passes AA in both themes. Fills
      // (bg-primary), borders and rings keep the lime --primary.
      textColor: {
        primary: {
          DEFAULT: 'var(--accent-text)',
          hover: 'var(--accent-text)',
          soft: 'var(--primary-soft)',
          contrast: 'var(--on-primary)',
        },
      },
      // Spacing tokens (8 px grid). Tailwind's default 4 px scale stays available;
      // these names express the layout rules: p-card, gap-card, max-w-content, px-gutter.
      spacing: {
        card: 'var(--space-card-padding)',
        'card-gap': 'var(--space-card-gap)',
        'card-gap-lg': 'var(--space-card-gap-lg)',
        gutter: 'var(--page-gutter)',
      },
      maxWidth: {
        content: 'var(--content-max-width)',
      },
      // Type scale (UI-2c): body 16, labels 14, nothing under 13 except chart ticks
      fontSize: {
        xs: ['13px', '18px'],
        sm: ['14px', '20px'],
        base: ['16px', '24px'],
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
      // Shapes (docs/UI_THEME_SPEC.md 2.4): cards 24, inner panels 16, controls 12, pills full
      borderRadius: {
        DEFAULT: 'var(--radius-control)',
        sm: '8px',
        md: 'var(--radius-panel)',
        lg: 'var(--radius-card)',
        xl: 'var(--radius-card)',
        '2xl': 'var(--radius-card)',
        card: 'var(--radius-card)',
        panel: 'var(--radius-panel)',
        control: 'var(--radius-control)',
        badge: '9999px',
      },
      // Depth comes from 1px borders and surface contrast. Only popovers, drawers and
      // dialogs (shadow-lg and up) keep one soft shadow level.
      boxShadow: {
        '2xs': 'none',
        xs: 'none',
        sm: 'none',
        DEFAULT: 'none',
        md: 'none',
        lg: '0 8px 24px rgba(0, 0, 0, 0.18)',
        xl: '0 8px 24px rgba(0, 0, 0, 0.18)',
        '2xl': '0 8px 24px rgba(0, 0, 0, 0.18)',
      },
    },
  },
  plugins: [],
}

export default config

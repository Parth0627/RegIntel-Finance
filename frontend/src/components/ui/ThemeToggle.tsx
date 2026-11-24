import React, { useState, useRef, useEffect } from 'react';
import { Sun, Moon, Laptop, Check } from 'lucide-react';
import { useTheme, ThemePreference } from '../../design/theme';

export interface ThemeToggleProps {
  className?: string;
}

export const ThemeToggle: React.FC<ThemeToggleProps> = ({ className = '' }) => {
  const { preference, resolvedTheme, setPreference } = useTheme();
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  // Close dropdown on outside click or Escape
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    };

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
        buttonRef.current?.focus();
      }
    };

    if (isOpen) {
      document.addEventListener('mousedown', handleClickOutside);
      document.addEventListener('keydown', handleKeyDown);
    }

    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen]);

  const options: Array<{ id: ThemePreference; label: string; icon: React.ReactNode }> = [
    {
      id: 'light',
      label: 'Light',
      icon: <Sun className="w-3.5 h-3.5" />,
    },
    {
      id: 'dark',
      label: 'Dark',
      icon: <Moon className="w-3.5 h-3.5" />,
    },
    {
      id: 'system',
      label: 'System',
      icon: <Laptop className="w-3.5 h-3.5" />,
    },
  ];

  const currentIcon =
    preference === 'system' ? (
      <Laptop className="w-4 h-4" />
    ) : resolvedTheme === 'dark' ? (
      <Moon className="w-4 h-4" />
    ) : (
      <Sun className="w-4 h-4" />
    );

  return (
    <div className={`relative inline-block text-left ${className}`} ref={containerRef}>
      <button
        ref={buttonRef}
        type="button"
        id="theme-toggle-button"
        aria-label={`Current theme: ${preference}. Change theme`}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((prev) => !prev)}
        className="p-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-text transition-colors flex items-center justify-center focus:outline-none focus:ring-1 focus:ring-primary"
      >
        {currentIcon}
      </button>

      {isOpen && (
        <div
          role="menu"
          aria-orientation="vertical"
          aria-labelledby="theme-toggle-button"
          className="absolute right-0 mt-1.5 w-36 rounded border border-border bg-surface-raised shadow-lg py-1 z-50 animate-in fade-in-50 zoom-in-95 duration-100"
        >
          {options.map((opt) => {
            const isSelected = preference === opt.id;
            return (
              <button
                key={opt.id}
                role="menuitem"
                onClick={() => {
                  setPreference(opt.id);
                  setIsOpen(false);
                  buttonRef.current?.focus();
                }}
                className={`w-full px-3 py-1.5 text-xs text-left flex items-center justify-between transition-colors ${
                  isSelected
                    ? 'bg-primary-soft text-primary font-medium'
                    : 'text-text hover:bg-surface hover:text-text'
                }`}
              >
                <div className="flex items-center space-x-2">
                  <span className="text-text-muted">{opt.icon}</span>
                  <span>{opt.label}</span>
                </div>
                {isSelected && <Check className="w-3 h-3 text-primary" />}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
};


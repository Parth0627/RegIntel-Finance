/**
 * Theme Management Module for RegIntel Finance (M1.14)
 * Provides robust 'light' | 'dark' | 'system' switching,
 * localStorage persistence with try/catch, and real-time OS preference sync.
 */

import { useEffect, useState, useCallback, createContext, useContext } from 'react';
import React from 'react';

export type ThemePreference = 'light' | 'dark' | 'system';
export type ResolvedTheme = 'light' | 'dark';

const STORAGE_KEY = 'regintel_theme';

/**
 * Safely reads the stored theme preference from localStorage.
 */
export function getStoredThemePreference(): ThemePreference {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    if (val === 'light' || val === 'dark' || val === 'system') {
      return val;
    }
  } catch (err) {
    // localStorage might be blocked in strict sandboxes
  }
  // Light is the default theme; Dark and System stay selectable
  return 'light';
}

/**
 * Safely persists theme preference to localStorage.
 */
export function setStoredThemePreference(pref: ThemePreference): void {
  try {
    localStorage.setItem(STORAGE_KEY, pref);
  } catch (err) {
    // Ignore storage write errors in restricted contexts
  }
}

/**
 * Determines the current system OS preference.
 */
export function getSystemTheme(): ResolvedTheme {
  if (typeof window !== 'undefined' && window.matchMedia) {
    return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
  }
  return 'light';
}

/**
 * Resolves a ThemePreference ('light' | 'dark' | 'system') to an active 'light' or 'dark'.
 */
export function resolveTheme(pref: ThemePreference): ResolvedTheme {
  if (pref === 'system') {
    return getSystemTheme();
  }
  return pref;
}

/**
 * Applies the resolved theme to the <html> document root.
 */
export function applyThemeToDOM(theme: ResolvedTheme): void {
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', theme);
  }
}

export interface ThemeContextValue {
  preference: ThemePreference;
  resolvedTheme: ResolvedTheme;
  setPreference: (pref: ThemePreference) => void;
}

const ThemeContext = createContext<ThemeContextValue>({
  preference: 'light',
  resolvedTheme: 'light',
  setPreference: () => {},
});

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [preference, setPrefState] = useState<ThemePreference>(() => getStoredThemePreference());
  const [resolvedTheme, setResolvedTheme] = useState<ResolvedTheme>(() => resolveTheme(preference));

  const updatePreference = useCallback((nextPref: ThemePreference) => {
    setPrefState(nextPref);
    setStoredThemePreference(nextPref);
    const resolved = resolveTheme(nextPref);
    setResolvedTheme(resolved);
    applyThemeToDOM(resolved);
  }, []);

  useEffect(() => {
    // Initial sync
    const resolved = resolveTheme(preference);
    setResolvedTheme(resolved);
    applyThemeToDOM(resolved);

    // Watch OS color scheme changes live
    if (typeof window !== 'undefined' && window.matchMedia) {
      const mediaQuery = window.matchMedia('(prefers-color-scheme: dark)');
      const handleMediaChange = () => {
        if (preference === 'system') {
          const sys = mediaQuery.matches ? 'dark' : 'light';
          setResolvedTheme(sys);
          applyThemeToDOM(sys);
        }
      };

      if (mediaQuery.addEventListener) {
        mediaQuery.addEventListener('change', handleMediaChange);
        return () => mediaQuery.removeEventListener('change', handleMediaChange);
      } else if (mediaQuery.addListener) {
        // Fallback for older Safari/browsers
        mediaQuery.addListener(handleMediaChange);
        return () => mediaQuery.removeListener(handleMediaChange);
      }
    }
  }, [preference]);

  return React.createElement(
    ThemeContext.Provider,
    { value: { preference, resolvedTheme, setPreference: updatePreference } },
    children
  );
};

export function useTheme(): ThemeContextValue {
  return useContext(ThemeContext);
}


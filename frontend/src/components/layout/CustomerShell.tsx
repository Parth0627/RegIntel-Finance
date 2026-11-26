import React, { useState, useRef, useEffect, useCallback } from 'react';
import { useAuth } from '../../auth/AuthContext';
import { PRODUCT_MODULES } from '../../features';
import { ThemeToggle } from '../ui/ThemeToggle';
import { LogoMark } from '../ui/LogoMark';
import { GlobalSearch } from './GlobalSearch';
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  LogOut,
  Menu,
  ShieldAlert,
  ArrowLeft,
  X,
} from 'lucide-react';

interface CustomerShellProps {
  currentPath: string;
  onNavigate: (path: string) => void;
  children: React.ReactNode;
}

interface NavItem {
  id: string;
  path: string;
  full: string;
  short: string;
  live: boolean;
  description?: string;
  /** Extra path prefixes that belong to this item (nested pages) */
  also?: string[];
}

// Labels: full from 1360 px, short (Home, Markets, Companies, Compare, Terms, Portfolio) below
const SHORT_LABELS: Record<string, string> = {
  markets: 'Markets',
  intelligence: 'Companies',
  compare: 'Compare',
  terms: 'Terms',
  portfolio: 'Portfolio',
};

const NAV_ITEMS: NavItem[] = [
  { id: 'home', path: '/', full: 'Home', short: 'Home', live: true },
  ...PRODUCT_MODULES.map((m) => ({
    id: m.id,
    path: m.path,
    full: m.title,
    short: SHORT_LABELS[m.id] ?? m.title,
    live: m.status === 'live',
    description: m.description,
    // Individual stock pages are reached from Markets
    also: m.id === 'markets' ? ['/stock'] : undefined,
  })),
];

function isActiveItem(item: NavItem, currentPath: string): boolean {
  if (item.path === '/') return currentPath === '/';
  // Nested routes count as active too (e.g. /compare?ids=..., /stock/TCS under Markets)
  return [item.path, ...(item.also ?? [])].some((p) => currentPath.startsWith(p));
}

export const CustomerShell: React.FC<CustomerShellProps> = ({ currentPath, onNavigate, children }) => {
  const { user, role, logout, isMockMode, switchUser } = useAuth();
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const [isMobileNavOpen, setIsMobileNavOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const mobileNavRef = useRef<HTMLDivElement>(null);
  const scrollerRef = useRef<HTMLUListElement>(null);
  const [canScrollLeft, setCanScrollLeft] = useState(false);
  const [canScrollRight, setCanScrollRight] = useState(false);

  const isViewingAsAdmin = role === 'ADMIN';

  // Close menus on outside click
  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target as Node)) setIsUserMenuOpen(false);
      if (mobileNavRef.current && !mobileNavRef.current.contains(e.target as Node)) setIsMobileNavOpen(false);
    };
    if (isUserMenuOpen || isMobileNavOpen) document.addEventListener('mousedown', handleOutsideClick);
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [isUserMenuOpen, isMobileNavOpen]);

  // Scroll arrows for the capsule below 1100 px
  const updateScrollState = useCallback(() => {
    const el = scrollerRef.current;
    if (!el) return;
    setCanScrollLeft(el.scrollLeft > 2);
    setCanScrollRight(el.scrollLeft + el.clientWidth < el.scrollWidth - 2);
  }, []);
  useEffect(() => {
    updateScrollState();
    window.addEventListener('resize', updateScrollState);
    return () => window.removeEventListener('resize', updateScrollState);
  }, [updateScrollState]);
  // Keep the active item in view when the route changes
  useEffect(() => {
    scrollerRef.current?.querySelector<HTMLElement>('[aria-current="page"]')?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    updateScrollState();
    setIsMobileNavOpen(false);
  }, [currentPath, updateScrollState]);

  const scrollBy = (dx: number) => scrollerRef.current?.scrollBy({ left: dx, behavior: 'smooth' });

  const go = (item: NavItem) => {
    if (item.live) onNavigate(item.path);
  };

  const circleBtn =
    'w-10 h-10 shrink-0 rounded-full border border-border bg-surface-raised hover:bg-surface text-text transition-colors flex items-center justify-center';

  return (
    <div className="min-h-screen bg-bg flex flex-col">
      {/* Slim admin "customer view" banner */}
      {isViewingAsAdmin && (
        <div className="bg-primary-soft border-b border-border px-6 py-1.5 flex items-center justify-between text-xs z-50">
          <div className="flex items-center space-x-2 text-primary font-medium">
            <span className="w-2 h-2 rounded-full bg-primary" />
            <span>Viewing product as Administrator (&ldquo;Customer view&rdquo;)</span>
          </div>
          <button
            onClick={() => onNavigate('/admin')}
            className="px-3 py-1 rounded-full bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors flex items-center space-x-1"
          >
            <ArrowLeft className="w-3 h-3" />
            <span>Back to admin console</span>
          </button>
        </div>
      )}

      {/* Top bar: logo pill, centred navigation capsule, right cluster. No heavy bottom border. */}
      <header
        data-testid="top-bar"
        className="bg-bg sticky top-0 z-40"
      >
        <div className="w-full max-w-content mx-auto px-gutter py-3 grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3">
        {/* Logo pill */}
        <button
          type="button"
          onClick={() => onNavigate('/')}
          className="h-12 pl-2 pr-4 rounded-full border border-border bg-surface-raised hover:bg-surface flex items-center gap-2 transition-colors"
          aria-label="RegIntel Finance home"
          data-testid="logo-pill"
        >
          <LogoMark className="w-8 h-8" />
          <span className="text-[16px] font-medium text-text whitespace-nowrap hidden sm:inline">RegIntel Finance</span>
        </button>

        {/* Navigation capsule (768 px and up) */}
        <div className="hidden md:flex justify-center min-w-0">
          <nav
            aria-label="Product modules"
            data-testid="nav-capsule"
            className="relative h-12 p-1 rounded-full border border-border bg-surface-raised flex items-center min-w-0 max-w-full"
          >
            {canScrollLeft && (
              <button
                type="button"
                onClick={() => scrollBy(-160)}
                className="w-8 h-8 shrink-0 rounded-full bg-surface text-text-muted hover:text-text flex items-center justify-center mr-1"
                aria-label="Scroll navigation left"
                tabIndex={-1}
              >
                <ChevronLeft className="w-4 h-4" />
              </button>
            )}
            <ul
              ref={scrollerRef}
              onScroll={updateScrollState}
              className="flex items-center gap-1 overflow-x-auto min-w-0 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
            >
              {NAV_ITEMS.map((item) => {
                const active = item.live && isActiveItem(item, currentPath);
                return (
                  <li key={item.id} className="shrink-0">
                    <button
                      type="button"
                      onClick={() => go(item)}
                      disabled={!item.live}
                      aria-current={active ? 'page' : undefined}
                      title={item.full !== item.short ? item.full : item.description}
                      data-testid={`nav-item-${item.id}`}
                      className={`h-10 px-4 rounded-full text-[14px] font-medium whitespace-nowrap transition-colors ${
                        active
                          ? 'bg-primary text-primary-contrast'
                          : item.live
                            ? 'text-text-muted hover:text-text hover:bg-surface'
                            : 'text-text-subtle cursor-not-allowed'
                      }`}
                    >
                      <span className="hidden min-[1360px]:inline">{item.full}</span>
                      <span className="min-[1360px]:hidden">{item.short}</span>
                    </button>
                  </li>
                );
              })}
            </ul>
            {canScrollRight && (
              <button
                type="button"
                onClick={() => scrollBy(160)}
                className="w-8 h-8 shrink-0 rounded-full bg-surface text-text-muted hover:text-text flex items-center justify-center ml-1"
                aria-label="Scroll navigation right"
                tabIndex={-1}
              >
                <ChevronRight className="w-4 h-4" />
              </button>
            )}
          </nav>
        </div>
        {/* Spacer keeps the right cluster on the right when the capsule is hidden */}
        <div className="md:hidden" />

        {/* Right cluster */}
        <div className="flex items-center gap-2 justify-end">
          {isMockMode && (
            <span
              data-testid="demo-auth-chip"
              className="inline-flex items-center gap-1 h-8 px-2 min-[1500px]:px-2.5 rounded-full bg-surface text-warning text-[12px] whitespace-nowrap"
              title="Demo authentication, not secure"
              aria-label="Demo authentication, not secure"
              role="note"
            >
              <ShieldAlert className="w-4 h-4" aria-hidden="true" />
              <span className="hidden min-[1500px]:inline">Demo auth, not secure</span>
            </span>
          )}

          <GlobalSearch onNavigate={onNavigate} buttonClassName={circleBtn} />

          <ThemeToggle />

          {/* Menu button below 768 px: the same items as the capsule */}
          <div className="relative md:hidden" ref={mobileNavRef}>
            <button
              type="button"
              onClick={() => setIsMobileNavOpen((o) => !o)}
              className={circleBtn}
              aria-label="Open navigation menu"
              aria-expanded={isMobileNavOpen}
              aria-controls="mobile-nav"
              data-testid="nav-menu-button"
            >
              {isMobileNavOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
            {isMobileNavOpen && (
              <nav
                id="mobile-nav"
                aria-label="Product modules (menu)"
                className="absolute right-0 mt-2 w-60 rounded-md border border-border bg-surface-raised shadow-lg p-2 z-50"
              >
                <ul className="flex flex-col gap-1">
                  {NAV_ITEMS.map((item) => {
                    const active = item.live && isActiveItem(item, currentPath);
                    return (
                      <li key={item.id}>
                        <button
                          type="button"
                          onClick={() => go(item)}
                          disabled={!item.live}
                          aria-current={active ? 'page' : undefined}
                          className={`w-full h-11 px-4 rounded-full text-left text-[15px] font-medium transition-colors ${
                            active ? 'bg-primary text-primary-contrast' : 'text-text-muted hover:text-text hover:bg-surface'
                          }`}
                        >
                          {item.full}
                        </button>
                      </li>
                    );
                  })}
                </ul>
                {isMockMode && <p className="mt-2 px-4 text-xs text-warning">Demo auth, not secure</p>}
              </nav>
            )}
          </div>

          {/* Sign in pill or initials avatar menu */}
          {user ? (
            <div className="relative" ref={userMenuRef}>
              <button
                type="button"
                onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
                className="h-10 pl-1 pr-2 rounded-full border border-border bg-surface-raised hover:bg-surface flex items-center gap-1.5 text-text transition-colors"
                aria-expanded={isUserMenuOpen}
                aria-label="User account menu"
              >
                <span className="w-8 h-8 rounded-full bg-primary-soft text-primary font-semibold text-sm flex items-center justify-center">
                  {user.name.charAt(0).toUpperCase()}
                </span>
                <ChevronDown className="w-4 h-4 text-text-muted" />
              </button>

              {isUserMenuOpen && (
                <div className="absolute right-0 mt-2 w-60 rounded-md border border-border bg-surface-raised shadow-lg py-1 z-50 text-sm">
                  <div className="px-4 py-3 border-b border-border">
                    <div className="font-medium text-text">{user.name}</div>
                    <div className="text-xs text-text-muted truncate">{user.email}</div>
                    <span className="inline-block mt-1.5 px-2 py-0.5 rounded-full text-xs bg-surface border border-border text-text-muted">
                      {user.role === 'ADMIN' ? 'Administrator' : 'Customer'}
                    </span>
                    {isMockMode && <div className="mt-1.5 text-xs text-warning">Demo auth, not secure</div>}
                  </div>

                  <div className="py-1">
                    {user.role === 'ADMIN' ? (
                      <button
                        onClick={() => {
                          setIsUserMenuOpen(false);
                          onNavigate('/admin');
                        }}
                        className="w-full px-4 py-2 text-left hover:bg-surface text-primary font-medium flex items-center space-x-2 transition-colors"
                      >
                        <ShieldAlert className="w-4 h-4" />
                        <span>Open Admin Console</span>
                      </button>
                    ) : isMockMode ? (
                      <button
                        onClick={async () => {
                          setIsUserMenuOpen(false);
                          await switchUser('ADMIN');
                          onNavigate('/admin');
                        }}
                        className="w-full px-4 py-2 text-left hover:bg-surface text-primary font-medium flex items-center space-x-2 transition-colors"
                      >
                        <ShieldAlert className="w-4 h-4" />
                        <span>Switch to Admin (Demo)</span>
                      </button>
                    ) : null}

                    <button
                      onClick={async () => {
                        setIsUserMenuOpen(false);
                        await logout();
                        onNavigate('/login');
                      }}
                      className="w-full px-4 py-2 text-left hover:bg-surface text-danger flex items-center space-x-2 transition-colors"
                    >
                      <LogOut className="w-4 h-4" />
                      <span>Sign out</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <button
              type="button"
              onClick={() => onNavigate('/login')}
              className="h-10 px-5 rounded-full bg-primary text-primary-contrast text-[14px] font-medium hover:bg-primary-hover transition-colors whitespace-nowrap"
            >
              Sign in
            </button>
          )}
        </div>
        </div>
      </header>

      {/* Main content */}
      {/* One page container for every customer page: same edges as the top bar */}
      <main className="flex-1 flex flex-col w-full max-w-content mx-auto px-gutter">{children}</main>
    </div>
  );
};

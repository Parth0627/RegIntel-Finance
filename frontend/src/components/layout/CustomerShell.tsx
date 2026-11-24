import React, { useState, useRef, useEffect } from 'react';
import { useAuth } from '../../auth/AuthContext';
import { PRODUCT_MODULES } from '../../features';
import { ThemeToggle } from '../ui/ThemeToggle';
import {
  ChevronDown,
  LogOut,
  ShieldAlert,
  ArrowLeft,
} from 'lucide-react';

interface CustomerShellProps {
  currentPath: string;
  onNavigate: (path: string) => void;
  children: React.ReactNode;
}

export const CustomerShell: React.FC<CustomerShellProps> = ({
  currentPath,
  onNavigate,
  children,
}) => {
  const { user, role, logout, isMockMode, switchUser } = useAuth();
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);

  const isViewingAsAdmin = role === 'ADMIN';

  // Close user menu on outside click
  useEffect(() => {
    const handleOutsideClick = (e: MouseEvent) => {
      if (userMenuRef.current && !userMenuRef.current.contains(e.target as Node)) {
        setIsUserMenuOpen(false);
      }
    };
    if (isUserMenuOpen) {
      document.addEventListener('mousedown', handleOutsideClick);
    }
    return () => document.removeEventListener('mousedown', handleOutsideClick);
  }, [isUserMenuOpen]);

  return (
    <div className="min-h-screen bg-bg flex flex-col">
      {/* Slim Admin Customer View Banner */}
      {isViewingAsAdmin && (
        <div className="bg-primary-soft border-b border-primary/20 px-6 py-1.5 flex items-center justify-between text-xs z-50">
          <div className="flex items-center space-x-2 text-primary font-medium">
            <span className="w-2 h-2 rounded-full bg-primary animate-pulse" />
            <span>Viewing product as Administrator (&ldquo;Customer view&rdquo;)</span>
          </div>
          <button
            onClick={() => onNavigate('/admin')}
            className="px-2.5 py-0.5 rounded bg-primary text-primary-contrast font-medium text-[11px] hover:bg-primary-hover transition-colors flex items-center space-x-1"
          >
            <ArrowLeft className="w-3 h-3" />
            <span>Back to admin console</span>
          </button>
        </div>
      )}

      {/* Main Top Header */}
      <header className="border-b border-border bg-surface px-6 py-2.5 flex items-center justify-between sticky top-0 z-40">
        <div className="flex items-center space-x-8">
          {/* Brand */}
          <div
            onClick={() => onNavigate('/')}
            className="flex items-center space-x-2.5 cursor-pointer"
            title="Return to Home / Landing Page"
          >
            <div className="w-6 h-6 rounded bg-primary flex items-center justify-center text-primary-contrast text-xs font-semibold">
              R
            </div>
            <span className="font-semibold text-sm tracking-tight text-text">RegIntel Finance</span>
          </div>

          {/* Customer Product Navigation Links */}
          <nav className="flex items-center space-x-1" aria-label="Product modules">
            <button
              onClick={() => onNavigate('/')}
              className={`text-xs font-medium px-3 py-1.5 rounded transition-colors flex items-center space-x-1.5 ${
                currentPath === '/'
                  ? 'bg-primary text-primary-contrast'
                  : 'text-text-muted hover:bg-surface-raised hover:text-text'
              }`}
            >
              <span>Home</span>
            </button>
            {PRODUCT_MODULES.map((mod) => {
              const isActive = currentPath.startsWith(mod.path);
              const isLive = mod.status === 'live';

              return (
                <button
                  key={mod.id}
                  onClick={() => {
                    if (isLive) {
                      onNavigate(mod.path);
                    }
                  }}
                  disabled={!isLive}
                  className={`text-xs font-medium px-3 py-1.5 rounded transition-colors flex items-center space-x-1.5 ${
                    isActive && isLive
                      ? 'bg-primary text-primary-contrast'
                      : isLive
                      ? 'text-text-muted hover:bg-surface-raised hover:text-text'
                      : 'text-text-subtle opacity-70 cursor-not-allowed'
                  }`}
                  title={mod.description}
                >
                  <span>{mod.title}</span>
                  {!isLive && (
                    <span className="px-1.5 py-0.2 rounded-full text-[9px] font-mono bg-surface-raised border border-border text-text-subtle">
                      In dev
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>

        {/* Right Controls */}
        <div className="flex items-center space-x-4">
          {isMockMode && (
            <div className="hidden md:flex items-center space-x-1 px-2 py-0.5 rounded border border-warning/30 bg-warning-soft text-warning text-[10px] font-mono">
              <ShieldAlert className="w-3 h-3" />
              <span>Demo auth, not secure</span>
            </div>
          )}

          <ThemeToggle />

          {/* User Menu */}
          {user ? (
            <div className="relative" ref={userMenuRef}>
              <button
                onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
                className="flex items-center space-x-2 p-1 rounded hover:bg-surface-raised text-text transition-colors"
                aria-expanded={isUserMenuOpen}
                aria-label="User account menu"
              >
                <div className="w-7 h-7 rounded-full bg-primary-soft text-primary font-bold text-xs flex items-center justify-center">
                  {user.name.charAt(0).toUpperCase()}
                </div>
                <div className="hidden sm:block text-left">
                  <div className="text-xs font-medium leading-none text-text">{user.name}</div>
                  <div className="text-[10px] text-text-muted mt-0.5">
                    {user.role === 'ADMIN' ? 'Administrator' : 'Customer'}
                  </div>
                </div>
                <ChevronDown className="w-3.5 h-3.5 text-text-muted" />
              </button>

              {isUserMenuOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded border border-border bg-surface-raised shadow-lg py-1 z-50 text-xs animate-in fade-in zoom-in-95 duration-100">
                  <div className="px-3.5 py-2.5 border-b border-border">
                    <div className="font-semibold text-text">{user.name}</div>
                    <div className="text-[11px] text-text-muted truncate">{user.email}</div>
                    <span className="inline-block mt-1 px-1.5 py-0.5 rounded text-[10px] font-mono bg-surface border border-border text-text-muted">
                      Role: {user.role}
                    </span>
                  </div>

                  <div className="py-1">
                    {user.role === 'ADMIN' ? (
                      <button
                        onClick={() => {
                          setIsUserMenuOpen(false);
                          onNavigate('/admin');
                        }}
                        className="w-full px-3.5 py-2 text-left hover:bg-surface text-primary font-medium flex items-center space-x-2 transition-colors"
                      >
                        <ShieldAlert className="w-3.5 h-3.5" />
                        <span>Open Admin Console</span>
                      </button>
                    ) : isMockMode ? (
                      <button
                        onClick={async () => {
                          setIsUserMenuOpen(false);
                          await switchUser('ADMIN');
                          onNavigate('/admin');
                        }}
                        className="w-full px-3.5 py-2 text-left hover:bg-surface text-primary font-medium flex items-center space-x-2 transition-colors"
                      >
                        <ShieldAlert className="w-3.5 h-3.5" />
                        <span>Switch to Admin (Demo)</span>
                      </button>
                    ) : null}

                    <button
                      onClick={async () => {
                        setIsUserMenuOpen(false);
                        await logout();
                        onNavigate('/login');
                      }}
                      className="w-full px-3.5 py-2 text-left hover:bg-surface text-danger flex items-center space-x-2 transition-colors"
                    >
                      <LogOut className="w-3.5 h-3.5" />
                      <span>Sign out</span>
                    </button>
                  </div>
                </div>
              )}
            </div>
          ) : (
            <button
              onClick={() => onNavigate('/login')}
              className="text-xs font-semibold px-3 py-1.5 rounded bg-primary text-primary-contrast hover:bg-primary-hover transition-colors"
            >
              Sign in
            </button>
          )}
        </div>
      </header>

      {/* Main Content Area */}
      <main className="flex-1 flex flex-col">{children}</main>
    </div>
  );
};

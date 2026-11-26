import React, { useState, useRef, useEffect } from 'react';
import { useAuth } from '../../auth/AuthContext';
import { ThemeToggle } from '../ui/ThemeToggle';
import {
  LayoutDashboard,
  CheckSquare,
  UploadCloud,
  Layers,
  Inbox,
  Activity,
  Users,
  ChevronDown,
  LogOut,
  ExternalLink,
  ShieldAlert,
  Shield,
  Palette,
  BookOpen,
  HelpCircle,
  ThumbsDown,
  Cpu,
  Database,
} from 'lucide-react';

interface AdminShellProps {
  currentPath: string;
  onNavigate: (path: string) => void;
  children: React.ReactNode;
}

export const AdminShell: React.FC<AdminShellProps> = ({
  currentPath,
  onNavigate,
  children,
}) => {
  const { user, logout, isMockMode } = useAuth();
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);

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

  const navItems = [
    { label: 'Overview', path: '/admin', icon: <LayoutDashboard className="w-4 h-4" /> },
    { label: 'Review Queue', path: '/admin/review', icon: <CheckSquare className="w-4 h-4" /> },
    { label: 'Ingestion', path: '/admin/ingest', icon: <UploadCloud className="w-4 h-4" /> },
    { label: 'Coverage Matrix', path: '/admin/coverage', icon: <Layers className="w-4 h-4" /> },
    { label: 'Ingestion Requests', path: '/admin/requests', icon: <Inbox className="w-4 h-4" /> },
    { label: 'System Health', path: '/admin/health', icon: <Activity className="w-4 h-4" /> },
    { label: 'Data Sources', path: '/admin/data-sources', icon: <Database className="w-4 h-4" /> },
    { label: 'Users', path: '/admin/users', icon: <Users className="w-4 h-4" /> },
    { label: 'Glossary Terms', path: '/admin/glossary', icon: <BookOpen className="w-4 h-4" /> },
    { label: 'Unknown Terms', path: '/admin/terms/unknown', icon: <HelpCircle className="w-4 h-4" /> },
    { label: 'Chatbot Feedback', path: '/admin/terms/feedback', icon: <ThumbsDown className="w-4 h-4" /> },
    { label: 'Chatbot Usage', path: '/admin/terms/usage', icon: <Cpu className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-bg flex flex-col">
      {/* Top Bar */}
      <header className="border-b border-border bg-surface px-gutter py-2.5 flex items-center justify-between sticky top-0 z-40">
        <div className="flex items-center space-x-4">
          <div
            onClick={() => onNavigate('/admin')}
            className="flex items-center space-x-2.5 cursor-pointer"
          >
            <div className="w-6 h-6 rounded bg-primary flex items-center justify-center text-primary-contrast text-xs font-semibold">
              R
            </div>
            <span className="font-semibold text-sm tracking-tight text-text">RegIntel Finance</span>
          </div>

          <span className="px-2 py-0.5 rounded text-[13px] font-mono bg-primary-soft text-primary font-semibold flex items-center space-x-1">
            <Shield className="w-3 h-3" />
            <span>Administrator</span>
          </span>
        </div>

        {/* Right Controls */}
        <div className="flex items-center space-x-4">
          {isMockMode && (
            <div className="hidden md:flex items-center space-x-1 px-2 py-0.5 rounded border border-warning/30 bg-warning-soft text-warning text-[13px] font-mono">
              <ShieldAlert className="w-3 h-3" />
              <span>Demo auth, not secure</span>
            </div>
          )}

          <ThemeToggle />

          {/* User Menu with "Customer view" */}
          {user && (
            <div className="relative" ref={userMenuRef}>
              <button
                onClick={() => setIsUserMenuOpen(!isUserMenuOpen)}
                className="flex items-center space-x-2 p-1 rounded hover:bg-surface-raised text-text transition-colors"
                aria-expanded={isUserMenuOpen}
                aria-label="Admin account menu"
              >
                <div className="w-7 h-7 rounded-full bg-primary-soft text-primary font-bold text-xs flex items-center justify-center">
                  {user.name.charAt(0).toUpperCase()}
                </div>
                <div className="hidden sm:block text-left">
                  <div className="text-xs font-medium leading-none text-text">{user.name}</div>
                  <div className="text-[13px] text-primary font-mono mt-0.5">Admin Operator</div>
                </div>
                <ChevronDown className="w-3.5 h-3.5 text-text-muted" />
              </button>

              {isUserMenuOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded border border-border bg-surface-raised shadow-lg py-1 z-50 text-xs animate-in fade-in zoom-in-95 duration-100">
                  <div className="px-3.5 py-2.5 border-b border-border">
                    <div className="font-semibold text-text">{user.name}</div>
                    <div className="text-[13px] text-text-muted truncate">{user.email}</div>
                    <span className="inline-block mt-1 px-1.5 py-0.5 rounded text-[13px] font-mono bg-primary-soft text-primary font-semibold">
                      Role: ADMIN
                    </span>
                  </div>

                  <div className="py-1 border-b border-border">
                    <button
                      onClick={() => {
                        setIsUserMenuOpen(false);
                        onNavigate('/intelligence');
                      }}
                      className="w-full px-3.5 py-2 text-left hover:bg-surface text-text flex items-center justify-between transition-colors"
                    >
                      <div className="flex items-center space-x-2">
                        <ExternalLink className="w-3.5 h-3.5 text-primary" />
                        <span>Customer view</span>
                      </div>
                      <span className="text-[13px] text-text-muted font-mono">/intelligence</span>
                    </button>
                    <button
                      onClick={() => {
                        setIsUserMenuOpen(false);
                        onNavigate('/design-system');
                      }}
                      className="w-full px-3.5 py-2 text-left hover:bg-surface text-text flex items-center space-x-2 transition-colors"
                    >
                      <Palette className="w-3.5 h-3.5 text-text-muted" />
                      <span>Design System</span>
                    </button>
                  </div>

                  <div className="py-1">
                    <button
                      onClick={async () => {
                        setIsUserMenuOpen(false);
                        await logout();
                        onNavigate('/admin/login');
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
          )}
        </div>
      </header>

      {/* Main Body with Sidebar + Workspace */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar Navigation */}
        <aside
          className="w-60 border-r border-border bg-surface flex flex-col shrink-0"
          aria-label="Admin Navigation"
        >
          <div className="p-3 text-[13px] font-mono uppercase tracking-wider text-text-muted">
            Admin Console
          </div>
          <nav className="flex-1 px-2 space-y-0.5" aria-label="Admin links">
            {navItems.map((item) => {
              const isActive =
                item.path === '/admin'
                  ? currentPath === '/admin'
                  : currentPath.startsWith(item.path);

              return (
                <button
                  key={item.path}
                  onClick={() => onNavigate(item.path)}
                  className={`w-full flex items-center space-x-2.5 px-3 py-2 rounded text-xs transition-colors ${
                    isActive
                      ? 'bg-surface-raised border-l-2 border-primary text-text font-semibold shadow-xs'
                      : 'text-text-muted hover:bg-surface-raised hover:text-text border-l-2 border-transparent'
                  }`}
                >
                  <span className={isActive ? 'text-primary' : 'text-text-muted'}>
                    {item.icon}
                  </span>
                  <span>{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Quick Customer View Shortcut at bottom of sidebar */}
          <div className="p-3 border-t border-border">
            <button
              onClick={() => onNavigate('/intelligence')}
              className="w-full py-2 px-3 rounded border border-border bg-surface-raised hover:bg-surface text-xs font-medium text-text flex items-center justify-between transition-colors shadow-2xs"
            >
              <div className="flex items-center space-x-1.5">
                <ExternalLink className="w-3.5 h-3.5 text-primary" />
                <span>Customer view</span>
              </div>
              <span className="text-[13px] text-text-muted">&rarr;</span>
            </button>
          </div>
        </aside>

        {/* Content Viewport */}
        <main className="flex-1 flex flex-col overflow-y-auto bg-bg">
          {children}
        </main>
      </div>
    </div>
  );
};


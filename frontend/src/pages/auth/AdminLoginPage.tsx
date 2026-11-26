import React, { useState, useEffect } from 'react';
import { useAuth } from '../../auth/AuthContext';
import { ThemeToggle } from '../../components/ui/ThemeToggle';
import { Lock, Mail, ShieldAlert, ArrowLeft, ArrowRight, ShieldCheck } from 'lucide-react';

interface AdminLoginPageProps {
  onNavigate: (path: string) => void;
  returnTo?: string;
}

export const AdminLoginPage: React.FC<AdminLoginPageProps> = ({ onNavigate, returnTo }) => {
  const { user, login, switchUser, isMockMode } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Note for future backend development:
  // Admin login attempts will be strictly rate-limited (e.g. 5 failed attempts per 15 minutes),
  // authenticated via MFA/hardware tokens, and recorded in immutable audit logs with IP and user-agent metadata.

  // Redirect handling:
  // - A signed-in admin visiting /admin/login is redirected to /admin
  // - A signed-in customer visiting /admin/login is redirected to / with NO message about admin access
  useEffect(() => {
    if (user) {
      if (user.role === 'ADMIN') {
        onNavigate(returnTo && returnTo.startsWith('/admin') ? returnTo : '/admin');
      } else {
        onNavigate('/');
      }
    }
  }, [user, onNavigate, returnTo]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      // adminOnly = true enforces rejection of non-admins with the generic error
      await login({ email, password }, true);
      onNavigate(returnTo && returnTo.startsWith('/admin') ? returnTo : '/admin');
    } catch (err: any) {
      // Always generic message to prevent role enumeration
      setError('Invalid email or password');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleQuickAdminSignIn = async () => {
    try {
      await switchUser('ADMIN');
      onNavigate('/admin');
    } catch (err: any) {
      setError(err?.message || 'Quick login failed');
    }
  };

  return (
    <div className="min-h-screen bg-bg flex flex-col justify-between p-6">
      {/* Header bar */}
      <div className="flex items-center justify-between max-w-content w-full mx-auto">
        <div className="flex items-center space-x-2.5">
          <div className="w-6 h-6 rounded bg-primary flex items-center justify-center text-primary-contrast text-xs font-semibold">
            R
          </div>
          <span className="font-semibold text-sm tracking-tight text-text">RegIntel Finance</span>
          <span className="px-2 py-0.5 rounded text-[13px] font-mono bg-primary-soft text-primary font-semibold uppercase">
            Admin console
          </span>
        </div>
        <ThemeToggle />
      </div>

      {/* Main Admin Card */}
      <div className="w-full max-w-md mx-auto my-auto">
        {isMockMode && (
          <div className="mb-4 p-2.5 rounded border border-warning/30 bg-warning-soft text-warning text-xs flex items-center space-x-2">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            <div className="flex-1">
              <span className="font-semibold">Demo auth mode:</span> In production, admin login is protected by rate-limiting and audit logging.
            </div>
          </div>
        )}

        <div className="rounded border border-border bg-surface-raised p-8 shadow-sm">
          {/* Distinct Heading & Console Label */}
          <div className="mb-6">
            <div className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[13px] font-mono bg-surface border border-border text-text-muted mb-2">
              <ShieldCheck className="w-3 h-3 text-primary" />
              <span>Restricted Area</span>
            </div>
            <h1 className="text-xl font-bold tracking-tight text-text mb-1">
              Administrator sign in
            </h1>
            <p className="text-xs text-text-muted">
              Authenticate with administrative credentials to access pipeline controls, ingestion, and the review queue.
            </p>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded bg-danger-soft border border-danger/30 text-danger text-xs">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            <div>
              <label className="block text-text font-medium mb-1.5">Admin Email</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@regintel.com"
                  className="w-full pl-9 pr-3 py-2 rounded border border-border bg-surface text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
                />
              </div>
            </div>

            <div>
              <label className="block text-text font-medium mb-1.5">Password</label>
              <div className="relative">
                <Lock className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter administrator password"
                  className="w-full pl-9 pr-3 py-2 rounded border border-border bg-surface text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 px-4 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover transition-colors shadow-xs disabled:opacity-50 mt-2 flex items-center justify-center space-x-1.5"
            >
              <span>Sign in to Console</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </form>

          {/* Quick Mock Dev Sign-In Selector */}
          {isMockMode && (
            <div className="mt-6 pt-4 border-t border-border">
              <span className="text-[13px] font-mono uppercase tracking-wider text-text-muted block mb-2">
                Dev Mock Sign In As:
              </span>
              <button
                type="button"
                onClick={handleQuickAdminSignIn}
                className="w-full py-1.5 px-2 rounded border border-border bg-surface hover:bg-surface-raised text-[13px] font-medium text-text text-center transition-colors"
              >
                Sign in as Seeded Admin (Lead Operator)
              </button>
            </div>
          )}

          {/* Link back: "Back to customer sign in" */}
          <div className="mt-6 pt-4 border-t border-border text-center">
            <button
              type="button"
              onClick={() => onNavigate('/login')}
              className="text-xs text-text-muted hover:text-text transition-colors inline-flex items-center space-x-1"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Back to customer sign in</span>
            </button>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="text-center text-[13px] text-text-muted max-w-md mx-auto">
        RegIntel Finance Administrative Gateway • Authorized Personnel Only.
      </div>
    </div>
  );
};


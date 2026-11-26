import React, { useState, useEffect } from 'react';
import { useAuth } from '../../auth/AuthContext';
import { ThemeToggle } from '../../components/ui/ThemeToggle';
import { Lock, Mail, User as UserIcon, ShieldAlert, ArrowRight } from 'lucide-react';

interface CustomerLoginPageProps {
  onNavigate: (path: string) => void;
  initialMode?: 'signin' | 'register';
  returnTo?: string;
}

export const CustomerLoginPage: React.FC<CustomerLoginPageProps> = ({
  onNavigate,
  initialMode = 'signin',
  returnTo,
}) => {
  const { user, login, register, switchUser, isMockMode } = useAuth();
  const [tab, setTab] = useState<'signin' | 'register'>(initialMode);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // If already authenticated, redirect based on role
  useEffect(() => {
    if (user) {
      if (user.role === 'ADMIN') {
        onNavigate('/admin');
      } else {
        onNavigate(returnTo && !returnTo.startsWith('/admin') ? returnTo : '/intelligence');
      }
    }
  }, [user, onNavigate, returnTo]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setIsSubmitting(true);

    try {
      if (tab === 'signin') {
        const loggedUser = await login({ email, password });
        if (loggedUser.role === 'ADMIN') {
          onNavigate('/admin');
        } else {
          onNavigate(returnTo && !returnTo.startsWith('/admin') ? returnTo : '/intelligence');
        }
      } else {
        await register({ name, email, password });
        onNavigate('/intelligence');
      }
    } catch (err: any) {
      setError(err?.message || 'Authentication failed. Please check your credentials.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleQuickSignIn = async (role: 'USER' | 'ADMIN') => {
    try {
      await switchUser(role);
      if (role === 'ADMIN') {
        onNavigate('/admin');
      } else {
        onNavigate('/intelligence');
      }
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
        </div>
        <ThemeToggle />
      </div>

      {/* Main Login Card */}
      <div className="w-full max-w-md mx-auto my-auto">
        {isMockMode && (
          <div className="mb-4 p-2.5 rounded border border-warning/30 bg-warning-soft text-warning text-xs flex items-center space-x-2">
            <ShieldAlert className="w-4 h-4 shrink-0" />
            <div className="flex-1">
              <span className="font-semibold">Demo auth mode:</span> Role enforcement here is client-side for evaluation.
            </div>
          </div>
        )}

        <div className="rounded border border-border bg-surface-raised p-8 shadow-xs">
          {/* Card Header & Tabs */}
          <div className="mb-6">
            <h1 className="text-xl font-bold tracking-tight text-text mb-1">
              {tab === 'signin' ? 'Sign in to RegIntel' : 'Create an Account'}
            </h1>
            <p className="text-xs text-text-muted">
              Access SEBI DRHP corporate intelligence and grounded regulatory facts.
            </p>

            <div className="flex border-b border-border mt-4">
              <button
                type="button"
                onClick={() => {
                  setTab('signin');
                  setError(null);
                }}
                className={`flex-1 py-2 text-xs font-medium border-b-2 transition-colors ${
                  tab === 'signin'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-text-muted hover:text-text'
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => {
                  setTab('register');
                  setError(null);
                }}
                className={`flex-1 py-2 text-xs font-medium border-b-2 transition-colors ${
                  tab === 'register'
                    ? 'border-primary text-primary'
                    : 'border-transparent text-text-muted hover:text-text'
                }`}
              >
                Create account
              </button>
            </div>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded bg-danger-soft border border-danger/30 text-danger text-xs">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4 text-xs">
            {tab === 'register' && (
              <div>
                <label className="block text-text font-medium mb-1.5">Full Name</label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Jane Doe"
                    className="w-full pl-9 pr-3 py-2 rounded border border-border bg-surface text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
                  />
                </div>
              </div>
            )}

            <div>
              <label className="block text-text font-medium mb-1.5">Email Address</label>
              <div className="relative">
                <Mail className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@example.com"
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
                  placeholder={tab === 'register' ? 'Minimum 6 characters' : 'Enter password'}
                  className="w-full pl-9 pr-3 py-2 rounded border border-border bg-surface text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full py-2.5 px-4 rounded bg-primary text-primary-contrast font-semibold hover:bg-primary-hover transition-colors shadow-xs disabled:opacity-50 mt-2 flex items-center justify-center space-x-1.5"
            >
              <span>{tab === 'signin' ? 'Sign in' : 'Create account'}</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </form>

          {/* Quick Mock Dev Sign-In Selector */}
          {isMockMode && (
            <div className="mt-6 pt-4 border-t border-border">
              <span className="text-[13px] font-mono uppercase tracking-wider text-text-muted block mb-2">
                Dev Mock Sign In As:
              </span>
              <div className="grid grid-cols-2 gap-2">
                <button
                  type="button"
                  onClick={() => handleQuickSignIn('USER')}
                  className="py-1.5 px-2 rounded border border-border bg-surface hover:bg-surface-raised text-[13px] font-medium text-text text-center transition-colors"
                >
                  Customer (Jane)
                </button>
                <button
                  type="button"
                  onClick={() => handleQuickSignIn('ADMIN')}
                  className="py-1.5 px-2 rounded border border-border bg-surface hover:bg-surface-raised text-[13px] font-medium text-text text-center transition-colors"
                >
                  Admin (Operator)
                </button>
              </div>
            </div>
          )}

          {/* Admin link requirement: "Administrator? Sign in here" */}
          <div className="mt-6 pt-4 border-t border-border text-center">
            <button
              type="button"
              onClick={() => onNavigate('/admin/login')}
              className="text-xs text-text-muted hover:text-primary transition-colors underline"
            >
              Administrator? Sign in here
            </button>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="text-center text-[13px] text-text-muted max-w-md mx-auto">
        RegIntel Finance — SEBI Regulatory Intelligence Engine.
      </div>
    </div>
  );
};


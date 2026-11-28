import React from 'react';
import { ShieldX, Home, Search } from 'lucide-react';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { useAuth } from '../auth/AuthContext';

interface AccessDeniedPageProps {
  onNavigate: (path: string) => void;
}

/** Shown to a signed-in customer who opens an admin address. No admin links or sign-in hints here. */
export const AccessDeniedPage: React.FC<AccessDeniedPageProps> = ({ onNavigate }) => {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-bg flex flex-col p-6" data-testid="no-access-page">
      <div className="flex items-center justify-between max-w-content w-full mx-auto">
        <button
          type="button"
          onClick={() => onNavigate('/')}
          className="flex items-center gap-2.5 text-text"
          aria-label="RegIntel Finance home"
        >
          <span className="w-7 h-7 rounded bg-primary flex items-center justify-center text-primary-contrast text-sm font-semibold">
            R
          </span>
          <span className="font-semibold text-[15px] tracking-tight">RegIntel Finance</span>
        </button>
        <ThemeToggle />
      </div>

      <main className="flex-1 flex items-center justify-center">
        <div className="w-full max-w-md rounded-card border border-border bg-surface p-8 text-center space-y-5">
          <div className="w-12 h-12 rounded-full bg-danger-soft text-danger flex items-center justify-center mx-auto">
            <ShieldX className="w-6 h-6" aria-hidden="true" />
          </div>
          <div className="space-y-2">
            <h1 className="text-xl font-semibold tracking-tight text-text">This page isn&apos;t available to you</h1>
            <p className="text-[15px] text-text-muted leading-relaxed">
              {user ? (
                <>
                  You are signed in as <strong className="text-text">{user.email}</strong>, and this account does not
                  have access to this area.
                </>
              ) : (
                'Your account does not have access to this area.'
              )}
            </p>
          </div>
          <div className="space-y-2 pt-1">
            <button
              type="button"
              onClick={() => onNavigate('/')}
              className="w-full h-11 rounded-control bg-primary text-primary-contrast text-[15px] font-medium hover:bg-primary-hover flex items-center justify-center gap-2"
            >
              <Home className="w-4 h-4" aria-hidden="true" />
              Go to the home page
            </button>
            <button
              type="button"
              onClick={() => onNavigate('/markets')}
              className="w-full h-11 rounded-control border border-border text-text text-[15px] hover:bg-surface-raised flex items-center justify-center gap-2"
            >
              <Search className="w-4 h-4" aria-hidden="true" />
              Browse markets
            </button>
          </div>
        </div>
      </main>
    </div>
  );
};

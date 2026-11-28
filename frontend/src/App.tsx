import React, { useState, useEffect, useCallback } from 'react';
import { ThemeProvider } from './design/theme';
import { AuthProvider, useAuth } from './auth/AuthContext';
import { CustomerShell } from './components/layout/CustomerShell';
import { AdminShell } from './components/layout/AdminShell';

// Pages
import { SignInPage } from './pages/auth/SignInPage';
import { SignUpPage } from './pages/auth/SignUpPage';
import { VerifyEmailPage } from './pages/auth/VerifyEmailPage';
import { ResetPasswordPage } from './pages/auth/ResetPasswordPage';
import { AccountPage } from './pages/AccountPage';
import { safeReturnTo } from './auth/handoff';
import { AccessDeniedPage } from './pages/AccessDeniedPage';
import { LandingPage } from './pages/LandingPage';
import CompanyPage from './pages/Company';
import { ReviewPage } from './pages/admin/Review';
import { AdminIngestPage } from './pages/admin/Ingest';
import { AdminCoveragePage } from './pages/admin/Coverage';
import { AdminOverviewPage } from './pages/admin/Overview';
import { AdminRequestsPage } from './pages/admin/Requests';
import { AdminHealthPage } from './pages/admin/Health';
import { AdminDataSourcesPage } from './pages/admin/DataSources';
import { AdminUsersPage } from './pages/admin/Users';
import { GlossaryAdminPage } from './pages/admin/GlossaryAdmin';
import { UnknownTermsAdminPage } from './pages/admin/UnknownTermsAdmin';
import { TermsFeedbackAdminPage } from './pages/admin/TermsFeedbackAdmin';
import { TermsUsageAdminPage } from './pages/admin/TermsUsageAdmin';
import { DesignSystemPage } from './pages/DesignSystem';
import { ComparePage } from './pages/Compare';
import { StockPage } from './pages/StockPage';
import { MarketsPage } from './pages/MarketsPage';
import { PortfolioPage } from './pages/PortfolioPage';
import { TermsPage } from './pages/Terms';
import { ErrorBoundary } from './components/common/ErrorBoundary';

/** Replaces the current history entry with another path (used for guards and old addresses). */
const Redirect: React.FC<{ to: string; replace: (path: string) => void }> = ({ to, replace }) => {
  useEffect(() => {
    replace(to);
  }, [to, replace]);
  return null;
};

const signInPath = (returnTo: string) => `/signin?returnTo=${encodeURIComponent(returnTo)}`;

const RouterApp: React.FC = () => {
  const { user, role, isLoading } = useAuth();
  const [currentPath, setCurrentPath] = useState<string>(() => {
    const hash = window.location.hash;
    const path = window.location.pathname;

    // Migrate old hash routes
    if (hash === '#health' || path === '/system-health') return '/admin/health';
    if (hash === '#review') return '/admin/review';
    if (hash === '#ingest') return '/admin/ingest';
    if (hash === '#coverage') return '/admin/coverage';
    if (hash === '#design-system') return '/design-system';
    if (hash === '#company') return '/intelligence';

    return path || '/';
  });

  const navigate = useCallback((path: string) => {
    setCurrentPath(path.split('?')[0]);
    window.history.pushState({}, '', path);
    window.scrollTo(0, 0);
  }, []);

  const replace = useCallback((path: string) => {
    setCurrentPath(path.split('?')[0]);
    window.history.replaceState({}, '', path);
  }, []);

  useEffect(() => {
    const handlePopState = () => {
      const hash = window.location.hash;
      const path = window.location.pathname;

      if (hash === '#health' || path === '/system-health') setCurrentPath('/admin/health');
      else if (hash === '#review') setCurrentPath('/admin/review');
      else if (hash === '#ingest') setCurrentPath('/admin/ingest');
      else if (hash === '#coverage') setCurrentPath('/admin/coverage');
      else if (hash === '#design-system') setCurrentPath('/design-system');
      else if (hash === '#company') setCurrentPath('/intelligence');
      else setCurrentPath(path || '/');
    };

    window.addEventListener('popstate', handlePopState);
    window.addEventListener('hashchange', handlePopState);
    return () => {
      window.removeEventListener('popstate', handlePopState);
      window.removeEventListener('hashchange', handlePopState);
    };
  }, []);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-bg flex items-center justify-center" data-testid="auth-loading">
        <div className="text-sm text-text-muted animate-pulse">Loading RegIntel Finance…</div>
      </div>
    );
  }

  const fullPath = currentPath + window.location.search;

  // Old addresses from the mock sign-in
  if (currentPath === '/login' || currentPath === '/admin/login') {
    return <Redirect to={`/signin${window.location.search}`} replace={replace} />;
  }
  if (currentPath === '/register') return <Redirect to="/signup" replace={replace} />;

  // Standalone authentication pages (no shell)
  if (currentPath === '/signin') {
    if (user) return <Redirect to={safeReturnTo() || (role === 'ADMIN' ? '/admin' : '/')} replace={replace} />;
    return <SignInPage onNavigate={navigate} />;
  }
  if (currentPath === '/signup') return <SignUpPage onNavigate={navigate} />;
  if (currentPath === '/verify-email') return <VerifyEmailPage onNavigate={navigate} />;
  if (currentPath === '/forgot-password') return <ResetPasswordPage key="forgot" onNavigate={navigate} startAtEmail />;
  if (currentPath === '/reset-password') return <ResetPasswordPage key="reset" onNavigate={navigate} />;
  if (currentPath === '/access-denied') return <AccessDeniedPage onNavigate={navigate} />;

  // Admin routes (/admin/*): signed out -> sign in; signed in without ADMIN -> no access
  if (currentPath === '/admin' || currentPath.startsWith('/admin/')) {
    if (!user) return <Redirect to={signInPath(fullPath)} replace={replace} />;
    if (role !== 'ADMIN') return <AccessDeniedPage onNavigate={navigate} />;

    // Admin Shell Wrap
    return (
      <AdminShell currentPath={currentPath} onNavigate={navigate}>
        {currentPath === '/admin' && <AdminOverviewPage onNavigate={navigate} />}
        {currentPath === '/admin/review' && <ReviewPage />}
        {currentPath === '/admin/ingest' && <AdminIngestPage />}
        {currentPath === '/admin/coverage' && <AdminCoveragePage />}
        {currentPath === '/admin/requests' && <AdminRequestsPage onNavigate={navigate} />}
        {currentPath === '/admin/health' && <AdminHealthPage />}
        {currentPath === '/admin/data-sources' && <AdminDataSourcesPage />}
        {currentPath === '/admin/users' && <AdminUsersPage />}
        {currentPath === '/admin/glossary' && <GlossaryAdminPage />}
        {currentPath === '/admin/terms/unknown' && <UnknownTermsAdminPage />}
        {currentPath === '/admin/terms/feedback' && <TermsFeedbackAdminPage />}
        {currentPath === '/admin/terms/usage' && <TermsUsageAdminPage />}
      </AdminShell>
    );
  }

  // Signed-in customer pages
  if (!user && (currentPath.startsWith('/portfolio') || currentPath === '/account')) {
    return <Redirect to={signInPath(fullPath)} replace={replace} />;
  }

  // Customer Routes (/intelligence, /design-system, /)
  return (
    <CustomerShell currentPath={currentPath} onNavigate={navigate}>
      <ErrorBoundary fallbackTitle="Error loading view">
        {currentPath === '/' ? (
          <LandingPage onNavigate={navigate} />
        ) : currentPath.startsWith('/compare') ? (
          <ComparePage />
        ) : currentPath.startsWith('/stock/') ? (
          <StockPage symbol={currentPath.split('/')[2] || 'WAAREEENER'} onNavigate={navigate} />
        ) : currentPath.startsWith('/markets') ? (
          <MarketsPage onNavigate={navigate} />
        ) : currentPath === '/account' ? (
          <AccountPage onNavigate={navigate} />
        ) : currentPath.startsWith('/portfolio') ? (
          <PortfolioPage onNavigate={navigate} />
        ) : currentPath.startsWith('/terms') ? (
          <TermsPage onNavigate={navigate} />
        ) : currentPath.startsWith('/intelligence') ? (
          <CompanyPage routeKey={currentPath} />
        ) : currentPath.startsWith('/design-system') ? (
          <DesignSystemPage />
        ) : (
          <LandingPage onNavigate={navigate} />
        )}
      </ErrorBoundary>
    </CustomerShell>
  );
};

export const App: React.FC = () => {
  return (
    <ErrorBoundary fallbackTitle="Application Error">
      <ThemeProvider>
        <AuthProvider>
          <RouterApp />
        </AuthProvider>
      </ThemeProvider>
    </ErrorBoundary>
  );
};

export default App;

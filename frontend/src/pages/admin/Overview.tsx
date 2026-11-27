import React, { useState, useEffect } from 'react';
import {
  CheckSquare,
  UploadCloud,
  Layers,
  Inbox,
  Activity,
  ArrowRight,
  ExternalLink,
  Users as UsersIcon,
} from 'lucide-react';
import { apiClient, AdminCompanyCoverageItem, IngestionRequestResponse } from '../../api/client';
import { authFetch } from '../../api/http';
import { adminUsersApi } from '../../api/adminUsersApi';

interface AdminOverviewProps {
  onNavigate: (path: string) => void;
}

export const AdminOverviewPage: React.FC<AdminOverviewProps> = ({ onNavigate }) => {
  const [reviewCount, setReviewCount] = useState<number>(0);
  const [companies, setCompanies] = useState<AdminCompanyCoverageItem[]>([]);
  const [requests, setRequests] = useState<IngestionRequestResponse[]>([]);
  const [healthStatus, setHealthStatus] = useState<string>('checking...');
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [userCount, setUserCount] = useState<number | null>(null);

  useEffect(() => {
    const loadOverviewData = async () => {
      setIsLoading(true);
      try {
        adminUsersApi.list({ limit: 1 }).then((r) => setUserCount(r.summary.total)).catch(() => setUserCount(null));
        const [covRes, reqRes, reviewRes, healthRes] = await Promise.allSettled([
          apiClient.getAdminCoverage(),
          apiClient.getAdminIngestionRequests(),
          authFetch('/v1/review/items?limit=1', { headers: {} }).then((r) => r.json()),
          fetch('/v1/health').then((r) => r.json()),
        ]);

        if (covRes.status === 'fulfilled' && covRes.value?.data) {
          setCompanies(covRes.value.data.companies || []);
        }

        if (reqRes.status === 'fulfilled' && reqRes.value?.data) {
          setRequests(reqRes.value.data || []);
        }

        if (reviewRes.status === 'fulfilled' && reviewRes.value?.data) {
          setReviewCount(reviewRes.value.data.total || 0);
        }

        if (healthRes.status === 'fulfilled') {
          setHealthStatus(healthRes.value?.status || 'ok');
        }
      } finally {
        setIsLoading(false);
      }
    };

    loadOverviewData();
  }, []);

  // Derived metrics
  const verifiedCount = companies.filter((c) => c.coverage_state === 'VERIFIED').length;
  const autoExtractedCount = companies.filter((c) => c.coverage_state === 'AUTO_EXTRACTED').length;
  const notIngestedCount = companies.filter((c) => c.coverage_state === 'NOT_INGESTED').length;
  const pendingRequestsCount = requests.filter((r) => r.status === 'PENDING').length;

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4">
      {/* Page Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text">Operator Console Overview</h1>
          <p className="text-xs text-text-muted mt-1">
            Real-time pipeline intake, validation review queues, and company coverage metrics across SEBI filings.
          </p>
        </div>

        <button
          onClick={() => onNavigate('/intelligence')}
          className="px-3 py-1.5 rounded border border-border bg-surface-raised hover:bg-surface text-xs font-medium text-text flex items-center space-x-1.5 transition-colors shadow-2xs"
        >
          <ExternalLink className="w-3.5 h-3.5 text-primary" />
          <span>Open Customer View</span>
        </button>
      </div>

      {/* Top Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Open Review Items */}
        <div
          onClick={() => onNavigate('/admin/review')}
          className="p-5 rounded border border-border bg-surface-raised hover:border-primary/40 cursor-pointer transition-all shadow-2xs group"
        >
          <div className="flex items-center justify-between mb-3">
            <span className="text-[13px] font-semibold text-text-muted uppercase tracking-wider">
              Review Queue
            </span>
            <div className="w-7 h-7 rounded bg-warning-soft text-warning flex items-center justify-center">
              <CheckSquare className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold font-mono text-text">
            {isLoading ? '...' : reviewCount}
          </div>
          <div className="text-[13px] text-text-muted mt-1 flex items-center justify-between">
            <span>Requires human verification</span>
            <ArrowRight className="w-3 h-3 text-text-subtle group-hover:text-primary transition-colors" />
          </div>
        </div>

        {/* Pending Ingestion Requests */}
        <div
          onClick={() => onNavigate('/admin/requests')}
          className="p-5 rounded border border-border bg-surface-raised hover:border-primary/40 cursor-pointer transition-all shadow-2xs group"
        >
          <div className="flex items-center justify-between mb-3">
            <span className="text-[13px] font-semibold text-text-muted uppercase tracking-wider">
              Ingestion Requests
            </span>
            <div className="w-7 h-7 rounded bg-primary-soft text-primary flex items-center justify-center">
              <Inbox className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold font-mono text-text">
            {isLoading ? '...' : pendingRequestsCount}
          </div>
          <div className="text-[13px] text-text-muted mt-1 flex items-center justify-between">
            <span>Requested by customers</span>
            <ArrowRight className="w-3 h-3 text-text-subtle group-hover:text-primary transition-colors" />
          </div>
        </div>

        {/* Total Registry Companies */}
        <div
          onClick={() => onNavigate('/admin/coverage')}
          className="p-5 rounded border border-border bg-surface-raised hover:border-primary/40 cursor-pointer transition-all shadow-2xs group"
        >
          <div className="flex items-center justify-between mb-3">
            <span className="text-[13px] font-semibold text-text-muted uppercase tracking-wider">
              Registry Companies
            </span>
            <div className="w-7 h-7 rounded bg-surface border border-border text-text flex items-center justify-center">
              <Layers className="w-4 h-4" />
            </div>
          </div>
          <div className="text-2xl font-bold font-mono text-text">
            {isLoading ? '...' : companies.length}
          </div>
          <div className="text-[13px] text-text-muted mt-1 flex items-center justify-between">
            <span>{verifiedCount} Verified • {autoExtractedCount} Auto</span>
            <ArrowRight className="w-3 h-3 text-text-subtle group-hover:text-primary transition-colors" />
          </div>
        </div>

        {/* System Health */}
        <div
          onClick={() => onNavigate('/admin/health')}
          className="p-5 rounded border border-border bg-surface-raised hover:border-primary/40 cursor-pointer transition-all shadow-2xs group"
        >
          <div className="flex items-center justify-between mb-3">
            <span className="text-[13px] font-semibold text-text-muted uppercase tracking-wider">
              System Health
            </span>
            <div className="w-7 h-7 rounded bg-success-soft text-success flex items-center justify-center">
              <Activity className="w-4 h-4" />
            </div>
          </div>
          <div
            className={`text-lg font-bold font-mono uppercase flex items-center space-x-1.5 ${
              healthStatus === 'ok' ? 'text-success' : healthStatus === 'error' ? 'text-danger' : 'text-warning'
            }`}
            data-testid="overview-health"
          >
            <span
              className={`w-2.5 h-2.5 rounded-full ${
                healthStatus === 'ok' ? 'bg-success' : healthStatus === 'error' ? 'bg-danger' : 'bg-warning'
              }`}
            />
            <span>{isLoading ? '...' : healthStatus}</span>
          </div>
          <div className="text-[13px] text-text-muted mt-1.5 flex items-center justify-between">
            <span>Database, company graph and prices</span>
            <ArrowRight className="w-3 h-3 text-text-subtle group-hover:text-primary transition-colors" />
          </div>
        </div>
      </div>

      {/* Coverage Breakdown & Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Coverage Distribution */}
        <div className="lg:col-span-2 rounded border border-border bg-surface-raised p-5 shadow-2xs space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-wider text-text">
                Registry Coverage Status
              </h2>
              <p className="text-[13px] text-text-muted mt-0.5">
                Current processing status for every registered company.
              </p>
            </div>
            <button
              onClick={() => onNavigate('/admin/coverage')}
              className="text-xs text-primary hover:underline font-medium flex items-center space-x-1"
            >
              <span>View full matrix</span>
              <ArrowRight className="w-3 h-3" />
            </button>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-2">
            <div className="p-3 rounded border border-border bg-surface text-center">
              <div className="text-lg font-bold font-mono text-success">{verifiedCount}</div>
              <div className="text-[13px] text-text-muted font-medium mt-0.5">Verified</div>
              <div className="text-[13px] text-text-subtle">100% human audited</div>
            </div>
            <div className="p-3 rounded border border-border bg-surface text-center">
              <div className="text-lg font-bold font-mono text-warning">{autoExtractedCount}</div>
              <div className="text-[13px] text-text-muted font-medium mt-0.5">Auto-Extracted</div>
              <div className="text-[13px] text-text-subtle">Deterministic checks</div>
            </div>
            <div className="p-3 rounded border border-border bg-surface text-center">
              <div className="text-lg font-bold font-mono text-text-muted">{notIngestedCount}</div>
              <div className="text-[13px] text-text-muted font-medium mt-0.5">Not Ingested</div>
              <div className="text-[13px] text-text-subtle">Awaiting PDF upload</div>
            </div>
          </div>

          <div className="pt-2 border-t border-border flex items-center justify-between text-xs text-text-muted">
            <span>Next recommended action:</span>
            <button
              onClick={() => onNavigate('/admin/ingest')}
              className="font-medium text-primary hover:underline flex items-center space-x-1"
            >
              <UploadCloud className="w-3.5 h-3.5" />
              <span>Ingest pending filings</span>
            </button>
          </div>
        </div>

        {/* Quick Operations Panel */}
        <div className="rounded border border-border bg-surface-raised p-5 shadow-2xs space-y-4">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-text">
            Console Actions
          </h2>

          <div className="space-y-2">
            <button
              onClick={() => onNavigate('/admin/ingest')}
              className="w-full p-2.5 rounded border border-border bg-surface hover:bg-surface-raised text-left text-xs transition-colors flex items-center justify-between"
            >
              <div className="flex items-center space-x-2">
                <UploadCloud className="w-4 h-4 text-primary" />
                <span className="font-medium text-text">Ingest New Filing</span>
              </div>
              <span className="text-[13px] text-text-muted">&rarr;</span>
            </button>

            <button
              onClick={() => onNavigate('/admin/review')}
              className="w-full p-2.5 rounded border border-border bg-surface hover:bg-surface-raised text-left text-xs transition-colors flex items-center justify-between"
            >
              <div className="flex items-center space-x-2">
                <CheckSquare className="w-4 h-4 text-warning" />
                <span className="font-medium text-text">Process Review Queue</span>
              </div>
              <span className="text-[13px] text-text-muted">&rarr;</span>
            </button>

            <button
              onClick={() => onNavigate('/admin/requests')}
              className="w-full p-2.5 rounded border border-border bg-surface hover:bg-surface-raised text-left text-xs transition-colors flex items-center justify-between"
            >
              <div className="flex items-center space-x-2">
                <Inbox className="w-4 h-4 text-text-muted" />
                <span className="font-medium text-text">View Ingestion Requests</span>
              </div>
              <span className="text-[13px] text-text-muted">&rarr;</span>
            </button>

            <button
              onClick={() => onNavigate('/admin/users')}
              className="w-full p-2.5 rounded border border-border bg-surface hover:bg-surface-raised text-left text-xs transition-colors flex items-center justify-between"
            >
              <div className="flex items-center space-x-2">
                <UsersIcon className="w-4 h-4 text-text-muted" />
                <span className="font-medium text-text">Manage Users</span>
              </div>
              <span className="text-[13px] text-text-muted" data-testid="overview-users-count">
                {userCount === null ? '→' : `${userCount} account${userCount === 1 ? '' : 's'} →`}
              </span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};

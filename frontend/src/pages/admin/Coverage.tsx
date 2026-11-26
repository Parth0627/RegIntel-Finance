import React, { useState, useEffect } from 'react'
import {
  Inbox,
  Lock,
  RefreshCw,
  AlertTriangle,
} from 'lucide-react'
import { apiClient, AdminCompanyCoverageItem, IngestionRequestResponse } from '../../api/client'
import { ADMIN_TOKEN } from '../../api/adminAuth'

export const AdminCoveragePage: React.FC = () => {
  const [adminToken, setAdminToken] = useState(ADMIN_TOKEN)
  const [coverageData, setCoverageData] = useState<AdminCompanyCoverageItem[]>([])
  const [ingestionRequests, setIngestionRequests] = useState<IngestionRequestResponse[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const fetchData = async () => {
    setIsLoading(true)
    setErrorMsg(null)
    try {
      const [covRes, reqRes] = await Promise.all([
        apiClient.getAdminCoverage(adminToken),
        apiClient.getAdminIngestionRequests(adminToken),
      ])

      if (covRes.data) {
        setCoverageData(covRes.data.companies)
      }
      if (reqRes.data) {
        setIngestionRequests(reqRes.data)
      }
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to load coverage data. Verify admin credentials.')
    } finally {
      setIsLoading(false)
    }
  }

  useEffect(() => {
    fetchData()
  }, [])

  const getBadgeClass = (state: string) => {
    switch (state) {
      case 'VERIFIED':
        return 'bg-success-soft text-success border-success/30'
      case 'AUTO_EXTRACTED':
        return 'bg-warning-soft text-warning border-warning/30'
      case 'INGESTING':
        return 'bg-primary-soft text-primary border-primary/30'
      case 'NOT_INGESTED':
      default:
        return 'bg-surface text-text-muted border-border'
    }
  }

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between pb-4 border-b border-border">
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="text-xl font-bold text-text tracking-tight">Admin Registry & Coverage Matrix</h1>
            <span className="px-2 py-0.5 rounded text-[13px] font-mono bg-primary-soft text-primary font-semibold">
              ADMIN MODE
            </span>
          </div>
          <p className="text-xs text-text-muted mt-1">
            Pipeline stage, review status and customer ingestion requests for every registered company, including those hidden from customers.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2">
            <Lock className="w-3.5 h-3.5 text-text-muted" />
            <input
              type="password"
              value={adminToken}
              onChange={(e) => setAdminToken(e.target.value)}
              placeholder="Admin Token"
              className="text-xs px-2.5 py-1 rounded border border-border bg-surface-raised text-text font-mono w-44"
              title="Authorization Token"
            />
          </div>
          <button
            onClick={fetchData}
            disabled={isLoading}
            className="px-3 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-xs font-medium text-text flex items-center space-x-1.5 transition-colors"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {errorMsg && (
        <div className="p-3 rounded bg-danger-soft border border-danger/30 text-danger text-xs flex items-center space-x-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Coverage Table */}
      <div className="bg-surface-raised rounded border border-border shadow-2xs overflow-hidden">
        <div className="px-5 py-3 border-b border-border bg-surface flex items-center justify-between">
          <span className="text-xs font-bold text-text uppercase tracking-wider">
            Registered companies ({coverageData.length})
          </span>
          <span className="text-[13px] text-text-muted" data-testid="coverage-visibility-counts">
            {coverageData.filter((c) => c.is_active !== false).length} shown to customers ·{' '}
            {coverageData.filter((c) => c.is_active === false).length} hidden
          </span>
          <span className="text-[13px] text-text-muted">
            Source: <code className="font-mono">data/registry/companies.yaml</code>
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-surface/50 border-b border-border text-[13px] text-text-muted uppercase">
              <tr>
                <th className="px-4 py-2.5">Company</th>
                <th className="px-3 py-2.5">Sector Group</th>
                <th className="px-3 py-2.5">Coverage State</th>
                <th className="px-3 py-2.5">Pipeline Stage</th>
                <th className="px-3 py-2.5 text-right">Filings</th>
                <th className="px-3 py-2.5 text-right">Candidates</th>
                <th className="px-3 py-2.5 text-right">Accepted</th>
                <th className="px-3 py-2.5 text-right">Needs Review</th>
                <th className="px-3 py-2.5 text-right">Rejected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {coverageData.map((c) => (
                <tr key={c.company_id} className="hover:bg-surface/70 transition-colors">
                  <td className="px-4 py-3 font-semibold text-text">
                    <div className="flex items-center gap-2">
                      <span>{c.canonical_name}</span>
                      {c.is_active === false && (
                        <span
                          className="px-1.5 py-0.5 rounded text-[13px] font-normal border border-border bg-surface text-text-muted"
                          title="Not shown on customer pages (outside the 33-company demo set)"
                          data-testid="hidden-badge"
                        >
                          Hidden from customers
                        </span>
                      )}
                    </div>
                    <div className="text-[13px] text-text-muted font-mono font-normal">
                      CIN: {c.cin || 'null (unverified)'}
                    </div>
                  </td>
                  <td className="px-3 py-3 text-text-muted font-medium">{c.sector_group || 'Other'}</td>
                  <td className="px-3 py-3">
                    <span
                      className={`px-2 py-0.5 rounded text-[13px] font-semibold font-mono border ${getBadgeClass(
                        c.coverage_state
                      )}`}
                    >
                      {c.coverage_state}
                    </span>
                  </td>
                  <td className="px-3 py-3 font-mono text-[13px] text-text-muted capitalize">
                    {c.pipeline_stage.toLowerCase()}
                  </td>
                  <td className="px-3 py-3 text-right font-mono">{c.filings_count}</td>
                  <td className="px-3 py-3 text-right font-mono">{c.candidate_count}</td>
                  <td className="px-3 py-3 text-right font-mono font-semibold text-primary">{c.accepted_count}</td>
                  <td className="px-3 py-3 text-right font-mono font-semibold text-warning">{c.needs_review_count}</td>
                  <td className="px-3 py-3 text-right font-mono text-danger">{c.rejected_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Ingestion Requests Section */}
      <div className="bg-surface-raised rounded border border-border shadow-2xs overflow-hidden">
        <div className="px-5 py-3 border-b border-border bg-surface flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Inbox className="w-4 h-4 text-primary" />
            <span className="text-xs font-bold text-text uppercase tracking-wider">
              User Ingestion Requests ({ingestionRequests.length})
            </span>
          </div>
          <span className="text-[13px] text-text-muted">Recorded via end-user search &ldquo;Request Ingestion&rdquo;</span>
        </div>

        {ingestionRequests.length === 0 ? (
          <div className="p-8 text-center text-xs text-text-muted">
            No ingestion requests recorded yet.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left">
              <thead className="bg-surface/50 border-b border-border text-[13px] text-text-muted uppercase">
                <tr>
                  <th className="px-4 py-2.5">Request ID</th>
                  <th className="px-4 py-2.5">Company ID</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Notes</th>
                  <th className="px-4 py-2.5">Requested At</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border font-mono text-[13px]">
                {ingestionRequests.map((req) => (
                  <tr key={req.request_id} className="hover:bg-surface">
                    <td className="px-4 py-2.5 text-text font-medium">{req.request_id.slice(0, 8)}...</td>
                    <td className="px-4 py-2.5 text-text-muted">{req.company_id.slice(0, 8)}...</td>
                    <td className="px-4 py-2.5">
                      <span className="px-1.5 py-0.5 rounded text-[13px] bg-warning-soft text-warning font-semibold">
                        {req.status}
                      </span>
                    </td>
                    <td className="px-4 py-2.5 font-sans text-text-muted">{req.notes || 'End-user UI request'}</td>
                    <td className="px-4 py-2.5 text-text-muted">{new Date(req.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}

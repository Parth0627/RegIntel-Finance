import React, { useState, useEffect } from 'react';
import { CheckCircle2, Clock, UploadCloud, RefreshCw } from 'lucide-react';
import { apiClient, IngestionRequestResponse } from '../../api/client';
import { ADMIN_TOKEN } from '../../api/adminAuth'

interface AdminRequestsPageProps {
  onNavigate?: (path: string) => void;
}

export const AdminRequestsPage: React.FC<AdminRequestsPageProps> = ({ onNavigate }) => {
  const [adminToken] = useState(ADMIN_TOKEN);
  const [requests, setRequests] = useState<IngestionRequestResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadRequests = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await apiClient.getAdminIngestionRequests(adminToken);
      setRequests(res.data || []);
    } catch (err: any) {
      setError(err?.message || 'Failed to load ingestion requests');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadRequests();
  }, [adminToken]);

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-text">Customer Ingestion Requests</h1>
          <p className="text-xs text-text-muted mt-1">
            Requests submitted by customers for uningested companies in the RegIntel registry.
          </p>
        </div>

        <button
          onClick={loadRequests}
          disabled={isLoading}
          className="px-3 py-1.5 rounded border border-border bg-surface-raised hover:bg-surface text-xs font-medium text-text flex items-center space-x-1.5 shadow-2xs transition-colors"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div className="p-4 rounded border border-danger/30 bg-danger-soft text-danger text-xs">
          {error}
        </div>
      )}

      <div className="rounded border border-border bg-surface-raised overflow-hidden shadow-2xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="border-b border-border bg-surface text-text-muted text-[13px] uppercase font-semibold">
                <th className="px-4 py-3">Company</th>
                <th className="px-4 py-3">CIN</th>
                <th className="px-4 py-3">Requester</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Requested At</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-text-muted">
                    Loading requests...
                  </td>
                </tr>
              ) : requests.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-text-muted">
                    No customer ingestion requests recorded yet.
                  </td>
                </tr>
              ) : (
                requests.map((req) => (
                  <tr key={req.request_id} className="hover:bg-surface transition-colors">
                    <td className="px-4 py-3 font-medium text-text">{req.canonical_name}</td>
                    <td className="px-4 py-3 font-mono text-text-muted">{req.cin || 'null'}</td>
                    <td className="px-4 py-3 text-text-muted">{req.requested_by}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[13px] font-mono font-medium ${
                          req.status === 'FULFILLED'
                            ? 'bg-success-soft text-success'
                            : 'bg-warning-soft text-warning'
                        }`}
                      >
                        {req.status === 'FULFILLED' ? (
                          <CheckCircle2 className="w-3 h-3" />
                        ) : (
                          <Clock className="w-3 h-3" />
                        )}
                        <span>{req.status}</span>
                      </span>
                    </td>
                    <td className="px-4 py-3 text-text-muted font-mono text-[13px]">
                      {new Date(req.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {onNavigate && (
                        <button
                          onClick={() => onNavigate('/admin/ingest')}
                          className="px-2 py-1 rounded bg-primary-soft text-primary hover:bg-primary hover:text-primary-contrast transition-colors text-[13px] font-medium inline-flex items-center space-x-1"
                        >
                          <UploadCloud className="w-3 h-3" />
                          <span>Ingest</span>
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

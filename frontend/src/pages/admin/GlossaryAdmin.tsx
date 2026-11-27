import React, { useState, useEffect } from 'react';
import {
  BookOpen,
  CheckCircle,
  XCircle,
  Clock,
  Search,
  AlertCircle,
  FileText,
  HelpCircle,
  ShieldCheck,
  RefreshCw,
  Pencil,
} from 'lucide-react';
import { authFetch, toApiError } from '../../api/http';
import { GlossaryTermEditor } from '../../components/admin/GlossaryTermEditor';

interface SourceRef {
  source_type: string;
  citation: string;
  document_title?: string;
  page?: number;
  url?: string;
}

interface AuditLogEntry {
  action: string;
  reviewed_by: string | null;
  timestamp: string;
  note?: string;
}

interface GlossaryTerm {
  term_id: string;
  canonical_term: string;
  aliases: string[];
  category: string;
  difficulty: string;
  definition_text: string;
  plain_meaning?: string | null;
  why_it_matters?: string | null;
  how_to_read?: string | null;
  simple_analogy?: string | null;
  common_misconceptions?: string[];
  limitations?: string | null;
  status: 'DRAFT' | 'APPROVED';
  source_refs: SourceRef[];
  reviewed_by?: string | null;
  audit_log: AuditLogEntry[];
}

export const GlossaryAdminPage: React.FC = () => {
  const [terms, setTerms] = useState<GlossaryTerm[]>([]);
  const [selectedTerm, setSelectedTerm] = useState<GlossaryTerm | null>(null);
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'DRAFT' | 'APPROVED'>('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [editing, setEditing] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  const fetchTerms = async () => {
    setIsLoading(true);
    try {
      let url = '/v1/admin/glossary/terms';
      const params = new URLSearchParams();
      if (statusFilter !== 'ALL') {
        params.append('status_filter', statusFilter);
      }
      if (searchQuery.trim()) {
        params.append('search', searchQuery.trim());
      }
      if (params.toString()) {
        url += `?${params.toString()}`;
      }

      const res = await authFetch(url, { headers: {} });
      if (!res.ok) throw new Error(`HTTP error ${res.status}`);
      const json = await res.json();
      if (json.data) {
        setTerms(json.data);
        if (selectedTerm) {
          const updated = json.data.find((t: GlossaryTerm) => t.term_id === selectedTerm.term_id);
          if (updated) setSelectedTerm(updated);
        } else if (json.data.length > 0) {
          setSelectedTerm(json.data[0]);
        }
      }
    } catch (err: any) {
      console.error('Failed to load terms:', err);
      setStatusMessage({ text: 'Failed to load glossary terms', type: 'error' });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchTerms();
  }, [statusFilter]);

  const handleApprove = async (termId: string) => {
    setActionLoading(true);
    setStatusMessage(null);
    try {
      const res = await authFetch(`/v1/admin/glossary/terms/${termId}/approve?reviewer_id=admin_curator`, {
        method: 'POST',
        headers: {},
      });
      if (!res.ok) throw new Error((await toApiError(res)).message);
      const json = await res.json();
      if (json.data) {
        setStatusMessage({ text: `"${json.data.canonical_term}" approved. Learners can see it now.`, type: 'success' });
        await fetchTerms();
      }
    } catch (err: any) {
      setStatusMessage({ text: `Not approved: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const handleReject = async (termId: string) => {
    setActionLoading(true);
    setStatusMessage(null);
    try {
      const res = await authFetch(`/v1/admin/glossary/terms/${termId}/reject?reviewer_id=admin_curator`, {
        method: 'POST',
        headers: {},
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      if (json.data) {
        setStatusMessage({ text: `Term '${json.data.canonical_term}' returned to DRAFT.`, type: 'success' });
        await fetchTerms();
      }
    } catch (err: any) {
      setStatusMessage({ text: `Rejection failed: ${err.message}`, type: 'error' });
    } finally {
      setActionLoading(false);
    }
  };

  const draftCount = terms.filter((t) => t.status === 'DRAFT').length;
  const approvedCount = terms.filter((t) => t.status === 'APPROVED').length;

  return (
    <div className="w-full max-w-content mx-auto px-gutter py-4 space-y-4">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-b border-border pb-4">
        <div>
          <div className="flex items-center space-x-2">
            <BookOpen className="w-5 h-5 text-primary" />
            <h1 className="text-xl font-bold text-text">Glossary Knowledge Base Admin</h1>
          </div>
          <p className="text-xs text-text-muted mt-1">
            Review, verify, and approve financial terms knowledge base with audit logging.
          </p>
        </div>

        {/* Status badges */}
        <div className="flex items-center space-x-2">
          <button
            onClick={() => setStatusFilter('ALL')}
            className={`px-3 py-1.5 rounded text-xs font-medium transition-colors ${
              statusFilter === 'ALL'
                ? 'bg-primary text-primary-contrast'
                : 'bg-surface border border-border text-text hover:bg-surface-elevated'
            }`}
          >
            All ({terms.length})
          </button>
          <button
            onClick={() => setStatusFilter('DRAFT')}
            className={`px-3 py-1.5 rounded text-xs font-medium transition-colors flex items-center space-x-1 ${
              statusFilter === 'DRAFT'
                ? 'bg-warning text-white'
                : 'bg-surface border border-border text-text hover:bg-surface-elevated'
            }`}
          >
            <Clock className="w-3.5 h-3.5" />
            <span>Needs Review ({draftCount})</span>
          </button>
          <button
            onClick={() => setStatusFilter('APPROVED')}
            className={`px-3 py-1.5 rounded text-xs font-medium transition-colors flex items-center space-x-1 ${
              statusFilter === 'APPROVED'
                ? 'bg-success text-white'
                : 'bg-surface border border-border text-text hover:bg-surface-elevated'
            }`}
          >
            <CheckCircle className="w-3.5 h-3.5" />
            <span>Approved ({approvedCount})</span>
          </button>
        </div>
      </div>

      {/* Notifications */}
      {statusMessage && (
        <div
          className={`p-3 rounded text-xs flex items-center justify-between ${
            statusMessage.type === 'success'
              ? 'bg-success/10 text-success border border-success/20'
              : 'bg-danger/10 text-danger border border-danger/20'
          }`}
        >
          <span>{statusMessage.text}</span>
          <button onClick={() => setStatusMessage(null)} className="font-bold ml-2">
            ×
          </button>
        </div>
      )}

      {/* Main split view */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: Term List */}
        <div className="lg:col-span-5 bg-surface border border-border rounded-lg p-4 space-y-3">
          <div className="flex items-center space-x-2">
            <div className="relative flex-1">
              <Search className="w-4 h-4 absolute left-3 top-2.5 text-text-muted" />
              <input
                type="text"
                placeholder="Search canonical terms, IDs..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && fetchTerms()}
                className="w-full pl-9 pr-3 py-1.5 text-xs bg-bg border border-border rounded text-text placeholder-text-muted focus:outline-none focus:ring-1 focus:ring-primary"
              />
            </div>
            <button
              onClick={fetchTerms}
              className="p-1.5 bg-bg border border-border rounded text-text hover:bg-surface-elevated"
              title="Refresh list"
            >
              <RefreshCw className={`w-4 h-4 ${isLoading ? 'animate-spin' : ''}`} />
            </button>
          </div>

          <div className="divide-y divide-border max-h-[650px] overflow-y-auto pr-1">
            {isLoading ? (
              <div className="py-8 text-center text-xs text-text-muted animate-pulse">Loading terms...</div>
            ) : terms.length === 0 ? (
              <div className="py-8 text-center text-xs text-text-muted">No terms match your filter.</div>
            ) : (
              terms.map((t) => (
                <div
                  key={t.term_id}
                  onClick={() => {
                    setSelectedTerm(t);
                    setEditing(false);
                  }}
                  className={`p-3 cursor-pointer transition-colors rounded ${
                    selectedTerm?.term_id === t.term_id
                      ? 'bg-primary/10 border-l-4 border-primary'
                      : 'hover:bg-surface-elevated'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-xs text-text">{t.canonical_term}</span>
                    <span
                      className={`text-[13px] px-2 py-0.5 rounded font-mono uppercase tracking-wider ${
                        t.status === 'APPROVED'
                          ? 'bg-success/15 text-success'
                          : 'bg-warning/15 text-warning font-semibold'
                      }`}
                    >
                      {t.status}
                    </span>
                  </div>
                  <div className="flex items-center space-x-2 mt-1 text-[13px] text-text-muted">
                    <span className="capitalize">{t.category}</span>
                    <span>•</span>
                    <span className="capitalize">{t.difficulty}</span>
                    <span>•</span>
                    <span className="font-mono text-[13px]">{t.term_id}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right Column: Term Review & Audit Pane */}
        <div className="lg:col-span-7 bg-surface border border-border rounded-lg p-5 space-y-5">
          {selectedTerm ? (
            <>
              {/* Term Header & Action Buttons */}
              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-border pb-4">
                <div>
                  <div className="flex items-center space-x-2">
                    <h2 className="text-lg font-bold text-text">{selectedTerm.canonical_term}</h2>
                    <span
                      className={`text-xs px-2.5 py-0.5 rounded font-mono font-semibold uppercase ${
                        selectedTerm.status === 'APPROVED'
                          ? 'bg-success/20 text-success'
                          : 'bg-warning/20 text-warning'
                      }`}
                    >
                      {selectedTerm.status}
                    </span>
                  </div>
                  <p className="text-xs text-text-muted font-mono mt-0.5">ID: {selectedTerm.term_id}</p>
                </div>

                <div className="flex items-center space-x-2">
                  {!editing && (
                    <button
                      onClick={() => {
                        setStatusMessage(null);
                        setEditing(true);
                      }}
                      disabled={actionLoading}
                      className="px-3 py-2 rounded border border-border text-text text-xs font-semibold flex items-center space-x-1.5 hover:bg-surface-raised transition-colors disabled:opacity-50"
                      data-testid="glossary-edit"
                    >
                      <Pencil className="w-4 h-4" />
                      <span>Edit</span>
                    </button>
                  )}
                  {editing ? null : selectedTerm.status === 'DRAFT' ? (
                    <button
                      onClick={() => handleApprove(selectedTerm.term_id)}
                      disabled={actionLoading}
                      className="px-4 py-2 bg-success text-white rounded text-xs font-semibold flex items-center space-x-1.5 hover:bg-success/90 transition-colors disabled:opacity-50"
                    >
                      <CheckCircle className="w-4 h-4" />
                      <span>Approve Term</span>
                    </button>
                  ) : (
                    <button
                      onClick={() => handleReject(selectedTerm.term_id)}
                      disabled={actionLoading}
                      className="px-3 py-1.5 bg-warning/20 text-warning border border-warning/30 rounded text-xs font-semibold flex items-center space-x-1 hover:bg-warning/30 transition-colors disabled:opacity-50"
                    >
                      <XCircle className="w-4 h-4" />
                      <span>Return to Draft</span>
                    </button>
                  )}
                </div>
              </div>

              {editing ? (
                <GlossaryTermEditor
                  key={selectedTerm.term_id}
                  term={selectedTerm}
                  onCancel={() => setEditing(false)}
                  onSaved={async (t) => {
                    setEditing(false);
                    setStatusMessage({ text: `Saved changes to "${t.canonical_term}".`, type: 'success' });
                    await fetchTerms();
                  }}
                />
              ) : (
              /* Core Content Diff / Display */
              <div className="space-y-4 text-xs">
                {/* Definition */}
                <div>
                  <h3 className="font-semibold text-text mb-1 flex items-center space-x-1.5">
                    <FileText className="w-3.5 h-3.5 text-primary" />
                    <span>Definition</span>
                  </h3>
                  <p className="p-3 bg-bg border border-border rounded text-text leading-relaxed">
                    {selectedTerm.definition_text}
                  </p>
                </div>

                {/* Plain Meaning */}
                <div>
                  <h3 className="font-semibold text-text mb-1 flex items-center space-x-1.5">
                    <HelpCircle className="w-3.5 h-3.5 text-primary" />
                    <span>Plain Meaning (2 to 3 simple sentences)</span>
                  </h3>
                  <p className="p-3 bg-bg border border-border rounded text-text leading-relaxed">
                    {selectedTerm.plain_meaning || (
                      <span className="italic text-text-muted">Draft plain meaning pending authoring...</span>
                    )}
                  </p>
                </div>

                {/* Why It Matters & How to Read */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <h3 className="font-semibold text-text mb-1">Why It Matters</h3>
                    <p className="p-2.5 bg-bg border border-border rounded text-text leading-relaxed h-full">
                      {selectedTerm.why_it_matters || <span className="italic text-text-muted">Pending...</span>}
                    </p>
                  </div>
                  <div>
                    <h3 className="font-semibold text-text mb-1">How to Read (Neutral Interpretation)</h3>
                    <p className="p-2.5 bg-bg border border-border rounded text-text leading-relaxed h-full">
                      {selectedTerm.how_to_read || <span className="italic text-text-muted">Pending...</span>}
                    </p>
                  </div>
                </div>

                {/* Limitations */}
                <div>
                  <h3 className="font-semibold text-text mb-1 flex items-center space-x-1.5 text-danger">
                    <AlertCircle className="w-3.5 h-3.5" />
                    <span>Limitations (What it cannot tell you)</span>
                  </h3>
                  <p className="p-2.5 bg-bg border border-border rounded text-text leading-relaxed">
                    {selectedTerm.limitations || <span className="italic text-text-muted">None specified.</span>}
                  </p>
                </div>

                {/* Sources & Citations */}
                <div>
                  <h3 className="font-semibold text-text mb-1 flex items-center space-x-1.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-success" />
                    <span>Authoritative Regulatory Citations</span>
                  </h3>
                  <div className="p-2.5 bg-bg border border-border rounded space-y-1">
                    {selectedTerm.source_refs && selectedTerm.source_refs.length > 0 ? (
                      selectedTerm.source_refs.map((ref, idx) => (
                        <div key={idx} className="text-[13px] text-text-muted flex items-start space-x-1">
                          <span className="font-mono text-primary">•</span>
                          <span>
                            {ref.citation} {ref.document_title ? `(${ref.document_title})` : ''}
                          </span>
                        </div>
                      ))
                    ) : (
                      <span className="text-text-muted italic">No citations attached</span>
                    )}
                  </div>
                </div>

                {/* Audit Trail */}
                <div className="border-t border-border pt-4">
                  <h3 className="font-semibold text-text mb-2 flex items-center space-x-1.5">
                    <Clock className="w-3.5 h-3.5 text-text-muted" />
                    <span>Curator Audit Trail</span>
                  </h3>
                  <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                    {selectedTerm.audit_log && selectedTerm.audit_log.length > 0 ? (
                      selectedTerm.audit_log.map((entry, idx) => (
                        <div
                          key={idx}
                          className="p-2 bg-bg border border-border rounded text-[13px] flex items-center justify-between"
                        >
                          <div>
                            <span className="font-semibold font-mono text-text">{entry.action}</span>
                            <span className="text-text-muted ml-2">by {entry.reviewed_by || 'system_curator'}</span>
                            {entry.note && <p className="text-text-muted italic text-[13px] mt-0.5">{entry.note}</p>}
                          </div>
                          <span className="text-[13px] text-text-muted font-mono">{entry.timestamp}</span>
                        </div>
                      ))
                    ) : (
                      <div className="text-text-muted italic text-[13px]">No audit entries recorded yet.</div>
                    )}
                  </div>
                </div>
              </div>
              )}
            </>
          ) : (
            <div className="py-20 text-center text-text-muted text-xs">
              Select a term from the list to review its definition, pedagogical fields, and audit history.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

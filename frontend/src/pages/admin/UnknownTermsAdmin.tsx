import React, { useState, useEffect } from 'react';
import {
  HelpCircle,
  FilePlus2,
  Clock,
  Search,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  TrendingUp,
  Inbox,
} from 'lucide-react';
import { learningApi, UnknownTermItem } from '../../api/learningApi';

/** Mirrors the server's clean_term_name: drops question words such as "explain" or "what is". */
const cleanTermName = (text: string): string => {
  let name = text.trim();
  const leading =
    /^(please\s+)?(can you\s+)?(explain|define|describe|what\s+(is|are|does)(\s+(a|an|the))?|meaning\s+of|tell\s+me\s+about|how\s+does|how\s+do\s+i\s+read)\s+/i;
  for (let i = 0; i < 2; i++) name = name.replace(leading, '').trim();
  name = name.replace(/\s+(mean|means|meaning)$/i, '').replace(/^[\s?.!,;:"']+|[\s?.!,;:"']+$/g, '');
  name = name.replace(/\s+/g, ' ');
  return name ? name.charAt(0).toUpperCase() + name.slice(1) : text;
};

export const UnknownTermsAdminPage: React.FC = () => {
  const [items, setItems] = useState<UnknownTermItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'PENDING' | 'DRAFTED' | 'REJECTED'>('PENDING');
  const [searchQuery, setSearchQuery] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [actionLoadingId, setActionLoadingId] = useState<string | null>(null);
  const [draftingModalItem, setDraftingModalItem] = useState<UnknownTermItem | null>(null);
  const [draftNote, setDraftNote] = useState('');
  const [statusMessage, setStatusMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null);

  const fetchItems = async () => {
    setIsLoading(true);
    try {
      const res = await learningApi.listUnknownTerms(statusFilter, 100);
      if (res.data) {
        setItems(res.data);
      }
    } catch (err: any) {
      setStatusMessage({ text: `Failed to load unknown terms: ${err.message}`, type: 'error' });
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchItems();
  }, [statusFilter]);

  const handleDraftSubmit = async () => {
    if (!draftingModalItem) return;
    setActionLoadingId(draftingModalItem.id);
    try {
      const res = await learningApi.draftUnknownTerm(draftingModalItem.id, 'admin_editor', draftNote || 'Drafted via unknown terms admin queue');
      if (res.status === 'ok') {
        setStatusMessage({
          text: `Successfully drafted "${draftingModalItem.term_text}" into glossary. Review in Glossary Admin to approve.`,
          type: 'success',
        });
        setDraftingModalItem(null);
        setDraftNote('');
        fetchItems();
      } else {
        throw new Error(res.error?.message || 'Failed to draft term');
      }
    } catch (err: any) {
      setStatusMessage({ text: `Drafting error: ${err.message}`, type: 'error' });
    } finally {
      setActionLoadingId(null);
    }
  };

  const filteredItems = items.filter((item) => {
    if (!searchQuery.trim()) return true;
    return item.term_text.toLowerCase().includes(searchQuery.toLowerCase());
  });

  const pendingCount = items.filter((i) => i.status === 'PENDING').length;
  const draftedCount = items.filter((i) => i.status === 'DRAFTED').length;
  const totalQueriesCount = items.reduce((sum, i) => sum + i.count, 0);

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 border-b border-border pb-4">
        <div>
          <div className="flex items-center space-x-2.5">
            <div className="p-2 rounded bg-primary/10 text-primary">
              <HelpCircle className="w-5 h-5" />
            </div>
            <h1 className="text-xl font-semibold text-text tracking-tight">Unknown Terms Curation</h1>
          </div>
          <p className="text-xs text-text-muted mt-1">
            Review unrecognized financial terms queried by learners and draft high-frequency concepts into the curated statutory glossary.
          </p>
        </div>

        <button
          onClick={fetchItems}
          disabled={isLoading}
          className="flex items-center space-x-1.5 px-3 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-xs text-text transition-colors self-start md:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* Status Alert */}
      {statusMessage && (
        <div
          className={`p-3 rounded border text-xs flex items-center justify-between ${
            statusMessage.type === 'success'
              ? 'bg-success-soft text-success border-success/30'
              : 'bg-danger-soft text-danger border-danger/30'
          }`}
        >
          <div className="flex items-center space-x-2">
            {statusMessage.type === 'success' ? <CheckCircle2 className="w-4 h-4" /> : <AlertCircle className="w-4 h-4" />}
            <span>{statusMessage.text}</span>
          </div>
          <button onClick={() => setStatusMessage(null)} className="text-xs hover:underline font-mono">
            Dismiss
          </button>
        </div>
      )}

      {/* Summary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div className="p-3.5 rounded border border-border bg-surface flex items-center justify-between">
          <div>
            <div className="text-[13px] text-text-muted uppercase tracking-wider font-semibold">Pending Triage</div>
            <div className="text-2xl font-mono font-bold text-text mt-0.5">{pendingCount}</div>
          </div>
          <div className="w-8 h-8 rounded bg-warning-soft text-warning flex items-center justify-center">
            <Clock className="w-4 h-4" />
          </div>
        </div>

        <div className="p-3.5 rounded border border-border bg-surface flex items-center justify-between">
          <div>
            <div className="text-[13px] text-text-muted uppercase tracking-wider font-semibold">Drafted Into Glossary</div>
            <div className="text-2xl font-mono font-bold text-text mt-0.5">{draftedCount}</div>
          </div>
          <div className="w-8 h-8 rounded bg-success-soft text-success flex items-center justify-center">
            <CheckCircle2 className="w-4 h-4" />
          </div>
        </div>

        <div className="p-3.5 rounded border border-border bg-surface flex items-center justify-between">
          <div>
            <div className="text-[13px] text-text-muted uppercase tracking-wider font-semibold">Total Query Invocations</div>
            <div className="text-2xl font-mono font-bold text-text mt-0.5">{totalQueriesCount}</div>
          </div>
          <div className="w-8 h-8 rounded bg-primary-soft text-primary flex items-center justify-center">
            <TrendingUp className="w-4 h-4" />
          </div>
        </div>
      </div>

      {/* Controls Bar: Filters & Search */}
      <div className="flex flex-col sm:flex-row items-stretch sm:items-center justify-between gap-3 bg-surface p-3 rounded border border-border">
        {/* Status Tabs */}
        <div className="flex items-center space-x-1">
          {(['ALL', 'PENDING', 'DRAFTED', 'REJECTED'] as const).map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3 py-1.5 rounded text-xs font-medium transition-colors ${
                statusFilter === st
                  ? 'bg-primary text-primary-contrast'
                  : 'text-text-muted hover:text-text hover:bg-surface-raised'
              }`}
            >
              {st}
            </button>
          ))}
        </div>

        {/* Search */}
        <div className="relative w-full sm:w-64">
          <Search className="w-3.5 h-3.5 absolute left-2.5 top-1/2 -translate-y-1/2 text-text-muted" />
          <input
            type="text"
            placeholder="Search unknown query..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-8 pr-3 py-1.5 rounded border border-border bg-surface-raised text-xs text-text placeholder-text-muted focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>
      </div>

      {/* Table */}
      <div className="border border-border rounded overflow-hidden bg-surface">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="border-b border-border bg-surface-raised text-text-muted uppercase tracking-wider text-[13px]">
              <th className="py-2.5 px-4 font-semibold">Queried Term / Phrasing</th>
              <th className="py-2.5 px-4 font-semibold w-24 text-center">Frequency</th>
              <th className="py-2.5 px-4 font-semibold w-28">Status</th>
              <th className="py-2.5 px-4 font-semibold w-36">First / Last Seen</th>
              <th className="py-2.5 px-4 font-semibold w-32">Reviewer</th>
              <th className="py-2.5 px-4 font-semibold w-36 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {isLoading ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-text-muted">
                  <div className="flex items-center justify-center space-x-2">
                    <RefreshCw className="w-4 h-4 animate-spin text-primary" />
                    <span>Loading unknown term triage queue...</span>
                  </div>
                </td>
              </tr>
            ) : filteredItems.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-text-muted">
                  <Inbox className="w-6 h-6 mx-auto mb-2 opacity-40" />
                  No unknown terms matching filter.
                </td>
              </tr>
            ) : (
              filteredItems.map((item) => (
                <tr key={item.id} className="hover:bg-surface-raised/50 transition-colors">
                  <td className="py-3 px-4 font-medium text-text">
                    <span className="font-mono text-xs">{item.term_text}</span>
                  </td>
                  <td className="py-3 px-4 text-center">
                    <span className="inline-flex items-center px-2 py-0.5 rounded font-mono text-[13px] font-bold bg-primary-soft text-primary">
                      {item.count}×
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`inline-flex items-center px-2 py-0.5 rounded text-[13px] font-semibold ${
                        item.status === 'PENDING'
                          ? 'bg-warning-soft text-warning'
                          : item.status === 'DRAFTED'
                          ? 'bg-success-soft text-success'
                          : 'bg-danger-soft text-danger'
                      }`}
                    >
                      {item.status}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-[13px] text-text-muted">
                    <div>{new Date(item.last_seen_at).toLocaleDateString()}</div>
                    <div className="text-[13px] text-text-subtle">{new Date(item.last_seen_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</div>
                  </td>
                  <td className="py-3 px-4 text-[13px] text-text-muted font-mono">
                    {item.reviewed_by || '—'}
                  </td>
                  <td className="py-3 px-4 text-right">
                    {item.status === 'PENDING' ? (
                      <button
                        onClick={() => {
                          setDraftingModalItem(item);
                          setDraftNote('');
                        }}
                        disabled={actionLoadingId === item.id}
                        className="inline-flex items-center space-x-1 px-2.5 py-1 rounded bg-primary text-primary-contrast hover:bg-primary-hover text-[13px] font-medium transition-colors"
                      >
                        <FilePlus2 className="w-3 h-3" />
                        <span>Draft into Glossary</span>
                      </button>
                    ) : (
                      <span className="text-[13px] text-text-subtle font-mono">
                        {item.status === 'DRAFTED' ? 'In Editorial Draft' : 'Dismissed'}
                      </span>
                    )}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Drafting Modal */}
      {draftingModalItem && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="bg-surface-raised border border-border rounded-lg shadow-xl max-w-md w-full p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-border pb-3">
              <div className="flex items-center space-x-2">
                <FilePlus2 className="w-4 h-4 text-primary" />
                <h3 className="text-sm font-semibold text-text">Draft Unknown Term Into Glossary</h3>
              </div>
              <button
                onClick={() => setDraftingModalItem(null)}
                className="text-text-muted hover:text-text text-sm font-mono"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3 text-xs">
              <div>
                <label className="text-text-muted block text-[13px] font-medium mb-1">Queried Text</label>
                <div className="p-2 rounded bg-surface border border-border font-mono text-text">
                  {draftingModalItem.term_text}
                </div>
              </div>

              <div>
                <label className="text-text-muted block text-[13px] font-medium mb-1">Draft name</label>
                <div className="p-2 rounded bg-surface border border-border text-text text-[13px]" data-testid="draft-name-preview">
                  {cleanTermName(draftingModalItem.term_text)}
                </div>
                <p className="text-[13px] text-text-muted mt-1">
                  The draft starts with placeholder text. Open it in Glossary Terms, click Edit to rename it and write each
                  field, then approve it. Approval is refused while placeholder text remains.
                </p>
              </div>

              <div>
                <label className="text-text-muted block text-[13px] font-medium mb-1">Editorial Note / Source</label>
                <textarea
                  rows={3}
                  value={draftNote}
                  onChange={(e) => setDraftNote(e.target.value)}
                  placeholder="e.g. High learner interest from M3 chatbot queries; requires statutory definition and formula linking."
                  className="w-full p-2 rounded border border-border bg-surface text-text placeholder-text-muted text-xs focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>

              <div className="p-2.5 rounded bg-primary-soft text-text text-[13px] border border-primary/20">
                This will create a new entry with status <span className="font-semibold text-primary font-mono">DRAFT</span>. It will not be served to learners until formally approved by an administrator in Glossary Terms admin.
              </div>
            </div>

            <div className="flex items-center justify-end space-x-2 pt-2 border-t border-border">
              <button
                onClick={() => setDraftingModalItem(null)}
                className="px-3 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-xs text-text transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleDraftSubmit}
                disabled={actionLoadingId !== null}
                className="px-3 py-1.5 rounded bg-primary text-primary-contrast hover:bg-primary-hover text-xs font-medium flex items-center space-x-1.5 transition-colors disabled:opacity-50"
              >
                {actionLoadingId !== null ? <RefreshCw className="w-3.5 h-3.5 animate-spin" /> : <FilePlus2 className="w-3.5 h-3.5" />}
                <span>Confirm Draft</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

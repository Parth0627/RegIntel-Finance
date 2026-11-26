import React, { useCallback, useEffect, useState } from 'react'
import {
  CheckCircle2,
  XCircle,
  AlertTriangle,
  FileText,
  ChevronRight,
  ChevronLeft,
  RefreshCw,
  Edit3,
  SlidersHorizontal,
  ExternalLink,
  ShieldCheck,
  Check,
  X,
  Keyboard,
} from 'lucide-react'
import { adminAuthHeaders } from '../../api/adminAuth'

interface ReviewItemSummary {
  review_id: string
  item_type: 'FACT' | 'ENTITY_MATCH' | 'CONFLICT'
  fact_id?: string | null
  decision_id?: string | null
  company_id?: string | null
  version_id?: string | null
  reason_codes: string[]
  priority: number
  status: 'OPEN' | 'IN_REVIEW' | 'RESOLVED'
  version: number
  assigned_to?: string | null
  created_at: string
  resolved_at?: string | null
  company_name?: string | null
  headline?: string | null
}

interface FactReviewDetail {
  fact_id: string
  subject_mention?: string | null
  subject_entity_id?: string | null
  subject_entity_name?: string | null
  relation_type: string
  object_mention?: string | null
  object_entity_id?: string | null
  object_entity_name?: string | null
  value_numeric?: string | number | null
  unit?: string | null
  period?: string | null
  basis?: string | null
  status: string
  evidence_id?: string | null
  evidence_quote?: string | null
  evidence_page?: number | null
  evidence_bbox?: number[] | null
  version_id?: string | null
}

interface ValidationResultSummary {
  check_name: string
  passed: boolean
  detail_json: Record<string, any>
  run_at: string
}

interface CandidateEntitySuggestion {
  entity_id: string
  canonical_name: string
  cin?: string | null
  entity_type: string
  score?: number | null
}

interface ReviewItemDetail {
  item: ReviewItemSummary
  fact?: FactReviewDetail | null
  validation_results: ValidationResultSummary[]
  candidate_entities: CandidateEntitySuggestion[]
  existing_conflicts: FactReviewDetail[]
}

interface ReviewListResponse {
  items: ReviewItemSummary[]
  total: number
  open_count: number
  resolved_count: number
  progress_percentage: number
}

interface Envelope<T> {
  status: string
  data: T | null
  warnings: Array<{ code: string; message: string }>
}

export const ReviewPage: React.FC = () => {
  const [items, setItems] = useState<ReviewItemSummary[]>([])
  const [total, setTotal] = useState<number>(0)
  const [openCount, setOpenCount] = useState<number>(0)
  const [resolvedCount, setResolvedCount] = useState<number>(0)
  const [progress, setProgress] = useState<number>(0)
  const [loading, setLoading] = useState<boolean>(true)
  const [selectedReviewId, setSelectedReviewId] = useState<string | null>(null)
  const [detail, setDetail] = useState<ReviewItemDetail | null>(null)
  const [detailLoading, setDetailLoading] = useState<boolean>(false)
  const [statusFilter, setStatusFilter] = useState<string>('ALL')
  const [typeFilter, setTypeFilter] = useState<string>('ALL')
  const [editorName, setEditorName] = useState<string>('admin@regintel.com')
  const [reviewerNote, setReviewerNote] = useState<string>('')
  const [isEditing, setIsEditing] = useState<boolean>(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)

  // Edit form fields
  const [editRelation, setEditRelation] = useState<string>('')
  const [editValue, setEditValue] = useState<string>('')
  const [editUnit, setEditUnit] = useState<string>('')
  const [editPeriod, setEditPeriod] = useState<string>('')

  const fetchItems = useCallback(async () => {
    setLoading(true)
    try {
      let url = '/v1/review/items?limit=100'
      if (statusFilter !== 'ALL') url += `&status=${statusFilter}`
      if (typeFilter !== 'ALL') url += `&type=${typeFilter}`
      const res = await fetch(url, { headers: adminAuthHeaders() })
      const json: Envelope<ReviewListResponse> = await res.json()
      if (json.data) {
        setItems(json.data.items)
        setTotal(json.data.total)
        setOpenCount(json.data.open_count)
        setResolvedCount(json.data.resolved_count)
        setProgress(json.data.progress_percentage)
      }
    } catch (e) {
      console.error('Failed to load review items', e)
    } finally {
      setLoading(false)
    }
  }, [statusFilter, typeFilter])

  const fetchDetail = useCallback(async (reviewId: string) => {
    setDetailLoading(true)
    setActionError(null)
    setActionSuccess(null)
    setIsEditing(false)
    try {
      const res = await fetch(`/v1/review/items/${reviewId}`, { headers: adminAuthHeaders() })
      const json: Envelope<ReviewItemDetail> = await res.json()
      if (json.data) {
        setDetail(json.data)
        if (json.data.fact) {
          setEditRelation(json.data.fact.relation_type || '')
          setEditValue(json.data.fact.value_numeric?.toString() || '')
          setEditUnit(json.data.fact.unit || '')
          setEditPeriod(json.data.fact.period || '')
        }
      }
    } catch (e) {
      console.error('Failed to load review detail', e)
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    fetchItems()
  }, [fetchItems])

  useEffect(() => {
    if (selectedReviewId) {
      fetchDetail(selectedReviewId)
    } else {
      setDetail(null)
    }
  }, [selectedReviewId, fetchDetail])

  // Submit decision
  const handleDecision = async (
    action: string,
    extraFields?: {
      edited_fields?: any
      target_entity_id?: string
      winner_fact_id?: string
    }
  ) => {
    if (!detail) return
    setActionError(null)
    setActionSuccess(null)

    const payload: any = {
      action,
      editor: editorName,
      expected_version: detail.item.version,
      note: reviewerNote || undefined,
    }

    if (extraFields?.edited_fields) {
      payload.edited_fields = extraFields.edited_fields
    }
    if (extraFields?.target_entity_id) {
      payload.target_entity_id = extraFields.target_entity_id
    }
    if (extraFields?.winner_fact_id) {
      payload.winner_fact_id = extraFields.winner_fact_id
    }

    try {
      const res = await fetch(`/v1/review/items/${detail.item.review_id}/decision`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...adminAuthHeaders() },
        body: JSON.stringify(payload),
      })
      const data = await res.json()
      if (!res.ok) {
        setActionError(data.error?.message || 'Failed to submit decision')
      } else {
        setActionSuccess(`Decision recorded: ${action}`)
        setReviewerNote('')
        setIsEditing(false)
        // Refresh detail & item list
        await fetchDetail(detail.item.review_id)
        await fetchItems()
      }
    } catch (err: any) {
      setActionError(err.message || 'Network error')
    }
  }

  // Next / Previous navigation
  const selectAdjacent = (direction: 'next' | 'prev') => {
    if (!items.length) return
    const currentIndex = items.findIndex((it) => it.review_id === selectedReviewId)
    if (direction === 'next') {
      const nextIndex = currentIndex < items.length - 1 ? currentIndex + 1 : 0
      setSelectedReviewId(items[nextIndex].review_id)
    } else {
      const prevIndex = currentIndex > 0 ? currentIndex - 1 : items.length - 1
      setSelectedReviewId(items[prevIndex].review_id)
    }
  }

  // Keyboard shortcuts (a: Accept, r: Reject, n: Next, p: Prev)
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't trigger if focus is inside an input/textarea
      const tag = (e.target as HTMLElement)?.tagName?.toLowerCase()
      if (tag === 'input' || tag === 'textarea' || tag === 'select') return

      if (e.key === 'a' || e.key === 'A') {
        if (detail && detail.item.status !== 'RESOLVED') {
          handleDecision('ACCEPT')
        }
      } else if (e.key === 'r' || e.key === 'R') {
        if (detail && detail.item.status !== 'RESOLVED') {
          handleDecision('REJECT')
        }
      } else if (e.key === 'n' || e.key === 'j') {
        selectAdjacent('next')
      } else if (e.key === 'p' || e.key === 'k') {
        selectAdjacent('prev')
      } else if (e.key === 'Escape') {
        setSelectedReviewId(null)
      }
    }

    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [detail, items, selectedReviewId])

  const handleSyncQueue = async () => {
    try {
      await fetch('/v1/review/sync', { method: 'POST', headers: adminAuthHeaders() })
      fetchItems()
    } catch (e) {
      console.error(e)
    }
  }

  return (
    <div className="min-h-screen bg-bg text-text flex flex-col font-sans">
      {/* Top Header */}
      <header className="border-b border-border bg-surface px-6 py-3 flex items-center justify-between">
        <div className="flex items-center space-x-3">
          <div className="w-6 h-6 rounded bg-primary flex items-center justify-center text-primary-contrast text-xs font-semibold">
            R
          </div>
          <div>
            <span className="font-semibold text-sm tracking-tight text-text">
              RegIntel Finance
            </span>
            <span className="text-xs text-text-muted ml-2">/ Admin Review Queue</span>
          </div>
        </div>

        {/* Quick Reviewer Identity & Sync */}
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-1.5 text-xs text-text-muted">
            <span className="font-medium text-text-subtle">Reviewer:</span>
            <input
              type="text"
              value={editorName}
              onChange={(e) => setEditorName(e.target.value)}
              className="px-2 py-1 text-xs border border-border rounded bg-surface-raised text-text font-mono w-44"
            />
          </div>
          <button
            onClick={handleSyncQueue}
            className="px-2.5 py-1 text-xs rounded border border-border bg-surface-raised hover:bg-surface text-text flex items-center space-x-1 transition-colors"
            title="Scan database for new unvalidated/conflict items"
          >
            <RefreshCw className="w-3 h-3 text-text-muted" />
            <span>Sync</span>
          </button>
        </div>
      </header>

      {/* Main Review Dashboard */}
      <div className="flex-1 flex flex-col px-gutter py-4 max-w-content mx-auto w-full">
        {/* Progress & Stats Bar */}
        <div className="bg-surface border border-border rounded p-4 mb-4 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center space-x-2">
              <h1 className="text-base font-semibold text-text">Human-in-the-Loop Review</h1>
              <span className="text-xs px-2 py-0.5 rounded bg-primary-soft text-primary font-mono font-medium">
                M1.7 ECREx
              </span>
            </div>
            <p className="text-xs text-text-muted">
              Resolve ambiguous entities, cross-version conflicts, and validation warnings before publishing.
            </p>
          </div>

          <div className="flex items-center space-x-6">
            <div className="text-right">
              <div className="text-xs text-text-muted">Progress</div>
              <div className="text-sm font-semibold text-text">
                {resolvedCount} / {total}{' '}
                <span className="text-xs font-normal text-text-muted">
                  ({progress}%)
                </span>
              </div>
            </div>
            <div className="w-36 bg-surface border border-border rounded-full h-2.5 overflow-hidden">
              <div
                className="bg-success h-full transition-all duration-300"
                style={{ width: `${progress}%` }}
              />
            </div>
          </div>
        </div>

        {/* Queue Filter Bar */}
        <div className="flex items-center justify-between mb-3 text-xs">
          <div className="flex items-center space-x-3">
            <div className="flex items-center space-x-1.5">
              <SlidersHorizontal className="w-3.5 h-3.5 text-text-muted" />
              <span className="font-medium text-text-muted">Status:</span>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="border border-border rounded px-2 py-1 bg-surface-raised text-text font-medium"
              >
                <option value="ALL">All ({total})</option>
                <option value="OPEN">Open ({openCount})</option>
                <option value="RESOLVED">Resolved ({resolvedCount})</option>
              </select>
            </div>

            <div className="flex items-center space-x-1.5">
              <span className="font-medium text-text-muted">Type:</span>
              <select
                value={typeFilter}
                onChange={(e) => setTypeFilter(e.target.value)}
                className="border border-border rounded px-2 py-1 bg-surface-raised text-text font-medium"
              >
                <option value="ALL">All Types</option>
                <option value="FACT">Facts</option>
                <option value="CONFLICT">Conflicts</option>
                <option value="ENTITY_MATCH">Entity Matches</option>
              </select>
            </div>
          </div>

          {/* Keyboard Helper Badge */}
          <div className="hidden lg:flex items-center space-x-2 text-text-muted text-[13px]">
            <Keyboard className="w-3.5 h-3.5" />
            <span>Shortcuts:</span>
            <kbd className="px-1.5 py-0.5 bg-surface border border-border rounded text-[13px] font-mono">A</kbd>
            <span>Accept</span>
            <kbd className="px-1.5 py-0.5 bg-surface border border-border rounded text-[13px] font-mono">R</kbd>
            <span>Reject</span>
            <kbd className="px-1.5 py-0.5 bg-surface border border-border rounded text-[13px] font-mono">N/P</kbd>
            <span>Next/Prev</span>
          </div>
        </div>

        {/* Content Area: Table List or Split View Detail */}
        {!selectedReviewId ? (
          /* Table View */
          <div className="border border-border rounded bg-surface-raised overflow-hidden shadow-sm flex-1 flex flex-col">
            <div className="overflow-x-auto flex-1">
              <table className="w-full text-left text-xs">
                <thead className="bg-surface border-b border-border text-text-muted uppercase text-[13px] tracking-wider font-medium">
                  <tr>
                    <th className="py-2.5 px-3">Priority</th>
                    <th className="py-2.5 px-3">Type</th>
                    <th className="py-2.5 px-4">Item & Reason</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3">Version</th>
                    <th className="py-2.5 px-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {loading ? (
                    <tr>
                      <td colSpan={6} className="py-12 text-center text-text-muted">
                        Loading review queue items...
                      </td>
                    </tr>
                  ) : items.length === 0 ? (
                    <tr>
                      <td colSpan={6} className="py-12 text-center text-text-muted">
                        No review items matching the selected filters.
                      </td>
                    </tr>
                  ) : (
                    items.map((it) => (
                      <tr
                        key={it.review_id}
                        onClick={() => setSelectedReviewId(it.review_id)}
                        className="hover:bg-surface/60 cursor-pointer transition-colors"
                      >
                        <td className="py-2.5 px-3">
                          <span
                            className={`px-1.5 py-0.5 rounded text-[13px] font-mono font-semibold ${
                              it.priority === 1
                                ? 'bg-danger-soft text-danger border border-danger/30'
                                : 'bg-surface text-text-muted border border-border'
                            }`}
                          >
                            P{it.priority}
                          </span>
                        </td>
                        <td className="py-2.5 px-3">
                          <span className="font-mono text-[13px] text-text-muted font-medium">
                            {it.item_type}
                          </span>
                        </td>
                        <td className="py-2.5 px-4">
                          <div className="flex flex-wrap items-center gap-1.5">
                            {it.reason_codes.map((rc, idx) => (
                              <span
                                key={idx}
                                className="px-2 py-0.5 rounded bg-warning-soft text-warning text-[13px] font-mono border border-warning/20 font-medium"
                              >
                                {rc}
                              </span>
                            ))}
                            <span className="flex flex-col min-w-0">
                              <span className="text-text text-sm truncate max-w-md" title={it.headline || undefined}>
                                {it.headline || (it.fact_id ? `Fact ${it.fact_id.substring(0, 8)}` : it.decision_id)}
                              </span>
                              {it.company_name && (
                                <span className="text-text-subtle text-[13px] truncate max-w-md">{it.company_name}</span>
                              )}
                            </span>
                          </div>
                        </td>
                        <td className="py-2.5 px-3">
                          <span
                            className={`px-2 py-0.5 rounded text-[13px] font-medium ${
                              it.status === 'RESOLVED'
                                ? 'bg-success-soft text-success border border-success/30'
                                : 'bg-surface text-text-muted border border-border'
                            }`}
                          >
                            {it.status}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 font-mono text-text-subtle text-[13px]">
                          v{it.version}
                        </td>
                        <td className="py-2.5 px-3 text-right">
                          <button
                            onClick={(e) => {
                              e.stopPropagation()
                              setSelectedReviewId(it.review_id)
                            }}
                            className="text-xs text-primary hover:text-primary-hover font-medium inline-flex items-center space-x-1"
                          >
                            <span>Inspect</span>
                            <ChevronRight className="w-3.5 h-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          /* Split View Detail Mode */
          <div className="flex-1 flex flex-col border border-border rounded bg-surface-raised overflow-hidden shadow-sm">
            {/* Top Bar Navigation for Item */}
            <div className="bg-surface px-4 py-2 border-b border-border flex items-center justify-between">
              <div className="flex items-center space-x-3">
                <button
                  onClick={() => setSelectedReviewId(null)}
                  className="px-2 py-1 text-xs font-medium rounded border border-border bg-surface-raised hover:bg-surface text-text flex items-center space-x-1"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                  <span>Back to Queue</span>
                </button>
                <div className="text-xs font-mono text-text-muted">
                  ID: <span className="text-text font-semibold">{selectedReviewId}</span> (v{detail?.item.version})
                </div>
              </div>

              <div className="flex items-center space-x-2">
                <button
                  onClick={() => selectAdjacent('prev')}
                  className="p-1.5 rounded border border-border bg-surface-raised hover:bg-surface text-text"
                  title="Previous item (P / K)"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => selectAdjacent('next')}
                  className="p-1.5 rounded border border-border bg-surface-raised hover:bg-surface text-text"
                  title="Next item (N / J)"
                >
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            {/* Error / Success Toast Banner */}
            {actionError && (
              <div className="bg-danger-soft border-b border-danger/30 text-danger px-4 py-2 text-xs flex items-center justify-between">
                <span>{actionError}</span>
                <button onClick={() => setActionError(null)}>
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            )}
            {actionSuccess && (
              <div className="bg-success-soft border-b border-success/30 text-success px-4 py-2 text-xs flex items-center justify-between">
                <span>{actionSuccess}</span>
                <button onClick={() => setActionSuccess(null)}>
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
            )}

            {detailLoading || !detail ? (
              <div className="flex-1 flex items-center justify-center p-12 text-xs text-text-muted">
                Loading review detail...
              </div>
            ) : (
              /* Two-Column Split View */
              <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 divide-y lg:divide-y-0 lg:divide-x divide-border overflow-hidden">
                {/* Left Column: Source Document & Evidence Span Highlight */}
                <div className="p-4 flex flex-col bg-surface overflow-y-auto space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium uppercase tracking-wider text-text-muted flex items-center space-x-1.5">
                      <FileText className="w-3.5 h-3.5 text-primary" />
                      <span>Source Document Evidence</span>
                    </span>
                    {detail.fact?.version_id && (
                      <a
                        href={`/v1/filings/${detail.fact.version_id}/pdf`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-[13px] text-primary hover:underline flex items-center space-x-1 font-mono"
                      >
                        <span>Open PDF</span>
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>

                  {/* Highlighted Evidence Quote Box */}
                  <div className="border border-border rounded bg-surface-raised p-4 shadow-sm space-y-3">
                    <div className="flex items-center justify-between text-xs text-text-muted border-b border-border pb-2">
                      <span className="font-medium">
                        Page {detail.fact?.evidence_page ?? 'N/A'}
                      </span>
                      {detail.fact?.evidence_bbox && (
                        <span className="font-mono text-[13px] px-1.5 py-0.5 rounded bg-surface border border-border">
                          BBox: [{detail.fact.evidence_bbox.join(', ')}]
                        </span>
                      )}
                    </div>

                    <div className="text-xs leading-relaxed text-text">
                      <span className="text-text-muted font-serif italic mr-1">"</span>
                      <mark className="bg-highlight px-1.5 py-0.5 rounded text-text font-medium">
                        {detail.fact?.evidence_quote || 'No evidence quote recorded'}
                      </mark>
                      <span className="text-text-muted font-serif italic ml-1">"</span>
                    </div>
                  </div>

                  {/* Embedded PDF/Page Frame */}
                  <div className="flex-1 border border-border rounded bg-surface-raised overflow-hidden min-h-[360px] flex flex-col">
                    <div className="bg-surface px-3 py-1.5 border-b border-border text-[13px] text-text-muted flex items-center justify-between">
                      <span>Source View: Page {detail.fact?.evidence_page ?? 1}</span>
                      <span className="font-mono text-[13px] text-text-subtle">Content Addressed</span>
                    </div>
                    {detail.fact?.version_id ? (
                      <iframe
                        src={`/v1/filings/${detail.fact.version_id}/pdf#page=${detail.fact.evidence_page || 1}`}
                        title="Source PDF Viewer"
                        className="w-full flex-1 border-0"
                      />
                    ) : (
                      <div className="flex-1 flex items-center justify-center text-xs text-text-muted">
                        No PDF reference linked to this item
                      </div>
                    )}
                  </div>
                </div>

                {/* Right Column: Fact Details, Validation Checks, Actions */}
                <div className="p-4 flex flex-col bg-surface-raised overflow-y-auto space-y-4">
                  {/* Candidate Fact Overview */}
                  <div className="border border-border rounded p-3.5 space-y-3 bg-surface">
                    <div className="flex items-center justify-between pb-2 border-b border-border">
                      <span className="text-xs font-semibold text-text">Candidate Proposition</span>
                      <span
                        className={`text-[13px] px-2 py-0.5 rounded font-mono font-medium ${
                          detail.fact?.status === 'ACCEPTED'
                            ? 'bg-success-soft text-success border border-success/30'
                            : detail.fact?.status === 'REJECTED'
                            ? 'bg-danger-soft text-danger border border-danger/30'
                            : 'bg-warning-soft text-warning border border-warning/30'
                        }`}
                      >
                        {detail.fact?.status || 'UNKNOWN'}
                      </span>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-xs">
                      <div className="bg-surface-raised p-2 rounded border border-border">
                        <div className="text-[13px] text-text-muted uppercase">Subject</div>
                        <div className="font-medium text-text mt-0.5 truncate" title={detail.fact?.subject_mention || ''}>
                          {detail.fact?.subject_mention || 'N/A'}
                        </div>
                      </div>
                      <div className="bg-surface-raised p-2 rounded border border-border">
                        <div className="text-[13px] text-text-muted uppercase">Relation</div>
                        <div className="font-mono text-[13px] font-semibold text-primary mt-0.5">
                          {detail.fact?.relation_type || 'N/A'}
                        </div>
                      </div>
                      <div className="bg-surface-raised p-2 rounded border border-border">
                        <div className="text-[13px] text-text-muted uppercase">Object</div>
                        <div className="font-medium text-text mt-0.5 truncate" title={detail.fact?.object_mention || ''}>
                          {detail.fact?.object_mention || 'N/A'}
                        </div>
                      </div>
                    </div>

                    <div className="grid grid-cols-3 gap-2 text-xs">
                      <div className="bg-surface-raised p-2 rounded border border-border">
                        <div className="text-[13px] text-text-muted uppercase">Numeric Value</div>
                        <div className="font-mono font-medium text-text mt-0.5">
                          {detail.fact?.value_numeric ? `${detail.fact.value_numeric} ${detail.fact.unit || ''}` : 'N/A'}
                        </div>
                      </div>
                      <div className="bg-surface-raised p-2 rounded border border-border">
                        <div className="text-[13px] text-text-muted uppercase">Period</div>
                        <div className="font-mono font-medium text-text mt-0.5">
                          {detail.fact?.period || 'N/A'}
                        </div>
                      </div>
                      <div className="bg-surface-raised p-2 rounded border border-border">
                        <div className="text-[13px] text-text-muted uppercase">Basis</div>
                        <div className="text-text mt-0.5 truncate">
                          {detail.fact?.basis || 'N/A'}
                        </div>
                      </div>
                    </div>
                  </div>

                  {/* Validation Checks Checklist */}
                  <div className="space-y-2">
                    <span className="text-xs font-semibold text-text flex items-center space-x-1.5">
                      <ShieldCheck className="w-3.5 h-3.5 text-primary" />
                      <span>Deterministic Validation Results</span>
                    </span>

                    <div className="space-y-1.5">
                      {detail.validation_results.length === 0 ? (
                        <div className="text-xs text-text-muted p-2 border border-border rounded bg-surface">
                          No validation check records stored for this fact.
                        </div>
                      ) : (
                        detail.validation_results.map((vr, idx) => (
                          <div
                            key={idx}
                            className={`p-2 rounded border text-xs flex items-start justify-between ${
                              vr.passed
                                ? 'bg-success-soft/50 border-success/30'
                                : 'bg-danger-soft/50 border-danger/30'
                            }`}
                          >
                            <div className="flex items-start space-x-2">
                              {vr.passed ? (
                                <CheckCircle2 className="w-3.5 h-3.5 text-success shrink-0 mt-0.5" />
                              ) : (
                                <XCircle className="w-3.5 h-3.5 text-danger shrink-0 mt-0.5" />
                              )}
                              <div>
                                <span className="font-mono font-medium text-[13px] text-text">
                                  {vr.check_name}
                                </span>
                                {vr.detail_json?.reason && (
                                  <div className="text-[13px] text-text-muted mt-0.5">
                                    Reason: {vr.detail_json.reason}
                                  </div>
                                )}
                              </div>
                            </div>
                            <span
                              className={`text-[13px] font-mono px-1.5 py-0.5 rounded font-semibold ${
                                vr.passed ? 'text-success' : 'text-danger'
                              }`}
                            >
                              {vr.passed ? 'PASS' : 'FAIL'}
                            </span>
                          </div>
                        ))
                      )}
                    </div>
                  </div>

                  {/* Conflict Winner Selection (if conflict) */}
                  {detail.existing_conflicts.length > 0 && (
                    <div className="border border-warning/30 bg-warning-soft/40 p-3 rounded space-y-2 text-xs">
                      <div className="flex items-center space-x-1 text-warning font-semibold">
                        <AlertTriangle className="w-3.5 h-3.5" />
                        <span>Conflicting Observations Detected</span>
                      </div>
                      <p className="text-[13px] text-text-muted">
                        Select which fact should prevail or choose to keep both observations across versions.
                      </p>
                      <div className="space-y-1.5">
                        {detail.existing_conflicts.map((cf) => (
                          <div
                            key={cf.fact_id}
                            className="bg-surface-raised p-2 rounded border border-border flex items-center justify-between"
                          >
                            <div>
                              <div className="font-mono text-[13px]">
                                Value: {cf.value_numeric ?? 'None'} {cf.unit} ({cf.period})
                              </div>
                              <div className="text-[13px] text-text-muted">
                                Version: {cf.version_id?.substring(0, 8)}...
                              </div>
                            </div>
                            <button
                              onClick={() => handleDecision('PICK_CONFLICT_WINNER', { winner_fact_id: cf.fact_id })}
                              className="px-2 py-1 text-[13px] bg-primary text-primary-contrast rounded font-medium hover:bg-primary-hover"
                            >
                              Pick Winner
                            </button>
                          </div>
                        ))}
                      </div>
                      <button
                        onClick={() => handleDecision('KEEP_BOTH')}
                        className="w-full mt-2 px-2 py-1 text-xs border border-border bg-surface-raised text-text rounded font-medium hover:bg-surface"
                      >
                        Keep Both Observations
                      </button>
                    </div>
                  )}

                  {/* Entity Merge Suggestions (if entity match) */}
                  {detail.item.item_type === 'ENTITY_MATCH' && detail.candidate_entities.length > 0 && (
                    <div className="border border-border bg-surface p-3 rounded space-y-2 text-xs">
                      <span className="font-semibold text-text">Canonical Entity Suggestions</span>
                      <div className="max-h-36 overflow-y-auto space-y-1">
                        {detail.candidate_entities.map((ent) => (
                          <div
                            key={ent.entity_id}
                            className="bg-surface-raised p-2 rounded border border-border flex items-center justify-between"
                          >
                            <div>
                              <div className="font-medium text-text">{ent.canonical_name}</div>
                              <div className="text-[13px] font-mono text-text-muted">
                                {ent.cin || ent.entity_type}
                              </div>
                            </div>
                            <button
                              onClick={() => handleDecision('MERGE_ENTITY', { target_entity_id: ent.entity_id })}
                              className="px-2 py-1 text-[13px] rounded bg-primary text-primary-contrast font-medium hover:bg-primary-hover"
                            >
                              Merge
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Optional Edit Form */}
                  {isEditing && (
                    <div className="border border-primary/30 bg-primary-soft/30 p-3 rounded space-y-3 text-xs">
                      <span className="font-semibold text-text">Edit Candidate Fields Before Acceptance</span>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="text-[13px] text-text-muted">Relation</label>
                          <input
                            type="text"
                            value={editRelation}
                            onChange={(e) => setEditRelation(e.target.value)}
                            className="w-full p-1.5 border border-border rounded bg-surface-raised font-mono text-xs"
                          />
                        </div>
                        <div>
                          <label className="text-[13px] text-text-muted">Value Numeric</label>
                          <input
                            type="text"
                            value={editValue}
                            onChange={(e) => setEditValue(e.target.value)}
                            className="w-full p-1.5 border border-border rounded bg-surface-raised font-mono text-xs"
                          />
                        </div>
                        <div>
                          <label className="text-[13px] text-text-muted">Unit</label>
                          <input
                            type="text"
                            value={editUnit}
                            onChange={(e) => setEditUnit(e.target.value)}
                            className="w-full p-1.5 border border-border rounded bg-surface-raised text-xs"
                          />
                        </div>
                        <div>
                          <label className="text-[13px] text-text-muted">Period</label>
                          <input
                            type="text"
                            value={editPeriod}
                            onChange={(e) => setEditPeriod(e.target.value)}
                            className="w-full p-1.5 border border-border rounded bg-surface-raised text-xs"
                          />
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Reviewer Note Input */}
                  <div>
                    <label className="text-[13px] font-medium text-text-muted block mb-1">
                      Reviewer Note (Audit Trail)
                    </label>
                    <textarea
                      value={reviewerNote}
                      onChange={(e) => setReviewerNote(e.target.value)}
                      placeholder="Optional justification note for this decision..."
                      className="w-full p-2 border border-border rounded text-xs text-text bg-surface-raised"
                      rows={2}
                    />
                  </div>

                  {/* Decision Action Buttons */}
                  <div className="pt-2 border-t border-border flex flex-wrap gap-2">
                    <button
                      onClick={() => handleDecision('ACCEPT')}
                      disabled={detail.item.status === 'RESOLVED'}
                      className="flex-1 py-2 px-3 rounded bg-success hover:opacity-90 disabled:opacity-50 text-primary-contrast font-medium text-xs flex items-center justify-center space-x-1 transition-opacity"
                    >
                      <Check className="w-3.5 h-3.5" />
                      <span>Accept (A)</span>
                    </button>

                    <button
                      onClick={() => handleDecision('REJECT')}
                      disabled={detail.item.status === 'RESOLVED'}
                      className="flex-1 py-2 px-3 rounded bg-danger hover:opacity-90 disabled:opacity-50 text-primary-contrast font-medium text-xs flex items-center justify-center space-x-1 transition-opacity"
                    >
                      <X className="w-3.5 h-3.5" />
                      <span>Reject (R)</span>
                    </button>

                    {!isEditing ? (
                      <button
                        onClick={() => setIsEditing(true)}
                        disabled={detail.item.status === 'RESOLVED'}
                        className="py-2 px-3 rounded border border-border bg-surface-raised hover:bg-surface disabled:opacity-50 text-text font-medium text-xs flex items-center space-x-1"
                      >
                        <Edit3 className="w-3.5 h-3.5 text-text-muted" />
                        <span>Edit</span>
                      </button>
                    ) : (
                      <button
                        onClick={() =>
                          handleDecision('EDIT_AND_ACCEPT', {
                            edited_fields: {
                              relation_type: editRelation || undefined,
                              value_numeric: editValue || undefined,
                              unit: editUnit || undefined,
                              period: editPeriod || undefined,
                            },
                          })
                        }
                        className="py-2 px-3 rounded bg-primary hover:bg-primary-hover text-primary-contrast font-medium text-xs flex items-center space-x-1"
                      >
                        <Check className="w-3.5 h-3.5" />
                        <span>Save & Accept</span>
                      </button>
                    )}
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
export default ReviewPage

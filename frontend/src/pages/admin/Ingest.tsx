import React, { useState, useEffect } from 'react'
import {
  Upload,
  CheckCircle2,
  Clock,
  ArrowRight,
  ShieldAlert,
  FileText,
  Lock,
} from 'lucide-react'
import { apiClient, CompanySearchItem } from '../../api/client'
import { ADMIN_TOKEN } from '../../api/adminAuth'

const STAGES = [
  { key: 'register', label: '1. Register Document', desc: 'SHA-256 hash & metadata' },
  { key: 'parse', label: '2. Parse (Docling)', desc: 'Layout & tables extraction' },
  { key: 'chunk_index', label: '3. Chunk & Index', desc: 'Hybrid dense/sparse indexing' },
  { key: 'extract', label: '4. Extract Candidates', desc: 'Relation candidate generation' },
  { key: 'resolve', label: '5. Resolve Entities', desc: 'CIN/ISIN canonical matching' },
  { key: 'validate', label: '6. Validate Facts', desc: 'Deterministic check suite' },
]

export const AdminIngestPage: React.FC = () => {
  const [adminToken, setAdminToken] = useState(ADMIN_TOKEN)
  const [companies, setCompanies] = useState<CompanySearchItem[]>([])
  const [selectedCompanyId, setSelectedCompanyId] = useState('')
  const [filingType, setFilingType] = useState('DRHP')
  const [supersedesVersionId, setSupersedesVersionId] = useState('')
  const [selectedFile, setSelectedFile] = useState<File | null>(null)

  const [isSubmitting, setIsSubmitting] = useState(false)
  const [currentStageIndex, setCurrentStageIndex] = useState(-1)
  const [ingestResult, setIngestResult] = useState<any>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  useEffect(() => {
    apiClient.searchCompanies('')
      .then((res) => {
        if (res.data?.companies) {
          setCompanies(res.data.companies)
          if (res.data.companies.length > 0) {
            setSelectedCompanyId(res.data.companies[0].company_id)
          }
        }
      })
      .catch((err) => console.error('Failed to load companies:', err))
  }, [])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedCompanyId) {
      setErrorMsg('Please select a company.')
      return
    }
    if (!selectedFile) {
      setErrorMsg('Please select a PDF filing to upload.')
      return
    }

    setIsSubmitting(true)
    setErrorMsg(null)
    setIngestResult(null)
    setCurrentStageIndex(0)

    const formData = new FormData()
    formData.append('company_id', selectedCompanyId)
    formData.append('filing_type', filingType)
    if (supersedesVersionId.trim()) {
      formData.append('supersedes_version_id', supersedesVersionId.trim())
    }
    formData.append('file', selectedFile)

    // Simulate progressive stage advancement during processing
    const interval = setInterval(() => {
      setCurrentStageIndex((prev) => (prev < 5 ? prev + 1 : prev))
    }, 1200)

    try {
      const res = await apiClient.submitAdminIngest(formData, adminToken)
      clearInterval(interval)
      setCurrentStageIndex(6) // all complete
      setIngestResult(res.data)
    } catch (err: any) {
      clearInterval(interval)
      setErrorMsg(err.message || 'Ingestion failed.')
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <div className="flex items-center justify-between mb-6 pb-4 border-b border-border">
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="text-xl font-bold text-text tracking-tight">Admin Ingestion Pipeline</h1>
            <span className="px-2 py-0.5 rounded text-[13px] font-mono bg-primary-soft text-primary font-semibold">
              ADMIN MODE
            </span>
          </div>
          <p className="text-xs text-text-muted mt-1">
            Unattended regulatory document intake with idempotent stage-by-stage processing.
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <Lock className="w-3.5 h-3.5 text-text-muted" />
          <input
            type="password"
            value={adminToken}
            onChange={(e) => setAdminToken(e.target.value)}
            placeholder="Admin Token"
            className="text-xs px-2.5 py-1 rounded border border-border bg-surface-raised text-text font-mono w-48"
            title="Authorization Token"
          />
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-6">
        {/* Left Form (7 cols) */}
        <form onSubmit={handleSubmit} className="md:col-span-7 space-y-4 bg-surface-raised p-5 rounded border border-border shadow-2xs">
          <div>
            <label className="block text-xs font-semibold text-text mb-1">Company (from Registry)</label>
            <select
              value={selectedCompanyId}
              onChange={(e) => setSelectedCompanyId(e.target.value)}
              className="w-full text-xs px-3 py-2 rounded border border-border bg-surface-raised text-text font-medium"
            >
              {companies.map((c) => (
                <option key={c.company_id} value={c.company_id}>
                  {c.canonical_name} ({c.sector_group || c.sector || 'Unassigned'})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-text mb-1">Filing Type</label>
              <select
                value={filingType}
                onChange={(e) => setFilingType(e.target.value)}
                className="w-full text-xs px-3 py-2 rounded border border-border bg-surface-raised text-text font-medium"
              >
                <option value="DRHP">DRHP (Draft Offer)</option>
                <option value="RHP">RHP (Red Herring)</option>
                <option value="ANNUAL_REPORT">Annual Report</option>
                <option value="ADDENDUM">Addendum / Corrigendum</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-text mb-1">
                Supersedes Version <span className="font-normal text-text-muted">(Optional)</span>
              </label>
              <input
                type="text"
                value={supersedesVersionId}
                onChange={(e) => setSupersedesVersionId(e.target.value)}
                placeholder="e.g. ver-2024-01"
                className="w-full text-xs px-3 py-2 rounded border border-border bg-surface-raised text-text font-mono"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-text mb-1">Primary Route: Upload PDF Document</label>
            <div className="border-2 border-dashed border-border rounded p-4 text-center hover:bg-surface cursor-pointer relative">
              <input
                type="file"
                accept=".pdf"
                onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
              />
              <Upload className="w-6 h-6 text-primary mx-auto mb-2" />
              <div className="text-xs font-medium text-text">
                {selectedFile ? selectedFile.name : 'Click or drag PDF filing here'}
              </div>
              <div className="text-[13px] text-text-muted mt-1">
                {selectedFile ? `${(selectedFile.size / 1024 / 1024).toFixed(2)} MB` : 'SEBI Offer Document or Annual Report (Max 100MB)'}
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-text mb-1">
              Alternative Route: Fetch from SEBI URL <span className="font-normal text-danger">(Disabled)</span>
            </label>
            <input
              type="text"
              disabled
              value=""
              placeholder="https://www.sebi.gov.in/filings/..."
              className="w-full text-xs px-3 py-2 rounded border border-border bg-surface text-text-muted cursor-not-allowed font-mono"
            />
            <p className="text-[13px] text-text-muted mt-1">
              Direct SEBI document upload required in local development environment.
            </p>
          </div>

          {errorMsg && (
            <div className="p-3 rounded bg-danger-soft border border-danger/30 text-danger text-xs flex items-center space-x-2">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full py-2.5 px-4 rounded bg-primary text-primary-contrast text-xs font-semibold hover:bg-primary-hover transition-colors flex items-center justify-center space-x-2 disabled:opacity-50 shadow-sm"
          >
            {isSubmitting ? (
              <>
                <Clock className="w-4 h-4 animate-spin" />
                <span>Executing Pipeline Stages...</span>
              </>
            ) : (
              <>
                <FileText className="w-4 h-4" />
                <span>Run Pipeline Intake</span>
              </>
            )}
          </button>
        </form>

        {/* Right Stage Progression (5 cols) */}
        <div className="md:col-span-5 bg-surface-raised p-5 rounded border border-border shadow-2xs space-y-4">
          <h2 className="text-xs font-bold text-text uppercase tracking-wider">Pipeline Execution Stages</h2>

          <div className="space-y-3">
            {STAGES.map((s, idx) => {
              const isPast = currentStageIndex > idx
              const isCurrent = currentStageIndex === idx

              return (
                <div
                  key={s.key}
                  className={`p-3 rounded border text-xs transition-colors flex items-center justify-between ${
                    isCurrent
                      ? 'border-primary bg-primary-soft/40 shadow-xs'
                      : isPast
                      ? 'border-success/30 bg-success-soft/30'
                      : 'border-border bg-surface/50 opacity-60'
                  }`}
                >
                  <div>
                    <div className="font-semibold text-text">{s.label}</div>
                    <div className="text-[13px] text-text-muted">{s.desc}</div>
                  </div>

                  {isPast ? (
                    <CheckCircle2 className="w-4 h-4 text-success shrink-0" />
                  ) : isCurrent ? (
                    <Clock className="w-4 h-4 text-primary animate-spin shrink-0" />
                  ) : (
                    <span className="w-2 h-2 rounded-full bg-border shrink-0" />
                  )}
                </div>
              )
            })}
          </div>

          {ingestResult && (
            <div className="mt-4 p-4 rounded bg-success-soft border border-success/40 space-y-2 text-xs">
              <div className="flex items-center space-x-1.5 font-semibold text-success">
                <CheckCircle2 className="w-4 h-4" />
                <span>Ingestion Completed Successfully</span>
              </div>
              <div className="text-[13px] text-text space-y-1">
                <div>Document Version: <span className="font-mono">{ingestResult.version_id}</span></div>
                <div>Candidates Generated: <span className="font-mono font-bold">{ingestResult.candidates_extracted || 0}</span></div>
                <div>Deterministic Accepted: <span className="font-mono font-bold">{ingestResult.facts_accepted || 0}</span></div>
                <div>Flagged for Human Review: <span className="font-mono font-bold">{ingestResult.needs_review_count || 0}</span></div>
              </div>
              <a
                href="#review"
                className="inline-flex items-center space-x-1 text-primary hover:underline font-semibold text-xs pt-1"
              >
                <span>Open Human Review Queue</span>
                <ArrowRight className="w-3 h-3" />
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

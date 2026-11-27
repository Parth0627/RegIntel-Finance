import React, { useState } from 'react';
import { Save, X } from 'lucide-react';
import { ApiError, authJson } from '../../api/http';

export interface EditableTerm {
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
}

const CATEGORIES: [string, string][] = [
  ['profitability', 'Profitability'],
  ['balance-sheet', 'Balance sheet'],
  ['ownership', 'Ownership'],
  ['IPO', 'IPO'],
  ['risk', 'Risk'],
  ['regulatory', 'Regulatory'],
  ['technical', 'Technical analysis'],
];
const LEVELS: [string, string][] = [
  ['beginner', 'Beginner'],
  ['intermediate', 'Intermediate'],
  ['advanced', 'Advanced'],
];

// Text the automatic draft puts in; highlighted so it gets replaced before approval
const PLACEHOLDER = /draft definition for|draft explanation for|needs editorial curation|pending review/i;

const Field: React.FC<{
  label: string;
  hint?: string;
  value: string;
  onChange: (v: string) => void;
  rows?: number;
  required?: boolean;
  testId?: string;
}> = ({ label, hint, value, onChange, rows = 3, required, testId }) => {
  const stale = PLACEHOLDER.test(value);
  const missing = required && !value.trim();
  return (
    <label className="block space-y-1">
      <span className="text-sm font-medium text-text">
        {label}
        {required && <span className="text-danger"> *</span>}
      </span>
      {hint && <span className="block text-[13px] text-text-muted">{hint}</span>}
      <textarea
        rows={rows}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        data-testid={testId}
        className={`w-full p-2.5 rounded-control border bg-bg text-sm text-text leading-relaxed ${
          stale || missing ? 'border-warning' : 'border-border'
        }`}
      />
      {stale && <span className="block text-[13px] text-warning">Still the draft placeholder: replace it before approving.</span>}
      {missing && !stale && <span className="block text-[13px] text-warning">Needed before approving.</span>}
    </label>
  );
};

const lines = (v: string) => v.split('\n').map((s) => s.trim()).filter(Boolean);

export const GlossaryTermEditor: React.FC<{
  term: EditableTerm;
  onSaved: (term: EditableTerm) => void;
  onCancel: () => void;
}> = ({ term, onSaved, onCancel }) => {
  const [form, setForm] = useState({
    canonical_term: term.canonical_term,
    category: term.category,
    difficulty: term.difficulty,
    definition_text: term.definition_text || '',
    plain_meaning: term.plain_meaning || '',
    why_it_matters: term.why_it_matters || '',
    how_to_read: term.how_to_read || '',
    simple_analogy: term.simple_analogy || '',
    limitations: term.limitations || '',
    aliases: (term.aliases || []).join('\n'),
    common_misconceptions: (term.common_misconceptions || []).join('\n'),
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const res = await authJson<{ data: EditableTerm }>(`/v1/admin/glossary/terms/${encodeURIComponent(term.term_id)}`, {
        method: 'PATCH',
        body: JSON.stringify({
          ...form,
          aliases: lines(form.aliases),
          common_misconceptions: lines(form.common_misconceptions),
        }),
      });
      onSaved(res.data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Could not reach the server. Try again.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={save} className="space-y-4" data-testid="glossary-editor">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <label className="block space-y-1 md:col-span-3">
          <span className="text-sm font-medium text-text">
            Name<span className="text-danger"> *</span>
          </span>
          <input
            value={form.canonical_term}
            onChange={(e) => set('canonical_term')(e.target.value)}
            maxLength={128}
            data-testid="edit-name"
            className="w-full h-10 px-3 rounded-control border border-border bg-bg text-sm text-text"
          />
        </label>
        <label className="block space-y-1">
          <span className="text-sm font-medium text-text">Category</span>
          <select
            value={form.category}
            onChange={(e) => set('category')(e.target.value)}
            data-testid="edit-category"
            className="w-full h-10 px-3 rounded-control border border-border bg-bg text-sm text-text"
          >
            {CATEGORIES.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <label className="block space-y-1">
          <span className="text-sm font-medium text-text">Level</span>
          <select
            value={form.difficulty}
            onChange={(e) => set('difficulty')(e.target.value)}
            className="w-full h-10 px-3 rounded-control border border-border bg-bg text-sm text-text"
          >
            {LEVELS.map(([v, l]) => (
              <option key={v} value={v}>
                {l}
              </option>
            ))}
          </select>
        </label>
        <p className="text-[13px] text-text-muted self-end pb-2">ID stays {term.term_id}</p>
      </div>

      <Field label="Definition" required value={form.definition_text} onChange={set('definition_text')} testId="edit-definition" />
      <Field label="Plain meaning" hint="2 to 3 simple sentences." required value={form.plain_meaning} onChange={set('plain_meaning')} testId="edit-plain" />
      <Field label="Why it matters" required value={form.why_it_matters} onChange={set('why_it_matters')} testId="edit-why" />
      <Field label="How to read it" hint="Neutral: describe, never recommend." required value={form.how_to_read} onChange={set('how_to_read')} testId="edit-how" />
      <Field label="Limitations" hint="What it cannot tell you." required value={form.limitations} onChange={set('limitations')} testId="edit-limits" />
      <Field label="Simple analogy" value={form.simple_analogy} onChange={set('simple_analogy')} rows={2} />
      <Field label="Other names" hint="One per line. Learners can search with these." value={form.aliases} onChange={set('aliases')} rows={2} testId="edit-aliases" />
      <Field label="Common misconceptions" hint="One per line." value={form.common_misconceptions} onChange={set('common_misconceptions')} rows={2} />

      {error && (
        <div className="p-3 rounded border border-danger/30 bg-danger-soft text-danger text-sm" role="alert">
          {error}
        </div>
      )}
      <div className="flex justify-end gap-2 sticky bottom-0 bg-surface py-2">
        <button
          type="button"
          onClick={onCancel}
          className="h-10 px-4 rounded-control border border-border text-sm text-text hover:bg-surface-raised flex items-center gap-1.5"
        >
          <X className="w-4 h-4" />
          Cancel
        </button>
        <button
          type="submit"
          disabled={saving || !form.canonical_term.trim() || !form.definition_text.trim()}
          className="h-10 px-4 rounded-control bg-primary text-primary-contrast text-sm font-medium hover:bg-primary-hover disabled:opacity-50 flex items-center gap-1.5"
          data-testid="edit-save"
        >
          <Save className="w-4 h-4" />
          {saving ? 'Saving…' : 'Save changes'}
        </button>
      </div>
    </form>
  );
};

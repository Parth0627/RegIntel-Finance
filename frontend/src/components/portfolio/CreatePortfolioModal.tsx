import React, { useState, useEffect, useRef } from 'react';
import { X, Plus, Shield } from 'lucide-react';
import { portfolioApi, Portfolio } from '../../api/portfolioApi';

interface CreatePortfolioModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (portfolio: Portfolio) => void;
  sessionId?: string;
}

export const CreatePortfolioModal: React.FC<CreatePortfolioModalProps> = ({
  isOpen,
  onClose,
  onCreated,
  sessionId,
}) => {
  const [name, setName] = useState('Virtual Trading Portfolio');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const modalRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (isOpen) {
      setError(null);
      setName('Virtual Trading Portfolio');
      setTimeout(() => inputRef.current?.focus(), 50);
    }
  }, [isOpen]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (isSubmitting) return;

    setIsSubmitting(true);
    setError(null);
    try {
      const created = await portfolioApi.createPortfolio({
        owner_session_id: sessionId,
        starting_cash: 1000000.0,
        base_currency: 'INR',
      });
      onCreated(created);
      onClose();
    } catch (err: any) {
      setError(err?.message || 'Failed to create portfolio');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-portfolio-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-[2px]"
      onClick={(e) => {
        if (modalRef.current && !modalRef.current.contains(e.target as Node)) {
          onClose();
        }
      }}
    >
      <div
        ref={modalRef}
        className="bg-surface-raised border border-border rounded-lg shadow-xl max-w-md w-full overflow-hidden flex flex-col"
      >
        <div className="px-5 py-3.5 border-b border-border flex items-center justify-between bg-surface">
          <div className="flex items-center space-x-2">
            <Plus className="w-4 h-4 text-primary" />
            <h3 id="create-portfolio-title" className="text-sm font-semibold text-text">
              Create Virtual Portfolio
            </h3>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded text-text-muted hover:text-text hover:bg-surface-raised transition-colors"
            aria-label="Close modal"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4 text-xs">
          {error && (
            <div className="p-3 rounded bg-danger-soft border border-danger/20 text-danger text-xs">
              {error}
            </div>
          )}

          <div>
            <label htmlFor="portfolio-name-input" className="block text-text font-medium mb-1.5">
              Portfolio Name
            </label>
            <input
              id="portfolio-name-input"
              ref={inputRef}
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full px-3 py-2 rounded bg-surface border border-border text-text focus:outline-none focus:ring-1 focus:ring-primary text-xs"
              placeholder="e.g. My Practice Portfolio"
              required
            />
          </div>

          <div className="p-3.5 rounded bg-surface border border-border space-y-2">
            <div className="flex justify-between items-center">
              <span className="text-text-muted">Starting Virtual Capital</span>
              <span className="font-mono font-semibold text-text">₹10,00,000.00</span>
            </div>
            <div className="flex justify-between items-center text-[11px] text-text-subtle">
              <span>Base Currency</span>
              <span className="font-mono">INR (Indian Rupee)</span>
            </div>
            <div className="flex items-center space-x-1.5 pt-1 text-[11px] text-text-muted">
              <Shield className="w-3.5 h-3.5 text-primary shrink-0" />
              <span>Simulated balance. Zero real capital or bank connection required.</span>
            </div>
          </div>

          <div className="pt-2 flex items-center justify-end space-x-2">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="px-3.5 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-text font-medium transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="px-4 py-1.5 rounded bg-primary text-primary-contrast font-medium hover:bg-primary-hover transition-colors disabled:opacity-50"
            >
              {isSubmitting ? 'Creating...' : 'Create Portfolio'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

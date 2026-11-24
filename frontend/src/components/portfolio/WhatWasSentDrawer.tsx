import React, { useEffect, useRef, useState } from 'react';
import { X, Copy, Check, ShieldCheck, FileText, Lock } from 'lucide-react';
import { SessionFactPack } from '../../api/portfolioApi';

interface WhatWasSentDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  factPack: SessionFactPack | null;
}

export const WhatWasSentDrawer: React.FC<WhatWasSentDrawerProps> = ({
  isOpen,
  onClose,
  factPack,
}) => {
  const [copied, setCopied] = useState(false);
  const drawerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const jsonString = factPack ? JSON.stringify(factPack, null, 2) : '{}';

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(jsonString);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy fact pack', err);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="what-was-sent-title"
      className="fixed inset-0 z-50 overflow-hidden bg-black/40 backdrop-blur-[2px] flex justify-end"
      onClick={(e) => {
        if (drawerRef.current && !drawerRef.current.contains(e.target as Node)) {
          onClose();
        }
      }}
    >
      <div
        ref={drawerRef}
        className="w-full max-w-2xl bg-surface border-l border-border h-full shadow-2xl flex flex-col transform transition-transform duration-200 ease-out"
      >
        {/* Drawer Header */}
        <div className="px-6 py-4 border-b border-border bg-surface-raised flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <div className="w-7 h-7 rounded bg-primary-soft border border-primary/20 flex items-center justify-center text-primary">
              <FileText className="w-4 h-4" />
            </div>
            <div>
              <h2 id="what-was-sent-title" className="text-sm font-semibold text-text">
                What Was Sent to the AI
              </h2>
              <p className="text-[11px] text-text-muted">
                100% transparent session fact pack with zero personal data
              </p>
            </div>
          </div>
          <div className="flex items-center space-x-2">
            <button
              onClick={handleCopy}
              className="px-2.5 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-text font-medium text-xs flex items-center space-x-1.5 transition-colors"
              title="Copy raw JSON payload"
            >
              {copied ? (
                <>
                  <Check className="w-3.5 h-3.5 text-success" />
                  <span className="text-success">Copied</span>
                </>
              ) : (
                <>
                  <Copy className="w-3.5 h-3.5" />
                  <span>Copy JSON</span>
                </>
              )}
            </button>
            <button
              onClick={onClose}
              className="p-1.5 rounded text-text-muted hover:text-text hover:bg-surface-raised transition-colors"
              aria-label="Close what was sent drawer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Privacy Invariants Callout */}
        <div className="px-6 py-3 bg-surface border-b border-border flex items-start space-x-3 text-xs">
          <Lock className="w-4 h-4 text-primary shrink-0 mt-0.5" />
          <div className="space-y-1 text-text-muted">
            <p>
              <strong className="text-text font-medium">Privacy Guaranteed:</strong> The AI model receives only the numerical metrics, dates, and anonymous ID shown below.
            </p>
            <div className="flex flex-wrap gap-2 pt-1 text-[11px]">
              <span className="inline-flex items-center space-x-1 text-success">
                <ShieldCheck className="w-3 h-3" />
                <span>Hashed User ID (SHA-256)</span>
              </span>
              <span className="inline-flex items-center space-x-1 text-success">
                <ShieldCheck className="w-3 h-3" />
                <span>Zero Email / Name / IP</span>
              </span>
              <span className="inline-flex items-center space-x-1 text-success">
                <ShieldCheck className="w-3 h-3" />
                <span>No Free-Form Prompt Text</span>
              </span>
            </div>
          </div>
        </div>

        {/* JSON Viewer */}
        <div className="flex-1 overflow-auto p-6 bg-surface font-mono text-[11px] leading-relaxed select-text">
          <pre className="p-4 rounded-lg bg-surface-raised border border-border text-text overflow-x-auto whitespace-pre">
            <code>{jsonString}</code>
          </pre>
        </div>

        {/* Drawer Footer */}
        <div className="px-6 py-3 border-t border-border bg-surface-raised flex items-center justify-between text-xs text-text-muted">
          <span>Schema Version: {factPack?.schema_version || '1.0.0'}</span>
          <button
            onClick={onClose}
            className="px-3 py-1.5 rounded bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};

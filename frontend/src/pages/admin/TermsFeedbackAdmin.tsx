import React, { useState, useEffect } from 'react';
import {
  ThumbsDown,
  ThumbsUp,
  RefreshCw,
  Search,
} from 'lucide-react';
import { learningApi, ChatFeedbackItem } from '../../api/learningApi';

export const TermsFeedbackAdminPage: React.FC = () => {
  const [items, setItems] = useState<ChatFeedbackItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [filterRating, setFilterRating] = useState<'ALL' | 'UNHELPFUL' | 'HELPFUL'>('UNHELPFUL');
  const [searchQuery, setSearchQuery] = useState('');
  const [error, setError] = useState<string | null>(null);

  const fetchFeedback = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const res = await learningApi.listFeedback(100);
      if (res.data) {
        setItems(res.data);
      }
    } catch (err: any) {
      setError(err?.message || 'Failed to load feedback records');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchFeedback();
  }, []);

  const filteredItems = items.filter((item) => {
    if (filterRating === 'UNHELPFUL' && item.helpful) return false;
    if (filterRating === 'HELPFUL' && !item.helpful) return false;
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      const inText = item.plain_text.toLowerCase().includes(q);
      const inComment = (item.comment || '').toLowerCase().includes(q);
      const inMode = item.mode.toLowerCase().includes(q);
      return inText || inComment || inMode;
    }
    return true;
  });

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-border">
        <div>
          <h1 className="text-xl font-bold text-text tracking-tight flex items-center space-x-2">
            <ThumbsDown className="w-5 h-5 text-warning" />
            <span>Chatbot Quality & Feedback Queue</span>
          </h1>
          <p className="text-xs text-text-muted mt-1">
            Review user ratings, comments, and unhelpful responses to detect hallucinations, weak analogies, or missing real-stock facts.
          </p>
        </div>

        <button
          onClick={fetchFeedback}
          disabled={isLoading}
          className="px-3 py-1.5 rounded bg-surface border border-border hover:bg-surface-raised text-text text-xs font-medium transition-colors flex items-center space-x-1.5 self-start sm:self-auto"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${isLoading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-lg bg-surface border border-border">
          <span className="text-[13px] font-mono uppercase text-text-muted">Total Rated Messages</span>
          <div className="text-2xl font-bold font-mono text-text mt-1">{items.length}</div>
        </div>
        <div className="p-4 rounded-lg bg-surface border border-border">
          <span className="text-[13px] font-mono uppercase text-danger">Unhelpful Reports</span>
          <div className="text-2xl font-bold font-mono text-danger mt-1">
            {items.filter((i) => !i.helpful).length}
          </div>
        </div>
        <div className="p-4 rounded-lg bg-surface border border-border">
          <span className="text-[13px] font-mono uppercase text-success">Helpful Ratings</span>
          <div className="text-2xl font-bold font-mono text-success mt-1">
            {items.filter((i) => i.helpful).length}
          </div>
        </div>
      </div>

      {/* Controls & Filter */}
      <div className="flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="flex items-center space-x-1 bg-surface p-1 rounded-lg border border-border w-full sm:w-auto">
          <button
            onClick={() => setFilterRating('UNHELPFUL')}
            className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
              filterRating === 'UNHELPFUL'
                ? 'bg-primary text-primary-contrast'
                : 'text-text-muted hover:text-text'
            }`}
          >
            Unhelpful Only
          </button>
          <button
            onClick={() => setFilterRating('HELPFUL')}
            className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
              filterRating === 'HELPFUL'
                ? 'bg-primary text-primary-contrast'
                : 'text-text-muted hover:text-text'
            }`}
          >
            Helpful
          </button>
          <button
            onClick={() => setFilterRating('ALL')}
            className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
              filterRating === 'ALL'
                ? 'bg-primary text-primary-contrast'
                : 'text-text-muted hover:text-text'
            }`}
          >
            All Ratings
          </button>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" />
          <input
            type="text"
            placeholder="Search response or comment..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-border bg-surface text-xs text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>
      </div>

      {/* Error Banner */}
      {error && (
        <div className="p-3 rounded-lg bg-danger-soft border border-danger/20 text-danger text-xs">
          {error}
        </div>
      )}

      {/* Feedback Table */}
      <div className="border border-border rounded-lg bg-surface overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-surface-raised/40 text-text-muted font-mono uppercase text-[13px]">
                <th className="py-2.5 px-4 font-semibold">Rating</th>
                <th className="py-2.5 px-4 font-semibold">Mode & Engine</th>
                <th className="py-2.5 px-4 font-semibold">Assistant Response Excerpt</th>
                <th className="py-2.5 px-4 font-semibold">User Comment</th>
                <th className="py-2.5 px-4 font-semibold">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {isLoading ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-text-muted">
                    <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-primary" />
                    <span>Loading feedback records...</span>
                  </td>
                </tr>
              ) : filteredItems.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-12 text-center text-text-muted">
                    No feedback records found matching selected filter.
                  </td>
                </tr>
              ) : (
                filteredItems.map((item) => (
                  <tr key={item.message_id} className="hover:bg-surface-raised transition-colors">
                    <td className="py-3 px-4">
                      {item.helpful ? (
                        <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[13px] font-mono bg-success-soft text-success">
                          <ThumbsUp className="w-3 h-3" />
                          <span>Helpful</span>
                        </span>
                      ) : (
                        <span className="inline-flex items-center space-x-1 px-2 py-0.5 rounded text-[13px] font-mono bg-danger-soft text-danger">
                          <ThumbsDown className="w-3 h-3" />
                          <span>Unhelpful</span>
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <div className="space-y-0.5">
                        <span className="inline-block px-1.5 py-0.2 rounded text-[13px] font-mono bg-primary-soft text-primary font-semibold">
                          {item.mode}
                        </span>
                        <div className="text-[13px] text-text-subtle font-mono">
                          {item.source_path || 'template'} ({item.model_id || 'deterministic'})
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 max-w-md">
                      <p className="line-clamp-2 text-text font-normal leading-relaxed">
                        {item.plain_text || '(No text content)'}
                      </p>
                    </td>
                    <td className="py-3 px-4 max-w-xs">
                      {item.comment ? (
                        <span className="italic text-text-muted">&ldquo;{item.comment}&rdquo;</span>
                      ) : (
                        <span className="text-text-subtle font-mono text-[13px]">No comment provided</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-text-subtle font-mono text-[13px] whitespace-nowrap">
                      {new Date(item.timestamp).toLocaleString([], {
                        month: 'short',
                        day: 'numeric',
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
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

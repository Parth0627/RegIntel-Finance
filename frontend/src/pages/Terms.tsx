import React, { useState, useEffect, useRef } from 'react';
import {
  Send,
  Plus,
  History,
  Trash2,
  ShieldCheck,
  ShieldAlert,
  Info,
  RefreshCw,
  Sparkles,
  BookOpen,
  ArrowRight,
  Copy,
  Check,
  ThumbsUp,
  ThumbsDown,
  Layers,
  Search,
  Edit2,
  X,
} from 'lucide-react';
import {
  learningApi,
  ChatBlock,
  ChatResponse,
  ChatSessionResponse,
  ExampleCard,
  ExampleOption,
  GlossaryTermDetail,
} from '../api/learningApi';
import { ExampleCardView } from '../components/terms/ExampleCardView';
import { useAuth } from '../auth/AuthContext';
import { SignInPrompt } from '../components/auth/SignInPrompt';

interface Message {
  id: string;
  role: 'user' | 'assistant';
  text?: string;
  blocks?: ChatBlock[];
  mode?: 'GROUNDED' | 'GENERAL' | 'CLARIFICATION' | 'REDIRECT';
  follow_ups?: string[];
  example_card?: ExampleCard | null;
  example_options?: ExampleOption[];
  source_path?: string;
  is_cached?: boolean;
  pii_masked?: boolean;
  warnings?: string[];
  created_at: string;
  feedback?: { helpful: boolean; comment?: string };
}

const STARTER_CHIPS = [
  'What does P/E mean?',
  'Why does promoter holding matter?',
  'Explain debt-to-equity with a real company',
  'What is the difference between PAT and EBITDA?',
  'What is Current Ratio?',
  'Explain PAT margin for Waaree Energies',
];

interface TermsPageProps {
  onNavigate?: (path: string) => void;
}

export const TermsPage: React.FC<TermsPageProps> = ({ onNavigate: _onNavigate }) => {
  const { user } = useAuth();
  const userId = user?.email || 'anonymous_learner';

  // Navigation tab state: 'chat' vs 'browse'
  const [activeTab, setActiveTab] = useState<'chat' | 'browse'>('chat');

  // Chat conversation state
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [learnerLevel, setLearnerLevel] = useState<'beginner' | 'intermediate'>('intermediate');
  const [detectedLang, setDetectedLang] = useState<string>('en');

  // History Sidebar state
  const [isHistoryOpen, setIsHistoryOpen] = useState(false);
  const [pastSessions, setPastSessions] = useState<ChatSessionResponse[]>([]);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');

  // "What did the assistant use?" Drawer state
  const [selectedDrawerMessage, setSelectedDrawerMessage] = useState<Message | null>(null);

  // Copied toast state
  const [copiedMessageId, setCopiedMessageId] = useState<string | null>(null);

  // Browse Terms state
  const [approvedTerms, setApprovedTerms] = useState<GlossaryTermDetail[]>([]);
  const [searchTermQuery, setSearchTermQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState<string>('ALL');
  const [selectedBrowseTerm, setSelectedBrowseTerm] = useState<GlossaryTermDetail | null>(null);
  const [browseExampleCard, setBrowseExampleCard] = useState<ExampleCard | null>(null);
  const [browseExampleOptions, setBrowseExampleOptions] = useState<ExampleOption[]>([]);
  const [isLoadingBrowse, setIsLoadingBrowse] = useState(false);

  // Auto-scroll anchor
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    if (activeTab === 'chat') {
      scrollToBottom();
    }
  }, [messages, isLoading, activeTab]);

  // Load past sessions
  const fetchPastSessions = async () => {
    if (!user) return;
    try {
      const res = await learningApi.listSessions(userId);
      if (res.data) {
        setPastSessions(res.data);
      }
    } catch {
      // Graceful fallback
    }
  };

  useEffect(() => {
    fetchPastSessions();
  }, [userId]);

  // Read URL parameters on mount and pre-seed chat
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const term = params.get('term');
    const companyId = params.get('company_id') || params.get('companyId') || params.get('ticker');
    const period = params.get('period');

    if (term) {
      setActiveTab('chat');
      if (!user) return; // the chat tab shows the sign-in prompt instead
      const initialQuery = companyId
        ? `Explain ${term.replace(/-/g, ' ')} for ${companyId}`
        : `What is ${term.replace(/-/g, ' ')}?`;

      handleSendMessage(initialQuery, {
        term_id: term,
        company_id: companyId || undefined,
        period: period || undefined,
      });
    }
  }, []);

  // Fetch approved terms when entering Browse tab
  useEffect(() => {
    if (activeTab === 'browse' && approvedTerms.length === 0) {
      fetchApprovedTerms();
    }
  }, [activeTab]);

  const fetchApprovedTerms = async () => {
    setIsLoadingBrowse(true);
    try {
      const res = await learningApi.listApprovedTerms();
      if (res.data) {
        setApprovedTerms(res.data);
      }
    } catch (err) {
      console.error('Failed to load approved terms', err);
    } finally {
      setIsLoadingBrowse(false);
    }
  };

  const handleSendMessage = async (textToSend?: string, contextOverride?: any) => {
    const query = (textToSend || inputText).trim();
    if (!query || isLoading) return;

    // Append user message immediately
    const userMsg: Message = {
      id: `usr-${Date.now()}`,
      role: 'user',
      text: query,
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    if (!textToSend) setInputText('');
    setIsLoading(true);

    try {
      const res = await learningApi.chat({
        message: query,
        session_id: sessionId || undefined,
        user_id: userId,
        level: learnerLevel,
        context: contextOverride,
      });

      if (res.data) {
        const data: ChatResponse = res.data;
        if (!sessionId) {
          setSessionId(data.session_id);
          fetchPastSessions();
        }

        if (data.language) {
          setDetectedLang(data.language);
        }

        const assistantMsg: Message = {
          id: data.message_id || `ast-${Date.now()}`,
          role: 'assistant',
          blocks: data.blocks,
          text: data.plain_text,
          mode: data.mode,
          follow_ups: data.follow_ups,
          example_card: data.example_card,
          example_options: data.example_options,
          pii_masked: data.pii_masked,
          warnings: data.warnings,
          created_at: new Date().toISOString(),
        };

        setMessages((prev) => [...prev, assistantMsg]);
      }
    } catch {
      const errorMsg: Message = {
        id: `err-${Date.now()}`,
        role: 'assistant',
        text: 'An error occurred while communicating with the terms assistant. Please try again.',
        mode: 'GENERAL',
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, errorMsg]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleNewChat = () => {
    setMessages([]);
    setSessionId(null);
    setInputText('');
  };

  const handleSelectSession = async (sId: string) => {
    setIsLoading(true);
    try {
      const res = await learningApi.getSession(sId, userId);
      if (res.data) {
        setSessionId(sId);
        const mappedMsgs: Message[] = res.data.messages.map((m) => {
          const c = (m.content_json as Record<string, any>) || {};
          return {
            id: m.id,
            role: m.role as 'user' | 'assistant',
            text: (c.plain_text as string) || c.text || '',
            blocks: c.blocks || [],
            mode: m.mode as any,
            follow_ups: c.follow_ups || [],
            example_card: c.example_card || null,
            example_options: c.example_options || [],
            created_at: m.created_at,
            feedback: c.feedback,
          };
        });
        setMessages(mappedMsgs);
        setIsHistoryOpen(false);
      }
    } catch (err) {
      console.error('Failed to load session details', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteSession = async (e: React.MouseEvent, sId: string) => {
    e.stopPropagation();
    try {
      await learningApi.deleteSession(sId, userId);
      setPastSessions((prev) => prev.filter((s) => s.id !== sId));
      if (sessionId === sId) {
        handleNewChat();
      }
    } catch (err) {
      console.error('Failed to delete session', err);
    }
  };

  const handleDeleteAllSessions = async () => {
    if (!window.confirm('Are you sure you want to delete all past chat conversations?')) return;
    try {
      await learningApi.deleteAllSessions(userId);
      setPastSessions([]);
      handleNewChat();
      setIsHistoryOpen(false);
    } catch (err) {
      console.error('Failed to delete all sessions', err);
    }
  };

  const handleRenameSession = async (sId: string) => {
    if (!editingTitle.trim()) {
      setEditingSessionId(null);
      return;
    }
    try {
      await learningApi.renameSession(sId, editingTitle.trim(), userId);
      setPastSessions((prev) =>
        prev.map((s) => (s.id === sId ? { ...s, title: editingTitle.trim() } : s))
      );
    } catch (err) {
      console.error('Failed to rename session', err);
    } finally {
      setEditingSessionId(null);
      setEditingTitle('');
    }
  };

  const handleCopyMessage = (msgId: string, text?: string) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedMessageId(msgId);
    setTimeout(() => setCopiedMessageId(null), 2000);
  };

  const handleFeedback = async (msgId: string, helpful: boolean) => {
    try {
      await learningApi.submitFeedback(msgId, helpful);
      setMessages((prev) =>
        prev.map((m) => (m.id === msgId ? { ...m, feedback: { helpful } } : m))
      );
    } catch (err) {
      console.error('Failed to record feedback', err);
    }
  };

  const handleSwitchOption = async (optionId: string) => {
    const lastMsg = [...messages].reverse().find((m) => m.role === 'assistant' && m.example_options?.length);
    if (!lastMsg) return;

    const opt = lastMsg.example_options?.find((o) => o.option_id === optionId);
    if (!opt) return;

    handleSendMessage(`Show this example using ${opt.display_name}`, {
      option_id: optionId,
      company_id: opt.instrument_id || undefined,
    });
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  // Browse Terms category filtering
  const categories = Array.from(new Set(approvedTerms.map((t) => t.category).filter(Boolean)));
  const filteredTerms = approvedTerms.filter((term) => {
    if (selectedCategory !== 'ALL' && term.category !== selectedCategory) return false;
    if (searchTermQuery.trim()) {
      const q = searchTermQuery.toLowerCase();
      const inName = term.canonical_term.toLowerCase().includes(q);
      const inDef = term.definition_text.toLowerCase().includes(q);
      const inAliases = (term.aliases || []).some((a) => a.toLowerCase().includes(q));
      return inName || inDef || inAliases;
    }
    return true;
  });

  const handleSelectBrowseTerm = async (term: GlossaryTermDetail) => {
    setSelectedBrowseTerm(term);
    setBrowseExampleCard(null);
    setBrowseExampleOptions([]);

    try {
      const [optRes, exRes] = await Promise.all([
        learningApi.getExampleOptions(term.term_id).catch(() => null),
        learningApi.calculateExample(term.term_id).catch(() => null),
      ]);
      if (optRes?.data) setBrowseExampleOptions(optRes.data);
      if (exRes?.data) setBrowseExampleCard(exRes.data);
    } catch {
      // Fallback
    }
  };

  const handleAskAboutBrowseTerm = (term: GlossaryTermDetail) => {
    setActiveTab('chat');
    handleSendMessage(`Explain ${term.canonical_term} with real stock context`, {
      term_id: term.term_id,
    });
  };

  return (
    <div
      data-primary-card
      className="flex h-[max(560px,calc(100vh-88px))] mb-4 bg-bg text-text relative overflow-hidden font-sans border border-border rounded-card"
    >
      {/* Session History Sidebar (Drawer) */}
      <aside
        className={`fixed inset-y-0 left-0 z-50 w-72 bg-surface border-r border-border transform transition-transform duration-200 ease-in-out sm:static sm:translate-x-0 ${
          isHistoryOpen ? 'translate-x-0' : '-translate-x-full'
        } flex flex-col`}
      >
        <div className="p-4 border-b border-border flex items-center justify-between">
          <div className="flex items-center space-x-2 font-semibold text-xs tracking-tight">
            <History className="w-4 h-4 text-primary" />
            <span>Chat Sessions</span>
            <span className="text-[13px] px-1.5 py-0.2 rounded-full bg-primary-soft text-primary font-mono font-bold">
              {pastSessions.length}
            </span>
          </div>
          <button
            onClick={() => setIsHistoryOpen(false)}
            className="sm:hidden p-1 text-text-muted hover:text-text rounded"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-2 space-y-1">
          {pastSessions.length === 0 ? (
            <div className="p-4 text-center text-xs text-text-muted">
              No saved conversations yet.
            </div>
          ) : (
            pastSessions.map((s) => (
              <div
                key={s.id}
                onClick={() => handleSelectSession(s.id)}
                className={`group flex items-center justify-between p-2.5 rounded-lg text-xs cursor-pointer transition-colors ${
                  sessionId === s.id
                    ? 'bg-primary-soft text-primary font-medium'
                    : 'text-text hover:bg-surface-raised'
                }`}
              >
                <div className="flex-1 min-w-0 pr-2">
                  {editingSessionId === s.id ? (
                    <input
                      type="text"
                      value={editingTitle}
                      autoFocus
                      onClick={(e) => e.stopPropagation()}
                      onChange={(e) => setEditingTitle(e.target.value)}
                      onBlur={() => handleRenameSession(s.id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') handleRenameSession(s.id);
                        if (e.key === 'Escape') setEditingSessionId(null);
                      }}
                      className="w-full px-1 py-0.5 rounded bg-surface border border-primary text-xs text-text focus:outline-none"
                    />
                  ) : (
                    <>
                      <div className="truncate">{s.title}</div>
                      <div className="text-[13px] text-text-subtle font-mono mt-0.5">
                        {new Date(s.updated_at).toLocaleDateString([], {
                          month: 'short',
                          day: 'numeric',
                        })}
                      </div>
                    </>
                  )}
                </div>

                <div className="opacity-0 group-hover:opacity-100 flex items-center space-x-1 shrink-0 transition-opacity">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setEditingSessionId(s.id);
                      setEditingTitle(s.title);
                    }}
                    className="p-1 hover:text-primary rounded"
                    title="Rename session"
                  >
                    <Edit2 className="w-3 h-3" />
                  </button>
                  <button
                    onClick={(e) => handleDeleteSession(e, s.id)}
                    className="p-1 hover:text-danger rounded"
                    title="Delete session"
                  >
                    <Trash2 className="w-3 h-3" />
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        {pastSessions.length > 0 && (
          <div className="p-3 border-t border-border bg-surface">
            <button
              onClick={handleDeleteAllSessions}
              className="w-full py-1.5 px-3 rounded bg-surface-raised border border-border text-danger hover:bg-danger-soft hover:border-danger/30 text-xs font-medium transition-colors flex items-center justify-center space-x-1.5"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Delete All Chats</span>
            </button>
          </div>
        )}
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col h-full overflow-hidden bg-bg">
        {/* Top Header & Tab Controls */}
        <header className="border-b border-border bg-surface px-4 py-2.5 flex items-center justify-between shrink-0">
          <div className="flex items-center space-x-3">
            <button
              onClick={() => setIsHistoryOpen(!isHistoryOpen)}
              className="sm:hidden p-1.5 rounded bg-surface-raised border border-border text-text hover:text-primary"
              title="Toggle conversation history"
            >
              <History className="w-4 h-4" />
            </button>

            {/* Tab Switcher: Chat Assistant vs Browse Terms */}
            <div className="flex items-center space-x-1 bg-surface-raised p-0.5 rounded-lg border border-border">
              <button
                onClick={() => setActiveTab('chat')}
                className={`px-3 py-1 rounded text-xs font-semibold transition-colors flex items-center space-x-1.5 ${
                  activeTab === 'chat'
                    ? 'bg-primary text-primary-contrast shadow-sm'
                    : 'text-text-muted hover:text-text'
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>Chat Assistant</span>
              </button>
              <button
                onClick={() => setActiveTab('browse')}
                className={`px-3 py-1 rounded text-xs font-semibold transition-colors flex items-center space-x-1.5 ${
                  activeTab === 'browse'
                    ? 'bg-primary text-primary-contrast shadow-sm'
                    : 'text-text-muted hover:text-text'
                }`}
              >
                <BookOpen className="w-3.5 h-3.5" />
                <span>Browse Terms</span>
              </button>
            </div>
          </div>

          {activeTab === 'chat' && user && (
            <div className="flex items-center space-x-3">
              {/* Simple / Detailed Level Toggle */}
              <div className="flex items-center space-x-1 bg-surface-raised p-0.5 rounded border border-border">
                <button
                  onClick={() => setLearnerLevel('beginner')}
                  className={`px-2 py-0.5 rounded text-[13px] font-medium transition-colors ${
                    learnerLevel === 'beginner'
                      ? 'bg-primary text-primary-contrast'
                      : 'text-text-muted hover:text-text'
                  }`}
                >
                  Simple
                </button>
                <button
                  onClick={() => setLearnerLevel('intermediate')}
                  className={`px-2 py-0.5 rounded text-[13px] font-medium transition-colors ${
                    learnerLevel === 'intermediate'
                      ? 'bg-primary text-primary-contrast'
                      : 'text-text-muted hover:text-text'
                  }`}
                >
                  Detailed
                </button>
              </div>

              {/* Language Tag */}
              <span className="text-[13px] uppercase font-mono px-1.5 py-0.5 rounded bg-surface border border-border text-text-muted">
                {detectedLang}
              </span>

              {/* New Chat Button */}
              <button
                onClick={handleNewChat}
                className="flex items-center space-x-1 px-2.5 py-1 rounded bg-primary text-primary-contrast hover:bg-primary-hover text-xs font-medium transition-colors shadow-sm"
              >
                <Plus className="w-3.5 h-3.5" />
                <span className="hidden sm:inline">New Chat</span>
              </button>
            </div>
          )}
        </header>

        {/* VIEW 1: Chat Assistant Layout (needs an account; signed-out readers see a prompt) */}
        {activeTab === 'chat' && !user && (
          <div className="flex-1 flex items-center justify-center p-6">
            <div className="w-full max-w-lg">
              <SignInPrompt feature="The Financial Terms chat" />
            </div>
          </div>
        )}
        {activeTab === 'chat' && user && (
          <div className="flex-1 flex flex-col h-full overflow-hidden">
            {/* Message Thread Scroll Area */}
            <div
              className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5"
              aria-live="polite"
            >
              {/* Welcome & Friendly Starter Chips when empty */}
              {messages.length === 0 && (
                <div className="max-w-2xl mx-auto my-8 space-y-6 text-center">
                  <div className="w-12 h-12 rounded-xl bg-primary-soft text-primary mx-auto flex items-center justify-center">
                    <BookOpen className="w-6 h-6" />
                  </div>

                  <div>
                    <h2 className="text-lg font-semibold text-text tracking-tight">
                      Financial Terms Conversational Assistant
                    </h2>
                    <p className="text-xs text-text-muted mt-1.5 max-w-md mx-auto leading-relaxed">
                      Ask what any statutory term means, why it matters, how to interpret it, and explore real-company worked examples with audited filings.
                    </p>
                  </div>

                  {/* Regulatory Notice Banner */}
                  <div className="p-3 rounded-lg border border-border bg-surface text-left text-xs space-y-1 max-w-lg mx-auto">
                    <div className="flex items-center space-x-1.5 font-semibold text-text text-[13px]">
                      <Info className="w-3.5 h-3.5 text-primary" />
                      <span>Educational Mission & Boundaries</span>
                    </div>
                    <p className="text-[13px] text-text-muted leading-relaxed">
                      Explains financial terms with examples. Does not give investment advice or predictions.
                    </p>
                  </div>

                  {/* Starter Prompt Chips */}
                  <div className="space-y-2">
                    <div className="text-[13px] font-semibold text-text-muted uppercase tracking-wider">
                      Suggested Questions
                    </div>
                    <div className="flex flex-wrap items-center justify-center gap-2">
                      {STARTER_CHIPS.map((chip, idx) => (
                        <button
                          key={idx}
                          onClick={() => handleSendMessage(chip)}
                          className="px-3 py-1.5 rounded-full border border-border bg-surface hover:bg-surface-raised text-xs text-text hover:border-primary/40 transition-colors text-left flex items-center space-x-1.5"
                        >
                          <span>{chip}</span>
                          <ArrowRight className="w-3 h-3 text-text-muted opacity-60" />
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {/* Conversation Messages */}
              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={`flex flex-col ${
                    msg.role === 'user' ? 'items-end' : 'items-start'
                  }`}
                >
                  {/* Message Bubble Container */}
                  <div
                    className={`max-w-2xl rounded-lg p-4 text-xs ${
                      msg.role === 'user'
                        ? 'bg-primary text-primary-contrast'
                        : 'bg-surface border border-border text-text shadow-sm'
                    }`}
                  >
                    {/* Assistant Mode & Provenance Badge Header */}
                    {msg.role === 'assistant' && msg.mode && (
                      <div className="flex items-center justify-between border-b border-border/80 pb-2 mb-3">
                        <div className="flex items-center space-x-2">
                          <span
                            className={`inline-flex items-center space-x-1 px-1.5 py-0.5 rounded text-[13px] font-semibold font-mono ${
                              msg.mode === 'GROUNDED'
                                ? 'bg-success-soft text-success border border-success/30'
                                : msg.mode === 'REDIRECT'
                                ? 'bg-warning-soft text-warning border border-warning/30'
                                : 'bg-surface-raised text-text-muted border border-border'
                            }`}
                          >
                            {msg.mode === 'GROUNDED' ? (
                              <ShieldCheck className="w-3 h-3" />
                            ) : msg.mode === 'REDIRECT' ? (
                              <ShieldAlert className="w-3 h-3" />
                            ) : (
                              <Info className="w-3 h-3" />
                            )}
                            <span>{msg.mode} EXPLANATION</span>
                          </span>

                          {msg.is_cached && (
                            <span className="px-1.5 py-0.5 rounded bg-surface border border-border text-[13px] font-mono text-text-subtle">
                              Answered from saved data
                            </span>
                          )}
                        </div>

                        <span className="text-[13px] text-text-subtle font-mono">
                          {new Date(msg.created_at).toLocaleTimeString([], {
                            hour: '2-digit',
                            minute: '2-digit',
                          })}
                        </span>
                      </div>
                    )}

                    {/* PII Masking Notice Banner */}
                    {msg.pii_masked && (
                      <div className="mb-3 p-2 rounded bg-warning-soft text-warning border border-warning/30 text-[13px] flex items-center space-x-1.5">
                        <ShieldAlert className="w-3.5 h-3.5 shrink-0" />
                        <span>Personal identifiers were masked before processing.</span>
                      </div>
                    )}

                    {/* User Content */}
                    {msg.role === 'user' && (
                      <div className="whitespace-pre-wrap leading-relaxed text-xs">{msg.text}</div>
                    )}

                    {/* Assistant Block Content */}
                    {msg.role === 'assistant' && (
                      <div className="space-y-3 leading-relaxed">
                        {msg.blocks && msg.blocks.length > 0 ? (
                          msg.blocks.map((block, idx) => {
                            if (block.type === 'example') {
                              return null; // Handled by ExampleCardView
                            }
                            return (
                              <div key={idx} className="space-y-1">
                                <p className="whitespace-pre-wrap text-text leading-relaxed">
                                  {block.text}
                                </p>
                              </div>
                            );
                          })
                        ) : (
                          <div className="whitespace-pre-wrap text-text leading-relaxed">{msg.text}</div>
                        )}

                        {/* Worked Example Card */}
                        {msg.example_card && (
                          <ExampleCardView
                            card={msg.example_card}
                            options={msg.example_options}
                            onSelectOption={handleSwitchOption}
                          />
                        )}

                        {/* Company Mentions Statutory Disclaimer */}
                        {msg.example_card && !msg.example_card.is_synthetic && (
                          <div className="pt-2 border-t border-border/80 text-[13px] text-text-subtle leading-tight">
                            RegIntel Finance is strictly an educational research platform. None of the facts, ratios, or examples above constitute investment advice or a recommendation under SEBI regulations.
                          </div>
                        )}

                        {/* Actions Toolbar: Copy, "What was used?", Feedback */}
                        <div className="pt-2 border-t border-border/80 flex items-center justify-between text-[13px] text-text-muted">
                          <div className="flex items-center space-x-3">
                            <button
                              onClick={() => handleCopyMessage(msg.id, msg.text)}
                              className="hover:text-primary transition-colors flex items-center space-x-1 font-mono text-[13px]"
                              title="Copy answer text"
                            >
                              {copiedMessageId === msg.id ? (
                                <>
                                  <Check className="w-3 h-3 text-success" />
                                  <span className="text-success">Copied</span>
                                </>
                              ) : (
                                <>
                                  <Copy className="w-3 h-3" />
                                  <span>Copy</span>
                                </>
                              )}
                            </button>

                            <button
                              onClick={() => setSelectedDrawerMessage(msg)}
                              className="hover:text-primary transition-colors flex items-center space-x-1 font-mono text-[13px]"
                              title="View grounding facts, glossary definition, and sources"
                            >
                              <Layers className="w-3 h-3" />
                              <span>What did assistant use?</span>
                            </button>
                          </div>

                          {/* Helpful / Not Helpful Thumbs */}
                          <div className="flex items-center space-x-1.5">
                            <button
                              onClick={() => handleFeedback(msg.id, true)}
                              className={`p-1 rounded hover:bg-surface-raised transition-colors ${
                                msg.feedback?.helpful === true ? 'text-success' : 'text-text-muted'
                              }`}
                              title="Mark as helpful"
                            >
                              <ThumbsUp className="w-3 h-3" />
                            </button>
                            <button
                              onClick={() => handleFeedback(msg.id, false)}
                              className={`p-1 rounded hover:bg-surface-raised transition-colors ${
                                msg.feedback?.helpful === false ? 'text-danger' : 'text-text-muted'
                              }`}
                              title="Mark as unhelpful"
                            >
                              <ThumbsDown className="w-3 h-3" />
                            </button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Follow-up Suggestion Chips */}
                  {msg.role === 'assistant' && msg.follow_ups && msg.follow_ups.length > 0 && (
                    <div className="mt-2.5 flex flex-wrap gap-1.5 max-w-2xl pl-1">
                      {msg.follow_ups.map((chip, idx) => (
                        <button
                          key={idx}
                          onClick={() => handleSendMessage(chip)}
                          className="px-2.5 py-1 rounded-full border border-border bg-surface hover:bg-surface-raised text-[13px] text-text-muted hover:text-text transition-colors flex items-center space-x-1"
                        >
                          <Sparkles className="w-3 h-3 text-primary opacity-80" />
                          <span>{chip}</span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}

              {/* Assistant Skeleton Loading Indicator */}
              {isLoading && (
                <div className="flex items-start">
                  <div className="p-3.5 rounded-lg bg-surface border border-border text-xs text-text-muted flex items-center space-x-2">
                    <RefreshCw className="w-3.5 h-3.5 animate-spin text-primary" />
                    <span>Consulting statutory glossary and filing database...</span>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Bottom Input Area */}
            <div className="border-t border-border bg-surface p-3 sm:p-4 shrink-0">
              <div className="max-w-2xl mx-auto relative flex items-center space-x-2">
                <textarea
                  rows={1}
                  value={inputText}
                  onChange={(e) => setInputText(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Ask a financial term or compare (e.g. 'What is PAT margin?')..."
                  className="flex-1 max-h-32 p-2.5 rounded-lg border border-border bg-surface-raised text-xs text-text placeholder-text-muted focus:outline-none focus:ring-1 focus:ring-primary resize-none"
                />

                <button
                  onClick={() => handleSendMessage()}
                  disabled={!inputText.trim() || isLoading}
                  className="p-2.5 rounded-lg bg-primary text-primary-contrast hover:bg-primary-hover transition-colors disabled:opacity-40 disabled:cursor-not-allowed shrink-0"
                  title="Send message (Enter)"
                >
                  <Send className="w-4 h-4" />
                </button>
              </div>
              <div className="max-w-2xl mx-auto mt-1 flex justify-between text-[13px] text-text-subtle px-1">
                <span>Press Enter to send, Shift+Enter for new line</span>
                <span>Educational grounding only · No predictions</span>
              </div>
            </div>
          </div>
        )}

        {/* VIEW 2: Browse Terms Tab Layout */}
        {activeTab === 'browse' && (
          <div className="flex-1 overflow-y-auto p-6 space-y-6">
            {/* Search and Category Filter Toolbar */}
            <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
              <div className="relative w-full sm:w-80">
                <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" />
                <input
                  type="text"
                  placeholder="Search glossary terms or formulas..."
                  value={searchTermQuery}
                  onChange={(e) => setSearchTermQuery(e.target.value)}
                  className="w-full pl-9 pr-3 py-1.5 rounded-lg border border-border bg-surface text-xs text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary"
                />
              </div>

              {/* Category Pills (Hide empty categories) */}
              <div className="flex flex-wrap items-center gap-1.5 w-full sm:w-auto">
                <button
                  onClick={() => setSelectedCategory('ALL')}
                  className={`px-2.5 py-1 rounded text-xs font-medium transition-colors ${
                    selectedCategory === 'ALL'
                      ? 'bg-primary text-primary-contrast'
                      : 'bg-surface border border-border text-text-muted hover:text-text'
                  }`}
                >
                  All Terms ({approvedTerms.length})
                </button>
                {categories.map((cat) => (
                  <button
                    key={cat}
                    onClick={() => setSelectedCategory(cat)}
                    className={`px-2.5 py-1 rounded text-xs font-medium transition-colors uppercase font-mono ${
                      selectedCategory === cat
                        ? 'bg-primary text-primary-contrast'
                        : 'bg-surface border border-border text-text-muted hover:text-text'
                    }`}
                  >
                    {cat}
                  </button>
                ))}
              </div>
            </div>

            {/* Terms Grid */}
            {isLoadingBrowse ? (
              <div className="p-12 text-center text-xs text-text-muted">
                <RefreshCw className="w-5 h-5 animate-spin mx-auto mb-2 text-primary" />
                <span>Loading approved terms knowledge base...</span>
              </div>
            ) : filteredTerms.length === 0 ? (
              <div className="p-12 text-center text-xs text-text-muted border border-border rounded-lg bg-surface">
                No glossary terms match your search criteria.
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {filteredTerms.map((term) => (
                  <div
                    key={term.term_id}
                    onClick={() => handleSelectBrowseTerm(term)}
                    data-testid="browse-term-card"
                    className="p-5 rounded-panel bg-surface border border-border hover:border-primary/40 hover:bg-surface-raised cursor-pointer transition-all space-y-3 flex flex-col justify-between"
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-start justify-between gap-2">
                        <h3 className="font-semibold text-sm text-text tracking-tight">
                          {term.canonical_term}
                        </h3>
                        <span className="px-1.5 py-0.5 rounded text-[13px] font-mono uppercase bg-primary-soft text-primary font-semibold">
                          {term.category}
                        </span>
                      </div>
                      <p className="text-sm text-text-muted leading-relaxed">
                        {term.plain_meaning || term.definition_text}
                      </p>
                      {term.why_it_matters && (
                        <p className="text-[13px] text-text-subtle leading-relaxed">
                          <span className="font-medium text-text-muted">Why it matters: </span>
                          {term.why_it_matters}
                        </p>
                      )}
                    </div>

                    <div className="pt-2 border-t border-border flex items-center justify-between text-[13px] text-text-subtle">
                      <span className="capitalize">{term.difficulty}</span>
                      <span className="text-primary font-medium hover:underline flex items-center space-x-1">
                        <span>Example and sources &rarr;</span>
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Selected Term Detail Modal (in Browse Terms Tab) */}
        {selectedBrowseTerm && (
          <div className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-4 overflow-y-auto">
            <div className="bg-surface border border-border rounded-xl max-w-2xl w-full p-6 space-y-5 my-8 shadow-xl max-h-[90vh] overflow-y-auto">
              <div className="flex items-start justify-between border-b border-border pb-3">
                <div>
                  <h2 className="text-lg font-bold text-text tracking-tight">
                    {selectedBrowseTerm.canonical_term}
                  </h2>
                  <div className="flex items-center space-x-2 mt-1">
                    <span className="px-2 py-0.5 rounded bg-primary-soft text-primary font-mono text-[13px] font-semibold uppercase">
                      {selectedBrowseTerm.category}
                    </span>
                    <span className="text-[13px] text-text-subtle font-mono uppercase">
                      Level: {selectedBrowseTerm.difficulty}
                    </span>
                  </div>
                </div>
                <button
                  onClick={() => setSelectedBrowseTerm(null)}
                  className="p-1 rounded text-text-muted hover:text-text"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>

              <div className="space-y-4 text-xs leading-relaxed">
                <div>
                  <span className="font-semibold text-text uppercase font-mono text-[13px] block mb-1">
                    Plain Meaning
                  </span>
                  <p className="text-text leading-relaxed">
                    {selectedBrowseTerm.plain_meaning || selectedBrowseTerm.definition_text}
                  </p>
                </div>

                {selectedBrowseTerm.why_it_matters && (
                  <div>
                    <span className="font-semibold text-text uppercase font-mono text-[13px] block mb-1">
                      Why It Matters (Stock Market Context)
                    </span>
                    <p className="text-text-muted leading-relaxed">
                      {selectedBrowseTerm.why_it_matters}
                    </p>
                  </div>
                )}

                {selectedBrowseTerm.how_to_read && (
                  <div>
                    <span className="font-semibold text-text uppercase font-mono text-[13px] block mb-1">
                      How to Read (Neutral Interpretation)
                    </span>
                    <p className="text-text-muted leading-relaxed">
                      {selectedBrowseTerm.how_to_read}
                    </p>
                  </div>
                )}

                {selectedBrowseTerm.limitations && (
                  <div>
                    <span className="font-semibold text-text uppercase font-mono text-[13px] block mb-1">
                      Limitations
                    </span>
                    <p className="text-text-muted leading-relaxed">
                      {selectedBrowseTerm.limitations}
                    </p>
                  </div>
                )}

                {/* Example Card if calculated */}
                {browseExampleCard && (
                  <div className="pt-2">
                    <ExampleCardView
                      card={browseExampleCard}
                      options={browseExampleOptions}
                    />
                  </div>
                )}
              </div>

              {/* Action buttons */}
              <div className="pt-3 border-t border-border flex items-center justify-between">
                <button
                  onClick={() => handleAskAboutBrowseTerm(selectedBrowseTerm)}
                  className="px-3.5 py-1.5 rounded bg-primary text-primary-contrast hover:bg-primary-hover text-xs font-semibold flex items-center space-x-1.5 transition-colors shadow-sm"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Ask the assistant about this &rarr;</span>
                </button>
                <button
                  onClick={() => setSelectedBrowseTerm(null)}
                  className="px-3 py-1.5 rounded bg-surface-raised border border-border text-text hover:bg-surface text-xs font-medium transition-colors"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        )}

        {/* "What did the assistant use?" Slide-Over Drawer */}
        {selectedDrawerMessage && (
          <div className="fixed inset-0 z-50 bg-black/50 flex justify-end">
            <div className="w-full max-w-md bg-surface border-l border-border h-full flex flex-col p-6 space-y-5 shadow-2xl overflow-y-auto">
              <div className="flex items-center justify-between border-b border-border pb-3">
                <div className="flex items-center space-x-2">
                  <Layers className="w-4 h-4 text-primary" />
                  <h3 className="font-bold text-sm text-text">What Did The Assistant Use?</h3>
                </div>
                <button
                  onClick={() => setSelectedDrawerMessage(null)}
                  className="p-1 rounded text-text-muted hover:text-text"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>

              <div className="space-y-4 text-xs">
                {/* Mode & Source */}
                <div className="p-3 rounded-lg bg-surface-raised border border-border space-y-1">
                  <span className="text-[13px] font-mono uppercase text-text-muted block">
                    Execution Route & Engine
                  </span>
                  <div className="font-mono text-text font-semibold">
                    Mode: {selectedDrawerMessage.mode} · Source: {selectedDrawerMessage.source_path || 'template'}
                  </div>
                </div>

                {/* Example Card Grounding Data */}
                {selectedDrawerMessage.example_card && (
                  <div className="space-y-2">
                    <span className="text-[13px] font-mono uppercase text-text-muted block">
                      Audited Input Values & Filing Evidence
                    </span>
                    <div className="divide-y divide-border border border-border rounded-lg bg-surface-raised overflow-hidden">
                      {Object.entries(selectedDrawerMessage.example_card.inputs).map(([k, v]) => (
                        <div key={k} className="p-2.5 flex items-center justify-between text-[13px]">
                          <div>
                            <span className="font-semibold text-text">{k.replace(/_/g, ' ')}</span>
                            <div className="text-[13px] text-text-subtle font-mono">
                              Period: {v.period || 'General'} · Class: {v.provenance_class || 'VERIFIED'}
                            </div>
                          </div>
                          <span className="font-mono font-bold text-primary">
                            {v.value !== null ? v.value : '—'} {v.unit || ''}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Regulatory Non-Advisor Notice */}
                <div className="p-3 rounded-lg bg-warning-soft text-warning border border-warning/30 text-[13px] leading-relaxed">
                  <div className="font-semibold mb-0.5">Statutory Boundary</div>
                  All grounding data is retrieved strictly from official offer documents and financial statements. RegIntel does not synthesize speculative claims or future market predictions.
                </div>
              </div>

              <div className="mt-auto pt-4 border-t border-border">
                <button
                  onClick={() => setSelectedDrawerMessage(null)}
                  className="w-full py-2 rounded bg-surface-raised border border-border text-text hover:bg-surface text-xs font-medium transition-colors"
                >
                  Close Inspection Drawer
                </button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

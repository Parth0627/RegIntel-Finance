import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../auth/AuthContext';
import {
  Portfolio,
  PortfolioAnalytics,
  BehaviourAnalytics,
  OrderItem,
  portfolioApi,
  SessionDebrief,
  PortfolioAttribution,
} from '../api/portfolioApi';
import { PortfolioHeader } from '../components/portfolio/PortfolioHeader';
import { HoldingsTable } from '../components/portfolio/HoldingsTable';
import { OrdersTable } from '../components/portfolio/OrdersTable';
import { AnalyticsTab } from '../components/portfolio/AnalyticsTab';
import { BehaviourTab } from '../components/portfolio/BehaviourTab';
import { AttributionTab } from '../components/portfolio/AttributionTab';
import { DebriefPanel } from '../components/portfolio/DebriefPanel';
import { DecisionsTab } from '../components/portfolio/DecisionsTab';
import { ExtrasTab } from '../components/portfolio/ExtrasTab';
import { PortfolioTabs, PortfolioTabId } from '../components/portfolio/PortfolioTabs';
import { OrderTicketModal } from '../components/portfolio/OrderTicketModal';
import { CreatePortfolioModal } from '../components/portfolio/CreatePortfolioModal';
import { WhatWasSentDrawer } from '../components/portfolio/WhatWasSentDrawer';
import { GlossaryExplainModal } from '../components/portfolio/GlossaryExplainModal';
import { Layers, AlertTriangle } from 'lucide-react';

interface PortfolioPageProps {
  onNavigate?: (path: string) => void;
}

export const PortfolioPage: React.FC<PortfolioPageProps> = ({ onNavigate }) => {
  const { user } = useAuth();
  const sessionId = user?.id || user?.email || 'user-default-session';

  // Portfolios state
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [selectedPortfolio, setSelectedPortfolio] = useState<Portfolio | null>(null);
  const [isLoadingPortfolios, setIsLoadingPortfolios] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Tab state
  const [activeTab, setActiveTab] = useState<PortfolioTabId>('holdings');

  // Analytical data state
  const [analytics, setAnalytics] = useState<PortfolioAnalytics | null>(null);
  const [behaviour, setBehaviour] = useState<BehaviourAnalytics | null>(null);
  const [attribution, setAttribution] = useState<PortfolioAttribution | null>(null);
  const [orders, setOrders] = useState<OrderItem[]>([]);
  const [isLoadingDetails, setIsLoadingDetails] = useState(false);

  // Modals state
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [isTradeModalOpen, setIsTradeModalOpen] = useState(false);
  const [tradeInitialSymbol, setTradeInitialSymbol] = useState<string>('');
  const [isDeleteConfirmOpen, setIsDeleteConfirmOpen] = useState(false);
  const [isWhatWasSentOpen, setIsWhatWasSentOpen] = useState(false);
  const [activeWhatWasSentDebrief, setActiveWhatWasSentDebrief] = useState<SessionDebrief | null>(null);
  const [glossaryTermId, setGlossaryTermId] = useState<string | null>(null);
  const [glossaryTermTitle, setGlossaryTermTitle] = useState<string | undefined>(undefined);

  // Fetch all portfolios owned by session
  const loadPortfolios = useCallback(async () => {
    setIsLoadingPortfolios(true);
    setError(null);
    try {
      const rawList = await portfolioApi.listPortfolios(sessionId);
      const list = Array.isArray(rawList) ? rawList : [];
      setPortfolios(list);
      if (list.length > 0) {
        setSelectedPortfolio((prev) => {
          if (prev && list.some((p) => p.portfolio_id === prev.portfolio_id)) {
            return list.find((p) => p.portfolio_id === prev.portfolio_id) || list[0];
          }
          return list[0];
        });
      } else {
        setSelectedPortfolio(null);
      }
    } catch (err: any) {
      console.error('Failed to load portfolios', err);
      setError(err?.message || 'Failed to load virtual portfolios');
    } finally {
      setIsLoadingPortfolios(false);
    }
  }, [sessionId]);

  useEffect(() => {
    loadPortfolios();
  }, [loadPortfolios]);

  // Fetch active portfolio details (analytics, behaviour, attribution, orders)
  const loadPortfolioDetails = useCallback(async (portfolioId: string) => {
    setIsLoadingDetails(true);
    try {
      const [analyticsData, behaviourData, attributionData, ordersData] = await Promise.all([
        portfolioApi.getAnalytics(portfolioId).catch((err) => {
          console.warn('Analytics fetch error', err);
          return null;
        }),
        portfolioApi.getBehaviour(portfolioId, undefined, undefined, sessionId).catch((err) => {
          console.warn('Behaviour fetch error', err);
          return null;
        }),
        portfolioApi.getAttribution(portfolioId, undefined, sessionId).catch((err) => {
          console.warn('Attribution fetch error', err);
          return null;
        }),
        portfolioApi.listOrders(portfolioId).catch((err) => {
          console.warn('Orders fetch error', err);
          return [];
        }),
      ]);

      setAnalytics(analyticsData);
      setBehaviour(behaviourData);
      setAttribution(attributionData);
      setOrders(ordersData);
    } catch (err) {
      console.error('Failed to load portfolio details', err);
    } finally {
      setIsLoadingDetails(false);
    }
  }, [sessionId]);

  useEffect(() => {
    if (selectedPortfolio) {
      loadPortfolioDetails(selectedPortfolio.portfolio_id);
    } else {
      setAnalytics(null);
      setBehaviour(null);
      setAttribution(null);
      setOrders([]);
    }
  }, [selectedPortfolio, loadPortfolioDetails]);

  // Handle order execution refresh
  const handleOrderExecuted = async () => {
    if (selectedPortfolio) {
      try {
        const refreshed = await portfolioApi.getPortfolio(selectedPortfolio.portfolio_id);
        setSelectedPortfolio(refreshed);
        setPortfolios((prev) =>
          prev.map((p) => (p.portfolio_id === refreshed.portfolio_id ? refreshed : p))
        );
        loadPortfolioDetails(refreshed.portfolio_id);
      } catch (err) {
        console.error('Failed to refresh portfolio', err);
      }
    }
  };

  // Handle portfolio deletion
  const handleDeletePortfolio = async () => {
    if (!selectedPortfolio) return;
    try {
      await portfolioApi.deletePortfolio(selectedPortfolio.portfolio_id, sessionId);
      setIsDeleteConfirmOpen(false);
      await loadPortfolios();
    } catch (err: any) {
      alert(`Failed to delete portfolio: ${err?.message || 'Unknown error'}`);
    }
  };

  const handleOpenExplain = (termId: string, title?: string) => {
    setGlossaryTermId(termId);
    setGlossaryTermTitle(title);
  };

  const handleNavigateToStock = (symbol: string) => {
    if (onNavigate) {
      onNavigate(`/stock/${encodeURIComponent(symbol)}`);
    } else {
      window.location.pathname = `/stock/${encodeURIComponent(symbol)}`;
    }
  };

  const handleOpenTradeModal = (sym: string = '') => {
    setTradeInitialSymbol(sym);
    setIsTradeModalOpen(true);
  };

  return (
    <div className="w-full py-4 space-y-4">
      {/* Header & Controls */}
      <PortfolioHeader
        portfolios={portfolios}
        selectedPortfolio={selectedPortfolio}
        analytics={analytics}
        onSelectPortfolio={(p) => setSelectedPortfolio(p)}
        onCreateClick={() => setIsCreateModalOpen(true)}
        onDeleteClick={() => setIsDeleteConfirmOpen(true)}
        onTradeClick={() => handleOpenTradeModal('')}
        sessionId={sessionId}
      />

      {/* Error Alert */}
      {error && (
        <div className="p-3.5 rounded-lg bg-danger-soft border border-danger/20 text-danger text-xs flex items-center justify-between">
          <span>{error}</span>
          <button
            onClick={() => loadPortfolios()}
            className="px-2.5 py-1 rounded bg-danger/10 hover:bg-danger/20 font-medium text-[13px] transition-colors"
          >
            Retry
          </button>
        </div>
      )}

      {/* Main Content Area */}
      {isLoadingPortfolios ? (
        <div className="p-12 rounded-lg bg-surface border border-border text-center text-xs text-text-muted animate-pulse">
          Loading virtual simulation portfolios...
        </div>
      ) : portfolios.length === 0 ? (
        <div className="p-12 rounded-lg bg-surface border border-border text-center space-y-4">
          <div className="w-12 h-12 rounded-full bg-surface-raised border border-border flex items-center justify-center mx-auto text-primary">
            <Layers className="w-6 h-6" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-semibold text-text">No Virtual Portfolio Created</h3>
            <p className="text-xs text-text-muted max-w-md mx-auto">
              Initialize your virtual practice account with ₹10,00,000.00 starting capital to practice whole-share trading against dated historical snapshots.
            </p>
          </div>
          <button
            onClick={() => setIsCreateModalOpen(true)}
            className="px-4 py-2 rounded bg-primary text-primary-contrast font-medium text-xs hover:bg-primary-hover transition-colors shadow-sm"
          >
            Create First Portfolio
          </button>
        </div>
      ) : selectedPortfolio ? (
        <div className="space-y-4">
          {/* Section tabs (wrapping pills; less used views under More) */}
          <PortfolioTabs
            active={activeTab}
            onChange={setActiveTab}
            holdingsCount={(selectedPortfolio.holdings || []).length}
          />

          {/* Active Tab Views */}
          <div
            role="tabpanel"
            data-primary-card
            className={`min-h-[560px] ${isLoadingDetails ? 'opacity-70 pointer-events-none' : ''}`}
          >
            {activeTab === 'holdings' && (
              <div className="space-y-6">
                <HoldingsTable
                  holdings={analytics?.holdings || []}
                  onOpenExplain={handleOpenExplain}
                  onNavigateToStock={handleNavigateToStock}
                />
                <OrdersTable orders={orders} />
              </div>
            )}

            {activeTab === 'decisions' && (
              <DecisionsTab
                portfolio={selectedPortfolio}
                sessionId={sessionId}
                onOpenOrderTicket={handleOpenTradeModal}
              />
            )}

            {activeTab === 'analytics' && (
              <AnalyticsTab analytics={analytics} onOpenExplain={handleOpenExplain} />
            )}

            {activeTab === 'behaviour' && (
              <BehaviourTab behaviour={behaviour} onOpenExplain={handleOpenExplain} />
            )}

            {activeTab === 'attribution' && (
              <AttributionTab
                attribution={attribution}
                isLoading={isLoadingDetails}
                onOpenExplain={handleOpenExplain}
              />
            )}

            {activeTab === 'debrief' && (
              <DebriefPanel
                portfolio={selectedPortfolio}
                onOpenWhatWasSent={(deb) => {
                  setActiveWhatWasSentDebrief(deb);
                  setIsWhatWasSentOpen(true);
                }}
                onOpenExplain={handleOpenExplain}
                sessionId={sessionId}
              />
            )}

            {(activeTab === 'extras' || activeTab === 'report') && (
              <ExtrasTab
                portfolio={selectedPortfolio}
                sessionId={sessionId}
                view={activeTab === 'report' ? 'report' : 'goals'}
              />
            )}
          </div>
        </div>
      ) : null}

      {/* Modals & Drawers */}
      {isCreateModalOpen && (
        <CreatePortfolioModal
          isOpen={isCreateModalOpen}
          onClose={() => setIsCreateModalOpen(false)}
          onCreated={(created) => {
            setPortfolios((prev) => [created, ...prev]);
            setSelectedPortfolio(created);
          }}
          sessionId={sessionId}
        />
      )}

      {selectedPortfolio && isTradeModalOpen && (
        <OrderTicketModal
          isOpen={isTradeModalOpen}
          onClose={() => setIsTradeModalOpen(false)}
          portfolio={selectedPortfolio}
          onOrderExecuted={handleOrderExecuted}
          initialSymbol={tradeInitialSymbol}
        />
      )}

      <WhatWasSentDrawer
        isOpen={isWhatWasSentOpen}
        onClose={() => setIsWhatWasSentOpen(false)}
        factPack={activeWhatWasSentDebrief?.what_was_sent || null}
      />

      <GlossaryExplainModal
        termId={glossaryTermId}
        termTitle={glossaryTermTitle}
        onClose={() => {
          setGlossaryTermId(null);
          setGlossaryTermTitle(undefined);
        }}
      />

      {/* Delete Confirmation Modal */}
      {isDeleteConfirmOpen && selectedPortfolio && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-dialog-title"
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-[2px]"
        >
          <div className="bg-surface-raised border border-border rounded-lg shadow-xl max-w-sm w-full p-5 space-y-4 text-xs">
            <div className="flex items-center space-x-2 text-danger">
              <AlertTriangle className="w-5 h-5" />
              <h3 id="delete-dialog-title" className="text-sm font-semibold text-text">
                Delete Virtual Portfolio?
              </h3>
            </div>
            <p className="text-text-muted leading-relaxed">
              This action permanently deletes portfolio <strong className="text-text font-mono">{selectedPortfolio.portfolio_id.slice(0, 8)}...</strong>, including all historical orders, ledger transactions, and saved debriefs.
            </p>
            <div className="flex justify-end space-x-2 pt-2 border-t border-border">
              <button
                onClick={() => setIsDeleteConfirmOpen(false)}
                className="px-3 py-1.5 rounded border border-border bg-surface hover:bg-surface-raised text-text font-medium"
              >
                Cancel
              </button>
              <button
                onClick={handleDeletePortfolio}
                className="px-3.5 py-1.5 rounded bg-danger text-white font-medium hover:opacity-90"
              >
                Confirm Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

import React, { useEffect, useRef, useState, useCallback, useMemo } from 'react'
import {
  Search,
  Building2,
  Share2,
  FileText,
  ExternalLink,
  ZoomIn,
  ZoomOut,
  Maximize2,
  RotateCcw,
  X,
  AlertTriangle,
  FileCheck,
  ChevronRight,
  Inbox,
  CheckCircle2,
} from 'lucide-react'
import cytoscape, { Core as CyCore } from 'cytoscape'
import {
  apiClient,
  CompanySearchItem,
  FactItemResponse,
  GraphSubgraphResponse,
  EvidenceDetailResponse,
} from '../api/client'
import {
  computeDeterministicPositions,
  clusterLargeNeighborSets,
  getCytoscapeStylesheet,
  toSentenceCase,
  determineNodeCardMeta,
  generateNodeCardSvg,
  GraphNodePayload,
  GraphEdgePayload,
} from '../design/graphStyle'
import { lightTokens, darkTokens } from '../design/tokens'
import { useTheme } from '../design/theme'
import { MOCK_FIXTURES } from './fixtures'
import { OTHER_SECTOR_GROUP, presentSectorGroups } from '../config/sectorGroups'


export const CompanyPage: React.FC = () => {
  const { resolvedTheme } = useTheme()

  // Search & Company State
  const [searchQuery, setSearchQuery] = useState('')
  const [isSearching, setIsSearching] = useState(false)
  const [searchResults, setSearchResults] = useState<CompanySearchItem[]>([])
  const [allRegistryCompanies, setAllRegistryCompanies] = useState<CompanySearchItem[]>([])
  const [selectedCompany, setSelectedCompany] = useState<CompanySearchItem | null>(null)
  const [hasSearched, setHasSearched] = useState(false)
  const [selectedSectorFilter, setSelectedSectorFilter] = useState<string | null>(null)

  // Ingestion Request State
  const [requestStatus, setRequestStatus] = useState<Record<string, 'idle' | 'loading' | 'requested'>>({})

  // Data State
  const [facts, setFacts] = useState<FactItemResponse[]>([])
  const [graphData, setGraphData] = useState<GraphSubgraphResponse | null>(null)
  // Company the loaded graph belongs to; a graph for another company is never drawn
  const [graphFor, setGraphFor] = useState<string | null>(null)
  const [isLoadingData, setIsLoadingData] = useState(false)
  const [dataError, setDataError] = useState<string | null>(null)

  // Graph Interaction & Hierarchy State
  const [expandedRelations, setExpandedRelations] = useState<Set<string>>(new Set())
  // Click-to-explore path: each entry is a node whose own 1-hop network is shown (empty = company root)
  const [focusStack, setFocusStack] = useState<GraphNodePayload[]>([])
  const [focusGraph, setFocusGraph] = useState<GraphSubgraphResponse | null>(null)
  const [isLoadingFocus, setIsLoadingFocus] = useState(false)
  const [tooltip, setTooltip] = useState<{
    x: number
    y: number
    label: string
    type?: string
    cin?: string | null
  } | null>(null)

  // Evidence Viewer State
  const [selectedEvidenceId, setSelectedEvidenceId] = useState<string | null>(null)
  const [evidenceDetail, setEvidenceDetail] = useState<EvidenceDetailResponse | null>(null)
  const [evidenceLoading, setEvidenceLoading] = useState(false)
  const [evidenceError, setEvidenceError] = useState<string | null>(null)

  // Graph View Mode: Standard (Core Ownership & Subsidiaries) vs. Expert (Full Ecosystem)
  const [graphMode, setGraphMode] = useState<'standard' | 'expert'>('standard')

  // Cytoscape Canvas Ref
  const cyContainerRef = useRef<HTMLDivElement>(null)
  const cyInstanceRef = useRef<CyCore | null>(null)

  // 1. Check for automated test fixture URL param (?fixture=3_nodes | 10_nodes | 40_nodes | 2_hops)
  const isFixtureMode = useRef(false)
  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const fixKey = params.get('fixture')
    if (fixKey && MOCK_FIXTURES[fixKey]) {
      isFixtureMode.current = true
      const fix = MOCK_FIXTURES[fixKey]
      setSelectedCompany(fix.company)
      setGraphData(fix.graph)
      setFacts(fix.facts)
    }
  }, [])

  // Initial load: fetch all companies from registry
  useEffect(() => {
    if (isFixtureMode.current) return
    apiClient.searchCompanies('')
      .then((res) => {
        if (res.data?.companies) {
          setAllRegistryCompanies(res.data.companies)
          if (!selectedCompany && res.data.companies.length > 0) {
            // Default to first ingested company or first company
            const firstIngested = res.data.companies.find((c) => c.coverage_state !== 'NOT_INGESTED') || res.data.companies[0]
            setSelectedCompany(firstIngested)
          }
        }
      })
      .catch((err) => console.error('Failed to load initial company registry:', err))
  }, [])

  // Search handler
  const handleSearch = useCallback(async (query: string) => {
    if (isFixtureMode.current) return
    setIsSearching(true)
    setHasSearched(true)
    try {
      const res = await apiClient.searchCompanies(query)
      if (res.data) {
        setSearchResults(res.data.companies)
      }
    } catch (err) {
      console.error('Search failed:', err)
      setSearchResults([])
    } finally {
      setIsSearching(false)
    }
  }, [])

  // Debounced search when query changes
  useEffect(() => {
    if (!searchQuery.trim()) {
      setSearchResults([])
      setHasSearched(false)
      return
    }
    const timer = setTimeout(() => {
      handleSearch(searchQuery)
    }, 250)
    return () => clearTimeout(timer)
  }, [searchQuery, handleSearch])

  // Load facts & graph when the selected company changes (UI always shows 1 hop; the API default)
  useEffect(() => {
    if (!selectedCompany || isFixtureMode.current) return

    // If company is NOT_INGESTED, clear facts & graph immediately
    if (selectedCompany.coverage_state === 'NOT_INGESTED') {
      setFacts([])
      setGraphData(null)
      setIsLoadingData(false)
      return
    }

    let cancelled = false
    // Clear the previous company's data at once, so its graph never flashes under the new company
    setFacts([])
    setGraphData(null)
    setGraphFor(null)
    setIsLoadingData(true)
    setDataError(null)

    const fetchData = async () => {
      try {
        const [factsRes, graphRes] = await Promise.all([
          apiClient.getCompanyFacts(selectedCompany.company_id),
          apiClient.getCompanyGraph(selectedCompany.company_id),
        ])

        if (cancelled) return

        if (factsRes.data) {
          setFacts(factsRes.data.facts)
        }
        if (graphRes.data) {
          setGraphData(graphRes.data)
          setGraphFor(selectedCompany.company_id)
        }
      } catch (err: any) {
        if (!cancelled) {
          setDataError(err.message || 'Failed to load company intelligence data.')
        }
      } finally {
        if (!cancelled) {
          setIsLoadingData(false)
        }
      }
    }

    fetchData()
    return () => {
      cancelled = true
    }
  }, [selectedCompany])

  // Load the focused node's own 1-hop network whenever the explore path changes
  const focusedNode = focusStack.length > 0 ? focusStack[focusStack.length - 1] : null
  useEffect(() => {
    if (!focusedNode) {
      setFocusGraph(null)
      setIsLoadingFocus(false)
      return
    }
    let cancelled = false
    setIsLoadingFocus(true)
    apiClient
      .getCompanyGraph(focusedNode.id)
      .then((res) => {
        if (!cancelled && res.data) setFocusGraph(res.data)
      })
      .catch((err: any) => {
        if (!cancelled) setDataError(err.message || 'Failed to load connections for this node.')
      })
      .finally(() => {
        if (!cancelled) setIsLoadingFocus(false)
      })
    return () => {
      cancelled = true
    }
  }, [focusedNode?.id])

  // Explore-path handlers (Back pops one level, breadcrumb jumps to a level, Reset clears)
  const pushFocus = useCallback((node: GraphNodePayload) => {
    setExpandedRelations(new Set())
    setFocusGraph(null)
    setFocusStack((prev) => [...prev, node])
  }, [])
  const truncateFocus = useCallback((length: number) => {
    setExpandedRelations(new Set())
    setFocusGraph(null)
    setFocusStack((prev) => prev.slice(0, length))
  }, [])

  // Selection handlers
  const handleSelectCompany = (c: CompanySearchItem) => {
    setSelectedCompany(c)
    setSearchQuery('')
    setSearchResults([])
    setHasSearched(false)
    setFocusStack([])
    setExpandedRelations(new Set())
  }

  const handleSelectGraphMode = (mode: 'standard' | 'expert') => {
    setGraphMode(mode)
    setFocusStack([])
    setExpandedRelations(new Set())
  }

  // Request Ingestion handler
  const handleRequestIngestion = async (companyId: string) => {
    setRequestStatus((prev) => ({ ...prev, [companyId]: 'loading' }))
    try {
      await apiClient.requestIngestion(companyId, 'End-user requested ingestion from search result')
      setRequestStatus((prev) => ({ ...prev, [companyId]: 'requested' }))
    } catch (err) {
      console.error('Failed to request ingestion:', err)
      setRequestStatus((prev) => ({ ...prev, [companyId]: 'idle' }))
    }
  }

  // Evidence click handler
  const handleOpenEvidence = useCallback(async (evidenceId: string) => {
    setSelectedEvidenceId(evidenceId)
    setEvidenceLoading(true)
    setEvidenceError(null)
    try {
      const res = await apiClient.getEvidence(evidenceId)
      if (res.data) {
        setEvidenceDetail(res.data)
      } else {
        setEvidenceError('Evidence details not found.')
      }
    } catch (err: any) {
      setEvidenceError(err.message || 'Failed to load evidence.')
    } finally {
      setEvidenceLoading(false)
    }
  }, [])

  // Reset View Handler (returns to the company's own network, caps zoom to <= 1.0, centers root)
  const handleResetView = useCallback(() => {
    if (focusStack.length > 0) truncateFocus(0)
    setTooltip(null)
    if (!cyInstanceRef.current) return
    const cy = cyInstanceRef.current
    cy.elements().removeClass('highlighted dimmed selected')
    cy.fit(undefined, 50)
    if (cy.zoom() > 1.2) {
      cy.zoom(1.0)
      cy.center()
    }
  }, [focusStack.length, truncateFocus])

  // The graph currently on screen: the company's network, or the focused node's network
  const displayGraph = focusedNode
    ? focusGraph
    : graphData && (isFixtureMode.current || graphFor === selectedCompany?.company_id)
      ? graphData
      : null

  // Visible elements for the active view (Standard/Expert), after "+N more" collapsing.
  // Both the Cytoscape canvas and the node/edge counter read from this single source.
  const visibleGraph = useMemo(() => {
    if (!displayGraph || !selectedCompany) return null

    // Resolve graph root node: the focused node, else match the company by entity_id, CIN, or canonical name
    let rootId: string
    if (focusedNode) {
      rootId = focusedNode.id
    } else {
      const rootNode = displayGraph.nodes.find(
        (n) =>
          n.data.id === selectedCompany.company_id ||
          (selectedCompany.cin && n.data.cin === selectedCompany.cin) ||
          n.data.label.toLowerCase() === selectedCompany.canonical_name.toLowerCase()
      )
      rootId = rootNode ? rootNode.data.id : selectedCompany.company_id
    }

    // Raw nodes & edges extraction
    const rawNodes: GraphNodePayload[] = displayGraph.nodes.map((n) => ({
      id: n.data.id,
      label: n.data.label,
      type: n.data.entity_type,
      cin: n.data.cin,
      isin: n.data.isin,
      isRoot: n.data.id === rootId,
    }))

    const rawEdges: GraphEdgePayload[] = displayGraph.edges.map((e) => ({
      id: e.data.id,
      source: e.data.source,
      target: e.data.target,
      relation_type: e.data.relation_type,
      label: toSentenceCase(e.data.label || e.data.relation_type),
      evidence_ids: e.data.evidence_ids || [],
    }))

    // View Mode Filtering: Standard shows ownership, subsidiaries and key management; Expert shows everything
    const activeEdges =
      graphMode === 'standard'
        ? rawEdges.filter((e) =>
            ['PROMOTER_OF', 'SUBSIDIARY_OF', 'CEO_OF', 'CFO_OF', 'COMPANY_SECRETARY_OF'].includes(
              e.relation_type.toUpperCase()
            )
          )
        : rawEdges

    const activeNodeIds = new Set<string>([rootId])
    activeEdges.forEach((e) => {
      activeNodeIds.add(e.source)
      activeNodeIds.add(e.target)
    })
    const activeNodes = rawNodes.filter((n) => activeNodeIds.has(n.id))

    // Collapse large neighbor clusters beyond 8 nodes into "+N more" expanders
    const { nodes: clusteredNodes, edges: clusteredEdges } = clusterLargeNeighborSets(
      activeNodes,
      activeEdges,
      rootId,
      8,
      expandedRelations
    )

    const realNodes = clusteredNodes.filter((n) => !n.isExpander)
    const realEdges = clusteredEdges.filter(
      (e) => !clusteredNodes.some((n) => n.isExpander && (n.id === e.source || n.id === e.target))
    )

    return {
      rootId,
      nodes: clusteredNodes,
      edges: clusteredEdges,
      shownNodeCount: realNodes.length,
      shownEdgeCount: realEdges.length,
      viewNodeCount: activeNodes.length,
      viewEdgeCount: activeEdges.length,
      fullNodeCount: displayGraph.node_count,
      fullEdgeCount: displayGraph.edge_count,
      nodeTypes: new Set(realNodes.map((n) => n.type)),
    }
  }, [displayGraph, selectedCompany, focusedNode, graphMode, expandedRelations])

  // Initialize & Update Cytoscape Graph with Deterministic Layered Layout
  useEffect(() => {
    if (!cyContainerRef.current || !visibleGraph) return
    const { rootId, nodes: clusteredNodes, edges: clusteredEdges } = visibleGraph

    // Compute deterministic layered layout
    const positions = computeDeterministicPositions(clusteredNodes, clusteredEdges, rootId)

    const elements = [
      ...clusteredNodes.map((n) => {
        const meta = determineNodeCardMeta(n, clusteredEdges, rootId)
        const svgImage = generateNodeCardSvg(
          n.label,
          meta.badge,
          meta.role,
          meta.borderColor,
          meta.badgeColor,
          Boolean(n.isRoot || n.id === rootId),
          resolvedTheme === 'dark'
        )
        return {
          data: {
            id: n.id,
            label: n.label,
            type: n.type,
            cin: n.cin,
            isin: n.isin,
            isRoot: n.isRoot,
            isExpander: n.isExpander,
            relation_type: n.relationType,
            hidden_count: n.hiddenCount,
            svgImage,
          },
          position: positions[n.id] || { x: 0, y: 0 },
        }
      }),
      ...clusteredEdges.map((e) => ({
        data: {
          id: e.id,
          source: e.source,
          target: e.target,
          relation_type: e.relation_type,
          label: e.label,
          evidence_ids: e.evidence_ids,
        },
      })),
    ]

    // Mount Cytoscape
    if (cyInstanceRef.current) {
      cyInstanceRef.current.destroy()
    }

    const cy = cytoscape({
      container: cyContainerRef.current,
      elements,
      style: getCytoscapeStylesheet(resolvedTheme),
      layout: { name: 'preset' },
      userZoomingEnabled: true,
      userPanningEnabled: true,
      boxSelectionEnabled: false,
      minZoom: 0.2,
      maxZoom: 1.2,
    })

    cyInstanceRef.current = cy
    // Expose the instance to automated fixture tests only (never in normal use)
    if (isFixtureMode.current) {
      ;(window as any).__cy = cy
    }

    // Initial deterministic viewport fit
    cy.fit(undefined, 50)
    if (cy.zoom() > 1.2) {
      cy.zoom(1.0)
      cy.center()
    }

    // Hover interactions: dim unrelated elements
    cy.on('mouseover', 'node', (evt) => {
      const node = evt.target
      const data = node.data()
      if (data.isExpander) return

      cy.elements().addClass('dimmed')
      node.removeClass('dimmed').addClass('highlighted')
      node.neighborhood().removeClass('dimmed').addClass('highlighted')

      const pos = node.renderedPosition()
      setTooltip({
        x: pos.x,
        y: pos.y - 25,
        label: data.label,
        type: data.type,
        cin: data.cin,
      })
    })

    cy.on('mouseout', 'node', () => {
      cy.elements().removeClass('highlighted dimmed')
      setTooltip(null)
    })

    // Click interactions
    cy.on('tap', 'node', (evt) => {
      const node = evt.target
      const data = node.data()

      if (data.isExpander) {
        setExpandedRelations((prev) => {
          const next = new Set(prev)
          next.add(data.relation_type)
          return next
        })
        return
      }

      // Explore: load the clicked node's own connections (live data only; fixtures just highlight)
      if (!isFixtureMode.current && data.id !== rootId) {
        setTooltip(null)
        pushFocus({
          id: data.id,
          label: data.label,
          type: data.type,
          cin: data.cin,
        })
        return
      }

      cy.elements().removeClass('selected')
      node.addClass('selected')
      cy.animate(
        {
          center: { eles: node },
          zoom: Math.min(cy.zoom() * 1.15, 1.2),
        },
        { duration: 250 }
      )
    })

    // Edge tap: open evidence drawer
    cy.on('tap', 'edge', (evt) => {
      const edge = evt.target
      const data = edge.data()
      if (data.evidence_ids && data.evidence_ids.length > 0) {
        handleOpenEvidence(data.evidence_ids[0])
      }
    })

    return () => {
      if (cyInstanceRef.current) {
        cyInstanceRef.current.destroy()
        cyInstanceRef.current = null
      }
    }
  }, [visibleGraph, handleOpenEvidence, resolvedTheme, pushFocus])

  // Dynamically update Cytoscape styles when theme changes without rebuilding positions
  useEffect(() => {
    if (cyInstanceRef.current) {
      cyInstanceRef.current.style(getCytoscapeStylesheet(resolvedTheme))
    }
  }, [resolvedTheme])

  // Badge class helper
  const getCoverageBadge = (state?: string) => {
    switch (state) {
      case 'VERIFIED':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-semibold font-mono bg-success-soft text-success border border-success/30 flex items-center space-x-1">
            <CheckCircle2 className="w-3 h-3" />
            <span>VERIFIED</span>
          </span>
        )
      case 'AUTO_EXTRACTED':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-semibold font-mono bg-warning-soft text-warning border border-warning/30 flex items-center space-x-1">
            <AlertTriangle className="w-3 h-3" />
            <span>AUTO EXTRACTED</span>
          </span>
        )
      case 'INGESTING':
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-semibold font-mono bg-primary-soft text-primary border border-primary/30 flex items-center space-x-1">
            <RotateCcw className="w-3 h-3 animate-spin" />
            <span>INGESTING</span>
          </span>
        )
      case 'NOT_INGESTED':
      default:
        return (
          <span className="px-2 py-0.5 rounded text-[10px] font-semibold font-mono bg-surface text-text-muted border border-border">
            NOT INGESTED
          </span>
        )
    }
  }

  // Companies grouped by sector
  const companiesBySector = useMemo(() => {
    const groups: Record<string, CompanySearchItem[]> = {}
    allRegistryCompanies.forEach((c) => {
      const s = c.sector_group || OTHER_SECTOR_GROUP
      if (!groups[s]) groups[s] = []
      groups[s].push(c)
    })
    return groups
  }, [allRegistryCompanies])

  // Sector pills come from the registry data, in the shared display order
  const sectorGroups = useMemo(
    () => presentSectorGroups(allRegistryCompanies, (c) => c.sector_group).map((g) => g.group),
    [allRegistryCompanies],
  )

  // Dynamic Legend Entity Types Check
  const presentTypes = useMemo(() => {
    if (!visibleGraph) return { hasPrimary: false, hasCompany: false, hasPerson: false, hasOrg: false, hasExpander: false }
    const types = visibleGraph.nodeTypes
    return {
      hasPrimary: true,
      hasCompany: types.has('COMPANY'),
      hasPerson: types.has('PERSON'),
      hasOrg: types.has('ORG') || types.has('ORGANIZATION') || types.has('OTHER'),
      hasExpander: visibleGraph.nodes.some((n) => n.isExpander),
    }
  }, [visibleGraph])

  // Counter text: exactly what is drawn; "Showing X of Y" when "+N more" hides part of the view
  const graphCountLabel = useMemo(() => {
    if (!visibleGraph) return null
    const { shownNodeCount, shownEdgeCount, viewNodeCount, viewEdgeCount, fullNodeCount, fullEdgeCount } =
      visibleGraph
    const isPartial = shownNodeCount < viewNodeCount || shownEdgeCount < viewEdgeCount
    const text = isPartial
      ? `Showing ${shownNodeCount} of ${viewNodeCount} nodes, ${shownEdgeCount} of ${viewEdgeCount} edges`
      : `(${shownNodeCount} nodes, ${shownEdgeCount} edges)`
    const title = `${fullNodeCount} nodes, ${fullEdgeCount} edges in the full network`
    return { text, title }
  }, [visibleGraph])

  return (
    <div className="flex flex-col h-[calc(100vh-53px)] bg-bg">
      {/* Search Bar & Registry Quick-Pills Header */}
      <div className="border-b border-border bg-surface px-6 py-3 flex flex-col space-y-2.5 shadow-2xs">
        <div className="flex items-center space-x-4">
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 text-text-muted absolute left-3 top-2.5" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder={`Search ${allRegistryCompanies.length ? `${allRegistryCompanies.length} ` : ''}registry companies by name, alias, CIN, or sector...`}
              className="w-full pl-9 pr-8 py-1.5 text-xs rounded border border-border bg-surface-raised text-text placeholder:text-text-muted focus:outline-none focus:ring-1 focus:ring-primary focus:border-primary"
            />
            {searchQuery && (
              <button
                onClick={() => {
                  setSearchQuery('')
                  setSearchResults([])
                  setHasSearched(false)
                }}
                className="absolute right-2.5 top-2.5 text-text-muted hover:text-text"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            )}

            {/* Autocomplete Dropdown */}
            {searchQuery.trim().length > 0 && searchResults.length > 0 && (
              <div className="absolute top-full left-0 right-0 mt-1 bg-surface-raised rounded border border-border shadow-lg z-50 max-h-72 overflow-y-auto divide-y divide-border">
                {searchResults.map((c) => (
                  <div
                    key={c.company_id}
                    onClick={() => handleSelectCompany(c)}
                    className="px-3.5 py-2.5 text-xs hover:bg-surface cursor-pointer flex items-center justify-between"
                  >
                    <div>
                      <div className="font-semibold text-text">{c.canonical_name}</div>
                      <div className="text-[10px] text-text-muted font-mono flex items-center space-x-2 mt-0.5">
                        <span>CIN: {c.cin || 'null'}</span>
                        <span>•</span>
                        <span className="font-sans">{c.sector_group || c.sector}</span>
                      </div>
                    </div>
                    <div>{getCoverageBadge(c.coverage_state)}</div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {isSearching && <span className="text-[11px] text-text-muted animate-pulse">Searching...</span>}

          <div className="text-[11px] text-text-muted flex items-center space-x-2 ml-auto">
            <span data-testid="registry-company-count">
              Registry: <strong>{allRegistryCompanies.length} Companies</strong>
            </span>
            <span>•</span>
            <span className="text-primary font-medium" data-testid="registry-sector-count">
              {sectorGroups.length} Sectors
            </span>
          </div>
        </div>

        {/* Sector-Grouped Registry Pills */}
        <div className="flex items-center space-x-2 overflow-x-auto pb-1 text-xs">
          <span className="text-[11px] text-text-muted font-semibold whitespace-nowrap">Registry Sectors:</span>
          {sectorGroups.map((sec) => {
            const isFilterActive = selectedSectorFilter === sec
            return (
              <button
                key={sec}
                onClick={() => setSelectedSectorFilter(isFilterActive ? null : sec)}
                className={`px-2.5 py-1 text-[11px] rounded-full border transition-colors whitespace-nowrap flex items-center space-x-1.5 ${
                  isFilterActive
                    ? 'bg-primary text-primary-contrast border-primary font-semibold shadow-xs'
                    : 'bg-surface-raised text-text-muted border-border hover:bg-surface hover:text-text'
                }`}
              >
                <span>{sec}</span>
                <span className={`text-[10px] px-1.5 py-0.2 rounded-full font-mono ${isFilterActive ? 'bg-primary-hover/30 text-primary-contrast' : 'bg-surface text-text-subtle'}`}>
                  {companiesBySector[sec]?.length || 0}
                </span>
              </button>
            )
          })}
        </div>

        {/* Filtered Company Pills Strip */}
        <div className="flex items-center space-x-1.5 overflow-x-auto text-xs py-0.5">
          {(selectedSectorFilter
            ? companiesBySector[selectedSectorFilter] || []
            : allRegistryCompanies
          ).map((comp) => {
            const isSelected = selectedCompany?.company_id === comp.company_id
            return (
              <button
                key={comp.company_id}
                onClick={() => handleSelectCompany(comp)}
                className={`px-2.5 py-1 text-xs rounded border transition-colors whitespace-nowrap flex items-center space-x-1.5 ${
                  isSelected
                    ? 'bg-primary text-primary-contrast border-primary font-medium shadow-sm'
                    : 'bg-surface-raised text-text-muted border-border hover:bg-surface hover:text-text'
                }`}
                title={comp.canonical_name}
              >
                <span className="truncate max-w-[150px]">{comp.canonical_name.replace(/ Limited$/, '')}</span>
                {comp.coverage_state === 'VERIFIED' && (
                  <span className="w-1.5 h-1.5 rounded-full bg-success shrink-0" title="Verified" />
                )}
                {comp.coverage_state === 'AUTO_EXTRACTED' && (
                  <span className="w-1.5 h-1.5 rounded-full bg-warning shrink-0" title="Auto-extracted" />
                )}
                {comp.coverage_state === 'NOT_INGESTED' && (
                  <span className="w-1.5 h-1.5 rounded-full bg-border shrink-0" title="Not Ingested" />
                )}
              </button>
            )
          })}
        </div>
      </div>

      {/* Honest No-Match Empty State (When search yields 0 results) */}
      {hasSearched && searchQuery.trim().length > 0 && searchResults.length === 0 && !isSearching && (
        <div className="p-8 max-w-2xl mx-auto my-8 bg-surface-raised border border-border rounded shadow-2xs text-center space-y-4">
          <div className="w-10 h-10 rounded-full bg-surface text-text-muted flex items-center justify-center mx-auto">
            <Search className="w-5 h-5" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-text">No Matching Company in Registry</h2>
            <p className="text-xs text-text-muted mt-1 max-w-md mx-auto">
              RegIntel covers companies that have SEBI offer documents in our registry. No match for &ldquo;{searchQuery}&rdquo;.
            </p>
          </div>
          <div className="pt-2 border-t border-border">
            <div className="text-[11px] font-semibold text-text uppercase tracking-wider mb-2">
              Browse RegIntel Registered Sectors
            </div>
            <div className="flex flex-wrap items-center justify-center gap-2">
              {sectorGroups.map((s) => (
                <button
                  key={s}
                  onClick={() => {
                    setSelectedSectorFilter(s)
                    setSearchQuery('')
                    setHasSearched(false)
                  }}
                  className="px-3 py-1 text-xs rounded border border-border bg-surface hover:bg-surface-raised text-primary font-medium hover:underline"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Selected Company Header Card */}
      {selectedCompany && (
        <div className="border-b border-border bg-surface px-6 py-3 flex items-center justify-between shadow-xs">
          <div className="flex items-center space-x-4">
            <div className="w-9 h-9 rounded bg-primary-soft text-primary flex items-center justify-center font-bold">
              <Building2 className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center space-x-2">
                <h1 className="text-sm font-semibold tracking-tight text-text">
                  {selectedCompany.canonical_name}
                </h1>
                <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-surface-raised border border-border text-text-muted">
                  CIN: {selectedCompany.cin || 'null'}
                </span>
                {selectedCompany.isin && (
                  <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-surface-raised border border-border text-text-muted">
                    ISIN: {selectedCompany.isin}
                  </span>
                )}
                {getCoverageBadge(selectedCompany.coverage_state)}
              </div>
              <div className="text-[11px] text-text-muted flex items-center space-x-3 mt-0.5">
                <span>Sector: <strong>{selectedCompany.sector_group || selectedCompany.sector || 'General'}</strong></span>
                <span>•</span>
                <span>{selectedCompany.filing_count || selectedCompany.covered_filings?.length || 0} Covered Regulatory Filings</span>
                {selectedCompany.coverage_state === 'VERIFIED' && selectedCompany.verification_date && (
                  <>
                    <span>•</span>
                    <span className="text-success font-medium">
                      Verified on {new Date(selectedCompany.verification_date).toLocaleDateString()}
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>

        </div>
      )}

      {/* Error Alert */}
      {dataError && (
        <div className="bg-danger-soft border-b border-danger/30 text-danger px-6 py-2 text-xs flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{dataError}</span>
          </div>
          <button onClick={() => setDataError(null)}>
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* AUTO_EXTRACTED Banner: Not Manually Reviewed */}
      {selectedCompany && selectedCompany.coverage_state === 'AUTO_EXTRACTED' && (
        <div className="bg-warning-soft border-b border-warning/30 px-6 py-2 text-xs flex items-center justify-between text-warning">
          <div className="flex items-center space-x-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span className="font-medium">
              Not manually reviewed: Facts extracted deterministically from SEBI filings. Review in progress.
            </span>
          </div>
          <a href="#review" className="text-xs font-semibold underline hover:text-warning-dark">
            Open Review Queue
          </a>
        </div>
      )}

      {/* NOT_INGESTED State Banner & Intake Request */}
      {selectedCompany && selectedCompany.coverage_state === 'NOT_INGESTED' && (
        <div className="p-12 max-w-xl mx-auto my-auto text-center bg-surface-raised border border-border rounded shadow-2xs space-y-4">
          <div className="w-12 h-12 rounded-full bg-surface text-text-muted flex items-center justify-center mx-auto">
            <Inbox className="w-6 h-6" />
          </div>
          <div>
            <h2 className="text-base font-bold text-text">Not Ingested Yet</h2>
            <p className="text-xs text-text-muted mt-1.5 leading-relaxed">
              <strong>{selectedCompany.canonical_name}</strong> is registered in the RegIntel {selectedCompany.sector_group || 'corporate'} sector, but its SEBI DRHP/RHP filing has not yet been processed by an administrator.
            </p>
          </div>

          <div className="pt-2">
            {requestStatus[selectedCompany.company_id] === 'requested' ? (
              <div className="p-3 rounded bg-success-soft border border-success/30 text-success text-xs font-medium flex items-center justify-center space-x-1.5">
                <CheckCircle2 className="w-4 h-4" />
                <span>Ingestion Requested. Administrator has been notified.</span>
              </div>
            ) : (
              <button
                onClick={() => handleRequestIngestion(selectedCompany.company_id)}
                disabled={requestStatus[selectedCompany.company_id] === 'loading'}
                className="px-5 py-2.5 rounded bg-primary text-primary-contrast text-xs font-semibold hover:bg-primary-hover transition-colors shadow-xs disabled:opacity-50 inline-flex items-center space-x-2"
              >
                <Inbox className="w-4 h-4" />
                <span>
                  {requestStatus[selectedCompany.company_id] === 'loading'
                    ? 'Recording Request...'
                    : 'Request Ingestion'}
                </span>
              </button>
            )}
          </div>
          <div className="text-[10px] text-text-subtle font-mono">
            CIN: {selectedCompany.cin || 'Pending verification'} • SEBI Offer Document Track
          </div>
        </div>
      )}

      {/* Main Workspace Layout (Cytoscape Graph + Accepted Facts Table) */}
      {selectedCompany && selectedCompany.coverage_state !== 'NOT_INGESTED' && (
        <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 overflow-hidden">
          {/* Left: Cytoscape Deterministic Graph (7 cols) */}
          <div className="lg:col-span-7 border-r border-border flex flex-col bg-surface relative overflow-hidden">
            <div className="border-b border-border bg-surface px-4 py-2 flex items-center justify-between text-xs">
              <div className="flex items-center space-x-2 text-text font-medium">
                <Share2 className="w-3.5 h-3.5 text-primary" />
                <span>Corporate Knowledge Graph</span>
                {graphCountLabel && (
                  <span
                    data-testid="graph-count"
                    className="text-[11px] font-mono text-text-muted"
                    title={graphCountLabel.title}
                  >
                    {graphCountLabel.text}
                  </span>
                )}
                {isLoadingFocus && (
                  <span className="text-[11px] text-text-muted">Loading connections…</span>
                )}
              </div>

              {/* Mode Toggle & Canvas Controls */}
              <div className="flex items-center space-x-2">
                <div className="flex items-center space-x-1 bg-surface-raised p-0.5 rounded border border-border">
                  <button
                    type="button"
                    onClick={() => handleSelectGraphMode('standard')}
                    className={`px-2 py-0.5 rounded text-[10px] font-medium transition-colors ${
                      graphMode === 'standard'
                        ? 'bg-primary text-primary-contrast font-semibold shadow-2xs'
                        : 'text-text-muted hover:text-text'
                    }`}
                    title="Owners, promoters and subsidiaries"
                  >
                    Standard View
                  </button>
                  <button
                    type="button"
                    onClick={() => handleSelectGraphMode('expert')}
                    className={`px-2 py-0.5 rounded text-[10px] font-medium transition-colors ${
                      graphMode === 'expert'
                        ? 'bg-primary text-primary-contrast font-semibold shadow-2xs'
                        : 'text-text-muted hover:text-text'
                    }`}
                    title="Adds investors, lenders and the statutory auditor"
                  >
                    Expert View
                  </button>
                </div>

                <div className="flex items-center space-x-1">
                <button
                  onClick={() => cyInstanceRef.current?.zoom(Math.min((cyInstanceRef.current?.zoom() || 1) * 1.25, 1.2))}
                  className="p-1 rounded hover:bg-surface-raised text-text-muted hover:text-text border border-border"
                  title="Zoom In"
                >
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => cyInstanceRef.current?.zoom(Math.max((cyInstanceRef.current?.zoom() || 1) * 0.8, 0.3))}
                  className="p-1 rounded hover:bg-surface-raised text-text-muted hover:text-text border border-border"
                  title="Zoom Out"
                >
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={() => {
                    cyInstanceRef.current?.fit(undefined, 50)
                    if ((cyInstanceRef.current?.zoom() || 1) > 1.2) {
                      cyInstanceRef.current?.zoom(1.0)
                      cyInstanceRef.current?.center()
                    }
                  }}
                  className="p-1 rounded hover:bg-surface-raised text-text-muted hover:text-text border border-border"
                  title="Fit to Screen"
                >
                  <Maximize2 className="w-3.5 h-3.5" />
                </button>
                <button
                  onClick={handleResetView}
                  className="px-2 py-1 rounded hover:bg-surface-raised text-text-muted hover:text-primary border border-border flex items-center space-x-1 text-[11px] font-medium"
                  title="Reset View"
                >
                  <RotateCcw className="w-3 h-3" />
                  <span>Reset</span>
                </button>
              </div>
            </div>
          </div>

            {/* Interactive Breadcrumb Focus Bar */}
            {focusStack.length > 0 && (
              <div
                data-testid="graph-breadcrumb"
                className="bg-surface-raised border-b border-border px-4 py-1.5 flex items-center space-x-2 text-xs shadow-2xs z-10"
              >
                <button
                  type="button"
                  onClick={() => truncateFocus(focusStack.length - 1)}
                  className="text-[10px] text-text-muted hover:text-text px-2 py-0.5 rounded border border-border bg-surface"
                >
                  ← Back
                </button>
                <span className="text-text-muted font-medium">Exploring:</span>
                <button
                  type="button"
                  onClick={() => truncateFocus(0)}
                  className="text-primary hover:underline font-medium truncate max-w-[160px]"
                >
                  {selectedCompany?.canonical_name}
                </button>
                {focusStack.map((node, idx) => (
                  <React.Fragment key={`${node.id}-${idx}`}>
                    <span className="text-text-muted">/</span>
                    {idx === focusStack.length - 1 ? (
                      <span className="font-semibold text-text truncate max-w-[200px]">{node.label}</span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => truncateFocus(idx + 1)}
                        className="text-primary hover:underline font-medium truncate max-w-[160px]"
                      >
                        {node.label}
                      </button>
                    )}
                  </React.Fragment>
                ))}
              </div>
            )}

            {/* Cytoscape Container */}
            <div className="flex-1 w-full h-full relative overflow-hidden">
              <div
                ref={cyContainerRef}
                className="w-full h-full relative"
                style={{
                  backgroundColor: (resolvedTheme === 'dark' ? darkTokens : lightTokens).graph.canvasBg,
                  backgroundImage: `radial-gradient(${(resolvedTheme === 'dark' ? darkTokens : lightTokens).graph.canvasDot} 1.2px, transparent 1.2px)`,
                  backgroundSize: '24px 24px',
                }}
              />

              {/* Loading / empty states (the previous company's graph is never shown meanwhile) */}
              {!focusedNode && isLoadingData && (
                <div
                  data-testid="graph-loading"
                  className="absolute inset-0 flex items-center justify-center text-xs text-text-muted pointer-events-none"
                >
                  Loading relationship network...
                </div>
              )}
              {!focusedNode && !isLoadingData && !dataError && selectedCompany && graphFor === selectedCompany.company_id &&
                (visibleGraph?.nodes.filter((n) => !n.isExpander).length ?? 0) <= 1 && (
                  <div
                    data-testid="graph-empty"
                    className="absolute inset-0 flex items-center justify-center pointer-events-none"
                  >
                    <div className="max-w-sm text-center text-xs text-text-muted bg-surface/90 border border-border rounded px-4 py-3">
                      {(displayGraph?.edges?.length ?? 0) > 0 && graphMode === 'standard'
                        ? 'No ownership or management links recorded yet. Switch to Expert view to see auditors and lenders.'
                        : 'No relationships recorded yet for this company. Figures from its filings are listed in the facts panel.'}
                    </div>
                  </div>
                )}

              {/* Floating Tooltip */}
              {tooltip && (
                <div
                  className="absolute z-40 bg-surface-raised text-text border border-border text-[11px] rounded px-2.5 py-1.5 shadow-md pointer-events-none -translate-x-1/2 -translate-y-full whitespace-nowrap animate-in fade-in duration-100"
                  style={{ left: `${tooltip.x}px`, top: `${tooltip.y}px` }}
                >
                  <div className="font-semibold">{tooltip.label}</div>
                  {tooltip.type && (
                    <div className="text-[10px] text-border font-mono">{tooltip.type}</div>
                  )}
                  {tooltip.cin && (
                    <div className="text-[10px] text-border font-mono">CIN: {tooltip.cin}</div>
                  )}
                </div>
              )}

              {/* Dynamic Legend */}
              <div className="absolute bottom-3 left-3 bg-surface-raised/95 backdrop-blur-xs border border-border rounded px-3 py-1.5 text-[10px] text-text-muted shadow-xs flex items-center space-x-3 pointer-events-none">
                {presentTypes.hasPerson && (
                  <span className="flex items-center space-x-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" />
                    <span className="font-medium text-text">Key Person</span>
                  </span>
                )}
                {presentTypes.hasPrimary && (
                  <span className="flex items-center space-x-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-indigo-500 inline-block" />
                    <span className="font-medium text-text">Primary Entity</span>
                  </span>
                )}
                {presentTypes.hasCompany && (
                  <span className="flex items-center space-x-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-purple-500 inline-block" />
                    <span className="font-medium text-text">Related Company</span>
                  </span>
                )}
                {presentTypes.hasOrg && (
                  <span className="flex items-center space-x-1.5">
                    <span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" />
                    <span className="font-medium text-text">Auditor / Lender</span>
                  </span>
                )}
                <span className="text-primary font-medium pl-1">
                  💡 Click a company or person to explore its connections · Click a line for evidence
                </span>
              </div>
            </div>
          </div>

          {/* Right: Accepted Facts & Metrics (5 cols) */}
          <div className="lg:col-span-5 flex flex-col bg-surface overflow-hidden">
            <div className="border-b border-border bg-surface px-4 py-2 flex items-center justify-between text-xs">
              <div className="flex items-center space-x-2 text-text font-medium">
                <FileCheck className="w-3.5 h-3.5 text-success" />
                <span>Accepted Regulatory Facts</span>
                <span className="px-1.5 py-0.2 rounded-full bg-success-soft text-success font-semibold text-[10px]">
                  {facts.length}
                </span>
              </div>
              <span className="text-[11px] text-text-muted font-medium">Accepted facts only</span>
            </div>

            <div className="flex-1 overflow-y-auto divide-y divide-border">
              {isLoadingData ? (
                <div className="p-8 text-center text-xs text-text-muted">Loading accepted facts...</div>
              ) : facts.length === 0 ? (
                <div className="p-8 text-center text-xs text-text-muted">
                  No accepted facts registered for this company yet.
                </div>
              ) : (
                facts.map((fact) => (
                  <div
                    key={fact.fact_id}
                    className="p-3.5 hover:bg-surface-raised transition-colors space-y-2 text-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <span className="font-semibold text-text tracking-tight">
                        {fact.relation.replace(/_/g, ' ')}
                      </span>
                      <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-success-soft text-success font-medium">
                        ACCEPTED
                      </span>
                    </div>

                    {/* Fact Value / Target */}
                    <div className="text-text">
                      {fact.value_numeric !== null && fact.value_numeric !== undefined ? (
                        <span className="font-mono text-sm font-bold text-primary">
                          ₹ {Number(fact.value_numeric).toLocaleString('en-IN')}{' '}
                          <span className="text-xs font-normal text-text-muted">{fact.unit}</span>
                        </span>
                      ) : (
                        <div className="flex flex-col space-y-1.5 py-1">
                          <div className="text-xs flex items-center flex-wrap gap-1.5 font-medium">
                            <span className="px-2 py-0.5 rounded bg-surface border border-border font-semibold text-text">
                              {fact.subject}
                            </span>
                            <span className="px-1.5 py-0.5 rounded text-[10px] font-mono bg-primary-soft text-primary font-bold tracking-wide">
                              {fact.relation}
                            </span>
                            <span className="px-2 py-0.5 rounded bg-surface border border-border font-semibold text-text">
                              {fact.object || 'N/A'}
                            </span>
                          </div>
                          {(fact.subject_mention || fact.object_mention) && (
                            <div className="text-[10px] text-text-muted font-mono flex items-center space-x-1 pl-0.5">
                              <span className="text-text-subtle font-sans">Evidence mentions:</span>
                              <span className="italic">&ldquo;{fact.subject_mention || fact.subject}&rdquo;</span>
                              <span className="text-primary font-bold">&rarr;</span>
                              <span className="italic">&ldquo;{fact.object_mention || fact.object}&rdquo;</span>
                            </div>
                          )}
                        </div>
                      )}
                    </div>

                    {/* Context & Provenance */}
                    <div className="flex items-center justify-between text-[11px] text-text-muted pt-1">
                      <div className="flex items-center space-x-2">
                        <span className="px-1.5 py-0.5 rounded bg-surface border border-border">
                          {fact.period || 'General'}
                        </span>
                        {fact.basis && (
                          <span className="capitalize text-text-subtle font-mono text-[10px]">
                            ({fact.basis})
                          </span>
                        )}
                        <a
                          href={`/terms?term=${encodeURIComponent(fact.relation)}&company_id=${encodeURIComponent(selectedCompany?.company_id || '')}&period=${encodeURIComponent(fact.period || '')}&evidence_id=${encodeURIComponent(fact.evidence_ids?.[0] || '')}`}
                          className="text-text-subtle hover:text-primary hover:underline flex items-center space-x-1 font-medium font-mono text-[10px]"
                          title="Explain definition and worked example in chat"
                        >
                          <span>Explain in Chat &rarr;</span>
                        </a>
                      </div>

                      {fact.evidence_ids && fact.evidence_ids.length > 0 && (
                        <button
                          onClick={() => handleOpenEvidence(fact.evidence_ids[0])}
                          className="text-primary hover:underline flex items-center space-x-1 font-medium"
                        >
                          <FileText className="w-3 h-3" />
                          <span>Inspect Evidence</span>
                          <ChevronRight className="w-3 h-3" />
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}

      {/* Slide-over Evidence Drawer */}
      {selectedEvidenceId && (
        <div className="fixed inset-y-0 right-0 w-full max-w-md bg-surface-raised border-l border-border shadow-2xl z-50 flex flex-col animate-in slide-in-from-right duration-200">
          <div className="border-b border-border bg-surface px-4 py-3 flex items-center justify-between">
            <div className="flex items-center space-x-2">
              <FileText className="w-4 h-4 text-primary" />
              <span className="font-semibold text-xs text-text">Grounded Regulatory Evidence</span>
            </div>
            <button
              onClick={() => setSelectedEvidenceId(null)}
              className="p-1 rounded hover:bg-surface text-text-muted hover:text-text"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-5 space-y-4 text-xs">
            {evidenceLoading ? (
              <div className="py-12 text-center text-text-muted">Loading evidence passage...</div>
            ) : evidenceError ? (
              <div className="p-3 rounded bg-danger-soft text-danger border border-danger/30">
                {evidenceError}
              </div>
            ) : evidenceDetail ? (
              <>
                <div>
                  <label className="text-[10px] uppercase font-semibold text-text-muted block mb-1">
                    Document Source
                  </label>
                  <div className="font-semibold text-text">
                    {evidenceDetail.document_title || 'SEBI Regulatory Filing'}
                  </div>
                  <div className="text-[11px] text-text-muted font-mono mt-0.5">
                    Version: {evidenceDetail.version_label || evidenceDetail.version_id} • Page {evidenceDetail.page}
                  </div>
                </div>

                {evidenceDetail.section_path && (
                  <div>
                    <label className="text-[10px] uppercase font-semibold text-text-muted block mb-1">
                      Section Hierarchy
                    </label>
                    <div className="p-2 rounded bg-surface border border-border font-mono text-[11px] text-text">
                      {evidenceDetail.section_path}
                    </div>
                  </div>
                )}

                <div>
                  <label className="text-[10px] uppercase font-semibold text-text-muted block mb-1">
                    Verbatim Document Passage
                  </label>
                  <div className="p-3 rounded bg-primary-soft/30 border border-primary/20 text-text leading-relaxed font-sans italic">
                    &ldquo;{evidenceDetail.quote}&rdquo;
                  </div>
                </div>

                <div className="flex items-center space-x-1.5 text-[11px] text-text-muted">
                  <CheckCircle2 className="w-3.5 h-3.5 text-success flex-shrink-0" />
                  <span>Verified Document Disclosure Coordinates (Reconciled)</span>
                </div>

                {/* Embedded Document Page Scan Preview */}
                <div className="border border-border rounded overflow-hidden bg-surface-raised">
                  <div className="px-3 py-1.5 bg-surface border-b border-border text-[10px] font-mono text-text-muted flex items-center justify-between">
                    <span className="font-semibold text-text">SEBI Regulatory Document Page Scan</span>
                    <span className="text-primary font-bold">Page {evidenceDetail.page}</span>
                  </div>
                  <div className="p-2 max-h-64 overflow-y-auto flex justify-center bg-black/5 dark:bg-black/20">
                    <img
                      src={`http://127.0.0.1:8000/v1/evidence/${encodeURIComponent(evidenceDetail.evidence_id)}/page-image`}
                      alt={`Filing page ${evidenceDetail.page} scan`}
                      className="rounded border border-border shadow-2xs max-w-full object-contain"
                      onError={(e) => {
                        const parent = (e.target as HTMLElement).parentElement?.parentElement;
                        if (parent) parent.style.display = 'none';
                      }}
                    />
                  </div>
                </div>

                {/* PDF Viewer Action */}
                <div className="pt-2">
                  <a
                    href={`http://127.0.0.1:8000/v1/filings/${encodeURIComponent(evidenceDetail.version_id)}/pdf#page=${evidenceDetail.page}`}
                    target="_blank"
                    rel="noreferrer"
                    className="w-full py-2.5 px-3 rounded bg-primary text-primary-contrast hover:bg-primary-hover transition-colors flex items-center justify-center space-x-1.5 font-medium shadow-xs text-xs"
                  >
                    <span>Open Source PDF (Page {evidenceDetail.page})</span>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </a>
                </div>
              </>
            ) : null}
          </div>
        </div>
      )}
    </div>
  )
}
export default CompanyPage

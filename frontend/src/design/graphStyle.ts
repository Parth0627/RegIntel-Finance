/**
 * RegIntel Finance - Cytoscape Knowledge Graph Style & Deterministic Layered Layout
 * Strictly adheres to Part A7 (Frontend Design Language) and Part B Rule 11.
 * 
 * Card-based visual architecture:
 * 1. Rich Node Cards rendered via high-resolution SVG background images:
 *    - KEY PERSON: Emerald green border, person icon, Promoter & Executive role
 *    - PRIMARY ENTITY: Indigo glowing border, building icon, corporate CIN
 *    - RELATED COMPANY: Purple border, stack icon, Subsidiary / SPV classification
 *    - INSTITUTIONAL INVESTOR / AUDITOR / LENDER: Styled badges with roles
 * 2. Dark Canvas with subtle dot grid (24px spacing)
 * 3. Straight connector edges with arrowheads & dark pill labels (never obscured)
 * 4. Deterministic layered top-to-bottom hierarchy
 */

import { lightTokens, darkTokens } from './tokens';

export interface LayoutPosition {
  x: number;
  y: number;
}

export interface GraphNodePayload {
  id: string;
  label: string;
  type?: string;
  cin?: string | null;
  isin?: string | null;
  isRoot?: boolean;
  isExpander?: boolean;
  relationType?: string;
  role?: string;
  categoryBadge?: string;
  hiddenCount?: number;
  hiddenNodes?: GraphNodePayload[];
  hiddenEdges?: GraphEdgePayload[];
  svgImage?: string;
}

/** Node card size in graph units (UI-2c: larger cards, labels 13–16 px at zoom 1). */
export const NODE_CARD_WIDTH = 320;
export const NODE_CARD_HEIGHT = 96;

export interface GraphEdgePayload {
  id: string;
  source: string;
  target: string;
  relation_type: string;
  label?: string;
  evidence_ids?: string[];
  document_version_id?: string | null;
  /** All relation types when parallel edges were merged into this one */
  relation_types?: string[];
}

/**
 * Merges parallel edges (same source and target) into one edge with a combined label, for
 * example "Promoter of" + "CEO of" becomes "Promoter / CEO of". Evidence ids are kept together.
 */
export function mergeParallelEdges(edges: GraphEdgePayload[]): GraphEdgePayload[] {
  const groups = new Map<string, GraphEdgePayload[]>();
  for (const e of edges) {
    const k = `${e.source}|${e.target}`;
    const g = groups.get(k);
    if (g) g.push(e);
    else groups.set(k, [e]);
  }
  const out: GraphEdgePayload[] = [];
  for (const g of groups.values()) {
    if (g.length === 1) {
      out.push(g[0]);
      continue;
    }
    const labels = [...new Set(g.map((e) => e.label || toSentenceCase(e.relation_type)))];
    const allOf = labels.every((l) => / of$/i.test(l));
    const label = allOf
      ? labels.map((l, i) => (i === labels.length - 1 ? l : l.replace(/ of$/i, ''))).join(' / ')
      : labels.join(' / ');
    out.push({
      ...g[0],
      label,
      relation_types: g.map((e) => e.relation_type),
      evidence_ids: [...new Set(g.flatMap((e) => e.evidence_ids || []))],
    });
  }
  return out;
}

/**
 * Formats relations from SCREAMING_SNAKE_CASE to clean Sentence case.
 * e.g., 'PROMOTER_OF' -> 'Promoter of', 'SUBSIDIARY_OF' -> 'Subsidiary of'
 */
export function toSentenceCase(rel: string): string {
  if (!rel) return '';
  const cleaned = rel.replace(/_/g, ' ').toLowerCase();
  const sentence = cleaned.charAt(0).toUpperCase() + cleaned.slice(1);
  // Keep well-known role acronyms in capitals (CEO of, CFO of, KMP)
  return sentence.replace(/\b(ceo|cfo|coo|cto|md|kmp|llp)\b/gi, (m) => m.toUpperCase());
}

/**
 * Determines node category badge, icon, and role based on entity attributes and incident relations.
 */
export function determineNodeCardMeta(
  node: GraphNodePayload,
  incidentEdges: GraphEdgePayload[],
  rootId: string,
  theme: 'light' | 'dark' = 'dark'
): {
  badge: string;
  role: string;
  borderColor: string;
  badgeColor: string;
} {
  const g = theme === 'dark' ? darkTokens.graph : lightTokens.graph;

  if (node.isRoot || node.id === rootId) {
    return {
      badge: 'PRIMARY ENTITY',
      role: node.cin ? `CIN: ${node.cin}` : 'SEBI Reporting Entity',
      borderColor: g.primaryBorder,
      badgeColor: g.primaryBadge,
    };
  }

  if (node.isExpander) {
    return {
      badge: 'MORE ENTITIES',
      role: 'Click to expand all',
      borderColor: g.expanderBorder,
      badgeColor: g.expanderBadge,
    };
  }

  // Check incident relations with root
  const toRoot = incidentEdges.find((e) => e.source === node.id && e.target === rootId);
  const fromRoot = incidentEdges.find((e) => e.target === node.id && e.source === rootId);
  const rel = (toRoot ? toRoot.relation_type : fromRoot ? fromRoot.relation_type : node.relationType || '').toUpperCase();

  // Management roles come from the signature block of the financial statements
  const managementRole: Record<string, string> = {
    CEO_OF: 'CEO / Managing Director',
    CFO_OF: 'Chief Financial Officer',
    COMPANY_SECRETARY_OF: 'Company Secretary',
  };
  if (rel in managementRole) {
    return {
      badge: 'KEY PERSON',
      role: node.role || managementRole[rel],
      borderColor: g.personBorder,
      badgeColor: g.personBadge,
    };
  }

  if (rel === 'PROMOTER_OF' || node.type === 'PERSON') {
    return {
      badge: 'KEY PERSON',
      role: node.role || (rel === 'PROMOTER_OF' ? 'Promoter' : 'Person'),
      borderColor: g.personBorder,
      badgeColor: g.personBadge,
    };
  }

  if (rel === 'SUBSIDIARY_OF') {
    return {
      badge: 'RELATED COMPANY',
      role: node.role || 'Wholly Owned Subsidiary',
      borderColor: g.subsidiaryBorder,
      badgeColor: g.subsidiaryBadge,
    };
  }

  if (rel === 'OWNS') {
    return {
      badge: 'INVESTOR',
      role: node.role || 'Anchor Institutional Investor',
      borderColor: g.investorBorder,
      badgeColor: g.investorBadge,
    };
  }

  if (rel === 'AUDITS') {
    return {
      badge: 'STATUTORY AUDITOR',
      role: node.role || 'Statutory Auditor',
      borderColor: g.auditorBorder,
      badgeColor: g.auditorBadge,
    };
  }

  if (rel === 'LENDS_TO') {
    return {
      badge: 'LENDER',
      role: node.role || 'Consortium Banker',
      borderColor: g.lenderBorder,
      badgeColor: g.lenderBadge,
    };
  }

  return {
    badge: 'RELATED ENTITY',
    role: node.role || (node.cin ? `CIN: ${node.cin}` : 'Ecosystem Partner'),
    borderColor: g.defaultBorder,
    badgeColor: g.defaultBadge,
  };
}

/**
 * Generates an SVG Data URI card for Cytoscape node rendering.
 * Pixel-perfect match for reference modern design (rounded border, top category badge, bold title, subtitle).
 */
export function generateNodeCardSvg(
  label: string,
  badge: string,
  role: string,
  borderColor: string,
  badgeColor: string,
  isRoot: boolean,
  isDark: boolean = true
): string {
  const g = isDark ? darkTokens.graph : lightTokens.graph;
  const width = NODE_CARD_WIDTH;
  const height = NODE_CARD_HEIGHT;
  const bgColor = isRoot ? g.cardBgRoot : g.cardBg;
  const textColor = g.cardText;
  const subtextColor = g.cardSubtext;
  const strokeWidth = isRoot ? 2.5 : 1.5;

  // Escape XML characters
  const cleanLabel = (label || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
  const cleanBadge = (badge || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
  const cleanRole = (role || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  // Truncate long text on a word-safe character budget; the clip path is the final guard
  const clip = (t: string, max: number) => (t.length > max ? t.substring(0, max - 1).trimEnd() + '…' : t);
  const displayLabel = clip(cleanLabel, 32);
  const displayRole = clip(cleanRole, 40);
  const font = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif";

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
    <defs><clipPath id="c"><rect x="16" y="0" width="${width - 32}" height="${height}" /></clipPath></defs>
    <rect x="2" y="2" width="${width - 4}" height="${height - 4}" rx="18" fill="${bgColor}" stroke="${borderColor}" stroke-width="${strokeWidth}" />
    <g clip-path="url(#c)">
      <text x="18" y="27" fill="${badgeColor}" font-size="13" font-weight="600" font-family="${font}" letter-spacing="0.4">${cleanBadge}</text>
      <text x="18" y="54" fill="${textColor}" font-size="16" font-weight="700" font-family="${font}">${displayLabel}</text>
      <text x="18" y="78" fill="${subtextColor}" font-size="13" font-weight="400" font-family="${font}">${displayRole}</text>
    </g>
  </svg>`;

  return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
}

/**
 * Classifies relation into hierarchy rank:
 * - 'TOP': Promoters, individual promoters, corporate owners/parents pointing to root
 * - 'BOTTOM': Subsidiaries, step-down subsidiaries, companies owned by root
 * - 'SIDE': Operational and institutional relations (Suppliers, Auditors, Lenders, Customers)
 */
export function classifyRelationRank(
  relationType: string,
  _sourceId: string,
  targetId: string,
  rootId: string
): 'TOP' | 'BOTTOM' | 'SIDE' {
  const relUpper = relationType.toUpperCase();

  if (relUpper === 'PROMOTER_OF' || relUpper === 'KEY_MANAGEMENT_OF') {
    return targetId === rootId ? 'TOP' : 'BOTTOM';
  }

  if (relUpper === 'SUBSIDIARY_OF') {
    return targetId === rootId ? 'BOTTOM' : 'TOP';
  }

  if (relUpper === 'OWNS') {
    return targetId === rootId ? 'TOP' : 'BOTTOM';
  }

  return 'SIDE';
}

/**
 * Computes deterministic layered coordinates for Cytoscape elements.
 * Guaranteed 100% deterministic: identical elements yield identical (x, y) coordinates.
 */
export function computeDeterministicPositions(
  nodes: GraphNodePayload[],
  edges: GraphEdgePayload[],
  rootId: string
): Record<string, LayoutPosition> {
  const positions: Record<string, LayoutPosition> = {};

  const topNodes: GraphNodePayload[] = [];
  const bottomNodes: GraphNodePayload[] = [];
  const sideNodes: GraphNodePayload[] = [];
  const otherNodes: GraphNodePayload[] = [];

  // 1. Partition non-root nodes by rank classification
  for (const node of nodes) {
    if (node.id === rootId || node.isRoot) {
      continue;
    }

    const incidentEdges = edges.filter(
      (e) => (e.source === node.id && e.target === rootId) || (e.target === node.id && e.source === rootId)
    );

    if (incidentEdges.length > 0) {
      const primaryEdge = incidentEdges[0];
      const rank = classifyRelationRank(
        primaryEdge.relation_type,
        primaryEdge.source,
        primaryEdge.target,
        rootId
      );
      if (rank === 'TOP') {
        topNodes.push(node);
      } else if (rank === 'BOTTOM') {
        bottomNodes.push(node);
      } else {
        sideNodes.push(node);
      }
    } else {
      otherNodes.push(node);
    }
  }

  // 2. Deterministic sorting: sort nodes alphabetically by label, then id
  const sortFn = (a: GraphNodePayload, b: GraphNodePayload) => {
    const cmp = (a.label || '').localeCompare(b.label || '');
    return cmp !== 0 ? cmp : a.id.localeCompare(b.id);
  };

  topNodes.sort(sortFn);
  bottomNodes.sort(sortFn);
  sideNodes.sort(sortFn);
  otherNodes.sort(sortFn);

  // 3. Layout geometry specifications (scaled for 290px card width)
  const HORIZONTAL_SPACING = NODE_CARD_WIDTH + 70;
  const RANK_Y_SPACING = 240;
  const SIDE_OFFSET_X = NODE_CARD_WIDTH + 140;
  const SIDE_Y_SPACING = NODE_CARD_HEIGHT + 34;

  // Root company placed at center (0, 0)
  positions[rootId] = { x: 0, y: 0 };

  // Place Top Rank (Promoters / Owners) at y = -RANK_Y_SPACING
  const topCount = topNodes.length;
  topNodes.forEach((node, idx) => {
    const x = (idx - (topCount - 1) / 2) * HORIZONTAL_SPACING;
    positions[node.id] = { x, y: -RANK_Y_SPACING };
  });

  // Place Bottom Rank (Subsidiaries / Investees) at y = +RANK_Y_SPACING
  const bottomCount = bottomNodes.length;
  bottomNodes.forEach((node, idx) => {
    const x = (idx - (bottomCount - 1) / 2) * HORIZONTAL_SPACING;
    positions[node.id] = { x, y: RANK_Y_SPACING };
  });

  // Place Side Rank (Suppliers, Auditors, Lenders)
  const sideCount = sideNodes.length;
  sideNodes.forEach((node, idx) => {
    const y = (idx - (sideCount - 1) / 2) * SIDE_Y_SPACING;
    const maxTopX = topCount > 0 ? ((topCount - 1) / 2) * HORIZONTAL_SPACING : 0;
    const maxBottomX = bottomCount > 0 ? ((bottomCount - 1) / 2) * HORIZONTAL_SPACING : 0;
    const x = Math.max(SIDE_OFFSET_X, maxTopX + NODE_CARD_WIDTH + 60, maxBottomX + NODE_CARD_WIDTH + 60);
    positions[node.id] = { x, y };
  });

  // Place 2-hop / other nodes systematically
  const otherCount = otherNodes.length;
  otherNodes.forEach((node, idx) => {
    const parentEdge = edges.find((e) => e.source === node.id || e.target === node.id);
    const parentId = parentEdge ? (parentEdge.source === node.id ? parentEdge.target : parentEdge.source) : null;
    const parentPos = parentId && positions[parentId] ? positions[parentId] : { x: 0, y: 0 };

    if (parentPos.y < 0) {
      positions[node.id] = {
        x: parentPos.x + (idx % 2 === 0 ? -(NODE_CARD_WIDTH / 2 + 30) : NODE_CARD_WIDTH / 2 + 30),
        y: parentPos.y - RANK_Y_SPACING * 0.9,
      };
    } else if (parentPos.y > 0) {
      positions[node.id] = {
        x: parentPos.x + (idx % 2 === 0 ? -(NODE_CARD_WIDTH / 2 + 30) : NODE_CARD_WIDTH / 2 + 30),
        y: parentPos.y + RANK_Y_SPACING * 0.9,
      };
    } else {
      const y = (idx - (otherCount - 1) / 2) * SIDE_Y_SPACING;
      positions[node.id] = { x: -SIDE_OFFSET_X, y };
    }
  });

  return positions;
}

/**
 * Collapses neighbor sets beyond 8 nodes per relation type into a '+N more' expander node.
 */
export function clusterLargeNeighborSets(
  nodes: GraphNodePayload[],
  edges: GraphEdgePayload[],
  rootId: string,
  maxNeighbors: number = 8,
  expandedRelations: Set<string> = new Set()
): { nodes: GraphNodePayload[]; edges: GraphEdgePayload[] } {
  const relationGroups: Record<string, { nodes: GraphNodePayload[]; edges: GraphEdgePayload[] }> = {};

  for (const edge of edges) {
    const isRootSource = edge.source === rootId;
    const isRootTarget = edge.target === rootId;
    if (!isRootSource && !isRootTarget) continue;

    const neighborId = isRootSource ? edge.target : edge.source;
    const neighborNode = nodes.find((n) => n.id === neighborId);
    if (!neighborNode) continue;

    const relKey = edge.relation_type.toUpperCase();
    if (!relationGroups[relKey]) {
      relationGroups[relKey] = { nodes: [], edges: [] };
    }
    if (!relationGroups[relKey].nodes.some((n) => n.id === neighborNode.id)) {
      relationGroups[relKey].nodes.push(neighborNode);
      relationGroups[relKey].edges.push(edge);
    }
  }

  const nodesToExclude = new Set<string>();
  const edgesToExclude = new Set<string>();
  const syntheticNodes: GraphNodePayload[] = [];
  const syntheticEdges: GraphEdgePayload[] = [];

  for (const [relKey, group] of Object.entries(relationGroups)) {
    if (group.nodes.length > maxNeighbors && !expandedRelations.has(relKey)) {
      group.nodes.sort((a, b) => a.label.localeCompare(b.label));

      const hidden = group.nodes.slice(maxNeighbors);
      const hiddenEdges = group.edges.filter((e) =>
        hidden.some((h) => h.id === e.source || h.id === e.target)
      );

      hidden.forEach((n) => nodesToExclude.add(n.id));
      hiddenEdges.forEach((e) => edgesToExclude.add(e.id));

      const expanderId = `expander_${relKey.toLowerCase()}`;
      const expanderNode: GraphNodePayload = {
        id: expanderId,
        label: `+${hidden.length} more ${toSentenceCase(relKey)}`,
        isExpander: true,
        relationType: relKey,
        hiddenCount: hidden.length,
        hiddenNodes: hidden,
        hiddenEdges,
      };

      const expanderEdge: GraphEdgePayload = {
        id: `edge_${expanderId}`,
        source: rootId,
        target: expanderId,
        relation_type: relKey,
        label: toSentenceCase(relKey),
        evidence_ids: [],
      };

      syntheticNodes.push(expanderNode);
      syntheticEdges.push(expanderEdge);
    }
  }

  const resultNodes = [
    ...nodes.filter((n) => !nodesToExclude.has(n.id)),
    ...syntheticNodes,
  ];
  const resultEdges = [
    ...edges.filter((e) => !edgesToExclude.has(e.id)),
    ...syntheticEdges,
  ];

  return { nodes: resultNodes, edges: resultEdges };
}

/**
 * Returns Cytoscape Stylesheet strictly formatted for the modern card architecture.
 */
export function getCytoscapeStylesheet(theme: 'light' | 'dark' = 'dark'): any[] {
  const g = theme === 'dark' ? darkTokens.graph : lightTokens.graph;

  return [
    // 1. Base Node Card (290x86px, using SVG vector background image)
    {
      selector: 'node',
      style: {
        width: NODE_CARD_WIDTH,
        height: NODE_CARD_HEIGHT,
        shape: 'roundrectangle',
        'background-image': 'data(svgImage)',
        'background-fit': 'contain',
        'background-clip': 'none',
        'background-opacity': 0,
        'border-width': 0,
        'overlay-opacity': 0,
        label: '', // Label is drawn inside SVG vector card
        'transition-property': 'opacity',
        'transition-duration': '0.15s',
      },
    },

    // 2. Edge Styles: Thin straight lines with triangle arrowheads & dark pill labels
    {
      selector: 'edge',
      style: {
        label: 'data(label)',
        width: 1.8,
        'line-color': g.edgeLine,
        'curve-style': 'straight',
        'target-arrow-shape': 'triangle',
        'target-arrow-color': g.edgeArrow,
        'arrow-scale': 0.85,
        'edge-text-rotation': 'none',
        'font-family': 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif',
        'font-size': '13px',
        'text-wrap': 'ellipsis',
        'text-max-width': '220px',
        'font-weight': 600,
        color: g.edgeText,
        // Opaque pill background with border: line NEVER passes through text
        'text-background-opacity': 1,
        'text-background-color': g.edgePill,
        'text-background-padding': '6px',
        'text-background-shape': 'roundrectangle',
        'text-border-color': g.edgeBorder,
        'text-border-width': 1,
        'text-border-opacity': 1,
        'transition-property': 'line-color, target-arrow-color, width, opacity',
        'transition-duration': '0.15s',
      },
    },

    // 3. Interactive State: Hover Highlights
    {
      selector: 'node.highlighted',
      style: {
        opacity: 1,
      },
    },
    {
      selector: 'edge.highlighted',
      style: {
        width: 2.5,
        'line-color': g.edgeHighlight,
        'target-arrow-color': g.edgeHighlight,
        color: g.edgeHighlightText,
        opacity: 1,
      },
    },

    // 4. Interactive State: Dimming for unrelated elements
    {
      selector: 'node.dimmed',
      style: {
        opacity: 0.2,
      },
    },
    {
      selector: 'edge.dimmed',
      style: {
        opacity: 0.12,
      },
    },

    // 5. Interactive State: Selected Node
    {
      selector: 'node.selected',
      style: {
        opacity: 1,
      },
    },
  ];
}

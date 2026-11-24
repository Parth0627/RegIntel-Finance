/**
 * Feature flag definitions and roadmap module statuses for RegIntel Finance.
 * Drives public and customer navigation tabs.
 */

export interface ProductModule {
  id: string;
  title: string;
  path: string;
  status: 'live' | 'in_development' | 'planned';
  description: string;
}

export const PRODUCT_MODULES: ProductModule[] = [
  {
    id: 'markets',
    title: 'Markets Overview',
    path: '/markets',
    status: 'live',
    description: 'Indian equity indices, sector median performance, and liquidity-screened movers.',
  },
  {
    id: 'intelligence',
    title: 'Company Intelligence',
    path: '/intelligence',
    status: 'live',
    description: 'Corporate knowledge graph, SEBI filing facts, and grounded evidence.',
  },
  {
    id: 'compare',
    title: 'Compare & Ask',
    path: '/compare',
    status: 'live',
    description: 'Cross-entity metric comparisons and natural language regulatory Q&A.',
  },
  {
    id: 'terms',
    title: 'Financial Terms',
    path: '/terms',
    status: 'live',
    description: 'Interactive statutory glossary and financial definition explorer.',
  },
  {
    id: 'portfolio',
    title: 'Practice Portfolio',
    path: '/portfolio',
    status: 'live',
    description: 'Simulated tracking portfolio and disclosure alerts.',
  },
];


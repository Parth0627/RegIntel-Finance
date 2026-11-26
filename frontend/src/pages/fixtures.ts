/**
 * Test fixtures for automated Playwright screenshot and determinism tests.
 * Provides deterministic 3-node, 10-node, 40-node, multi-level (2_hops) and Aadhar-like graph data.
 */

import { CompanySearchItem, FactItemResponse, GraphSubgraphResponse } from '../api/client';

export interface GraphFixture {
  company: CompanySearchItem;
  graph: GraphSubgraphResponse;
  facts: FactItemResponse[];
}

export const MOCK_FIXTURES: Record<string, GraphFixture> = {
  // 1. Three nodes fixture (Premier Energies baseline: 1 promoter top, root middle, 1 subsidiary bottom)
  '3_nodes': {
    company: {
      company_id: 'comp_premier_02',
      canonical_name: 'Premier Energies Limited',
      cin: 'U40106TG1995PLC019749',
      isin: 'INE248U01012',
      sector: 'Renewable Energy (Solar Cells & Modules)',
      aliases: ['Premier Energies'],
      covered_filings: [],
    },
    graph: {
      nodes: [
        {
          data: {
            id: 'comp_premier_02',
            label: 'Premier Energies Limited',
            entity_type: 'COMPANY',
            cin: 'U40106TG1995PLC019749',
          },
        },
        {
          data: {
            id: 'ent_saluja_01',
            label: 'Surender Pal Singh Saluja',
            entity_type: 'PERSON',
          },
        },
        {
          data: {
            id: 'ent_premier_pv_02',
            label: 'Premier Energies Photovoltaic Private Limited',
            entity_type: 'COMPANY',
          },
        },
      ],
      edges: [
        {
          data: {
            id: 'edge_saluja_promoter',
            source: 'ent_saluja_01',
            target: 'comp_premier_02',
            relation_type: 'PROMOTER_OF',
            label: 'Promoter of',
            evidence_ids: ['ev_saluja_01'],
          },
        },
        {
          data: {
            id: 'edge_pv_subsidiary',
            source: 'ent_premier_pv_02',
            target: 'comp_premier_02',
            relation_type: 'SUBSIDIARY_OF',
            label: 'Subsidiary of',
            evidence_ids: ['ev_pv_01'],
          },
        },
      ],
      truncated: false,
      node_count: 3,
      edge_count: 2,
      is_stale: false,
    },
    facts: [
      {
        fact_id: 'fact_saluja_promoter',
        subject: 'Surender Pal Singh Saluja',
        subject_mention: 'Surender Pal Singh Saluja',
        relation: 'PROMOTER_OF',
        object: 'Premier Energies Limited',
        object_mention: 'Premier Energies Limited',
        status: 'ACCEPTED',
        evidence_ids: ['ev_saluja_01'],
        source_summary: { version_id: 'v1', page: 110 },
        conflict: false,
        created_at: new Date().toISOString(),
      },
      {
        fact_id: 'fact_pv_subsidiary',
        subject: 'Premier Energies Photovoltaic Private Limited',
        subject_mention: 'Premier Energies Photovoltaic Private Limited',
        relation: 'SUBSIDIARY_OF',
        object: 'Premier Energies Limited',
        object_mention: 'Premier Energies Limited',
        status: 'ACCEPTED',
        evidence_ids: ['ev_pv_01'],
        source_summary: { version_id: 'v1', page: 135 },
        conflict: false,
        created_at: new Date().toISOString(),
      },
    ],
  },

  // 2. Ten nodes fixture (Structured multi-relation hierarchy)
  '10_nodes': {
    company: {
      company_id: 'comp_solar_global',
      canonical_name: 'Solar Global Infrastructure Limited',
      cin: 'U40100MH2010PLC198273',
      sector: 'Solar Infrastructure',
      aliases: [],
      covered_filings: [],
    },
    graph: {
      nodes: [
        { data: { id: 'comp_solar_global', label: 'Solar Global Infrastructure Limited', entity_type: 'COMPANY' } },
        // 2 Promoters on Top Rank
        { data: { id: 'promoter_01', label: 'Anil Kumar Agarwal', entity_type: 'PERSON' } },
        { data: { id: 'promoter_02', label: 'Sunlight Holding Trust', entity_type: 'ORG' } },
        // 4 Subsidiaries on Bottom Rank
        { data: { id: 'sub_01', label: 'Solar Power EPC Pvt Ltd', entity_type: 'COMPANY' } },
        { data: { id: 'sub_02', label: 'Gujarat Solar Grid Limited', entity_type: 'COMPANY' } },
        { data: { id: 'sub_03', label: 'Rajasthan Clean Energy Ltd', entity_type: 'COMPANY' } },
        { data: { id: 'sub_04', label: 'Deccan Solar Inverters Inc', entity_type: 'COMPANY' } },
        // 3 Side Rank nodes (Suppliers and Auditor)
        { data: { id: 'supp_01', label: 'Silicon Wafer Technologies', entity_type: 'COMPANY' } },
        { data: { id: 'supp_02', label: 'Ingeteam Power Solutions', entity_type: 'COMPANY' } },
        { data: { id: 'audit_01', label: 'BSR & Co. LLP', entity_type: 'ORG' } },
      ],
      edges: [
        { data: { id: 'e1', source: 'promoter_01', target: 'comp_solar_global', relation_type: 'PROMOTER_OF', label: 'Promoter of', evidence_ids: [] } },
        { data: { id: 'e2', source: 'promoter_02', target: 'comp_solar_global', relation_type: 'OWNS', label: 'Owns', evidence_ids: [] } },
        { data: { id: 'e3', source: 'sub_01', target: 'comp_solar_global', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        { data: { id: 'e4', source: 'sub_02', target: 'comp_solar_global', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        { data: { id: 'e5', source: 'sub_03', target: 'comp_solar_global', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        { data: { id: 'e6', source: 'sub_04', target: 'comp_solar_global', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        { data: { id: 'e7', source: 'comp_solar_global', target: 'supp_01', relation_type: 'SUPPLIES_TO', label: 'Supplies to', evidence_ids: [] } },
        { data: { id: 'e8', source: 'comp_solar_global', target: 'supp_02', relation_type: 'SUPPLIES_TO', label: 'Supplies to', evidence_ids: [] } },
        { data: { id: 'e9', source: 'audit_01', target: 'comp_solar_global', relation_type: 'AUDITS', label: 'Audits', evidence_ids: [] } },
      ],
      truncated: false,
      node_count: 10,
      edge_count: 9,
      is_stale: false,
    },
    facts: [],
  },

  // 3. Forty nodes fixture (Stress testing large neighbor sets with +N more collapse)
  '40_nodes': (() => {
    const rootId = 'comp_mega_renewables';
    const nodes = [
      { data: { id: rootId, label: 'Mega Renewable Holdings Limited', entity_type: 'COMPANY' } },
      { data: { id: 'p_01', label: 'Vikramaditya Singhania', entity_type: 'PERSON' } },
      { data: { id: 'p_02', label: 'Singhania Family Office LLP', entity_type: 'ORG' } },
    ];
    const edges = [
      { data: { id: 'ep_1', source: 'p_01', target: rootId, relation_type: 'PROMOTER_OF', label: 'Promoter of', evidence_ids: [] } },
      { data: { id: 'ep_2', source: 'p_02', target: rootId, relation_type: 'OWNS', label: 'Owns', evidence_ids: [] } },
    ];

    // 25 subsidiaries (exceeds 8 -> collapses into 8 visible + "+17 more Subsidiaries" expander)
    for (let i = 1; i <= 25; i++) {
      const sId = `sub_mega_${i.toString().padStart(2, '0')}`;
      nodes.push({
        data: {
          id: sId,
          label: `Mega Renewable Project SPV ${i} Limited`,
          entity_type: 'COMPANY',
        },
      });
      edges.push({
        data: {
          id: `e_sub_${i}`,
          source: sId,
          target: rootId,
          relation_type: 'SUBSIDIARY_OF',
          label: 'Subsidiary of',
          evidence_ids: [],
        },
      });
    }

    // 12 suppliers (exceeds 8 -> collapses into 8 visible + "+4 more Suppliers" expander)
    for (let i = 1; i <= 12; i++) {
      const spId = `supp_mega_${i.toString().padStart(2, '0')}`;
      nodes.push({
        data: {
          id: spId,
          label: `Tier-${i} Solar Glass Manufacturer Ltd`,
          entity_type: 'COMPANY',
        },
      });
      edges.push({
        data: {
          id: `e_supp_${i}`,
          source: rootId,
          target: spId,
          relation_type: 'SUPPLIES_TO',
          label: 'Supplies to',
          evidence_ids: [],
        },
      });
    }

    return {
      company: {
        company_id: rootId,
        canonical_name: 'Mega Renewable Holdings Limited',
        cin: 'U40108DL2015PLC284910',
        sector: 'Renewable Energy Holding',
        aliases: [],
        covered_filings: [],
      },
      graph: {
        nodes,
        edges,
        truncated: false,
        node_count: nodes.length,
        edge_count: edges.length,
        is_stale: false,
      },
      facts: [],
    };
  })(),

  // 4. Two-hop case fixture
  '2_hops': {
    company: {
      company_id: 'comp_waaree_01',
      canonical_name: 'Waaree Energies Limited',
      cin: 'U29299MH1990PLC059468',
      isin: 'INE739V01019',
      sector: 'Renewable Energy (Solar PV Modules)',
      aliases: ['Waaree Energies'],
      covered_filings: [],
    },
    graph: {
      nodes: [
        // Hop 0
        { data: { id: 'comp_waaree_01', label: 'Waaree Energies Limited', entity_type: 'COMPANY' } },
        // Hop 1
        { data: { id: 'ent_hitesh_01', label: 'Hitesh Chimanlal Doshi', entity_type: 'PERSON' } },
        { data: { id: 'ent_solar_americas', label: 'Waaree Solar Americas Inc.', entity_type: 'COMPANY' } },
        // Hop 2
        { data: { id: 'ent_doshi_holdings', label: 'Doshi Family Holdings Private Limited', entity_type: 'COMPANY' } },
        { data: { id: 'ent_us_manufacturing', label: 'Waaree US Manufacturing LLC', entity_type: 'COMPANY' } },
      ],
      edges: [
        // Hop 1 edges
        { data: { id: 'e_h1_1', source: 'ent_hitesh_01', target: 'comp_waaree_01', relation_type: 'PROMOTER_OF', label: 'Promoter of', evidence_ids: [] } },
        { data: { id: 'e_h1_2', source: 'ent_solar_americas', target: 'comp_waaree_01', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        // Hop 2 edges
        { data: { id: 'e_h2_1', source: 'ent_doshi_holdings', target: 'ent_hitesh_01', relation_type: 'OWNS', label: 'Owns', evidence_ids: [] } },
        { data: { id: 'e_h2_2', source: 'ent_us_manufacturing', target: 'ent_solar_americas', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
      ],
      truncated: false,
      node_count: 5,
      edge_count: 4,
      is_stale: false,
    },
    facts: [],
  },

  // 5. Aadhar-like 1-hop network (mirrors the live Aadhar Housing Finance graph:
  //    Standard = 5 nodes / 4 edges, Expert = 11 nodes / 10 edges)
  aadhar_like: {
    company: {
      company_id: 'comp_aadhar_hf',
      canonical_name: 'Aadhar Housing Finance Limited',
      cin: 'U66010KA1990PLC011409',
      sector: 'Housing Finance',
      aliases: ['Aadhar Housing Finance'],
      covered_filings: [],
    },
    graph: {
      nodes: [
        { data: { id: 'comp_aadhar_hf', label: 'Aadhar Housing Finance Limited', entity_type: 'COMPANY' } },
        { data: { id: 'ent_bcp_topco', label: 'BCP Topco VII Pte. Ltd.', entity_type: 'COMPANY' } },
        { data: { id: 'ent_bcp_topco_bx', label: 'BCP Topco VII Pte. Ltd. (Blackstone)', entity_type: 'ORG' } },
        { data: { id: 'ent_home_services', label: 'Aadhar Home Services Private Limited', entity_type: 'COMPANY' } },
        { data: { id: 'ent_sales_dist', label: 'Aadhar Sales & Distribution Private Limited', entity_type: 'COMPANY' } },
        { data: { id: 'ent_blackstone', label: 'Blackstone Group Inc.', entity_type: 'ORG' } },
        { data: { id: 'ent_morgan_stanley', label: 'Morgan Stanley Asia (Singapore) Pte.', entity_type: 'ORG' } },
        { data: { id: 'ent_lic', label: 'Life Insurance Corporation of India', entity_type: 'ORG' } },
        { data: { id: 'ent_walker', label: 'Walker Chandiok & Co LLP', entity_type: 'ORG' } },
        { data: { id: 'ent_sbi', label: 'State Bank of India', entity_type: 'ORG' } },
        { data: { id: 'ent_hdfc', label: 'HDFC Bank Limited', entity_type: 'COMPANY' } },
      ],
      edges: [
        { data: { id: 'ea_1', source: 'ent_bcp_topco', target: 'comp_aadhar_hf', relation_type: 'PROMOTER_OF', label: 'Promoter of', evidence_ids: [] } },
        { data: { id: 'ea_2', source: 'ent_bcp_topco_bx', target: 'comp_aadhar_hf', relation_type: 'PROMOTER_OF', label: 'Promoter of', evidence_ids: [] } },
        { data: { id: 'ea_3', source: 'ent_home_services', target: 'comp_aadhar_hf', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        { data: { id: 'ea_4', source: 'ent_sales_dist', target: 'comp_aadhar_hf', relation_type: 'SUBSIDIARY_OF', label: 'Subsidiary of', evidence_ids: [] } },
        { data: { id: 'ea_5', source: 'ent_blackstone', target: 'comp_aadhar_hf', relation_type: 'OWNS', label: 'Owns', evidence_ids: [] } },
        { data: { id: 'ea_6', source: 'ent_morgan_stanley', target: 'comp_aadhar_hf', relation_type: 'OWNS', label: 'Owns', evidence_ids: [] } },
        { data: { id: 'ea_7', source: 'ent_lic', target: 'comp_aadhar_hf', relation_type: 'OWNS', label: 'Owns', evidence_ids: [] } },
        { data: { id: 'ea_8', source: 'ent_walker', target: 'comp_aadhar_hf', relation_type: 'AUDITS', label: 'Audits', evidence_ids: [] } },
        { data: { id: 'ea_9', source: 'ent_sbi', target: 'comp_aadhar_hf', relation_type: 'LENDS_TO', label: 'Lends to', evidence_ids: [] } },
        { data: { id: 'ea_10', source: 'ent_hdfc', target: 'comp_aadhar_hf', relation_type: 'LENDS_TO', label: 'Lends to', evidence_ids: [] } },
      ],
      truncated: false,
      node_count: 11,
      edge_count: 10,
      is_stale: false,
    },
    facts: [],
  },
};

-- =============================================================================
-- RegIntel Finance: Module 1 Seed Dump (data/m1_seed_dump.sql)
-- Corpus Version: m1-v1 | Schema Version: 1.0
-- Standard PostgreSQL seed dump providing a known baseline state for M2-M4.
--
-- How to apply:
--   psql -U postgres -d regintel -f data/m1_seed_dump.sql
--   python -m app.scripts.rebuild_graph
-- =============================================================================

BEGIN;

-- 1. Metric Registry
INSERT INTO metric_registry (metric_id, name, unit, formula_id, created_at, updated_at) VALUES
('revenue_from_operations', 'Revenue from Operations', 'INR Crore', NULL, NOW(), NOW()),
('pat_net_profit', 'Profit After Tax (Restated Net Profit)', 'INR Crore', NULL, NOW(), NOW()),
('ebitda', 'Earnings Before Interest, Taxes, Depreciation & Amortization', 'INR Crore', NULL, NOW(), NOW()),
('total_assets', 'Total Balance Sheet Assets', 'INR Crore', NULL, NOW(), NOW()),
('net_worth', 'Total Net Worth / Equity', 'INR Crore', NULL, NOW(), NOW()),
('total_debt', 'Total Borrowings & Debt Obligations', 'INR Crore', NULL, NOW(), NOW())
ON CONFLICT (metric_id) DO NOTHING;

-- 2. Companies
INSERT INTO companies (company_id, canonical_name, cin, isin, sector, created_at, updated_at) VALUES
('comp_waaree_01', 'Waaree Energies Limited', 'U29299MH1990PLC059468', 'INE739V01019', 'Renewable Energy (Solar PV Modules)', NOW(), NOW()),
('comp_premier_02', 'Premier Energies Limited', 'U40106TG1995PLC019749', 'INE248U01012', 'Renewable Energy (Solar Cells and Modules)', NOW(), NOW()),
('comp_vikram_03', 'Vikram Solar Limited', 'U29307WB2005PLC106526', 'INE005B01018', 'Renewable Energy (Solar PV Modules)', NOW(), NOW()),
('comp_sael_04', 'SAEL Industries Limited', 'U40108DL2018PLC338870', 'INE0B6Q01014', 'Renewable Energy (Waste-to-Energy and Solar)', NOW(), NOW())
ON CONFLICT (company_id) DO NOTHING;

-- 3. Documents
INSERT INTO documents (document_id, company_id, filing_type, title, source_url, created_at, updated_at) VALUES
('doc_waaree_drhp', 'comp_waaree_01', 'DRHP', 'Waaree Energies Limited Draft Red Herring Prospectus 2024', 'https://www.sebi.gov.in/filings/waaree_drhp_2024.pdf', NOW(), NOW()),
('doc_premier_drhp', 'comp_premier_02', 'DRHP', 'Premier Energies Limited Draft Red Herring Prospectus 2024', 'https://www.sebi.gov.in/filings/premier_drhp_2024.pdf', NOW(), NOW()),
('doc_vikram_drhp', 'comp_vikram_03', 'DRHP', 'Vikram Solar Limited Draft Red Herring Prospectus 2024', 'https://www.sebi.gov.in/filings/vikram_drhp_2024.pdf', NOW(), NOW()),
('doc_sael_drhp', 'comp_sael_04', 'DRHP', 'SAEL Industries Limited Draft Red Herring Prospectus 2024', 'https://www.sebi.gov.in/filings/sael_drhp_2024.pdf', NOW(), NOW())
ON CONFLICT (document_id) DO NOTHING;

-- 4. Document Versions
INSERT INTO document_versions (version_id, document_id, version_label, sha256, byte_size, page_count, storage_ref, status, created_at, updated_at) VALUES
('ver_waaree_drhp_v1', 'doc_waaree_drhp', 'DRHP-2024', 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855', 1048576, 380, 'filings/doc_waaree_drhp/v1.pdf', 'PARSED', NOW(), NOW()),
('ver_premier_drhp_v1', 'doc_premier_drhp', 'DRHP-2024', '2c26b46b68ffc68ff99b453c1d30413413422d706483bfa0f98a5e886266e7ae', 2097152, 412, 'filings/doc_premier_drhp/v1.pdf', 'PARSED', NOW(), NOW())
ON CONFLICT (version_id) DO NOTHING;

-- 5. Canonical Entities
INSERT INTO entities (entity_id, canonical_name, entity_type, cin, isin, sector, status, created_at, updated_at) VALUES
('ent_waaree_01', 'Waaree Energies Limited', 'COMPANY', 'U29299MH1990PLC059468', 'INE739V01019', 'Renewable Energy', 'APPROVED', NOW(), NOW()),
('ent_hitesh_02', 'Hitesh Chimanlal Doshi', 'PERSON', NULL, NULL, NULL, 'APPROVED', NOW(), NOW()),
('ent_waaree_sub_03', 'Waaree Solar Americas Inc.', 'COMPANY', NULL, NULL, 'Renewable Energy', 'APPROVED', NOW(), NOW()),
('ent_premier_04', 'Premier Energies Limited', 'COMPANY', 'U40106TG1995PLC019749', 'INE248U01012', 'Renewable Energy', 'APPROVED', NOW(), NOW()),
('ent_surender_05', 'Surender Pal Singh Saluja', 'PERSON', NULL, NULL, NULL, 'APPROVED', NOW(), NOW()),
('ent_premier_sub_06', 'Premier Energies Photovoltaic Private Limited', 'COMPANY', 'U40106TG2020PTC146747', NULL, 'Renewable Energy', 'APPROVED', NOW(), NOW())
ON CONFLICT (entity_id) DO NOTHING;

-- 6. Entity Aliases
INSERT INTO entity_aliases (alias_id, entity_id, alias, status, created_at, updated_at) VALUES
('alias_waaree_01', 'ent_waaree_01', 'Waaree', 'APPROVED', NOW(), NOW()),
('alias_waaree_02', 'ent_waaree_01', 'Waaree Energies', 'APPROVED', NOW(), NOW()),
('alias_hitesh_01', 'ent_hitesh_02', 'Hitesh Doshi', 'APPROVED', NOW(), NOW()),
('alias_premier_01', 'ent_premier_04', 'Premier Energies', 'APPROVED', NOW(), NOW()),
('alias_premier_02', 'ent_premier_04', 'Premier Solar', 'APPROVED', NOW(), NOW())
ON CONFLICT (alias_id) DO NOTHING;

-- 7. Validated & Accepted Facts
INSERT INTO facts (fact_id, version_id, candidate_id, fact_key, subject_entity_id, relation_type, object_entity_id, value_numeric, unit, period, basis, status, created_at, updated_at) VALUES
('fact_waaree_rev', 'ver_waaree_drhp_v1', 'cand_waaree_rev', 'ent_waaree_01:REVENUE_FROM_OPERATIONS:11398.33', 'ent_waaree_01', 'REVENUE_FROM_OPERATIONS', NULL, 11398.33, 'INR Crore', 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_waaree_pat', 'ver_waaree_drhp_v1', 'cand_waaree_pat', 'ent_waaree_01:PAT_NET_PROFIT:1274.38', 'ent_waaree_01', 'PAT_NET_PROFIT', NULL, 1274.38, 'INR Crore', 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_waaree_prom', 'ver_waaree_drhp_v1', 'cand_waaree_prom', 'ent_hitesh_02:PROMOTER_OF:ent_waaree_01', 'ent_hitesh_02', 'PROMOTER_OF', 'ent_waaree_01', NULL, NULL, 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_waaree_sub', 'ver_waaree_drhp_v1', 'cand_waaree_sub', 'ent_waaree_sub_03:SUBSIDIARY_OF:ent_waaree_01', 'ent_waaree_sub_03', 'SUBSIDIARY_OF', 'ent_waaree_01', NULL, NULL, 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_premier_rev', 'ver_premier_drhp_v1', 'cand_premier_rev', 'ent_premier_04:REVENUE_FROM_OPERATIONS:3143.79', 'ent_premier_04', 'REVENUE_FROM_OPERATIONS', NULL, 3143.79, 'INR Crore', 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_premier_pat', 'ver_premier_drhp_v1', 'cand_premier_pat', 'ent_premier_04:PAT_NET_PROFIT:231.36', 'ent_premier_04', 'PAT_NET_PROFIT', NULL, 231.36, 'INR Crore', 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_premier_prom', 'ver_premier_drhp_v1', 'cand_premier_prom', 'ent_surender_05:PROMOTER_OF:ent_premier_04', 'ent_surender_05', 'PROMOTER_OF', 'ent_premier_04', NULL, NULL, 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW()),
('fact_premier_sub', 'ver_premier_drhp_v1', 'cand_premier_sub', 'ent_premier_sub_06:SUBSIDIARY_OF:ent_premier_04', 'ent_premier_sub_06', 'SUBSIDIARY_OF', 'ent_premier_04', NULL, NULL, 'FY2024', 'consolidated', 'ACCEPTED', NOW(), NOW())
ON CONFLICT (fact_id) DO NOTHING;

-- 8. Grounded Evidence Passages
INSERT INTO evidence (evidence_id, version_id, page, bbox, quote, section_path, created_at, updated_at) VALUES
('ev_waaree_rev', 'ver_waaree_drhp_v1', 84, '{"x0": 50, "y0": 100, "x1": 550, "y1": 130}', 'Waaree Energies Limited reported revenue from operations increased by 68.8% to ₹ 11,398.33 crore in Fiscal 2024 from ₹ 6,750.87 crore in Fiscal 2023.', 'Financial Statements > Restated Consolidated Financial Information', NOW(), NOW()),
('ev_waaree_pat', 'ver_waaree_drhp_v1', 85, '{"x0": 50, "y0": 140, "x1": 550, "y1": 170}', 'Restated profit after tax for the year stood at ₹ 1,274.38 crore in Fiscal 2024 compared to ₹ 500.28 crore in Fiscal 2023.', 'Financial Statements > Restated Consolidated Financial Information', NOW(), NOW()),
('ev_waaree_prom', 'ver_waaree_drhp_v1', 105, '{"x0": 50, "y0": 100, "x1": 550, "y1": 130}', 'Hitesh Chimanlal Doshi is the Promoter and Managing Director of Waaree Energies Limited.', 'Our Management > Promoters', NOW(), NOW()),
('ev_waaree_sub', 'ver_waaree_drhp_v1', 105, '{"x0": 50, "y0": 200, "x1": 550, "y1": 230}', 'Waaree Solar Americas Inc. is a wholly-owned subsidiary of Waaree Energies Limited.', 'Our Management > Subsidiaries', NOW(), NOW()),
('ev_premier_rev', 'ver_premier_drhp_v1', 92, '{"x0": 50, "y0": 100, "x1": 550, "y1": 130}', 'Premier Energies Limited consolidated revenue from operations reached ₹ 3,143.79 crore in Fiscal 2024.', 'Financial Statements > Restated Consolidated Financial Information', NOW(), NOW()),
('ev_premier_pat', 'ver_premier_drhp_v1', 93, '{"x0": 50, "y0": 150, "x1": 550, "y1": 180}', 'Restated profit after tax for the year ended March 31, 2024 was ₹ 231.36 crore.', 'Financial Statements > Restated Consolidated Financial Information', NOW(), NOW()),
('ev_premier_prom', 'ver_premier_drhp_v1', 118, '{"x0": 50, "y0": 100, "x1": 550, "y1": 130}', 'Surender Pal Singh Saluja is the Promoter and Chairman of Premier Energies Limited.', 'Our Management > Promoters', NOW(), NOW()),
('ev_premier_sub', 'ver_premier_drhp_v1', 119, '{"x0": 50, "y0": 200, "x1": 550, "y1": 230}', 'Premier Energies Photovoltaic Private Limited is a wholly-owned subsidiary of Premier Energies Limited.', 'Our Management > Subsidiaries', NOW(), NOW())
ON CONFLICT (evidence_id) DO NOTHING;

-- 9. Fact-Evidence Links
INSERT INTO fact_evidence (fact_id, evidence_id) VALUES
('fact_waaree_rev', 'ev_waaree_rev'),
('fact_waaree_pat', 'ev_waaree_pat'),
('fact_waaree_prom', 'ev_waaree_prom'),
('fact_waaree_sub', 'ev_waaree_sub'),
('fact_premier_rev', 'ev_premier_rev'),
('fact_premier_pat', 'ev_premier_pat'),
('fact_premier_prom', 'ev_premier_prom'),
('fact_premier_sub', 'ev_premier_sub')
ON CONFLICT (fact_id, evidence_id) DO NOTHING;

-- 10. Graph Projection Metadata Initial State
INSERT INTO graph_projection_metadata (key, graph_projection_version, corpus_version, search_index_version, last_rebuilt_at, node_count, edge_count, created_at, updated_at) VALUES
('current', '1.0', 'm1-v1', 'v1.0', NOW(), 6, 4, NOW(), NOW())
ON CONFLICT (key) DO UPDATE SET
  graph_projection_version = EXCLUDED.graph_projection_version,
  corpus_version = EXCLUDED.corpus_version,
  search_index_version = EXCLUDED.search_index_version,
  last_rebuilt_at = EXCLUDED.last_rebuilt_at,
  node_count = EXCLUDED.node_count,
  edge_count = EXCLUDED.edge_count,
  updated_at = NOW();

COMMIT;

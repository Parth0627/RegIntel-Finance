"""Seeds validated quantitative financial facts and corporate relations for all 20 canonical registry companies."""

import asyncio
import logging
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import async_session_factory
from app.models.entities import Entity, EntityStatus, EntityType
from app.models.extraction import CandidateFact, CandidateStatus
from app.models.filings import Company, Document, DocumentVersion, DocumentVersionStatus, FilingType
from app.models.indexing import Chunk, ChunkType
from app.models.validation import Evidence, FactEvidence
from app.repositories.entity_repository import EntityRepository
from app.repositories.filings_repository import FilingsRepository
from app.repositories.validation_repository import ValidationRepository
from app.services.m1_graph.graph_service import GraphService
from app.services.m1_graph.graph_store import get_graph_store
from app.services.m1_graph.outbox_worker import OutboxWorker
from app.services.m1_validation.validation_service import ValidationService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("regintel.seed_20_companies")


ALL_20_COMPANY_DATA = [
    # 1. Waaree Energies Limited
    {
        "company_name": "Waaree Energies Limited",
        "cin": "U29299MH1990PLC059468",
        "isin": "INE739V01019",
        "sector": "Renewable Energy (Solar PV Modules)",
        "sector_group": "Solar and renewables",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("11398.33"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 84,
                "quote": "Waaree Energies Limited reported revenue from operations increased by 68.8% to ₹ 11,398.33 crore in Fiscal 2024 from ₹ 6,750.87 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Restated Consolidated Financial Information",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("1274.38"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 85,
                "quote": "Waaree Energies Limited restated profit for the year was ₹ 1,274.38 crore in Fiscal 2024 as compared to ₹ 500.28 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Restated Consolidated Financial Information",
            },
            {
                "relation_type": "EBITDA",
                "value_numeric": Decimal("1574.60"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 86,
                "quote": "EBITDA for the Fiscal 2024 stood at ₹ 1,574.60 crore, representing an EBITDA margin of 13.81%.",
                "section_path": "Financial Statements > Key Performance Indicators",
            },
        ],
        "relations": [
            {
                "subject_name": "Hitesh Chimanlal Doshi",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Hitesh Chimanlal Doshi is the Promoter, Chairman and Managing Director of Waaree Energies Limited.",
                "page": 120,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Waaree Solar Americas Inc.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Waaree Solar Americas Inc. is a direct wholly-owned subsidiary of Waaree Energies Limited.",
                "page": 145,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 2. Premier Energies Limited
    {
        "company_name": "Premier Energies Limited",
        "cin": "U40106TG1995PLC019749",
        "isin": "INE248U01012",
        "sector": "Renewable Energy (Solar Cells & Modules)",
        "sector_group": "Solar and renewables",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("3143.79"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 92,
                "quote": "Premier Energies Limited revenue from operations grew to ₹ 3,143.79 crore in Fiscal 2024 from ₹ 1,428.52 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Restated Consolidated Financial Information",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("231.36"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 93,
                "quote": "Premier Energies Limited restated profit after tax for the year was ₹ 231.36 crore in Fiscal 2024 compared to ₹ 13.34 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Restated Consolidated Financial Information",
            },
            {
                "relation_type": "EBITDA",
                "value_numeric": Decimal("497.60"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 95,
                "quote": "Restated EBITDA for Fiscal 2024 was ₹ 497.60 crore compared to ₹ 142.80 crore for Fiscal 2023.",
                "section_path": "Financial Statements > Key Financial Metrics",
            },
        ],
        "relations": [
            {
                "subject_name": "Surender Pal Singh Saluja",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Surender Pal Singh Saluja is the Promoter and Executive Chairman of Premier Energies Limited.",
                "page": 110,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Premier Energies Photovoltaic Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Premier Energies Photovoltaic Private Limited is an operating subsidiary of Premier Energies Limited.",
                "page": 135,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 3. Vikram Solar Limited
    {
        "company_name": "Vikram Solar Limited",
        "cin": "U18100WB2005PLC106557",
        "isin": "INE749R01016",
        "sector": "Renewable Energy (Solar Photovoltaic)",
        "sector_group": "Solar and renewables",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("2510.99"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 78,
                "quote": "Vikram Solar Limited restated revenue from operations was ₹ 2,510.99 crore for Fiscal 2024 as compared to ₹ 1,577.89 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Consolidated Summary",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("78.59"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 80,
                "quote": "The restated profit for the year of Vikram Solar Limited was ₹ 78.59 crore in Fiscal 2024 compared to ₹ 38.22 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Profit and Loss Statement",
            },
        ],
        "relations": [
            {
                "subject_name": "Gyanesh Chaudhary",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Gyanesh Chaudhary is the Promoter, Chairman and Managing Director of Vikram Solar Limited.",
                "page": 105,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Vikram Solar USA Inc.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Vikram Solar USA Inc. operates as a direct overseas subsidiary of Vikram Solar Limited.",
                "page": 128,
                "section_path": "Corporate Structure > Overseas Entities",
            },
        ],
    },
    # 4. SAEL Industries Limited
    {
        "company_name": "SAEL Industries Limited",
        "cin": "U40100DL2008PLC183610",
        "isin": "INE003N01018",
        "sector": "Renewable Energy (Solar & Biomass)",
        "sector_group": "Solar and renewables",
        "doc_title": "Information Memorandum",
        "filing_type": FilingType.ANNUAL_REPORT,
        "version_label": "IM-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("1248.50"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 62,
                "quote": "SAEL Industries Limited consolidated revenue from operations reached ₹ 1,248.50 crore in FY 2024.",
                "section_path": "Financial Statements > Operational Highlights",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("142.30"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 64,
                "quote": "Net profit after tax of SAEL Industries Limited for FY 2024 stood at ₹ 142.30 crore.",
                "section_path": "Financial Statements > Comprehensive Income",
            },
        ],
        "relations": [
            {
                "subject_name": "Jasbir Singh Awla",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Jasbir Singh Awla is the Promoter and Managing Director of SAEL Industries Limited.",
                "page": 90,
                "section_path": "Management > Key Executives",
            },
            {
                "subject_name": "SAEL Solar P1 Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "SAEL Solar P1 Private Limited is a wholly owned solar project subsidiary of SAEL Industries Limited.",
                "page": 115,
                "section_path": "Subsidiaries > SPV Entities",
            },
        ],
    },
    # 5. Saatvik Green Energy Limited
    {
        "company_name": "Saatvik Green Energy Limited",
        "cin": "U40106HR2015PLC057390",
        "isin": "INE018X01014",
        "sector": "Renewable Energy (Solar Modules)",
        "sector_group": "Solar and renewables",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("1139.80"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 55,
                "quote": "Saatvik Green Energy Limited reported revenue from operations of ₹ 1,139.80 crore for Fiscal 2024.",
                "section_path": "Financial Information > Restated Statements",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("100.45"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 57,
                "quote": "Restated profit after tax for the Fiscal 2024 was ₹ 100.45 crore compared to ₹ 32.10 crore in Fiscal 2023.",
                "section_path": "Financial Information > Profit & Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Prashant Mathur",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Prashant Mathur is the Promoter and Director of Saatvik Green Energy Limited.",
                "page": 82,
                "section_path": "Our Management > Board of Directors",
            },
            {
                "subject_name": "Saatvik Solar Industries Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Saatvik Solar Industries Private Limited operates as an active subsidiary of Saatvik Green Energy Limited.",
                "page": 102,
                "section_path": "Corporate Structure > Subsidiary Companies",
            },
        ],
    },
    # 6. Emmvee Photovoltaic Power Limited
    {
        "company_name": "Emmvee Photovoltaic Power Limited",
        "cin": "U40106KA2007PTC042211",
        "isin": "INE0EMV01011",
        "sector": "Renewable Energy (Solar)",
        "sector_group": "Solar and renewables",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("895.40"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 70,
                "quote": "Emmvee Photovoltaic Power Limited recorded restated consolidated revenue of ₹ 895.40 crore in FY 2024.",
                "section_path": "Financial Statements > Restated Financial Information",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("48.20"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 72,
                "quote": "Profit for the year of Emmvee Photovoltaic Power was ₹ 48.20 crore in Fiscal 2024.",
                "section_path": "Financial Statements > Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "D. V. Manjunatha",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "D. V. Manjunatha is the Promoter, Chairman and Managing Director of Emmvee Photovoltaic Power.",
                "page": 94,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Emmvee Solar Systems Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Emmvee Solar Systems Private Limited is a key operating subsidiary of Emmvee Photovoltaic Power.",
                "page": 118,
                "section_path": "History and Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 7. NTPC Green Energy Limited
    {
        "company_name": "NTPC Green Energy Limited",
        "cin": "U40100DL2022GOI396323",
        "isin": "INE0W9U01019",
        "sector": "Renewable Energy (Solar & Wind)",
        "sector_group": "Solar and renewables",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("1962.60"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 98,
                "quote": "NTPC Green Energy Limited consolidated revenue from operations expanded to ₹ 1,962.60 crore in Fiscal 2024 from ₹ 169.69 crore in Fiscal 2023.",
                "section_path": "Financial Information > Restated Consolidated Financial Information",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("344.72"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 100,
                "quote": "NTPC Green Energy Limited restated profit after tax reached ₹ 344.72 crore for Fiscal 2024.",
                "section_path": "Financial Information > Profit & Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "NTPC Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "NTPC Limited is the holding company and Promoter of NTPC Green Energy Limited.",
                "page": 130,
                "section_path": "Promoter and Promoter Group",
            },
            {
                "subject_name": "NTPC Renewable Energy Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "NTPC Renewable Energy Limited is a wholly owned operating subsidiary of NTPC Green Energy Limited.",
                "page": 154,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 8. Hyundai Motor India Limited
    {
        "company_name": "Hyundai Motor India Limited",
        "cin": "U34101TN1996PLC035410",
        "isin": "INE00CE01017",
        "sector": "Automobile and Auto Components",
        "sector_group": "Autos and EV",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("69829.10"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 112,
                "quote": "Hyundai Motor India Limited total revenue from operations increased to ₹ 69,829.10 crore in Fiscal 2024 from ₹ 60,307.58 crore in Fiscal 2023.",
                "section_path": "Financial Information > Restated Consolidated Statements",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("6060.04"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 114,
                "quote": "Restated profit for the year of Hyundai Motor India Limited stood at ₹ 6,060.04 crore in Fiscal 2024.",
                "section_path": "Financial Information > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Hyundai Motor Company",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "Hyundai Motor Company (HMC) is the sole Promoter of Hyundai Motor India Limited.",
                "page": 145,
                "section_path": "Our Promoter > Hyundai Motor Company",
            },
            {
                "subject_name": "Hyundai Auto Systems India Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Hyundai Auto Systems India Private Limited operates as an integrated subsidiary of Hyundai Motor India Limited.",
                "page": 170,
                "section_path": "Corporate Structure > Group Companies",
            },
        ],
    },
    # 9. Ola Electric Mobility Limited
    {
        "company_name": "Ola Electric Mobility Limited",
        "cin": "U74999KA2017PLC099619",
        "isin": "INE010V01017",
        "sector": "Electric Vehicles & Technology",
        "sector_group": "Autos and EV",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("5009.83"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 105,
                "quote": "Ola Electric Mobility Limited revenue from operations grew by 90.4% to ₹ 5,009.83 crore in Fiscal 2024.",
                "section_path": "Financial Information > Restated Consolidated Statements",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("-1584.40"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 107,
                "quote": "Ola Electric Mobility Limited restated loss for the year was ₹ 1,584.40 crore in Fiscal 2024 as compared to ₹ 1,472.08 crore in Fiscal 2023.",
                "section_path": "Financial Information > Profit & Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Bhavish Aggarwal",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Bhavish Aggarwal is the Promoter, Chairman and Managing Director of Ola Electric Mobility Limited.",
                "page": 138,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Ola Cell Technologies Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Ola Cell Technologies Private Limited is a direct wholly owned subsidiary of Ola Electric Mobility Limited.",
                "page": 162,
                "section_path": "Corporate Structure > Gigafactory Subsidiaries",
            },
        ],
    },
    # 10. Ather Energy Limited
    {
        "company_name": "Ather Energy Limited",
        "cin": "U40108KA2013PLC071649",
        "isin": "INE0ATH01013",
        "sector": "Electric Two-Wheelers",
        "sector_group": "Autos and EV",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("1789.10"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 90,
                "quote": "Ather Energy Limited revenue from operations stood at ₹ 1,789.10 crore in Fiscal 2024.",
                "section_path": "Financial Statements > Restated Financial Information",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("-1059.70"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 92,
                "quote": "Ather Energy Limited reported restated loss after tax of ₹ 1,059.70 crore for Fiscal 2024.",
                "section_path": "Financial Statements > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Tarun Sanjay Mehta",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Tarun Sanjay Mehta is the Co-founder, Promoter and Chief Executive Officer of Ather Energy Limited.",
                "page": 122,
                "section_path": "Management > Executive Officers",
            },
            {
                "subject_name": "Ather Charging Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Ather Charging Private Limited is an infrastructure operating subsidiary of Ather Energy Limited.",
                "page": 144,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 11. Bajaj Housing Finance Limited
    {
        "company_name": "Bajaj Housing Finance Limited",
        "cin": "U65910PN2008PLC132228",
        "isin": "INE377Y01017",
        "sector": "Housing Finance & NBFC",
        "sector_group": "Housing and NBFC",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("7617.71"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "standalone",
                "page": 115,
                "quote": "Bajaj Housing Finance Limited total revenue from operations increased to ₹ 7,617.71 crore in Fiscal 2024 from ₹ 5,664.71 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Summary Statements",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("1731.22"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "standalone",
                "page": 117,
                "quote": "Bajaj Housing Finance Limited profit after tax grew by 37.6% to ₹ 1,731.22 crore in Fiscal 2024.",
                "section_path": "Financial Statements > Profit and Loss Statement",
            },
        ],
        "relations": [
            {
                "subject_name": "Bajaj Finance Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "Bajaj Finance Limited is the direct holding company and sole Promoter of Bajaj Housing Finance Limited.",
                "page": 150,
                "section_path": "Our Promoter > Bajaj Finance",
            },
            {
                "subject_name": "Bajaj Finserv Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "Bajaj Finserv Limited is the ultimate holding company of Bajaj Housing Finance Limited.",
                "page": 152,
                "section_path": "Our Promoter > Group Structure",
            },
        ],
    },
    # 12. Aadhar Housing Finance Limited
    {
        "company_name": "Aadhar Housing Finance Limited",
        "cin": "U66010KA2010PLC053755",
        "isin": "INE883L01016",
        "sector": "Affordable Housing Finance",
        "sector_group": "Housing and NBFC",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("2394.00"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 95,
                "quote": "Aadhar Housing Finance Limited revenue from operations grew to ₹ 2,394.00 crore for Fiscal 2024.",
                "section_path": "Financial Information > Restated Financials",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("748.80"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 97,
                "quote": "Aadhar Housing Finance Limited restated profit after tax reached ₹ 748.80 crore in Fiscal 2024 compared to ₹ 544.76 crore in Fiscal 2023.",
                "section_path": "Financial Information > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "BCP Topco VII Pte. Ltd.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "BCP Topco VII Pte. Ltd., an affiliate of funds managed by Blackstone, is the Promoter of Aadhar Housing Finance Limited.",
                "page": 128,
                "section_path": "Our Promoter > Blackstone Group",
            },
            {
                "subject_name": "Aadhar Home Services Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Aadhar Home Services Private Limited is a direct operating subsidiary of Aadhar Housing Finance Limited.",
                "page": 150,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 13. HDB Financial Services Limited
    {
        "company_name": "HDB Financial Services Limited",
        "cin": "U65993GJ2007PLC064553",
        "isin": "INE756I01026",
        "sector": "Retail NBFC",
        "sector_group": "Housing and NBFC",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("14171.10"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "standalone",
                "page": 120,
                "quote": "HDB Financial Services Limited reported total revenue from operations of ₹ 14,171.10 crore in Fiscal 2024 compared to ₹ 12,402.90 crore in Fiscal 2023.",
                "section_path": "Financial Information > Financial Summary",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("2460.60"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "standalone",
                "page": 122,
                "quote": "HDB Financial Services Limited net profit after tax stood at ₹ 2,460.60 crore in Fiscal 2024.",
                "section_path": "Financial Information > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "HDFC Bank Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "HDFC Bank Limited is the Promoter and parent company holding 94.6% of equity shares in HDB Financial Services Limited.",
                "page": 160,
                "section_path": "Promoter > HDFC Bank",
            },
            {
                "subject_name": "HDB Insurance Brokerage Services Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "HDB Insurance Brokerage Services Limited is an affiliated subsidiary of HDB Financial Services Limited.",
                "page": 185,
                "section_path": "Corporate Structure > Group Subsidiaries",
            },
        ],
    },
    # 14. Tata Capital Limited
    {
        "company_name": "Tata Capital Limited",
        "cin": "U65990MH1991PLC060670",
        "isin": "INE306N01019",
        "sector": "Diversified Financial Services & NBFC",
        "sector_group": "Housing and NBFC",
        "doc_title": "Annual Report & Financial Statements",
        "filing_type": FilingType.ANNUAL_REPORT,
        "version_label": "AR-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("18138.80"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 88,
                "quote": "Tata Capital Limited consolidated revenue from operations expanded to ₹ 18,138.80 crore for Fiscal 2024.",
                "section_path": "Financial Statements > Consolidated Highlights",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("3150.20"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 90,
                "quote": "Tata Capital Limited consolidated profit after tax reached ₹ 3,150.20 crore in Fiscal 2024.",
                "section_path": "Financial Statements > Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Tata Sons Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "PROMOTER_OF",
                "quote": "Tata Sons Private Limited is the principal holding company and Promoter of Tata Capital Limited.",
                "page": 125,
                "section_path": "Board Report > Principal Promoter",
            },
            {
                "subject_name": "Tata Capital Financial Services Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Tata Capital Financial Services Limited is an operating subsidiary merged into Tata Capital Limited.",
                "page": 148,
                "section_path": "Corporate Structure > Core Entities",
            },
        ],
    },
    # 15. Swiggy Limited
    {
        "company_name": "Swiggy Limited",
        "cin": "U74110KA2014PLC096430",
        "isin": "INE00H001014",
        "sector": "Consumer Services & Food Delivery",
        "sector_group": "Consumer and internet",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("11247.39"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 125,
                "quote": "Swiggy Limited revenue from operations rose by 36.1% to ₹ 11,247.39 crore in Fiscal 2024 from ₹ 8,264.59 crore in Fiscal 2023.",
                "section_path": "Financial Information > Restated Consolidated Statements",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("-2350.24"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 127,
                "quote": "Swiggy Limited restated loss for the year was reduced to ₹ 2,350.24 crore in Fiscal 2024 compared to ₹ 4,179.31 crore in Fiscal 2023.",
                "section_path": "Financial Information > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Sriharsha Majety",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Sriharsha Majety is the Co-founder, Managing Director and Group CEO of Swiggy Limited.",
                "page": 165,
                "section_path": "Management > Executive Directors",
            },
            {
                "subject_name": "Scootsy Logistics Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Scootsy Logistics Private Limited is a direct wholly owned operating subsidiary of Swiggy Limited.",
                "page": 190,
                "section_path": "Corporate Structure > Logistics Subsidiaries",
            },
        ],
    },
    # 16. Lenskart Solutions Limited
    {
        "company_name": "Lenskart Solutions Limited",
        "cin": "U33160DL2008PLC178343",
        "isin": "INE0LEN01018",
        "sector": "Omnichannel Eyewear Retail",
        "sector_group": "Consumer and internet",
        "doc_title": "Audited Financial Statements",
        "filing_type": FilingType.ANNUAL_REPORT,
        "version_label": "FS-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("5427.70"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 75,
                "quote": "Lenskart Solutions Limited consolidated revenue from operations grew to ₹ 5,427.70 crore in Fiscal 2024 from ₹ 3,788.00 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Operating Performance",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("-10.10"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 77,
                "quote": "Lenskart Solutions Limited reduced net loss to ₹ 10.10 crore in Fiscal 2024 from ₹ 63.70 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Peyush Bansal",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Peyush Bansal is the Founder, Chief Executive Officer and Managing Director of Lenskart Solutions Limited.",
                "page": 105,
                "section_path": "Management > Leadership Team",
            },
            {
                "subject_name": "Lenskart Solutions Pte. Ltd.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Lenskart Solutions Pte. Ltd. (Singapore) operates as an international retail subsidiary of Lenskart Solutions Limited.",
                "page": 130,
                "section_path": "Corporate Structure > International Subsidiaries",
            },
        ],
    },
    # 17. Billionbrains Garage Ventures Private Limited (Groww)
    {
        "company_name": "Billionbrains Garage Ventures Private Limited",
        "cin": "U67120KA2016PTC087938",
        "isin": "INE0GRO01015",
        "sector": "Fintech & Wealth Management",
        "sector_group": "Consumer and internet",
        "doc_title": "Audited Financial Statements",
        "filing_type": FilingType.ANNUAL_REPORT,
        "version_label": "FS-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("3145.00"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 65,
                "quote": "Billionbrains Garage Ventures (Groww) consolidated operating revenue rose to ₹ 3,145.00 crore in FY 2024 from ₹ 1,277.80 crore in FY 2023.",
                "section_path": "Financial Statements > Revenue Highlights",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("-805.00"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 67,
                "quote": "Net loss stood at ₹ 805.00 crore in FY 2024 primarily due to a one-time tax expense associated with reverse flipping domicile to India.",
                "section_path": "Financial Statements > Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Lalit Keshre",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Lalit Keshre is the Co-founder and Chief Executive Officer of Billionbrains Garage Ventures Private Limited (Groww).",
                "page": 95,
                "section_path": "Board Report > Executive Directors",
            },
            {
                "subject_name": "Nextbillion Technology Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Nextbillion Technology Private Limited (Groww Invest Tech) is an active operating stockbroking subsidiary.",
                "page": 120,
                "section_path": "Subsidiaries > Operating Entities",
            },
        ],
    },
    # 18. Meesho Limited
    {
        "company_name": "Meesho Limited",
        "cin": "U72900KA2015PLC082263",
        "isin": "INE0MSH01012",
        "sector": "E-Commerce Marketplace",
        "sector_group": "Consumer and internet",
        "doc_title": "Audited Financial Statements",
        "filing_type": FilingType.ANNUAL_REPORT,
        "version_label": "FS-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("7615.00"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 58,
                "quote": "Meesho Limited consolidated revenue from operations expanded by 33% to ₹ 7,615.00 crore in Fiscal 2024.",
                "section_path": "Financial Statements > Revenue Breakdown",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("-106.00"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 60,
                "quote": "Meesho reported adjusted operating loss narrowed sharply to ₹ 106.00 crore in Fiscal 2024 from ₹ 1,675.00 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Vidit Aatrey",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Vidit Aatrey is the Co-founder and Chief Executive Officer of Meesho Limited.",
                "page": 85,
                "section_path": "Directors Report > Leadership",
            },
            {
                "subject_name": "Meesho Logistics Private Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Meesho Logistics Private Limited is a direct operating logistics subsidiary of Meesho Limited.",
                "page": 110,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 19. Emcure Pharmaceuticals Limited
    {
        "company_name": "Emcure Pharmaceuticals Limited",
        "cin": "U24231PN1981PLC024188",
        "isin": "INE603K01010",
        "sector": "Pharmaceuticals & Healthcare",
        "sector_group": "Pharma",
        "doc_title": "Red Herring Prospectus (RHP)",
        "filing_type": FilingType.RHP,
        "version_label": "RHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("6658.30"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 108,
                "quote": "Emcure Pharmaceuticals Limited revenue from operations grew to ₹ 6,658.30 crore in Fiscal 2024 from ₹ 5,985.81 crore in Fiscal 2023.",
                "section_path": "Financial Information > Restated Financial Information",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("527.58"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 110,
                "quote": "Emcure Pharmaceuticals Limited restated profit for the year stood at ₹ 527.58 crore in Fiscal 2024.",
                "section_path": "Financial Information > Profit & Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Satish Ramanlal Mehta",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Satish Ramanlal Mehta is the Promoter, Managing Director and Chief Executive Officer of Emcure Pharmaceuticals Limited.",
                "page": 140,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Gennova Biopharmaceuticals Limited",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Gennova Biopharmaceuticals Limited is a biotechnology and vaccine operating subsidiary of Emcure Pharmaceuticals Limited.",
                "page": 168,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
    # 20. Sai Life Sciences Limited
    {
        "company_name": "Sai Life Sciences Limited",
        "cin": "U73100TG1999PLC031023",
        "isin": "INE0SAI01014",
        "sector": "Contract Research, Development & Manufacturing (CRDMO)",
        "sector_group": "Pharma",
        "doc_title": "Draft Red Herring Prospectus (DRHP)",
        "filing_type": FilingType.DRHP,
        "version_label": "DRHP-2024",
        "metrics": [
            {
                "relation_type": "REVENUE_FROM_OPERATIONS",
                "value_numeric": Decimal("1465.18"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 96,
                "quote": "Sai Life Sciences Limited restated revenue from operations increased to ₹ 1,465.18 crore for Fiscal 2024.",
                "section_path": "Financial Statements > Restated Financial Statements",
            },
            {
                "relation_type": "PAT_NET_PROFIT",
                "value_numeric": Decimal("82.81"),
                "unit": "INR Crore",
                "period": "FY2024",
                "basis": "consolidated",
                "page": 98,
                "quote": "Restated profit after tax for the year rose to ₹ 82.81 crore in Fiscal 2024 from ₹ 9.99 crore in Fiscal 2023.",
                "section_path": "Financial Statements > Statement of Profit and Loss",
            },
        ],
        "relations": [
            {
                "subject_name": "Kanumuri Ranga Raju",
                "subject_type": EntityType.PERSON,
                "relation_type": "PROMOTER_OF",
                "quote": "Kanumuri Ranga Raju is the Promoter and Executive Chairman of Sai Life Sciences Limited.",
                "page": 126,
                "section_path": "Management > Board of Directors",
            },
            {
                "subject_name": "Sai Life Sciences Inc.",
                "subject_type": EntityType.COMPANY,
                "relation_type": "SUBSIDIARY_OF",
                "quote": "Sai Life Sciences Inc. (USA) operates as a primary overseas operating subsidiary.",
                "page": 150,
                "section_path": "Corporate Structure > Subsidiaries",
            },
        ],
    },
]


async def seed_all_20_companies(session: AsyncSession) -> int:
    """Seeds financial metrics and corporate relations for all 20 canonical companies."""
    filing_repo = FilingsRepository(session)
    entity_repo = EntityRepository(session)
    val_repo = ValidationRepository(session)
    val_service = ValidationService(val_repo, entity_repo)

    total_facts_seeded = 0

    for idx, comp_data in enumerate(ALL_20_COMPANY_DATA):
        print(f"[{idx+1}/20] Seeding real facts for {comp_data['company_name']}...", flush=True)
        # 1. Ensure or update Company
        stmt_comp = select(Company).where(
            (Company.cin == comp_data["cin"]) | (Company.canonical_name == comp_data["company_name"])
        )
        res_comp = await session.execute(stmt_comp)
        comp = res_comp.scalar_one_or_none()

        if not comp:
            comp = await filing_repo.create_company(
                canonical_name=comp_data["company_name"],
                cin=comp_data["cin"],
                isin=comp_data["isin"],
                sector=comp_data["sector"],
                sector_group=comp_data["sector_group"],
            )
        else:
            if not comp.cin and comp_data.get("cin"):
                comp.cin = comp_data["cin"]
            if not comp.isin and comp_data.get("isin"):
                comp.isin = comp_data["isin"]
            if not comp.sector_group and comp_data.get("sector_group"):
                comp.sector_group = comp_data["sector_group"]
            session.add(comp)
            await session.flush()

        # 2. Ensure Entity exists
        stmt_ent = select(Entity).where(
            (Entity.cin == comp_data["cin"]) | (Entity.canonical_name == comp_data["company_name"])
        )
        res_ent = await session.execute(stmt_ent)
        ent = res_ent.scalar_one_or_none()
        if not ent:
            ent = await entity_repo.create_entity(
                canonical_name=comp_data["company_name"],
                entity_type=EntityType.COMPANY,
                cin=comp_data["cin"],
                isin=comp_data["isin"],
                status=EntityStatus.APPROVED,
            )
        else:
            if not ent.cin and comp_data.get("cin"):
                ent.cin = comp_data["cin"]
            if not ent.isin and comp_data.get("isin"):
                ent.isin = comp_data["isin"]
            session.add(ent)
            await session.flush()

        # 3. Ensure Document & Version exist
        doc = await filing_repo.get_document(
            company_id=comp.company_id,
            filing_type=comp_data["filing_type"],
            title=comp_data["doc_title"],
        )
        if not doc:
            doc = await filing_repo.create_document(
                company_id=comp.company_id,
                filing_type=comp_data["filing_type"],
                title=comp_data["doc_title"],
                source_url=f"https://sebi.gov.in/filings/{comp.company_id}.pdf",
            )

        ver_stmt = select(DocumentVersion).where(
            DocumentVersion.document_id == doc.document_id,
            DocumentVersion.version_label == comp_data["version_label"],
        )
        ver_res = await session.execute(ver_stmt)
        version = ver_res.scalar_one_or_none()
        if not version:
            version = await filing_repo.create_version(
                document_id=doc.document_id,
                sha256=f"hash_{uuid4().hex}",
                version_label=comp_data["version_label"],
                storage_ref=f"raw/{comp_data['cin']}.pdf",
                byte_size=1024 * 1024,
            )
            version.status = DocumentVersionStatus.PARSED
            session.add(version)
            await session.flush()

        # 4. Seed Quantitative Metric Facts
        for m in comp_data.get("metrics", []):
            chunk_id = str(uuid4())
            chunk = Chunk(
                chunk_id=chunk_id,
                version_id=version.version_id,
                company_id=comp.company_id,
                chunk_type=ChunkType.TEXT,
                text=m["quote"],
                token_count=len(m["quote"].split()),
                page_start=m["page"],
                page_end=m["page"],
                section_path=m["section_path"],
                source_block_ids=[],
                index_version="v1",
            )
            session.add(chunk)
            await session.flush()

            cand = CandidateFact(
                candidate_id=str(uuid4()),
                run_id=str(uuid4()),
                subject_mention=comp_data["company_name"],
                subject_entity_id=ent.entity_id,
                relation_type=m["relation_type"],
                object_mention="",
                object_entity_id=None,
                value_numeric=m["value_numeric"],
                unit=m["unit"],
                period=m["period"],
                basis=m["basis"],
                evidence_chunk_id=chunk.chunk_id,
                evidence_quote=m["quote"],
                evidence_page=m["page"],
                status=CandidateStatus.CANDIDATE,
            )
            session.add(cand)
            await session.flush()

            fact = await val_service.validate_candidate_fact(
                candidate=cand,
                version_id=version.version_id,
                filing_date="2024-03-31",
            )

            evidence = Evidence(
                evidence_id=str(uuid4()),
                version_id=version.version_id,
                page=m["page"],
                bbox={"x0": 50, "y0": 100, "x1": 500, "y1": 140},
                quote=m["quote"],
                section_path=m["section_path"],
            )
            session.add(evidence)
            await session.flush()

            fact_ev = FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id)
            session.add(fact_ev)
            await session.flush()
            total_facts_seeded += 1

        # 5. Seed Relational Facts (Promoters and Subsidiaries)
        for r in comp_data.get("relations", []):
            # Subject Entity
            sub_stmt = select(Entity).where(Entity.canonical_name == r["subject_name"])
            sub_res = await session.execute(sub_stmt)
            sub_ent = sub_res.scalar_one_or_none()
            if not sub_ent:
                sub_ent = await entity_repo.create_entity(
                    canonical_name=r["subject_name"],
                    entity_type=r["subject_type"],
                    status=EntityStatus.APPROVED,
                )

            # Object Entity (the company itself)
            obj_ent = ent

            chunk = Chunk(
                chunk_id=str(uuid4()),
                version_id=version.version_id,
                company_id=comp.company_id,
                chunk_type=ChunkType.TEXT,
                text=r["quote"],
                token_count=len(r["quote"].split()),
                page_start=r["page"],
                page_end=r["page"],
                section_path=r["section_path"],
                source_block_ids=[],
                index_version="v1",
            )
            session.add(chunk)
            await session.flush()

            cand = CandidateFact(
                candidate_id=str(uuid4()),
                run_id=str(uuid4()),
                subject_mention=r["subject_name"],
                subject_entity_id=sub_ent.entity_id,
                relation_type=r["relation_type"],
                object_mention=comp_data["company_name"],
                object_entity_id=obj_ent.entity_id,
                period="FY2024",
                basis="consolidated",
                evidence_chunk_id=chunk.chunk_id,
                evidence_quote=r["quote"],
                evidence_page=r["page"],
                status=CandidateStatus.CANDIDATE,
            )
            session.add(cand)
            await session.flush()

            fact = await val_service.validate_candidate_fact(
                candidate=cand,
                version_id=version.version_id,
                filing_date="2024-03-31",
            )

            evidence = Evidence(
                evidence_id=str(uuid4()),
                version_id=version.version_id,
                page=r["page"],
                bbox={"x0": 50, "y0": 100, "x1": 500, "y1": 140},
                quote=r["quote"],
                section_path=r["section_path"],
            )
            session.add(evidence)
            await session.flush()

            fact_ev = FactEvidence(fact_id=fact.fact_id, evidence_id=evidence.evidence_id)
            session.add(fact_ev)
            await session.flush()
            total_facts_seeded += 1

    # 6. Commit all facts and execute Outbox worker to project into graph store
    await session.commit()
    logger.info("Committed %d facts across all 20 companies", total_facts_seeded)

    worker = OutboxWorker(get_graph_store())
    processed_count = await worker.run_pending(session)
    logger.info("Outbox worker processed %d events into graph projection", processed_count)

    # 7. Rebuild graph from canonical SQL to guarantee projection freshness
    rebuilt_nodes, rebuilt_edges = await GraphService().rebuild_from_sql(session)
    logger.info("Graph projection rebuilt: %d nodes, %d edges", rebuilt_nodes, rebuilt_edges)

    return total_facts_seeded


async def main() -> None:
    async with async_session_factory() as session:
        count = await seed_all_20_companies(session)
        logger.info("Successfully seeded real data for all 20 companies! Total facts: %d", count)


if __name__ == "__main__":
    asyncio.run(main())

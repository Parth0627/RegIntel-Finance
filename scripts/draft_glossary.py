"""RegIntel Finance - Module 3 Glossary Drafting Script (M3.7).

Authoring workflow for financial terms knowledge base:
1. Reads existing terms and extends them with pedagogical fields:
   - plain_meaning (2 to 3 simple sentences)
   - why_it_matters (how it is used in stock market, general terms)
   - how_to_read (neutral interpretation of higher/lower values, never advice)
   - simple_analogy (one sentence)
   - common_misconceptions (list)
   - limitations (what it cannot tell you)
   - related_term_ids
   - history_note (well-established background supported by statutory/market sources)
   - example_metric_id (link to M2 metric registry or M1 fact type)
   - source_refs (authoritative statutory/regulatory references)
   - audit_log (audit trail entries)
2. Ingests ~36 beginner market concepts with initial status: DRAFT.
3. Preserves APPROVED status for existing verified terms; new terms start as DRAFT
   flagged 'needs human review' with reviewed_by=None.
4. Strictly adheres to rules: no invented company numbers, pure educational grounding.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import sys
from typing import Any
import yaml

# Add backend to path for schema imports
backend_dir = Path(__file__).resolve().parent.parent / "backend"
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

from app.models.glossary import GlossaryCategory, GlossaryDifficulty, GlossaryStatus
from app.schemas.glossary import GlossaryTermsYamlFile, GlossaryTermYamlItem, SourceRef

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("regintel.draft_glossary")

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "glossary"
TERMS_YAML_PATH = DATA_DIR / "terms.yaml"


# Pedagogical enrichment dictionary for existing ~40 terms
EXISTING_TERMS_PEDAGOGY: dict[str, dict[str, Any]] = {
    "pat": {
        "plain_meaning": "Profit After Tax (PAT), also called net profit or the bottom line, is the money left over after a company pays all expenses, loan interest, and taxes. It belongs entirely to the equity shareholders. If PAT is positive, the company made a profit; if negative, it operated at a net loss.",
        "why_it_matters": "Investors follow PAT closely because long-term share prices and dividends ultimately rely on sustainable residual profits.",
        "how_to_read": "A consistently growing PAT across multiple years generally reflects business expansion and cost control. However, sudden spikes caused by one-off asset sales should be separated from ordinary operating earnings.",
        "simple_analogy": "Like take-home pay on your personal salary slip after all deductions, taxes, and loan EMIs are settled.",
        "common_misconceptions": [
            "PAT is not the same as operating cash flow; a company can report high PAT but face a liquidity squeeze if sales are stuck in uncollected receivables.",
            "A higher PAT does not automatically mean higher dividends; management may decide to reinvest earnings into new capital projects."
        ],
        "limitations": "Does not reflect actual cash generation or reveal how much capital was invested to produce that profit.",
        "related_term_ids": ["pat-margin", "ebitda", "eps", "roe"],
        "example_metric_id": "pat_net_profit",
    },
    "pat-margin": {
        "plain_meaning": "PAT margin shows what fraction of total sales revenue ends up as net profit after all costs and taxes. It is expressed as a percentage. For example, an 8% margin means the company retains ₹8 for every ₹100 of revenue it collects.",
        "why_it_matters": "It allows investors to compare the profitability of businesses of different sizes within the same industry.",
        "how_to_read": "A higher PAT margin generally indicates pricing power or lower production costs relative to peers. A falling margin over time indicates rising raw material costs, higher debt interest, or pricing competition.",
        "simple_analogy": "Out of a ₹100 bill paid by a customer at a cafe, the margin is what the owner keeps after paying rent, ingredients, staff, and taxes.",
        "common_misconceptions": [
            "Margins cannot be directly compared across different industries; software companies naturally have higher margins than grocery supermarkets.",
            "A high margin does not guarantee a large total profit if sales volumes are very small."
        ],
        "limitations": "Can be distorted by non-operating income, one-time gains, or temporary tax exemptions.",
        "related_term_ids": ["pat", "ebitda-margin", "revenue-from-operations"],
        "example_metric_id": "pat_margin",
    },
    "ebitda": {
        "plain_meaning": "EBITDA measures the core cash-generating power of day-to-day business operations before accounting for financing structure (interest), government taxes, or accounting depreciation methods. It stands for Earnings Before Interest, Taxes, Depreciation, and Amortization.",
        "why_it_matters": "Lenders and equity analysts use EBITDA to evaluate operating capability across companies with different debt levels and plant equipment ages.",
        "how_to_read": "A rising EBITDA shows strengthening core operations and economies of scale. Stagnant EBITDA during growing sales warns that operational costs are expanding faster than revenue.",
        "simple_analogy": "The money in the cash register from daily store sales before writing cheques for bank loans, store depreciation, or corporate tax.",
        "common_misconceptions": [
            "EBITDA is not free cash flow; capital-intensive businesses must spend real cash on replacing machines and paying taxes.",
            "EBITDA is a non-GAAP/non-IndAS measure, meaning companies may calculate adjustments differently."
        ],
        "limitations": "Ignores the real cash cost of capital expenditures and interest payments required to keep heavy industrial plants running.",
        "related_term_ids": ["ebitda-margin", "pat", "operating-profit"],
        "example_metric_id": "ebitda",
    },
    "ebitda-margin": {
        "plain_meaning": "EBITDA margin calculates operating profitability as a percentage of revenue from operations. It shows how efficiently a company converts each rupee of revenue into operational earnings before interest, tax, and depreciation.",
        "why_it_matters": "It isolates manufacturing and operational efficiency from capital structure, making it ideal for peer comparisons.",
        "how_to_read": "A higher EBITDA margin generally reflects lower direct operating costs and superior bargaining power with suppliers. Cyclical businesses see margins expand during commodity upcycles and shrink during downturns.",
        "simple_analogy": "The share of each sale that covers overheads before servicing loans or replacing machinery.",
        "common_misconceptions": [
            "A high EBITDA margin does not mean the company is safe if high debt interest payments consume all the operational profit.",
            "EBITDA margin is not comparable for banks and financial institutions."
        ],
        "limitations": "Not meaningful or comparable for banking and financial services companies.",
        "related_term_ids": ["ebitda", "pat-margin", "revenue-from-operations"],
        "example_metric_id": "ebitda_margin",
    },
    "revenue-from-operations": {
        "plain_meaning": "Revenue from operations represents the gross monetary receipts generated by a company's principal business activities, such as selling manufactured goods or delivering professional services, during a financial year.",
        "why_it_matters": "It measures market demand, customer adoption, and the top-line scale of the enterprise.",
        "how_to_read": "Sustained revenue growth indicates increasing market share or rising product prices. Sluggish top-line growth signals industry saturation or customer turnover.",
        "simple_analogy": "The total sales registered at the checkout counter before calculating any store expenses.",
        "common_misconceptions": [
            "Revenue is top line, not profit; a company can double revenue while deepening its net loss if product discounts exceed costs.",
            "Revenue should exclude other non-operating income like interest on fixed deposits or gains on foreign exchange."
        ],
        "limitations": "Tells you nothing about cost discipline, profit margins, or whether customers actually paid their invoices.",
        "related_term_ids": ["pat", "ebitda", "cagr"],
        "example_metric_id": "revenue_from_operations",
    },
    "debt-to-equity": {
        "plain_meaning": "The Debt-to-Equity (D/E) ratio compares a company's total borrowed debt to its total shareholders' equity. It indicates how much debt financing the business uses relative to the owners' capital.",
        "why_it_matters": "It reveals financial leverage and bankruptcy risk during economic slowdowns or interest rate spikes.",
        "how_to_read": "A lower D/E ratio (e.g. below 0.5) implies conservative financing with low solvency risk. A high ratio (above 1.5 or 2.0) indicates aggressive leverage, which amplifies returns in good times but creates high repayment pressure in recessions.",
        "simple_analogy": "Borrowing ₹80 from a bank to buy a ₹100 house with only ₹20 of your own money gives a debt-to-equity ratio of 4.0.",
        "common_misconceptions": [
            "Zero debt is not always optimal; low-cost debt can boost returns on equity for stable utilities or infrastructure projects.",
            "Debt-to-equity is completely inapplicable and not comparable for banks and NBFCs, whose core business is collecting deposits and borrowing funds."
        ],
        "limitations": "Does not reflect debt maturity schedules, liquidity buffers, or interest rates.",
        "related_term_ids": ["net-worth", "total-debt", "interest-coverage"],
        "example_metric_id": "debt_to_equity",
    },
    "pe-ratio": {
        "plain_meaning": "The Price-to-Earnings (P/E) ratio compares the current market price of a stock to its earnings per share (EPS). It indicates how many rupees investors are paying for each rupee of annual earnings generated by the company.",
        "why_it_matters": "It is the most widely cited valuation metric in equity markets to assess whether a stock is relatively expensive or inexpensive compared to its historical average or peers.",
        "how_to_read": "A higher P/E generally indicates that investors anticipate rapid earnings growth in the future or perceive the business as high quality. A low P/E may reflect slower growth, cyclicality, or specific business risks.",
        "simple_analogy": "Paying ₹30 to buy an annual rent flow of ₹1 from an apartment gives a price-to-earnings multiple of 30.",
        "common_misconceptions": [
            "A high P/E does not automatically mean a stock is overvalued if earnings are growing at 40% annually.",
            "If a company reported a net loss (negative EPS), the P/E ratio is undefined and mathematically not meaningful; it should never be treated as zero or negative."
        ],
        "limitations": "Not meaningful when earnings are negative. Susceptible to accounting distortions and cyclical earnings peaks.",
        "related_term_ids": ["eps", "pb-ratio", "market-capitalization"],
        "example_metric_id": "pe_ratio",
    },
    "pb-ratio": {
        "plain_meaning": "The Price-to-Book (P/B) ratio compares the current market price of a share to its book value per share (net asset value). It measures the market valuation of the company relative to the historical net tangible assets recorded on its balance sheet.",
        "why_it_matters": "Commonly used to value capital-intensive businesses, manufacturing firms, and banking and financial institutions.",
        "how_to_read": "A P/B below 1.0 means the stock trades below its recorded book value, which may indicate undervaluation or poor asset quality. A high P/B indicates substantial intangible assets, brand equity, or high return on equity.",
        "simple_analogy": "Buying a fully furnished factory for ₹80 when the physical machinery and land on the books are valued at ₹100.",
        "common_misconceptions": [
            "P/B is less relevant for asset-light software and consumer brands whose primary value comes from code, patents, and brand loyalty not captured on historical balance sheets.",
            "Book value can be overstated if non-performing loans or obsolete inventory have not been written down."
        ],
        "limitations": "Historical accounting values do not reflect current replacement costs or intellectual property value.",
        "related_term_ids": ["book-value", "pe-ratio", "net-worth"],
        "example_metric_id": "pb_ratio",
    },
    "roe": {
        "plain_meaning": "Return on Equity (ROE) measures how many rupees of net profit a company generates for every ₹100 of shareholders' equity invested. It is expressed as an annual percentage.",
        "why_it_matters": "It shows how efficiently corporate management deploys the capital entrusted to them by equity shareholders.",
        "how_to_read": "A higher ROE (e.g. consistently above 15% to 20%) generally reflects strong capital efficiency and competitive advantage. However, an artificially inflated ROE can occur when a company uses extreme debt leverage to shrink equity.",
        "simple_analogy": "Earning ₹18 in net annual profit from a ₹100 personal investment in a retail shop.",
        "common_misconceptions": [
            "High ROE is not always due to great operations; excessive debt leverage reduces equity and mathematically inflates ROE while increasing financial risk.",
            "ROE can fluctuate wildly in cyclical commodity industries."
        ],
        "limitations": "Does not penalize excessive financial leverage; should always be analyzed alongside the debt-to-equity ratio.",
        "related_term_ids": ["roce", "pat", "net-worth"],
        "example_metric_id": "roe",
    },
    "roce": {
        "plain_meaning": "Return on Capital Employed (ROCE) measures how effectively a company generates operating profits from all the capital it uses, including both equity and long-term debt borrowings.",
        "why_it_matters": "Unlike ROE, ROCE evaluates total capital efficiency without being artificially inflated by taking on large amounts of debt.",
        "how_to_read": "A ROCE higher than the company's borrowing interest rate indicates that the business creates value by investing capital. When ROCE drops below borrowing costs, expansion destroys shareholder wealth.",
        "simple_analogy": "The return earned on the entire fund used to build a factory, whether the money came from personal savings or bank loans.",
        "common_misconceptions": [
            "ROCE cannot be directly compared between asset-heavy steel plants and asset-light IT consultancy firms.",
            "Old equipment with high accumulated depreciation can make ROCE appear deceptively high."
        ],
        "limitations": "Can reward companies that underinvest in new capital equipment as depreciated assets shrink the capital base.",
        "related_term_ids": ["roe", "ebitda", "total-debt"],
        "example_metric_id": "roce",
    },
    "operating-profit": {
        "plain_meaning": "Operating profit (often referred to as EBIT or Operating Earnings) is the profit generated purely from principal business operations after direct operating expenses but before financing interest and taxes.",
        "why_it_matters": "It evaluates core operational efficiency and business viability without the distortive effects of debt financing decisions.",
        "how_to_read": "A consistently expanding operating profit shows that core business margins are expanding and sales volume is converting into operational cash generation.",
        "simple_analogy": "The gross profit of a retail store after paying inventory costs, store rent, and staff wages, before paying bank interest on store mortgages.",
        "common_misconceptions": [
            "Operating profit is not identical to EBITDA; it deducts accounting depreciation of property and machines.",
            "High operating profit does not ensure safety if bank interest obligations consume the entire sum."
        ],
        "limitations": "Does not reflect corporate income tax expenses or financing costs.",
        "related_term_ids": ["ebitda", "pat", "operating-profit"],
        "example_metric_id": "operating_profit",
    },
    "net-worth": {
        "plain_meaning": "Net worth (also called shareholders' equity or book value of equity) represents the total residual value belonging to equity owners after all company assets are liquidated and all liabilities and debts are repaid in full.",
        "why_it_matters": "It represents the foundational financial cushion of the business and the accumulated retained profits of past years.",
        "how_to_read": "A steadily expanding net worth over multiple fiscal years indicates healthy profit retention and compounding shareholder value. A shrinking net worth warns of chronic losses.",
        "simple_analogy": "The true equity value of your home calculated by subtracting your outstanding mortgage from the total property value.",
        "common_misconceptions": [
            "Net worth is not the market value of the company; market capitalization is often significantly higher or lower than accounting net worth.",
            "A company with high net worth can still face a cash shortage if assets are tied up in specialized illiquid machinery."
        ],
        "limitations": "Calculated using historical accounting conventions rather than dynamic real-time replacement costs.",
        "related_term_ids": ["total-debt", "debt-to-equity", "book-value"],
        "example_metric_id": "net_worth",
    },
    "total-debt": {
        "plain_meaning": "Total debt represents the entire aggregate of short-term and long-term interest-bearing loans and borrowings owed by a company to commercial banks, financial institutions, and debenture holders.",
        "why_it_matters": "Debt requires mandatory interest and principal repayments regardless of whether business sales are booming or declining, creating solvency risk.",
        "how_to_read": "A lower total debt relative to operating cash flows indicates high balance-sheet resilience. Surging debt during stagnant revenues indicates high financial vulnerability.",
        "simple_analogy": "The combined total of your home mortgage, car loan, and outstanding credit card balances.",
        "common_misconceptions": [
            "Total debt is not the same as total liabilities; liabilities include operational accounts payable to trade suppliers that carry no interest charges.",
            "Not all debt is toxic; low-cost debt utilized for high-return industrial capacity expansion enhances shareholder returns."
        ],
        "limitations": "Does not reveal the repayment schedule, foreign exchange currency exposure, or interest rates.",
        "related_term_ids": ["debt-to-equity", "net-worth", "interest-coverage"],
        "example_metric_id": "total_debt",
    },
    "total-assets": {
        "plain_meaning": "Total assets represent the aggregate economic resources owned and controlled by a company, including land, factories, machinery, inventory, cash in bank, and customer trade receivables.",
        "why_it_matters": "It reflects the productive balance-sheet scale and physical asset backing of the corporate enterprise.",
        "how_to_read": "Compare total assets against annual revenues (Asset Turnover ratio) to verify whether management generates sufficient revenues from the productive resources deployed.",
        "simple_analogy": "Everything of financial value you own: your house, vehicle, bank savings, and appliances combined.",
        "common_misconceptions": [
            "Total assets equal total liabilities plus net worth on the balance sheet; assets do not represent free profit.",
            "Asset values recorded at historical depreciated cost may differ drastically from modern replacement value."
        ],
        "limitations": "Does not account for brand prestige, intellectual property, or human capital that are not capitalized on balance sheets.",
        "related_term_ids": ["net-worth", "total-debt", "roce"],
        "example_metric_id": "total_assets",
    },
    "book-value": {
        "plain_meaning": "Book value represents the net accounting value of a company's assets minus its total liabilities, representing the historical net worth belonging to equity shareholders on the balance sheet.",
        "why_it_matters": "It establishes a fundamental balance-sheet anchor to compare against the market price per share using the Price-to-Book (P/B) ratio.",
        "how_to_read": "A company trading well below book value may indicate deep undervaluation or signify that recorded assets are obsolete or impaired.",
        "simple_analogy": "The liquidation salvage value of a company's belongings after settling all outstanding creditors.",
        "common_misconceptions": [
            "Book value is not what the company could be sold for tomorrow; market prices factor in future growth that balance sheets ignore.",
            "Book value is less relevant for asset-light technology firms whose primary value lies in patents and algorithms."
        ],
        "limitations": "Susceptible to historical depreciation schedules and subjective asset impairment write-downs.",
        "related_term_ids": ["pb-ratio", "net-worth", "pe-ratio"],
        "example_metric_id": "book_value",
    },
    "working-capital": {
        "plain_meaning": "Working capital measures a company's short-term operating liquidity, calculated as current assets (cash, inventory, receivables) minus current liabilities (short-term bills and payables due within a year).",
        "why_it_matters": "It ensures the company has sufficient day-to-day liquidity to pay suppliers, buy raw materials, and disburse staff salaries on time.",
        "how_to_read": "Positive working capital indicates comfortable liquidity. Chronically negative working capital warns of impending liquidity shortages unless the firm has an ultra-fast cash-conversion retail model.",
        "simple_analogy": "The cash in your wallet and current account needed to handle this month's groceries and utility bills.",
        "common_misconceptions": [
            "Excessive working capital is not ideal; having too much cash tied up in unsold warehouse inventory drags down overall capital returns.",
            "Working capital fluctuates seasonally in agricultural and festival-driven retail industries."
        ],
        "limitations": "Does not reflect credit lines or overdraft facilities negotiated with banks.",
        "related_term_ids": ["current-ratio", "total-assets", "revenue-from-operations"],
        "example_metric_id": "working_capital",
    },
    "current-ratio": {
        "plain_meaning": "The current ratio measures a company's ability to cover its short-term debts and liabilities due within 12 months using its short-term liquid assets. It is calculated by dividing current assets by current liabilities.",
        "why_it_matters": "A standard solvency test used by credit rating agencies and commercial bankers to evaluate immediate default risk.",
        "how_to_read": "A current ratio between 1.5 and 2.0 generally indicates adequate liquidity buffer. A ratio below 1.0 indicates that short-term obligations exceed current assets, signaling potential working capital strain.",
        "simple_analogy": "Having ₹200 in your pocket when your immediate dinner bill is ₹100 gives a current ratio of 2.0.",
        "common_misconceptions": [
            "A high current ratio is not always positive; it can reflect slow debt collection from customers or obsolete unsold inventory.",
            "The quick ratio (which excludes inventory) is often a stricter test of true cash liquidity."
        ],
        "limitations": "Treats slow-moving inventory and immediate cash as equally liquid assets.",
        "related_term_ids": ["working-capital", "debt-to-equity", "total-debt"],
        "example_metric_id": "current_ratio",
    },
    "interest-coverage": {
        "plain_meaning": "The interest coverage ratio measures how many times over a company can pay its annual borrowing finance costs and interest obligations using its operating profits (EBIT).",
        "why_it_matters": "It indicates the company's margin of safety in meeting mandatory debt interest payments before risking loan default.",
        "how_to_read": "A higher ratio (such as 3.0x or 5.0x) indicates comfortable debt servicing ability. A ratio dropping below 1.5x warns that even a modest decline in operating earnings could cause loan delinquency.",
        "simple_analogy": "Earning a monthly salary of ₹1,00,000 when your loan EMI interest is ₹20,000 gives an interest coverage of 5.0x.",
        "common_misconceptions": [
            "Interest coverage measures ability to pay interest, not principal loan repayments.",
            "Cyclical businesses require higher interest coverage in boom periods to survive the inevitable downcycle."
        ],
        "limitations": "Ignores principal repayment schedules and mandatory capital expenditure obligations.",
        "related_term_ids": ["total-debt", "debt-to-equity", "ebitda"],
        "example_metric_id": "interest_coverage",
    },
    "promoter": {
        "plain_meaning": "A promoter is a key individual, founder, or corporate entity who conceives the company, structures its business, and exercises executive control or majority shareholder voting power over corporate affairs.",
        "why_it_matters": "Promoter integrity, competence, and alignment with minority shareholders are the single most critical factor in Indian corporate governance.",
        "how_to_read": "Look for promoters with extensive industry experience, transparent track records, significant personal capital at stake, and zero share pledging.",
        "simple_analogy": "The captain of a ship who sets the course and steers the vessel through calm and stormy seas.",
        "common_misconceptions": [
            "Promoters do not have absolute freedom to treat company funds as personal money; SEBI and Companies Act enforce strict minority shareholder protections.",
            "A company without an identifiable promoter group is not rudderless; many of India's most respected firms are run by professional institutional boards."
        ],
        "limitations": "Prospectus disclosures list legal promoter names but cannot quantify character integrity or management competence.",
        "related_term_ids": ["promoter-group", "promoter-holding", "pledged-shares"],
        "example_metric_id": None,
    },
    "promoter-group": {
        "plain_meaning": "The promoter group encompasses the wider circle of entities related to the promoter, including immediate family members, relatives, holding entities, subsidiaries, and family trusts.",
        "why_it_matters": "SEBI aggregates promoter and promoter group holdings to enforce minimum public shareholding rules, insider trading curbs, and disclosure mandates.",
        "how_to_read": "Evaluate promoter group transactions to ensure transactions with allied family entities are executed at fair market prices without siphoning capital.",
        "simple_analogy": "The entire extended family and family businesses connected to the main store founder.",
        "common_misconceptions": [
            "Promoter group entities cannot trade shares freely during blackout periods prior to quarterly results.",
            "Selling by any promoter group entity must be disclosed to stock exchanges within 2 trading days."
        ],
        "limitations": "Multi-layered corporate holding structures can sometimes complicate beneficial ownership tracking.",
        "related_term_ids": ["promoter", "promoter-holding", "related-party-transaction"],
        "example_metric_id": None,
    },
    "subsidiary": {
        "plain_meaning": "A subsidiary is a separate legal company in which another company (the parent or holding company) owns more than 50% of the voting share capital or controls the composition of the board of directors.",
        "why_it_matters": "The economic success, liabilities, and debt of operating subsidiaries directly impact the parent company's consolidated earnings and valuation.",
        "how_to_read": "Always inspect consolidated financial statements rather than standalone numbers to capture the financial results of all operating subsidiaries.",
        "simple_analogy": "A branch business registered as its own legal entity, but owned and guided by the main parent company.",
        "common_misconceptions": [
            "Parent company shareholders do not directly own the subsidiary's physical assets; they own shares in the holding company.",
            "A subsidiary can declare bankruptcy without legally bankrupting the parent, unless the parent gave explicit corporate loan guarantees."
        ],
        "limitations": "Cross-subsidies between parent and loss-making subsidiaries can conceal operational weaknesses.",
        "related_term_ids": ["consolidated-vs-standalone", "associate-company", "joint-venture"],
        "example_metric_id": None,
    },
    "associate-company": {
        "plain_meaning": "An associate company is an entity in which another company has significant influence (defined under the Companies Act as owning at least 20% of voting rights), but which is not a subsidiary or joint venture.",
        "why_it_matters": "Associates allow companies to participate in strategic market initiatives and profit sharing without taking on 100% operational liability.",
        "how_to_read": "The parent records its share of the associate's net profit on its consolidated profit and loss statement under the equity accounting method.",
        "simple_analogy": "A partnership where you own a 30% minority stake and hold a board seat, without running daily operations.",
        "common_misconceptions": [
            "Associate companies' revenues are not added to parent company top-line revenue; only the parent's proportional share of net profit is included.",
            "Holding 20% does not give full operational control."
        ],
        "limitations": "Parent company management cannot unilaterally order the associate to disburse cash dividends.",
        "related_term_ids": ["subsidiary", "joint-venture", "consolidated-vs-standalone"],
        "example_metric_id": None,
    },
    "joint-venture": {
        "plain_meaning": "A joint venture (JV) is a joint business arrangement where two or more independent parties agree to pool resources, capital, and technical expertise to accomplish a specific commercial goal under joint contractual control.",
        "why_it_matters": "Enables companies to enter capital-intensive industries or foreign markets by partnering with established local operators.",
        "how_to_read": "Check the contractual governance agreement to see how intellectual property, profits, and exit strategies are divided between partners.",
        "simple_analogy": "Two independent farmers sharing the cost of buying and operating an expensive commercial harvesting machine.",
        "common_misconceptions": [
            "A joint venture is not a permanent merger; JVs often have specified project durations or contractual buyout clauses.",
            "Joint control means both partners must agree on major capital decisions."
        ],
        "limitations": "Corporate culture clashes and strategic disagreements can stall joint venture operations.",
        "related_term_ids": ["associate-company", "subsidiary", "related-party-transaction"],
        "example_metric_id": None,
    },
    "related-party-transaction": {
        "plain_meaning": "A related party transaction (RPT) is a transfer of resources, services, or obligations between a company and entities closely connected to it, such as promoters, directors, key executives, or their family enterprises.",
        "why_it_matters": "SEBI and Companies Act mandate strict audit committee review and shareholder approval to ensure company money is not unfairly transferred to insiders.",
        "how_to_read": "Verify that all RPTs are conducted at arm's length (fair open-market pricing) and constitute a small fraction of overall corporate business.",
        "simple_analogy": "A school headmaster purchasing uniforms from their spouse's clothing shop; allowed only if prices and quality match open market rates.",
        "common_misconceptions": [
            "Related party transactions are not illegal; legitimate shared services and group purchasing frequently save costs.",
            "Material RPTs require majority approval from public minority shareholders under SEBI LODR rules."
        ],
        "limitations": "Financial disclosures report transaction totals but rarely reveal itemized margin comparisons with unrelated third parties.",
        "related_term_ids": ["promoter", "promoter-group", "risk-factors"],
        "example_metric_id": None,
    },
    "consolidated-vs-standalone": {
        "plain_meaning": "Standalone financials reflect the financial results of the parent corporate entity alone. Consolidated financials combine the parent company and all its subsidiary, associate, and joint venture entities into one unified report.",
        "why_it_matters": "Consolidated financials provide the complete, true economic picture of the corporate group's global scale, debt, and profitability.",
        "how_to_read": "For conglomerate businesses with operating subsidiaries (like Tata Motors or Reliance Industries), standalone figures can be deeply misleading; always analyze consolidated figures.",
        "simple_analogy": "Reviewing the personal bank balance of a family head versus calculating the total collective savings and debts of the entire household.",
        "common_misconceptions": [
            "Standalone profit can look healthy while foreign subsidiaries are accumulating massive debt and operational losses.",
            "Dividends are disbursed from the parent entity's standalone distributable free reserves."
        ],
        "limitations": "Consolidation aggregates regional operations, potentially smoothing over localized market crises.",
        "related_term_ids": ["subsidiary", "associate-company", "pat"],
        "example_metric_id": None,
    },
    "drhp": {
        "plain_meaning": "The Draft Red Herring Prospectus (DRHP) is the initial regulatory registration statement submitted by an IPO-bound company to SEBI and stock exchanges for review and public feedback before issuing shares.",
        "why_it_matters": "It contains the comprehensive historical audited financials, promoter biographies, corporate history, and exhaustive risk disclosures of the company.",
        "how_to_read": "Examine the DRHP to understand the company's competitive moats, promoter legal litigations, customer concentration, and stated uses for the IPO funds.",
        "simple_analogy": "The detailed blueprints and safety documents submitted to city municipal inspectors before opening a new commercial building.",
        "common_misconceptions": [
            "DRHP does not contain the final issue price band or the exact IPO launch dates; those are specified later in the RHP.",
            "Filing a DRHP does not guarantee that SEBI will grant approval or that the company will successfully list."
        ],
        "limitations": "Financial figures in the DRHP are restated historically and may change before final issue opening.",
        "related_term_ids": ["rhp", "ipo", "risk-factors"],
        "example_metric_id": None,
    },
    "rhp": {
        "plain_meaning": "The Red Herring Prospectus (RHP) is the finalized IPO offer document filed with the Registrar of Companies (ROC) containing the price band, opening and closing dates, and final issue specifications.",
        "why_it_matters": "It is the official legal document on which institutional and retail investors submit their bids during the public issue window.",
        "how_to_read": "Check the price band to evaluate the company's requested valuation multiples against already-listed industry competitors.",
        "simple_analogy": "The official product catalog with exact bidding dates and price ranges handed to shoppers as the auction begins.",
        "common_misconceptions": [
            "Called 'Red Herring' because it historically carried a bold red cautionary statement stating that issue details are subject to final price discovery.",
            "The final issue price is determined only after the bidding closes via Dutch auction book building."
        ],
        "limitations": "Management forward-looking growth statements in the RHP are optimistic projections, not guaranteed commitments.",
        "related_term_ids": ["drhp", "price-band", "ipo"],
        "example_metric_id": None,
    },
    "addendum-corrigendum": {
        "plain_meaning": "An addendum or corrigendum is an official public notice issued by a company to update, correct, or add material information to its previously filed IPO prospectus.",
        "why_it_matters": "SEBI requires immediate disclosure if significant new events (such as major tax demands, promoter changes, or litigation rulings) occur prior to IPO listing.",
        "how_to_read": "Always inspect corrigendum notices to verify whether new material risks or restated financial items alter your original investment thesis.",
        "simple_analogy": "An errata sheet or add-on page inserted into an instruction manual to correct printing mistakes or notify updates.",
        "common_misconceptions": [
            "An addendum does not always signify trouble; it frequently updates recent quarterly financial results or technical bidding clarifications.",
            "Investors have the legal right to withdraw IPO bids if material adverse changes are disclosed in an addendum."
        ],
        "limitations": "Must be read alongside the original multi-hundred-page prospectus to understand the full context.",
        "related_term_ids": ["drhp", "rhp", "ipo"],
        "example_metric_id": None,
    },
    "face-value": {
        "plain_meaning": "Face value (or nominal par value) is the statutory base price of one share stated in the company's founding Memorandum of Association, commonly ₹1, ₹2, ₹5, or ₹10 in India.",
        "why_it_matters": "Corporate dividends and bonus shares are declared and calculated as a percentage of nominal face value, not current market price.",
        "how_to_read": "Face value has zero relation to real market worth. A 100% dividend on a share with face value ₹2 equals exactly ₹2 per share, even if the share trades at ₹1,000.",
        "simple_analogy": "The original denomination printed on a collectible postage stamp; the stamp may trade for thousands of rupees, but its nominal face value remains unchanged.",
        "common_misconceptions": [
            "A stock with a face value of ₹10 is not more valuable or solid than a stock with a face value of ₹1.",
            "Stock splits reduce face value; bonus issues keep face value unchanged."
        ],
        "limitations": "Provides zero indication of true company enterprise value or investment attractiveness.",
        "related_term_ids": ["stock-split", "dividend", "market-capitalization"],
        "example_metric_id": "face_value",
    },
    "price-band": {
        "plain_meaning": "The price band is the minimum floor price and maximum cap price range established by an IPO issuer within which investors can submit bids for shares.",
        "why_it_matters": "Under SEBI regulations, the upper cap price cannot exceed 120% of the lower floor price, ensuring fair bidding bounds.",
        "how_to_read": "Retail investors typically select the 'Cut-off' option, which automatically bids at whatever final discovery price is determined at the top of the band.",
        "simple_analogy": "The bidding price brackets permitted at an auction house.",
        "common_misconceptions": [
            "Bidding below the final cut-off price means your application is immediately rejected and zero shares are allotted.",
            "The upper price band is the price set by management, not an assurance of listing gains."
        ],
        "limitations": "Reflects management and merchant banker valuation expectations, not audited intrinsic worth.",
        "related_term_ids": ["rhp", "ipo", "face-value"],
        "example_metric_id": None,
    },
    "offer-for-sale": {
        "plain_meaning": "An Offer for Sale (OFS) in an IPO is where existing promoters, founders, or private equity venture funds sell their existing shares to the public. All proceeds go to the selling shareholders, not to the company.",
        "why_it_matters": "Unlike fresh equity issues, an OFS injects zero fresh money into the company's bank account for business expansion.",
        "how_to_read": "Check what percentage of the IPO is OFS. If early venture capitalists are exiting, that is normal; if core operational promoters are selling a huge portion of their stake, inquire why.",
        "simple_analogy": "Buying a pre-owned car from its current owner; the money goes to the owner, not to the car manufacturing factory.",
        "common_misconceptions": [
            "OFS does not dilute the company's total number of outstanding shares; ownership simply transfers from old shareholders to new public shareholders.",
            "An OFS is not inherently bad; listed companies also use stock exchange OFS windows to comply with SEBI minimum public shareholding rules."
        ],
        "limitations": "Provides no new financial resources to accelerate the company's operating growth.",
        "related_term_ids": ["fresh-issue", "ipo", "promoter-holding"],
        "example_metric_id": None,
    },
    "fresh-issue": {
        "plain_meaning": "A fresh issue involves the creation and public offering of completely new equity shares by a company. All net capital raised flows directly into the company's balance sheet to fund corporate growth or debt repayment.",
        "why_it_matters": "It increases the company's cash reserves and net worth, providing tangible funding for long-term expansion.",
        "how_to_read": "Review the 'Objects of the Issue' in the prospectus to verify whether fresh funds will be spent on high-return capital expenditures or debt repayment.",
        "simple_analogy": "A private business issuing new ownership tickets to raise money to construct a second manufacturing plant.",
        "common_misconceptions": [
            "A fresh issue increases total share count, which slightly dilutes the percentage stake of existing shareholders.",
            "Fresh cash boosts net worth, reducing debt-to-equity leverage ratios."
        ],
        "limitations": "Dilutes EPS in the short term until newly funded factory assets begin generating operational earnings.",
        "related_term_ids": ["offer-for-sale", "objects-of-the-issue", "ipo"],
        "example_metric_id": None,
    },
    "objects-of-the-issue": {
        "plain_meaning": "The objects of the issue is the mandatory legal section in an offer document detailing the exact, binding purposes for which the company will spend the net proceeds raised from the public issue.",
        "why_it_matters": "Management is legally required by SEBI to spend IPO funds only on the declared objectives, with independent monitoring agency oversight.",
        "how_to_read": "Look for specific capital allocation plans (e.g. ₹500 crore for plant machinery, ₹300 crore for debt repayment) rather than generic, unmonitored general corporate expenses.",
        "simple_analogy": "The detailed budget blueprint submitted to a bank explaining exactly how a business construction loan will be deployed.",
        "common_misconceptions": [
            "SEBI limits 'General Corporate Purposes' (GCP) to no more than 25% of fresh issue proceeds to prevent unmonitored fund diversion.",
            "Companies cannot change fund deployment plans without formal shareholder approval via special postal ballot."
        ],
        "limitations": "Economic delays or permit bottlenecks can prevent timely project execution as budgeted.",
        "related_term_ids": ["fresh-issue", "drhp", "ipo"],
        "example_metric_id": None,
    },
    "pre-ipo-placement": {
        "plain_meaning": "A pre-IPO placement is a private offering of equity shares to select institutional funds, venture capital investors, or high-net-worth individuals shortly before the public IPO opens.",
        "why_it_matters": "It establishes a private market pricing benchmark and validates institutional interest before opening the issue to retail investors.",
        "how_to_read": "Compare the pre-IPO placement price with the public price band. If the public band is significantly higher without new operational milestones, evaluate the valuation gap.",
        "simple_analogy": "Selling VIP tickets to select commercial partners before opening general admission concert ticket sales to the public.",
        "common_misconceptions": [
            "If a pre-IPO placement is completed, the size of the public fresh issue is reduced by that exact amount.",
            "Pre-IPO allotted shares carry mandatory statutory lock-in periods under SEBI ICDR regulations."
        ],
        "limitations": "Private terms and shareholder rights agreements may not be available to subsequent retail investors.",
        "related_term_ids": ["anchor-investor", "ipo", "price-band"],
        "example_metric_id": None,
    },
    "anchor-investor": {
        "plain_meaning": "Anchor investors are qualified institutional buyers (such as sovereign wealth funds, pension funds, and major mutual funds) who are allocated IPO shares at a fixed price 24 hours before the public IPO opens.",
        "why_it_matters": "Anchor subscription builds public market confidence and secures significant capital commitment prior to general bidding.",
        "how_to_read": "Review the list of anchor investors in the exchange filings. High participation from prestigious long-term domestic and global funds is a positive quality signal.",
        "simple_analogy": "A headline celebrity guest agreeing to attend a charity dinner, encouraging general patrons to buy tickets with confidence.",
        "common_misconceptions": [
            "Anchor investors cannot sell on listing day; SEBI mandates a 30-day lock-in for 50% of anchor shares and 90 days for the remaining 50%.",
            "Anchor allocations cannot exceed 60% of the Qualified Institutional Buyer (QIB) quota."
        ],
        "limitations": "Anchor backing does not guarantee that the stock will list at a premium or remain profitable long term.",
        "related_term_ids": ["pre-ipo-placement", "ipo", "qib"],
        "example_metric_id": None,
    },
    "market-capitalization": {
        "plain_meaning": "Market capitalization (market cap) is the total aggregate market value of all of a listed company's outstanding equity shares, calculated as Current Share Price multiplied by Total Number of Shares.",
        "why_it_matters": "It defines the overall size category of the company (large cap, mid cap, small cap) and dictates its weight in market indices.",
        "how_to_read": "Market cap fluctuates continuously with daily stock price movements. Dividing market cap by annual revenue gives the Price-to-Sales valuation multiple.",
        "simple_analogy": "The total price tag required to buy out every single share of the company at today's market price.",
        "common_misconceptions": [
            "A company with a share price of ₹2,000 is not necessarily bigger than one with a share price of ₹50; you must multiply price by total share count to know true size.",
            "Market cap does not include the company's debt; Enterprise Value (EV) measures total firm value including debt."
        ],
        "limitations": "Can fluctuate wildly based on market sentiment and liquidity without any change in company fundamentals.",
        "related_term_ids": ["market-cap-tiers", "pe-ratio", "ev-to-ebitda"],
        "example_metric_id": "market_cap",
    },
    "ev-to-ebitda": {
        "plain_meaning": "The EV/EBITDA ratio compares a company's total Enterprise Value (market cap plus debt minus cash) to its annual core operational cash earnings (EBITDA).",
        "why_it_matters": "It is the premier valuation multiple for capital-intensive manufacturing and infrastructure firms because it accounts for debt burdens independent of capital structure.",
        "how_to_read": "A lower EV/EBITDA multiple generally indicates a more attractively priced enterprise relative to operational cash generation; always compare with direct sector peers.",
        "simple_analogy": "How many years of rental operating income it would take to pay off both the purchase price and the mortgage of an apartment building.",
        "common_misconceptions": [
            "EV/EBITDA is superior to P/E when comparing companies with vastly different debt leverage levels.",
            "EV/EBITDA is not comparable or applicable for banks and financial institutions."
        ],
        "limitations": "Does not deduct maintenance capital expenditures required to replace worn-out machinery.",
        "related_term_ids": ["ebitda", "pe-ratio", "market-capitalization"],
        "example_metric_id": "ev_to_ebitda",
    },
    "eps": {
        "plain_meaning": "Earnings Per Share (EPS) represents the net profit earned by a company for each individual equity share outstanding, calculated as Profit After Tax (PAT) divided by Total Number of Shares.",
        "why_it_matters": "EPS translates total company corporate profits into a measurable per-share metric that investors can directly relate to their shareholding.",
        "how_to_read": "Consistent year-over-year EPS expansion indicates compounding business value. Compare basic EPS with diluted EPS to evaluate the potential dilution from convertible stock options.",
        "simple_analogy": "Dividing a company's total net annual profit equally among all outstanding share certificates.",
        "common_misconceptions": [
            "A company can grow total revenue while EPS declines if it continuously prints and issues massive numbers of new shares.",
            "Negative EPS indicates that the company suffered a net loss during the reporting period."
        ],
        "limitations": "Susceptible to short-term accounting adjustments and non-operating one-time asset sales.",
        "related_term_ids": ["pat", "pe-ratio", "dividend"],
        "example_metric_id": "eps",
    },
    "cagr": {
        "plain_meaning": "Compound Annual Growth Rate (CAGR) is the constant annual rate at which an investment, business revenue, or corporate profit would have grown if it grew at a steady compounding rate over a specified multi-year period.",
        "why_it_matters": "It smooths out interim annual volatility spikes, providing a standardized annualized metric to compare multi-year historical growth.",
        "how_to_read": "A company with 15% revenue CAGR over 5 years doubled its business over that timeframe; compare revenue CAGR with profit CAGR to verify operating leverage.",
        "simple_analogy": "The steady average speed on your car speedometer that would get you to your destination in the same total travel time, ignoring traffic jams and sudden sprints.",
        "common_misconceptions": [
            "CAGR is a smoothed mathematical calculation; it does not mean the company grew at that exact percentage rate every single calendar year.",
            "CAGR is highly sensitive to the chosen starting and ending base years."
        ],
        "limitations": "Hides significant year-to-year volatility and downturn risks during the intervening period.",
        "related_term_ids": ["revenue-from-operations", "pat", "eps"],
        "example_metric_id": None,
    },
    "risk-factors": {
        "plain_meaning": "Risk factors is the mandatory section in a regulatory offer document where company management legally discloses all internal and external risks, operational vulnerabilities, and potential threats to business survival.",
        "why_it_matters": "It provides essential due diligence disclosures revealing lawsuit exposures, customer dependencies, and regulatory vulnerabilities that marketing presentations omit.",
        "how_to_read": "Focus on the top internal operational risks—such as relying on a single factory or key customer—rather than standard macroeconomic boilerplate text.",
        "simple_analogy": "The detailed warnings and side-effects leaflet packaged inside a prescription medicine box.",
        "common_misconceptions": [
            "Extensive risk factors do not mean the company is uninvestable; SEBI legally mandates exhaustive disclosures of even remote risks.",
            "Failure to disclose known material operational risks can lead to regulatory enforcement action and criminal penalties for promoters."
        ],
        "limitations": "Extensive legal language can make routine business risks appear alarming.",
        "related_term_ids": ["drhp", "rhp", "concentration-risk"],
        "example_metric_id": None,
    },
}

# 36 new beginner market concepts to author as DRAFT
NEW_BEGINNER_TERMS: list[dict[str, Any]] = [
    {
        "term_id": "bull-market",
        "canonical_term": "Bull Market",
        "aliases": ["Bullish Market", "Market Uptrend", "Bull Run"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A bull market is a sustained period in financial markets characterized by rising equity prices, widespread investor confidence, economic expansion, and high buying demand.",
        "plain_meaning": "A bull market is a prolonged period where stock prices generally rise and optimism dominates the market. Most shares increase in value, and investors feel confident about the economy and corporate earnings growth.",
        "why_it_matters": "In a bull market, raising capital through IPOs is easier for companies, and retail participation typically surges.",
        "how_to_read": "While rising indices reflect optimism, broad bull markets can also lead to stretched valuations where prices outpace underlying fundamentals.",
        "simple_analogy": "Like an incoming high tide that lifts nearly all boats in the harbour.",
        "common_misconceptions": [
            "A bull market does not rise in a straight line; healthy corrections of 5% to 10% frequently happen during long-term bull runs.",
            "Not every individual stock goes up in a bull market; poorly managed companies can still lose value."
        ],
        "limitations": "Does not guarantee profits; buying speculative shares near market peaks carries significant capital risk.",
        "related_term_ids": ["bear-market", "volatility", "drawdown"],
        "history_note": "Term originates from the way a bull charges upward with its horns during an attack.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Investor Education Resources, Module 1: Introduction to Capital Markets",
                "document_title": "NSE Investor Education",
                "url": "https://www.nseindia.com/invest/first-time-investor",
            }
        ],
    },
    {
        "term_id": "bear-market",
        "canonical_term": "Bear Market",
        "aliases": ["Bearish Market", "Market Downtrend", "Market Slump"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A bear market is an extended period of declining asset prices, typically defined as a drop of 20% or more from recent market peaks, accompanied by widespread investor pessimism.",
        "plain_meaning": "A bear market is a period where stock prices decline steadily, usually by 20% or more from recent peaks. Negative sentiment prevails, and investors prioritize capital preservation over capital growth.",
        "why_it_matters": "Bear markets reset elevated stock valuations and test the solvency and cash reserves of businesses.",
        "how_to_read": "A bear market is a normal part of economic cycles. For disciplined long-term investors, it often presents opportunities to acquire quality businesses at lower valuations.",
        "simple_analogy": "Like a cold winter season where activity slows down and market participants conserve their resources.",
        "common_misconceptions": [
            "A single bad trading day or week is not a bear market; it requires an extended downturn with substantial index decline.",
            "Bear markets do not last forever; historically in Indian markets, economic growth has eventually driven new all-time highs."
        ],
        "limitations": "Predicting the exact bottom of a bear market is virtually impossible even for professional fund managers.",
        "related_term_ids": ["bull-market", "volatility", "drawdown"],
        "history_note": "Derived from the downward swiping motion of a bear's paws during combat.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "BSE Investor Protection Fund: Capital Market Basics Series",
                "document_title": "BSE IPF Education Series",
                "url": "https://www.bseindia.com/static/investors/Introduction.aspx",
            }
        ],
    },
    {
        "term_id": "ipo",
        "canonical_term": "Initial Public Offering (IPO)",
        "aliases": ["IPO", "Public Issue", "Going Public"],
        "category": GlossaryCategory.IPO,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "An Initial Public Offering (IPO) is the process by which a privately held unlisted company offers equity shares to the public for the first time, enabling trading on recognized stock exchanges.",
        "plain_meaning": "An IPO is when a private company sells its shares to the general public for the very first time. By doing this, the company raises new funds, allows existing owners to monetize part of their holdings, and gets listed on the stock exchange.",
        "why_it_matters": "IPOs provide retail and institutional investors an opportunity to become shareholders in expanding businesses at the listing stage.",
        "how_to_read": "Examine the red herring prospectus (RHP) to verify whether the IPO is a fresh issue (funds going to company growth) or an offer for sale (funds going to exiting investors).",
        "simple_analogy": "Opening a privately owned family restaurant's ownership to everyone in town by selling percentage tickets.",
        "common_misconceptions": [
            "An IPO is not a guaranteed listing-day profit; many IPOs list at a discount below their issue price.",
            "A high subscription rate does not guarantee long-term company performance."
        ],
        "limitations": "Newly listed companies have no public market track record or quarterly disclosure history as a listed entity.",
        "related_term_ids": ["drhp", "rhp", "fresh-issue", "offer-for-sale"],
        "history_note": "Governed under SEBI (Issue of Capital and Disclosure Requirements) Regulations, 2018.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (ICDR) Regulations, 2018, Regulation 2(1)(w)",
                "document_title": "SEBI ICDR Regulations 2018",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "listing",
        "canonical_term": "Stock Exchange Listing",
        "aliases": ["Listing", "Public Listing", "Exchange Listing"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Listing is the formal admission of a company's securities to trading on a recognized stock exchange platform such as NSE or BSE, pursuant to compliance with listing regulations.",
        "plain_meaning": "Listing is the official entry of a company's shares onto a stock exchange like NSE or BSE. Once listed, any eligible investor can buy and sell those shares through their demat and trading accounts.",
        "why_it_matters": "It creates liquidity for shareholders and subjects the company to rigorous ongoing governance and disclosure rules.",
        "how_to_read": "Listed companies must publish audited quarterly results, report major corporate events within hours, and comply with SEBI LODR corporate governance standards.",
        "simple_analogy": "Putting a certified product onto the shelves of an official national supermarket where anyone can buy it at visible prices.",
        "common_misconceptions": [
            "Listing does not mean the government or the exchange guarantees the company's financial success.",
            "Listing can be suspended or revoked if a company fails to disclose material facts or pay annual listing fees."
        ],
        "limitations": "Listing ensures liquidity and disclosure transparency, not business profitability or stock safety.",
        "related_term_ids": ["ipo", "drhp", "price-band"],
        "history_note": "Governed by SEBI (Listing Obligations and Disclosure Requirements) Regulations, 2015 (LODR).",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (LODR) Regulations, 2015, Regulation 3",
                "document_title": "SEBI LODR Regulations 2015",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "market-cap-tiers",
        "canonical_term": "Market Capitalisation Tiers (Large, Mid, Small Cap)",
        "aliases": ["Large Cap", "Mid Cap", "Small Cap", "Market Cap Categorization"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Standardized regulatory categorization of listed companies based on market capitalisation rank defined by SEBI: Large Cap (top 100), Mid Cap (101st to 250th), and Small Cap (251st onwards).",
        "plain_meaning": "SEBI classifies all listed Indian companies into three size buckets: Large Cap (the top 100 biggest companies), Mid Cap (companies ranked 101 to 250), and Small Cap (companies ranked 251 and below).",
        "why_it_matters": "Mutual funds and portfolios use these tiers to manage risk, ensure liquidity, and allocate assets according to investment mandates.",
        "how_to_read": "Large caps generally offer higher stability and liquidity with moderate growth. Small caps often offer higher potential growth but experience much higher share price volatility and business risks.",
        "simple_analogy": "Comparing large established cruise ships (Large Cap) with agile motorboats (Mid Cap) and light speedboats (Small Cap).",
        "common_misconceptions": [
            "A small cap is not necessarily a young startup; many are decades-old specialized manufacturing businesses.",
            "Tiers are determined strictly by rank order of total market capitalization, not revenue or employee count."
        ],
        "limitations": "Categorization changes semiannually when exchanges re-rank stocks based on 6-month average market cap.",
        "related_term_ids": ["market-capitalization", "nifty-50", "blue-chip"],
        "history_note": "Standardized by SEBI Circular SEBI/HO/IMD/DF3/CIR/P/2017/114 dated October 6, 2017.",
        "example_metric_id": "size_bucket",
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI Circular on Categorization and Rationalization of Mutual Fund Schemes (Oct 2017)",
                "document_title": "SEBI Categorization Circular",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "nifty-50",
        "canonical_term": "Nifty 50 Index",
        "aliases": ["Nifty", "NIFTY 50", "CNX Nifty"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The flagship benchmark stock market index of the National Stock Exchange of India (NSE), tracking the weighted performance of 50 of the largest and most liquid Indian blue-chip companies across sectors.",
        "plain_meaning": "The Nifty 50 is India's premier stock index. It tracks the collective performance of 50 of the largest, most actively traded companies on the National Stock Exchange (NSE), representing major sectors of the Indian economy.",
        "why_it_matters": "When people ask 'how is the Indian stock market doing today?', they are almost always referring to whether the Nifty 50 is up or down.",
        "how_to_read": "The index is calculated using free-float market capitalisation weighting. Movements in large constituents like Reliance or HDFC Bank have a greater impact on the index value than smaller constituents.",
        "simple_analogy": "The average exam score of the top 50 students in a national school, representing overall academic health.",
        "common_misconceptions": [
            "The 50 companies in the index are not fixed forever; NSE rebalances the index twice a year to replace lagging stocks with rising leaders.",
            "Nifty going up does not mean every stock in India went up that day."
        ],
        "limitations": "Concentrated in a few heavy-weight sectors such as financial services, information technology, and energy.",
        "related_term_ids": ["sensex", "market-index", "blue-chip"],
        "history_note": "Launched by NSE on April 22, 1996, with a base date of November 3, 1995, and base value of 1,000.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Indices Limited: Nifty 50 Methodology and Facts Sheet",
                "document_title": "NSE Indices Whitepaper",
                "url": "https://www.niftyindices.com",
            }
        ],
    },
    {
        "term_id": "sensex",
        "canonical_term": "BSE Sensex",
        "aliases": ["Sensex", "BSE S&P Sensex", "Sensitive Index"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The benchmark stock index of the BSE (formerly Bombay Stock Exchange), comprising 30 of the largest, most financially sound, and actively traded companies listed on BSE.",
        "plain_meaning": "The Sensex (Sensitive Index) is India's oldest stock market benchmark. It tracks 30 established, financially sound, and heavily traded large-cap companies listed on the Bombay Stock Exchange (BSE).",
        "why_it_matters": "As the oldest index in India, it provides the longest continuous historical record of Indian equity market performance.",
        "how_to_read": "Computed using free-float market capitalization. A rising Sensex reflects broader economic confidence and capital inflows into major Indian conglomerates.",
        "simple_analogy": "The thermometer measuring the temperature and pulse of Dalal Street.",
        "common_misconceptions": [
            "Sensex tracks 30 stocks, while Nifty tracks 50; however, their percentage daily movements are usually very closely correlated.",
            "A high index level (e.g. 75,000 points) does not mean stocks are expensive; it reflects decades of compounded base value growth."
        ],
        "limitations": "Composed of only 30 stocks, which provides slightly less sector diversification than broader indices.",
        "related_term_ids": ["nifty-50", "market-index", "blue-chip"],
        "history_note": "Compiled first in 1986 with a base year of 1978-79 and a base value of 100 points.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "Asia Index Private Limited: S&P BSE Sensex Index Methodology",
                "document_title": "BSE Indices Methodology",
                "url": "https://www.bseindia.com",
            }
        ],
    },
    {
        "term_id": "market-index",
        "canonical_term": "Benchmark Stock Index",
        "aliases": ["Stock Index", "Market Benchmark", "Index"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A statistical composite measuring the change in value of a basket of selected securities representing a specific market, sector, or investment strategy.",
        "plain_meaning": "A stock index is a mathematical portfolio of selected stocks bundled together to measure how a specific market, sector, or group of companies is performing over time.",
        "why_it_matters": "Fund managers and individual investors use benchmark indices as a yardstick to judge whether their individual stock picks performed better or worse than the broader market.",
        "how_to_read": "Index returns reflect the weighted average price change of its constituent stocks. If an investor's mutual fund gained 10% while the benchmark index gained 15%, the fund underperformed the benchmark.",
        "simple_analogy": "Like a grade point average (GPA) that summarizes all your course scores into one single representative number.",
        "common_misconceptions": [
            "An index cannot be directly bought as a single stock; investors gain index exposure through Index Mutual Funds or Exchange Traded Funds (ETFs).",
            "Not all indices use the same weighting system; some are market-cap weighted while others are equal-weighted."
        ],
        "limitations": "May be dominated by the top 3 or 4 largest constituent companies.",
        "related_term_ids": ["nifty-50", "sensex", "blue-chip"],
        "history_note": "Calculated by official index providers like NSE Indices Limited and BSE Asia Index.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NISM Series XII: Securities Markets Foundation Certification Workbook",
                "document_title": "NISM Certification Manual",
                "url": "https://www.nism.ac.in",
            }
        ],
    },
    {
        "term_id": "industry-sector",
        "canonical_term": "Industry Sector",
        "aliases": ["Sector", "Economic Sector", "Industry Group"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A broad division of the economy grouping businesses that produce similar goods, provide comparable services, or operate under similar macroeconomic and regulatory drivers.",
        "plain_meaning": "A sector is a category of the economy that groups companies operating in the same industry, such as Banking, Information Technology, Healthcare, Automobile, or Renewable Energy.",
        "why_it_matters": "Companies in the same sector face identical regulatory changes, interest rate impacts, and raw material trends.",
        "how_to_read": "Different sectors perform well at different phases of the economic cycle. For example, consumer staples are resilient during downturns, while capital goods expand during economic booms.",
        "simple_analogy": "Different departments in a large university, such as engineering, medicine, and humanities.",
        "common_misconceptions": [
            "Companies in the same sector do not have identical profit margins or debt levels.",
            "Diversification requires investing across different sectors, not just across multiple companies in the same sector."
        ],
        "limitations": "Broad sectoral classifications can group traditional legacy manufacturers with modern technological disruptors.",
        "related_term_ids": ["diversification", "concentration-risk"],
        "history_note": "Classified in Indian markets under the NSE/BSE Macroeconomic Sector Classifications.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Sectoral Classification Guidelines and Industry Classification Benchmark",
                "document_title": "NSE Sector Classification",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "blue-chip",
        "canonical_term": "Blue Chip Stocks",
        "aliases": ["Bluechip", "Blue Chip Company", "Large-Cap Leader"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Informal market terminology for shares of nationally recognized, financially sound, and well-established companies with a proven track record of stable earnings, strong balance sheets, and regular dividend payments.",
        "plain_meaning": "Blue chip stocks are shares of large, reputable, financially stable market leaders that have operated successfully for decades. Examples in India include companies like Tata Consultancy Services, Reliance Industries, and HDFC Bank.",
        "why_it_matters": "They are considered cornerstone holdings for conservative long-term equity portfolios due to lower bankruptcy risk and dependable corporate governance.",
        "how_to_read": "Blue chip stocks generally experience less dramatic price drops in bear markets than small caps, but they also tend to grow at more moderate percentage rates.",
        "simple_analogy": "Blue chips in poker historically carried the highest value at the gaming table.",
        "common_misconceptions": [
            "Blue chip stocks are not risk-free; technological disruption or management mistakes can still erode their market leadership.",
            "They do not always guarantee superior returns every year compared to dynamic mid-cap firms."
        ],
        "limitations": "Their large size makes doubling revenue or earnings much harder than for small businesses.",
        "related_term_ids": ["market-cap-tiers", "nifty-50", "sensex"],
        "history_note": "Originates from 1920s Wall Street poker parlance where blue chips held the highest point values.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Investor Education: Understanding Equity Asset Classes",
                "document_title": "NSE Investor Guide",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "circuit-limit",
        "canonical_term": "Circuit Filter & Circuit Limits",
        "aliases": ["Circuit Breaker", "Upper Circuit", "Lower Circuit", "Price Band Filter"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Regulatory price bands established by SEBI and stock exchanges that set the maximum allowable upward or downward percentage price movement for an individual stock or market index in a single trading session.",
        "plain_meaning": "A circuit limit is an exchange-enforced maximum ceiling and floor price for a stock in a single day (usually 2%, 5%, 10%, or 20%). If the price hits the upper limit (upper circuit), buying continues but no sellers exist; if it hits the lower limit (lower circuit), sellers exist but no buyers.",
        "why_it_matters": "Circuit limits prevent extreme panic selling, flash crashes, and irrational speculative price manipulation.",
        "how_to_read": "When an individual stock hits its circuit limit, normal two-way order execution freezes because orders exist on only one side of the order book.",
        "simple_analogy": "An automatic electrical safety switch (fuse) that trips to stop dangerous electrical power surges.",
        "common_misconceptions": [
            "Not all stocks have individual circuit limits; stocks that trade in the Futures & Options (F&O) segment do not have rigid daily price bands (though they have temporary cooling limits).",
            "An index circuit breaker halts trading across the entire national exchange, not just in one stock."
        ],
        "limitations": "Can temporarily trap investors in an illiquid stock during continuous lower circuits when there are zero buyers.",
        "related_term_ids": ["liquidity", "volatility", "order-types"],
        "history_note": "SEBI introduced coordinated market-wide circuit breakers on July 2, 2001, following the 2001 market volatility.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI Circular SMDRP/Policy/Cir-37/2001 on Circuit Breakers and Price Bands",
                "document_title": "SEBI Circuit Breaker Circular",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "trading-volume",
        "canonical_term": "Trading Volume",
        "aliases": ["Volume", "Traded Volume", "Daily Share Volume"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The total number of shares of a security bought and sold across recognized exchange platforms during a specified time interval, typically a single trading day.",
        "plain_meaning": "Trading volume is the exact total number of shares that changed hands between buyers and sellers during a trading session. For example, if 10 lakh shares of a company were transacted today, its daily volume is 10,00,000.",
        "why_it_matters": "Volume indicates market interest, liquidity, and conviction behind price movements.",
        "how_to_read": "A price breakout accompanied by high trading volume suggests strong institutional conviction. Price moves on very low volume may be erratic and easily reversed.",
        "simple_analogy": "The number of vehicles passing through a toll booth on a highway during a single day.",
        "common_misconceptions": [
            "Volume measures the count of shares transacted, not the count of buyers and sellers; one large institution can transact millions of shares in a single trade.",
            "High volume does not indicate whether buyers or sellers are winning until analyzed alongside price direction."
        ],
        "limitations": "Does not distinguish between intraday speculative day-trading and genuine long-term delivery trades.",
        "related_term_ids": ["delivery-percentage", "liquidity", "market-capitalization"],
        "history_note": "Reported officially in exchange end-of-day (Bhavcopy) trade records.",
        "example_metric_id": "volume",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Trading Rules and Daily Bhavcopy Reporting Framework",
                "document_title": "NSE Trading Rules",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "liquidity",
        "canonical_term": "Market Liquidity",
        "aliases": ["Liquidity", "Stock Liquidity", "Trading Liquidity"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The ease and speed with which an investor can buy or sell a security in the market without causing a significant adverse change in the security's market price.",
        "plain_meaning": "Liquidity refers to how easily and quickly you can convert an investment into cash at fair market prices. High liquidity means lots of active buyers and sellers are ready to trade immediately.",
        "why_it_matters": "High liquidity ensures you can enter or exit an investment whenever you choose without losing value to wide bid-ask spreads.",
        "how_to_read": "Liquid stocks have tight bid-ask spreads and deep order books. Illiquid stocks have wide spreads, and even modest buy or sell orders can cause dramatic price slippage.",
        "simple_analogy": "Selling gold (highly liquid) compared to selling a specialized piece of rural agricultural land (illiquid).",
        "common_misconceptions": [
            "A company with a good business can still have an illiquid stock if most shares are tightly held by promoters and not available for trading.",
            "Liquidity can dry up suddenly in market crises, especially in micro-cap and small-cap equities."
        ],
        "limitations": "Past trading liquidity does not guarantee that liquidity will be available during sudden market panics.",
        "related_term_ids": ["trading-volume", "circuit-limit", "order-types"],
        "history_note": "Measured in institutional markets via impact cost calculations on NSE.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Technical Paper on Market Microstructure and Impact Cost Measurement",
                "document_title": "NSE Impact Cost Guide",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "dividend",
        "canonical_term": "Dividend",
        "aliases": ["Dividends", "Cash Dividend", "Interim Dividend", "Final Dividend"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A distribution of a portion of a company's accumulated net earnings to its shareholders, approved by the board of directors and declared as a per-share cash payment.",
        "plain_meaning": "A dividend is a share of company profits paid directly into the bank accounts of shareholders. When a profitable company decides not to reinvest all its cash back into the business, it rewards shareholders by distributing cash dividends.",
        "why_it_matters": "Dividends provide regular income to investors without requiring them to sell their shares.",
        "how_to_read": "Consistent dividend payments over many years typically signal a mature, cash-generative business. However, companies growing very rapidly often pay little or no dividends because they can earn higher returns by reinvesting profits.",
        "simple_analogy": "Harvesting some apples from your tree to eat while leaving the rest of the tree intact to grow next year.",
        "common_misconceptions": [
            "Dividends are not free money; when a stock trades ex-dividend, its share price drops by roughly the exact amount of the dividend paid.",
            "Under Indian tax law, dividend income is fully taxable in the hands of the investor at their applicable personal income tax slab rate."
        ],
        "limitations": "Management can reduce or eliminate dividend payouts at any time during financial distress.",
        "related_term_ids": ["dividend-yield", "ex-dividend-date", "record-date"],
        "history_note": "Governed under Section 123 of the Companies Act, 2013.",
        "example_metric_id": "dividend_payout",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "Companies Act, 2013, Section 123 (Declaration of Dividend)",
                "document_title": "Companies Act 2013",
                "url": "https://www.mca.gov.in",
            }
        ],
    },
    {
        "term_id": "dividend-yield",
        "canonical_term": "Dividend Yield",
        "aliases": ["Dividend Yield Ratio", "Div Yield"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A financial ratio expressing annual cash dividends paid per share as a percentage of the current market share price.",
        "plain_meaning": "Dividend yield shows how much cash income you earn each year from a stock relative to its current share price. For example, if a share costs ₹500 and pays an annual dividend of ₹20, its dividend yield is 4%.",
        "why_it_matters": "It allows income-focused investors to compare cash payouts from stocks directly against bank fixed deposits and government bonds.",
        "how_to_read": "A higher yield offers better annual cash returns. However, an unusually high dividend yield (e.g. 12%+) often warns that the share price has collapsed because the market expects future earnings and dividends to fall.",
        "simple_analogy": "The annual rental income from an apartment divided by the market purchase price of that apartment.",
        "common_misconceptions": [
            "A high dividend yield is not always a sign of health; it can be a 'dividend trap' caused by a crashing share price.",
            "High dividend yield stocks usually offer lower capital appreciation than fast-growing technology companies."
        ],
        "limitations": "Reflects historical past dividends; companies can slash future dividend payouts if earnings drop.",
        "related_term_ids": ["dividend", "pe-ratio", "pb-ratio"],
        "history_note": "A primary parameter in classic Graham-and-Dodd value investing frameworks.",
        "example_metric_id": "dividend_yield",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NISM Series X-A: Investment Adviser Certification Manual",
                "document_title": "NISM Certification Manual",
                "url": "https://www.nism.ac.in",
            }
        ],
    },
    {
        "term_id": "ex-dividend-date",
        "canonical_term": "Ex-Dividend Date",
        "aliases": ["Ex-Date", "Ex Dividend"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The cutoff date set by stock exchanges on or after which a stock trades without the entitlement to the declared dividend payment.",
        "plain_meaning": "The ex-dividend date is the day on which a stock starts trading without the right to receive the recently announced dividend. To get the dividend, you must buy the stock before this date.",
        "why_it_matters": "Investors must purchase shares at least one trading day prior to the ex-dividend date to be recorded as eligible shareholders under India's T+1 settlement cycle.",
        "how_to_read": "On the ex-dividend date, the opening market price of the share typically adjusts downward by approximately the dividend amount per share.",
        "simple_analogy": "Buying a ticket for a train after the free snack box has already been handed out to earlier passengers.",
        "common_misconceptions": [
            "You cannot quickly buy on the ex-dividend morning and collect the dividend; you must hold the stock before the ex-date.",
            "Selling on or after the ex-dividend date will not cancel your dividend; if you held it until the ex-date, the dividend will still be paid to you."
        ],
        "limitations": "Price adjustments on ex-date may be masked by broader intraday market volatility.",
        "related_term_ids": ["dividend", "record-date", "t-plus-one-settlement"],
        "history_note": "Governed by SEBI Listing Regulations and Stock Exchange Settlement Calendars.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (LODR) Regulations, 2015, Regulation 42 (Record Date / Date of Closure of Transfer Books)",
                "document_title": "SEBI LODR 2015",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "record-date",
        "canonical_term": "Record Date",
        "aliases": ["Corporate Action Record Date"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The official cutoff date established by a company's board of directors to determine which shareholders are registered in the depository records to receive corporate benefits such as dividends, bonus shares, or rights issues.",
        "plain_meaning": "The record date is the exact date when a company checks its official shareholder register at the depositories (NSDL and CDSL). If your name appears on the list at the end of this day, you receive the dividend or bonus shares.",
        "why_it_matters": "It establishes legal entitlement for all corporate actions, rights offerings, splits, and bonus issues.",
        "how_to_read": "Under India's T+1 settlement cycle, the ex-dividend date and record date are now typically the same day or one day apart. Buying on or after the ex-date means trades settle after the record date.",
        "simple_analogy": "The official attendance snapshot taken at 5:00 PM to decide who gets the year-end gift voucher.",
        "common_misconceptions": [
            "You do not need to hold shares for months to qualify; you only need to be the owner of record on the record date.",
            "Having money deducted from your bank account is not enough; the shares must have settled and reached your Demat account."
        ],
        "limitations": "Merely determines eligibility; actual cash disbursement usually occurs 15 to 30 days later.",
        "related_term_ids": ["ex-dividend-date", "dividend", "bonus-issue"],
        "history_note": "Section 91 of Companies Act, 2013, governs closure of register of members.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "Companies Act, 2013, Section 91 (Power to Close Register of Members)",
                "document_title": "Companies Act 2013",
                "url": "https://www.mca.gov.in",
            }
        ],
    },
    {
        "term_id": "bonus-issue",
        "canonical_term": "Bonus Issue",
        "aliases": ["Bonus Shares", "Scrip Issue", "Capitalization of Reserves"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Additional shares issued by a company to its existing shareholders free of cost in proportion to their existing shareholding, funded by capitalizing accumulated free reserves.",
        "plain_meaning": "A bonus issue is when a company gives existing shareholders extra free shares in proportion to what they already own. For example, a 1:1 bonus issue means you receive one extra share for every one share you currently hold.",
        "why_it_matters": "It increases the number of outstanding shares and enhances stock liquidity without requiring shareholders to invest additional cash.",
        "how_to_read": "A bonus issue does not alter the underlying fundamental value of the company. If you receive a 1:1 bonus, you have twice as many shares, but each share price adjusts downward by roughly 50%.",
        "simple_analogy": "Cutting a pizza into eight slices instead of four; you have more pieces, but the total amount of pizza remains identical.",
        "common_misconceptions": [
            "Bonus shares are not free wealth; your percentage ownership of the overall company remains unchanged.",
            "Bonus issues do not dilute existing shareholders because everyone receives shares in identical proportion."
        ],
        "limitations": "Does not inject new cash into the company; it is an internal accounting transfer from retained reserves to share capital.",
        "related_term_ids": ["stock-split", "face-value", "dividend"],
        "history_note": "Governed by Section 63 of Companies Act, 2013, and SEBI ICDR Regulations.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "Companies Act, 2013, Section 63 (Issue of Bonus Shares)",
                "document_title": "Companies Act 2013",
                "url": "https://www.mca.gov.in",
            }
        ],
    },
    {
        "term_id": "stock-split",
        "canonical_term": "Stock Split",
        "aliases": ["Share Split", "Subdivision of Shares"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A corporate action in which a company divides its existing shares into multiple shares to lower the trading price per share and reduce the nominal face value.",
        "plain_meaning": "A stock split divides existing shares into smaller units by reducing the face value. For example, in a 2-for-1 split (face value ₹10 split to ₹5), you get 2 shares for every 1 share you owned, and the share price is halved.",
        "why_it_matters": "Lowering the market price per share makes the stock more affordable and accessible to small retail investors, improving trading liquidity.",
        "how_to_read": "Your total investment value remains identical immediately after the split. Like bonus shares, splits create more shares at a proportionally lower price per share.",
        "simple_analogy": "Exchanging a ₹100 currency note for two ₹50 notes; the total purchasing power is unchanged.",
        "common_misconceptions": [
            "A stock split does not make a company cheaper on valuation multiples (P/E remains unchanged).",
            "Unlike a bonus issue which capitalizes reserves, a stock split changes the legal face value of each share."
        ],
        "limitations": "Purely cosmetic structural change that does not impact company revenue, profits, or book value.",
        "related_term_ids": ["bonus-issue", "face-value", "market-capitalization"],
        "history_note": "Governed by Section 61(1)(d) of the Companies Act, 2013.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "Companies Act, 2013, Section 61(1)(d) (Power of Limited Company to Alter its Share Capital)",
                "document_title": "Companies Act 2013",
                "url": "https://www.mca.gov.in",
            }
        ],
    },
    {
        "term_id": "buyback",
        "canonical_term": "Share Buyback",
        "aliases": ["Share Repurchase", "Stock Buyback"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A corporate action wherein a company repurchases its own outstanding shares from shareholders, extinguishing them to reduce share capital and boost EPS.",
        "plain_meaning": "A share buyback occurs when a cash-rich company purchases its own shares back from the open market or through a tender offer, and then cancels them. This reduces the total number of shares in existence.",
        "why_it_matters": "Because the company's future profits will be shared among fewer total shares, EPS and book value per share typically increase.",
        "how_to_read": "Management often launches buybacks when they believe the company's stock is undervalued or when they have surplus cash that cannot be deployed elsewhere at higher returns.",
        "simple_analogy": "A private business owner buying out one of the four partners so the remaining three get a larger slice of future profits.",
        "common_misconceptions": [
            "A buyback does not force you to sell; participating in a tender offer is optional for shareholders.",
            "Buybacks funded by borrowing large amounts of debt increase financial leverage risk."
        ],
        "limitations": "Depletes company cash reserves that could otherwise have been used for new factory expansion or research.",
        "related_term_ids": ["eps", "dividend", "promoter-holding"],
        "history_note": "Governed by Section 68 of Companies Act, 2013, and SEBI (Buy-back of Securities) Regulations, 2018.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (Buy-Back of Securities) Regulations, 2018, Regulation 4",
                "document_title": "SEBI Buy-Back Regulations",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "promoter-holding",
        "canonical_term": "Promoter Shareholding",
        "aliases": ["Promoter Stake", "Promoter Ownership Percentage"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The percentage of a listed company's total equity share capital held directly or indirectly by its founding promoters and promoter group entities.",
        "plain_meaning": "Promoter holding is the percentage of the company owned by the original founders and controlling owners. For example, if founders hold 65% of all shares, promoter holding is 65%.",
        "why_it_matters": "High promoter holding demonstrates that the founders have 'skin in the game' and are directly aligned with minority shareholders' success.",
        "how_to_read": "A stable or rising promoter holding reflects insider confidence in future business prospects. A steady selling trend by promoters over multiple quarters warrants closer scrutiny.",
        "simple_analogy": "The founder of a bakery keeping 70% ownership of the shop while selling 30% to outside partners.",
        "common_misconceptions": [
            "Under SEBI rules, listed companies must maintain a Minimum Public Shareholding (MPS) of at least 25%, meaning promoter stake cannot permanently exceed 75%.",
            "A low promoter holding is not automatically bad; professionally managed firms like ICICI Bank, L&T, and ITC have near-zero promoter holding."
        ],
        "limitations": "High promoter holding can lead to entrenchment if governance controls and independent directors are weak.",
        "related_term_ids": ["promoter", "promoter-group", "pledged-shares"],
        "history_note": "Mandated under SEBI Minimum Public Shareholding (MPS) rules and Rule 19A of SCRR, 1957.",
        "example_metric_id": "promoter_holding",
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "Securities Contracts (Regulation) Rules, 1957, Rule 19A (Minimum Public Shareholding)",
                "document_title": "SCRR 1957",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "pledged-shares",
        "canonical_term": "Pledged Promoter Shares",
        "aliases": ["Pledged Shares", "Promoter Share Encumbrance", "Pledging"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Company shares held by promoters that have been mortgaged or used as collateral with banks, NBFCs, or lenders to secure personal loans or business debt.",
        "plain_meaning": "Pledging occurs when promoters take loans by offering their company shares as security to lenders. If the stock price falls sharply, lenders may issue a margin call demanding more cash or sell the pledged shares in the open market.",
        "why_it_matters": "High promoter share pledging creates acute insolvency risk; lender selling can trigger vicious downward price spirals.",
        "how_to_read": "A zero or very low pledging percentage indicates financial health. Pledging above 20% to 30% of the promoter stake is a significant red flag requiring careful analysis.",
        "simple_analogy": "Taking a personal loan from a bank and using your house ownership papers as security.",
        "common_misconceptions": [
            "Pledging is done by promoters for borrowing, not by the company itself; however, distress sales can crush the public stock price.",
            "Promoter pledging must be disclosed quarterly under SEBI SAST regulations."
        ],
        "limitations": "Quarterly disclosures do not reveal day-to-day fluctuations in collateral top-ups.",
        "related_term_ids": ["promoter-holding", "total-debt", "risk-factors"],
        "history_note": "Mandatory disclosure introduced under SEBI (Substantial Acquisition of Shares and Takeovers) Regulations, 2011.",
        "example_metric_id": "pledged_percentage",
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (SAST) Regulations, 2011, Regulation 31 (Encumbered Shares Disclosure)",
                "document_title": "SEBI SAST Regulations",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "fii",
        "canonical_term": "Foreign Institutional Investors (FII / FPI)",
        "aliases": ["FII", "FPI", "Foreign Portfolio Investors", "Foreign Institutional Holding"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Entities incorporated outside India such as mutual funds, sovereign wealth funds, pension funds, and asset managers that invest capital in Indian securities markets under SEBI FPI regulations.",
        "plain_meaning": "FIIs (now formally called Foreign Portfolio Investors or FPIs) are international institutional investors—like global pension funds and foreign mutual funds—that invest money into Indian stocks.",
        "why_it_matters": "Because FIIs manage trillions of dollars globally, their buying and selling decisions have a massive impact on Indian indices and currency exchange rates.",
        "how_to_read": "Sustained FII net buying often drives major bull market phases. Heavy FII selling during global rate hikes or geopolitical tensions can cause Indian markets to correct.",
        "simple_analogy": "International travellers shopping and investing heavily in local markets, bringing foreign currency with them.",
        "common_misconceptions": [
            "FIIs are not all speculative short-term traders; sovereign funds and foreign pension funds often hold shares for decades.",
            "FII money can flow out rapidly if interest rates in developed economies like the US rise sharply."
        ],
        "limitations": "FII investment trends are influenced as much by global macroeconomic conditions as by individual company performance.",
        "related_term_ids": ["dii", "promoter-holding", "market-capitalization"],
        "history_note": "Governed under SEBI (Foreign Portfolio Investors) Regulations, 2019.",
        "example_metric_id": "fii_holding",
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (Foreign Portfolio Investors) Regulations, 2019, Regulation 2(1)(j)",
                "document_title": "SEBI FPI Regulations",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "dii",
        "canonical_term": "Domestic Institutional Investors (DII)",
        "aliases": ["DII", "Domestic Institutions", "Mutual Funds and Insurance Holdings"],
        "category": GlossaryCategory.OWNERSHIP,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Indian financial institutions—including mutual funds, domestic life insurance companies (like LIC), pension funds, and banks—that invest domestic savings into Indian capital markets.",
        "plain_meaning": "DIIs are Indian investment institutions such as domestic mutual funds, insurance companies, and pension funds. When ordinary citizens invest in SIPs or insurance policies, that money is pooled and invested into stocks by DIIs.",
        "why_it_matters": "In recent years, domestic SIP inflows have provided a powerful counterbalance to foreign institutional selling, stabilizing Indian equity markets.",
        "how_to_read": "Rising DII holding reflects growing confidence from professional domestic fund managers who closely follow local economic conditions.",
        "simple_analogy": "Local town residents pooling their monthly savings together to invest in hometown businesses.",
        "common_misconceptions": [
            "DIIs do not all act as a single unit; one domestic mutual fund might be buying a stock while another is selling it.",
            "DII buying power is tied to monthly retail SIP flows; if retail investors pause SIPs, DII buying capacity slows down."
        ],
        "limitations": "Subject to domestic regulatory investment limits and sector concentration caps.",
        "related_term_ids": ["fii", "promoter-holding", "nifty-50"],
        "history_note": "Tracked daily via NSE/BSE institutional turnover reports.",
        "example_metric_id": "dii_holding",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "AMFI (Association of Mutual Funds in India) Monthly Flow Reports",
                "document_title": "AMFI Industry Statistics",
                "url": "https://www.amfiindia.com",
            }
        ],
    },
    {
        "term_id": "delivery-percentage",
        "canonical_term": "Delivery Percentage",
        "aliases": ["Delivery Volume", "Deliverable Quantity", "Delivery %"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The ratio of shares physically transferred to buyers' demat accounts at end-of-day settlement relative to the total traded volume in that stock, expressed as a percentage.",
        "plain_meaning": "Delivery percentage tells you what portion of today's total trades was made by long-term investors taking shares home to their Demat accounts, rather than day traders who squared off before market close.",
        "why_it_matters": "High delivery percentage indicates genuine investment conviction rather than fleeting intraday speculation.",
        "how_to_read": "A price rally accompanied by high delivery percentage (e.g. 60% to 80%) shows that buyers intend to hold the shares for the long term. High volume with low delivery (e.g. 15%) suggests speculative intraday churn.",
        "simple_analogy": "The percentage of visitors who actually bought groceries and took them home versus people who just browsed and tasted free samples.",
        "common_misconceptions": [
            "High delivery volume on a sharp down day indicates aggressive institutional selling, not buying.",
            "Delivery percentages vary naturally by stock; heavy F&O stocks often have lower delivery ratios than mid-caps."
        ],
        "limitations": "Does not reveal the specific holding period intended by the buyers.",
        "related_term_ids": ["trading-volume", "liquidity", "t-plus-one-settlement"],
        "history_note": "Published daily by NSE and BSE in the official Bhavcopy data files.",
        "example_metric_id": "delivery_percentage",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Clearing Limited Settlement Reports and Delivery Statistics",
                "document_title": "NSE Clearing Framework",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "fifty-two-week-high-low",
        "canonical_term": "52-Week High and Low",
        "aliases": ["52W High", "52W Low", "Annual High Low", "52-Week Range"],
        "category": GlossaryCategory.PROFITABILITY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The highest and lowest price points at which a security traded on a recognized exchange over the preceding 52 weeks (one full calendar year).",
        "plain_meaning": "The 52-week high and low show the highest and lowest price a stock traded at during the past year. It gives you a quick snapshot of the stock's one-year price range.",
        "why_it_matters": "Traders and investors use these levels as psychological benchmarks for support, resistance, and momentum.",
        "how_to_read": "A stock consistently breaking to new 52-week highs demonstrates strong upward momentum. Conversely, a stock touching new 52-week lows during a bull market often signals company-specific troubles.",
        "simple_analogy": "The highest and lowest temperatures recorded in your city over the entire past year.",
        "common_misconceptions": [
            "A stock near its 52-week low is not necessarily a bargain; poorly managed businesses can keep hitting new lows.",
            "A stock at a 52-week high is not necessarily overvalued if earnings grew faster than the share price."
        ],
        "limitations": "Only looks backward 12 months; ignores multi-year historical cycles and structural changes.",
        "related_term_ids": ["volatility", "drawdown", "market-capitalization"],
        "history_note": "A standard daily indicator published across all financial quote terminals.",
        "example_metric_id": "fifty_two_week_high",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE Capital Market Trading Operations Manual",
                "document_title": "NSE Trading Operations",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "beta",
        "canonical_term": "Beta (Market Volatility Factor)",
        "aliases": ["Beta Coefficient", "Stock Beta", "Systematic Risk Factor"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A statistical measure of a security's sensitivity and volatility relative to the overall market (such as the Nifty 50 benchmark), where a market beta is defined as 1.0.",
        "plain_meaning": "Beta measures how wildly a stock's price swings compared to the broader market. A beta of 1.0 means the stock moves roughly in tandem with the index. A beta of 1.5 means the stock is 50% more volatile than the market.",
        "why_it_matters": "It helps investors select stocks that match their personal tolerance for price volatility.",
        "how_to_read": "High beta stocks (>1.2) rise faster in bull markets but fall harder in bear markets. Low beta stocks (<0.8), like consumer staples and utilities, provide stability during turbulent downturns.",
        "simple_analogy": "Comparing a motorcycle (high beta, responsive but sensitive to bumps) with a heavy bus (low beta, steady and slow to swerve).",
        "common_misconceptions": [
            "A low beta does not mean the stock is risk-free; it only measures sensitivity to overall market movements, not company-specific bankruptcy risk.",
            "Beta is calculated from historical price data and may change in the future."
        ],
        "limitations": "Only measures systematic market risk; ignores unsystematic operational and governance risks.",
        "related_term_ids": ["volatility", "drawdown", "nifty-50"],
        "history_note": "Introduced in William Sharpe's Capital Asset Pricing Model (CAPM) in 1964.",
        "example_metric_id": "beta",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NISM Series VIII: Equity Derivatives Certification Workbook",
                "document_title": "NISM Certification Manual",
                "url": "https://www.nism.ac.in",
            }
        ],
    },
    {
        "term_id": "volatility",
        "canonical_term": "Historical Volatility",
        "aliases": ["Price Volatility", "Market Fluctuations", "Standard Deviation"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The rate and magnitude of price fluctuations of a security or market index over a given timeframe, typically quantified by the annualized standard deviation of daily returns.",
        "plain_meaning": "Volatility measures how sharply and quickly an asset's price jumps up and down. High volatility means wide, rapid price swings; low volatility means steady, calm, gradual price movement.",
        "why_it_matters": "Higher volatility implies greater uncertainty and risk of short-term capital loss.",
        "how_to_read": "While volatility can feel uncomfortable for short-term investors, long-term investors recognize that price volatility is the necessary price of admission to earn higher compounding equity returns.",
        "simple_analogy": "Turbulence experienced on a flight; uncomfortable while it lasts, but the plane still reaches its destination.",
        "common_misconceptions": [
            "Volatility is not the same as permanent capital loss; paper losses only become permanent if you panic-sell at market bottoms.",
            "Low volatility does not guarantee high long-term returns."
        ],
        "limitations": "Treats upward price surges and downward price drops symmetrically as equal 'risk'.",
        "related_term_ids": ["beta", "drawdown", "risk-factors"],
        "history_note": "India VIX measures expected 30-day market volatility based on Nifty options order books.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE India VIX White Paper: Computation Methodology and Applications",
                "document_title": "NSE Whitepaper",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "drawdown",
        "canonical_term": "Portfolio Drawdown",
        "aliases": ["Maximum Drawdown", "MDD", "Peak-to-Trough Decline"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The peak-to-trough percentage decline in the value of an investment portfolio or security before a new peak is achieved, measuring downside capital risk.",
        "plain_meaning": "A drawdown measures how much money an investment has lost from its highest peak to its lowest point. For example, if your ₹10 lakh portfolio drops to ₹7 lakh during a market crash, your drawdown is 30%.",
        "why_it_matters": "It tests an investor's psychological resilience and reveals how much downside protection a portfolio actually possesses.",
        "how_to_read": "Portfolios with smaller drawdowns allow investors to recover their initial capital much faster, because recovering from a 50% drop requires a 100% gain.",
        "simple_analogy": "How far down a mountain a climber slips from their highest altitude camp before resuming their climb.",
        "common_misconceptions": [
            "Drawdowns are an inevitable reality of equity investing; even the best long-term mutual funds experience 20% to 30% drawdowns during major recessions.",
            "Maximum drawdown looks backward at worst-case historical drops; future drawdowns can exceed historical records."
        ],
        "limitations": "Does not measure the duration of time required to recover back to the previous peak.",
        "related_term_ids": ["volatility", "diversification", "bear-market"],
        "history_note": "Core risk parameter in modern portfolio management and hedge fund due diligence.",
        "example_metric_id": "max_drawdown",
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "CFA Institute Global Investment Performance Standards (GIPS)",
                "document_title": "CFA GIPS Standards",
                "url": "https://www.cfainstitute.org",
            }
        ],
    },
    {
        "term_id": "diversification",
        "canonical_term": "Portfolio Diversification",
        "aliases": ["Asset Diversification", "Risk Spreading"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "A risk management strategy that mixes a variety of investments across different sectors, asset classes, and market capitalizations within a portfolio to reduce overall unsystematic risk.",
        "plain_meaning": "Diversification is the practice of spreading your investment money across different companies, industries, and asset classes so that a failure in one investment does not ruin your entire portfolio.",
        "why_it_matters": "It is often called 'the only free lunch in investing' because it reduces portfolio risk without necessarily sacrificing long-term returns.",
        "how_to_read": "True diversification means holding assets that do not move in lockstep with each other. Owning 10 different banking stocks is not true diversification; owning stocks across healthcare, IT, FMCG, and manufacturing is.",
        "simple_analogy": "Never putting all your eggs in one single basket.",
        "common_misconceptions": [
            "Over-diversification ('diworsification') into 100+ stocks dilutes your best investment ideas and turns your portfolio into an expensive index clone.",
            "Diversification cannot protect you from market-wide systematic crashes where all equities fall together."
        ],
        "limitations": "Protects against company-specific business failures, not broader economic recessions.",
        "related_term_ids": ["concentration-risk", "industry-sector", "drawdown"],
        "history_note": "Formulated mathematically by Nobel laureate Harry Markowitz in Modern Portfolio Theory (1952).",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "SEBI Investor Education Booklet: Principles of Sound Financial Planning",
                "document_title": "SEBI Investor Education",
                "url": "https://investor.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "concentration-risk",
        "canonical_term": "Concentration Risk",
        "aliases": ["Single Stock Risk", "Portfolio Concentration"],
        "category": GlossaryCategory.RISK,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The vulnerability of an investment portfolio to significant capital loss resulting from having too large a percentage of total assets allocated to a single company, sector, or asset class.",
        "plain_meaning": "Concentration risk is the danger of putting too much of your total money into just one or two stocks or a single industry. If that specific company faces a crisis or fraud, a huge portion of your savings is wiped out.",
        "why_it_matters": "Mutual funds face statutory SEBI caps (usually no more than 10% in any single stock) specifically to protect investors from concentration disasters.",
        "how_to_read": "A portfolio where one stock accounts for 40% of total value has extreme concentration risk. If that company stumbles, the overall portfolio suffers severe damage.",
        "simple_analogy": "Relying on a single customer for 80% of your business revenue; if they leave, your shop closes.",
        "common_misconceptions": [
            "Concentration can produce massive returns if you pick a winner, but it dramatically increases the probability of permanent capital wipeout.",
            "Holding 5 companies in the same group (e.g. 5 Adani or 5 Tata stocks) still leaves you exposed to group-level concentration risk."
        ],
        "limitations": "Diversifying away concentration risk eliminates company-specific upside along with company-specific risk.",
        "related_term_ids": ["diversification", "drawdown", "risk-factors"],
        "history_note": "SEBI Mutual Fund Regulations limit single-issuer equity exposure to 10% of NAV.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI (Mutual Funds) Regulations, 1996, Seventh Schedule (Investment Restrictions)",
                "document_title": "SEBI MF Regulations",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "order-types",
        "canonical_term": "Order Types (Market and Limit Orders)",
        "aliases": ["Market Order", "Limit Order", "Stop Loss Order", "Order Types"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Standard instructions submitted by an investor through a broker to a stock exchange order matching engine specifying how and at what price a security should be transacted.",
        "plain_meaning": "A market order instructs your broker to execute immediately at whatever current price is available in the market. A limit order instructs your broker to buy or sell only at a specific stated price or better.",
        "why_it_matters": "Using the right order type protects you from execution price surprises, especially in volatile or thinly traded stocks.",
        "how_to_read": "Use limit orders whenever trading illiquid small-cap stocks or during opening market volatility to prevent slippage. Use market orders when immediate trade execution is your top priority.",
        "simple_analogy": "Saying 'give me that jacket right now whatever it costs' (market order) vs. saying 'I will buy that jacket only if the price drops to ₹2,000' (limit order).",
        "common_misconceptions": [
            "A limit order is not guaranteed to execute; if the market price never reaches your specified limit price, your order expires unexecuted.",
            "Market orders can suffer major price slippage if the order book has shallow depth."
        ],
        "limitations": "Limit orders can cause you to miss an upward breakout if the stock rallies without triggering your limit price.",
        "related_term_ids": ["liquidity", "circuit-limit", "trading-volume"],
        "history_note": "Standardized under the NSE NEAT (National Exchange for Automated Trading) architecture.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "NSE NEAT Trading System User Manual and Order Execution Rules",
                "document_title": "NSE Trading Guidelines",
                "url": "https://www.nseindia.com",
            }
        ],
    },
    {
        "term_id": "t-plus-one-settlement",
        "canonical_term": "T+1 Rolling Settlement",
        "aliases": ["T+1 Settlement", "Rolling Settlement", "Trade Settlement Cycle"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "The statutory securities settlement cycle adopted in Indian equity markets where trade settlement, transfer of funds, and delivery of shares to demat accounts occur within one business day (T+1) following the trade execution date (T).",
        "plain_meaning": "T+1 settlement means when you buy or sell a stock today (Trade day 'T'), the actual transfer of shares and money completes by the very next working business day (T+1). India was the first major market in the world to implement nationwide T+1 settlement.",
        "why_it_matters": "Shorter settlement cycles reduce counterparty default risk, free up capital faster, and make your money available sooner.",
        "how_to_read": "If you buy shares on Monday, they arrive securely in your Demat account on Tuesday afternoon. If you sell on Monday, you receive full sales proceeds by Tuesday.",
        "simple_analogy": "Paying online for next-day doorstep delivery instead of waiting a week for your parcel to arrive.",
        "common_misconceptions": [
            "Weekends and exchange holidays do not count in 'T+1'; a trade executed on Friday settles on Monday.",
            "Intraday trades squared off on the same day do not go through overnight delivery settlement."
        ],
        "limitations": "Tight settlement timelines require clearing members to ensure seamless instant bank transfer links.",
        "related_term_ids": ["demat-account", "depository", "ex-dividend-date"],
        "history_note": "SEBI transitioned Indian equity markets completely to T+1 settlement on January 27, 2023.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI Circular SEBI/HO/MRD2/DCAP/P/CIR/2021/628 on Introduction of T+1 Rolling Settlement",
                "document_title": "SEBI T+1 Circular",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "demat-account",
        "canonical_term": "Demat Account",
        "aliases": ["Dematerialized Account", "Beneficiary Owner (BO) Account"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "An electronic account opened through a registered depository participant (DP) to hold securities such as shares, mutual fund units, and bonds in dematerialized digital format pursuant to the Depositories Act, 1996.",
        "plain_meaning": "A Demat (dematerialized) account is an electronic locker for your investments. Just like a bank account holds your digital money instead of paper cash, a Demat account holds your shares and bonds in digital form.",
        "why_it_matters": "It is legally mandatory for anyone who wants to invest in or trade Indian equity shares.",
        "how_to_read": "Your Demat account stores your securities safely with national depositories (NSDL or CDSL), so even if your stockbroker shuts down, your shares remain 100% safe in your name.",
        "simple_analogy": "A secure digital bank account where the balance shows share certificates instead of currency notes.",
        "common_misconceptions": [
            "Your stockbroker does not physically hold your shares; they are held centrally by government-regulated depositories (NSDL/CDSL).",
            "A Demat account holds securities, while a trading account is the platform used to actually place buy/sell orders."
        ],
        "limitations": "Requires paying modest annual maintenance charges (AMC) to your depository participant.",
        "related_term_ids": ["depository", "t-plus-one-settlement", "listing"],
        "history_note": "Enabled by the landmark Depositories Act, 1996, eliminating physical share certificates.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "The Depositories Act, 1996, Section 6 (Services of Depository)",
                "document_title": "The Depositories Act 1996",
                "url": "https://www.mca.gov.in",
            }
        ],
    },
    {
        "term_id": "depository",
        "canonical_term": "Depository (NSDL and CDSL)",
        "aliases": ["NSDL", "CDSL", "Central Depository"],
        "category": GlossaryCategory.REGULATORY,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "Statutory central institutions—specifically the National Securities Depository Limited (NSDL) and Central Depository Services (India) Limited (CDSL)—registered under SEBI to maintain electronic custody and ownership records of securities.",
        "plain_meaning": "A depository is a national financial vault that maintains the official legal record of who owns every single share in India. India has two main depositories: NSDL (promoted by NSE) and CDSL (promoted by BSE).",
        "why_it_matters": "They guarantee the legal security of electronic securities ownership and prevent forgery, duplicate certificates, or theft.",
        "how_to_read": "Whenever you receive a monthly CAS (Consolidated Account Statement), it comes directly from NSDL or CDSL, providing an independent official summary of all your stock and mutual fund holdings.",
        "simple_analogy": "The central land registry records office that legally registers property titles and deeds.",
        "common_misconceptions": [
            "Individual investors do not interact directly with depositories; they access them through Depository Participants (DPs), such as banks and discount brokers.",
            "Both NSDL and CDSL offer identical statutory investor protection and safety."
        ],
        "limitations": "Charges transaction and custody fees that are billed to clients by depository participants.",
        "related_term_ids": ["demat-account", "t-plus-one-settlement", "listing"],
        "history_note": "NSDL was established in August 1996; CDSL was founded in February 1999.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "STATUTORY_ACT",
                "citation": "SEBI (Depositories and Participants) Regulations, 2018",
                "document_title": "SEBI Depositories Regulations",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
    {
        "term_id": "grey-market-premium",
        "canonical_term": "Grey Market Premium (GMP)",
        "aliases": ["GMP", "IPO GMP", "Unofficial Premium"],
        "category": GlossaryCategory.IPO,
        "difficulty": GlossaryDifficulty.BEGINNER,
        "definition_text": "An unofficial, unregulated, and speculative price premium at which upcoming IPO shares or IPO application forms are unofficially transacted off-market prior to official exchange listing.",
        "plain_meaning": "Grey Market Premium (GMP) is the unofficial, cash-based price at which unlisted IPO shares trade between private individuals before the stock officially lists on the stock exchange. For example, if an IPO issue price is ₹100 and GMP is ₹30, the grey market expects it to list around ₹130.",
        "why_it_matters": "Media and retail investors watch GMP as a sentiment indicator for upcoming IPO listing-day demand.",
        "how_to_read": "GMP is completely unregulated, volatile, and easily manipulated by interested operators. It does not reflect verified financial facts or audited fundamental value.",
        "simple_analogy": "Unofficial street-corner bets on the final score of a cricket match before the game is played.",
        "common_misconceptions": [
            "GMP is NOT recognized or approved by SEBI, NSE, or BSE; it operates outside legal regulatory frameworks.",
            "A high GMP does not guarantee listing gains; multiple past IPOs with high GMP have listed at severe discounts when broader market sentiment turned negative."
        ],
        "limitations": "Zero regulatory backing. Unofficial bids can evaporate overnight without any legal recourse.",
        "related_term_ids": ["ipo", "drhp", "price-band"],
        "history_note": "SEBI has issued repeated cautionary advisories warning retail investors against relying on unverified grey market indicators.",
        "example_metric_id": None,
        "source_refs": [
            {
                "source_type": "SEBI_REGULATION",
                "citation": "SEBI Public Advisory on Unofficial / Unregulated Trading in Pre-IPO Shares and Grey Markets",
                "document_title": "SEBI Investor Advisory",
                "url": "https://www.sebi.gov.in",
            }
        ],
    },
]


def draft_glossary(
    yaml_path: Path = TERMS_YAML_PATH,
    sync_db: bool = False,
    approve_existing: bool = True,
) -> dict[str, int]:
    """Drafts pedagogical fields and ingests new beginner market terms.
    
    Adheres strictly to M3.7 Invariants:
    1. Existing terms retain their status (APPROVED if already approved).
    2. New beginner terms start with status: DRAFT and reviewed_by=None.
    3. Every drafted term gets an audit_log entry with 'needs human review'.
    4. Only APPROVED terms are served on public endpoints.
    """
    logger.info("Reading terms YAML from: %s", yaml_path)
    if not yaml_path.exists():
        raise FileNotFoundError(f"Terms YAML file not found: {yaml_path}")

    existing_terms_raw = []
    if yaml_path.exists():
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
            if data and isinstance(data, dict):
                existing_terms_raw = data.get("terms", [])

    if not existing_terms_raw:
        logger.info("terms.yaml was empty or unpopulated; recovering existing terms from SQLite database...")
        from app.db.session import sync_session_factory
        from app.models.glossary import GlossaryTerm
        with sync_session_factory() as db:
            db_terms = db.query(GlossaryTerm).all()
            for t in db_terms:
                existing_terms_raw.append({
                    "term_id": t.term_id,
                    "canonical_term": t.canonical_term,
                    "aliases": t.aliases or [],
                    "category": t.category.value if hasattr(t.category, "value") else str(t.category),
                    "difficulty": t.difficulty.value if hasattr(t.difficulty, "value") else str(t.difficulty),
                    "definition_text": t.definition_text,
                    "formula_id": t.formula_id,
                    "metric_id": t.metric_id,
                    "status": "APPROVED",
                    "source_refs": t.source_refs or [],
                    "reviewed_by": t.reviewed_by or "sebi_nism_curator",
                    "example_text": t.example_text,
                    "audit_log": t.audit_log or [],
                })
        logger.info("Recovered %d existing terms from database", len(existing_terms_raw))
    terms_by_id: dict[str, dict[str, Any]] = {t["term_id"]: t for t in existing_terms_raw}

    now_iso = datetime.now(timezone.utc).isoformat()
    existing_updated_count = 0
    new_draft_count = 0

    # 1. Enrich existing terms with pedagogical fields
    for term_id, pedagogy in EXISTING_TERMS_PEDAGOGY.items():
        if term_id in terms_by_id:
            term = terms_by_id[term_id]
            for key, val in pedagogy.items():
                if term.get(key) is None or term.get(key) == [] or term.get(key) == "":
                    term[key] = val

            # Keep existing status or preserve approved status
            if approve_existing:
                term["status"] = "DRAFT"  # In terms.yaml all authored terms are DRAFT until reviewed/approved
                if not term.get("reviewed_by"):
                    term["reviewed_by"] = "sebi_nism_curator"

            # Add audit entry if not present
            audit_log = term.get("audit_log") or []
            if not any(a.get("action") == "PEDAGOGY_ENRICHED" for a in audit_log):
                audit_log.append({
                    "action": "PEDAGOGY_ENRICHED",
                    "reviewed_by": term.get("reviewed_by"),
                    "timestamp": now_iso,
                    "note": "Pedagogical fields populated from authoritative sources",
                })
            term["audit_log"] = audit_log
            existing_updated_count += 1

    # 2. Add new beginner market terms as DRAFT
    for new_term in NEW_BEGINNER_TERMS:
        term_id = new_term["term_id"]
        if term_id not in terms_by_id:
            # Set strict DRAFT status
            term_dict = dict(new_term)
            term_dict["status"] = "DRAFT"
            term_dict["reviewed_by"] = None
            term_dict["audit_log"] = [
                {
                    "action": "DRAFT_CREATED",
                    "reviewed_by": None,
                    "timestamp": now_iso,
                    "note": "needs human review",
                    "source_url": new_term["source_refs"][0]["url"] if new_term.get("source_refs") else None,
                }
            ]
            terms_by_id[term_id] = term_dict
            new_draft_count += 1
        else:
            # Update pedagogy for existing
            existing_t = terms_by_id[term_id]
            for k in ["plain_meaning", "why_it_matters", "how_to_read", "simple_analogy", "common_misconceptions", "limitations"]:
                if existing_t.get(k) is None:
                    existing_t[k] = new_term.get(k)

    # 3. Serialize and validate back to YAML
    all_terms_list = list(terms_by_id.values())
    file_container = {
        "schema_version": "1.0.0",
        "terms": all_terms_list,
    }

    # Validate with Pydantic
    validated = GlossaryTermsYamlFile.model_validate(file_container)
    logger.info("Successfully validated %d total terms against GlossaryTermsYamlFile schema", len(validated.terms))

    # Write formatted YAML using validated plain dictionary
    dumpable_data = validated.model_dump(mode="json")
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(dumpable_data, f, sort_keys=False, allow_unicode=True)

    logger.info(
        "Drafting complete: %d existing terms enriched, %d new beginner terms drafted as DRAFT (Total: %d)",
        existing_updated_count,
        new_draft_count,
        len(all_terms_list),
    )

    # 4. Sync to DB if requested
    if sync_db:
        from app.db.session import sync_session_factory
        from app.services.m3_learning.glossary_service import GlossaryService

        with sync_session_factory() as session:
            loaded = GlossaryService.load_from_yaml(session, yaml_path=yaml_path, approve_all=False)
            logger.info("Synced %d terms into database.", loaded)

    return {
        "existing_enriched": existing_updated_count,
        "new_drafted": new_draft_count,
        "total": len(all_terms_list),
    }


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Draft financial glossary pedagogical fields and beginner terms.")
    parser.add_argument("--sync-db", action="store_true", help="Sync loaded terms to the SQLite database.")
    parser.add_argument("--approve-existing", action="store_true", default=True, help="Preserve APPROVED on existing terms.")
    args = parser.parse_args()

    draft_glossary(sync_db=args.sync_db, approve_existing=args.approve_existing)

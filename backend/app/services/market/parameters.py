"""RegIntel Finance - Revised Module 2 Parameter Scorecard Registry.

Adheres strictly to Revised M2 Part 3 (Parameters) & Part 4 (Rules 2, 6):
- Distinguishes BEGINNER tier (~12 plain measures) and EXPERT tier (comprehensive).
- Defines direction: HIGHER_FAVOURABLE, LOWER_FAVOURABLE, NEUTRAL.
- Ties every parameter to an M3 glossary slug and plain/expert explanations.
- Strict anti-recommendation disclaimer: Higher/Lower indicates standard financial convention only.
"""

from enum import Enum
from typing import Any
from pydantic import BaseModel


class ParameterTier(str, Enum):
    BEGINNER = "BEGINNER"
    EXPERT = "EXPERT"


class ParameterDirection(str, Enum):
    HIGHER_FAVOURABLE = "HIGHER_FAVOURABLE"
    LOWER_FAVOURABLE = "LOWER_FAVOURABLE"
    NEUTRAL = "NEUTRAL"


class MetricCategory(str, Enum):
    MARKET = "Market & Price"
    VALUATION = "Valuation"
    PROFITABILITY = "Profitability & Returns"
    GROWTH = "Growth"
    SOLVENCY = "Solvency & Financial Health"
    OWNERSHIP = "Shareholding & Governance"
    RISK = "Risk & Volatility"


class MetricDefinition(BaseModel):
    metric_id: str
    category: MetricCategory
    tier: ParameterTier
    plain_label: str
    expert_label: str
    direction: ParameterDirection
    unit: str
    beginner_explanation: str
    expert_note: str
    glossary_slug: str


METRIC_REGISTRY: list[MetricDefinition] = [
    # --- BEGINNER METRICS ---
    MetricDefinition(
        metric_id="last_price",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="Last Price & 1-Day Change",
        expert_label="Last Traded Price (LTP)",
        direction=ParameterDirection.NEUTRAL,
        unit="INR",
        beginner_explanation="The latest closing or live transaction price of one share.",
        expert_note="Unadjusted for intraday settlement spread; quotes refreshed during market hours.",
        glossary_slug="last-traded-price",
    ),
    MetricDefinition(
        metric_id="market_cap",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="Company Size (Market Cap)",
        expert_label="Market Capitalization (INR Cr)",
        direction=ParameterDirection.NEUTRAL,
        unit="INR_CRORE",
        beginner_explanation="Total market valuation of all company shares outstanding.",
        expert_note="Derived as current share price multiplied by total free-float shares outstanding.",
        glossary_slug="market-capitalization",
    ),
    MetricDefinition(
        metric_id="return_1y",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="1-Year Return",
        expert_label="1-Year Absolute Price Return (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Percentage gain or loss over the trailing 365 days.",
        expert_note="Split and dividend-adjusted closing price percentage change over 250 trading sessions.",
        glossary_slug="one-year-return",
    ),
    MetricDefinition(
        metric_id="cagr_3y",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="3-Year Annual Return (CAGR)",
        expert_label="3-Year Compound Annual Growth Rate (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Smoothed annual rate of investment growth over 3 years.",
        expert_note="Geometric annualized return: (P_end / P_start)^(1/3) - 1 on adjusted series.",
        glossary_slug="cagr",
    ),
    MetricDefinition(
        metric_id="range_52w_position",
        category=MetricCategory.MARKET,
        tier=ParameterTier.BEGINNER,
        plain_label="52-Week Range Position",
        expert_label="Position in 52-Week High/Low (%)",
        direction=ParameterDirection.NEUTRAL,
        unit="PERCENT",
        beginner_explanation="Where the current price sits between its highest and lowest price over the past year.",
        expert_note="(LTP - 52W_Low) / (52W_High - 52W_Low) * 100 on continuous trading bars.",
        glossary_slug="52-week-range",
    ),
    MetricDefinition(
        metric_id="pe_trailing",
        category=MetricCategory.VALUATION,
        tier=ParameterTier.BEGINNER,
        plain_label="P/E Ratio (Price to Earnings)",
        expert_label="Trailing P/E Ratio (TTM)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="RATIO",
        beginner_explanation="How much investors pay for every ₹1 of company profit. Lower is generally considered cheaper.",
        expert_note="Price divided by trailing 12-month diluted EPS. Not meaningful when earnings are negative.",
        glossary_slug="pe-ratio",
    ),
    MetricDefinition(
        metric_id="dividend_yield",
        category=MetricCategory.VALUATION,
        tier=ParameterTier.BEGINNER,
        plain_label="Dividend Yield",
        expert_label="Annual Dividend Yield (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Annual dividend payout as a percentage of current share price.",
        expert_note="Annualized dividend per share divided by current price.",
        glossary_slug="dividend-yield",
    ),
    MetricDefinition(
        metric_id="net_profit_margin",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.BEGINNER,
        plain_label="Net Profit Margin",
        expert_label="Net Profit Margin (PAT %)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Percentage of total sales converted into actual bottom-line profit.",
        expert_note="Profit after tax (PAT) divided by Revenue from Operations.",
        glossary_slug="net-profit-margin",
    ),
    MetricDefinition(
        metric_id="revenue_fy",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.BEGINNER,
        plain_label="Revenue (latest filing year)",
        expert_label="Revenue from Operations (INR Cr)",
        direction=ParameterDirection.NEUTRAL,
        unit="INR_CRORE",
        beginner_explanation="Total sales the company reported for the year, taken from its own filing.",
        expert_note="Revenue from operations as reported in the company's filing (period and basis shown).",
        glossary_slug="revenue-from-operations",
    ),
    MetricDefinition(
        metric_id="net_profit_fy",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.BEGINNER,
        plain_label="Net Profit (latest filing year)",
        expert_label="Profit After Tax (INR Cr)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="INR_CRORE",
        beginner_explanation="Profit left after all costs and taxes for the year; a negative number is a loss.",
        expert_note="Profit after tax as reported in the company's filing (period and basis shown).",
        glossary_slug="profit-after-tax",
    ),
    MetricDefinition(
        metric_id="revenue_growth_yoy",
        category=MetricCategory.GROWTH,
        tier=ParameterTier.BEGINNER,
        plain_label="Revenue Growth (Year-over-Year)",
        expert_label="YoY Revenue Growth (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="How fast company sales expanded compared to the previous year.",
        expert_note="(Revenue_t - Revenue_t-1) / Revenue_t-1 on consolidated fiscal financials.",
        glossary_slug="revenue-growth",
    ),
    MetricDefinition(
        metric_id="debt_to_equity",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.BEGINNER,
        plain_label="Debt-to-Equity (How Much Debt)",
        expert_label="Total Debt / Total Equity (x)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="RATIO",
        beginner_explanation="Proportion of borrowed funds relative to owners' equity. Lower indicates less financial burden.",
        expert_note="Total borrowings divided by shareholder funds. Not comparable for banks or NBFCs.",
        glossary_slug="debt-to-equity",
    ),
    MetricDefinition(
        metric_id="promoter_holding",
        category=MetricCategory.OWNERSHIP,
        tier=ParameterTier.BEGINNER,
        plain_label="Promoter Holding %",
        expert_label="Promoter & Promoter Group Stake (%)",
        direction=ParameterDirection.NEUTRAL,
        unit="PERCENT",
        beginner_explanation="Percentage of the company owned by its founders and controlling group.",
        expert_note="Statutory shareholding disclosure percentage filed quarterly with exchanges.",
        glossary_slug="promoter-holding",
    ),
    MetricDefinition(
        metric_id="public_holding",
        category=MetricCategory.OWNERSHIP,
        tier=ParameterTier.BEGINNER,
        plain_label="Public Holding %",
        expert_label="Non-Institutional Public Holding (%)",
        direction=ParameterDirection.NEUTRAL,
        unit="PERCENT",
        beginner_explanation="Share of the company owned by retail public and non-promoter entities.",
        expert_note="Public shareholding float as classified under SEBI (LODR) regulations.",
        glossary_slug="public-holding",
    ),
    MetricDefinition(
        metric_id="volatility_1y",
        category=MetricCategory.RISK,
        tier=ParameterTier.BEGINNER,
        plain_label="1-Year Price Volatility (How Bumpy)",
        expert_label="Annualized Standard Deviation of Daily Returns (%)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="How sharply the stock price fluctuates day to day. Lower indicates calmer movements.",
        expert_note="Daily log return sample standard deviation multiplied by sqrt(252).",
        glossary_slug="volatility",
    ),

    # --- EXPERT METRICS ---
    MetricDefinition(
        metric_id="pb_ratio",
        category=MetricCategory.VALUATION,
        tier=ParameterTier.EXPERT,
        plain_label="P/B Ratio (Price to Book)",
        expert_label="Price-to-Book Value (P/B)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="RATIO",
        beginner_explanation="Market price relative to accounting net worth.",
        expert_note="Current stock price divided by latest reported book value per share.",
        glossary_slug="pb-ratio",
    ),
    MetricDefinition(
        metric_id="ev_to_ebitda",
        category=MetricCategory.VALUATION,
        tier=ParameterTier.EXPERT,
        plain_label="EV / EBITDA",
        expert_label="Enterprise Value to EBITDA (x)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="RATIO",
        beginner_explanation="Total business cost relative to operating cash earnings.",
        expert_note="(Market Cap + Net Debt) divided by earnings before interest, tax, depreciation & amortization.",
        glossary_slug="ev-ebitda",
    ),
    MetricDefinition(
        metric_id="roe",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.EXPERT,
        plain_label="Return on Equity (ROE)",
        expert_label="Return on Average Equity (ROAE %)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Efficiency of profit generation on shareholder capital.",
        expert_note="Net profit after tax divided by average total shareholders' equity.",
        glossary_slug="roe",
    ),
    MetricDefinition(
        metric_id="roce",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.EXPERT,
        plain_label="Return on Capital Employed (ROCE)",
        expert_label="Pre-Tax ROCE (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Efficiency of operating profit generated across all capital providers (debt + equity).",
        expert_note="EBIT divided by Total Capital Employed (Total Assets minus Current Liabilities).",
        glossary_slug="roce",
    ),
    MetricDefinition(
        metric_id="operating_margin",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.EXPERT,
        plain_label="Operating Margin (EBITDA %)",
        expert_label="Operating Margin (EBITDA / Sales %)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Core business earnings before accounting non-cash charges.",
        expert_note="EBITDA divided by Total Revenue from Operations.",
        glossary_slug="operating-margin",
    ),
    MetricDefinition(
        metric_id="interest_coverage",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.EXPERT,
        plain_label="Interest Coverage Ratio",
        expert_label="EBIT / Finance Costs (x)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="RATIO",
        beginner_explanation="How easily operating earnings cover ongoing interest expenses.",
        expert_note="Earnings Before Interest and Taxes (EBIT) divided by Finance Costs. Often unavailable for banks.",
        glossary_slug="interest-coverage",
    ),
    MetricDefinition(
        metric_id="promoter_pledged",
        category=MetricCategory.OWNERSHIP,
        tier=ParameterTier.EXPERT,
        plain_label="Promoter Shares Pledged %",
        expert_label="Promoter Shares Encumbered / Pledged (%)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Percentage of promoter shares locked as loan collateral. Lower is generally safer.",
        expert_note="Total pledged promoter shares divided by total promoter share count.",
        glossary_slug="promoter-pledge",
    ),
    MetricDefinition(
        metric_id="fii_holding",
        category=MetricCategory.OWNERSHIP,
        tier=ParameterTier.EXPERT,
        plain_label="FII Holding %",
        expert_label="Foreign Institutional Investors Stake (%)",
        direction=ParameterDirection.NEUTRAL,
        unit="PERCENT",
        beginner_explanation="Percentage owned by registered foreign institutional funds.",
        expert_note="Foreign portfolio investors (FPI/FII Category I and II) total holding.",
        glossary_slug="fii-holding",
    ),
    MetricDefinition(
        metric_id="dii_holding",
        category=MetricCategory.OWNERSHIP,
        tier=ParameterTier.EXPERT,
        plain_label="DII Holding %",
        expert_label="Domestic Institutional Investors Stake (%)",
        direction=ParameterDirection.NEUTRAL,
        unit="PERCENT",
        beginner_explanation="Percentage owned by mutual funds, insurance companies, and domestic banks.",
        expert_note="Total domestic mutual funds, LIC/insurers, and banks equity holding.",
        glossary_slug="dii-holding",
    ),
    MetricDefinition(
        metric_id="beta_nifty",
        category=MetricCategory.RISK,
        tier=ParameterTier.EXPERT,
        plain_label="Beta vs Nifty 50",
        expert_label="1-Year Rolling Beta vs Nifty 50",
        direction=ParameterDirection.NEUTRAL,
        unit="RATIO",
        beginner_explanation="Sensitivity of stock price swings relative to the overall market.",
        expert_note="Covariance(r_stock, r_nifty) / Variance(r_nifty) over 250 trading sessions.",
        glossary_slug="beta",
    ),
    MetricDefinition(
        metric_id="max_drawdown_3y",
        category=MetricCategory.RISK,
        tier=ParameterTier.EXPERT,
        plain_label="Max Drawdown (3-Year)",
        expert_label="Peak-to-Trough Maximum Drawdown (%)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="The steepest peak-to-trough drop over the last 3 years.",
        expert_note="Max(Peak - Trough) / Peak on adjusted continuous historical price series.",
        glossary_slug="max-drawdown",
    ),
    # --- LENDER-SPECIFIC EXPERT METRICS (CSV-IMPORTABLE) ---
    MetricDefinition(
        metric_id="net_interest_margin",
        category=MetricCategory.PROFITABILITY,
        tier=ParameterTier.EXPERT,
        plain_label="Net Interest Margin (NIM) %",
        expert_label="Net Interest Margin (NIM) (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Net interest income earned relative to total interest-generating lending assets.",
        expert_note="Annualized net interest income divided by average earning assets.",
        glossary_slug="net-interest-margin",
    ),
    MetricDefinition(
        metric_id="gross_npa",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.EXPERT,
        plain_label="Gross NPA %",
        expert_label="Gross Non-Performing Assets (GNPA) (%)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Proportion of total loan advances that are overdue or default-classified. Lower is better.",
        expert_note="Total gross non-performing assets divided by total gross advances as per RBI guidelines.",
        glossary_slug="gross-npa",
    ),
    MetricDefinition(
        metric_id="net_npa",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.EXPERT,
        plain_label="Net NPA %",
        expert_label="Net Non-Performing Assets (NNPA) (%)",
        direction=ParameterDirection.LOWER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Bad loans remaining after subtracting provision reserves. Lower is better.",
        expert_note="Gross NPA minus cumulative provisioning divided by net advances.",
        glossary_slug="net-npa",
    ),
    MetricDefinition(
        metric_id="capital_adequacy",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.EXPERT,
        plain_label="Capital Adequacy Ratio (CRAR) %",
        expert_label="Capital Adequacy Ratio (CAR / CRAR) (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="A lender's available capital buffer expressed as a percentage of its risk-weighted credit exposures.",
        expert_note="Tier 1 plus Tier 2 capital divided by total risk-weighted assets under Basel III norms.",
        glossary_slug="capital-adequacy-ratio",
    ),
    MetricDefinition(
        metric_id="casa_ratio",
        category=MetricCategory.SOLVENCY,
        tier=ParameterTier.EXPERT,
        plain_label="CASA Ratio %",
        expert_label="Current Account Savings Account (CASA) Ratio (%)",
        direction=ParameterDirection.HIGHER_FAVOURABLE,
        unit="PERCENT",
        beginner_explanation="Share of total deposits held in low-cost checking and savings accounts.",
        expert_note="Total current plus savings deposits divided by aggregate deposits.",
        glossary_slug="casa-ratio",
    ),
]

METRICS_BY_ID: dict[str, MetricDefinition] = {m.metric_id: m for m in METRIC_REGISTRY}


def get_metrics_for_tier(tier: ParameterTier) -> list[MetricDefinition]:
    """Returns metric definitions according to requested user sophistication."""
    if tier == ParameterTier.BEGINNER:
        return [m for m in METRIC_REGISTRY if m.tier == ParameterTier.BEGINNER]
    return list(METRIC_REGISTRY)


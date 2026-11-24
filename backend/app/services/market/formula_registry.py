"""RegIntel Finance - Module 2 & 3 Formula Registry.

Authoritative catalog of financial formulas used across M2 Parameter Scorecards
and M3 Educational Glossary Definitions.
"""

from typing import Any
from pydantic import BaseModel, Field


class FormulaDefinition(BaseModel):
    """Specification of an approved financial calculation formula."""

    formula_id: str = Field(..., description="Unique immutable formula identifier")
    name: str = Field(..., description="Standard financial formula name")
    expression: str = Field(..., description="Mathematical or accounting representation")
    latex_expression: str = Field(..., description="LaTeX formatted formula for educational rendering")
    inputs: list[str] = Field(default_factory=list, description="Required metric or fact inputs")
    unit: str = Field(..., description="Resulting unit (PERCENT, RATIO, INR, INR_CRORE, etc.)")
    description: str = Field(..., description="Plain-language description of calculation method")


FORMULA_REGISTRY: dict[str, FormulaDefinition] = {
    "formula_ebitda_v1": FormulaDefinition(
        formula_id="formula_ebitda_v1",
        name="Operating EBITDA",
        expression="PAT + Income Tax Expense + Finance Costs + Depreciation & Amortization - Other Income",
        latex_expression=r"\text{EBITDA} = \text{PAT} + \text{Tax} + \text{Finance Costs} + \text{D\&A} - \text{Other Income}",
        inputs=["pat_net_profit", "income_tax_expense", "finance_costs", "depreciation_amortization"],
        unit="INR_CRORE",
        description="Earnings before interest, taxes, depreciation, and amortization, reflecting pure operating profitability.",
    ),
    "formula_pat_margin_v1": FormulaDefinition(
        formula_id="formula_pat_margin_v1",
        name="Profit After Tax Margin",
        expression="(PAT / Revenue from Operations) * 100",
        latex_expression=r"\text{PAT Margin (\%)} = \left(\frac{\text{PAT}}{\text{Revenue from Operations}}\right) \times 100",
        inputs=["pat_net_profit", "revenue_from_operations"],
        unit="PERCENT",
        description="Percentage of total operating revenue retained as bottom-line net profit.",
    ),
    "formula_ebitda_margin_v1": FormulaDefinition(
        formula_id="formula_ebitda_margin_v1",
        name="EBITDA Margin",
        expression="(EBITDA / Revenue from Operations) * 100",
        latex_expression=r"\text{EBITDA Margin (\%)} = \left(\frac{\text{EBITDA}}{\text{Revenue from Operations}}\right) \times 100",
        inputs=["ebitda", "revenue_from_operations"],
        unit="PERCENT",
        description="Operating cash efficiency indicating how much operating profit is made per rupee of revenue.",
    ),
    "formula_roe_v1": FormulaDefinition(
        formula_id="formula_roe_v1",
        name="Return on Equity (ROE)",
        expression="(PAT / Net Worth) * 100",
        latex_expression=r"\text{ROE (\%)} = \left(\frac{\text{PAT}}{\text{Net Worth}}\right) \times 100",
        inputs=["pat_net_profit", "net_worth"],
        unit="PERCENT",
        description="Measures how effectively management deploys shareholders' equity capital to generate profit.",
    ),
    "formula_roce_v1": FormulaDefinition(
        formula_id="formula_roce_v1",
        name="Return on Capital Employed (ROCE)",
        expression="(EBIT / (Total Assets - Current Liabilities)) * 100",
        latex_expression=r"\text{ROCE (\%)} = \left(\frac{\text{EBIT}}{\text{Capital Employed}}\right) \times 100",
        inputs=["ebit", "total_assets", "current_liabilities"],
        unit="PERCENT",
        description="Evaluates operating efficiency across both debt and equity capital employed in the business.",
    ),
    "formula_debt_to_equity_v1": FormulaDefinition(
        formula_id="formula_debt_to_equity_v1",
        name="Debt to Equity Ratio",
        expression="Total Borrowings / Total Equity (Net Worth)",
        latex_expression=r"\text{D/E Ratio} = \frac{\text{Total Debt}}{\text{Net Worth}}",
        inputs=["total_debt", "net_worth"],
        unit="RATIO",
        description="Proportion of equity and debt used by the company to finance its balance sheet assets.",
    ),
    "formula_pe_trailing_v1": FormulaDefinition(
        formula_id="formula_pe_trailing_v1",
        name="Trailing Price to Earnings (P/E)",
        expression="Current Share Price / Trailing 12-Month Diluted EPS",
        latex_expression=r"\text{P/E Ratio} = \frac{\text{Price per Share}}{\text{Diluted EPS}}",
        inputs=["last_price", "diluted_eps"],
        unit="RATIO",
        description="Valuation multiple measuring current market price relative to per-share net earnings.",
    ),
    "formula_pb_v1": FormulaDefinition(
        formula_id="formula_pb_v1",
        name="Price to Book Value (P/B)",
        expression="Current Share Price / Book Value per Share",
        latex_expression=r"\text{P/B Ratio} = \frac{\text{Price per Share}}{\text{Book Value per Share}}",
        inputs=["last_price", "book_value_per_share"],
        unit="RATIO",
        description="Compares the market value of a firm to its historical net asset balance sheet book value.",
    ),
    "formula_market_cap_v1": FormulaDefinition(
        formula_id="formula_market_cap_v1",
        name="Market Capitalization",
        expression="Current Share Price * Total Outstanding Shares",
        latex_expression=r"\text{Market Cap} = \text{Share Price} \times \text{Total Shares Outstanding}",
        inputs=["last_price", "total_shares_outstanding"],
        unit="INR_CRORE",
        description="Total aggregate market value of all issued and outstanding equity shares.",
    ),
    "formula_ev_ebitda_v1": FormulaDefinition(
        formula_id="formula_ev_ebitda_v1",
        name="Enterprise Value to EBITDA",
        expression="(Market Cap + Total Debt - Cash & Cash Equivalents) / EBITDA",
        latex_expression=r"\text{EV/EBITDA} = \frac{\text{Market Cap} + \text{Debt} - \text{Cash}}{\text{EBITDA}}",
        inputs=["market_cap", "total_debt", "cash_equivalents", "ebitda"],
        unit="RATIO",
        description="Capital-structure-neutral multiple comparing enterprise enterprise value to operating cash flow.",
    ),
    "formula_cagr_3y_v1": FormulaDefinition(
        formula_id="formula_cagr_3y_v1",
        name="3-Year Compound Annual Growth Rate",
        expression="((Ending Value / Beginning Value) ** (1/3)) - 1",
        latex_expression=r"\text{CAGR} = \left(\frac{V_{\text{end}}}{V_{\text{start}}}\right)^{\frac{1}{3}} - 1",
        inputs=["ending_value", "beginning_value"],
        unit="PERCENT",
        description="Smoothed annual rate of compound growth over a 3-year trailing period.",
    ),
    "formula_working_capital_v1": FormulaDefinition(
        formula_id="formula_working_capital_v1",
        name="Net Working Capital",
        expression="Current Assets - Current Liabilities",
        latex_expression=r"\text{NWC} = \text{Current Assets} - \text{Current Liabilities}",
        inputs=["current_assets", "current_liabilities"],
        unit="INR_CRORE",
        description="Operating liquidity available to conduct everyday commercial operations.",
    ),
    "formula_current_ratio_v1": FormulaDefinition(
        formula_id="formula_current_ratio_v1",
        name="Current Ratio",
        expression="Current Assets / Current Liabilities",
        latex_expression=r"\text{Current Ratio} = \frac{\text{Current Assets}}{\text{Current Liabilities}}",
        inputs=["current_assets", "current_liabilities"],
        unit="RATIO",
        description="Short-term liquidity ratio assessing ability to cover obligations due within one year.",
    ),
    "formula_interest_coverage_v1": FormulaDefinition(
        formula_id="formula_interest_coverage_v1",
        name="Interest Coverage Ratio",
        expression="EBIT / Finance Costs",
        latex_expression=r"\text{ICR} = \frac{\text{EBIT}}{\text{Finance Costs}}",
        inputs=["ebit", "finance_costs"],
        unit="RATIO",
        description="Margin of safety indicating how many times operating profit covers contractual interest payments.",
    ),
    "formula_book_value_per_share_v1": FormulaDefinition(
        formula_id="formula_book_value_per_share_v1",
        name="Book Value Per Share (BVPS)",
        expression="Net Worth / Total Number of Equity Shares Outstanding",
        latex_expression=r"\text{BVPS} = \frac{\text{Net Worth}}{\text{Total Shares Outstanding}}",
        inputs=["net_worth", "total_shares_outstanding"],
        unit="INR",
        description="Net asset value attributable to each common equity share on balance sheet date.",
    ),
    "formula_eps_v1": FormulaDefinition(
        formula_id="formula_eps_v1",
        name="Earnings Per Share (EPS)",
        expression="Profit After Tax / Weighted Average Number of Shares",
        latex_expression=r"\text{EPS} = \frac{\text{PAT}}{\text{Weighted Average Shares}}",
        inputs=["pat_net_profit", "weighted_average_shares"],
        unit="INR",
        description="Net profit allocated to each outstanding share of common stock.",
    ),
}


def get_formula(formula_id: str) -> FormulaDefinition | None:
    """Retrieves a formula definition by its canonical ID."""
    return FORMULA_REGISTRY.get(formula_id)

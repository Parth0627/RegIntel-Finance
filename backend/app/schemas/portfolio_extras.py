"""
M4.10: Optional Extras Schemas.
Practice Goals Library, Hindsight Stress View, and Teacher/Self-Review Export.
Strictly non-judgmental, zero advice, zero scores, zero gamification.
"""
from datetime import date, datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


# --- Practice Goals Library ---

class PracticeGoalItem(BaseModel):
    id: str = Field(..., description="Unique goal identifier e.g. sector_diversification")
    title: str = Field(..., description="Objective title of the practice goal")
    category: str = Field(..., description="Category: Diversification, Risk, Cost, or Buffer")
    description: str = Field(..., description="Plain-language description of what this checks")
    target_description: str = Field(..., description="Factual target criteria")
    current_value_display: str = Field(..., description="Current factual value in the portfolio")
    status: str = Field(..., description="MET, NOT_MET, or IN_PROGRESS")
    explanation: str = Field(..., description="Factual description of the current status without praise or critique")


class PracticeGoalsResponse(BaseModel):
    portfolio_id: str
    as_of_date: date
    mode: str
    goals: List[PracticeGoalItem]
    disclaimer: str = Field(
        default="Practice goals are factual self-checklists for educational structure. They are not investment recommendations or quality ratings.",
        description="Non-judgmental educational disclaimer"
    )


# --- Hindsight Stress View ---

class HindsightHoldingImpact(BaseModel):
    symbol: str
    weight_pct: float
    return_pct: Optional[float] = None
    data_available: bool = True
    note: Optional[str] = None


class HindsightScenarioResult(BaseModel):
    scenario_id: str
    name: str
    period_start: date
    period_end: date
    description: str
    market_return_pct: float
    portfolio_return_pct: Optional[float] = None
    difference_pct: Optional[float] = None
    data_completeness: str = Field(..., description="FULL_DATA or INSUFFICIENT_DATA")
    missing_symbols: List[str] = Field(default_factory=list)
    holdings_impact: List[HindsightHoldingImpact] = Field(default_factory=list)
    reading: str = Field(..., description="Plain descriptive explanation of what happened to this mix")


class HindsightStressResponse(BaseModel):
    portfolio_id: str
    as_of_date: date
    disclaimer: str = Field(
        default="Looking back, not a forecast. Past or simulated movements do not predict future performance. Uses current holding weights.",
        description="Mandatory hindsight educational disclaimer"
    )
    scenarios: List[HindsightScenarioResult]


# --- Teacher / Self-Review Export ---

class TeacherExportResponse(BaseModel):
    portfolio_id: str
    portfolio_name: str
    generated_at: datetime
    as_of_date: date
    mode: str
    html_content: str

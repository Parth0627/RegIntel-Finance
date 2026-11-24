"""M2 Comparison Insights package."""
from app.services.m2_comparison.insights import (
    InsightEngine,
    InsightObject,
    InsightType,
    format_indian_number,
    format_metric_value,
)

__all__ = [
    "InsightEngine",
    "InsightObject",
    "InsightType",
    "format_indian_number",
    "format_metric_value",
]

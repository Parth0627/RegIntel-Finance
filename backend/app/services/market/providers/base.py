"""Shared types for daily price providers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Protocol


@dataclass(frozen=True)
class DailyBar:
    trade_date: date
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int


class ProviderError(Exception):
    """A provider call failed. Messages must never contain credentials or tokens."""

    def __init__(self, kind: str, detail: str = "") -> None:
        self.kind = kind
        self.detail = detail
        super().__init__(f"{kind}: {detail}" if detail else kind)


class ProviderUnavailable(ProviderError):
    """Provider is disabled or not configured; callers should fall back."""


class DailyBarProvider(Protocol):
    name: str
    label: str
    adjusted: bool

    def is_configured(self) -> tuple[bool, str]:
        """Returns (configured, reason_if_not)."""
        ...

    def fetch_daily(self, symbol: str, start: date, end: date) -> list[DailyBar]:
        """Daily bars for ``symbol`` with start <= trade_date <= end."""
        ...

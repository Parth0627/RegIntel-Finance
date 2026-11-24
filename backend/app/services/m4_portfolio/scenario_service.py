"""M4.7 Scenario Service & Replay Time Controller.

Manages YAML-based historical scenarios, resolves trading day calendars without look-ahead,
and advances the simulation clock deterministically.
"""

from datetime import date, datetime
import glob
from pathlib import Path
import random
from typing import Any

from sqlalchemy import select, func
from sqlalchemy.orm import Session
import yaml

from app.models.portfolio import Portfolio, PortfolioMode
from app.models.market import PriceBar


SCENARIOS_DIR = Path(__file__).resolve().parents[4] / "data" / "scenarios"


class ScenarioService:
    """Service for loading historical replay scenarios and advancing simulation time."""

    @classmethod
    def load_all_scenarios(cls, reveal_notes: bool = False) -> list[dict[str, Any]]:
        """Loads all scenario YAML definitions from data/scenarios."""
        scenarios: list[dict[str, Any]] = []
        pattern = str(SCENARIOS_DIR / "*.yaml")
        for fpath in sorted(glob.glob(pattern)):
            try:
                with open(fpath, "r", encoding="utf-8") as f:
                    sc = yaml.safe_load(f)
                    if sc and "scenario_id" in sc:
                        if not reveal_notes:
                            sc = dict(sc)
                            sc["notes"] = None
                        scenarios.append(sc)
            except Exception as e:
                pass
        return scenarios

    @classmethod
    def get_scenario(cls, scenario_id: str, reveal_notes: bool = False) -> dict[str, Any] | None:
        """Retrieves a single scenario by ID."""
        for sc in cls.load_all_scenarios(reveal_notes=True):
            if sc.get("scenario_id") == scenario_id:
                if not reveal_notes:
                    sc = dict(sc)
                    sc["notes"] = None
                return sc
        return None

    @classmethod
    def get_random_scenario(cls, reveal_notes: bool = False) -> dict[str, Any] | None:
        """Returns a randomly selected starter scenario."""
        scenarios = cls.load_all_scenarios(reveal_notes=reveal_notes)
        if not scenarios:
            return None
        return random.choice(scenarios)

    @classmethod
    def get_scenario_trading_days(
        cls, session: Session, start_date: date, end_date: date
    ) -> list[date]:
        """Queries verified price bars to return the exact sorted list of trading days in window."""
        stmt = (
            select(PriceBar.trade_date)
            .where(
                PriceBar.trade_date >= start_date,
                PriceBar.trade_date <= end_date,
            )
            .distinct()
            .order_by(PriceBar.trade_date.asc())
        )
        return list(session.scalars(stmt).all())

    @classmethod
    def advance_time(
        cls,
        session: Session,
        portfolio: Portfolio,
        action: str,
        target_date_str: str | None = None,
    ) -> dict[str, Any]:
        """Advances the simulation clock forward. Time cannot move backward."""
        if portfolio.mode != PortfolioMode.REPLAY and str(portfolio.mode) != "REPLAY":
            raise ValueError("Time controls are strictly permitted only for REPLAY portfolios.")

        if portfolio.is_finished and action != "finish":
            raise ValueError("Replay scenario has already completed. Restart the scenario to practise again.")

        scenario = cls.get_scenario(portfolio.scenario_id or "replay-a-2022", reveal_notes=True)
        if not scenario:
            raise ValueError(f"Scenario '{portfolio.scenario_id}' not found.")

        sim_start = portfolio.sim_start or datetime.strptime(scenario["start_date"], "%Y-%m-%d").date()
        sim_end = portfolio.sim_end or datetime.strptime(scenario["end_date"], "%Y-%m-%d").date()
        trading_days = cls.get_scenario_trading_days(session, sim_start, sim_end)
        if not trading_days:
            raise ValueError("No valid trading days found for scenario window.")

        curr_sim_date = portfolio.sim_date or sim_start

        # Find current index
        try:
            curr_idx = trading_days.index(curr_sim_date)
        except ValueError:
            # If current date is between or before, find closest >=
            matches = [i for i, d in enumerate(trading_days) if d >= curr_sim_date]
            curr_idx = matches[0] if matches else 0

        new_idx = curr_idx

        if action == "next_day":
            new_idx = min(curr_idx + 1, len(trading_days) - 1)
        elif action == "next_week":
            # Jump ~5 trading sessions
            new_idx = min(curr_idx + 5, len(trading_days) - 1)
        elif action == "next_month":
            # Jump ~21 trading sessions
            new_idx = min(curr_idx + 21, len(trading_days) - 1)
        elif action == "skip_to_date":
            if not target_date_str:
                raise ValueError("target_date is required for skip_to_date action.")
            target_dt = datetime.strptime(target_date_str.strip(), "%Y-%m-%d").date()
            if target_dt <= curr_sim_date:
                raise ValueError(f"Time can only move forward: target date {target_dt} is not after current date {curr_sim_date}.")
            if target_dt > sim_end:
                raise ValueError(f"Target date {target_dt} exceeds scenario end date {sim_end}.")

            matches = [i for i, d in enumerate(trading_days) if d >= target_dt]
            if not matches:
                new_idx = len(trading_days) - 1
            else:
                new_idx = matches[0]
        elif action == "finish":
            new_idx = len(trading_days) - 1
        else:
            raise ValueError(f"Unknown time advance action: '{action}'.")

        # Update portfolio simulation state
        new_date = trading_days[new_idx]
        portfolio.sim_date = new_date

        if new_idx >= len(trading_days) - 1 or action == "finish":
            portfolio.is_finished = True

        session.commit()

        return {
            "action": action,
            "sim_date": new_date.isoformat(),
            "sim_start": sim_start.isoformat(),
            "sim_end": sim_end.isoformat(),
            "is_finished": portfolio.is_finished,
            "day_index": new_idx + 1,
            "total_days": len(trading_days),
            "scenario_id": portfolio.scenario_id,
            "revealed_notes": scenario.get("notes") if portfolio.is_finished else None,
            "data_quality_notes": scenario.get("data_quality_notes"),
        }

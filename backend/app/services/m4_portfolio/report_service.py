"""
M4.10: Teacher / Self-Review Printable Export Service.
Generates a clean, standalone, printable HTML summary of portfolio practice session,
complete with decisions journal, snapshots, debrief summary, and regulatory disclaimers.
Owner-only, strictly educational, zero advice.
"""
from datetime import datetime, timezone
from decimal import Decimal
import html
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.instruments import Instrument
from app.models.portfolio import Holding, LedgerEntry, Order, OrderDecisionSnapshot, Portfolio, SessionDebrief
from app.schemas.portfolio_extras import TeacherExportResponse
from app.services.m4_portfolio.quote_service import DatedQuoteService
from app.services.m4_portfolio.simulation_clock import get_view_date


class TeacherExportService:
    """Generates standalone printable HTML report for teachers and self-review."""

    @classmethod
    def generate_report(
        cls,
        session: Session,
        portfolio_id: str,
    ) -> TeacherExportResponse:
        portfolio = session.scalar(
            select(Portfolio).where(Portfolio.portfolio_id == portfolio_id)
        )
        if not portfolio:
            raise ValueError(f"Portfolio '{portfolio_id}' not found")

        as_of_date = get_view_date(portfolio, session)
        now_dt = datetime.now(timezone.utc)

        # Reconstruct financial state
        ledger_entries = session.scalars(
            select(LedgerEntry)
            .join(Order, LedgerEntry.order_id == Order.order_id)
            .where(
                LedgerEntry.portfolio_id == portfolio_id,
                func.date(Order.quote_date) <= as_of_date,
            )
        ).all()

        current_cash = Decimal(str(portfolio.starting_cash))
        total_fees = Decimal("0.00")
        for le in ledger_entries:
            current_cash += Decimal(str(le.cash_delta))
            if le.fee:
                total_fees += Decimal(str(le.fee))

        # Orders & Snapshots
        orders = session.scalars(
            select(Order)
            .options(joinedload(Order.ledger_entry))
            .where(
                Order.portfolio_id == portfolio_id,
                Order.status == "FILLED",
                func.date(Order.quote_date) <= as_of_date,
            )
            .order_by(Order.quote_date.asc())
        ).unique().all()

        snapshots = session.scalars(
            select(OrderDecisionSnapshot)
            .where(OrderDecisionSnapshot.portfolio_id == portfolio_id)
        ).all()
        snapshot_by_order_id = {s.order_id: s for s in snapshots}

        # Net Holdings
        net_quantities: dict[str, int] = {}
        for o in orders:
            qty = o.quantity if o.side == "BUY" else -o.quantity
            net_quantities[o.symbol] = net_quantities.get(o.symbol, 0) + qty

        active_holdings = {sym: q for sym, q in net_quantities.items() if q > 0}

        holding_rows = []
        holdings_total_val = Decimal("0.00")
        for sym, qty in active_holdings.items():
            quote = DatedQuoteService.get_dated_quote(session, sym, as_of_date)
            price = quote.price if quote and quote.price else Decimal("0.00")
            val = price * Decimal(qty)
            holdings_total_val += val
            inst = session.scalar(select(Instrument).where(Instrument.symbol == sym))
            sector = inst.sector if (inst and inst.sector) else "Unclassified"
            holding_rows.append({
                "symbol": sym,
                "name": inst.name if inst else sym,
                "sector": sector,
                "qty": qty,
                "price": price,
                "val": val,
            })

        total_equity = current_cash + holdings_total_val
        starting_cash_dec = Decimal(str(portfolio.starting_cash))
        abs_return = total_equity - starting_cash_dec
        pct_return = (abs_return / starting_cash_dec * Decimal("100")) if starting_cash_dec > 0 else Decimal("0.00")

        # Debrief record (if exists)
        latest_debrief = session.scalar(
            select(SessionDebrief)
            .where(SessionDebrief.portfolio_id == portfolio_id)
            .order_by(SessionDebrief.created_at.desc())
            .limit(1)
        )

        mode_str = portfolio.mode.value if hasattr(portfolio.mode, "value") else str(portfolio.mode)

        # Build clean HTML
        html_code = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Virtual Portfolio Session Summary - {portfolio.portfolio_id[:8]}</title>
  <style>
    @page {{
      size: A4;
      margin: 1.5cm;
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      color: #1e293b;
      background: #ffffff;
      line-height: 1.5;
      font-size: 13px;
      margin: 0;
      padding: 24px;
    }}
    .header {{
      border-bottom: 2px solid #0f172a;
      padding-bottom: 12px;
      margin-bottom: 20px;
      display: flex;
      justify-content: space-between;
      align-items: flex-end;
    }}
    .title {{
      font-size: 20px;
      font-weight: 700;
      color: #0f172a;
      margin: 0 0 4px 0;
    }}
    .subtitle {{
      font-size: 12px;
      color: #64748b;
      margin: 0;
    }}
    .meta-box {{
      text-align: right;
      font-size: 11px;
      color: #475569;
    }}
    .badge {{
      display: inline-block;
      padding: 2px 8px;
      background: #e2e8f0;
      border-radius: 4px;
      font-weight: 600;
      font-size: 11px;
      margin-bottom: 4px;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
      margin-bottom: 24px;
    }}
    .kpi-card {{
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      padding: 10px;
    }}
    .kpi-label {{
      font-size: 11px;
      color: #64748b;
      text-transform: uppercase;
      font-weight: 600;
      margin-bottom: 4px;
    }}
    .kpi-val {{
      font-size: 16px;
      font-weight: 700;
      color: #0f172a;
    }}
    .kpi-sub {{
      font-size: 11px;
      margin-top: 2px;
    }}
    .text-green {{ color: #16a34a; }}
    .text-red {{ color: #dc2626; }}
    .section-title {{
      font-size: 14px;
      font-weight: 700;
      color: #0f172a;
      border-bottom: 1px solid #cbd5e1;
      padding-bottom: 4px;
      margin: 20px 0 12px 0;
      page-break-after: avoid;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      margin-bottom: 16px;
      font-size: 12px;
      page-break-inside: avoid;
    }}
    th {{
      background: #f1f5f9;
      color: #334155;
      text-align: left;
      padding: 6px 8px;
      font-weight: 600;
      border-bottom: 1px solid #cbd5e1;
    }}
    td {{
      padding: 6px 8px;
      border-bottom: 1px solid #f1f5f9;
    }}
    tr:nth-child(even) td {{
      background: #fafafa;
    }}
    .chip {{
      display: inline-block;
      background: #e0e7ff;
      color: #3730a3;
      font-size: 10px;
      padding: 2px 6px;
      border-radius: 9999px;
      margin-right: 4px;
      margin-bottom: 2px;
    }}
    .disclaimer-box {{
      background: #fefce8;
      border: 1px solid #fef08a;
      border-radius: 6px;
      padding: 10px 12px;
      font-size: 11px;
      color: #854d0e;
      margin-top: 24px;
      page-break-inside: avoid;
    }}
    .no-print-bar {{
      background: #0f172a;
      color: #ffffff;
      padding: 8px 16px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin: -24px -24px 24px -24px;
    }}
    .btn-print {{
      background: #3b82f6;
      color: white;
      border: none;
      padding: 6px 14px;
      border-radius: 4px;
      cursor: pointer;
      font-weight: 600;
    }}
    @media print {{
      .no-print-bar {{ display: none; }}
      body {{ padding: 0; }}
    }}
  </style>
</head>
<body>
  <div class="no-print-bar">
    <div><strong>Virtual Portfolio Session Export</strong> — Ready for printing or PDF export</div>
    <button class="btn-print" onclick="window.print()">Print / Save PDF</button>
  </div>

  <div class="header">
    <div>
      <div class="badge">{html.escape(mode_str)}</div>
      <h1 class="title">Virtual Portfolio Practice Summary</h1>
      <p class="subtitle">Session ID: {portfolio.portfolio_id} | Created: {portfolio.created_at.strftime('%Y-%m-%d')}</p>
    </div>
    <div class="meta-box">
      <div><strong>Evaluation As-Of Date:</strong> {as_of_date.isoformat()}</div>
      <div><strong>Report Generated:</strong> {now_dt.strftime('%Y-%m-%d %H:%M UTC')}</div>
    </div>
  </div>

  <!-- KPI Summary -->
  <div class="kpi-grid">
    <div class="kpi-card">
      <div class="kpi-label">Starting Capital</div>
      <div class="kpi-val">₹{starting_cash_dec:,.2f}</div>
      <div class="kpi-sub">Initial virtual allocation</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Total Equity</div>
      <div class="kpi-val">₹{total_equity:,.2f}</div>
      <div class="kpi-sub">Cash: ₹{current_cash:,.2f}</div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Net Return</div>
      <div class="kpi-val {'text-green' if abs_return >= 0 else 'text-red'}">
        {'+' if abs_return >= 0 else ''}{pct_return:.2f}%
      </div>
      <div class="kpi-sub {'text-green' if abs_return >= 0 else 'text-red'}">
        {'+' if abs_return >= 0 else ''}₹{abs_return:,.2f}
      </div>
    </div>
    <div class="kpi-card">
      <div class="kpi-label">Trading Fees</div>
      <div class="kpi-val">₹{total_fees:,.2f}</div>
      <div class="kpi-sub">{len(orders)} filled order(s)</div>
    </div>
  </div>

  <!-- Holdings Table -->
  <div class="section-title">Current Asset Holdings & Sector Allocation</div>
  <table>
    <thead>
      <tr>
        <th>Symbol</th>
        <th>Company Name</th>
        <th>Sector</th>
        <th style="text-align: right;">Quantity</th>
        <th style="text-align: right;">Valuation Price</th>
        <th style="text-align: right;">Market Value</th>
        <th style="text-align: right;">Allocation %</th>
      </tr>
    </thead>
    <tbody>
"""
        if not holding_rows:
            html_code += """      <tr><td colspan="7" style="text-align: center; color: #64748b; padding: 12px;">No active stock positions (100% Cash).</td></tr>\n"""
        else:
            for row in holding_rows:
                weight = (row["val"] / total_equity * Decimal("100")) if total_equity > 0 else Decimal("0")
                html_code += f"""      <tr>
        <td><strong>{html.escape(row['symbol'])}</strong></td>
        <td>{html.escape(row['name'])}</td>
        <td>{html.escape(row['sector'])}</td>
        <td style="text-align: right;">{row['qty']}</td>
        <td style="text-align: right;">₹{row['price']:,.2f}</td>
        <td style="text-align: right;">₹{row['val']:,.2f}</td>
        <td style="text-align: right;">{weight:.1f}%</td>
      </tr>\n"""

        # Append cash row
        cash_wt = (current_cash / total_equity * Decimal("100")) if total_equity > 0 else Decimal("100")
        html_code += f"""      <tr style="font-weight: 600; background: #f8fafc;">
        <td>CASH</td>
        <td>Liquid Reserve Buffer</td>
        <td>Cash & Equivalents</td>
        <td style="text-align: right;">-</td>
        <td style="text-align: right;">₹1.00</td>
        <td style="text-align: right;">₹{current_cash:,.2f}</td>
        <td style="text-align: right;">{cash_wt:.1f}%</td>
      </tr>
    </tbody>
  </table>

  <!-- Order & Decision Journal Table -->
  <div class="section-title">Decision Journal & Order Snapshots</div>
  <table>
    <thead>
      <tr>
        <th>Date</th>
        <th>Symbol</th>
        <th>Action</th>
        <th style="text-align: right;">Qty</th>
        <th style="text-align: right;">Price</th>
        <th>Stated Rationale</th>
        <th>Holding Horizon</th>
      </tr>
    </thead>
    <tbody>
"""
        if not orders:
            html_code += """      <tr><td colspan="7" style="text-align: center; color: #64748b; padding: 12px;">No orders placed yet in this session.</td></tr>\n"""
        else:
            for o in orders:
                snap = snapshot_by_order_id.get(o.order_id)
                reasons_html = ""
                horizon = "-"
                if snap:
                    horizon = snap.planned_holding_period or "-"
                    if snap.reasons:
                        chips = snap.reasons if isinstance(snap.reasons, list) else [str(snap.reasons)]
                        reasons_html = "".join([f'<span class="chip">{html.escape(c)}</span>' for c in chips])
                    else:
                        reasons_html = '<span style="color: #94a3b8;">None recorded</span>'
                else:
                    reasons_html = '<span style="color: #94a3b8;">Standard execution</span>'

                exec_price = o.ledger_entry.price if (o.ledger_entry and o.ledger_entry.price is not None) else Decimal("0.00")
                html_code += f"""      <tr>
        <td>{o.quote_date.strftime('%Y-%m-%d') if hasattr(o.quote_date, 'strftime') else str(o.quote_date)[:10]}</td>
        <td><strong>{html.escape(o.symbol)}</strong></td>
        <td><span style="font-weight: 600; color: {'#16a34a' if o.side == 'BUY' else '#dc2626'}">{o.side}</span></td>
        <td style="text-align: right;">{o.quantity}</td>
        <td style="text-align: right;">₹{exec_price:,.2f}</td>
        <td>{reasons_html}</td>
        <td>{html.escape(horizon)}</td>
      </tr>\n"""

        html_code += f"""    </tbody>
  </table>

  <!-- Debrief Summary -->
  <div class="section-title">Session Debrief & Factual Learnings</div>
  <div style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 6px; padding: 12px; margin-bottom: 16px;">
    <p style="margin: 0 0 8px 0;"><strong>Portfolio Overview:</strong> {html.escape(latest_debrief.summary_text if latest_debrief else 'Session active. Review completed orders and market moves above.')}</p>
    <p style="margin: 0; font-size: 11px; color: #64748b;">All calculations are deterministic and point-in-time up to {as_of_date.isoformat()}.</p>
  </div>

  <!-- Mandatory Disclaimers -->
  <div class="disclaimer-box">
    <strong>Mandatory Regulatory & Educational Disclaimer:</strong><br>
    This report is generated strictly for educational, research, and self-review purposes. 
    RegIntel Finance is an educational practice simulator and is NOT a registered investment adviser or research analyst under the SEBI (Research Analysts) Regulations, 2014. 
    No real money, actual securities, or real market transactions are involved. 
    Simulated results and historical hindsight performance do not guarantee or predict future financial outcomes.
  </div>
</body>
</html>"""

        return TeacherExportResponse(
            portfolio_id=portfolio.portfolio_id,
            portfolio_name=f"Portfolio {portfolio.portfolio_id[:8]}",
            generated_at=now_dt,
            as_of_date=as_of_date,
            mode=mode_str,
            html_content=html_code,
        )

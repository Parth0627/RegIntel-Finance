import React from 'react';
import { History, ShieldCheck, AlertCircle } from 'lucide-react';
import { OrderItem } from '../../api/portfolioApi';

interface OrdersTableProps {
  orders: OrderItem[];
}

export const OrdersTable: React.FC<OrdersTableProps> = ({ orders }) => {
  if (orders.length === 0) {
    return (
      <div className="p-8 rounded-lg bg-surface border border-border text-center space-y-2">
        <div className="w-9 h-9 rounded-full bg-surface-raised border border-border flex items-center justify-center mx-auto text-text-subtle">
          <History className="w-4 h-4" />
        </div>
        <h4 className="text-sm font-semibold text-text">No Simulated Orders Yet</h4>
        <p className="text-xs text-text-muted">
          Every BUY and SELL order submitted through the order ticket is immutably logged here.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-surface border border-border rounded-lg overflow-hidden shadow-sm">
      <div className="px-5 py-3 border-b border-border bg-surface-raised flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <h3 className="text-sm font-semibold text-text">Order Execution Audit Log</h3>
          <span className="text-[13px] font-mono px-2 py-0.5 rounded bg-surface border border-border text-text-muted">
            {orders.length} {orders.length === 1 ? 'order' : 'orders'}
          </span>
        </div>
        <div className="text-[13px] text-text-subtle">
          Append-Only Transaction Records (M4.1 Invariants)
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse text-xs">
          <thead>
            <tr className="border-b border-border bg-surface text-text-muted text-[13px]">
              <th scope="col" className="px-5 py-2.5 font-medium">Order / Time</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Security</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Action</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">Shares</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">Price</th>
              <th scope="col" className="px-4 py-2.5 font-medium text-right">Fee</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Quote Date</th>
              <th scope="col" className="px-5 py-2.5 font-medium">Status & Result</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border font-mono">
            {orders.map((o) => {
              const isFilled = o.status === 'FILLED';
              const isBuy = o.side === 'BUY';

              return (
                <tr key={o.order_id} className="hover:bg-surface-raised transition-colors">
                  <td className="px-5 py-3 font-sans">
                    <span className="font-mono text-[13px] text-text font-medium block">
                      {o.order_id.slice(0, 8)}...
                    </span>
                    <span className="text-[13px] text-text-subtle block">
                      {new Date(o.created_at).toLocaleTimeString('en-IN', {
                        hour: '2-digit',
                        minute: '2-digit',
                        second: '2-digit',
                      })}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-sans font-semibold text-text">{o.symbol}</td>
                  <td className="px-4 py-3 font-sans">
                    <span
                      className={`px-2 py-0.5 rounded text-[13px] font-semibold tracking-wide ${
                        isBuy
                          ? 'bg-primary-soft text-primary'
                          : 'bg-surface-raised border border-border text-text'
                      }`}
                    >
                      {o.side}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right text-text">{o.quantity}</td>
                  <td className="px-4 py-3 text-right text-text">
                    {o.execution_price !== null ? `₹${Number(o.execution_price).toFixed(2)}` : '—'}
                  </td>
                  <td className="px-4 py-3 text-right text-text-muted">
                    ₹{Number(o.fee).toFixed(2)}
                  </td>
                  <td className="px-4 py-3 text-text-muted">{o.quote_date}</td>
                  <td className="px-5 py-3 font-sans">
                    {isFilled ? (
                      <span className="inline-flex items-center space-x-1 text-success font-medium text-[13px]">
                        <ShieldCheck className="w-3.5 h-3.5" />
                        <span>FILLED</span>
                      </span>
                    ) : (
                      <div className="space-y-0.5">
                        <span className="inline-flex items-center space-x-1 text-danger font-medium text-[13px]">
                          <AlertCircle className="w-3.5 h-3.5" />
                          <span>REJECTED</span>
                        </span>
                        {o.reject_reason && (
                          <p className="text-[13px] text-danger/90 font-mono truncate max-w-xs" title={o.reject_reason}>
                            {o.reject_reason}
                          </p>
                        )}
                      </div>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
};

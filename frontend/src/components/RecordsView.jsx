import { useState } from "react";
import { api } from "../lib/api";
import { usePolling } from "../hooks/usePolling";

function OrderList({ orders }) {
  if (!orders || orders.length === 0) {
    return <div className="py-1.5 text-xs text-muted">No orders yet</div>;
  }
  return (
    <div className="max-h-[180px] overflow-y-auto text-xs">
      {orders.map((o) => (
        <div key={o.id} className="border-b border-border py-1.5">
          {o.customer} — {o.item} (${o.amount}) <span className="text-muted">via {o.written_by}</span>
        </div>
      ))}
    </div>
  );
}

export function RecordsView({ status }) {
  const [visible, setVisible] = useState(false);
  const data = usePolling(api.dataView, 3000, visible);

  return (
    <div>
      <div className="mb-3 flex items-center justify-between">
        <div className="text-xs text-muted">
          Primary DB: {status?.primary_order_count ?? "--"} orders &middot; Backup DB: {status?.backup_order_count ?? "--"} orders
        </div>
        <button
          onClick={() => setVisible((v) => !v)}
          className="rounded-md border border-border bg-surface-2 px-3.5 py-1.5 text-xs font-semibold hover:border-ok/50"
        >
          {visible ? "Hide Records" : "Show Records"}
        </button>
      </div>

      {visible && (
        <div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <div className="mb-2 text-xs text-muted">Primary DB</div>
              <OrderList orders={data?.primary_orders} />
            </div>
            <div>
              <div className="mb-2 text-xs text-muted">Backup DB</div>
              <OrderList orders={data?.backup_orders} />
            </div>
          </div>
          <div className="mt-2.5 text-[11px] text-muted">
            Last sync: {status?.last_sync_time ? new Date(status.last_sync_time * 1000).toLocaleTimeString() : "--"}
            {" "}&middot; rows synced last cycle: {status?.last_sync_count ?? "--"}
          </div>
        </div>
      )}
    </div>
  );
}

import type { OrderResponse } from "../api/client";
import { Icon } from "./Icon";

type OrderTrackerProps = { order: OrderResponse | null; loading: boolean; error: string; onCancel: () => void };

export function OrderTracker({ order, loading, error, onCancel }: OrderTrackerProps) {
  if (!order && !error) return null;
  const canCancel = order && ["PLACED", "ACCEPTED", "PREPARING"].includes(order.status);
  const statuses: OrderResponse["status"][] = ["ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"];
  const activeIndex = order ? statuses.indexOf(order.status) : -1;
  return (
    <section className="card order-tracker" aria-label="Order status">
      <div className="panel-heading"><div className="panel-heading-icon"><Icon name="clock" size={18} /></div><div><p className="eyebrow">Order tracking</p><h2>{order?.status === "CANCELLED" ? "Order cancelled" : "On its way to you"}</h2></div></div>
      {order && <>
        <p className="muted">Order {order.order_id.slice(0, 8)} · ₹{order.total} · ETA {order.eta_minutes} min</p>
        <div className="status-timeline">{statuses.map((status, index) => <div className={`status-step ${index <= activeIndex ? "complete" : ""} ${index === activeIndex ? "current" : ""}`} key={status}><span className="status-dot">{index < activeIndex ? <Icon name="check" size={13} /> : index === activeIndex ? <i /> : null}</span><span>{status.replaceAll("_", " ")}</span></div>)}</div>
        <details className="order-items"><summary>{order.items.length} {order.items.length === 1 ? "item" : "items"} in this order</summary><ul className="compact-list">{order.items.map((item) => <li key={item.dish_id}><span>{item.name} × {item.quantity}</span><strong>₹{item.price * item.quantity}</strong></li>)}</ul></details>
        {canCancel && <button className="secondary full-button" onClick={onCancel} disabled={loading}>{loading ? "Cancelling…" : "Cancel order"}</button>}
      </>}
      {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
    </section>
  );
}

import type { OrderResponse } from "../api/client";

type OrderTrackerProps = {
  order: OrderResponse | null;
  loading: boolean;
  error: string;
  onCancel: () => void;
};

export function OrderTracker({ order, loading, error, onCancel }: OrderTrackerProps) {
  if (!order && !error) return null;
  const canCancel = order && ["PLACED", "ACCEPTED", "PREPARING"].includes(order.status);
  return (
    <section className="card order-tracker" aria-label="Order status">
      <p className="eyebrow">Order status</p>
      {order && (
        <>
          <h2>{order.status.replaceAll("_", " ")}</h2>
          <p className="muted">Order {order.order_id} · ₹{order.total} · ETA {order.eta_minutes} min</p>
          <ul className="cart-list">
            {order.items.map((item) => <li className="cart-item" key={item.dish_id}>{item.name} · {item.quantity}</li>)}
          </ul>
          {canCancel && <button className="secondary" onClick={onCancel} disabled={loading}>Cancel order</button>}
        </>
      )}
      {error && <p className="error">{error}</p>}
    </section>
  );
}

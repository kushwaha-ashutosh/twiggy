import type { CartResponse } from "../api/client";

type CartPanelProps = {
  cart: CartResponse | null;
  loading: boolean;
  error: string;
  onSetQuantity: (dishId: string, quantity: number) => void;
  onRemove: (dishId: string) => void;
  onClear: () => void;
  onPreview: () => void;
};

export function CartPanel({
  cart,
  loading,
  error,
  onSetQuantity,
  onRemove,
  onClear,
  onPreview,
}: CartPanelProps) {
  return (
    <aside className="card cart-panel" aria-label="Shopping cart">
      <div className="topbar">
        <div>
          <p className="eyebrow">Your cart</p>
          <h2>{cart?.restaurant_id ?? "Empty cart"}</h2>
        </div>
        <button className="secondary" onClick={onClear} disabled={loading || !cart?.items.length}>
          Clear
        </button>
      </div>
      {cart?.items.length ? (
        <ul className="cart-list">
          {cart.items.map((item) => (
            <li className="cart-item" key={item.dish_id}>
              <div>
                <strong>{item.name}</strong>
                <p className="muted">₹{item.price} each · ₹{item.line_total}</p>
              </div>
              <div className="cart-controls">
                <button className="secondary" onClick={() => onSetQuantity(item.dish_id, Math.max(1, item.quantity - 1))} disabled={loading}>−</button>
                <span>{item.quantity}</span>
                <button className="secondary" onClick={() => onSetQuantity(item.dish_id, item.quantity + 1)} disabled={loading || item.quantity >= 99}>+</button>
                <button className="secondary" onClick={() => onRemove(item.dish_id)} disabled={loading}>Remove</button>
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">Add an eligible dish to start a cart.</p>
      )}
      {cart && <p className="cart-total"><strong>Total ₹{cart.total}</strong> · ETA {cart.eta_minutes ?? "—"} min · budget ₹{cart.effective_budget}</p>}
      <button onClick={onPreview} disabled={loading || !cart?.items.length}>Preview order</button>
      {cart?.violations.length ? <p className="error">Cart constraints: {cart.violations.join(", ")}</p> : null}
      {error && <p className="error">{error}</p>}
    </aside>
  );
}

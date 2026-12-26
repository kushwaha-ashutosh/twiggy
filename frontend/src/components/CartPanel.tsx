import type { CartResponse } from "../api/client";
import { Icon } from "./Icon";

type CartPanelProps = { cart: CartResponse | null; loading: boolean; error: string; onSetQuantity: (dishId: string, quantity: number) => void; onRemove: (dishId: string) => void; onClear: () => void; onPreview: () => void };

export function CartPanel({ cart, loading, error, onSetQuantity, onRemove, onClear, onPreview }: CartPanelProps) {
  const hasBinding = Boolean(cart?.restaurant_id);
  return (
    <aside className="card cart-panel" aria-label="Shopping cart">
      <div className="panel-heading"><div className="panel-heading-icon"><Icon name="cart" size={18} /></div><div><p className="eyebrow">Your order</p><h2>{cart?.items.length ? `${cart.items.length} ${cart.items.length === 1 ? "item" : "items"}` : hasBinding ? "Cart needs clearing" : "Your cart is waiting"}</h2></div>{(cart?.items.length || hasBinding) ? <button className="text-button" onClick={onClear} disabled={loading}>Clear all</button> : null}</div>
      {cart?.items.length ? <ul className="cart-list">{cart.items.map((item) => <li className="cart-item" key={item.dish_id}><div><strong className="cart-item-name">{item.name}</strong><p className="muted">₹{item.price} each</p></div><div className="cart-controls"><div className="quantity-control"><button className="icon-button" aria-label={`Decrease ${item.name}`} onClick={() => onSetQuantity(item.dish_id, Math.max(1, item.quantity - 1))} disabled={loading || item.quantity <= 1}><Icon name="minus" size={14} /></button><span aria-label={`${item.quantity} quantity`}>{item.quantity}</span><button className="icon-button" aria-label={`Increase ${item.name}`} onClick={() => onSetQuantity(item.dish_id, item.quantity + 1)} disabled={loading || item.quantity >= 99}><Icon name="plus" size={14} /></button></div><strong>₹{item.line_total}</strong><button className="remove-button" aria-label={`Remove ${item.name}`} onClick={() => onRemove(item.dish_id)} disabled={loading}><Icon name="x" size={14} /></button></div></li>)}</ul> : <div className="empty-cart"><span className="empty-cart-icon">⌁</span><p>{hasBinding ? "Clear this cart before starting another restaurant." : "Add an eligible dish to start a cart."}</p><small>{hasBinding ? "Your cart binding is preserved until you clear it." : "Your total and delivery estimate will appear here."}</small></div>}
      {cart && <div className="cart-summary"><div><span className="muted">Total</span><strong>₹{cart.total}</strong></div><div><span className="muted"><Icon name="clock" size={14} /> Delivery ETA</span><strong>{cart.eta_minutes ?? "—"} min</strong></div><div><span className="muted">Cart budget</span><strong>₹{cart.effective_budget}</strong></div></div>}
      <button className="button-with-icon full-button" onClick={onPreview} disabled={loading || !cart?.items.length}>Review order <Icon name="arrow" size={17} /></button>
      {cart?.violations.length ? <p className="error">Cart constraints: {cart.violations.join(", ")}</p> : null}
      {loading && <p className="loading-line">Updating your cart…</p>}
      {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
    </aside>
  );
}

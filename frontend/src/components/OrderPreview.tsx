import type { PreviewResponse } from "../api/client";
import { Icon } from "./Icon";

type OrderPreviewProps = { preview: PreviewResponse | null; loading: boolean; error: string; highValueApprovalRequired: boolean; onPlace: (highValueApproved?: boolean) => void };

export function OrderPreview({ preview, loading, error, highValueApprovalRequired, onPlace }: OrderPreviewProps) {
  if (!preview && !error) return null;
  return (
    <section className="card order-preview" aria-label="Order preview" aria-live="polite">
      <div className="panel-heading"><div className="panel-heading-icon"><Icon name="check" size={18} /></div><div><p className="eyebrow">Checkout preview</p><h2>Ready when you are</h2></div>{preview && <span className="expiry-pill">Expires {new Date(preview.expires_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span>}</div>
      {preview && <p className="review-note"><Icon name="shield" size={15} /> Nothing is placed until you confirm below.</p>}
      {preview && <>
        <ul className="cart-list preview-items">{preview.items.map((item) => <li className="cart-item" key={item.dish_id}><span><strong>{item.name}</strong><small>{item.quantity} × ₹{item.price}</small></span><strong>₹{item.quantity * item.price}</strong></li>)}</ul>
        <div className="review-facts"><span><Icon name="clock" size={15} /> {preview.eta_minutes} min delivery</span><span><Icon name="pin" size={15} /> {preview.city}</span></div>
        <div className="checkout-total"><span>Total</span><strong>₹{preview.total}</strong></div>
        <p className="muted address-line">Delivering to <strong>{preview.address}</strong> · budget ₹{preview.budget}</p>
        {!highValueApprovalRequired ? <button className="button-with-icon full-button" onClick={() => onPlace(false)} disabled={loading}>{loading ? "Placing safely…" : "Confirm and place order"} {!loading && <Icon name="check" size={17} />}</button> : <div className="approval-step"><p className="error form-feedback"><Icon name="shield" size={16} /> This order is above ₹2,000 and needs a separate confirmation.</p><button className="button-with-icon full-button" onClick={() => onPlace(true)} disabled={loading}>Approve high-value order <Icon name="check" size={17} /></button></div>}
      </>}
      {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
    </section>
  );
}

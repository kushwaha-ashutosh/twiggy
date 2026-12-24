import type { PreviewResponse } from "../api/client";

type OrderPreviewProps = {
  preview: PreviewResponse | null;
  loading: boolean;
  error: string;
  highValueApprovalRequired: boolean;
  onPlace: (highValueApproved?: boolean) => void;
};

export function OrderPreview({
  preview,
  loading,
  error,
  highValueApprovalRequired,
  onPlace,
}: OrderPreviewProps) {
  if (!preview && !error) return null;
  return (
    <section className="card order-preview" aria-label="Order preview">
      <div className="topbar">
        <div><p className="eyebrow">Checkout preview</p><h2>Review your order</h2></div>
        {preview && <span className="muted">expires {new Date(preview.expires_at).toLocaleTimeString()}</span>}
      </div>
      {preview && (
        <>
          <ul className="cart-list">
            {preview.items.map((item) => (
              <li className="cart-item" key={item.dish_id}>
                <span><strong>{item.name}</strong> · {item.quantity} × ₹{item.price}</span>
                <strong>₹{item.quantity * item.price}</strong>
              </li>
            ))}
          </ul>
          <p className="cart-total"><strong>Total ₹{preview.total}</strong> · ETA {preview.eta_minutes} min</p>
          <p className="muted">{preview.address} · {preview.city} · budget ₹{preview.budget}</p>
          {!highValueApprovalRequired ? (
            <button onClick={() => onPlace(false)} disabled={loading}>Confirm and place order</button>
          ) : (
            <div className="approval-step">
              <p className="error">This order is above ₹2,000 and needs a separate confirmation.</p>
              <button onClick={() => onPlace(true)} disabled={loading}>Approve high-value order and place</button>
            </div>
          )}
        </>
      )}
      {error && <p className="error">{error}</p>}
    </section>
  );
}

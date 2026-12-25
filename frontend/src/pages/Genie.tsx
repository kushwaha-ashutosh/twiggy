import { ChatPanel } from "../components/ChatPanel";
import { CartPanel } from "../components/CartPanel";
import { OrderPreview } from "../components/OrderPreview";
import { OrderTracker } from "../components/OrderTracker";
import { useEffect } from "react";
import { useAuth } from "../auth/AuthProvider";
import { useCart } from "../hooks/useCart";
import { useChat } from "../hooks/useChat";
import { useOrderTracker } from "../hooks/useOrderTracker";

function navigate(path: string) {
  window.history.pushState({}, "", path);
  window.dispatchEvent(new PopStateEvent("popstate"));
}

export function Genie() {
  const { auth } = useAuth();
  const cart = useCart(auth?.token);
  const chat = useChat(auth?.token, () => void cart.refresh());
  const orderTracker = useOrderTracker(auth?.token);
  useEffect(() => {
    if (chat.preview) orderTracker.adoptPreview(chat.preview);
  }, [chat.preview, orderTracker.adoptPreview]);
  useEffect(() => {
    if (chat.order) orderTracker.adoptOrder(chat.order);
  }, [chat.order, orderTracker.adoptOrder]);
  if (!auth) return null;
  return (
    <main className="shell discovery-shell">
      <header className="topbar">
        <div><p className="eyebrow">Twiggy Genie</p><h1>Talk to Genie</h1></div>
        <div className="topbar-actions"><button className="secondary" onClick={() => navigate("/")}>Discover</button><button className="secondary" onClick={() => navigate("/profile")}>Profile</button></div>
      </header>
      <ChatPanel messages={chat.messages} traces={chat.traces} loading={chat.loading} error={chat.error} onSend={(content) => { void chat.send(content); }} />
      <CartPanel cart={cart.cart} loading={cart.loading} error={cart.error} onSetQuantity={(dishId, quantity) => { void cart.mutate({ operation: "set", dish_id: dishId, quantity }); }} onRemove={(dishId) => { void cart.mutate({ operation: "remove", dish_id: dishId }); }} onClear={() => { void cart.clear(); }} onPreview={() => { void orderTracker.previewCart(); }} />
      <OrderPreview preview={orderTracker.preview} loading={orderTracker.loading} error={orderTracker.error} highValueApprovalRequired={orderTracker.highValueApprovalRequired} onPlace={(highValueApproved) => { void orderTracker.placeOrder(highValueApproved); }} />
      <OrderTracker order={orderTracker.order} loading={orderTracker.loading} error={orderTracker.error} onCancel={() => { void orderTracker.cancel(); }} />
    </main>
  );
}

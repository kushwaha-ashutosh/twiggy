import { useCallback, useEffect } from "react";
import { useAuth } from "../auth/AuthProvider";
import { AppShell } from "../components/AppShell";
import { CartPanel } from "../components/CartPanel";
import { ChatPanel } from "../components/ChatPanel";
import { OrderPreview } from "../components/OrderPreview";
import { OrderTracker } from "../components/OrderTracker";
import { useCart } from "../hooks/useCart";
import { useChat } from "../hooks/useChat";
import { useOrderTracker } from "../hooks/useOrderTracker";

export function Genie() {
  const { auth } = useAuth();
  const cart = useCart(auth?.token);
  const chat = useChat(auth?.token, () => void cart.refresh());
  const refreshAfterOrder = useCallback(() => cart.refresh(), [cart.refresh]);
  const orderTracker = useOrderTracker(auth?.token, refreshAfterOrder);
  useEffect(() => { if (chat.preview) orderTracker.adoptPreview(chat.preview); }, [chat.preview, orderTracker.adoptPreview]);
  useEffect(() => { if (chat.order) orderTracker.adoptOrder(chat.order); }, [chat.order, orderTracker.adoptOrder]);
  if (!auth) return null;
  return <AppShell activePath="/genie">
    <div className="genie-page"><div className="page-heading genie-heading"><div><p className="eyebrow">Genie</p><h1>Your food, figured out.</h1><p className="page-subtitle">Tell me what sounds good. I’ll keep your preferences and budget in mind.</p></div><div className="genie-context-chip"><span className="genie-mini-orb">✦</span> Personalised for you</div></div>
    <div className="genie-layout"><div className="genie-main"><ChatPanel messages={chat.messages} traces={chat.traces} providerTraces={chat.providerTraces} loading={chat.loading} error={chat.error} onSend={(content) => { void chat.send(content); }} /></div><aside className="context-column"><CartPanel cart={cart.cart} loading={cart.loading} error={cart.error} onSetQuantity={(dishId, quantity) => { void cart.mutate({ operation: "set", dish_id: dishId, quantity }); }} onRemove={(dishId) => { void cart.mutate({ operation: "remove", dish_id: dishId }); }} onClear={() => { void cart.clear(); }} onPreview={() => { void orderTracker.previewCart(); }} /><OrderPreview preview={orderTracker.preview} loading={orderTracker.loading} error={orderTracker.error} highValueApprovalRequired={orderTracker.highValueApprovalRequired} onPlace={(highValueApproved) => { void orderTracker.placeOrder(highValueApproved); }} /><OrderTracker order={orderTracker.order} loading={orderTracker.loading} error={orderTracker.error} onCancel={() => { void orderTracker.cancel(); }} /></aside></div></div>
  </AppShell>;
}

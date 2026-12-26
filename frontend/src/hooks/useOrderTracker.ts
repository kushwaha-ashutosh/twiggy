import { useCallback, useEffect, useState } from "react";
import { api, ApiError, type OrderResponse, type PreviewResponse } from "../api/client";

const TERMINAL_STATUSES = new Set(["DELIVERED", "CANCELLED"]);

export function useOrderTracker(token: string | undefined, onOrderPlaced?: () => void | Promise<void>) {
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [order, setOrder] = useState<OrderResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [highValueApprovalRequired, setHighValueApprovalRequired] = useState(false);

  const previewCart = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      setPreview(await api.previewCart(token));
      setHighValueApprovalRequired(false);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to preview the order.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  const placeOrder = useCallback(async (highValueApproved = false) => {
    if (!token || !preview) return;
    setLoading(true);
    setError("");
    try {
      const placed = await api.placeOrder(token, preview.confirmation_id, highValueApproved);
      setOrder(placed);
      setPreview(null);
      setHighValueApprovalRequired(false);
      await onOrderPlaced?.();
    } catch (reason) {
      if (reason instanceof ApiError && reason.code === "HIGH_VALUE_CONFIRMATION_REQUIRED") {
        setHighValueApprovalRequired(true);
      }
      setError(reason instanceof Error ? reason.message : "Unable to place the order.");
    } finally {
      setLoading(false);
    }
  }, [onOrderPlaced, preview, token]);

  const track = useCallback(async () => {
    if (!token || !order) return;
    try {
      setOrder(await api.getOrder(token, order.order_id));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to track the order.");
    }
  }, [order, token]);

  const cancel = useCallback(async () => {
    if (!token || !order) return;
    setLoading(true);
    setError("");
    try {
      setOrder(await api.cancelOrder(token, order.order_id));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to cancel the order.");
    } finally {
      setLoading(false);
    }
  }, [order, token]);

  const adoptPreview = useCallback((value: PreviewResponse) => {
    setPreview(value);
    setHighValueApprovalRequired(false);
  }, []);

  const adoptOrder = useCallback((value: OrderResponse) => {
    setOrder(value);
    setPreview(null);
  }, []);

  useEffect(() => {
    if (!order || TERMINAL_STATUSES.has(order.status)) return undefined;
    const timer = window.setInterval(() => void track(), 4000);
    return () => window.clearInterval(timer);
  }, [order, track]);

  return {
    preview,
    order,
    loading,
    error,
    highValueApprovalRequired,
    previewCart,
    placeOrder,
    track,
    cancel,
    adoptPreview,
    adoptOrder,
  };
}

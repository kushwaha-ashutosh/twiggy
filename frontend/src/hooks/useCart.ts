import { useCallback, useEffect, useState } from "react";
import { api, type CartMutationRequest, type CartResponse } from "../api/client";

export function useCart(token: string | undefined) {
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      setCart(await api.getCart(token));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to load the cart.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  const mutate = useCallback(async (payload: CartMutationRequest) => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      setCart(await api.mutateCart(token, payload));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to update the cart.");
      try {
        setCart(await api.getCart(token));
      } catch {
        // Keep the last known cart if reconciliation is temporarily unavailable.
      }
    } finally {
      setLoading(false);
    }
  }, [token]);

  const clear = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError("");
    try {
      setCart(await api.clearCart(token));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to clear the cart.");
      try {
        setCart(await api.getCart(token));
      } catch {
        // Keep the last known cart if reconciliation is temporarily unavailable.
      }
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { cart, loading, error, refresh, mutate, clear };
}

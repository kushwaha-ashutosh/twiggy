import { useCallback, useEffect, useState } from "react";
import { api, type ChatEvent, type ChatMessage, type ChatSession, type OrderResponse, type PreviewResponse } from "../api/client";

export type ChatTrace = { toolName: string; arguments?: Record<string, unknown>; result?: unknown; durationMs?: number };

export function useChat(token: string | undefined, onCartChanged?: () => void) {
  const [session, setSession] = useState<ChatSession | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [traces, setTraces] = useState<ChatTrace[]>([]);
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [order, setOrder] = useState<OrderResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!token) return;
    setError("");
    try {
      const existing = await api.listChatSessions(token);
      const created = existing.sessions[0] ?? await api.createChatSession(token);
      const detail = await api.getChatSession(token, created.session_id);
      setSession(detail);
      setMessages(detail.messages);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to start Genie.");
    }
  }, [token]);

  useEffect(() => { void load(); }, [load]);

  const send = useCallback(async (content: string) => {
    if (!token || !session || !content.trim() || loading) return;
    setLoading(true);
    setError("");
    setTraces([]);
    let assistant = "";
    const syntheticUser: ChatMessage = {
      message_id: `local-${Date.now()}`,
      session_id: session.session_id,
      role: "user",
      content: content.trim(),
      tool_calls: [],
      created_at: new Date().toISOString(),
    };
    setMessages((current) => [...current, syntheticUser]);
    try {
      await api.streamChatMessage(token, session.session_id, content.trim(), (event: ChatEvent) => {
        if (event.event === "delta") assistant += String(event.data.content ?? "");
        if (event.event === "tool_call") {
          setTraces((current) => [...current, {
            toolName: String(event.data.tool_name ?? "unknown"),
            arguments: event.data.arguments as Record<string, unknown> | undefined,
          }]);
        }
        if (event.event === "tool_result") {
          setTraces((current) => current.map((trace) => trace.toolName === event.data.tool_name && !trace.result
            ? { ...trace, result: event.data.result, durationMs: Number(event.data.duration_ms ?? 0) }
            : trace));
        }
        if (event.event === "cart") onCartChanged?.();
        if (event.event === "confirmation") setPreview(event.data as unknown as PreviewResponse);
        if (event.event === "order") setOrder(event.data as unknown as OrderResponse);
        if (event.event === "error") {
          setError(String((event.data.error as { message?: string } | undefined)?.message ?? "The conversation failed."));
          onCartChanged?.();
        }
        if (event.event === "done" && event.data.error) onCartChanged?.();
      });
      if (assistant) {
        setMessages((current) => [...current, {
          message_id: `local-assistant-${Date.now()}`,
          session_id: session.session_id,
          role: "assistant",
          content: assistant,
          tool_calls: [],
          created_at: new Date().toISOString(),
        }]);
      }
      const detail = await api.getChatSession(token, session.session_id);
      setSession(detail);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The conversation failed.");
      onCartChanged?.();
    } finally {
      setLoading(false);
    }
  }, [loading, onCartChanged, session, token]);

  return { session, messages, traces, preview, order, loading, error, send, reload: load };
}

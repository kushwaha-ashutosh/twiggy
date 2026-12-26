import { MessageInput } from "./MessageInput";
import { MessageList } from "./MessageList";
import { ToolTrace } from "./ToolTrace";
import type { ChatMessage } from "../api/client";
import type { ChatTrace } from "../hooks/useChat";
import { Icon } from "./Icon";

export type ProviderTrace = {
  provider: string;
  model: string;
  outcome: string;
  errorCode?: string;
  statusCode?: number;
  latencyMs?: number;
  fallbackReason?: string;
};

type ChatPanelProps = {
  messages: ChatMessage[];
  traces: ChatTrace[];
  providerTraces?: ProviderTrace[];
  loading: boolean;
  error: string;
  onSend: (content: string) => void;
};

export function ChatPanel({ messages, traces, providerTraces = [], loading, error, onSend }: ChatPanelProps) {
  const suggestions = ["Find a vegetarian dinner under ₹500", "Show my cart", "What can I order in under 30 minutes?"];
  const latestProvider = providerTraces.at(-1);
  const providerFailed = latestProvider?.outcome === "failed" || latestProvider?.outcome === "cooldown";
  return (
    <section className="card chat-panel" aria-label="Genie chat">
      <div className="chat-header"><div className="chat-title"><span className="genie-avatar"><Icon name="spark" size={18} /></span><div><p className="eyebrow">Your food companion</p><h2>Order with confidence</h2></div></div><span className={`online-state ${providerFailed ? "offline" : ""}`}><i /> {providerFailed ? "Needs attention" : "Online"}</span></div>
      {latestProvider && <div className={`provider-status ${providerFailed ? "provider-status-failed" : ""}`} role="status"><span>{providerFailed ? "Provider issue" : "Provider"}</span><strong>{latestProvider.provider} · {latestProvider.model}</strong>{latestProvider.errorCode && <small>{latestProvider.errorCode}{latestProvider.statusCode ? ` · HTTP ${latestProvider.statusCode}` : ""}</small>}{latestProvider.fallbackReason && <small>Fallback: {latestProvider.fallbackReason}</small>}</div>}
      <MessageList messages={messages} streaming={loading} />
      <ToolTrace traces={traces} />
      {loading && <div className="streaming-state"><span className="typing-dots"><i /><i /><i /></span> Genie is checking the menu…</div>}
      {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
      {!messages.length && <div className="suggestion-row" aria-label="Example prompts">{suggestions.map((suggestion) => <button className="suggestion-chip" key={suggestion} onClick={() => onSend(suggestion)} disabled={loading}>{suggestion}</button>)}</div>}
      <MessageInput disabled={loading} onSend={onSend} />
      <p className="chat-disclaimer"><Icon name="shield" size={13} /> Genie uses your saved dietary preferences and asks before placing an order.</p>
    </section>
  );
}

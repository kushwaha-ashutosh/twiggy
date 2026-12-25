import { MessageInput } from "./MessageInput";
import { MessageList } from "./MessageList";
import { ToolTrace } from "./ToolTrace";
import type { ChatMessage } from "../api/client";
import type { ChatTrace } from "../hooks/useChat";

type ChatPanelProps = {
  messages: ChatMessage[];
  traces: ChatTrace[];
  loading: boolean;
  error: string;
  onSend: (content: string) => void;
};

export function ChatPanel({ messages, traces, loading, error, onSend }: ChatPanelProps) {
  return (
    <section className="card chat-panel" aria-label="Genie chat">
      <div className="topbar"><div><p className="eyebrow">Genie</p><h2>Order with confidence</h2></div></div>
      <MessageList messages={messages} />
      <ToolTrace traces={traces} />
      {error && <p className="error">{error}</p>}
      <MessageInput disabled={loading} onSend={onSend} />
    </section>
  );
}

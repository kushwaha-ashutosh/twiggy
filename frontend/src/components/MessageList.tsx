import { useEffect, useRef } from "react";
import type { ChatMessage } from "../api/client";
import { SafeMarkdown } from "./SafeMarkdown";

export function MessageList({ messages, streaming = false }: { messages: ChatMessage[]; streaming?: boolean }) {
  const listRef = useRef<HTMLDivElement>(null);
  const nearBottomRef = useRef(true);

  useEffect(() => {
    const node = listRef.current;
    if (!node || !nearBottomRef.current) return;
    node.scrollTop = node.scrollHeight;
  }, [messages, streaming]);

  return (
    <div
      className="message-list"
      aria-live="polite"
      ref={listRef}
      onScroll={(event) => {
        const node = event.currentTarget;
        nearBottomRef.current = node.scrollHeight - node.scrollTop - node.clientHeight < 120;
      }}
    >
      {!messages.length && <div className="chat-welcome"><span className="welcome-orb">✦</span><h3>What are you in the mood for?</h3><p className="muted">I can find a meal, adjust your cart, or explain an order using your saved preferences.</p></div>}
      {messages.map((message) => (
        <div key={message.message_id} className={`message ${message.role}`}>
          <div className="message-meta"><span className={`message-avatar ${message.role}`}>{message.role === "user" ? "Y" : "✦"}</span><strong>{message.role === "user" ? "You" : "Genie"}</strong></div>
          <SafeMarkdown content={message.content} />
        </div>
      ))}
    </div>
  );
}

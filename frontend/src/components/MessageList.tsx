import type { ChatMessage } from "../api/client";

export function MessageList({ messages }: { messages: ChatMessage[] }) {
  return (
    <div className="message-list" aria-live="polite">
      {!messages.length && <p className="muted">Ask Genie to find a meal, adjust your cart, or explain an order.</p>}
      {messages.map((message) => (
        <div key={message.message_id} className={`message ${message.role}`}>
          <strong>{message.role === "user" ? "You" : "Genie"}</strong>
          <p>{message.content}</p>
        </div>
      ))}
    </div>
  );
}

import { useState, type FormEvent } from "react";
import { Icon } from "./Icon";

export function MessageInput({ disabled, onSend }: { disabled: boolean; onSend: (content: string) => void }) {
  const [content, setContent] = useState("");
  function submit(event: FormEvent) {
    event.preventDefault();
    if (!content.trim()) return;
    onSend(content);
    setContent("");
  }
  return (
    <form className="chat-input" onSubmit={submit}>
      <textarea rows={1} value={content} onChange={(event) => setContent(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); submit(event); } }} placeholder="Ask Genie about food…" aria-label="Message Genie" disabled={disabled} />
      <button className="send-button" type="submit" aria-label={disabled ? "Genie is thinking" : "Send message"} disabled={disabled || !content.trim()}><Icon name="send" size={18} /></button>
    </form>
  );
}

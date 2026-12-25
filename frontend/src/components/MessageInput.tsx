import { FormEvent, useState } from "react";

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
      <input value={content} onChange={(event) => setContent(event.target.value)} placeholder="Ask Genie about food…" disabled={disabled} />
      <button type="submit" disabled={disabled || !content.trim()}>{disabled ? "Thinking…" : "Send"}</button>
    </form>
  );
}

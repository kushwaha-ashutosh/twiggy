import type { ChatTrace } from "../hooks/useChat";

export function ToolTrace({ traces }: { traces: ChatTrace[] }) {
  if (!traces.length) return null;
  function safe(value: unknown) {
    if (value === undefined) return "";
    const scrub = (item: unknown): unknown => {
      if (Array.isArray(item)) return item.map(scrub);
      if (item && typeof item === "object") return Object.fromEntries(Object.entries(item).filter(([key]) => !["token", "authorization", "api_key", "password", "description"].includes(key.toLowerCase())).map(([key, nested]) => [key, scrub(nested)]));
      return typeof item === "string" ? item.replace(/(?:Bearer\s+|gsk_|AIza)[^\s"']+/gi, "[redacted]") : item;
    };
    return JSON.stringify(scrub(value), null, 2).slice(0, 1800);
  }
  return (
    <details className="tool-trace" open>
      <summary><span className="eyebrow">Live tool activity</span><span className="muted">{traces.length} {traces.length === 1 ? "step" : "steps"}</span></summary>
      <div className="tool-trace-list">{traces.map((trace, index) => (
        <details key={`${trace.toolName}-${index}`} className="tool-trace-row">
          <summary><span className="trace-check">✓</span><strong>{trace.toolName}</strong>{trace.durationMs !== undefined && <span className="muted">{trace.durationMs} ms</span>}</summary>
          <div className="trace-detail"><span>Safe arguments</span><pre>{safe(trace.arguments) || "No arguments"}</pre>{trace.result !== undefined && <><span>Result received</span><pre>{safe(trace.result)}</pre></>}</div>
        </details>
      ))}</div>
    </details>
  );
}

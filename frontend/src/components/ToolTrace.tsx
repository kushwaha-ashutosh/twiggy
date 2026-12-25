import type { ChatTrace } from "../hooks/useChat";

export function ToolTrace({ traces }: { traces: ChatTrace[] }) {
  if (!traces.length) return null;
  return (
    <section className="tool-trace" aria-label="Genie tool activity">
      <p className="eyebrow">Live tool activity</p>
      {traces.map((trace, index) => (
        <div key={`${trace.toolName}-${index}`} className="tool-trace-row">
          <strong>{trace.toolName}</strong>
          {trace.durationMs !== undefined && <span className="muted"> · {trace.durationMs} ms</span>}
          {trace.result !== undefined && <span className="muted"> · result received</span>}
        </div>
      ))}
    </section>
  );
}

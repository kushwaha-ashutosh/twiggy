import { describe, expect, it, vi } from "vitest";
import { api, type CartResponse, type PreviewResponse } from "./api/client";
import { CartPanel } from "./components/CartPanel";
import { ChatPanel } from "./components/ChatPanel";
import { OrderPreview } from "./components/OrderPreview";
import { SafeMarkdown } from "./components/SafeMarkdown";
import { ToolTrace } from "./components/ToolTrace";
import { shouldReconcileCartAfterChatEvent } from "./hooks/useChat";

const preview: PreviewResponse = {
  confirmation_id: "confirmation-1",
  cart_id: "cart-1",
  cart_version: 1,
  profile_version: 1,
  restaurant_id: "R001",
  items: [{ dish_id: "D0001", name: "Dosa", quantity: 1, price: 343 }],
  budget: 800,
  total: 343,
  eta_minutes: 28,
  address: "Demo Road",
  city: "Bengaluru",
  lat: 13,
  lng: 77,
  is_estimated: true,
  created_at: new Date().toISOString(),
  expires_at: new Date(Date.now() + 300000).toISOString(),
  high_value_required: false,
};

const cart: CartResponse = {
  cart_id: "cart-1",
  user_id: "user-1",
  restaurant_id: "R001",
  cart_version: 1,
  constraints: {
    budget: 800,
    budget_override_approved: false,
    diet: "veg",
    allergens: [],
    max_eta_minutes: null,
    min_spice_level: null,
    max_spice_level: null,
    cuisine: null,
  },
  effective_budget: 800,
  items: [{ dish_id: "D0001", name: "Dosa", quantity: 1, price: 343, line_total: 343 }],
  total: 343,
  eta_minutes: 28,
  violations: [],
  updated_at: new Date().toISOString(),
};

describe("Genie frontend contracts", () => {
  it("renders chat, confirmation and cart interaction surfaces", () => {
    const chat = ChatPanel({ messages: [], traces: [], loading: false, error: "", onSend: vi.fn() });
    const order = OrderPreview({
      preview,
      loading: false,
      error: "",
      highValueApprovalRequired: false,
      onPlace: vi.fn(),
    });
    const cartPanel = CartPanel({
      cart,
      loading: false,
      error: "",
      onSetQuantity: vi.fn(),
      onRemove: vi.fn(),
      onClear: vi.fn(),
      onPreview: vi.fn(),
    });
    expect(chat.props["aria-label"]).toBe("Genie chat");
    expect(order).not.toBeNull();
    expect(order?.props["aria-label"]).toBe("Order preview");
    expect(cartPanel.props["aria-label"]).toBe("Shopping cart");
  });

  it("parses streamed tool events without exposing credentials", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          "event: tool_call\ndata: {\"tool_name\":\"search_restaurants\",\"arguments\":{\"query\":\"dosa\"}}\n\n" +
            "event: tool_result\ndata: {\"tool_name\":\"search_restaurants\",\"result\":{\"restaurants\":[]}}\n\n" +
            "event: done\ndata: {\"status\":\"complete\"}\n\n",
          { status: 200, headers: { "Content-Type": "text/event-stream" } },
        ),
      ),
    );
    const events: string[] = [];
    await api.streamChatMessage("test-token", "session-1", "find dosa", (event) => {
      events.push(event.event);
      expect(JSON.stringify(event.data)).not.toContain("test-token");
    });
    expect(events).toEqual(["tool_call", "tool_result", "done"]);
    vi.unstubAllGlobals();
  });

  it("reconciles the cart after a successful chat order event", () => {
    expect(shouldReconcileCartAfterChatEvent({ event: "order", data: { order_id: "order-1" } })).toBe(true);
    expect(shouldReconcileCartAfterChatEvent({ event: "cart", data: { items: [] } })).toBe(true);
    expect(shouldReconcileCartAfterChatEvent({ event: "tool_result", data: { tool_name: "place_order" } })).toBe(false);
    expect(shouldReconcileCartAfterChatEvent({ event: "done", data: { status: "complete" } })).toBe(false);
  });

  it("renders assistant markdown as safe React nodes", () => {
    const rendered = SafeMarkdown({ content: "**Dinner**\n\n- Dosa\n- <script>alert('x')</script>" });

    expect(rendered.type).toBe("div");
    expect(rendered.props.dangerouslySetInnerHTML).toBeUndefined();
    expect(JSON.stringify(rendered)).toContain("<script>");
  });

  it("keeps live tool activity collapsible and credential-free", () => {
    const trace = ToolTrace({ traces: [{ toolName: "search_restaurants", arguments: { token: "test-token", query: "dosa" } }] });

    expect(trace?.type).toBe("details");
    expect(trace?.props.dangerouslySetInnerHTML).toBeUndefined();
  });

  it("shows the actual provider failure state without claiming it is online", () => {
    const chat = ChatPanel({
      messages: [],
      traces: [],
      providerTraces: [{
        provider: "groq",
        model: "openai/gpt-oss-20b",
        outcome: "failed",
        errorCode: "PROVIDER_ERROR",
        statusCode: 400,
      }],
      loading: false,
      error: "The provider rejected the request.",
      onSend: vi.fn(),
    });
    expect(JSON.stringify(chat)).toContain("Needs attention");
    expect(JSON.stringify(chat)).toContain("HTTP 400");
    expect(JSON.stringify(chat)).toContain("openai/gpt-oss-20b");
  });

  it("keeps the clear action available for an authoritative bound cart", () => {
    const boundEmptyCart = { ...cart, items: [], total: 0, eta_minutes: null };
    const panel = CartPanel({
      cart: boundEmptyCart,
      loading: false,
      error: "",
      onSetQuantity: vi.fn(),
      onRemove: vi.fn(),
      onClear: vi.fn(),
      onPreview: vi.fn(),
    });
    expect(JSON.stringify(panel)).toContain("Cart needs clearing");
    expect(JSON.stringify(panel)).toContain("Clear all");
  });
});

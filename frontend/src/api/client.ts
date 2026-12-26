export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export type Profile = {
  user_id: string;
  address: string;
  city: string;
  lat: number;
  lng: number;
  is_estimated: boolean;
  diet: DietType;
  allergens: string[];
  budget: number;
  profile_version: number;
  updated_at: string;
};

export type AuthResponse = {
  token: string;
  user_id: string;
  email: string;
  profile: Profile;
};

export type RegistrationRequest = {
  email: string;
  password: string;
  address: string;
  city: string;
  lat?: number;
  lng?: number;
  use_city_center: boolean;
  diet: DietType;
  allergens: string[];
  budget: number;
};

export type VegType = "veg" | "egg" | "nonveg";

export type DishDiscovery = {
  dish_id: string;
  restaurant_id: string;
  name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
  eta_minutes: number;
  eligible: boolean;
  violations: string[];
};

export type RestaurantDiscovery = {
  restaurant_id: string;
  name: string;
  city: string;
  cuisine: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
  dishes: DishDiscovery[];
};

export type RestaurantSearchRequest = {
  restaurant_id?: string;
  city?: string;
  cuisine?: string;
  query?: string;
  diet?: DietType;
  veg_type?: VegType;
  jain_friendly?: boolean;
  allergens?: string[];
  min_spice_level?: number;
  max_spice_level?: number;
  min_price?: number;
  max_price?: number;
  min_rating?: number;
  max_eta_minutes?: number;
  budget?: number;
  quantity?: number;
  limit?: number;
  offset?: number;
};

export type RestaurantSearchResponse = { restaurants: RestaurantDiscovery[] };
export type MenuResponse = {
  restaurant: Omit<RestaurantDiscovery, "dishes">;
  dishes: DishDiscovery[];
};

export type CartConstraints = {
  budget: number | null;
  budget_override_approved: boolean;
  diet: DietType | null;
  allergens: string[];
  max_eta_minutes: number | null;
  min_spice_level: number | null;
  max_spice_level: number | null;
  cuisine: string | null;
};

export type CartConstraintPatch = Partial<CartConstraints>;

export type CartItem = {
  dish_id: string;
  name: string;
  quantity: number;
  price: number;
  line_total: number;
};

export type CartResponse = {
  cart_id: string;
  user_id: string;
  restaurant_id: string | null;
  cart_version: number;
  constraints: CartConstraints;
  effective_budget: number;
  items: CartItem[];
  total: number;
  eta_minutes: number | null;
  violations: string[];
  updated_at: string;
};

export type CartMutationRequest = {
  operation?: "add" | "set" | "remove" | "replace" | "constraints";
  dish_id?: string;
  quantity?: number;
  replace_dish_id?: string;
  constraints?: CartConstraintPatch;
};

export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export type OrderItemSnapshot = {
  dish_id: string;
  name: string;
  quantity: number;
  price: number;
};

export type PreviewResponse = {
  confirmation_id: string;
  cart_id: string;
  cart_version: number;
  profile_version: number;
  restaurant_id: string;
  items: OrderItemSnapshot[];
  budget: number;
  total: number;
  eta_minutes: number;
  address: string;
  city: string;
  lat: number;
  lng: number;
  is_estimated: boolean;
  created_at: string;
  expires_at: string;
  high_value_required: boolean;
};

export type OrderResponse = {
  order_id: string;
  user_id: string;
  confirmation_id: string;
  restaurant_id: string;
  status: OrderStatus;
  budget: number;
  total: number;
  eta_minutes: number;
  address: string;
  city: string;
  lat: number;
  lng: number;
  is_estimated: boolean;
  items: OrderItemSnapshot[];
  placed_at: string;
  accepted_at: string | null;
  preparing_at: string | null;
  out_for_delivery_at: string | null;
  delivered_at: string | null;
  cancelled_at: string | null;
};

export type OrderListResponse = { orders: OrderResponse[] };

export type ApprovalStage =
  | "NONE"
  | "AWAITING_BUDGET_APPROVAL"
  | "AWAITING_ORDER_APPROVAL"
  | "AWAITING_HIGH_VALUE_APPROVAL";

export type ChatSession = {
  session_id: string;
  user_id: string;
  approval_stage: ApprovalStage;
  pending_confirmation_id: string | null;
  created_at: string;
  updated_at: string;
};

export type ChatMessage = {
  message_id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls: Array<Record<string, unknown>>;
  created_at: string;
};

export type ChatSessionDetail = ChatSession & { messages: ChatMessage[] };

export type ChatEvent = {
  event: "message" | "delta" | "provider" | "tool_call" | "tool_result" | "cart" | "confirmation" | "order" | "done" | "error";
  data: Record<string, unknown>;
};

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetch(`${API_BASE_URL}${path}`, { ...init, headers });
  const payload = (await response.json().catch(() => ({}))) as {
    error?: { code?: string; message?: string };
  };
  if (!response.ok) {
    throw new ApiError(
      response.status,
      payload.error?.code ?? "HTTP_ERROR",
      payload.error?.message ?? "The request could not be completed.",
    );
  }
  return payload as T;
}

export const api = {
  signup(payload: RegistrationRequest) {
    return request<AuthResponse>("/api/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  login(email: string, password: string) {
    return request<AuthResponse>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
  },
  getProfile(token: string) {
    return request<Profile>("/api/profile", {}, token);
  },
  updateProfile(token: string, payload: Partial<Profile> & { allergens?: string[] }) {
    const allowed = {
      address: payload.address,
      city: payload.city,
      diet: payload.diet,
      allergens: payload.allergens,
      budget: payload.budget,
    };
    return request<Profile>("/api/profile", {
      method: "PATCH",
      body: JSON.stringify(
        Object.fromEntries(Object.entries(allowed).filter(([, value]) => value !== undefined)),
      ),
    }, token);
  },
  searchRestaurants(token: string, payload: RestaurantSearchRequest = {}) {
    return request<RestaurantSearchResponse>("/api/restaurants/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token);
  },
  getMenu(token: string, restaurantId: string, limit = 25, offset = 0) {
    return request<MenuResponse>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu?limit=${limit}&offset=${offset}`,
      {},
      token,
    );
  },
  getCart(token: string) {
    return request<CartResponse>("/api/cart", {}, token);
  },
  mutateCart(token: string, payload: CartMutationRequest) {
    return request<CartResponse>("/api/cart/items", {
      method: "POST",
      body: JSON.stringify(payload),
    }, token);
  },
  clearCart(token: string) {
    return request<CartResponse>("/api/cart", { method: "DELETE" }, token);
  },
  previewCart(token: string) {
    return request<PreviewResponse>("/api/cart/preview", {
      method: "POST",
      body: JSON.stringify({}),
    }, token);
  },
  placeOrder(token: string, confirmationId: string, highValueApproved = false) {
    return request<OrderResponse>("/api/orders", {
      method: "POST",
      body: JSON.stringify({
        confirmation_id: confirmationId,
        high_value_approved: highValueApproved,
      }),
    }, token);
  },
  getOrders(token: string) {
    return request<OrderListResponse>("/api/orders", {}, token);
  },
  getOrder(token: string, orderId: string) {
    return request<OrderResponse>(`/api/orders/${encodeURIComponent(orderId)}`, {}, token);
  },
  cancelOrder(token: string, orderId: string) {
    return request<OrderResponse>(
      `/api/orders/${encodeURIComponent(orderId)}/cancel`,
      { method: "POST" },
      token,
    );
  },
  createChatSession(token: string) {
    return request<ChatSession>("/api/chat/sessions", {
      method: "POST",
      body: JSON.stringify({}),
    }, token);
  },
  listChatSessions(token: string) {
    return request<{ sessions: ChatSession[] }>("/api/chat/sessions?limit=20&offset=0", {}, token);
  },
  getChatSession(token: string, sessionId: string) {
    return request<ChatSessionDetail>(
      `/api/chat/sessions/${encodeURIComponent(sessionId)}?limit=100&offset=0`,
      {},
      token,
    );
  },
  async streamChatMessage(
    token: string,
    sessionId: string,
    content: string,
    onEvent: (event: ChatEvent) => void,
  ) {
    const response = await fetch(`${API_BASE_URL}/api/chat/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: "POST",
      headers: {
        Accept: "text/event-stream",
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ content }),
    });
    if (!response.ok) {
      const payload = (await response.json().catch(() => ({}))) as {
        error?: { code?: string; message?: string };
      };
      throw new ApiError(
        response.status,
        payload.error?.code ?? "HTTP_ERROR",
        payload.error?.message ?? "The conversation could not be completed.",
      );
    }
    if (!response.body) throw new Error("The conversation stream is unavailable.");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value ?? new Uint8Array(), { stream: !done });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";
      for (const frame of frames) {
        const event = frame.match(/^event: ([^\n]+)/m)?.[1] as ChatEvent["event"] | undefined;
        const data = frame.match(/^data: ([^\n]+)/m)?.[1];
        if (event && data) onEvent({ event, data: JSON.parse(data) as Record<string, unknown> });
      }
      if (done) break;
    }
  },
};

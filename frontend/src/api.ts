const API_BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");

export type Profile = {
  id: string;
  name: string;
  email: string;
  city: string;
  diet: string;
  allergens: string[];
  budget: number;
  address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
};

export type ProfileInput = {
  city: string;
  diet: string;
  allergens: string[];
  budget: number;
  address?: string;
};

export type RegisterInput = ProfileInput & {
  name: string;
  email: string;
  password: string;
};

export type TokenResponse = {
  token: string;
  token_type: string;
};

export type CartItem = {
  dish_id: string;
  name: string;
  restaurant_id: string;
  restaurant_name: string;
  quantity: number;
  unit_price: number;
  line_total: number;
  veg_type: string;
  allergens: string[];
};

export type Cart = {
  items: CartItem[];
  total: number;
  currency: string;
  budget: number;
  budget_remaining: number;
  version: number;
  high_value_confirmation_required: boolean;
};

export type OrderPreview = {
  items: CartItem[];
  total: number;
  currency: string;
  eta_minutes: number;
  expires_in_seconds: number;
  requires_additional_confirmation: boolean;
  message: string;
};

export type Order = {
  order_id: string;
  status: string;
  items: CartItem[];
  total: number;
  currency: string;
  address?: string;
  eta_minutes: number;
  created_at: string;
};

export type ToolCall = {
  tool: string;
  arguments: Record<string, unknown>;
  success: boolean;
  duration_ms: number;
  count?: number;
  total?: number;
  status?: string;
  error?: string;
};

export type ChatResult = {
  reply: string;
  tool_calls: ToolCall[];
  awaiting_confirmation: boolean;
  preview: OrderPreview | null;
  order: Order | null;
  usage: {
    prompt_tokens: number;
    completion_tokens: number;
  };
  latency_ms: number;
};

export type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

export type ChatHistory = {
  history: ChatMessage[];
  awaiting_confirmation: boolean;
};

export type StreamEvent =
  | {
      type: "tool_call";
      data: ToolCall;
    }
  | {
      type: "final";
      data: ChatResult;
    }
  | {
      type: "error";
      data: {
        message: string;
      };
    };

// Error handling

function formatError(detail: unknown): string {
  if (typeof detail === "string") {
    return detail;
  }

  if (Array.isArray(detail)) {
    return detail.map((item) => item.msg || "Invalid input").join(", ");
  }

  if (typeof detail === "object" && detail !== null) {
    if ("message" in detail) {
      return String(detail.message);
    }

    return JSON.stringify(detail);
  }

  return "Something went wrong. Please try again.";
}

// Common HTTP request function

async function request<T>(
  path: string,
  method = "GET",
  token?: string,
  body?: unknown,
): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({
      detail: `Request failed (${response.status})`,
    }));

    throw new Error(formatError(error.detail || error.message));
  }

  return response.json() as Promise<T>;
}

// Authentication APIs

export const api = {
  register: (data: RegisterInput) =>
    request<TokenResponse>("/api/auth/register", "POST", undefined, data),

  login: (email: string, password: string) =>
    request<TokenResponse>("/api/auth/login", "POST", undefined, {
      email,
      password,
    }),

  demo: (profile: ProfileInput) =>
    request<TokenResponse>("/api/eval/token", "POST", undefined, profile),

  me: (token: string) => request<Profile>("/api/auth/me", "GET", token),

  // Cart APIs

  getCart: (token: string) => request<Cart>("/api/cart", "GET", token),

  addItem: (token: string, dishId: string, quantity = 1) =>
    request<Cart>("/api/cart/items", "POST", token, {
      dish_id: dishId,
      quantity,
    }),

  updateItem: (token: string, dishId: string, quantity: number) =>
    request<Cart>(
      `/api/cart/items/${encodeURIComponent(dishId)}`,
      "PUT",
      token,
      { quantity },
    ),

  removeItem: (token: string, dishId: string) =>
    request<Cart>(
      `/api/cart/items/${encodeURIComponent(dishId)}`,
      "DELETE",
      token,
    ),

  // AI chat APIs

  chat: (token: string, message: string) =>
    request<ChatResult>("/api/chat", "POST", token, { message }),

  history: (token: string) =>
    request<ChatHistory>("/api/chat/history", "GET", token),

  resetChat: (token: string) =>
    request<{ message: string }>("/api/chat/reset", "POST", token),

  // Order APIs

  getOrders: async (token: string): Promise<Order[]> => {
    const result = await request<Order[] | { orders: Order[] }>(
      "/api/orders",
      "GET",
      token,
    );

    return Array.isArray(result) ? result : result.orders || [];
  },

  trackOrder: (token: string, orderId: string) =>
    request<Order>(`/api/orders/${encodeURIComponent(orderId)}`, "GET", token),

  cancelOrder: (token: string, orderId: string) =>
    request<Order>(
      `/api/orders/${encodeURIComponent(orderId)}/cancel`,
      "POST",
      token,
    ),

  // Backend health check

  health: () =>
    request<{
      status: string;
      restaurants: number;
      dishes: number;
    }>("/health"),
};

// Live streaming chat

export async function streamChat(
  token: string,
  message: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<ChatResult> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",

    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      Authorization: `Bearer ${token}`,
    },

    body: JSON.stringify({ message }),

    signal,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({
      detail: `Request failed (${response.status})`,
    }));

    throw new Error(formatError(error.detail));
  }

  if (!response.body) {
    throw new Error("Streaming is unavailable.");
  }

  const reader = response.body.getReader();

  const decoder = new TextDecoder();

  let buffer = "";

  let finalResult: ChatResult | null = null;

  function processFrame(frame: string) {
    const data = frame
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trim())
      .join("\n");

    if (!data) {
      return;
    }

    const event = JSON.parse(data) as StreamEvent;

    onEvent(event);

    if (event.type === "final") {
      finalResult = event.data;
    }

    if (event.type === "error") {
      throw new Error(event.data.message);
    }
  }

  try {
    while (true) {
      const { done, value } = await reader.read();

      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true });

      buffer = buffer.replace(/\r\n/g, "\n");

      let separator = buffer.indexOf("\n\n");

      while (separator !== -1) {
        const frame = buffer.slice(0, separator);

        buffer = buffer.slice(separator + 2);

        processFrame(frame);

        separator = buffer.indexOf("\n\n");
      }
    }

    buffer += decoder.decode();

    if (buffer.trim()) {
      processFrame(buffer);
    }
  } finally {
    try {
      await reader.cancel();
    } catch {
      // The stream may already be closed.
    }

    reader.releaseLock();
  }

  if (!finalResult) {
    throw new Error(
      "The AI response ended unexpectedly. Check your cart before retrying.",
    );
  }

  return finalResult;
}

import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import {
  ArrowRight,
  ChefHat,
  CheckCircle2,
  Clock3,
  History,
  Leaf,
  LoaderCircle,
  LogOut,
  MapPin,
  MessageSquarePlus,
  Minus,
  Plus,
  Send,
  ShoppingBag,
  Sparkles,
  Trash2,
  UserRound,
  Wallet,
  ShieldCheck,
  Package,
  CircleAlert,
} from "lucide-react";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { api, streamChat } from "./api";

import type {
  Profile,
  ProfileInput,
  Cart,
  Order,
  OrderPreview,
  ToolCall,
  ChatMessage,
} from "./api";

import "./App.css";

const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"];

const SUGGESTIONS = [
  {
    icon: "🌶️",
    title: "Something spicy",
    message: "Order something spicy under 300 that arrives in 30 minutes.",
  },
  {
    icon: "🥗",
    title: "A light lunch",
    message: "Suggest a light vegetarian lunch within my budget.",
  },
  {
    icon: "🍜",
    title: "Explore restaurants",
    message: "Show me highly rated restaurants in my city.",
  },
  {
    icon: "🛍️",
    title: "Review my cart",
    message: "Show me what is currently in my cart.",
  },
];

const TOOL_LABELS: Record<string, string> = {
  search_restaurants: "Searching restaurants",
  get_menu: "Checking restaurant menu",
  add_to_cart: "Updating shopping cart",
  view_cart: "Checking cart",
  preview_order: "Preparing order preview",
  place_order: "Placing confirmed order",
  track_order: "Tracking order",
  cancel_order: "Cancelling order",
};

const ORDER_STAGES = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];

type Message = ChatMessage & {
  tools?: ToolCall[];
};

function money(value: number) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(value);
}

// AUTHENTICATION SCREEN

function AuthScreen({ onToken }: { onToken: (token: string) => void }) {
  const [mode, setMode] = useState<"login" | "register" | "demo">("demo");

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState("veg");
  const [budget, setBudget] = useState(500);
  const [allergens, setAllergens] = useState("");
  const [address, setAddress] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    setBusy(true);
    setError("");

    const profile: ProfileInput = {
      city,
      diet,
      budget,
      address,
      allergens: allergens
        .split(",")
        .map((item) => item.trim().toLowerCase())
        .filter(Boolean),
    };

    try {
      const result =
        mode === "login"
          ? await api.login(email, password)
          : mode === "register"
            ? await api.register({
                name,
                email,
                password,
                ...profile,
              })
            : await api.demo(profile);

      onToken(result.token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to continue.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-brand-panel">
        <div className="brand-logo large-logo">
          <ChefHat size={32} />
        </div>

        <h1>
          Twiggy<span>Genie</span>
        </h1>

        <h2>
          Good food.
          <br />
          Good decisions.
        </h2>

        <p>
          Discover meals, personalize your preferences, and order through one
          intelligent conversation.
        </p>

        <div className="brand-feature">
          <Sparkles size={21} />
          AI-powered recommendations
        </div>

        <div className="brand-feature">
          <ShieldCheck size={21} />
          Dietary and budget guardrails
        </div>

        <div className="brand-feature">
          <ShoppingBag size={21} />
          Review before you order
        </div>

        <div className="auth-disclaimer">
          Demonstration platform · Simulated restaurants and orders
        </div>
      </section>

      <section className="auth-form-panel">
        <form className="auth-form" onSubmit={submit}>
          <h2>Welcome to Genie</h2>
          <p>Let's find something delicious.</p>

          <div className="auth-tabs">
            <button
              type="button"
              className={mode === "demo" ? "selected" : ""}
              onClick={() => setMode("demo")}
            >
              Try demo
            </button>

            <button
              type="button"
              className={mode === "login" ? "selected" : ""}
              onClick={() => setMode("login")}
            >
              Sign in
            </button>

            <button
              type="button"
              className={mode === "register" ? "selected" : ""}
              onClick={() => setMode("register")}
            >
              Sign up
            </button>
          </div>

          {mode === "register" && (
            <label>
              Full name
              <input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Your name"
              />
            </label>
          )}

          {mode !== "demo" && (
            <>
              <label>
                Email address
                <input
                  required
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                />
              </label>

              <label>
                Password
                <input
                  required
                  type="password"
                  autoComplete={
                    mode === "register" ? "new-password" : "current-password"
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Your password"
                />
              </label>
            </>
          )}

          {mode !== "login" && (
            <>
              <label>
                Your city
                <select value={city} onChange={(e) => setCity(e.target.value)}>
                  {CITIES.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </label>

              <label>
                Dietary preference
                <select value={diet} onChange={(e) => setDiet(e.target.value)}>
                  <option value="veg">Vegetarian</option>
                  <option value="jain">Jain</option>
                  <option value="eggetarian">Eggetarian</option>
                  <option value="nonveg">Non-vegetarian</option>
                </select>
              </label>

              <label>
                Allergens to exclude
                <input
                  value={allergens}
                  onChange={(e) => setAllergens(e.target.value)}
                  placeholder="peanut, dairy, shellfish"
                />
              </label>

              <label>
                Spending budget (INR)
                <input
                  required
                  type="number"
                  min={1}
                  value={budget}
                  onChange={(e) => setBudget(Number(e.target.value))}
                />
              </label>

              {mode === "register" && (
                <label>
                  Delivery address
                  <input
                    value={address}
                    onChange={(e) => setAddress(e.target.value)}
                    placeholder="Enter your address"
                  />
                </label>
              )}
            </>
          )}

          {error && <div className="error-box">{error}</div>}

          <button className="primary-button" disabled={busy} type="submit">
            {busy ? (
              <LoaderCircle className="spin" size={19} />
            ) : (
              <ArrowRight size={19} />
            )}

            {mode === "demo"
              ? "Start exploring"
              : mode === "login"
                ? "Sign in"
                : "Create account"}
          </button>
        </form>
      </section>
    </main>
  );
}

// VISIBLE MCP TOOL CALLS

function ToolTrace({ tools }: { tools: ToolCall[] }) {
  if (tools.length === 0) {
    return null;
  }

  return (
    <div className="tool-trace">
      <div className="tool-trace-heading">
        <Sparkles size={14} />
        Agent activity
      </div>

      {tools.map((tool, index) => (
        <div className="tool-row" key={`${tool.tool}-${index}`}>
          {tool.success ? (
            <CheckCircle2 size={17} className="success-icon" />
          ) : (
            <CircleAlert size={17} className="danger-icon" />
          )}

          <div className="tool-row-content">
            <strong>{TOOL_LABELS[tool.tool] || tool.tool}</strong>

            <small>
              {tool.tool}
              {tool.count !== undefined ? ` · ${tool.count} matches` : ""}
            </small>
          </div>

          <span className="tool-duration">{tool.duration_ms} ms</span>
        </div>
      ))}
    </div>
  );
}

// MAIN APPLICATION

function App() {
  const [token, setToken] = useState(
    () => sessionStorage.getItem("twiggy_token") || "",
  );

  const [profile, setProfile] = useState<Profile | null>(null);
  const [cart, setCart] = useState<Cart | null>(null);

  const [messages, setMessages] = useState<Message[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [preview, setPreview] = useState<OrderPreview | null>(null);

  const [activeTools, setActiveTools] = useState<ToolCall[]>([]);
  const [pending, setPending] = useState(false);
  const [input, setInput] = useState("");

  const [busy, setBusy] = useState(false);
  const [cartBusy, setCartBusy] = useState(false);
  const [loading, setLoading] = useState(Boolean(token));
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");

  const [view, setView] = useState<"chat" | "orders">("chat");

  const bottomRef = useRef<HTMLDivElement>(null);

  function login(newToken: string) {
    sessionStorage.setItem("twiggy_token", newToken);

    setLoading(true);
    setError("");
    setToken(newToken);
  }

  function logout() {
    sessionStorage.removeItem("twiggy_token");

    setToken("");
    setProfile(null);
    setCart(null);
    setMessages([]);
    setOrders([]);
    setPending(false);
    setPreview(null);
    setActiveTools([]);
    setView("chat");
    setError("");
  }

  // Check backend availability.

  useEffect(() => {
    api
      .health()
      .then(() => setConnected(true))
      .catch(() => setConnected(false));
  }, []);

  // Restore user session and conversation.

  useEffect(() => {
    if (!token) {
      return;
    }

    let active = true;

    async function initialize() {
      try {
        const [user, userCart, history] = await Promise.all([
          api.me(token),
          api.getCart(token),
          api.history(token),
        ]);

        if (!active) {
          return;
        }

        setProfile(user);
        setCart(userCart);
        setMessages(history.history || []);
        setPending(history.awaiting_confirmation);
        setConnected(true);

        const userOrders = await api.getOrders(token).catch(() => []);

        if (active) {
          setOrders(userOrders);
        }
      } catch (err) {
        if (!active) {
          return;
        }

        setError(
          err instanceof Error ? err.message : "Unable to restore session.",
        );

        sessionStorage.removeItem("twiggy_token");
        setToken("");
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    void initialize();

    return () => {
      active = false;
    };
  }, [token]);

  // Poll order status for live tracking.

  useEffect(() => {
    if (!token) {
      return;
    }

    let active = true;

    const timer = window.setInterval(async () => {
      try {
        const latest = await api.getOrders(token);

        if (active) {
          setOrders(latest);
        }
      } catch {
        // Keep displaying the most recent order state.
      }
    }, 5000);

    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [token]);

  // Scroll to the latest chat message.

  useEffect(() => {
    bottomRef.current?.scrollIntoView({
      behavior: "smooth",
    });
  }, [messages, activeTools, busy]);

  async function refreshCart() {
    const updated = await api.getCart(token);

    setCart((previous) =>
      !previous || updated.version >= previous.version ? updated : previous,
    );
  }

  // Streaming assistant request.

  async function sendMessage(text: string) {
    const content = text.trim();

    if (!content || busy || cartBusy) {
      return;
    }

    setBusy(true);
    setError("");
    setInput("");
    setActiveTools([]);
    setView("chat");

    setMessages((previous) => [
      ...previous,
      {
        role: "user",
        content,
      },
    ]);

    try {
      const result = await streamChat(token, content, (event) => {
        if (event.type === "tool_call") {
          setActiveTools((previous) => [...previous, event.data]);

          if (
            event.data.tool === "add_to_cart" ||
            event.data.tool === "place_order"
          ) {
            void refreshCart().catch(() => undefined);
          }
        }
      });

      setMessages((previous) => [
        ...previous,

        {
          role: "assistant",
          content: result.reply,
          tools: result.tool_calls,
        },
      ]);

      setPending(result.awaiting_confirmation);
      setPreview(result.preview);

      if (result.order) {
        setOrders((previous) => [
          result.order!,

          ...previous.filter(
            (item) => item.order_id !== result.order!.order_id,
          ),
        ]);
      }

      await refreshCart();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Genie could not complete the request.",
      );

      setPending(false);
      setPreview(null);

      await refreshCart().catch(() => undefined);
    } finally {
      setBusy(false);
      setActiveTools([]);
    }
  }

  // Direct cart controls.

  async function updateQuantity(dishId: string, quantity: number) {
    if (busy || cartBusy) {
      return;
    }

    setCartBusy(true);
    setError("");

    try {
      const updated =
        quantity <= 0
          ? await api.removeItem(token, dishId)
          : await api.updateItem(token, dishId, quantity);

      setCart(updated);
      setPending(false);
      setPreview(null);

      // Invalidate the old conversation confirmation.

      await api.resetChat(token);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content:
            "Your cart has been updated. Please request a new order preview.",
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to update cart.");
    } finally {
      setCartBusy(false);
    }
  }

  async function newConversation() {
    if (busy || cartBusy) {
      return;
    }

    try {
      await api.resetChat(token);

      setMessages([]);
      setPreview(null);
      setPending(false);
      setActiveTools([]);
      setError("");
      setView("chat");
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to reset conversation.",
      );
    }
  }

  async function cancelOrder(orderId: string) {
    if (!window.confirm("Cancel this order?")) {
      return;
    }

    try {
      const updated = await api.cancelOrder(token, orderId);

      setOrders((previous) =>
        previous.map((order) => (order.order_id === orderId ? updated : order)),
      );
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to cancel the order.",
      );
    }
  }

  if (!token) {
    return <AuthScreen onToken={login} />;
  }

  if (loading || !profile) {
    return (
      <div className="loading-page">
        <ChefHat size={48} />

        <LoaderCircle size={24} className="spin" />

        <p>Getting your Genie ready...</p>
      </div>
    );
  }

  return (
    <div className="app-shell">
      {/* SIDEBAR */}

      <aside className="sidebar">
        <div className="brand">
          <div className="brand-logo">
            <ChefHat size={25} />
          </div>

          <div>
            <strong>
              Twiggy<span>Genie</span>
            </strong>
            <small>AI food assistant</small>
          </div>
        </div>

        <button
          className="new-chat-button"
          onClick={newConversation}
          disabled={busy || cartBusy}
        >
          <MessageSquarePlus size={20} />
          New conversation
        </button>

        <nav className="navigation">
          <button
            className={view === "chat" ? "nav-active" : ""}
            onClick={() => setView("chat")}
          >
            <Sparkles size={20} />
            Genie chat
          </button>

          <button
            className={view === "orders" ? "nav-active" : ""}
            onClick={() => setView("orders")}
          >
            <History size={20} />
            My orders
          </button>
        </nav>

        <section className="preferences">
          <h3>Your preferences</h3>

          <div className="preference-row">
            <MapPin size={17} />
            <span>{profile.city}</span>
          </div>

          <div className="preference-row">
            <Leaf size={17} />
            <span>{profile.diet}</span>
          </div>

          <div className="preference-row">
            <Wallet size={17} />
            <span>{money(profile.budget)} budget</span>
          </div>

          <div className="preference-row">
            <ShieldCheck size={17} />

            <span>
              {profile.allergens.length
                ? profile.allergens.join(", ")
                : "No allergens specified"}
            </span>
          </div>
        </section>

        <div className="sidebar-footer">
          <div className="service-status">
            <span className={connected ? "status-dot" : "status-dot offline"} />

            {connected ? "Genie online" : "Backend offline"}
          </div>

          <div className="profile-card">
            <div className="avatar">
              <UserRound size={20} />
            </div>

            <div>
              <strong>{profile.name}</strong>

              <small>{profile.email}</small>
            </div>

            <button
              title="Sign out"
              aria-label="Sign out"
              className="icon-button"
              disabled={busy || cartBusy}
              onClick={logout}
            >
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </aside>

      {/* MAIN CONTENT */}

      <main className="workspace">
        <header className="workspace-header">
          <div>
            <h1>
              {view === "chat" ? "Your personal food assistant" : "My orders"}
            </h1>

            <p>
              <MapPin size={14} />
              {profile.city}, India
            </p>
          </div>

          <div className="header-status">
            <Sparkles size={15} />
            Genie AI
          </div>
        </header>

        {error && (
          <div className="error-box workspace-error">
            <CircleAlert size={18} />

            {error}

            <button onClick={() => setError("")} className="text-button">
              Dismiss
            </button>
          </div>
        )}

        {view === "chat" ? (
          <>
            <section className="conversation">
              {messages.length === 0 && !busy && (
                <div className="welcome">
                  <div className="welcome-icon">
                    <Sparkles size={34} />
                  </div>

                  <h2>What are you craving today?</h2>

                  <p>
                    Tell me what you want to eat. I'll help you find something
                    that fits your preferences.
                  </p>

                  <div className="suggestion-grid">
                    {SUGGESTIONS.map((item) => (
                      <button
                        className="suggestion-card"
                        key={item.title}
                        onClick={() => sendMessage(item.message)}
                        disabled={busy || cartBusy}
                      >
                        <span>{item.icon}</span>

                        <strong>{item.title}</strong>

                        <ArrowRight size={18} />
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((message, index) => (
                <div className={`message ${message.role}`} key={index}>
                  <div className="message-avatar">
                    {message.role === "assistant" ? (
                      <Sparkles size={18} />
                    ) : (
                      <UserRound size={18} />
                    )}
                  </div>

                  <div className="message-content">
                    <div className="message-author">
                      {message.role === "assistant" ? "Twiggy Genie" : "You"}
                    </div>

                    {message.tools && <ToolTrace tools={message.tools} />}

                    <div className="message-text">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {message.content}
                      </ReactMarkdown>
                    </div>
                  </div>
                </div>
              ))}

              {busy && (
                <div className="message assistant">
                  <div className="message-avatar">
                    <Sparkles size={18} />
                  </div>

                  <div className="message-content">
                    <div className="message-author">Twiggy Genie</div>

                    <ToolTrace tools={activeTools} />

                    <div className="thinking">
                      <LoaderCircle size={18} className="spin" />
                      Working on your request...
                    </div>
                  </div>
                </div>
              )}

              <div ref={bottomRef} />
            </section>

            {/* CHAT INPUT */}

            <section className="composer-section">
              {pending && !busy && (
                <div className="confirmation-bar">
                  <div>
                    <strong>Ready to confirm?</strong>

                    <small>
                      {preview
                        ? `${money(preview.total)} · ${preview.eta_minutes} min`
                        : "Review the latest order preview."}
                    </small>
                  </div>

                  <button
                    className="secondary-button"
                    onClick={() => sendMessage("no")}
                    disabled={cartBusy}
                  >
                    Not now
                  </button>

                  <button
                    className="primary-button compact-button"
                    onClick={() => sendMessage("yes")}
                    disabled={cartBusy}
                  >
                    Confirm order
                  </button>
                </div>
              )}

              <form
                className="composer"
                onSubmit={(event) => {
                  event.preventDefault();

                  void sendMessage(input);
                }}
              >
                <input
                  value={input}
                  disabled={busy || cartBusy}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask Genie what you'd like to eat..."
                  maxLength={2000}
                />

                <button
                  type="submit"
                  className="send-button"
                  disabled={!input.trim() || busy || cartBusy}
                  aria-label="Send message"
                >
                  {busy ? (
                    <LoaderCircle size={20} className="spin" />
                  ) : (
                    <Send size={20} />
                  )}
                </button>
              </form>

              <p className="composer-note">
                <ShieldCheck size={13} />
                Orders require your confirmation. All deliveries are simulated.
              </p>
            </section>
          </>
        ) : (
          /* ORDER TRACKING */

          <section className="orders-page">
            {orders.length === 0 && (
              <div className="empty-state">
                <Package size={44} />

                <h2>No orders yet</h2>

                <p>Your placed orders will appear here.</p>
              </div>
            )}

            {orders.map((order) => (
              <article className="order-card" key={order.order_id}>
                <div className="order-heading">
                  <div>
                    <strong>Order #{order.order_id.slice(0, 8)}</strong>

                    <small>{new Date(order.created_at).toLocaleString()}</small>
                  </div>

                  <span className="order-status">
                    {order.status.replaceAll("_", " ")}
                  </span>
                </div>

                {order.items.map((item) => (
                  <div className="order-item" key={item.dish_id}>
                    <span>
                      {item.quantity} x {item.name}
                    </span>

                    <strong>{money(item.line_total)}</strong>
                  </div>
                ))}

                {order.status !== "CANCELLED" && (
                  <div className="tracking-stages">
                    {ORDER_STAGES.map((stage, index) => (
                      <div
                        key={stage}
                        className={
                          index <= ORDER_STAGES.indexOf(order.status)
                            ? "tracking-stage completed"
                            : "tracking-stage"
                        }
                      >
                        <span>
                          {index <= ORDER_STAGES.indexOf(order.status) ? (
                            <CheckCircle2 size={17} />
                          ) : (
                            index + 1
                          )}
                        </span>

                        <small>{stage.replaceAll("_", " ")}</small>
                      </div>
                    ))}
                  </div>
                )}

                <div className="order-footer">
                  <strong>{money(order.total)}</strong>

                  <span>
                    <Clock3 size={15} />
                    {order.eta_minutes} min
                  </span>

                  {["PLACED", "ACCEPTED"].includes(order.status) && (
                    <button
                      className="secondary-button danger-button"
                      onClick={() => cancelOrder(order.order_id)}
                    >
                      Cancel order
                    </button>
                  )}
                </div>
              </article>
            ))}
          </section>
        )}
      </main>

      {/* LIVE SHOPPING CART */}

      <aside className="cart-panel">
        <div className="cart-heading">
          <div>
            <ShoppingBag size={23} />
            <h2>Your cart</h2>
          </div>

          <span className="item-count">
            {cart?.items.reduce((total, item) => total + item.quantity, 0) || 0}
          </span>
        </div>

        {(!cart || cart.items.length === 0) && (
          <div className="empty-cart">
            <ShoppingBag size={45} />

            <h3>Your cart is empty</h3>

            <p>Ask Genie to find something tasty.</p>
          </div>
        )}

        <div className="cart-items">
          {cart?.items.map((item) => (
            <article className="cart-item" key={item.dish_id}>
              <div className="food-icon">
                {item.veg_type === "veg" ? (
                  <Leaf size={23} />
                ) : (
                  <ChefHat size={23} />
                )}
              </div>

              <div className="cart-item-details">
                <strong>{item.name}</strong>

                <small>{item.restaurant_name}</small>

                <strong>{money(item.line_total)}</strong>

                <div className="quantity-control">
                  <button
                    disabled={busy || cartBusy}
                    aria-label="Decrease quantity"
                    onClick={() =>
                      updateQuantity(item.dish_id, item.quantity - 1)
                    }
                  >
                    <Minus size={15} />
                  </button>

                  <span>{item.quantity}</span>

                  <button
                    disabled={busy || cartBusy}
                    aria-label="Increase quantity"
                    onClick={() =>
                      updateQuantity(item.dish_id, item.quantity + 1)
                    }
                  >
                    <Plus size={15} />
                  </button>

                  <button
                    className="remove-button"
                    disabled={busy || cartBusy}
                    aria-label="Remove item"
                    onClick={() => updateQuantity(item.dish_id, 0)}
                  >
                    <Trash2 size={15} />
                  </button>
                </div>
              </div>
            </article>
          ))}
        </div>

        <div className="cart-summary">
          <div className="budget-heading">
            <Wallet size={18} />

            <strong>Budget tracker</strong>
          </div>

          <div className="summary-row">
            <span>Budget</span>

            <strong>{money(cart?.budget ?? profile.budget)}</strong>
          </div>

          <div className="summary-row">
            <span>Used</span>

            <strong>{money(cart?.total || 0)}</strong>
          </div>

          <div className="budget-progress">
            <div
              style={{
                width: `${Math.min(
                  100,
                  ((cart?.total || 0) / Math.max(profile.budget, 1)) * 100,
                )}%`,
              }}
            />
          </div>

          <div className="summary-row remaining">
            <span>Remaining budget</span>

            <strong>{money(cart?.budget_remaining ?? profile.budget)}</strong>
          </div>

          <div className="cart-total">
            <span>Total</span>

            <strong>{money(cart?.total || 0)}</strong>
          </div>

          <button
            className="primary-button"
            disabled={busy || cartBusy || !cart?.items.length}
            onClick={() => sendMessage("Preview my current order")}
          >
            Review order
            <ArrowRight size={18} />
          </button>

          <p className="cart-safety-note">
            <ShieldCheck size={16} />
            Dietary filters use the demo catalogue. Actual allergen safety is
            not verified.
          </p>
        </div>
      </aside>
    </div>
  );
}

export default App;

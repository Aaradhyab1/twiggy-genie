export type Diet = "veg" | "jain" | "eggetarian" | "nonveg";
export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export type Profile = {
  diet: Diet;
  allergens: string[];
  city: string;
  address: string;
  lat: number | null;
  lng: number | null;
  budget: number | null;
};

export type User = Profile & { id: string; email: string | null };

export type Cart = {
  restaurant: { id: string; name: string; rating: number } | null;
  items: {
    dish_id: string;
    name: string;
    quantity: number;
    price: number;
    line_total: number;
    spice_level: number;
  }[];
  total: number;
  eta_minutes: number | null;
  order_limit: number | null;
  problems: string[];
};

export type Preview = {
  confirmation_id: string;
  cart: Cart;
  address: string;
  ask_again_because: string[];
};

export type Order = {
  id: string;
  status: OrderStatus;
  can_cancel: boolean;
  restaurant_name: string;
  items: { dish_id: string; name: string; quantity: number; price: number }[];
  total: number;
  address: string;
  placed_at: string;
  eta_minutes: number;
  timeline: { status: OrderStatus; at: string }[];
};

export type Dish = {
  id: string;
  name: string;
  veg_type: "veg" | "egg" | "nonveg";
  spice_level: number;
  price: number;
  rating: number;
  eta_minutes: number;
};

export type SuggestedDish = Dish & { restaurant_id: string; restaurant_name: string };

export type Suggestions = {
  title: string;
  weather: { celsius: number; raining: boolean } | null;
  usual: SuggestedDish | null;
  dishes: SuggestedDish[];
};

// `exact` is false when nothing fitted and these only come close.
export type Picks = { exact: boolean; dishes: SuggestedDish[] };

export type SearchResults = {
  restaurants: { name: string; top_dishes: Dish[] }[];
  closest_dishes: (Dish & { restaurant_name: string })[];
};

// `ok` and `result` are missing while the tool is still running.
export type ToolCall = {
  id: string;
  name: string;
  arguments: string;
  ok?: boolean;
  result?: unknown;
};

export type Message = { role: "user" | "assistant"; text: string; tools: ToolCall[] };

export type ChatEvent =
  | { type: "text"; text: string }
  | { type: "tool"; id: string; name: string; arguments: string }
  | { type: "tool_result"; id: string; ok: boolean; result: unknown }
  | { type: "error"; message: string }
  | { type: "usage" | "done" };

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

export const messageOf = (error: unknown) =>
  error instanceof ApiError ? error.message : "Twiggy can't be reached. Check your connection.";

export const rupees = (amount: number) => `₹${amount.toLocaleString("en-IN")}`;

async function send(method: string, path: string, body?: unknown): Promise<Response> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.ok) return response;

  // A string from our own code, or a list when a field is invalid.
  const detail = (await response.json().catch(() => null))?.detail;
  const text = Array.isArray(detail)
    ? `${detail[0].loc.at(-1)}: ${detail[0].msg.replace("Value error, ", "")}`
    : detail;
  throw new ApiError(text ?? "Something went wrong. Try again.", response.status);
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await send(method, path, body);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const api = {
  signUp: (email: string, password: string, profile: Profile) =>
    request<User>("POST", "/signup", { email, password, profile }),
  logIn: (email: string, password: string) => request<User>("POST", "/login", { email, password }),
  logOut: () => request<void>("POST", "/logout"),
  profile: () => request<User>("GET", "/profile"),
  saveProfile: (profile: Profile) => request<User>("PUT", "/profile", profile),
  createToken: () => request<{ token: string }>("POST", "/tokens"),

  cart: () => request<Cart>("GET", "/cart"),
  cuisines: () => request<string[]>("GET", "/cuisines"),
  suggestions: () => request<Suggestions>("GET", "/suggestions"),
  pickDishes: (choices: Record<string, string>) =>
    request<Picks>("GET", `/dishes?${new URLSearchParams(choices)}`),
  surprise: () => request<SuggestedDish | null>("GET", "/dishes/surprise"),
  addToCart: (dish_id: string, replace_cart: boolean) =>
    request<Cart>("POST", "/cart/items", { dish_id, replace_cart }),
  setQuantity: (dishId: string, quantity: number, order_limit?: number) =>
    request<Cart>("PATCH", `/cart/items/${dishId}`, { quantity, order_limit }),
  preview: () => request<Preview>("POST", "/orders/preview"),
  placeOrder: (confirmation_id: string, confirmed_again: boolean) =>
    request<Order>("POST", "/orders", { confirmation_id, confirmed_again }),
  orders: () => request<Order[]>("GET", "/orders"),
  cancelOrder: (id: string) => request<Order>("POST", `/orders/${id}/cancel`),

  messages: () => request<Message[]>("GET", "/chat"),
  clearChat: () => request<void>("DELETE", "/chat"),
};

export async function* chat(message: string): AsyncGenerator<ChatEvent> {
  const response = await send("POST", "/chat", { message });
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) return;
    buffer += value;
    const events = buffer.split("\n\n");
    buffer = events.pop() ?? "";
    for (const event of events) yield JSON.parse(event.replace(/^data: /, ""));
  }
}

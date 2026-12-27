import { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiError,
  type Cart,
  type ChatEvent,
  messageOf,
  type Order,
  type Preview,
  rupees,
  type User,
} from "./api";
import { CartPanel } from "./components/CartPanel";
import { Chat } from "./components/Chat";
import { ConnectAssistant } from "./components/ConnectAssistant";
import { Dialog } from "./components/Dialog";
import { GenieFace } from "./components/Genie";
import { JoinGroup } from "./components/Group";
import { Icon } from "./components/Icon";
import { OrderCard } from "./components/OrderCard";
import { EditProfile } from "./components/ProfileForm";
import { SignIn } from "./components/SignIn";

export default function App() {
  const code = new URLSearchParams(window.location.search).get("join");
  return code ? <JoinGroup code={code} /> : <Twiggy />;
}

function Twiggy() {
  // undefined until we know whether someone is logged in.
  const [user, setUser] = useState<User | null>();
  const [error, setError] = useState("");

  useEffect(() => {
    api.profile().then(setUser, (problem) => {
      if (problem instanceof ApiError && problem.status === 401) setUser(null);
      else setError(messageOf(problem));
    });
  }, []);

  if (error) return <p className="error page-message">{error}</p>;
  if (user === undefined) return <p className="page-message">Loading…</p>;
  if (user === null) return <SignIn onSignedIn={setUser} />;
  return <Home key={user.id} user={user} onUser={setUser} />;
}

function Home({ user, onUser }: { user: User; onUser: (user: User | null) => void }) {
  const [cart, setCart] = useState<Cart>();
  const [order, setOrder] = useState<Order>();
  const [open, setOpen] = useState<"profile" | "connect">();
  // On a phone, the chat and the cart take turns.
  const [showCart, setShowCart] = useState(false);

  const refreshCart = useCallback(() => {
    // Keeps an unchanged cart as it is, because a new one closes an open preview.
    const show = (latest: Cart) =>
      setCart((shown) => (JSON.stringify(shown) === JSON.stringify(latest) ? shown : latest));
    api.cart().then(show, (problem) => {
      if (problem instanceof ApiError && problem.status === 401) onUser(null);
    });
  }, [onUser]);

  useEffect(() => {
    refreshCart();
    api.orders().then(([latest]) => setOrder(latest), () => {});
    // Another assistant may have changed the cart in the meantime.
    window.addEventListener("focus", refreshCart);
    return () => window.removeEventListener("focus", refreshCart);
  }, [refreshCart]);

  function follow(event: ChatEvent, tool?: string) {
    if (event.type !== "tool_result" || !event.ok) return;
    if (tool === "add_to_cart" || tool === "update_cart" || tool === "view_cart") {
      setCart(event.result as Cart);
    } else if (tool === "preview_order") {
      setCart((event.result as Preview).cart);
    } else if (tool === "place_order" || tool === "cancel_order") {
      setOrder(event.result as Order);
      refreshCart();
    }
  }

  async function logOut() {
    await api.logOut();
    onUser(null);
  }

  const count = cart?.items.reduce((sum, item) => sum + item.quantity, 0) ?? 0;
  const tracking = order && order.status !== "DELIVERED" && order.status !== "CANCELLED";
  return (
    <div className={showCart ? "app show-cart" : "app"}>
      <header>
        <h1>
          <GenieFace />
          Twiggy Genie
        </h1>
        <nav>
          <button aria-label="Profile" onClick={() => setOpen("profile")}>
            <Icon name="person" />
            <span>Profile</span>
          </button>
          <button aria-label="Connect" onClick={() => setOpen("connect")}>
            <Icon name="plug" />
            <span>Connect</span>
          </button>
          <button aria-label="Log out" onClick={logOut}>
            <Icon name="leave" />
            <span>Log out</span>
          </button>
        </nav>
      </header>

      <main>
        <Chat
          user={user}
          cart={cart}
          onCart={setCart}
          onEvent={follow}
          onEditProfile={() => setOpen("profile")}
        />
        <aside>
          {cart && (
            <CartPanel
              cart={cart}
              onCart={setCart}
              onOrder={(placed) => {
                setOrder(placed);
                refreshCart();
              }}
            />
          )}
          {order && <OrderCard key={order.id} order={order} onChange={setOrder} />}
        </aside>
      </main>

      {(showCart || count > 0 || order) && (
        <button className="cart-bar" onClick={() => setShowCart(!showCart)}>
          {showCart ? (
            "Back to Genie"
          ) : count > 0 ? (
            <>
              <Icon name="cart" />
              View cart, {count} {count === 1 ? "item" : "items"}
              <span className="price">{rupees(cart!.total)}</span>
            </>
          ) : (
            <>
              <Icon name="scooter" />
              {tracking ? "Track your order" : "See your last order"}
            </>
          )}
        </button>
      )}

      {open === "profile" && (
        <Dialog title="Your profile" onClose={() => setOpen(undefined)}>
          <EditProfile
            user={user}
            onSaved={(saved) => {
              onUser(saved);
              setOpen(undefined);
              refreshCart();
            }}
          />
        </Dialog>
      )}
      {open === "connect" && (
        <Dialog title="Connect another assistant" onClose={() => setOpen(undefined)}>
          <ConnectAssistant />
        </Dialog>
      )}
    </div>
  );
}

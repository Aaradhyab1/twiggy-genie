import { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiError,
  type Cart,
  type ChatEvent,
  messageOf,
  type Order,
  type Preview,
  type User,
} from "./api";
import { CartPanel } from "./components/CartPanel";
import { Chat } from "./components/Chat";
import { ConnectAssistant } from "./components/ConnectAssistant";
import { Dialog } from "./components/Dialog";
import { OrderCard } from "./components/OrderCard";
import { EditProfile } from "./components/ProfileForm";
import { SignIn } from "./components/SignIn";

export default function App() {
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
    api.cart().then(setCart, (problem) => {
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
  return (
    <div className={showCart ? "app show-cart" : "app"}>
      <header>
        <h1>Twiggy Genie</h1>
        <nav>
          <button className="cart-toggle" onClick={() => setShowCart(!showCart)}>
            {showCart ? "Back" : `Cart (${count})`}
          </button>
          <button onClick={() => setOpen("profile")}>Profile</button>
          <button onClick={() => setOpen("connect")}>Connect</button>
          <button onClick={logOut}>Log out</button>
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
          {order && <OrderCard order={order} onChange={setOrder} />}
        </aside>
      </main>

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

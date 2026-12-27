import { useEffect, useRef, useState } from "react";
import { api, type Cart, messageOf, type Order, type Preview, rupees } from "../api";
import { EmptyThali } from "./Genie";
import { ShareCart } from "./Group";
import { Icon } from "./Icon";
import { Plate, toneOf } from "./Plate";

type Props = {
  cart: Cart;
  onCart: (cart: Cart) => void;
  onOrder: (order: Order) => void;
};

export function CartPanel({ cart, onCart, onOrder }: Props) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [asking, setAsking] = useState(false);
  const [overLimit, setOverLimit] = useState<{ dishId: string; quantity: number; total: number }>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const review = useRef<HTMLDivElement>(null);

  // A full cart can push the last step out of sight.
  useEffect(() => {
    if (preview) review.current?.scrollIntoView({ block: "nearest" });
  }, [preview, asking]);

  // A preview only covers the cart it was made for.
  useEffect(() => {
    setPreview(null);
    setAsking(false);
    setOverLimit(undefined);
    setError("");
  }, [cart]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await action();
    } catch (problem) {
      setError(messageOf(problem));
    } finally {
      setBusy(false);
    }
  }

  function changeQuantity(item: Cart["items"][number], quantity: number) {
    const total = cart.total + (quantity - item.quantity) * item.price;
    if (quantity > item.quantity && cart.order_limit && total > cart.order_limit) {
      setOverLimit({ dishId: item.dish_id, quantity, total });
      return;
    }
    run(async () => onCart(await api.setQuantity(item.dish_id, quantity)));
  }

  function confirm(preview: Preview) {
    if (preview.ask_again_because.length && !asking) {
      setAsking(true);
      return;
    }
    run(async () => onOrder(await api.placeOrder(preview.confirmation_id, asking)));
  }

  if (!cart.items.length) {
    return (
      <section className="panel empty">
        <EmptyThali />
        <h2>Your thali is empty</h2>
        <p className="hint">Tap a dish or ask Genie for one. Nothing is ordered until you say yes.</p>
      </section>
    );
  }

  return (
    <section className="panel cart" aria-busy={busy}>
      <header>
        <h2>Your cart</h2>
        <p>
          {cart.restaurant?.name}
          {cart.eta_minutes !== null && (
            <span className="time">
              <Icon name="clock" />
              {cart.eta_minutes} min
            </span>
          )}
        </p>
      </header>
      <ul className="lines">
        {cart.items.map((item) => (
          <li key={item.dish_id}>
            <span className={`thumb ${toneOf(item.name)}`}>
              <Plate dish={item.name} />
            </span>
            <span className="name">{item.name}</span>
            <span className="price">{rupees(item.line_total)}</span>
            <span className="quantity">
              <button
                aria-label={`One less ${item.name}`}
                disabled={busy}
                onClick={() => changeQuantity(item, item.quantity - 1)}
              >
                <Icon name="minus" />
              </button>
              <span aria-live="polite">{item.quantity}</span>
              <button
                aria-label={`One more ${item.name}`}
                disabled={busy}
                onClick={() => changeQuantity(item, item.quantity + 1)}
              >
                <Icon name="plus" />
              </button>
            </span>
          </li>
        ))}
      </ul>
      <p className="total">
        <span>Total</span>
        <span className="price">{rupees(cart.total)}</span>
      </p>
      <ShareCart cart={cart} onCart={onCart} />
      {cart.order_limit && <p className="hint">Your limit for this order: {rupees(cart.order_limit)}</p>}

      {overLimit && (
        <div className="notice" role="alert">
          <p>That makes it {rupees(overLimit.total)}, over your limit.</p>
          <button
            disabled={busy}
            onClick={() =>
              run(async () =>
                onCart(await api.setQuantity(overLimit.dishId, overLimit.quantity, overLimit.total)),
              )
            }
          >
            Raise the limit to {rupees(overLimit.total)}
          </button>
        </div>
      )}
      {cart.problems.map((problem) => (
        <p key={problem} className="error">
          {problem}
        </p>
      ))}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      {!preview && (
        <button
          className="primary"
          disabled={busy || cart.problems.length > 0}
          onClick={() => run(async () => setPreview(await api.preview()))}
        >
          Review order
        </button>
      )}
      {preview && (
        <div className="notice" role="status" ref={review}>
          <p>
            Delivering to <strong>{preview.address}</strong>
          </p>
          {asking && <p>{preview.ask_again_because.join(" ")} Order it anyway?</p>}
          <div className="actions">
            <button className="primary" disabled={busy} onClick={() => confirm(preview)}>
              {asking ? "Yes, order it" : `Place order for ${rupees(preview.cart.total)}`}
            </button>
            <button
              disabled={busy}
              onClick={() => {
                setPreview(null);
                setAsking(false);
              }}
            >
              Not yet
            </button>
          </div>
        </div>
      )}
    </section>
  );
}

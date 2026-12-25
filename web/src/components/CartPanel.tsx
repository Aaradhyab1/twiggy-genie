import { useEffect, useState } from "react";
import { api, type Cart, messageOf, type Order, type Preview, rupees } from "../api";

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
      <section className="panel">
        <h2>Cart</h2>
        <p className="hint">Nothing here yet. Ask Genie for something you like.</p>
      </section>
    );
  }

  return (
    <section className="panel" aria-busy={busy}>
      <h2>Cart</h2>
      <p>
        {cart.restaurant?.name}
        {cart.eta_minutes !== null && <> · about {cart.eta_minutes} min</>}
      </p>
      <ul className="lines">
        {cart.items.map((item) => (
          <li key={item.dish_id}>
            <span>{item.name}</span>
            <span className="price">{rupees(item.line_total)}</span>
            <span className="quantity">
              <button
                aria-label={`One less ${item.name}`}
                disabled={busy}
                onClick={() => changeQuantity(item, item.quantity - 1)}
              >
                −
              </button>
              {item.quantity}
              <button
                aria-label={`One more ${item.name}`}
                disabled={busy}
                onClick={() => changeQuantity(item, item.quantity + 1)}
              >
                +
              </button>
            </span>
          </li>
        ))}
      </ul>
      <p className="total">
        <span>Total</span>
        <span className="price">{rupees(cart.total)}</span>
      </p>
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
        <div className="notice" role="status">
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

import { useEffect, useState } from "react";
import { api, messageOf, type Order, type OrderStatus, rupees } from "../api";

const STEPS: [OrderStatus, string][] = [
  ["PLACED", "Placed"],
  ["ACCEPTED", "Accepted by the restaurant"],
  ["PREPARING", "Being cooked"],
  ["OUT_FOR_DELIVERY", "Out for delivery"],
  ["DELIVERED", "Delivered"],
];

const isFinished = (order: Order) => order.status === "DELIVERED" || order.status === "CANCELLED";

export function OrderCard({ order, onChange }: { order: Order; onChange: (order: Order) => void }) {
  const [error, setError] = useState("");
  const finished = isFinished(order);

  useEffect(() => {
    if (finished) return;
    // Reconnects by itself, so it has to be closed once the order is finished.
    const updates = new EventSource(`/api/orders/${order.id}/events`);
    updates.onmessage = (event) => {
      const latest: Order = JSON.parse(event.data);
      if (isFinished(latest)) updates.close();
      onChange(latest);
    };
    return () => updates.close();
  }, [order.id, finished, onChange]);

  async function cancel() {
    try {
      onChange(await api.cancelOrder(order.id));
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  const reached = STEPS.findIndex(([status]) => status === order.status);
  return (
    <section className="panel">
      <h2>Order {order.id}</h2>
      <p>
        {order.items.map((item) => `${item.quantity} × ${item.name}`).join(", ")} from{" "}
        {order.restaurant_name} · {rupees(order.total)}
      </p>
      {order.status === "CANCELLED" ? (
        <p role="status">Cancelled.</p>
      ) : (
        <ol className="steps">
          {STEPS.map(([status, label], index) => (
            <li
              key={status}
              className={index <= reached ? "reached" : undefined}
              aria-current={index === reached ? "step" : undefined}
            >
              {label}
            </li>
          ))}
        </ol>
      )}
      {order.can_cancel && <button onClick={cancel}>Cancel order</button>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

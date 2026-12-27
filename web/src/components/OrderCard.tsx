import { useEffect, useState } from "react";
import { api, messageOf, type Order, type OrderStatus, rupees } from "../api";
import { Icon, type IconName } from "./Icon";

const STEPS: [OrderStatus, string, IconName][] = [
  ["PLACED", "Order placed", "check"],
  ["ACCEPTED", "Restaurant accepted", "menu"],
  ["PREPARING", "Being cooked", "pot"],
  ["OUT_FOR_DELIVERY", "Out for delivery", "scooter"],
  ["DELIVERED", "Delivered", "home"],
];

const clock = (at: string) =>
  new Date(at).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit" });

/** Rides along the road, timed to arrive when the order does. */
function Rider({ order }: { order: Order }) {
  const [timing] = useState(() => {
    if (order.status !== "OUT_FOR_DELIVERY") return;
    const at = (status: OrderStatus) =>
      Date.parse(order.timeline.find((step) => step.status === status)!.at);
    const left = at("OUT_FOR_DELIVERY");
    return {
      animationDuration: `${at("DELIVERED") - left}ms`,
      animationDelay: `${left - Date.now()}ms`,
    };
  });
  return (
    <span className={`rider ${order.status.toLowerCase()}`} style={timing}>
      <Icon name="scooter" />
    </span>
  );
}

function Road({ order }: { order: Order }) {
  if (order.status === "DELIVERED") {
    return (
      <div className="road arrived" aria-hidden="true">
        <Icon name="pot" />
        <span className="track" />
        <Icon name="check" />
      </div>
    );
  }
  return (
    <div className="road" aria-hidden="true">
      <Icon name="pot" />
      <span className="track">
        <Rider key={order.status} order={order} />
      </span>
      <Icon name="home" />
    </div>
  );
}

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
    <section className={`panel order ${finished ? "finished" : ""}`}>
      <header>
        <p>Order {order.id}</p>
        <h2 role="status">{order.status === "CANCELLED" ? "Cancelled" : STEPS[reached][1]}</h2>
        {order.status !== "CANCELLED" && <Road order={order} />}
      </header>
      <p>
        {order.items.map((item) => `${item.quantity} × ${item.name}`).join(", ")} from{" "}
        {order.restaurant_name}
        <strong className="price"> {rupees(order.total)}</strong>
      </p>
      {!finished && (
        <ol className="steps">
          {STEPS.map(([status, label, icon], index) => (
            <li
              key={status}
              className={index <= reached ? "reached" : undefined}
              aria-current={index === reached ? "step" : undefined}
            >
              <Icon name={icon} />
              {label}
              {index <= reached && (
                <time>
                  {clock(order.timeline.find((step) => step.status === status)?.at ?? order.placed_at)}
                </time>
              )}
            </li>
          ))}
        </ol>
      )}
      {!finished && (
        <p className="hint">Demo orders move faster than the {order.eta_minutes} min estimate.</p>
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

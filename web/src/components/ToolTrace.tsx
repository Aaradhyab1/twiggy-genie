import type { ToolCall } from "../api";

const LABELS: Record<string, string> = {
  search_restaurants: "Searched for food",
  get_menu: "Read a menu",
  add_to_cart: "Added to the cart",
  update_cart: "Changed the cart",
  view_cart: "Looked at the cart",
  preview_order: "Prepared the order",
  place_order: "Placed the order",
  track_order: "Checked the order",
  cancel_order: "Cancelled the order",
};

function pretty(value: string) {
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}

export function ToolTrace({ call }: { call: ToolCall }) {
  const running = call.ok === undefined;
  return (
    <details className="tool">
      <summary>
        <span className={running ? "running" : call.ok ? "ok" : "refused"}>
          {running ? "Working" : call.ok ? (LABELS[call.name] ?? "Used a tool") : "Refused"}
        </span>
        <code>{call.name}</code>
      </summary>
      <h3>Asked for</h3>
      <pre>{pretty(call.arguments)}</pre>
      {!running && (
        <>
          <h3>Got back</h3>
          <pre>
            {typeof call.result === "string" ? call.result : JSON.stringify(call.result, null, 2)}
          </pre>
        </>
      )}
    </details>
  );
}

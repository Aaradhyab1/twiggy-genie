import type { ToolCall } from "../api";
import { Icon, type IconName } from "./Icon";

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

const ICONS: Record<string, IconName> = {
  search_restaurants: "search",
  get_menu: "menu",
  add_to_cart: "plus",
  update_cart: "pencil",
  view_cart: "cart",
  preview_order: "check",
  place_order: "check",
  track_order: "scooter",
  cancel_order: "cross",
};

/** What the tool was asked for on one line, such as "query: dosa, max price: 300". */
function inShort(call: ToolCall) {
  if (call.ok === false && typeof call.result === "string") return call.result;
  try {
    return Object.entries(JSON.parse(call.arguments) as Record<string, unknown>)
      .filter(([name]) => !name.endsWith("_id"))
      .map(([name, value]) => `${name.replaceAll("_", " ")}: ${[value].flat().join(", ")}`)
      .join(" · ");
  } catch {
    return "";
  }
}

function pretty(value: string) {
  try {
    return JSON.stringify(JSON.parse(value), null, 2);
  } catch {
    return value;
  }
}

export function ToolTrace({ call }: { call: ToolCall }) {
  const running = call.ok === undefined;
  const state = running ? "running" : call.ok ? "ok" : "refused";
  const short = inShort(call);
  return (
    <details className={`tool ${state}`}>
      <summary>
        <Icon name={state === "refused" ? "cross" : (ICONS[call.name] ?? "check")} />
        <span className="what">
          <strong>
            {running ? "Working" : call.ok ? (LABELS[call.name] ?? "Used a tool") : "Refused"}
          </strong>
          <code>{call.name}</code>
          {short && <span className="short">{short}</span>}
        </span>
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

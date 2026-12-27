import { type FormEvent, useCallback, useEffect, useState } from "react";
import { api, type Cart, type Diet, type Dish, rupees } from "../api";
import { DishCard, groupVersions } from "./DishCards";
import { GenieFace } from "./Genie";
import { ALLERGENS, DIETS } from "./ProfileForm";

type Addition = { friend: string; name: string; quantity: number };
type Link = { code: string; additions: Addition[] };
type Group = {
  restaurant_name: string;
  items: { name: string; quantity: number }[];
  additions: Addition[];
  total: number;
  dishes: Dish[];
};

const REFRESH_MS = 5000;

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/group${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const answer = await response.json();
  if (response.ok) return answer;
  throw new Error(
    typeof answer.detail === "string" ? answer.detail : "Something went wrong. Try again.",
  );
}

const textOf = (error: unknown) =>
  error instanceof Error && !(error instanceof TypeError)
    ? error.message
    : "Twiggy can't be reached. Check your connection.";

function Additions({ additions }: { additions: Addition[] }) {
  if (!additions.length) return <p className="hint">No friends have added anything yet.</p>;
  return (
    <ul>
      {additions.map(({ friend, name, quantity }, index) => (
        <li key={index}>
          <strong>{friend}</strong> added {quantity} × {name}
        </li>
      ))}
    </ul>
  );
}

/** For the cart's owner: makes the link and shows who added what. */
export function ShareCart({ cart, onCart }: { cart: Cart; onCart: (cart: Cart) => void }) {
  const [link, setLink] = useState<Link | null>(null);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");
  const open = !!link;

  useEffect(() => {
    call<Link | null>("GET", "").then(setLink, () => {});
  }, []);

  useEffect(() => {
    if (!open) return;
    const timer = setInterval(async () => {
      try {
        const [latest, theirs] = await Promise.all([call<Link | null>("GET", ""), api.cart()]);
        setLink(latest);
        // The same cart again would close a preview that's open.
        if (JSON.stringify(theirs) !== JSON.stringify(cart)) onCart(theirs);
      } catch {
        // The next try may work.
      }
    }, REFRESH_MS);
    return () => clearInterval(timer);
  }, [open, cart, onCart]);

  async function run(action: () => Promise<void>) {
    setError("");
    try {
      await action();
    } catch (problem) {
      setError(textOf(problem));
    }
  }

  const address = link && `${window.location.origin}/?join=${link.code}`;
  return (
    <div className="share">
      {!address && (
        <button onClick={() => run(async () => setLink(await call<Link>("POST", "")))}>
          Order with friends
        </button>
      )}
      {address && (
        <>
          <p className="hint">
            Friends can add dishes with this link, without an account. Only you can place the order.
            It closes after 3 hours, or when you order.
          </p>
          <span className="copy">
            <input readOnly aria-label="Link for friends" value={address} />
            <button
              onClick={() =>
                run(async () => {
                  await navigator.clipboard.writeText(address);
                  setCopied(true);
                })
              }
            >
              {copied ? "Copied" : "Copy"}
            </button>
          </span>
          <Additions additions={link.additions} />
          <button
            className="link"
            onClick={() =>
              run(async () => {
                await call("DELETE", "");
                setLink(null);
                setCopied(false);
              })
            }
          >
            Close the link
          </button>
        </>
      )}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}

/** For friends who open the link. They don't need an account. */
export function JoinGroup({ code }: { code: string }) {
  const [typed, setTyped] = useState("");
  const [friend, setFriend] = useState("");
  const [diet, setDiet] = useState<Diet>("nonveg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [group, setGroup] = useState<Group>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = `/${encodeURIComponent(code)}`;

  const load = useCallback(async () => {
    const mine = new URLSearchParams([
      ["diet", diet],
      ...allergens.map((allergen) => ["allergens", allergen]),
    ]);
    try {
      setGroup(await call<Group>("GET", `${path}?${mine}`));
      setError("");
    } catch (problem) {
      setGroup(undefined);
      setError(textOf(problem));
    }
  }, [path, diet, allergens]);

  useEffect(() => {
    if (!friend) return;
    load();
    const timer = setInterval(load, REFRESH_MS);
    return () => clearInterval(timer);
  }, [friend, load]);

  async function add(dish: Dish) {
    setBusy(true);
    try {
      const item = { friend, dish_id: dish.id, quantity: 1, diet, allergens };
      setGroup(await call<Group>("POST", `${path}/items`, item));
      setError("");
    } catch (problem) {
      setError(textOf(problem));
    } finally {
      setBusy(false);
    }
  }

  function start(event: FormEvent) {
    event.preventDefault();
    setFriend(typed.trim());
  }

  const problem = error && (
    <p className="error" role="alert">
      {error}
    </p>
  );

  if (!friend) {
    return (
      <main className="join">
        <header>
          <GenieFace />
          <h1>Add your dish to the group order</h1>
        </header>
        <form className="panel" onSubmit={start}>
          <label>
            Your name
            <input
              required
              pattern=".*\S.*"
              maxLength={40}
              value={typed}
              onChange={(event) => setTyped(event.target.value)}
            />
          </label>
          <label>
            What do you eat?
            <select value={diet} onChange={(event) => setDiet(event.target.value as Diet)}>
              {Object.entries(DIETS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <fieldset>
            <legend>Allergies</legend>
            <div className="choices">
              {Object.entries(ALLERGENS).map(([value, label]) => (
                <label key={value} className="choice">
                  <input
                    type="checkbox"
                    checked={allergens.includes(value)}
                    onChange={(event) =>
                      setAllergens(
                        event.target.checked
                          ? [...allergens, value]
                          : allergens.filter((allergen) => allergen !== value),
                      )
                    }
                  />
                  {label}
                </label>
              ))}
            </div>
          </fieldset>
          <button className="primary">See the menu</button>
        </form>
      </main>
    );
  }

  return (
    <main className="join">
      <header>
        <GenieFace />
        <h1>{group ? `Order from ${group.restaurant_name}` : "Group order"}</h1>
      </header>
      {problem}
      {group && (
        <>
          <section className="panel">
            <h2>In the cart</h2>
            <ul>
              {group.items.map(({ name, quantity }) => (
                <li key={name}>
                  {quantity} × {name}
                </li>
              ))}
            </ul>
            <p className="total">
              <span>Total</span>
              <span className="price">{rupees(group.total)}</span>
            </p>
            <Additions additions={group.additions} />
            <p className="hint">Your friend checks the cart and places the order.</p>
          </section>
          <section>
            <h2>Dishes that suit you and the group</h2>
            {!group.dishes.length && <p>Nothing on this menu suits everyone.</p>}
            <ul className="dishes grid">
              {groupVersions(
                group.dishes.map((dish) => ({ ...dish, restaurant: group.restaurant_name })),
              ).map((versions) => (
                <DishCard key={versions[0].id} versions={versions}>
                  {(dish) => (
                    <button disabled={busy} onClick={() => add(dish)}>
                      Add for {friend}
                    </button>
                  )}
                </DishCard>
              ))}
            </ul>
          </section>
        </>
      )}
    </main>
  );
}

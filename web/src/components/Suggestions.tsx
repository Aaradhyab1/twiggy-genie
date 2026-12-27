import { useEffect, useState } from "react";
import {
  api,
  type Cart,
  messageOf,
  type SuggestedDish,
  type Suggestions as Found,
} from "../api";
import { DishCard, groupVersions } from "./DishCards";
import { Icon } from "./Icon";

type CartProps = { cart: Cart | undefined; onCart: (cart: Cart) => void };

export function DishList({ dishes, cart, onCart }: CartProps & { dishes: SuggestedDish[] }) {
  const [error, setError] = useState("");

  async function add(dishId: string, replaceCart: boolean) {
    try {
      setError("");
      onCart(await api.addToCart(dishId, replaceCart));
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  return (
    <>
      <ul className="dishes grid">
        {groupVersions(dishes.map((dish) => ({ ...dish, restaurant: dish.restaurant_name }))).map(
          (versions) => (
            <DishCard key={versions[0].id} versions={versions}>
              {({ id }) => {
                // An order comes from one restaurant.
                const replaces =
                  !!cart?.restaurant && cart.restaurant.id !== versions[0].restaurant_id;
                const inCart = cart?.items.find((item) => item.dish_id === id)?.quantity;
                return (
                  <button className={inCart ? "add added" : "add"} onClick={() => add(id, replaces)}>
                    {!replaces && <Icon name="plus" />}
                    {replaces
                      ? "Empty the cart and add this"
                      : inCart
                        ? `Add another (${inCart} in cart)`
                        : "Add to cart"}
                  </button>
                );
              }}
            </DishCard>
          ),
        )}
      </ul>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </>
  );
}

export function Suggestions(cartProps: CartProps) {
  const [found, setFound] = useState<Found>();

  useEffect(() => {
    // The page is fine without these, so a failure isn't shown.
    api.suggestions().then(setFound, () => {});
  }, []);

  if (!found || !(found.usual || found.dishes.length)) return null;
  return (
    <section className="suggestions">
      {found.usual && (
        <div>
          <h3>Your usual from {found.usual.restaurant_name}?</h3>
          <DishList dishes={[found.usual]} {...cartProps} />
        </div>
      )}
      <div>
        <h3>{found.title}</h3>
        <DishList dishes={found.dishes} {...cartProps} />
      </div>
      {found.weather && (
        <p className="hint">
          Weather data by <a href="https://open-meteo.com/">Open-Meteo</a>
        </p>
      )}
    </section>
  );
}

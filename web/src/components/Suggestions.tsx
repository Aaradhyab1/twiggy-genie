import { useEffect, useState } from "react";
import {
  api,
  type Cart,
  messageOf,
  type SuggestedDish,
  type Suggestions as Found,
} from "../api";
import { DishCard } from "./DishCards";

type Props = { cart: Cart | undefined; onCart: (cart: Cart) => void };

export function Suggestions({ cart, onCart }: Props) {
  const [found, setFound] = useState<Found>();
  const [error, setError] = useState("");

  useEffect(() => {
    // The page is fine without these, so a failure isn't shown.
    api.suggestions().then(setFound, () => {});
  }, []);

  async function add(dish: SuggestedDish, replaceCart: boolean) {
    try {
      setError("");
      onCart(await api.addToCart(dish.id, replaceCart));
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  function card(dish: SuggestedDish) {
    // An order comes from one restaurant.
    const replaces = !!cart?.restaurant && cart.restaurant.id !== dish.restaurant_id;
    return (
      <DishCard key={dish.id} dish={{ ...dish, restaurant: dish.restaurant_name }}>
        <button onClick={() => add(dish, replaces)}>
          {replaces ? "Empty the cart and add this" : "Add to cart"}
        </button>
      </DishCard>
    );
  }

  if (!found || !(found.usual || found.dishes.length)) return null;
  return (
    <section className="suggestions">
      {found.usual && (
        <>
          <h2>Your usual from {found.usual.restaurant_name}?</h2>
          <ul className="dishes">{card(found.usual)}</ul>
        </>
      )}
      <h2>{found.title}</h2>
      <ul className="dishes">{found.dishes.map(card)}</ul>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {found.weather && (
        <p className="hint">
          Weather data by <a href="https://open-meteo.com/">Open-Meteo</a>
        </p>
      )}
    </section>
  );
}

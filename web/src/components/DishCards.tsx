import type { ReactNode } from "react";
import { type Dish, type Message, rupees, type SearchResults } from "../api";

const MOST_CARDS = 3;
const VEG_LABELS = { veg: "Vegetarian", egg: "Contains egg", nonveg: "Non-vegetarian" };

type Found = Dish & { restaurant: string };

/** The dishes from the last search that Genie's reply talks about. */
function mentionedDishes(message: Message): Found[] {
  const search = message.tools.findLast((tool) => tool.name === "search_restaurants" && tool.ok);
  if (!search) return [];
  const results = search.result as SearchResults;
  const found: Found[] = [
    ...results.restaurants.flatMap(({ name, top_dishes }) =>
      top_dishes.map((dish) => ({ ...dish, restaurant: name })),
    ),
    ...results.closest_dishes.map((dish) => ({ ...dish, restaurant: dish.restaurant_name })),
  ];
  const text = message.text.toLowerCase();
  // Replies often leave out the size, as in "Masala Dosa" for "Masala Dosa (Large)".
  const named = found.filter((dish) =>
    text.includes(dish.name.replace(/\s*\(.*\)$/, "").toLowerCase()),
  );
  const exact = named.filter((dish) => text.includes(dish.restaurant.toLowerCase()));
  return (exact.length ? exact : named).slice(0, MOST_CARDS);
}

export function DishCard({ dish, children }: { dish: Found; children?: ReactNode }) {
  return (
    <li>
      <span className={`mark ${dish.veg_type}`} role="img" aria-label={VEG_LABELS[dish.veg_type]} />
      <strong>{dish.name}</strong>
      <span className="price">{rupees(dish.price)}</span>
      <span className="hint">
        {dish.restaurant} · rated {dish.rating} · {dish.eta_minutes} min · spice {dish.spice_level}{" "}
        of 5
      </span>
      {children}
    </li>
  );
}

export function DishCards({ message }: { message: Message }) {
  const dishes = mentionedDishes(message);
  if (!dishes.length) return null;
  return (
    <ul className="dishes">
      {dishes.map((dish) => (
        <DishCard key={dish.id} dish={dish} />
      ))}
    </ul>
  );
}

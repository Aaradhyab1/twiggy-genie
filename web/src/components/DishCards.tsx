import { type ReactNode, useState } from "react";
import { type Dish, type Message, rupees, type SearchResults } from "../api";
import { Icon } from "./Icon";
import { Plate, toneOf } from "./Plate";

const MOST_CARDS = 3;
const VEG_LABELS = { veg: "Vegetarian", egg: "Contains egg", nonveg: "Non-vegetarian" };

type Found = Dish & { restaurant: string };

const VERSION = /\s*\((Regular|Large|Combo|Special)\)$/;
const nameOf = (dish: Dish) => dish.name.replace(VERSION, "");
const versionOf = (dish: Dish) => dish.name.match(VERSION)?.[1] ?? "Standard";

const looksLike = (one: Dish, other: Dish) =>
  versionOf(one) === versionOf(other) && one.price === other.price;

/** Puts the versions of one dish at one restaurant together, such as Regular and Large. */
export function groupVersions<T extends Dish & { restaurant?: string }>(dishes: T[]): T[][] {
  const groups = new Map<string, T[]>();
  for (const dish of dishes) {
    const key = `${dish.restaurant}|${nameOf(dish)}`;
    const versions = groups.get(key) ?? [];
    if (!versions.some(({ id }) => id === dish.id)) versions.push(dish);
    groups.set(key, versions);
  }
  return [...groups.values()];
}

/** The dishes from the last search that Genie's reply talks about. */
function mentionedDishes(message: Message): Found[][] {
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
  // The price tells which version Genie means, so that one is shown first.
  const isPriced = (dish: Found) => text.replaceAll(",", "").includes(`₹${dish.price}`);
  return groupVersions(exact.length ? exact : named)
    .map((versions) => versions.toSorted((a, b) => Number(isPriced(b)) - Number(isPriced(a))))
    .slice(0, MOST_CARDS);
}

function Spice({ level }: { level: number }) {
  if (!level) return <span>Not spicy</span>;
  return (
    <span className="spice" role="img" aria-label={`Spice ${level} out of 5`} title={`Spice ${level}/5`}>
      {Array.from({ length: level }, (_, index) => (
        <svg key={index} viewBox="0 0 12 20" aria-hidden="true">
          <path d="M2 6c0-3 8-3 8 0 1 6-2 11-8 13 3-5 1-8 0-13Z" fill="#d7331c" />
          <path d="M2 6c1-3 7-3 8 0-2-1-6-1-8 0ZM6 4c0-2 1-3 3-3" fill="#2f8a45" stroke="#2f8a45" strokeWidth="1.4" strokeLinecap="round" />
        </svg>
      ))}
    </span>
  );
}

type CardProps = { versions: Found[]; children?: (dish: Found) => ReactNode };

export function DishCard({ versions, children }: CardProps) {
  const [chosen, setChosen] = useState(versions[0].id);
  const dish = versions.find(({ id }) => id === chosen) ?? versions[0];
  return (
    <li>
      <div className={`picture ${toneOf(dish.name)}`}>
        <Plate dish={dish.name} />
        <span className="rating">★ {dish.rating}</span>
      </div>
      <div className="about">
        <h4>
          <span
            className={`mark ${dish.veg_type}`}
            role="img"
            aria-label={VEG_LABELS[dish.veg_type]}
          />
          {versions.length > 1 ? nameOf(dish) : dish.name}
        </h4>
        <p className="hint">{dish.restaurant}</p>
        <p className="facts">
          <span className="price">{rupees(dish.price)}</span>
          <span className="time">
            <Icon name="clock" />
            {dish.eta_minutes} min
          </span>
          <Spice level={dish.spice_level} />
        </p>
        {versions.length > 1 && (
          <div className="versions" role="group" aria-label={`Versions of ${nameOf(dish)}`}>
            {versions.map((version) => (
              <button
                key={version.id}
                aria-pressed={version === dish}
                onClick={() => setChosen(version.id)}
              >
                {versionOf(version)} {rupees(version.price)}
                {versions.some((other) => other !== version && looksLike(other, version)) &&
                  ` · ★ ${version.rating}`}
              </button>
            ))}
          </div>
        )}
        {children?.(dish)}
      </div>
    </li>
  );
}

export function DishCards({ message }: { message: Message }) {
  const dishes = mentionedDishes(message);
  if (!dishes.length) return null;
  return (
    <ul className="dishes">
      {dishes.map((versions) => (
        <DishCard key={versions[0].id} versions={versions} />
      ))}
    </ul>
  );
}

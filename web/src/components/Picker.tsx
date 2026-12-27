import { type CSSProperties, useEffect, useRef, useState } from "react";
import { api, type Cart, messageOf, type Picks, type SuggestedDish } from "../api";
import { Icon } from "./Icon";
import { Plate } from "./Plate";
import { DishList, Suggestions } from "./Suggestions";

// Each cuisine, with the dish that's drawn for it.
const CUISINES = {
  "South Indian": "Masala Dosa",
  "North Indian": "Paneer Butter Masala",
  Biryani: "Veg Dum Biryani",
  "Street Food": "Pani Puri",
  Chinese: "Veg Hakka Noodles",
  Seafood: "Fish Fry",
  Healthy: "Quinoa Salad",
  Desserts: "Gulab Jamun",
};

const TONES = ["leaf", "turmeric", "chilli", "beet"];

// Each option holds the search filters it stands for.
const GROUPS: { title: string; options: Record<string, Record<string, string>> }[] = [
  {
    title: "Price up to",
    options: {
      "₹150": { max_price: "150" },
      "₹300": { max_price: "300" },
      "₹500": { max_price: "500" },
    },
  },
  {
    title: "Spice",
    options: { Mild: { max_spice: "2" }, Spicy: { min_spice: "3" }, "Very spicy": { min_spice: "4" } },
  },
  {
    title: "Delivered within",
    options: {
      "30 min": { max_eta_minutes: "30" },
      "45 min": { max_eta_minutes: "45" },
      "60 min": { max_eta_minutes: "60" },
    },
  },
];

/** Rows as even as the number of tiles allows. */
function columnsFor(tiles: number) {
  return {
    "--columns": tiles < 6 ? tiles : tiles === 6 ? 3 : 4,
    "--phone-columns": tiles === 4 || tiles > 6 ? 4 : 3,
  } as CSSProperties;
}

export function Picker(cartProps: { cart: Cart | undefined; onCart: (cart: Cart) => void }) {
  const [cuisine, setCuisine] = useState<string>();
  // The cuisines with something this user can have.
  const [available, setAvailable] = useState<string[]>();
  // The option chosen in each group, by title.
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [picks, setPicks] = useState<Picks>();
  const [surprise, setSurprise] = useState<SuggestedDish>();
  const [error, setError] = useState("");
  const results = useRef<HTMLDivElement>(null);
  const anyChosen = !!cuisine || Object.keys(chosen).length > 0;

  useEffect(() => {
    api.cuisines().then(setAvailable, () => setAvailable(Object.keys(CUISINES)));
  }, []);

  useEffect(() => {
    setError("");
    if (!anyChosen) {
      setPicks(undefined);
      return;
    }
    setSurprise(undefined);
    const filters = GROUPS.map(({ title, options }) => options[chosen[title]]);
    let outdated = false;
    api.pickDishes(Object.assign(cuisine ? { cuisine } : {}, ...filters)).then(
      (found) => outdated || setPicks(found),
      (problem) => outdated || setError(messageOf(problem)),
    );
    return () => {
      outdated = true;
    };
  }, [cuisine, chosen, anyChosen]);

  // The choices can fill a phone's screen, with the dishes out of sight below them.
  useEffect(() => {
    if (picks || surprise) results.current?.querySelector("h3")?.scrollIntoView({ block: "nearest" });
  }, [picks, surprise]);

  function toggle(title: string, option: string) {
    const { [title]: current, ...others } = chosen;
    setChosen(current === option ? others : { ...others, [title]: option });
  }

  function clear() {
    setCuisine(undefined);
    setChosen({});
  }

  async function surpriseMe() {
    clear();
    try {
      const dish = await api.surprise();
      setSurprise(dish ?? undefined);
      setError(dish ? "" : "Nothing fits your profile right now. Try a higher usual budget.");
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  const cuisines = Object.entries(CUISINES).filter(([name]) => available?.includes(name));
  return (
    <div className="browse">
      <div className="heading">
        <h3>Or pick a craving</h3>
        {anyChosen && (
          <button className="link" onClick={clear}>
            Clear
          </button>
        )}
        <button className="surprise" onClick={surpriseMe}>
          <Icon name="dice" />
          {surprise ? "Something else" : "Surprise me"}
        </button>
      </div>
      <div className="cuisines" style={columnsFor(cuisines.length)}>
        {cuisines.map(([name, dish], index) => (
          <button
            key={name}
            className={`cuisine ${TONES[(index + 2 * Math.floor(index / 4)) % 4]}`}
            aria-pressed={cuisine === name}
            onClick={() => setCuisine(cuisine === name ? undefined : name)}
          >
            <span>{name}</span>
            <Plate dish={dish} />
          </button>
        ))}
      </div>

      <section className="picker" aria-label="Narrow it down">
        {GROUPS.map(({ title, options }) => (
          <div key={title} role="group" aria-label={title}>
            <h4>{title}</h4>
            <div className="segments">
              {Object.keys(options).map((option) => (
                <button
                  key={option}
                  aria-pressed={chosen[title] === option}
                  onClick={() => toggle(title, option)}
                >
                  {option}
                </button>
              ))}
            </div>
          </div>
        ))}
      </section>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <div ref={results} className="results" aria-live="polite">
        {surprise && !anyChosen && (
          <section>
            <h3>How about this?</h3>
            <DishList dishes={[surprise]} {...cartProps} />
          </section>
        )}
        {!surprise && !anyChosen && <Suggestions {...cartProps} />}
        {anyChosen && picks && (
          <section>
            <h3>
              {picks.exact
                ? "These fit, and suit your diet and allergies"
                : picks.dishes.length
                  ? "Nothing fits all of that. These come closest"
                  : "Nothing fits. Try fewer choices"}
            </h3>
            <DishList dishes={picks.dishes} {...cartProps} />
          </section>
        )}
      </div>
    </div>
  );
}

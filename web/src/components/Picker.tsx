import { useEffect, useState } from "react";
import { api, type Cart, messageOf, type Picks } from "../api";
import { DishList, Suggestions } from "./Suggestions";

type Choice = Record<string, string>;

// Each option holds the search filters it stands for.
const GROUPS: { title: string; options: Record<string, Choice> }[] = [
  {
    title: "Cuisine",
    options: Object.fromEntries(
      [
        "South Indian",
        "North Indian",
        "Biryani",
        "Street Food",
        "Chinese",
        "Seafood",
        "Healthy",
        "Desserts",
      ].map((cuisine) => [cuisine, { cuisine }]),
    ),
  },
  {
    title: "Price of a dish",
    options: {
      "Up to ₹150": { max_price: "150" },
      "Up to ₹300": { max_price: "300" },
      "Up to ₹500": { max_price: "500" },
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

export function Picker(cartProps: { cart: Cart | undefined; onCart: (cart: Cart) => void }) {
  // The option chosen in each group, by title.
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [picks, setPicks] = useState<Picks>();
  const [error, setError] = useState("");
  const anyChosen = Object.keys(chosen).length > 0;

  useEffect(() => {
    setError("");
    if (!anyChosen) {
      setPicks(undefined);
      return;
    }
    const filters = GROUPS.map(({ title, options }) => options[chosen[title]]);
    let outdated = false;
    api.pickDishes(Object.assign({}, ...filters)).then(
      (found) => outdated || setPicks(found),
      (problem) => outdated || setError(messageOf(problem)),
    );
    return () => {
      outdated = true;
    };
  }, [chosen, anyChosen]);

  function toggle(title: string, option: string) {
    const { [title]: current, ...others } = chosen;
    setChosen(current === option ? others : { ...others, [title]: option });
  }

  return (
    <>
      <section className="picker" aria-label="Choose what you'd like">
        {GROUPS.map(({ title, options }) => (
          <div key={title} role="group" aria-label={title}>
            <h3>{title}</h3>
            <div className="choices">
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
        {anyChosen && (
          <button className="link" onClick={() => setChosen({})}>
            Clear choices
          </button>
        )}
      </section>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!anyChosen && <Suggestions {...cartProps} />}
      {anyChosen && picks && (
        <section className="suggestions" aria-live="polite">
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
    </>
  );
}

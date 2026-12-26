import { type FormEvent, useState } from "react";
import { api, type Diet, messageOf, type Profile, type User } from "../api";

export const DIETS: Record<Diet, string> = {
  veg: "Vegetarian",
  jain: "Jain",
  eggetarian: "Vegetarian, and eggs",
  nonveg: "Everything",
};
export const ALLERGENS: Record<string, string> = {
  dairy: "Dairy",
  egg: "Egg",
  gluten: "Gluten",
  peanut: "Peanut",
  shellfish: "Shellfish",
  soy: "Soy",
  tree_nut: "Tree nuts",
};
const CITIES = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai", "Pune"];

export const NEW_PROFILE: Profile = {
  diet: "veg",
  allergens: [],
  city: "Bengaluru",
  address: "",
  lat: null,
  lng: null,
  budget: null,
};

export function ProfileFields({
  profile,
  onChange,
}: {
  profile: Profile;
  onChange: (profile: Profile) => void;
}) {
  const [locating, setLocating] = useState("");
  const set = (changes: Partial<Profile>) => onChange({ ...profile, ...changes });

  function useMyLocation() {
    setLocating("Finding you…");
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        set({ lat: coords.latitude, lng: coords.longitude });
        setLocating("Location set. Delivery times will be measured from here.");
      },
      () => setLocating("Your browser didn't share a location. The city centre will be used."),
    );
  }

  return (
    <>
      <label>
        What do you eat?
        <select value={profile.diet} onChange={(event) => set({ diet: event.target.value as Diet })}>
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
                checked={profile.allergens.includes(value)}
                onChange={(event) =>
                  set({
                    allergens: event.target.checked
                      ? [...profile.allergens, value]
                      : profile.allergens.filter((allergen) => allergen !== value),
                  })
                }
              />
              {label}
            </label>
          ))}
        </div>
        <p className="hint">Dishes with these can never be added to your cart.</p>
      </fieldset>

      <label>
        City
        <select
          value={profile.city}
          // The old address and location are in the old city.
          onChange={(event) => set({ city: event.target.value, address: "", lat: null, lng: null })}
        >
          {CITIES.map((city) => (
            <option key={city}>{city}</option>
          ))}
        </select>
      </label>

      <label>
        Delivery address
        <input
          value={profile.address}
          maxLength={300}
          autoComplete="street-address"
          placeholder={`${profile.city} city centre`}
          onChange={(event) => set({ address: event.target.value })}
        />
      </label>
      <div>
        <button type="button" className="link" onClick={useMyLocation}>
          Use my location for delivery times
        </button>
        <p className="hint" role="status">
          {locating}
        </p>
      </div>

      <label>
        Usual budget for one order, in ₹ (optional)
        <input
          type="number"
          min={1}
          value={profile.budget ?? ""}
          onChange={(event) =>
            set({ budget: event.target.value ? Number(event.target.value) : null })
          }
        />
      </label>
    </>
  );
}

export function EditProfile({ user, onSaved }: { user: User; onSaved: (user: User) => void }) {
  const { id, email, ...saved } = user;
  const [profile, setProfile] = useState<Profile>(saved);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      onSaved(await api.saveProfile(profile));
    } catch (problem) {
      setError(messageOf(problem));
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save}>
      <ProfileFields profile={profile} onChange={setProfile} />
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button className="primary" disabled={saving}>
        Save profile
      </button>
    </form>
  );
}

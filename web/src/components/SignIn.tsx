import { type FormEvent, useState } from "react";
import { api, messageOf, type User } from "../api";
import { Leaf, Plate } from "./Plate";
import { NEW_PROFILE, ProfileFields } from "./ProfileForm";

export function SignIn({ onSignedIn }: { onSignedIn: (user: User) => void }) {
  const [isNew, setIsNew] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [profile, setProfile] = useState(NEW_PROFILE);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setSending(true);
    try {
      onSignedIn(
        isNew ? await api.signUp(email, password, profile) : await api.logIn(email, password),
      );
    } catch (problem) {
      setError(messageOf(problem));
      setSending(false);
    }
  }

  return (
    <main className="sign-in">
      <header>
        <h1>Say what you feel like eating.</h1>
        <p>Twiggy Genie finds it, fills the cart, and orders only when you say yes.</p>
        <Leaf>
          {["Masala Dosa", "Paneer Butter Masala", "Veg Dum Biryani", "Gulab Jamun"].map((dish) => (
            <Plate key={dish} dish={dish} />
          ))}
        </Leaf>
      </header>

      <form onSubmit={submit}>
        <h2>{isNew ? "Create your account" : "Log in"}</h2>
        <label>
          Email
          <input
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </label>
        <label>
          Password
          <input
            type="password"
            required
            minLength={8}
            autoComplete={isNew ? "new-password" : "current-password"}
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
          {isNew && <span className="hint">At least 8 characters.</span>}
        </label>
        {isNew && <ProfileFields profile={profile} onChange={setProfile} />}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button className="primary" disabled={sending}>
          {isNew ? "Create account" : "Log in"}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => {
            setIsNew(!isNew);
            setError("");
          }}
        >
          {isNew ? "I already have an account" : "I'm new here"}
        </button>
      </form>
    </main>
  );
}

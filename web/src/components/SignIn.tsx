import { type FormEvent, useState } from "react";
import { api, messageOf, type User } from "../api";
import { Genie } from "./Genie";
import { Plate } from "./Plate";
import { NEW_PROFILE, ProfileFields } from "./ProfileForm";

// The shared test login from the README, public on purpose.
const DEMO = ["demo@twiggy.example", "dosa-for-two"] as const;

export function SignIn({ onSignedIn }: { onSignedIn: (user: User) => void }) {
  const [isNew, setIsNew] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [profile, setProfile] = useState(NEW_PROFILE);
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);

  async function signIn(request: () => Promise<User>) {
    setError("");
    setSending(true);
    try {
      onSignedIn(await request());
    } catch (problem) {
      setError(messageOf(problem));
      setSending(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    signIn(() => (isNew ? api.signUp(email, password, profile) : api.logIn(email, password)));
  }

  return (
    <main className="sign-in">
      <header>
        <p className="brand">Twiggy Genie</p>
        <h1>Say what you feel like eating.</h1>
        <p>Genie finds it, fills the cart, and orders only when you say yes.</p>
        <div className="scene" aria-hidden="true">
          <Plate dish="Veg Dum Biryani" />
          <Plate dish="Masala Dosa" />
          <Plate dish="Gulab Jamun" />
          <Plate dish="Paneer Butter Masala" />
          <Genie />
        </div>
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
        {!isNew && (
          <button type="button" disabled={sending} onClick={() => signIn(() => api.logIn(...DEMO))}>
            Look around with the demo account
          </button>
        )}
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

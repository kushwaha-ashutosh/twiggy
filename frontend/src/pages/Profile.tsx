import { FormEvent, useEffect, useState } from "react";
import { api, type Profile as ProfileData } from "../api/client";
import { useAuth } from "../auth/AuthProvider";

export function Profile() {
  const { auth, logout } = useAuth();
  const [profile, setProfile] = useState<ProfileData | null>(auth?.profile ?? null);
  const [budget, setBudget] = useState(String(auth?.profile.budget ?? ""));
  const [allergens, setAllergens] = useState((auth?.profile.allergens ?? []).join(", "));
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!auth) return;
    api.getProfile(auth.token).then((next) => {
      setProfile(next);
      setBudget(String(next.budget));
      setAllergens(next.allergens.join(", "));
    }).catch((reason) => setError(reason instanceof Error ? reason.message : "Unable to load profile."));
  }, [auth]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!auth) return;
    setMessage("");
    setError("");
    try {
      const next = await api.updateProfile(auth.token, {
        budget: Number(budget),
        allergens: allergens.split(",").map((value) => value.trim()).filter(Boolean),
      });
      setProfile(next);
      setMessage("Profile saved.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to save profile.");
    }
  }

  if (!profile) return <main className="shell"><p>Loading your profile…</p></main>;
  return (
    <main className="shell">
      <header className="topbar"><div><p className="eyebrow">Twiggy Genie</p><h1>Your profile</h1></div><div className="topbar-actions"><button className="secondary" onClick={() => { window.history.pushState({}, "", "/"); window.dispatchEvent(new PopStateEvent("popstate")); }}>Discover</button><button className="secondary" onClick={logout}>Sign out</button></div></header>
      <section className="card profile-summary"><p><strong>{profile.city}</strong> · {profile.diet}</p><p>{profile.address}</p><p className="muted">Coordinates: {profile.lat}, {profile.lng}{profile.is_estimated ? " (estimated city centre)" : ""}</p></section>
      <form className="card form-stack" onSubmit={submit}>
        <label>Default budget (INR)<input type="number" min="1" step="0.01" value={budget} onChange={(event) => setBudget(event.target.value)} required /></label>
        <label>Allergen exclusions<input value={allergens} onChange={(event) => setAllergens(event.target.value)} placeholder="peanut, soy" /></label>
        {message && <p className="success">{message}</p>}
        {error && <p className="error">{error}</p>}
        <button type="submit">Save profile</button>
      </form>
      <p className="muted">Profile version {profile.profile_version}</p>
    </main>
  );
}

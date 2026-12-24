import { FormEvent, useState } from "react";
import { api, type DietType } from "../api/client";
import { useAuth } from "../auth/AuthProvider";

const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];

export function Register() {
  const { setAuth } = useAuth();
  const [form, setForm] = useState({
    email: "",
    password: "",
    address: "",
    city: "Bengaluru",
    lat: "",
    lng: "",
    diet: "veg" as DietType,
    allergens: "",
    budget: "800",
    use_city_center: true,
  });
  const [error, setError] = useState("");

  function update(field: string, value: string | boolean) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const payload = {
      email: form.email,
      password: form.password,
      address: form.address,
      city: form.city,
      diet: form.diet,
      allergens: form.allergens.split(",").map((value) => value.trim()).filter(Boolean),
      budget: Number(form.budget),
      use_city_center: form.use_city_center,
      ...(form.use_city_center ? {} : { lat: Number(form.lat), lng: Number(form.lng) }),
    };
    try {
      setAuth(await api.signup(payload));
      window.history.pushState({}, "", "/profile");
      window.dispatchEvent(new PopStateEvent("popstate"));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to create the account.");
    }
  }

  return (
    <main className="shell auth-shell">
      <p className="eyebrow">Twiggy Genie</p>
      <h1>Create your account</h1>
      <form className="card form-stack" onSubmit={submit}>
        <label>Email<input type="email" value={form.email} onChange={(event) => update("email", event.target.value)} required /></label>
        <label>Password<input type="password" minLength={8} value={form.password} onChange={(event) => update("password", event.target.value)} required /></label>
        <label>Address<input value={form.address} onChange={(event) => update("address", event.target.value)} required /></label>
        <label>City<select value={form.city} onChange={(event) => update("city", event.target.value)}>{cities.map((city) => <option key={city}>{city}</option>)}</select></label>
        <label>Diet<select value={form.diet} onChange={(event) => update("diet", event.target.value)}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label>
        <label>Allergens<input placeholder="peanut, soy" value={form.allergens} onChange={(event) => update("allergens", event.target.value)} /></label>
        <label>Default budget (INR)<input type="number" min="1" step="0.01" value={form.budget} onChange={(event) => update("budget", event.target.value)} required /></label>
        <label className="checkbox"><input type="checkbox" checked={form.use_city_center} onChange={(event) => update("use_city_center", event.target.checked)} /> Use the deterministic city-centre estimate</label>
        {!form.use_city_center && <div className="two-column"><label>Latitude<input type="number" step="0.000001" value={form.lat} onChange={(event) => update("lat", event.target.value)} required /></label><label>Longitude<input type="number" step="0.000001" value={form.lng} onChange={(event) => update("lng", event.target.value)} required /></label></div>}
        {error && <p className="error">{error}</p>}
        <button type="submit">Create account</button>
        <a href="/login">Already have an account?</a>
      </form>
    </main>
  );
}

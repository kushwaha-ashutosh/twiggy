import { useState, type FormEvent } from "react";
import { api, type DietType } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { Icon } from "../components/Icon";

const cities = ["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Pune", "Chennai"];

export function Register() {
  const { setAuth } = useAuth();
  const [form, setForm] = useState({ email: "", password: "", address: "", city: "Bengaluru", lat: "", lng: "", diet: "veg" as DietType, allergens: "", budget: "800", use_city_center: true });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  function update(field: string, value: string | boolean) { setForm((current) => ({ ...current, [field]: value })); }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setLoading(true);
    const payload = { email: form.email, password: form.password, address: form.address, city: form.city, diet: form.diet, allergens: form.allergens.split(",").map((value) => value.trim()).filter(Boolean), budget: Number(form.budget), use_city_center: form.use_city_center, ...(form.use_city_center ? {} : { lat: Number(form.lat), lng: Number(form.lng) }) };
    try { setAuth(await api.signup(payload)); window.history.pushState({}, "", "/genie"); window.dispatchEvent(new PopStateEvent("popstate")); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to create the account."); }
    finally { setLoading(false); }
  }

  return (
    <main className="auth-page auth-page-register">
      <section className="auth-visual auth-visual-register">
        <div className="auth-visual-top"><span className="brand-mark"><Icon name="spark" size={21} /></span><strong>Twiggy <span>Genie</span></strong></div>
        <div className="auth-hero-copy"><p className="eyebrow light">Your preferences, respected.</p><h1>Make every<br /><em>meal yours.</em></h1><p>Set your everyday preferences once. Genie keeps them in mind on every recommendation.</p></div>
        <div className="preference-stack" aria-hidden="true"><span>Vegetarian <b>✓</b></span><span>Peanut-free <b>✓</b></span><span>Under ₹800 <b>✓</b></span></div>
      </section>
      <section className="auth-form-side"><div className="auth-form-wrap auth-form-wrap-wide">
        <p className="eyebrow">Start with the basics</p><h2>Create your Twiggy account</h2><p className="muted">A few details help us make better recommendations.</p>
        <form className="card form-stack auth-card" onSubmit={submit}>
          <div className="two-column"><label>Email<input type="email" value={form.email} onChange={(event) => update("email", event.target.value)} autoComplete="email" required /></label><label>Password<input type="password" minLength={8} value={form.password} onChange={(event) => update("password", event.target.value)} autoComplete="new-password" required /></label></div>
          <label>Delivery address<input value={form.address} onChange={(event) => update("address", event.target.value)} autoComplete="street-address" required /></label>
          <label>City<select value={form.city} onChange={(event) => update("city", event.target.value)}>{cities.map((city) => <option key={city}>{city}</option>)}</select></label>
          <div className="two-column"><label>Diet<select value={form.diet} onChange={(event) => update("diet", event.target.value as DietType)}><option value="veg">Vegetarian</option><option value="jain">Jain</option><option value="eggetarian">Eggetarian</option><option value="nonveg">Non-vegetarian</option></select></label><label>Default budget (INR)<input type="number" min="1" step="0.01" value={form.budget} onChange={(event) => update("budget", event.target.value)} required /></label></div>
          <label>Allergen exclusions <span className="label-hint">comma separated</span><input placeholder="peanut, soy" value={form.allergens} onChange={(event) => update("allergens", event.target.value)} /></label>
          <label className="checkbox checkbox-card"><input type="checkbox" checked={form.use_city_center} onChange={(event) => update("use_city_center", event.target.checked)} /><span><strong>Use city-centre estimate</strong><small>Use our deterministic delivery location for {form.city}.</small></span></label>
          {!form.use_city_center && <div className="two-column"><label>Latitude<input type="number" step="0.000001" value={form.lat} onChange={(event) => update("lat", event.target.value)} required /></label><label>Longitude<input type="number" step="0.000001" value={form.lng} onChange={(event) => update("lng", event.target.value)} required /></label></div>}
          {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
          <button className="button-with-icon" type="submit" disabled={loading}>{loading ? "Creating account…" : "Create account"} {!loading && <Icon name="arrow" size={17} />}</button>
        </form>
        <p className="auth-switch">Already have an account? <a href="/login">Sign in</a></p>
      </div></section>
    </main>
  );
}

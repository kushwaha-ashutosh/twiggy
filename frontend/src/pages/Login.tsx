import { useState, type FormEvent } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthProvider";
import { Icon } from "../components/Icon";

export function Login() {
  const { setAuth } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError(""); setLoading(true);
    try { setAuth(await api.login(email, password)); window.history.pushState({}, "", "/genie"); window.dispatchEvent(new PopStateEvent("popstate")); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Unable to sign in."); }
    finally { setLoading(false); }
  }

  return (
    <main className="auth-page">
      <section className="auth-visual">
        <div className="auth-visual-top"><span className="brand-mark"><Icon name="spark" size={21} /></span><strong>Twiggy <span>Genie</span></strong></div>
        <div className="auth-hero-copy"><p className="eyebrow light">A better way to order in.</p><h1>Good food.<br /><em>Good choices.</em></h1><p>Let Genie find meals that fit your taste, your table and your everyday.</p></div>
        <div className="auth-food-orbit" aria-hidden="true"><span>🥗</span><span>🥟</span><span>🍜</span></div>
        <p className="auth-quote">“Thoughtful recommendations, from first craving to front door.”</p>
      </section>
      <section className="auth-form-side"><div className="auth-form-wrap">
        <p className="eyebrow">Welcome back</p><h2>Sign in to your table</h2><p className="muted">Your saved preferences are ready when you are.</p>
        <form className="card form-stack auth-card" onSubmit={submit}>
          <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" required /></label>
          <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" required /></label>
          {error && <p className="error form-feedback" role="alert"><Icon name="x" size={16} />{error}</p>}
          <button className="button-with-icon" type="submit" disabled={loading}>{loading ? "Signing in…" : "Sign in"} {!loading && <Icon name="arrow" size={17} />}</button>
        </form>
        <p className="auth-switch">New to Twiggy? <a href="/register">Create an account</a></p>
      </div></section>
    </main>
  );
}

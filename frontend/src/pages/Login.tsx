import { FormEvent, useState } from "react";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthProvider";

export function Login() {
  const { setAuth } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      setAuth(await api.login(email, password));
      window.history.pushState({}, "", "/profile");
      window.dispatchEvent(new PopStateEvent("popstate"));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to sign in.");
    }
  }

  return (
    <main className="shell auth-shell">
      <p className="eyebrow">Twiggy Genie</p>
      <h1>Welcome back</h1>
      <p className="muted">Sign in to manage your delivery profile.</p>
      <form className="card form-stack" onSubmit={submit}>
        <label>Email<input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
        <label>Password<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
        {error && <p className="error">{error}</p>}
        <button type="submit">Sign in</button>
        <a href="/register">Create an account</a>
      </form>
    </main>
  );
}

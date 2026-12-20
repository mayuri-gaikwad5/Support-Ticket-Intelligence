import React, { useState } from "react";
import { apiPost } from "../services/api";

export default function AuthPage({ onAuthenticated }) {
  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await apiPost(
        mode === "login" ? "/auth/login" : "/auth/register",
        mode === "login" ? { email, password } : { name, email, password }
      );
      localStorage.setItem("supportiq_token", result.access_token);
      onAuthenticated(result.user);
    } catch (err) {
      setError(err.message || "Could not authenticate.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="auth-screen">
      <form className="auth-card" onSubmit={submit}>
        <div className="brand auth-brand">Support<span className="brand-highlight">IQ</span></div>
        <h1>{mode === "login" ? "Welcome back" : "Create your client account"}</h1>
        <p>Sign in to access your support workspace.</p>
        {mode === "register" && (
          <label>Full name<input value={name} onChange={(e) => setName(e.target.value)} required minLength={2} /></label>
        )}
        <label>Email address<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>Password<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={mode === "register" ? 8 : 1} /></label>
        {error && <div className="error-message">{error}</div>}
        <button className="auth-submit" type="submit" disabled={busy}>{busy ? "Please wait..." : mode === "login" ? "Sign in" : "Create account"}</button>
        <button className="auth-switch" type="button" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); }}>
          {mode === "login" ? "New client? Create an account" : "Already registered? Sign in"}
        </button>
      </form>
    </main>
  );
}

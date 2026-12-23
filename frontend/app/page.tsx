"use client";
import { FormEvent, useEffect, useState } from "react";
import { api, message } from "./ui/api";

export default function Login() {
  const [register, setRegister] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/profiles", { cache: "no-store", signal: controller.signal })
      .then((r) => {
        if (r.ok) window.location.replace("/services");
      })
      .catch(() => {});
    return () => controller.abort();
  }, []);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      await api(
        "auth/" + (register ? "register" : "login"),
        Object.fromEntries(form),
      );
      window.location.replace("/services");
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }
  const title = register ? "Create account" : "Sign in";
  return (
    <main className="login">
      <div className="login-art">
        <div className="wordmark">ASTRA</div>
        <img src="/saturn.webp" alt="" />
      </div>
      <section className="login-form">
        <h1>{title}</h1>
        <form onSubmit={submit}>
          <label>
            Email
            <input
              type="email"
              name="email"
              required
              autoComplete="email"
              maxLength={254}
            />
          </label>
          <label>
            Password
            <input
              key={title}
              type="password"
              name="password"
              required
              maxLength={256}
              minLength={register ? 12 : 1}
              autoComplete={register ? "new-password" : "current-password"}
            />
          </label>
          {register && <small>Use at least 12 characters.</small>}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button className="primary" disabled={busy}>
            {busy ? "Please wait…" : title}
          </button>
        </form>
        <button
          className="text-action"
          disabled={busy}
          onClick={() => {
            setRegister(!register);
            setError("");
          }}
        >
          {register ? "Already have an account? Sign in" : "Create an account"}
        </button>
      </section>
    </main>
  );
}

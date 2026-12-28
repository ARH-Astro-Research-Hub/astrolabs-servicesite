"use client";
import { FormEvent, useEffect, useState } from "react";
import { api, message } from "./ui/api";
import { AstraEmblem } from "./ui/report-widgets";

const FIELD =
  "w-full min-h-12 rounded-none border border-brass-light/25 bg-transparent px-3.5 text-[15px] text-parchment " +
  "caret-brass-light transition-colors hover:border-brass-light/45 focus:border-brass-light " +
  "focus-visible:outline-1 focus-visible:outline-offset-0 focus-visible:outline-brass-light " +
  "autofill:shadow-[inset_0_0_0_100px_#07080b] autofill:[-webkit-text-fill-color:#f3ede2]";
const LABEL = "grid gap-2 font-serif-editorial italic text-[15px] text-parchment/75";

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
    <main className="relative grid min-h-svh place-items-center overflow-hidden bg-obsidian px-5 py-12 font-sans-warm text-parchment">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(ellipse 60% 55% at 50% 42%, rgba(196, 164, 108, 0.15) 0%, rgba(7, 8, 11, 0) 70%)",
        }}
      />
      <section className="relative w-full max-w-[420px] animate-soft-fade border border-brass-light/20 bg-obsidian/70 px-7 py-10 sm:px-11 sm:py-12">
        <div className="grid justify-items-center gap-3 text-center">
          <AstraEmblem className="size-6 text-brass-light" />
          <p className="pl-[0.14em] font-calligraphic text-4xl leading-none tracking-[0.14em]">ASTRA</p>
          <p className="font-sanskrit text-[14px] text-brass-light/90">जन्म पत्रिका · Your Life Map</p>
        </div>

        <h1 className="mt-8 mb-7 border-t border-brass-light/20 pt-7 text-center font-serif-editorial text-3xl font-normal leading-tight tracking-normal">
          {title}
        </h1>

        <form onSubmit={submit} className="gap-5">
          <label className={LABEL}>
            Email
            <input
              type="email"
              name="email"
              required
              autoComplete="email"
              maxLength={254}
              className={FIELD + " font-sans-warm not-italic"}
            />
          </label>
          <label className={LABEL}>
            Password
            <input
              key={title}
              type="password"
              name="password"
              required
              maxLength={256}
              minLength={register ? 12 : 1}
              autoComplete={register ? "new-password" : "current-password"}
              aria-describedby={register ? "password-hint" : undefined}
              className={FIELD + " font-sans-warm not-italic"}
            />
          </label>
          {register && (
            <p id="password-hint" className="-mt-2 text-[13px] text-parchment/55">
              Use at least 12 characters.
            </p>
          )}
          {error && (
            <p className="text-[13.5px] text-[#ffb7a7]" role="alert">
              {error}
            </p>
          )}
          <button
            className="mt-2 min-h-12 cursor-pointer rounded-none border-0 bg-brass-light text-[14px] font-medium text-obsidian transition-colors hover:bg-brass-hover focus-visible:outline-brass-light disabled:cursor-wait"
            disabled={busy}
          >
            {busy ? "Please wait…" : title}
          </button>
        </form>

        <button
          type="button"
          className="mt-6 w-full cursor-pointer rounded-none border-0 p-2 font-serif-editorial italic text-[15px] text-brass-light/85 underline-offset-4 hover:text-brass-light hover:underline"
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

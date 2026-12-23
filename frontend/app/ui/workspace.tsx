"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import {
  api,
  message,
  services,
  serviceUrl,
  type Profile,
  type Saved,
} from "./api";
import { Icon, Orbits } from "./icons";
import { BirthChart, DashaTimeline, Ashtakavarga } from "./readings";
import { ProfileForm } from "./profile-form";

function Report({ profile }: { profile: Profile }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function download() {
    setBusy(true);
    setError("");
    try {
      const res = await api("reports/pdf", {
        profile_id: profile.profile_id,
        report_type: "natal_overview",
      });
      const url = URL.createObjectURL(await res.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = "ASTRA - " + profile.label + " - Natal overview.pdf";
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <aside className="report">
      <Orbits />
      <h2>
        Natal
        <br />
        overview
      </h2>
      <p>AI report for this profile</p>
      <button className="primary" onClick={download} disabled={busy}>
        <Icon name="download" />
        {busy
          ? "Preparing your report…"
          : error
            ? "Try again"
            : "Download free report"}
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
    </aside>
  );
}

export function Workspace({
  slug,
  requested,
}: {
  slug: string;
  requested?: string;
}) {
  const [profiles, setProfiles] = useState<Profile[]>();
  const [saved, setSaved] = useState<Saved>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const newProfile = slug === "new-profile";
  const title = newProfile
    ? "New birth profile"
    : services.find((s) => s.slug === slug)?.title || "Your services";
  const active =
    profiles?.find((p) => p.profile_id === requested) ??
    (!requested ? profiles?.[0] : undefined);
  const home = serviceUrl("", active?.profile_id);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const list: Profile[] = await (
          await api("profiles", undefined, controller.signal)
        ).json();
        setProfiles(list);
        const profile = requested
          ? list.find((p) => p.profile_id === requested)
          : list[0];
        if (requested && !profile)
          throw new Error(
            "This profile is unavailable. Choose another profile.",
          );
        if (profile && slug && !newProfile) {
          setSaved(
            await (
              await api(
                "profiles/" + profile.profile_id,
                undefined,
                controller.signal,
              )
            ).json(),
          );
        }
      } catch (e) {
        if (!controller.signal.aborted) setError(message(e));
      }
    }
    load();
    return () => controller.abort();
  }, [requested, slug, newProfile, retry]);
  async function logout() {
    try {
      await api("auth/logout", {});
      window.location.replace("/");
    } catch (e) {
      setError(message(e));
    }
  }
  return (
    <main className="shell">
      <header className="mast">
        <Link href={home} className="wordmark">
          ASTRA
        </Link>
        <details className="account">
          <summary>
            Account <Icon name="down" />
          </summary>
          <div>
            <Link href="/services/new-profile">Add profile</Link>
            <button onClick={logout}>Sign out</button>
          </div>
        </details>
      </header>
      <div className="content">
        {slug && (
          <Link className="back" href={home}>
            <Icon name="back" />
            Your services
          </Link>
        )}
        <div className="page-heading">
          <h1>{title}</h1>
          {!newProfile && !!profiles?.length && (
            <label className="select-wrap">
              Profile:
              <select
                aria-label="Active profile"
                value={active?.profile_id ?? ""}
                onChange={(e) =>
                  window.location.assign(
                    e.target.value === "new"
                      ? "/services/new-profile"
                      : serviceUrl(slug, e.target.value),
                  )
                }
              >
                {!active && <option value="">Choose…</option>}
                {profiles.map((p) => (
                  <option key={p.profile_id} value={p.profile_id}>
                    {p.label}
                  </option>
                ))}
                <option value="new">+ Add profile</option>
              </select>
              <Icon name="down" />
            </label>
          )}
        </div>
        {error ? (
          <div role="alert">
            <p className="error">{error}</p>
            <button
              onClick={() => {
                setError("");
                setRetry(retry + 1);
              }}
            >
              Try again
            </button>
          </div>
        ) : !profiles ? (
          <p role="status">Loading profiles…</p>
        ) : newProfile ? (
          <ProfileForm />
        ) : !active ? (
          <div className="empty">
            <h2>Create your first profile</h2>
            <p>
              Save your birth details to open your chart, timeline and free
              report.
            </p>
            <Link className="primary" href="/services/new-profile">
              Add birth profile
            </Link>
          </div>
        ) : !slug ? (
          <div className="service-grid">
            <nav aria-label="Chart services" className="service-list">
              {services.map((s) => (
                <Link key={s.slug} href={serviceUrl(s.slug, active.profile_id)}>
                  <span>
                    <strong>{s.title}</strong>
                    <small>{s.description}</small>
                  </span>
                  <Icon name="arrow" />
                </Link>
              ))}
            </nav>
            <Report key={active.profile_id} profile={active} />
          </div>
        ) : !saved ? (
          <p role="status">Opening your saved chart…</p>
        ) : slug === "birth-chart" ? (
          <BirthChart saved={saved} />
        ) : slug === "dasha-timeline" ? (
          <DashaTimeline periods={saved.chart.data.dasha_tree} />
        ) : (
          <Ashtakavarga chart={saved.chart.data} />
        )}
      </div>
    </main>
  );
}

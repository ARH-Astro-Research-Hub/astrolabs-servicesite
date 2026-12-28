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
import { SiteHeader, WRAP } from "./site-header";
import { BirthChart, DashaTimeline, Ashtakavarga } from "./readings";
import { Home } from "./home";

export function Workspace(props: { slug: string; requested?: string }) {
  return !props.slug || props.slug === "new-profile" ? (
    <Home requested={props.requested} startCreating={props.slug === "new-profile"} />
  ) : (
    <ServiceView {...props} />
  );
}

function ServiceView({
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
  const title = services.find((s) => s.slug === slug)?.title;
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
        if (profile) {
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
  }, [requested, retry]);
  return (
    <main className="min-h-svh bg-linen font-sans-warm text-charcoal">
      <SiteHeader home={home} onError={(e) => setError(message(e))}>
        <div className={WRAP + " flex flex-wrap items-end justify-between gap-6 py-10 sm:py-14"}>
          <div>
            <Link href={home} className="text-[13px] text-brass-light hover:underline">
              ← Your profiles
            </Link>
            <h1 className="mt-3 font-serif-editorial text-4xl font-normal leading-[1.1] tracking-normal sm:text-5xl">
              {title}
            </h1>
          </div>
          {!!profiles?.length && (
            <label className="grid gap-1.5 font-serif-editorial italic text-[14px] text-parchment/65">
              Profile
              <select
                aria-label="Active profile"
                className="min-h-11 min-w-52 max-w-full rounded-none border border-brass-light/35 bg-obsidian px-3 font-sans-warm not-italic text-[14px] text-parchment"
                value={active?.profile_id ?? ""}
                onChange={(e) =>
                  window.location.assign(
                    e.target.value === "new" ? "/services/new-profile" : serviceUrl(slug, e.target.value),
                  )
                }
              >
                {!active && <option value="">Choose…</option>}
                {profiles.map((p) => (
                  <option key={p.profile_id} value={p.profile_id}>{p.label}</option>
                ))}
                <option value="new">+ Add profile</option>
              </select>
            </label>
          )}
        </div>
      </SiteHeader>
      <div className={WRAP + " py-10 sm:py-14"}>
        {error ? (
          <div role="alert" className="flex flex-wrap items-center gap-3 text-[#9b2c1f]">
            <p>{error}</p>
            <button
              type="button"
              className="cursor-pointer rounded-none border border-charcoal/25 px-3 py-1.5 text-[14px] text-charcoal"
              onClick={() => {
                setError("");
                setRetry(retry + 1);
              }}
            >
              Try again
            </button>
          </div>
        ) : !profiles ? (
          <p role="status" className="text-umber">Loading profiles…</p>
        ) : !active ? (
          <div className="border border-charcoal/15 bg-parchment p-8">
            <h2 className="font-serif-editorial text-2xl font-normal">Create your first profile</h2>
            <p className="mt-2 mb-4 text-umber">Save your birth details to open your chart and timeline.</p>
            <Link className="text-brass underline underline-offset-4" href="/services/new-profile">
              Add birth profile
            </Link>
          </div>
        ) : !saved ? (
          <p role="status" className="text-umber">Opening your saved chart…</p>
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

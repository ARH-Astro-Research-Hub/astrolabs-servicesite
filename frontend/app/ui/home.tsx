"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { api, message, services, serviceUrl, type Profile } from "./api";
import { ProfileForm } from "./profile-form";
import { Report } from "./report";
import { AstraEmblem } from "./report-widgets";

const WRAP = "mx-auto max-w-5xl px-6 sm:px-10";
const BRASS =
  "min-h-11 cursor-pointer rounded-none border-0 bg-brass-light px-6 text-[13.5px] font-medium text-obsidian " +
  "transition-colors hover:bg-brass-hover";
const dateFormat = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "UTC",
});

function BirthDetails({ profile }: { profile: Profile }) {
  if (!profile.birth_date) {
    return <p className="mt-2 text-[14px] text-umber">Birth details were not recorded for this profile.</p>;
  }
  return (
    <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-[14px]">
      <dt className="font-serif-editorial italic text-umber">Born</dt>
      <dd className="m-0">
        {dateFormat.format(new Date(profile.birth_date + "T00:00:00Z"))}
        {profile.birth_time && ` · ${profile.birth_time}`}
      </dd>
      <dt className="font-serif-editorial italic text-umber">Place</dt>
      <dd className="m-0 break-words">{profile.birth_place}</dd>
    </dl>
  );
}

export function Home({ requested, startCreating }: { requested?: string; startCreating: boolean }) {
  const [profiles, setProfiles] = useState<Profile[]>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  const [open, setOpen] = useState<{ id: string; autoStart: boolean }>();
  const drawer = useRef<HTMLDialogElement>(null);
  const reportArea = useRef<HTMLDivElement>(null);
  // Remounting the form after each save clears it.
  const [formKey, setFormKey] = useState(0);
  const active = profiles?.find((p) => p.profile_id === open?.id);

  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      try {
        const list: Profile[] = await (await api("profiles", undefined, controller.signal)).json();
        setProfiles(list);
        if (!requested) return;
        if (list.some((p) => p.profile_id === requested)) setOpen({ id: requested, autoStart: false });
        else setError("This profile is unavailable. Choose another profile.");
      } catch (e) {
        if (!controller.signal.aborted) setError(message(e));
      }
    }
    load();
    return () => controller.abort();
  }, [requested, retry]);

  useEffect(() => {
    if (startCreating) drawer.current?.showModal();
  }, [startCreating]);

  useEffect(() => {
    if (open) reportArea.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [open]);

  async function logout() {
    try {
      await api("auth/logout", {});
      window.location.replace("/");
    } catch (e) {
      setError(message(e));
    }
  }

  function saved(profile: Profile) {
    setProfiles((list) => [profile, ...(list ?? []).filter((p) => p.profile_id !== profile.profile_id)]);
    setError("");
    setFormKey((key) => key + 1);
    drawer.current?.close();
  }

  const newProfileButton = (
    <button type="button" className={BRASS} onClick={() => drawer.current?.showModal()}>
      New birth profile
    </button>
  );

  return (
    <main className="min-h-svh overflow-x-clip bg-linen font-sans-warm text-charcoal">
      <header
        className="bg-obsidian text-parchment"
        style={{
          backgroundImage:
            "radial-gradient(ellipse 68% 80% at 76% 0%, rgba(196, 164, 108, 0.14) 0%, rgba(7, 8, 11, 0) 70%)",
        }}
      >
        <div className={WRAP + " flex items-center justify-between gap-4 border-b border-brass-light/20 py-6"}>
          <div className="flex items-center gap-3">
            <AstraEmblem className="size-5 text-brass-light" />
            <span className="font-calligraphic text-2xl tracking-[0.14em]">ASTRA</span>
          </div>
          <button
            type="button"
            onClick={logout}
            className="cursor-pointer rounded-none border border-brass-light/35 px-4 py-2 text-[13px] text-parchment/85 hover:border-brass-light"
          >
            Log out
          </button>
        </div>
        <div className={WRAP + " py-14 sm:py-20"}>
          <p className="font-sanskrit text-[15px] text-brass-light">स्वागतम् · Your charts</p>
          <h1 className="mt-4 font-serif-editorial text-4xl sm:text-[52px] font-normal leading-[1.1] tracking-normal">
            Welcome to your <em className="font-normal italic text-brass-light">life map.</em>
          </h1>
        </div>
      </header>

      <section className={WRAP + " py-12 sm:py-16"} aria-labelledby="profiles-title">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <h2 id="profiles-title" className="font-serif-editorial text-3xl font-normal tracking-normal">
            Saved birth <em className="font-normal italic text-brass">profiles</em>
          </h2>
          {newProfileButton}
        </div>

        {error && (
          <div role="alert" className="mb-6 flex flex-wrap items-center gap-3 text-[14px] text-[#9b2c1f]">
            <p>{error}</p>
            <button
              type="button"
              className="cursor-pointer rounded-none border border-charcoal/25 px-3 py-1.5 text-charcoal"
              onClick={() => {
                setError("");
                setRetry(retry + 1);
              }}
            >
              Try again
            </button>
          </div>
        )}

        {!profiles ? (
          !error && <p role="status" className="text-umber">Loading profiles…</p>
        ) : !profiles.length ? (
          <p className="border border-charcoal/15 bg-parchment p-8 text-umber">
            No profiles yet. Add your birth details to open your first life map.
          </p>
        ) : (
          <ul className="m-0 grid list-none grid-cols-1 gap-5 p-0 md:grid-cols-2">
            {profiles.map((profile) => (
              <li
                key={profile.profile_id}
                className={`flex flex-col border bg-parchment p-6 sm:p-7 ${
                  profile.profile_id === open?.id ? "border-brass" : "border-charcoal/15"
                }`}
              >
                <h3 className="m-0 break-words font-serif-editorial text-[27px] font-normal leading-tight">
                  {profile.label}
                </h3>
                <BirthDetails profile={profile} />
                <div className="mt-auto pt-6">
                  <button
                    type="button"
                    className={BRASS}
                    onClick={() => {
                      // Reopening the profile already on screen keeps its report.
                      if (profile.profile_id === open?.id) setOpen({ ...open });
                      else setOpen({ id: profile.profile_id, autoStart: true });
                    }}
                  >
                    Open Life Map
                  </button>
                  <nav
                    aria-label={`Chart services for ${profile.label}`}
                    className="mt-4 flex flex-wrap gap-2 border-t border-charcoal/12 pt-4"
                  >
                    {services.map((service) => (
                      <Link
                        key={service.slug}
                        href={serviceUrl(service.slug, profile.profile_id)}
                        className="group flex min-h-11 flex-auto items-center whitespace-nowrap justify-between gap-2 border border-brass/45 px-3 text-[13px] font-medium text-charcoal transition-colors hover:border-brass hover:bg-parchment-deep active:bg-brass-light/40 focus-visible:outline-brass"
                      >
                        {service.title}
                        <span aria-hidden="true" className="text-brass transition-transform group-hover:translate-x-0.5">→</span>
                      </Link>
                    ))}
                  </nav>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {active && open && (
        <div ref={reportArea}>
          <Report key={active.profile_id} profile={active} autoStart={open.autoStart} />
        </div>
      )}

      <dialog
        ref={drawer}
        aria-labelledby="new-profile-title"
        onClose={() => {
          if (startCreating) window.history.replaceState(null, "", "/services");
        }}
        className="m-0 ml-auto h-dvh max-h-none w-full max-w-[460px] overflow-y-auto border-0 border-l border-brass/40 bg-linen p-0 font-sans-warm text-charcoal [color-scheme:light] backdrop:bg-obsidian/70"
      >
        <div className="p-6 sm:p-8">
          <div className="mb-6 flex items-start justify-between gap-4 border-b border-charcoal/15 pb-5">
            <div>
              <p className="font-sanskrit text-[13px] text-brass">जन्म विवरण · Birth details</p>
              <h2 id="new-profile-title" className="font-serif-editorial text-3xl font-normal tracking-normal">
                New Birth Profile
              </h2>
            </div>
            <button
              type="button"
              onClick={() => drawer.current?.close()}
              className="cursor-pointer rounded-none border border-charcoal/25 px-3 py-1.5 text-[13px]"
            >
              Close
            </button>
          </div>
          <ProfileForm key={formKey} onSaved={saved} />
        </div>
      </dialog>
    </main>
  );
}

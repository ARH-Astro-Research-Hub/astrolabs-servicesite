"use client";
import { useEffect, useState, type FormEvent } from "react";
import { api, message, type Profile } from "./api";

const FORM = "grid gap-4";
const LABEL = "grid gap-1.5 font-serif-editorial italic text-[15px] text-umber";
const INPUT =
  "w-full min-h-11 rounded-none border border-charcoal/25 bg-parchment px-3 font-sans-warm not-italic text-[14.5px] " +
  "text-charcoal placeholder:text-umber/60 focus:border-brass focus-visible:outline-1 focus-visible:outline-offset-0 " +
  "focus-visible:outline-brass";
const PAIR = "grid grid-cols-1 sm:grid-cols-2 gap-4";
const HINT = "m-0 text-[13px] text-umber";
const LINK =
  "justify-self-start rounded-none border-0 p-0 cursor-pointer text-[13px] text-brass underline underline-offset-4";
const ERROR = "text-[13.5px] text-[#9b2c1f]";

type Place = {
  id: number;
  name: string;
  admin1: string;
  country: string;
  latitude: number;
  longitude: number;
  timezone: string;
};

function placeName(place: Place) {
  return [
    ...new Set([place.name, place.admin1, place.country].filter(Boolean)),
  ].join(", ");
}

export function ProfileForm({ onSaved }: { onSaved: (profile: Profile) => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [birthDate, setBirthDate] = useState("");
  const [birthTime, setBirthTime] = useState("");
  const [query, setQuery] = useState("");
  const [manual, setManual] = useState(false);
  const [place, setPlace] = useState<Place>();
  const [search, setSearch] = useState<{
    query: string;
    places?: Place[];
    error?: string;
  }>();
  const [resolution, setResolution] = useState<{
    key: string;
    offsets?: string[];
    error?: string;
  }>();
  const [choice, setChoice] = useState<{ key: string; offset: string }>();

  const term = query.trim();
  const shouldSearch = !manual && !place && term.length >= 2;
  const matches = search?.query === term ? search : undefined;
  const zone = place?.timezone;
  const offsetKey =
    zone && birthDate && birthTime
      ? [zone, birthDate, birthTime].join("|")
      : "";
  const timeResult = resolution?.key === offsetKey ? resolution : undefined;
  const offsets = timeResult?.offsets ?? [];
  const offset =
    offsets.length === 1
      ? offsets[0]
      : choice?.key === offsetKey
        ? choice.offset
        : "";

  useEffect(() => {
    if (!shouldSearch) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      try {
        const response = await api(
          "places?query=" + encodeURIComponent(term),
          undefined,
          controller.signal,
        );
        const places: Place[] = await response.json();
        if (!controller.signal.aborted) setSearch({ query: term, places });
      } catch (e) {
        if (!controller.signal.aborted)
          setSearch({ query: term, error: message(e) });
      }
    }, 300);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [shouldSearch, term]);

  useEffect(() => {
    if (!offsetKey || manual) return;
    const controller = new AbortController();
    async function resolve() {
      try {
        const response = await api(
          "places/offset",
          {
            birth_date: birthDate,
            birth_time: birthTime,
            timezone: zone,
          },
          controller.signal,
        );
        const offsets: string[] = await response.json();
        if (!controller.signal.aborted)
          setResolution({ key: offsetKey, offsets });
      } catch (e) {
        if (!controller.signal.aborted)
          setResolution({ key: offsetKey, error: message(e) });
      }
    }
    resolve();
    return () => controller.abort();
  }, [offsetKey, manual, birthDate, birthTime, zone]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!manual && (!place || !offset)) {
      setError("Select a birthplace and confirm its UTC offset.");
      return;
    }
    const values = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const result = await api("profiles", {
        label: values.get("label"),
        birth: {
          birth_date: birthDate,
          birth_time: birthTime,
          location_name: manual
            ? values.get("location_name")
            : placeName(place!),
          latitude: manual ? Number(values.get("latitude")) : place!.latitude,
          longitude: manual
            ? Number(values.get("longitude"))
            : place!.longitude,
          timezone_offset: manual ? values.get("timezone_offset") : offset,
        },
      });
      onSaved(await result.json());
    } catch (e) {
      setError(message(e));
      setBusy(false);
    }
  }

  function resetTime() {
    setChoice(undefined);
    setResolution(undefined);
    setError("");
  }

  return (
    <form className={FORM} onSubmit={save}>
      <fieldset disabled={busy} className="m-0 grid min-w-0 gap-4 border-0 p-0">
        <label className={LABEL}>
          Profile name
          <input className={INPUT} required name="label" placeholder="Self" maxLength={200} />
        </label>
        <div className={PAIR}>
          <label className={LABEL}>
            Birth date
            <input
              className={INPUT}
              required
              type="date"
              value={birthDate}
              max="9879-12-31"
              onChange={(e) => {
                setBirthDate(e.target.value);
                resetTime();
              }}
            />
          </label>
          <label className={LABEL}>
            Local birth time
            <input
              className={INPUT}
              required
              type="time"
              value={birthTime}
              onChange={(e) => {
                setBirthTime(e.target.value);
                resetTime();
              }}
            />
          </label>
        </div>
        <div className="grid gap-2">
          <label className={LABEL}>
            Birthplace
            <input
              className={INPUT}
              required
              name="location_name"
              autoComplete="off"
              value={query}
              placeholder={manual ? "City, country" : "Search for a city"}
              maxLength={manual || place ? 200 : 100}
              aria-describedby="place-status"
              onChange={(e) => {
                setQuery(e.target.value);
                setPlace(undefined);
                setSearch(undefined);
                resetTime();
              }}
            />
          </label>
          <div id="place-status" className={HINT} role="status">
            {shouldSearch &&
              (!matches
                ? "Searching for places…"
                : matches.error ||
                  (!matches.places?.length
                    ? "No matching places. Try a nearby city or enter coordinates manually."
                    : ""))}
            {!manual && place && (
              <span>
                {place.latitude.toFixed(4)}, {place.longitude.toFixed(4)} ·{" "}
                {place.timezone}
                {offset && <> · UTC{offset}</>}
              </span>
            )}
          </div>
          {shouldSearch && !!matches?.places?.length && (
            <ul className="m-0 list-none border border-charcoal/15 bg-parchment p-0" aria-label="Matching birthplaces">
              {matches.places.map((item) => (
                <li key={item.id} className="border-b border-charcoal/10 last:border-b-0">
                  <button
                    type="button"
                    className="w-full cursor-pointer rounded-none border-0 px-3 py-2.5 text-left text-[14px] hover:bg-parchment-deep"
                    onClick={() => {
                      setPlace(item);
                      setQuery(placeName(item));
                      resetTime();
                    }}
                  >
                    {placeName(item)}
                  </button>
                </li>
              ))}
            </ul>
          )}
          {!manual && place && offsetKey && !timeResult && (
            <p className={HINT} role="status">
              Finding the UTC offset at birth…
            </p>
          )}
          {!manual && timeResult?.error && (
            <p className={ERROR} role="alert">
              {timeResult.error}
            </p>
          )}
          {!manual && offsets.length > 1 && (
            <label className={LABEL}>
              This time occurred twice when clocks changed. Choose the recorded
              offset.
              <select
                className={INPUT}
                required
                value={offset}
                onChange={(e) =>
                  setChoice({ key: offsetKey, offset: e.target.value })
                }
              >
                <option value="">Choose a UTC offset</option>
                {offsets.map((value) => (
                  <option key={value} value={value}>
                    UTC{value}
                  </option>
                ))}
              </select>
            </label>
          )}
          <button
            type="button"
            className={LINK}
            onClick={() => {
              setManual(!manual);
              setError("");
            }}
          >
            {manual ? "Use place finder" : "Enter coordinates manually"}
          </button>
          {!manual && (
            <span className="text-[12px] text-umber">
              Place data from <a className="underline" href="https://www.geonames.org/">GeoNames</a>
            </span>
          )}
        </div>
        {manual && (
          <>
            <div className={PAIR}>
              <label className={LABEL}>
                Latitude
                <input
              className={INPUT}
                  required
                  name="latitude"
                  type="number"
                  min="-90"
                  max="90"
                  step="any"
                  defaultValue={place?.latitude}
                />
              </label>
              <label className={LABEL}>
                Longitude
                <input
              className={INPUT}
                  required
                  name="longitude"
                  type="number"
                  min="-180"
                  max="180"
                  step="any"
                  defaultValue={place?.longitude}
                />
              </label>
            </div>
            <label className={LABEL}>
              UTC offset at birth
              <input
              className={INPUT}
                required
                name="timezone_offset"
                placeholder="+05:30"
                maxLength={6}
                pattern={String.raw`[+\-]((0[0-9]|1[0-3]):[0-5][0-9]|14:00)`}
                defaultValue={offset}
              />
            </label>
            <small className={HINT}>
              Use the local offset on the birth date, including daylight saving.
            </small>
          </>
        )}
      </fieldset>
      {error && (
        <p className={ERROR} role="alert">
          {error}
        </p>
      )}
      <button
        className="min-h-12 cursor-pointer rounded-none border-0 bg-brass-light text-[14px] font-medium text-obsidian hover:bg-brass-hover disabled:cursor-wait"
        disabled={busy || (!manual && !!place && !offset)}
      >
        {busy ? "Calculating your chart…" : "Save birth profile"}
      </button>
    </form>
  );
}

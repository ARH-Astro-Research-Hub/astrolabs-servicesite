export type Profile = {
  profile_id: string;
  label: string;
  birth_date?: string | null;
  birth_time?: string | null;
  birth_place?: string | null;
};
export type Position = {
  rashi: string;
  rashi_num: number;
  degree_in_rashi: number;
  nakshatra: string;
  pada: number;
};
export type Planet = Position & {
  name: string;
  house: number;
  is_retrograde: boolean;
};
export type House = {
  house_num: number;
  rashi: string;
  lord: string;
  planets: string[];
  cusp_longitude: number;
};
export type Period = {
  planet: string;
  start: string;
  end: string;
  sub_periods: Period[];
};
export type Chart = {
  lagna: Position;
  planets: Record<string, Planet>;
  houses: Record<string, House>;
  dasha_tree: Period[];
  bav: Record<string, number[]>;
  sav: number[];
};
export type Saved = Profile & { chart: { ayanamsa: string; data: Chart } };
export const services = [
  {
    slug: "birth-chart",
    title: "Birth chart",
    description: "Planets, houses and ascendant",
  },
  {
    slug: "dasha-timeline",
    title: "Dasha timeline",
    description: "Explore planetary periods",
  },
  {
    slug: "ashtakavarga",
    title: "Ashtakavarga",
    description: "Compare sign and planet scores",
  },
];
export async function api(
  path: string,
  payload?: unknown,
  signal?: AbortSignal,
) {
  const response = await fetch("/api/v1/" + path, {
    method: payload === undefined ? "GET" : "POST",
    cache: "no-store",
    signal,
    headers:
      payload === undefined ? {} : { "Content-Type": "application/json" },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  });
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("auth/"))
      window.location.replace("/");
    const error = await response.json().catch(() => ({}));
    throw new Error(
      typeof error.detail === "string"
        ? error.detail
        : "Check the details and try again.",
    );
  }
  return response;
}
export function message(error: unknown) {
  return error instanceof Error ? error.message : "Please try again.";
}
export function serviceUrl(slug: string, id?: string) {
  return (
    "/services" +
    (slug ? "/" + slug : "") +
    (id ? "?profile=" + encodeURIComponent(id) : "")
  );
}

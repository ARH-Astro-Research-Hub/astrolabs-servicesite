import type { Chart, Period } from "./api";

export const SIGNS = [
  "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo",
  "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
];
export const SIGNS_SANSKRIT = [
  "मेष", "वृषभ", "मिथुन", "कर्क", "सिंह", "कन्या",
  "तुला", "वृश्चिक", "धनु", "मकर", "कुम्भ", "मीन",
];
export const GRAHAS: Record<string, { short: string; sanskrit: string }> = {
  Sun: { short: "Su", sanskrit: "सूर्य" },
  Moon: { short: "Mo", sanskrit: "चन्द्र" },
  Mars: { short: "Ma", sanskrit: "मंगल" },
  Mercury: { short: "Me", sanskrit: "बुध" },
  Jupiter: { short: "Ju", sanskrit: "गुरु" },
  Venus: { short: "Ve", sanskrit: "शुक्र" },
  Saturn: { short: "Sa", sanskrit: "शनि" },
  Rahu: { short: "Ra", sanskrit: "राहु" },
  Ketu: { short: "Ke", sanskrit: "केतु" },
};
export const DOMAINS = [
  "Identity & Vitality", "Wealth & Retention", "Initiative & Craft", "Home & Roots",
  "Creativity & Focus", "Routine & Service", "Partnerships", "Depth & Research",
  "Direction & Dharma", "Career & Authority", "Gains & Networks", "Solitude & Outflow",
];

/**
 * Owner-approved normalisation: 50 is the average sign of the same bindu table,
 * so SAV and each planet's BAV (which have different totals) compare directly.
 * score = 50 × bindus ÷ (table total ÷ 12), capped at 100.
 */
export function binduScore(bindus: number, table: number[]) {
  const total = table.reduce((sum, value) => sum + value, 0);
  return Math.min(100, Math.round((50 * 12 * bindus) / total));
}

/** Playbook thresholds on raw SAV bindus. */
export const strength = (bindus: number) =>
  bindus >= 30 ? "strong" : bindus <= 25 ? "weak" : "steady";

export type HouseReading = {
  num: number;
  rashiNum: number;
  rashi: string;
  lord: string;
  domain: string;
  bindus: number;
  score: number;
  planets: string[];
};

export function houseReadings(chart: Chart): HouseReading[] {
  return DOMAINS.map((domain, index) => {
    // SAV is Aries-first; whole-sign houses advance from the Lagna sign.
    const sign = (chart.lagna.rashi_num - 1 + index) % 12;
    const house = chart.houses[String(index + 1)];
    return {
      num: index + 1,
      rashiNum: sign + 1,
      rashi: SIGNS[sign],
      lord: house.lord,
      domain,
      bindus: chart.sav[sign],
      score: binduScore(chart.sav[sign], chart.sav),
      planets: house.planets.filter((name) => name in GRAHAS),
    };
  });
}

export type Phase = {
  /** Position relative to the running Antardasha: -1 previous, 0 current, 1+ upcoming. */
  offset: number;
  id: string;
  maha: string;
  antar: string;
  label: string;
  sanskrit: string;
  range: string;
  start: number;
  end: number;
  house?: number;
  rashi?: string;
  bindus?: number;
  score?: number;
};

const monthYear = new Intl.DateTimeFormat("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
export const formatMonth = (time: number) => monthYear.format(time);

/** The previous, current and next two Antardashas from the saved dasha tree. */
export function dashaPhases(chart: Chart, now: number): Phase[] {
  const all = chart.dasha_tree
    .flatMap((maha: Period) => maha.sub_periods.map((antar) => ({ maha: maha.planet, antar })))
    .sort((a, b) => Date.parse(a.antar.start) - Date.parse(b.antar.start));
  const current = all.findIndex(({ antar }) => Date.parse(antar.start) <= now && now < Date.parse(antar.end));
  if (current < 0) return [];
  return all.slice(Math.max(0, current - 1), current + 3).map(({ maha, antar }, i) => {
    const planet = chart.planets[antar.planet];
    const bindus = planet ? chart.sav[planet.rashi_num - 1] : undefined;
    const start = Date.parse(antar.start);
    const end = Date.parse(antar.end);
    return {
      offset: i - Math.min(1, current),
      id: maha + "-" + antar.planet + "-" + antar.start,
      maha,
      antar: antar.planet,
      label: maha + " / " + antar.planet,
      sanskrit: (GRAHAS[maha]?.sanskrit ?? maha) + " · " + (GRAHAS[antar.planet]?.sanskrit ?? antar.planet),
      range: formatMonth(start) + " – " + formatMonth(end),
      start,
      end,
      house: planet?.house,
      rashi: planet?.rashi,
      bindus,
      score: bindus === undefined ? undefined : binduScore(bindus, chart.sav),
    };
  });
}

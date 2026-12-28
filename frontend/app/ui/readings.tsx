"use client";
import { useState, type ReactNode } from "react";
import { type Chart, type Period, type Planet, type Saved } from "./api";
import { SIGNS } from "./report-data";
import { HOUSE_SHAPES } from "./report-widgets";

// South Indian layout starts with Pisces at top left and proceeds clockwise.
const signCells = [
  [1, 2],
  [1, 3],
  [1, 4],
  [2, 4],
  [3, 4],
  [4, 4],
  [4, 3],
  [4, 2],
  [4, 1],
  [3, 1],
  [2, 1],
  [1, 1],
];
const classical = ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"];
const bodies = [...classical, "Rahu", "Ketu", "Uranus", "Neptune", "Pluto"];
const degree = (n: number) => n.toFixed(2) + "°";
const dateFmt = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const date = (value: string) => dateFmt.format(new Date(value.slice(0, 10) + "T00:00:00Z"));
const isCurrent = (p: Period) => Date.parse(p.start) <= Date.now() && Date.now() < Date.parse(p.end);
const short = (planet: Planet) => planet.name.slice(0, 2);

const chartBodies = (chart: Chart) =>
  bodies.map((name) => chart.planets?.[name]).filter((p): p is Planet => !!p);

const CARD = "min-w-0 border border-charcoal/15 bg-parchment p-4 sm:p-7";
const TH = "border-b border-charcoal/15 py-2.5 pr-1.5 sm:pr-3 text-left font-serif-editorial text-[14px] font-normal italic text-umber";
const TD = "border-b border-charcoal/10 py-2.5 pr-1.5 sm:pr-3 align-top";

function Title({ id, children, aside }: { id?: string; children: ReactNode; aside?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-baseline justify-between gap-3">
      <h2 id={id} className="font-serif-editorial text-2xl font-normal tracking-normal">{children}</h2>
      {aside && <span className="font-serif-editorial italic text-[14px] text-umber">{aside}</span>}
    </div>
  );
}

function Toggle<T extends string>({ label, options, value, onChange }: {
  label: string;
  options: { value: T; label: string }[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex border border-charcoal/20 bg-parchment-deep p-0.5">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={value === option.value}
          onClick={() => onChange(option.value)}
          className={`min-h-10 cursor-pointer rounded-none border-0 px-4 text-[13px] transition-colors ${
            value === option.value ? "bg-charcoal text-parchment" : "text-umber hover:text-charcoal"
          }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}

/** Fixed signs, Pisces at top left, clockwise. */
function SouthGrid({ label, center, cell, highlight }: {
  label: string;
  center: ReactNode;
  cell: (signIndex: number) => ReactNode;
  highlight?: number;
}) {
  return (
    <ol
      aria-label={label}
      className="m-0 mx-auto grid aspect-square w-full max-w-[420px] list-none grid-cols-4 grid-rows-4 gap-px border border-brass bg-brass p-0"
    >
      <li className="col-start-2 col-end-4 row-start-2 row-end-4 flex flex-col items-center justify-center bg-parchment text-center">
        {center}
      </li>
      {SIGNS.map((sign, i) => (
        <li
          key={sign}
          className={`flex min-w-0 flex-col items-center justify-center p-1 text-center ${
            i === highlight ? "bg-[#e6d8bc]" : "bg-parchment"
          }`}
          style={{ gridRow: signCells[i][0], gridColumn: signCells[i][1] }}
        >
          <span aria-hidden="true" className="font-serif-editorial italic text-[13px] text-umber">
            {sign.slice(0, 3)}
          </span>
          {cell(i)}
        </li>
      ))}
    </ol>
  );
}

function SouthChart({ chart }: { chart: Chart }) {
  const planets = chartBodies(chart);
  return (
    <SouthGrid
      label="South Indian birth chart"
      highlight={chart.lagna.rashi_num - 1}
      center={
        <>
          <span className="font-serif-editorial italic text-[14px] text-umber">Ascendant</span>
          <strong className="font-serif-editorial text-2xl font-medium sm:text-3xl">{chart.lagna.rashi}</strong>
          <span className="text-[13px] text-brass">{degree(chart.lagna.degree_in_rashi)}</span>
        </>
      }
      cell={(i) => {
        const here = planets.filter((p) => p.rashi === SIGNS[i]);
        return (
          <>
            <span aria-hidden="true" className="font-serif-editorial text-[15px] font-semibold leading-tight">
              {here.map(short).join(" · ")}
            </span>
            <span className="sr-only">
              {SIGNS[i] + (i === chart.lagna.rashi_num - 1 ? ", ascendant" : "") +
                (here.length ? ": " + here.map((p) => p.name).join(", ") : ": no planets")}
            </span>
          </>
        );
      }}
    />
  );
}

/** Fixed houses, first house at the top; the numbers are sign numbers. */
function NorthChart({ chart }: { chart: Chart }) {
  const planets = chartBodies(chart);
  return (
    <svg
      viewBox="-4 -4 308 308"
      className="mx-auto h-auto w-full max-w-[420px]"
      role="img"
      aria-label={
        `North Indian birth chart, ${chart.lagna.rashi} ascendant. ` +
        planets.map((p) => `${p.name} in house ${p.house}`).join(", ")
      }
    >
      {HOUSE_SHAPES.map((shape, index) => {
        const names = planets.filter((p) => p.house === index + 1).map(short);
        const rows = Array.from({ length: Math.ceil(names.length / shape.row) }, (_, i) =>
          names.slice(i * shape.row, (i + 1) * shape.row).join(" · "),
        );
        return (
          <g key={shape.pts}>
            <polygon points={shape.pts} fill={index === 0 ? "#E6D8BC" : "#F3EDE2"} stroke="#8C6F3E" />
            <text x={shape.rx} y={shape.ry} textAnchor="middle" fontSize="10" className="fill-brass font-serif-editorial">
              {((chart.lagna.rashi_num - 1 + index) % 12) + 1}
            </text>
            {rows.map((row, i) => (
              <text
                key={row}
                x={shape.lx}
                y={shape.ly + (i - (rows.length - 1) / 2) * 13}
                textAnchor="middle"
                fontSize="12.5"
                className="fill-charcoal font-serif-editorial font-semibold"
              >
                {row}
              </text>
            ))}
          </g>
        );
      })}
    </svg>
  );
}

export function BirthChart({ saved }: { saved: Saved }) {
  const { data: chart, ayanamsa } = saved.chart;
  const [style, setStyle] = useState<"north" | "south">("north");
  const [table, setTable] = useState<"planets" | "houses">("planets");
  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
      <section className={CARD}>
        <Title aside={`D1 · ${ayanamsa}`}>Rashi chart</Title>
        <div className="mb-5">
          <Toggle
            label="Chart style"
            value={style}
            onChange={setStyle}
            options={[{ value: "north", label: "North Indian" }, { value: "south", label: "South Indian" }]}
          />
        </div>
        {style === "north" ? <NorthChart chart={chart} /> : <SouthChart chart={chart} />}
        <p className="mt-5 border-t border-charcoal/12 pt-4 text-[14px] text-umber">
          Ascendant {chart.lagna.rashi} {degree(chart.lagna.degree_in_rashi)} · {chart.lagna.nakshatra}, Pada{" "}
          {chart.lagna.pada}
          {style === "north" && " · Numbers are signs (1 = Aries)"}
        </p>
      </section>
      <section className={CARD}>
        <div className="mb-4">
          <Toggle
            label="Placement view"
            value={table}
            onChange={setTable}
            options={[{ value: "planets", label: "Planets" }, { value: "houses", label: "Houses" }]}
          />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-[13px] sm:text-[14px]">
            <thead>
              <tr>
                {(table === "planets" ? ["Planet", "Sign", "House", "Nakshatra"] : ["House", "Sign", "Lord", "Occupants"]).map(
                  (heading) => <th key={heading} className={TH}>{heading}</th>,
                )}
              </tr>
            </thead>
            <tbody>
              {table === "planets"
                ? chartBodies(chart).map((p) => (
                    <tr key={p.name}>
                      <th className={TD + " text-left font-medium"}>
                        {p.name}
                        {p.is_retrograde && <abbr title="Retrograde" className="text-brass no-underline"> ℞</abbr>}
                      </th>
                      <td className={TD}>
                        {p.rashi}
                        <div className="text-[12px] text-umber">{degree(p.degree_in_rashi)}</div>
                      </td>
                      <td className={TD}>{p.house}</td>
                      <td className={TD}>
                        {p.nakshatra}
                        <div className="text-[12px] text-umber">Pada {p.pada}</div>
                      </td>
                    </tr>
                  ))
                : Object.values(chart.houses).map((h) => (
                    <tr key={h.house_num}>
                      <th className={TD + " text-left font-medium"}>{h.house_num}</th>
                      <td className={TD}>{h.rashi}</td>
                      <td className={TD}>{h.lord}</td>
                      <td className={TD}>{h.planets.join(", ") || "—"}</td>
                    </tr>
                  ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

function PeriodRow({ period, level }: { period: Period; level: number }) {
  const [open, setOpen] = useState(level === 0 && isCurrent(period));
  const children = period.sub_periods.length > 0;
  const current = isCurrent(period);
  const row = `flex w-full items-center gap-3 rounded-none border-0 py-3 pr-2 text-left ${
    current ? "bg-parchment-deep" : ""
  }`;
  const content = (
    <>
      <span className={"pl-3 font-serif-editorial " + (level === 0 ? "text-2xl" : "text-lg")}>{period.planet}</span>
      {current && <span className="border border-brass px-2 text-[11px] text-brass">Current</span>}
      <span className="ml-auto text-right text-[13px] text-umber">
        {date(period.start)} – {date(period.end)}
      </span>
      <span aria-hidden="true" className={`w-4 shrink-0 text-center text-brass ${open ? "rotate-180" : ""}`}>
        {children ? "⌄" : ""}
      </span>
    </>
  );
  return (
    <li className="border-b border-charcoal/10">
      {children ? (
        <button
          type="button"
          className={row + " cursor-pointer hover:bg-parchment-deep"}
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {content}
        </button>
      ) : (
        <div className={row}>{content}</div>
      )}
      {children && open && (
        <ol
          aria-label={level === 0 ? "Antardashas" : "Pratyantardashas"}
          className="m-0 ml-3 list-none border-l border-brass/40 p-0 sm:ml-5"
        >
          {period.sub_periods.map((p) => (
            <PeriodRow key={p.start + p.planet} period={p} level={level + 1} />
          ))}
        </ol>
      )}
    </li>
  );
}

export function DashaTimeline({ periods }: { periods: Period[] }) {
  const major = periods.find(isCurrent);
  const minor = major?.sub_periods.find(isCurrent);
  const third = minor?.sub_periods.find(isCurrent);
  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,2fr)]">
      <aside className="border border-brass-light/30 bg-obsidian p-6 text-parchment sm:p-7">
        <h2 className="font-serif-editorial text-[15px] font-normal italic text-brass-light">Current period</h2>
        {major ? (
          <>
            <p className="mt-2 font-serif-editorial text-5xl">{major.planet}</p>
            <p className="text-[13px] text-parchment/65">{date(major.start)} – {date(major.end)}</p>
            <dl className="mt-5 border-t border-brass-light/20">
              {[{ label: "Antardasha", period: minor }, { label: "Pratyantardasha", period: third }].map(
                ({ label, period }) =>
                  period && (
                    <div key={label} className="border-b border-brass-light/20 py-3">
                      <dt className="text-[12px] text-parchment/65">{label}</dt>
                      <dd className="m-0 font-serif-editorial text-2xl">{period.planet}</dd>
                      <dd className="m-0 text-[12px] text-parchment/65">
                        {date(period.start)} – {date(period.end)}
                      </dd>
                    </div>
                  ),
              )}
            </dl>
          </>
        ) : (
          <p className="mt-2">Today falls outside this saved timeline.</p>
        )}
      </aside>
      <section className={CARD}>
        <Title aside="Vimshottari">Major periods</Title>
        <ol className="m-0 list-none border-t border-charcoal/10 p-0">
          {periods.map((p) => (
            <PeriodRow key={p.start + p.planet} period={p} level={0} />
          ))}
        </ol>
      </section>
    </div>
  );
}

export function Ashtakavarga({ chart }: { chart: Chart }) {
  const [planet, setPlanet] = useState("");
  const scores = planet ? chart.bav[planet] : chart.sav;
  const total = scores.reduce((sum, score) => sum + score, 0);
  const scale = planet ? 8 : Math.max(...chart.sav);
  const name = planet || "All planets";
  return (
    <div className="grid grid-cols-1 gap-6">
      <label className="grid max-w-xs gap-1.5 font-serif-editorial italic text-[15px] text-umber">
        Calculation
        <select
          value={planet}
          onChange={(e) => setPlanet(e.target.value)}
          className="min-h-11 rounded-none border border-charcoal/25 bg-parchment px-3 font-sans-warm not-italic text-[14.5px] text-charcoal [color-scheme:light]"
        >
          <option value="">All planets · SAV</option>
          {classical.map((p) => (
            <option key={p} value={p}>{p} · BAV</option>
          ))}
        </select>
      </label>
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2">
        <section className={CARD} aria-labelledby="score-grid-title">
          <Title id="score-grid-title" aside="South Indian layout">Sign grid</Title>
          <SouthGrid
            label={`${name} bindus by sign`}
            center={
              <>
                <span className="font-serif-editorial italic text-[14px] text-umber">{name}</span>
                <strong className="font-serif-editorial text-4xl font-medium">{total}</strong>
                <span className="text-[13px] text-brass">Total bindus</span>
              </>
            }
            cell={(i) => (
              <>
                <span className="sr-only">{SIGNS[i]}</span>
                <strong className="font-serif-editorial text-2xl font-medium">{scores[i]}</strong>
              </>
            )}
          />
          <p className="mt-5 border-t border-charcoal/12 pt-4 text-[14px] text-umber">
            {planet
              ? `Points contributed by ${planet} across the twelve signs.`
              : "Combined points from the seven classical planets across the twelve signs."}
          </p>
        </section>
        <section className={CARD} aria-label="Bindu bar chart">
          <Title aside="Bindus by sign">{name}</Title>
          <ol className="m-0 list-none p-0">
            {SIGNS.map((sign, i) => (
              <li key={sign} className="grid grid-cols-[6.5rem_minmax(0,1fr)_2rem] items-center gap-3 py-2 text-[14px]">
                <span>{sign}</span>
                <div className="h-1 bg-charcoal/10" aria-hidden="true">
                  <div className="h-full bg-brass" style={{ width: `${(100 * scores[i]) / scale}%` }} />
                </div>
                <strong className="text-right font-serif-editorial text-[17px] font-medium">{scores[i]}</strong>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}

"use client";
import { useState } from "react";
import { type Chart, type Period, type Planet, type Saved } from "./api";
import { Icon } from "./icons";

const signs = [
  "Aries",
  "Taurus",
  "Gemini",
  "Cancer",
  "Leo",
  "Virgo",
  "Libra",
  "Scorpio",
  "Sagittarius",
  "Capricorn",
  "Aquarius",
  "Pisces",
];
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
const classical = [
  "Sun",
  "Moon",
  "Mars",
  "Mercury",
  "Jupiter",
  "Venus",
  "Saturn",
];
const bodies = [...classical, "Rahu", "Ketu", "Uranus", "Neptune", "Pluto"];
const degree = (n: number) => n.toFixed(2) + "°";
const dateFmt = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});
const date = (value: string) =>
  dateFmt.format(new Date(value.slice(0, 10) + "T00:00:00Z"));
const isCurrent = (p: Period) =>
  Date.parse(p.start) <= Date.now() && Date.now() < Date.parse(p.end);

const chartBodies = (chart: Chart) =>
  bodies
    .map((name) => chart.planets?.[name])
    .filter((p): p is Planet => !!p);

/** South Indian D1 grid built only from the saved chart's sign placements. */
export function RashiGrid({ chart }: { chart: Chart }) {
  const planets = chartBodies(chart);
  return (
    <div
      className="sign-chart"
      role="group"
      aria-label="South Indian birth chart"
    >
      <div className="chart-center">
        <span>Ascendant</span>
        <strong>{chart.lagna.rashi}</strong>
        <small>{degree(chart.lagna.degree_in_rashi)}</small>
      </div>
      {signs.map((sign, i) => {
        const here = planets.filter((p) => p.rashi === sign);
        return (
          <div
            key={sign}
            className={"sign-cell " + (sign === chart.lagna.rashi ? "asc" : "")}
            style={{ gridRow: signCells[i][0], gridColumn: signCells[i][1] }}
          >
            <small aria-hidden="true">{sign.slice(0, 3)}</small>
            <span aria-hidden="true">
              {here.map((p) => p.name.slice(0, 2)).join(" · ")}
            </span>
            <span className="sr-only">
              {sign +
                (sign === chart.lagna.rashi ? ", ascendant" : "") +
                (here.length
                  ? ": " + here.map((p) => p.name).join(", ")
                  : ": no planets")}
            </span>
          </div>
        );
      })}
    </div>
  );
}

/** Current Vimshottari periods read from the saved dasha tree (no new math). */
export function CurrentDasha({ periods }: { periods: Period[] }) {
  const major = periods.find(isCurrent);
  const minor = major?.sub_periods.find(isCurrent);
  const third = minor?.sub_periods.find(isCurrent);
  const rows = [
    ["Mahadasha", major],
    ["Antardasha", minor],
    ["Pratyantardasha", third],
  ] as const;
  if (!major)
    return <p className="muted">Today falls outside this saved timeline.</p>;
  return (
    <dl className="dasha-now">
      {rows.map(
        ([label, p]) =>
          p && (
            <div key={label}>
              <dt>{label}</dt>
              <dd>
                <strong>{p.planet}</strong>
                <small>
                  {date(p.start)} – {date(p.end)}
                </small>
              </dd>
            </div>
          ),
      )}
    </dl>
  );
}

/** Sarvashtakavarga bindus per sign, exactly as saved. */
export function SavBars({ sav }: { sav: number[] }) {
  if (sav.length !== 12)
    return <p className="muted">Sarvashtakavarga is unavailable.</p>;
  const scale = Math.max(...sav, 1);
  return (
    <ol className="scores" aria-label="Sarvashtakavarga bindus by sign">
      {signs.map((s, i) => (
        <li key={s}>
          <span>{s}</span>
          <div className="track" aria-hidden="true">
            <i style={{ width: (100 * sav[i]) / scale + "%" }} />
          </div>
          <strong>{sav[i]}</strong>
        </li>
      ))}
    </ol>
  );
}

export function BirthChart({ saved }: { saved: Saved }) {
  const { data: chart, ayanamsa } = saved.chart;
  const [showHouses, setShowHouses] = useState(false);
  const planets = chartBodies(chart);
  return (
    <div className="reading-grid">
      <section className="chart-panel">
        <div className="section-title">
          <h2>Rashi chart</h2>
          <span>D1 · {ayanamsa}</span>
        </div>
        <RashiGrid chart={chart} />
        <div className="chart-note">
          <span>Rising nakshatra</span>
          <strong>
            {chart.lagna.nakshatra} · Pada {chart.lagna.pada}
          </strong>
        </div>
      </section>
      <section className="placements">
        <div className="switches" aria-label="Placement view">
          <button
            aria-pressed={!showHouses}
            onClick={() => setShowHouses(false)}
          >
            Planets
          </button>
          <button aria-pressed={showHouses} onClick={() => setShowHouses(true)}>
            Houses
          </button>
        </div>
        {showHouses ? (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>House</th>
                  <th>Sign</th>
                  <th>Lord</th>
                  <th>Occupants</th>
                </tr>
              </thead>
              <tbody>
                {Object.values(chart.houses).map((h) => (
                  <tr key={h.house_num}>
                    <th>{h.house_num}</th>
                    <td>{h.rashi}</td>
                    <td>{h.lord}</td>
                    <td>{h.planets.join(", ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Planet</th>
                  <th>Sign</th>
                  <th>House</th>
                  <th>Nakshatra</th>
                </tr>
              </thead>
              <tbody>
                {planets.map((p) => (
                  <tr key={p.name}>
                    <th>
                      {p.name}
                      {p.is_retrograde && <abbr title="Retrograde"> ℞</abbr>}
                    </th>
                    <td>
                      {p.rashi}
                      <small>{degree(p.degree_in_rashi)}</small>
                    </td>
                    <td>{p.house}</td>
                    <td>
                      {p.nakshatra}
                      <small>Pada {p.pada}</small>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function PeriodRow({ period, level }: { period: Period; level: number }) {
  const [open, setOpen] = useState(level === 0 && isCurrent(period));
  const children = period.sub_periods.length > 0;
  const content = (
    <>
      <span className="period-planet">
        {period.planet}
        {isCurrent(period) && <small>Current</small>}
      </span>
      <span className="period-dates">
        {date(period.start)} – {date(period.end)}
      </span>
    </>
  );
  return (
    <li className={"period level-" + level}>
      {children ? (
        <button
          className="period-row"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {content}
          <Icon name="down" />
        </button>
      ) : (
        <div className="period-row">{content}</div>
      )}
      {children && open && (
        <ol aria-label={level === 0 ? "Antardashas" : "Pratyantardashas"}>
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
    <div className="reading-grid timeline-grid">
      <aside className="reading-panel">
        <h2>Current period</h2>
        {major ? (
          <>
            <p className="display-name">{major.planet}</p>
            <p>
              {date(major.start)} – {date(major.end)}
            </p>
            <dl>
              {[
                ["Antardasha", minor],
                ["Pratyantardasha", third],
              ].map(
                ([label, p]) =>
                  p &&
                  typeof p !== "string" && (
                    <div key={String(label)}>
                      <dt>{String(label)}</dt>
                      <dd>{p.planet}</dd>
                    </div>
                  ),
              )}
            </dl>
          </>
        ) : (
          <p>Today falls outside this saved timeline.</p>
        )}
      </aside>
      <section>
        <div className="section-title">
          <h2>Major periods</h2>
          <span>Vimshottari</span>
        </div>
        <ol className="timeline">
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
  return (
    <div className="reading-grid score-grid">
      <div className="score-summary">
        <aside className="reading-panel">
          <h2>Score view</h2>
          <label className="score-select">
            Calculation
            <select value={planet} onChange={(e) => setPlanet(e.target.value)}>
              <option value="">All planets · SAV</option>
              {classical.map((p) => (
                <option key={p} value={p}>
                  {p} · BAV
                </option>
              ))}
            </select>
          </label>
          <dl>
            <div>
              <dt>Total bindus</dt>
              <dd className="display-name">{total}</dd>
            </div>
          </dl>
          <p>
            {planet
              ? "Points contributed by " + planet + " across the twelve signs."
              : "Combined points from the seven classical planets across the twelve signs."}
          </p>
        </aside>
        <section aria-labelledby="score-grid-title">
          <div className="section-title">
            <h2 id="score-grid-title">Sign grid</h2>
            <span>South Indian layout</span>
          </div>
          <ol className="sign-chart bindu-grid">
            <li className="chart-center">
              <span>{planet || "All planets"}</span>
              <strong>{total}</strong>
              <small>Total bindus</small>
            </li>
            {signs.map((sign, i) => (
              <li
                key={sign}
                className="sign-cell"
                style={{
                  gridRow: signCells[i][0],
                  gridColumn: signCells[i][1],
                }}
              >
                <small>
                  <abbr title={sign}>{sign.slice(0, 3)}</abbr>
                </small>
                <strong>{scores[i]}</strong>
              </li>
            ))}
          </ol>
        </section>
      </div>
      <section aria-label="Bindu bar chart">
        <div className="section-title">
          <h2>{planet || "All planets"}</h2>
          <span>Bindus by sign</span>
        </div>
        <ol className="scores">
          {signs.map((s, i) => (
            <li key={s}>
              <span>{s}</span>
              <div className="track" aria-hidden="true">
                <i style={{ width: (100 * scores[i]) / scale + "%" }} />
              </div>
              <strong>{scores[i]}</strong>
            </li>
          ))}
        </ol>
      </section>
    </div>
  );
}

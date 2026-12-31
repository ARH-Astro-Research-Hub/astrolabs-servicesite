"use client";
import { useState, type KeyboardEvent, type ReactNode } from "react";
import { strength, type HouseReading, type Phase } from "./report-data";

const CARD = "border border-charcoal/15";

export function AstraEmblem({ className = "w-5 h-5" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" className={className} aria-hidden="true">
      <path
        d="M12 2L13.8 10.2L22 12L13.8 13.8L12 22L10.2 13.8L2 12L10.2 10.2L12 2Z"
        stroke="currentColor"
        strokeWidth="1.15"
      />
      <circle cx="12" cy="12" r="1.4" fill="currentColor" />
    </svg>
  );
}

export function SectionHeading({ numeral, sanskrit, label, theme = "light" }: {
  numeral: string;
  sanskrit?: string;
  label: string;
  theme?: "light" | "dark";
}) {
  const isDark = theme === "dark";
  return (
    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1 mb-5">
      <span className={`font-calligraphic text-lg leading-none ${isDark ? "text-brass-light" : "text-brass"}`}>
        {numeral}
      </span>
      <span className={`w-6 h-[1px] self-center ${isDark ? "bg-brass-light/50" : "bg-brass/50"}`} />
      {sanskrit && (
        <>
          <span className={`font-sanskrit text-[14px] ${isDark ? "text-brass-light/90" : "text-brass"}`}>
            {sanskrit}
          </span>
          <span className={isDark ? "text-brass-light/40" : "text-brass/40"}>·</span>
        </>
      )}
      <span className={`font-serif-editorial italic text-[17px] ${isDark ? "text-parchment/80" : "text-umber"}`}>
        {label}
      </span>
    </div>
  );
}

export function ChartNotesDrawer({ notes, theme = "light" }: { notes: string[]; theme?: "light" | "dark" }) {
  const [open, setOpen] = useState(false);
  const isDark = theme === "dark";
  const unique = [...new Set(notes)];
  if (!unique.length) return null;

  return (
    <div className="mt-4">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className={`inline-flex items-center gap-1.5 font-serif-editorial italic text-[15px] transition-colors cursor-pointer ${
          isDark ? "text-brass-light/85 hover:text-brass-light" : "text-brass hover:text-charcoal"
        }`}
        aria-expanded={open}
      >
        <span>{open ? "Hide astrological receipts" : "Astrological receipts"}</span>
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          aria-hidden="true"
          className={`w-3.5 h-3.5 transition-transform duration-300 ${open ? "rotate-180" : ""}`}
        >
          <path d="m6 9 6 6 6-6" />
        </svg>
      </button>

      <div
        inert={!open}
        className={`grid transition-all duration-300 ease-out ${
          open ? "grid-rows-[1fr] opacity-100 mt-3" : "grid-rows-[0fr] opacity-0"
        }`}
      >
        <div className="overflow-hidden">
          <ul className={`border-t pt-3 space-y-1.5 ${isDark ? "border-brass-light/20" : "border-charcoal/12"}`}>
            {unique.map((note) => (
              <li
                key={note}
                className={`flex items-start gap-2.5 text-[13px] leading-relaxed ${
                  isDark ? "text-parchment/70" : "text-umber"
                }`}
              >
                <span
                  className={`w-1 h-1 rounded-full mt-2 shrink-0 ${isDark ? "bg-brass-light/70" : "bg-brass/70"}`}
                />
                <span>{note}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

/** Keyboard and pointer behaviour for clickable SVG groups. */
const pressable = (label: string, pressed: boolean, select: () => void) => ({
  role: "button",
  tabIndex: 0,
  "aria-label": label,
  "aria-pressed": pressed,
  onClick: select,
  onKeyDown: (event: KeyboardEvent) => {
    if (event.key !== "Enter" && event.key !== " ") return;
    event.preventDefault();
    select();
  },
});

// Widget 2: six-axis SAV balance with an all-houses view.
const AXES = [
  { label: "Identity", house: 1 },
  { label: "Career", house: 10 },
  { label: "Gains", house: 11 },
  { label: "Home", house: 4 },
  { label: "Retention", house: 2 },
  { label: "Solitude", house: 12 },
];

export function StructuralRadarWidget({ houses }: { houses: HouseReading[] }) {
  const [view, setView] = useState<"radar" | "bars">("radar");
  const cx = 165;
  const cy = 155;
  const axes = AXES.map((axis) => ({ ...axis, ...houses[axis.house - 1] }));
  const max = Math.max(75, ...axes.map((axis) => axis.score));

  const getPoint = (index: number, ratio: number) => {
    const angle = (Math.PI / 3) * index - Math.PI / 2;
    return { x: cx + ratio * 105 * Math.cos(angle), y: cy + ratio * 105 * Math.sin(angle) };
  };
  const polygon = (ratio: (index: number) => number) =>
    axes.map((_, i) => {
      const p = getPoint(i, ratio(i));
      return `${p.x},${p.y}`;
    }).join(" ");

  return (
    <div className={`${CARD} bg-parchment p-6 sm:p-7 h-full flex flex-col min-w-0`}>
      <div className="flex items-start justify-between gap-3 mb-5">
        <div>
          <p className="font-sanskrit text-[13px] text-brass">अष्टकवर्ग · Life-Area Balance</p>
          <h3 className="font-serif-editorial text-2xl text-charcoal font-normal">
            Strengths &amp; <em className="italic text-brass">Friction</em>
          </h3>
        </div>
        <div className="inline-flex shrink-0 border border-charcoal/18 bg-parchment-deep p-0.5 text-[12px]">
          {(["radar", "bars"] as const).map((key) => (
            <button
              key={key}
              type="button"
              onClick={() => setView(key)}
              aria-pressed={view === key}
              className={`px-3 py-1 transition-colors cursor-pointer ${
                view === key ? "bg-charcoal text-parchment" : "text-umber hover:text-charcoal"
              }`}
            >
              {key === "radar" ? "Radar" : "All 12"}
            </button>
          ))}
        </div>
      </div>

      {view === "radar" ? (
        <div className="flex-1 flex flex-col items-center justify-center">
          <svg
            viewBox="0 0 330 310"
            className="w-full max-w-[320px] h-auto"
            role="img"
            aria-label={"Life-area scores: " + axes.map((a) => `${a.label} ${a.score}`).join(", ")}
          >
            {[35, 50, max].map((ring) => (
              <polygon
                key={ring}
                points={polygon(() => ring / max)}
                fill="none"
                stroke={ring === 50 ? "#8C6F3E" : "#1A1917"}
                strokeOpacity={ring === 50 ? "0.35" : "0.12"}
                strokeDasharray={ring === 50 ? "3 3" : undefined}
              />
            ))}
            {axes.map((axis, i) => {
              const outer = getPoint(i, 1);
              return <line key={axis.label} x1={cx} y1={cy} x2={outer.x} y2={outer.y} stroke="#1A1917" strokeOpacity="0.12" />;
            })}
            <polygon
              points={polygon((i) => axes[i].score / max)}
              fill="#8C6F3E" fillOpacity="0.2" stroke="#8C6F3E" strokeWidth="1.8"
            />
            {axes.map((axis, i) => {
              const pt = getPoint(i, axis.score / max);
              const lbl = getPoint(i, 1.22);
              const isWeak = strength(axis.bindus) === "weak";
              return (
                <g key={axis.label}>
                  <circle cx={pt.x} cy={pt.y} r="3.8" fill={isWeak ? "#5E584F" : "#8C6F3E"} stroke="#F3EDE2" strokeWidth="1.2" />
                  <text x={lbl.x} y={lbl.y - 2} textAnchor="middle" fontSize="12.5" className="fill-charcoal font-semibold font-serif-editorial">
                    {axis.label}
                  </text>
                  <text x={lbl.x} y={lbl.y + 11} textAnchor="middle" fontSize="10.5" className={`${isWeak ? "fill-umber" : "fill-brass"} font-sans-warm`}>
                    {axis.score} / 100
                  </text>
                </g>
              );
            })}
          </svg>
          <p className="mt-2 text-center font-serif-editorial italic text-[13.5px] text-umber">
            Dashed ring marks 50, the average sign · Outer peaks show natural resilience
          </p>
        </div>
      ) : (
        <div className="flex-1 divide-y divide-charcoal/10 max-h-[325px] overflow-y-auto pr-1">
          {houses.map((h) => {
            const tone = strength(h.bindus);
            return (
              <div key={h.num} className="py-2.5 flex items-center gap-3">
                <div className="w-28 shrink-0">
                  <div className="text-[13px] text-charcoal leading-tight">
                    H{h.num} · {h.domain.split("&")[0].trim()}
                  </div>
                  <div className="text-[11px] text-umber">{h.rashi} · {h.bindus} bindus</div>
                </div>
                <div className="flex-1 h-[4px] bg-charcoal/10 overflow-hidden">
                  <div
                    className={`h-full ${tone === "strong" ? "bg-brass" : tone === "weak" ? "bg-umber/50" : "bg-charcoal/70"}`}
                    style={{ width: `${h.score}%` }}
                  />
                </div>
                <span className="w-7 text-right font-serif-editorial text-[16px] text-charcoal">{h.score}</span>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

// Widget 3: North Indian chart. Houses are fixed; sign numbers follow the Lagna.
export const HOUSE_SHAPES = [
  { pts: "150,150 75,75 150,0 225,75", lx: 150, ly: 58, rx: 150, ry: 122, row: 3 },
  { pts: "75,75 0,0 150,0", lx: 75, ly: 28, rx: 75, ry: 62, row: 3 },
  { pts: "75,75 0,0 0,150", lx: 28, ly: 76, rx: 60, ry: 78, row: 2 },
  { pts: "150,150 75,75 0,150 75,225", lx: 72, ly: 150, rx: 130, ry: 154, row: 3 },
  { pts: "75,225 0,150 0,300", lx: 28, ly: 222, rx: 60, ry: 228, row: 2 },
  { pts: "75,225 0,300 150,300", lx: 75, ly: 276, rx: 75, ry: 244, row: 3 },
  { pts: "150,150 75,225 150,300 225,225", lx: 150, ly: 236, rx: 150, ry: 184, row: 3 },
  { pts: "225,225 150,300 300,300", lx: 225, ly: 276, rx: 225, ry: 244, row: 3 },
  { pts: "225,225 300,300 300,150", lx: 272, ly: 222, rx: 240, ry: 228, row: 2 },
  { pts: "150,150 225,225 300,150 225,75", lx: 228, ly: 150, rx: 170, ry: 154, row: 3 },
  { pts: "225,75 300,150 300,0", lx: 272, ly: 76, rx: 240, ry: 78, row: 2 },
  { pts: "225,75 300,0 150,0", lx: 225, ly: 28, rx: 225, ry: 62, row: 3 },
];

export function NorthIndianKundliWidget({ houses, lagna, shortName }: {
  houses: HouseReading[];
  lagna: string;
  shortName: (planet: string) => string;
}) {
  const [activeHouse, setActiveHouse] = useState(1);
  const selected = houses[activeHouse - 1];

  return (
    <div className={`${CARD} bg-parchment p-6 sm:p-7 h-full flex flex-col min-w-0`}>
      <div className="mb-5">
        <p className="font-sanskrit text-[13px] text-brass">जन्म कुण्डली · Lagna Chart</p>
        <h3 className="font-serif-editorial text-2xl text-charcoal font-normal">
          North Indian <em className="italic text-brass">Kundli</em>
        </h3>
      </div>

      <div className="flex-1 flex items-center justify-center">
        <svg
          viewBox="-4 -4 308 308"
          className="w-full max-w-[270px] h-auto"
          role="group"
          aria-label={`North Indian birth chart, ${lagna} Lagna`}
        >
          {HOUSE_SHAPES.map((shape, index) => {
            const house = houses[index];
            const isSelected = activeHouse === house.num;
            const names = house.planets.map(shortName);
            const rows = Array.from({ length: Math.ceil(names.length / shape.row) }, (_, i) =>
              names.slice(i * shape.row, (i + 1) * shape.row).join(" · "),
            );
            return (
              <g
                key={house.num}
                className="cursor-pointer transition-colors"
                {...pressable(
                  `House ${house.num}, ${house.rashi}${house.planets.length ? ", " + house.planets.join(", ") : ""}`,
                  isSelected,
                  () => setActiveHouse(house.num),
                )}
              >
                <polygon
                  points={shape.pts}
                  fill={isSelected ? "#C4A46C" : "#F3EDE2"}
                  fillOpacity={isSelected ? 0.28 : 1}
                  stroke="#8C6F3E"
                  strokeWidth={isSelected ? 1.6 : 1}
                />
                <text x={shape.rx} y={shape.ry} textAnchor="middle" fillOpacity="0.75" fontSize="10" className="fill-brass font-serif-editorial">
                  {house.rashiNum}
                </text>
                {rows.map((row, i) => (
                  <text
                    key={row}
                    x={shape.lx}
                    y={shape.ly + (i - (rows.length - 1) / 2) * 13}
                    textAnchor="middle"
                    fontSize="12.5"
                    className="fill-charcoal font-semibold font-serif-editorial"
                  >
                    {row}
                  </text>
                ))}
              </g>
            );
          })}
        </svg>
      </div>

      <div className="mt-5 pt-4 border-t border-charcoal/12">
        <div className="flex items-baseline justify-between gap-2">
          <span className="font-serif-editorial text-[17px] text-charcoal">
            House {selected.num} · {selected.rashi}
          </span>
          <span className="font-serif-editorial italic text-[14px] text-brass">
            SAV {selected.bindus} · {selected.score}/100
          </span>
        </div>
        <p className="mt-1 text-[13px] leading-relaxed text-umber">
          {selected.domain}. Ruled by {selected.lord}.{" "}
          {selected.planets.length ? `Holds ${selected.planets.join(", ")}.` : "No grahas placed here."}
        </p>
      </div>
    </div>
  );
}

// Widget 4: gains (H11) against retention (H2) and outflow (H12).
export function GainsVsRetentionWidget({ houses }: { houses: HouseReading[] }) {
  const gains = houses[10];
  const retention = houses[1];
  const outflow = houses[11];
  const tone = (h: HouseReading) =>
    ({ strong: "Strong support", steady: "Steady support", weak: "Needs effort" })[strength(h.bindus)];
  const serif = "font-serif-editorial";
  const small = "fill-umber font-sans-warm";

  return (
    <div className={`${CARD} bg-parchment-deep/65 p-6 sm:p-8`}>
      <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-2 mb-6">
        <div>
          <p className="font-sanskrit text-[13px] text-brass">लाभ बनाम संचय · Financial Architecture</p>
          <h3 className="font-serif-editorial text-2xl sm:text-3xl text-charcoal font-normal">
            Gains Flow vs. <em className="italic text-brass">Retention</em>
          </h3>
        </div>
        <p className="font-serif-editorial italic text-[14.5px] text-umber">
          Opportunity, savings and outflow, side by side
        </p>
      </div>

      <div className="w-full overflow-x-auto">
        <svg
          viewBox="0 0 700 155"
          className="w-full min-w-[500px] h-auto"
          role="img"
          aria-label={`Gains ${gains.score}, retention ${retention.score}, outflow ${outflow.score} out of 100`}
        >
          <rect x="10" y="24" width="210" height="106" fill="#F3EDE2" stroke="#8C6F3E" strokeWidth="1.4" />
          <text x="28" y="50" fontSize="12" className={`fill-brass italic ${serif}`}>House 11 · {gains.rashi}</text>
          <text x="28" y="75" fontSize="19" className={`fill-charcoal ${serif}`}>Income &amp; Opportunities</text>
          <text x="28" y="108" fontSize="22" className={`fill-brass font-semibold ${serif}`}>{gains.score} / 100</text>
          <text x="122" y="107" fontSize="11.5" className={small}>{tone(gains)}</text>

          <path d="M 220 65 C 295 65, 315 44, 395 44" fill="none" stroke="#8C6F3E" strokeWidth="2" />
          <path d="M 220 88 C 295 88, 315 112, 395 112" fill="none" stroke="#5E584F" strokeWidth="1.6" strokeDasharray="4 4" />
          <text x="307" y="42" textAnchor="middle" fontSize="11" className={`fill-brass italic ${serif}`}>Retained</text>
          <text x="307" y="125" textAnchor="middle" fontSize="11" className={`fill-umber italic ${serif}`}>Outflow &amp; Projects</text>

          <rect x="395" y="12" width="290" height="60" fill="#F3EDE2" stroke="#1A1917" strokeOpacity="0.22" />
          <text x="413" y="36" fontSize="16" className={`fill-charcoal ${serif}`}>Wealth Retention · H2 {retention.rashi}</text>
          <text x="413" y="55" fontSize="11.5" className={small}>
            {retention.score} / 100 ({retention.bindus} bindus) · {tone(retention)}
          </text>

          <rect x="395" y="84" width="290" height="60" fill="#F3EDE2" stroke="#1A1917" strokeOpacity="0.22" />
          <text x="413" y="108" fontSize="16" className={`fill-charcoal ${serif}`}>Private Outflow · H12 {outflow.rashi}</text>
          <text x="413" y="127" fontSize="11.5" className={small}>
            {outflow.score} / 100 ({outflow.bindus} bindus) · {outflow.score >= 50 ? "At or above" : "Below"} average
          </text>
        </svg>
      </div>
    </div>
  );
}

const CHAPTER_NAMES: Record<string, string> = {
  "-1": "Last chapter",
  "0": "Where you are now",
  "1": "Next chapter",
  "2": "After that",
};

// Widget 4: chapter dates in plain English. What lies ahead stays locked.
export function LifeChapters({ phases, unlock }: { phases: Phase[]; unlock: ReactNode }) {
  return (
    <>
      <ol className="list-none m-0 p-0 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 border border-charcoal/15">
        {phases.map((phase) => {
          const current = phase.offset === 0;
          return (
            <li
              key={phase.id}
              aria-current={current ? "step" : undefined}
              className={`p-5 border-b sm:border-r last:border-b-0 border-charcoal/15 ${
                current ? "bg-obsidian text-parchment" : "bg-parchment-deep/55 text-charcoal"
              }`}
            >
              <p className={`font-serif-editorial italic text-[14px] ${current ? "text-brass-light" : "text-brass"}`}>
                {CHAPTER_NAMES[String(phase.offset)]}
              </p>
              <p className="mt-1 font-serif-editorial text-[19px] leading-snug">{phase.range}</p>
              <p className={`mt-2 text-[13px] ${current ? "text-parchment/70" : "text-umber"}`}>
                {phase.offset < 0 ? "Behind you" : current ? "In progress" : "Reading locked"}
              </p>
              <ChartNotesDrawer
                notes={[`${phase.maha} Mahadasha / ${phase.antar} Antardasha`]}
                theme={current ? "dark" : "light"}
              />
            </li>
          );
        })}
      </ol>
      <div className="mt-6">{unlock}</div>
    </>
  );
}

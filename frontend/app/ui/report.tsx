"use client";
import { useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { api, message, type Profile, type Saved } from "./api";
import { dashaPhases, GRAHAS, houseReadings, SIGNS_SANSKRIT } from "./report-data";
import {
  AstraEmblem,
  ChartNotesDrawer,
  DashaTimelineWidget,
  GainsVsRetentionWidget,
  LifeMomentumCurve,
  NorthIndianKundliWidget,
  SectionHeading,
  StructuralRadarWidget,
  type PhaseText,
} from "./report-widgets";

const REPORT_TYPE = "natal_overview";
type Finding = { title: string; verdict: string; receipts: string[] };
type RetroactiveCheck = { window: string; likely_theme: string; receipts: string[] };
type TimingWindow = { window: string; focus: string; caution: string; receipts: string[] };
type PersonCentricFindings = {
  headline: string;
  core_tension: Finding;
  strengths: Finding[];
  blind_spots: Finding[];
  retroactive_check: RetroactiveCheck;
  timing_outlook: TimingWindow[];
};
type ReportResponse = {
  profile_id: string;
  report_type: typeof REPORT_TYPE;
  model: string;
  report_id: string;
  report: PersonCentricFindings;
};

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isText = (value: unknown): value is string =>
  typeof value === "string" && value.trim().length > 0;
const hasReceipts = (
  value: unknown,
): value is Record<string, unknown> & { receipts: string[] } =>
  isRecord(value) && Array.isArray(value.receipts) && value.receipts.every(isText);
const isFinding = (value: unknown): value is Finding =>
  hasReceipts(value) && isText(value.title) && isText(value.verdict);
const isRetroactiveCheck = (value: unknown): value is RetroactiveCheck =>
  hasReceipts(value) && isText(value.window) && isText(value.likely_theme);
const isTimingWindow = (value: unknown): value is TimingWindow =>
  hasReceipts(value) && isText(value.window) && isText(value.focus) && isText(value.caution);

const isChart = (value: unknown) =>
  isRecord(value) &&
  Array.isArray(value.sav) && value.sav.length === 12 &&
  Array.isArray(value.dasha_tree) &&
  isRecord(value.lagna) && isRecord(value.planets) && isRecord(value.houses);

function parseReport(body: unknown, profileId: string): ReportResponse {
  if (
    !isRecord(body) ||
    !isText(body.profile_id) ||
    body.report_type !== REPORT_TYPE ||
    !isText(body.model) ||
    !isText(body.report_id) ||
    !isRecord(body.report) ||
    !isText(body.report.headline) ||
    !isFinding(body.report.core_tension) ||
    !Array.isArray(body.report.strengths) ||
    !body.report.strengths.every(isFinding) ||
    !Array.isArray(body.report.blind_spots) ||
    !body.report.blind_spots.every(isFinding) ||
    !isRetroactiveCheck(body.report.retroactive_check) ||
    !Array.isArray(body.report.timing_outlook) ||
    !body.report.timing_outlook.every(isTimingWindow)
  ) {
    throw new Error("The report response was not in the expected format.");
  }
  if (body.profile_id.toLowerCase() !== profileId.toLowerCase()) {
    throw new Error("The report did not match this profile. Please try again.");
  }
  return {
    profile_id: body.profile_id,
    report_type: body.report_type,
    model: body.model,
    report_id: body.report_id,
    report: {
      headline: body.report.headline,
      core_tension: body.report.core_tension,
      strengths: body.report.strengths,
      blind_spots: body.report.blind_spots,
      retroactive_check: body.report.retroactive_check,
      timing_outlook: body.report.timing_outlook,
    },
  };
}

function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
}

export function Report({ profile, autoStart = false }: { profile: Profile; autoStart?: boolean }) {
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [reading, setReading] = useState<ReportResponse>();
  const [saved, setSaved] = useState<Saved["chart"]>();
  const [chartState, setChartState] = useState<"idle" | "loading" | "error">("idle");
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfError, setPdfError] = useState("");
  const inFlight = useRef(false);
  const controller = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const id = profile.profile_id;
  // The parent remounts the reader when the active profile changes.
  const current = reading?.profile_id.toLowerCase() === id.toLowerCase() ? reading : undefined;
  const report = current?.report;

  useEffect(() => () => controller.current?.abort(), []);
  // Deferred so that React's development double-mount cannot start, abort and then block the request.
  useEffect(() => {
    if (!autoStart) return;
    const timer = window.setTimeout(generate);
    return () => window.clearTimeout(timer);
  }, []);
  useEffect(() => {
    if (current) heading.current?.focus();
  }, [current]);

  async function loadChart(signal: AbortSignal) {
    if (saved) return;
    setChartState("loading");
    try {
      const body: Saved = await (await api("profiles/" + id, undefined, signal)).json();
      if (signal.aborted) return;
      if (body.profile_id?.toLowerCase() !== id.toLowerCase() || !isChart(body.chart?.data)) {
        setChartState("error");
        return;
      }
      setSaved(body.chart);
      setChartState("idle");
    } catch {
      if (!signal.aborted) setChartState("error");
    }
  }

  async function generate() {
    if (inFlight.current) return;
    inFlight.current = true;
    controller.current?.abort();
    const ctrl = new AbortController();
    controller.current = ctrl;
    setGenerating(true);
    setError("");
    setPdfError("");
    setReading(undefined);
    void loadChart(ctrl.signal);
    try {
      const res = await api("reports", { profile_id: id, report_type: REPORT_TYPE }, ctrl.signal);
      const parsed = parseReport(await res.json(), id);
      if (!ctrl.signal.aborted) setReading(parsed);
    } catch (e) {
      if (!ctrl.signal.aborted) setError(message(e));
    } finally {
      inFlight.current = false;
      if (!ctrl.signal.aborted) setGenerating(false);
    }
  }

  async function download() {
    if (pdfBusy || !current) return;
    setPdfBusy(true);
    setPdfError("");
    try {
      const res = await api("reports/pdf", {
        profile_id: id,
        report_type: REPORT_TYPE,
        report_id: current.report_id,
      });
      saveBlob(await res.blob(), "ASTRA - " + profile.label + " - Natal overview.pdf");
    } catch (e) {
      setPdfError(message(e));
    } finally {
      setPdfBusy(false);
    }
  }

  return (
    <>
      <aside
        className="mx-auto max-w-5xl px-6 sm:px-10 pb-14 font-sans-warm text-charcoal"
        aria-busy={generating}
      >
        <div className="flex flex-wrap items-center justify-between gap-4 border border-charcoal/15 bg-parchment-deep p-6">
          <div>
            <h2 className="font-serif-editorial text-2xl font-normal">Natal overview · {profile.label}</h2>
            {generating ? (
              <p role="status" className="text-[14px] text-umber">Reading your saved chart. This can take a minute.</p>
            ) : error ? (
              <p role="alert" className="text-[14px] text-[#9b2c1f]">{error}</p>
            ) : (
              <p className="text-[14px] text-umber">{current ? "Your report is ready below." : "AI report from your saved chart."}</p>
            )}
          </div>
          {current ? (
            <a href="#natal-report" className="text-[14px] text-brass underline underline-offset-4">Read your report</a>
          ) : (
            <button
              type="button"
              onClick={generate}
              disabled={generating}
              className="min-h-11 cursor-pointer rounded-none border-0 bg-brass-light px-6 text-[13.5px] font-medium text-obsidian hover:bg-brass-hover disabled:cursor-wait"
            >
              {generating ? "Generating your report…" : error ? "Try again" : "Generate free report"}
            </button>
          )}
        </div>
      </aside>

      {current && report && (
        <LifeMapReport
          report={report}
          saved={saved}
          chartState={chartState}
          label={profile.label}
          headingRef={heading}
          retryChart={() => {
            if (controller.current) void loadChart(controller.current.signal);
          }}
          actions={
            <div className="flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={download}
                disabled={pdfBusy}
                className="border border-brass-light/35 hover:border-brass-light px-5 py-2.5 text-[13px] text-parchment/85 transition-colors cursor-pointer"
              >
                {pdfBusy ? "Preparing PDF…" : pdfError ? "Try download again" : "Download this report (PDF)"}
              </button>
              {pdfError && (
                <div role="alert" className="flex flex-wrap items-center gap-3 text-[13px]">
                  <p className="text-[#ffb7a7]">{pdfError}</p>
                  <button type="button" onClick={generate} disabled={generating} className="underline cursor-pointer">
                    Generate a new report
                  </button>
                </div>
              )}
            </div>
          }
        />
      )}
    </>
  );
}

const WRAP = "max-w-5xl mx-auto px-6 sm:px-10";
const SECTION = WRAP + " py-16 sm:py-24";

/** Sets the closing words of a generated title in italic brass, as in the design reference. */
function Accented({ text, words, className }: { text: string; words: number; className: string }) {
  const parts = text.split(" ");
  const cut = Math.max(1, parts.length - words);
  return (
    <>
      {parts.slice(0, cut).join(" ")}{" "}
      <em className={"italic font-normal " + className}>{parts.slice(cut).join(" ")}</em>
    </>
  );
}

function Findings({ title, items, className }: { title: string; items: Finding[]; className: string }) {
  return (
    <div className={"p-7 sm:p-10 " + className}>
      <h2 className="font-serif-editorial italic text-[17px] text-brass pb-4 mb-7 border-b border-charcoal/12">
        {title}
      </h2>
      <div className="space-y-10">
        {items.map((item, index) => (
          <article key={index}>
            <h3 className="font-serif-editorial text-2xl sm:text-[27px] leading-[1.18] text-charcoal mb-3">
              {item.title}
            </h3>
            <p className="text-[14.5px] leading-[1.72] text-charcoal/88 whitespace-pre-line">{item.verdict}</p>
            <ChartNotesDrawer notes={item.receipts} />
          </article>
        ))}
      </div>
    </div>
  );
}

const FEEDBACK = [
  { key: "yes", label: "Yes, very accurate", reply: "Glad it matches what you remember." },
  { key: "partial", label: "Partially", reply: "Noted: major Dasha transitions often register internally before external shifts." },
  { key: "no", label: "Not quite", reply: "Noted: small birth-time variations can shift sub-period emphasis." },
];

function LifeMapReport({ report, saved, chartState, label, headingRef, retryChart, actions }: {
  report: PersonCentricFindings;
  saved?: Saved["chart"];
  chartState: "idle" | "loading" | "error";
  label: string;
  headingRef: RefObject<HTMLHeadingElement | null>;
  retryChart: () => void;
  actions: ReactNode;
}) {
  const [feedback, setFeedback] = useState("");
  const [upsellClicked, setUpsellClicked] = useState(false);
  const [now] = useState(() => Date.now());
  const chart = saved?.data;
  const houses = chart && houseReadings(chart);
  const phases = chart ? dashaPhases(chart, now) : [];
  const currentPhase = phases.find((p) => p.offset === 0);
  const previousPhase = phases.find((p) => p.offset < 0);
  const retro = report.retroactive_check;
  // The playbook orders timing_outlook from the running Antardasha onwards.
  const texts: (PhaseText | undefined)[] = phases.map((phase) => {
    if (phase.offset < 0) return { window: retro.window, focus: retro.likely_theme, receipts: retro.receipts };
    const outlook = report.timing_outlook[phase.offset];
    return outlook?.window.includes(phase.antar) ? outlook : undefined;
  });
  const moon = chart?.planets.Moon;

  const chartFallback = (
    <div className="border border-charcoal/15 bg-parchment-deep/60 p-6">
      {chartState === "loading" ? (
        <p role="status" className="text-umber">Loading your chart visuals…</p>
      ) : (
        <>
          <p className="text-umber mb-3">Your chart visuals are currently unavailable.</p>
          <button type="button" onClick={retryChart} className="border border-brass px-4 py-2 text-[13px] cursor-pointer">
            Retry chart
          </button>
        </>
      )}
    </div>
  );

  return (
    <article
      id="natal-report"
      aria-labelledby="natal-report-title"
      className="life-map bg-parchment text-charcoal antialiased font-sans-warm selection:bg-brass-light/30 selection:text-charcoal"
    >
      <header className="relative bg-obsidian text-parchment overflow-hidden">
        <div
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              "radial-gradient(ellipse 68% 58% at 76% 20%, rgba(196, 164, 108, 0.13) 0%, rgba(7, 8, 11, 0) 70%)",
          }}
        />
        <div
          className="pointer-events-none absolute inset-0 opacity-45"
          style={{
            backgroundImage:
              "radial-gradient(1px 1px at 16% 28%, rgba(243,237,226,0.7) 50%, transparent 100%), radial-gradient(1px 1px at 74% 18%, rgba(196,164,108,0.85) 50%, transparent 100%), radial-gradient(1px 1px at 84% 64%, rgba(243,237,226,0.45) 50%, transparent 100%), radial-gradient(1px 1px at 32% 76%, rgba(196,164,108,0.5) 50%, transparent 100%)",
          }}
        />

        <div className={"relative z-10 pt-7 pb-6 flex items-center justify-between gap-3 border-b border-brass-light/18 " + WRAP}>
          <div className="flex items-center gap-3">
            <AstraEmblem className="w-5 h-5 text-brass-light" />
            <span className="font-calligraphic text-2xl tracking-[0.14em]">ASTRA</span>
          </div>
          {currentPhase && (
            <div className="font-sanskrit text-[14px] text-brass-light/90">
              {GRAHAS[currentPhase.maha]?.sanskrit} महादशा · {currentPhase.maha} Period
            </div>
          )}
        </div>

        <div className={"relative z-10 pt-16 pb-20 sm:pt-24 sm:pb-28 animate-soft-fade " + WRAP}>
          <div className="flex items-center gap-3 mb-7">
            <span className="w-8 h-[1px] bg-brass-light" />
            <span className="font-sanskrit text-[15px] text-brass-light">जन्म पत्रिका · Natal Overview &amp; Life Map</span>
          </div>

          <h1
            id="natal-report-title"
            ref={headingRef}
            tabIndex={-1}
            className="outline-none font-serif-editorial text-4xl sm:text-5xl md:text-[58px] leading-[1.09] font-normal max-w-4xl"
          >
            <Accented text={report.headline} words={3} className="text-brass-light" />
          </h1>

          <div className="mt-14 pt-6 border-t border-brass-light/20 flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-4">
            <div className="flex items-baseline gap-3">
              <span className="font-serif-editorial italic text-[15px] text-parchment/55">Prepared for</span>
              <span className="font-calligraphic text-2xl">{label}</span>
            </div>
            {chart && moon && (
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 font-serif-editorial text-[16px] text-parchment/80">
                <span>
                  {SIGNS_SANSKRIT[chart.lagna.rashi_num - 1]} लग्न · {chart.lagna.rashi} Rising ({chart.lagna.nakshatra})
                </span>
                <span className="text-brass-light/50">·</span>
                <span>Moon in {moon.rashi} ({moon.nakshatra})</span>
                {currentPhase && (
                  <>
                    <span className="text-brass-light/50">·</span>
                    <span className="text-brass-light italic">{currentPhase.label} ({currentPhase.range})</span>
                  </>
                )}
              </div>
            )}
          </div>

          <div className="mt-10 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3 text-parchment/45">
              <span className="w-6 h-[1px] bg-brass-light/50" />
              <span className="font-serif-editorial italic text-[14px]">Scroll to explore your life map</span>
            </div>
            {actions}
          </div>
        </div>
      </header>

      <section className={SECTION + " border-b border-charcoal/12"}>
        <SectionHeading numeral="०१" sanskrit="मूल स्वभाव" label="Core Tension" />
        <div className="grid grid-cols-1 md:grid-cols-12 gap-8 md:gap-12 items-start">
          <div className="md:col-span-5">
            <h2 className="font-serif-editorial text-3xl sm:text-4xl leading-[1.12] font-normal">
              <Accented text={report.core_tension.title} words={2} className="text-brass" />
            </h2>
          </div>
          <div className="md:col-span-7">
            <p className="text-[15.5px] leading-[1.75] text-charcoal/90 whitespace-pre-line">
              {report.core_tension.verdict}
            </p>
            <ChartNotesDrawer notes={report.core_tension.receipts} />
          </div>
        </div>
      </section>

      <section className={SECTION + " border-b border-charcoal/12 space-y-10"}>
        <SectionHeading numeral="०२" sanskrit="कालचक्र व कुण्डली" label="Life Rhythm & Structural Balance" />
        {chart && houses ? (
          <>
            <LifeMomentumCurve phases={phases} texts={texts} now={now} />
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
              <StructuralRadarWidget houses={houses} />
              <NorthIndianKundliWidget
                houses={houses}
                lagna={chart.lagna.rashi}
                shortName={(planet) => GRAHAS[planet].short}
              />
            </div>
          </>
        ) : chartFallback}
      </section>

      <section className={SECTION + " space-y-12"}>
        <SectionHeading numeral="०३" sanskrit="शक्ति व चुनौती" label="Strengths & Blind Spots" />
        <div className="grid grid-cols-1 md:grid-cols-2 border border-charcoal/15">
          <Findings
            title="Natural Advantages"
            items={report.strengths}
            className="border-b md:border-b-0 md:border-r border-charcoal/15 bg-parchment"
          />
          <Findings title="Recurring Friction" items={report.blind_spots} className="bg-parchment-deep/65" />
        </div>
        {houses && <GainsVsRetentionWidget houses={houses} />}
      </section>

      <section className="bg-obsidian text-parchment border-y border-brass-light/20">
        <div className={SECTION}>
          <SectionHeading
            numeral="०४"
            sanskrit={previousPhase && previousPhase.sanskrit + " अन्तर्दशा"}
            label={"Retroactive Check · " + retro.window}
            theme="dark"
          />
          <div className="grid grid-cols-1 md:grid-cols-12 gap-8 md:gap-12 items-start">
            <div className="md:col-span-5">
              <h2 className="font-serif-editorial text-4xl sm:text-[44px] leading-[1.08] font-normal">
                Does this <em className="italic text-brass-light">ring true?</em>
              </h2>
              <p className="mt-4 font-serif-editorial italic text-[15px] text-parchment/55 leading-relaxed">
                A calibration check against your previous Antardasha cycle.
              </p>
            </div>
            <div className="md:col-span-7">
              <p className="text-[15.5px] leading-[1.75] text-parchment/88 whitespace-pre-line">{retro.likely_theme}</p>
              <div className="mt-7 flex flex-wrap gap-3">
                {FEEDBACK.map((option) => {
                  const selected = feedback === option.key;
                  return (
                    <button
                      key={option.key}
                      type="button"
                      onClick={() => setFeedback(option.key)}
                      aria-pressed={selected}
                      className={`inline-flex items-center gap-2 px-5 py-2.5 text-[13px] border transition-colors cursor-pointer ${
                        selected
                          ? "bg-brass-light text-obsidian border-brass-light font-medium"
                          : "bg-transparent text-parchment/85 border-brass-light/35 hover:border-brass-light"
                      }`}
                    >
                      {selected && <span aria-hidden="true">✓</span>}
                      <span>{option.label}</span>
                    </button>
                  );
                })}
              </div>
              {feedback && (
                <p role="status" className="mt-4 font-serif-editorial italic text-[15.5px] text-brass-light">
                  {FEEDBACK.find((option) => option.key === feedback)?.reply}
                </p>
              )}
              <ChartNotesDrawer notes={retro.receipts} theme="dark" />
            </div>
          </div>
        </div>
      </section>

      <section className={SECTION + " border-b border-charcoal/12"}>
        <SectionHeading numeral="०५" sanskrit="विंशोत्तरी दशा" label="Dasha & Sub-Period Timeline" />
        <h2 className="font-serif-editorial text-3xl sm:text-4xl leading-[1.12] font-normal mb-10">
          The chapters <em className="italic text-brass">ahead.</em>
        </h2>
        {phases.length ? (
          <DashaTimelineWidget phases={phases} texts={texts} />
        ) : (
          report.timing_outlook.map((window, index) => (
            <div key={index} className="border border-charcoal/15 bg-parchment-deep/55 p-6 mb-4">
              <h3 className="font-serif-editorial text-2xl mb-3">{window.window}</h3>
              <p className="text-[14.5px] leading-[1.72]">{window.focus}</p>
              <p className="mt-3 text-[14.5px] leading-[1.72] text-umber">{window.caution}</p>
              <ChartNotesDrawer notes={window.receipts} />
            </div>
          ))
        )}
      </section>

      <footer className={SECTION}>
        <div className="border border-charcoal/18 bg-parchment-deep/75 p-8 sm:p-12 flex flex-col md:flex-row md:items-center justify-between gap-8">
          <div className="max-w-lg">
            <p className="font-sanskrit text-[14px] text-brass mb-2">विस्तृत विश्लेषण · Deep-Dive Reports</p>
            <h2 className="font-serif-editorial text-3xl sm:text-4xl leading-[1.12] font-normal">
              Go deeper into <em className="italic text-brass">Career, Wealth,</em> or upcoming{" "}
              <em className="italic text-brass">Transits.</em>
            </h2>
            <p className="mt-3 text-[14.5px] leading-[1.7] text-umber">
              Multi-year timing windows, Saturn &amp; Jupiter transit overlays, and house-by-house strategy built from your chart.
            </p>
          </div>
          <div className="shrink-0">
            {!upsellClicked ? (
              <button
                type="button"
                onClick={() => setUpsellClicked(true)}
                className="w-full md:w-auto inline-flex items-center justify-between gap-5 bg-brass-light hover:bg-brass-hover text-obsidian px-7 py-4 text-[13.5px] font-medium transition-colors cursor-pointer"
              >
                <span>Unlock Full Domain Reports</span>
                <span aria-hidden="true">→</span>
              </button>
            ) : (
              <div role="status" className="border border-brass bg-parchment px-6 py-4 font-serif-editorial italic text-[16px]">
                Full domain reports are coming soon.
              </div>
            )}
          </div>
        </div>
        <div className="mt-10 flex flex-col sm:flex-row items-center justify-between gap-3 font-serif-editorial italic text-[14.5px] text-umber">
          <span>ASTRA · Sidereal Whole-Sign{saved ? ` · ${saved.ayanamsa} Ayanamsa` : ""}</span>
          <span>Natal Overview · Prepared for {label}</span>
        </div>
      </footer>
    </article>
  );
}

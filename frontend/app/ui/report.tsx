"use client";
import { useEffect, useRef, useState } from "react";
import { api, message, type Chart, type Profile, type Saved } from "./api";
import { Icon } from "./icons";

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

const LIFE_AREAS = [
  { label: "Identity", houses: [1] },
  { label: "Finances / Retention", houses: [2, 12] },
  { label: "Home", houses: [4] },
  { label: "Career", houses: [10] },
  { label: "Gains", houses: [11] },
];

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

function Receipts({ items }: { items: string[] }) {
  const receipts = [...new Set(items)];
  if (!receipts.length) return null;
  return (
    <details className="evidence">
      <summary>View astrological receipts <Icon name="down" /></summary>
      <ul>
        {receipts.map((receipt) => <li key={receipt}>{receipt}</li>)}
      </ul>
    </details>
  );
}

function FindingCard({ finding }: { finding: Finding }) {
  return (
    <div className="finding-card">
      <h4>{finding.title}</h4>
      <p className="finding-prose">{finding.verdict}</p>
      <Receipts items={finding.receipts} />
    </div>
  );
}

function LifeAreaScores({ chart }: { chart: Chart }) {
  const scale = Math.max(40, ...chart.sav);
  return (
    <dl className="life-area-scores">
      {LIFE_AREAS.map(({ label, houses }) => (
        <div className="life-area" key={label}>
          <dt>{label}</dt>
          <dd>
            {houses.map((house) => {
              // SAV is Aries-first. Advancing from the whole-sign Lagna maps each house to its sign.
              const signIndex = (chart.lagna.rashi_num + house - 2) % 12;
              const score = chart.sav[signIndex];
              const status = score >= 30 ? "STRONG" : score <= 25 ? "WEAK" : "";
              return (
                <div className="score-row" key={house}>
                  <span className="muted">H{house}</span>
                  <span className="score-track" aria-hidden="true">
                    <span className="score-fill" style={{ width: Number.isFinite(score) ? `${(score / scale) * 100}%` : 0 }} />
                  </span>
                  {Number.isFinite(score) ? (
                    <span className="score-value">
                      {score}<span className="sr-only"> bindus</span>
                      {status && <strong className="score-tag" data-status={status}>{status}</strong>}
                    </span>
                  ) : <span className="muted">Unavailable</span>}
                </div>
              );
            })}
          </dd>
        </div>
      ))}
    </dl>
  );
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

export function Report({ profile }: { profile: Profile }) {
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [reading, setReading] = useState<ReportResponse>();
  const [chart, setChart] = useState<Chart>();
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
  useEffect(() => {
    if (current) heading.current?.focus();
  }, [current]);

  async function loadChart(signal: AbortSignal) {
    if (chart) return;
    setChartState("loading");
    try {
      const saved: Saved = await (await api("profiles/" + id, undefined, signal)).json();
      if (signal.aborted) return;
      if (saved.profile_id?.toLowerCase() !== id.toLowerCase() || !Array.isArray(saved.chart?.data?.sav)) {
        setChartState("error");
        return;
      }
      setChart(saved.chart.data);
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
      <aside className="report report-intro" aria-busy={generating}>
        <h2>Natal overview</h2>
        <p>AI report for {profile.label}</p>
        {!current && (
          <button className="primary" onClick={generate} disabled={generating}>
            {generating ? "Generating your report…" : error ? "Try again" : "Generate free report"}
          </button>
        )}
        {generating && (
          <p role="status">Reading your saved chart. This can take a minute.</p>
        )}
        {error && <p role="alert" className="error">{error}</p>}
        {current && <p role="status"><a href="#natal-report" className="text-action">Read your report</a></p>}
      </aside>

      {current && report && (
        <article id="natal-report" className="report-reader person-report" aria-labelledby="natal-report-title">
          <header className="person-hero">
            <h2 id="natal-report-title" ref={heading} tabIndex={-1}>{report.headline}</h2>
            <section className="core-tension" aria-labelledby="core-tension-title">
              <h3 id="core-tension-title">{report.core_tension.title}</h3>
              <p className="finding-prose">{report.core_tension.verdict}</p>
              <Receipts items={report.core_tension.receipts} />
            </section>
            <div className="reader-actions">
              <button className="primary" onClick={download} disabled={pdfBusy}>
                <Icon name="download" />
                {pdfBusy ? "Preparing PDF…" : pdfError ? "Try download again" : "Download this report (PDF)"}
              </button>
              {pdfError && (
                <div role="alert" className="pdf-error">
                  <p className="error">{pdfError}</p>
                  <button onClick={generate} disabled={generating}>Generate a new report</button>
                </div>
              )}
            </div>
          </header>

          <section aria-labelledby="life-area-title">
            <h3 id="life-area-title">Life-area scorecard</h3>
            <p className="muted score-caption">SAV bindus from your saved chart</p>
            {chart ? <LifeAreaScores chart={chart} /> : chartState === "loading" ? (
              <p role="status" className="muted">Loading your scorecard…</p>
            ) : (
              <div className="score-unavailable">
                <p className="muted">Your scorecard is currently unavailable.</p>
                <button onClick={() => {
                  if (controller.current) void loadChart(controller.current.signal);
                }}>Retry scorecard</button>
              </div>
            )}
          </section>

          <section className="findings-grid" aria-label="Strengths and blind spots">
            <div>
              <h3>Strengths</h3>
              {report.strengths.map((finding, index) => <FindingCard key={index} finding={finding} />)}
            </div>
            <div>
              <h3>Blind spots</h3>
              {report.blind_spots.map((finding, index) => <FindingCard key={index} finding={finding} />)}
            </div>
          </section>

          <section className="retroactive-check" aria-labelledby="retroactive-title">
            <h3 id="retroactive-title">Retroactive check</h3>
            <p className="report-window">{report.retroactive_check.window}</p>
            <p className="finding-prose">{report.retroactive_check.likely_theme}</p>
            <Receipts items={report.retroactive_check.receipts} />
          </section>

          <section aria-labelledby="timing-title">
            <h3 id="timing-title">Timing outlook</h3>
            <ol className="report-timeline">
              {report.timing_outlook.map((window, index) => (
                <li key={index}>
                  <h4 className="report-window">{window.window}</h4>
                  <dl>
                    <dt>Focus</dt>
                    <dd className="finding-prose">{window.focus}</dd>
                    <dt>Caution</dt>
                    <dd className="finding-prose">{window.caution}</dd>
                  </dl>
                  <Receipts items={window.receipts} />
                </li>
              ))}
            </ol>
          </section>

          <footer className="report-footer">
            <p>Want a deep-dive on Career, Wealth, or upcoming Transits? Full domain reports coming soon.</p>
          </footer>
        </article>
      )}
      <style>{`
        .report.report-intro { padding: clamp(24px, 3vw, 44px); }
        .person-report { gap: clamp(40px, 6vw, 72px); overflow-wrap: anywhere; }
        .person-report h2, .person-report h3, .person-report h4 { margin: 0; }
        .person-report h2 {
          max-width: 25ch;
          font: 500 clamp(2.5rem, 5vw, 4.5rem)/1 var(--display);
          letter-spacing: -.025em;
          text-wrap: balance;
        }
        .person-report h2:focus { outline: none; }
        .person-report h3 { font: 500 2rem/1.1 var(--display); }
        .person-report h4, .person-report .report-window { font-size: 1.05rem; font-weight: 650; }
        .person-report .person-hero { display: grid; gap: 24px; justify-items: start; }
        .person-report .core-tension, .person-report .retroactive-check,
        .person-report .report-footer { padding: clamp(20px, 4vw, 36px); border-radius: 12px; }
        .person-report .core-tension {
          width: 100%;
          background: color-mix(in srgb, var(--gold) 9%, var(--panel));
        }
        .person-report .finding-prose { max-width: 69ch; margin-top: 8px; white-space: pre-line; }
        .person-report .reader-actions { margin-top: 0; }
        .person-report .evidence { border: 0; margin-top: 12px; }
        .person-report .evidence summary { color: var(--gold); padding: 0; width: fit-content; }
        .person-report .evidence summary:hover { text-decoration: underline; text-underline-offset: 3px; }
        .person-report .evidence ul { display: flex; flex-wrap: wrap; gap: 8px; padding: 4px 0 0; }
        .person-report .evidence li {
          display: block; padding: 6px 12px; border: 1px solid var(--line); border-radius: 14px;
          max-width: 100%; color: var(--soft);
        }
        .person-report .score-caption { margin: 6px 0 20px; }
        .person-report .life-area-scores { max-width: 58rem; }
        .person-report .life-area {
          display: grid; grid-template-columns: 11rem minmax(0, 1fr); align-items: start;
          gap: 12px; padding: 12px 0; border-bottom: 1px solid var(--line);
        }
        .person-report .life-area dt { font-weight: 600; }
        .person-report .life-area dd { display: grid; gap: 8px; }
        .person-report .score-row {
          display: grid; grid-template-columns: 2.25rem minmax(0, 1fr) 7.25rem; gap: 12px;
          align-items: center; min-height: 24px;
        }
        .person-report .score-track { display: block; height: 6px; border-radius: 8px; background: var(--line); }
        .person-report .score-fill { display: block; height: 100%; border-radius: inherit; background: var(--gold); }
        .person-report .score-value { display: flex; align-items: center; gap: 10px; font-variant-numeric: tabular-nums; }
        .person-report .score-tag { padding: 2px 7px; border-radius: 4px; font-size: .72rem; color: var(--soft); background: var(--panel); }
        .person-report .score-tag[data-status="STRONG"] { color: var(--gold); }
        .person-report .score-unavailable { display: grid; gap: 8px; justify-items: start; }
        .person-report .findings-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 24px; }
        .person-report .finding-card {
          margin-top: 14px; padding: 20px; border: 1px solid var(--line); border-radius: 12px;
        }
        .person-report .retroactive-check { background: var(--panel); }
        .person-report .retroactive-check .report-window { margin-top: 12px; }
        .person-report .report-timeline {
          list-style: none; margin-top: 20px; padding: 0 0 0 22px; border-left: 1px solid var(--line);
          display: grid; gap: 18px;
        }
        .person-report .report-timeline > li {
          position: relative; padding: 18px 22px; border: 1px solid var(--line); border-radius: 12px;
        }
        .person-report .report-timeline > li::before {
          content: ""; position: absolute; width: 7px; height: 7px; border-radius: 50%;
          background: var(--gold); left: -27px; top: 27px;
        }
        .person-report .report-timeline dt { margin-top: 12px; font-size: .875rem; font-weight: 700; color: var(--soft); }
        .person-report .report-timeline dd { margin-top: 2px; }
        .person-report .report-footer { background: var(--panel); }
        @media (max-width: 680px) {
          .person-report .findings-grid { grid-template-columns: 1fr; gap: 32px; }
          .person-report .life-area { grid-template-columns: 1fr; gap: 5px; }
          .person-report .score-row { grid-template-columns: 2.25rem minmax(0, 1fr) 6.5rem; gap: 8px; }
          .person-report .report-timeline > li { padding: 16px; }
        }
      `}</style>
    </>
  );
}

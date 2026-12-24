"use client";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, message, type Chart, type Profile, type Saved } from "./api";
import { Icon, Orbits } from "./icons";
import { CurrentDasha, RashiGrid, SavBars } from "./readings";

// Contract: POST /api/v1/reports {profile_id, report_type:"natal_overview"}
// -> {profile_id, report_type, model, report:{...four sections}, report_id,
//     evidence:[{id,label,detail}], section_evidence:{section:[evidence ids]}}.
// report_id / evidence / section_evidence are additive and may be missing on
// an older backend, so everything below is parsed defensively.
const REPORT_TYPE = "natal_overview";
const SECTIONS = [
  { key: "chart_overview", title: "Chart overview" },
  { key: "planetary_themes", title: "Planetary themes" },
  { key: "dasha_themes", title: "Dasha themes" },
  { key: "ashtakavarga_themes", title: "Ashtakavarga themes" },
] as const;
type SectionKey = (typeof SECTIONS)[number]["key"];
type Evidence = { id: string; label: string; detail: string };
type Reading = {
  profileId: string;
  reportId?: string;
  model?: string;
  sections: Partial<Record<SectionKey, string>>;
  evidence: Map<string, Evidence>;
  sectionEvidence: Partial<Record<SectionKey, string[]>>;
};

const isRecord = (v: unknown): v is Record<string, unknown> =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const text = (v: unknown) =>
  typeof v === "string" && v.trim() ? v.trim() : undefined;

function parseReport(body: unknown, profileId: string): Reading {
  if (!isRecord(body) || !isRecord(body.report))
    throw new Error("The report response was not in the expected format.");
  if (
    typeof body.profile_id === "string" &&
    body.profile_id.toLowerCase() !== profileId.toLowerCase()
  )
    throw new Error("The report did not match this profile. Please try again.");
  const report = body.report;
  const sections: Reading["sections"] = {};
  for (const { key } of SECTIONS) {
    const value = text(report[key]);
    if (value) sections[key] = value;
  }
  const evidence = new Map<string, Evidence>();
  if (Array.isArray(body.evidence))
    for (const item of body.evidence) {
      if (!isRecord(item)) continue;
      const id = text(item.id);
      const label = text(item.label);
      const detail = text(item.detail);
      if (id && (label || detail) && !evidence.has(id))
        evidence.set(id, { id, label: label ?? id, detail: detail ?? "" });
    }
  const sectionEvidence: Reading["sectionEvidence"] = {};
  if (isRecord(body.section_evidence))
    for (const { key } of SECTIONS) {
      const ids = body.section_evidence[key];
      if (Array.isArray(ids))
        sectionEvidence[key] = [
          ...new Set(
            ids.filter(
              (id): id is string => typeof id === "string" && evidence.has(id),
            ),
          ),
        ];
    }
  return {
    profileId,
    reportId: text(body.report_id),
    model: text(body.model),
    sections,
    evidence,
    sectionEvidence,
  };
}

/** Model text is rendered strictly as React text nodes, never as HTML. */
function Paragraphs({ value }: { value: string }) {
  return (
    <>
      {value.split(/\n\s*\n/).map((part, i) => (
        <p key={i}>{part.trim()}</p>
      ))}
    </>
  );
}

function EvidenceList({ items, title }: { items: Evidence[]; title: string }) {
  if (!items.length) return null;
  return (
    <details className="evidence">
      <summary>
        {title} ({items.length}) <Icon name="down" />
      </summary>
      <ul>
        {items.map((e) => (
          <li key={e.id}>
            <strong>{e.label}</strong>
            {e.detail && <span>{e.detail}</span>}
          </li>
        ))}
      </ul>
    </details>
  );
}

// Deterministic visuals drawn only from the saved chart; no derived scores.
function visualFor(section: SectionKey, chart: Chart): ReactNode {
  if (section === "chart_overview" && chart.lagna)
    return (
      <figure>
        <RashiGrid chart={chart} />
        <figcaption>Rashi chart (D1) from your saved chart</figcaption>
      </figure>
    );
  if (section === "dasha_themes" && Array.isArray(chart.dasha_tree))
    return (
      <figure>
        <CurrentDasha periods={chart.dasha_tree} />
        <figcaption>Current Vimshottari periods from your saved chart</figcaption>
      </figure>
    );
  if (section === "ashtakavarga_themes" && Array.isArray(chart.sav))
    return (
      <figure>
        <SavBars sav={chart.sav} />
        <figcaption>Sarvashtakavarga bindus by sign</figcaption>
      </figure>
    );
  return null;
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
  const [reading, setReading] = useState<Reading>();
  const [chart, setChart] = useState<Chart>();
  const [chartState, setChartState] = useState<"idle" | "loading" | "error">(
    "idle",
  );
  const [pdfBusy, setPdfBusy] = useState(false);
  const [pdfError, setPdfError] = useState("");
  const inFlight = useRef(false);
  const controller = useRef<AbortController | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const id = profile.profile_id;
  // The parent keys this component by profile, so a profile change remounts
  // it with fresh state; this also discards any result for another profile.
  const current = reading?.profileId === id ? reading : undefined;

  useEffect(() => () => controller.current?.abort(), []);
  useEffect(() => {
    if (current) heading.current?.focus();
  }, [current]);

  async function loadChart(signal: AbortSignal) {
    if (chart) return;
    setChartState("loading");
    try {
      const saved: Saved = await (
        await api("profiles/" + id, undefined, signal)
      ).json();
      if (signal.aborted) return;
      setChart(saved?.chart?.data);
      setChartState(saved?.chart?.data ? "idle" : "error");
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
    loadChart(ctrl.signal);
    try {
      const res = await api(
        "reports",
        { profile_id: id, report_type: REPORT_TYPE },
        ctrl.signal,
      );
      const parsed = parseReport(await res.json(), id);
      if (!ctrl.signal.aborted) setReading(parsed);
    } catch (e) {
      if (!ctrl.signal.aborted) setError(message(e));
    } finally {
      inFlight.current = false;
      if (!ctrl.signal.aborted) setGenerating(false);
    }
  }

  async function download(legacy: boolean) {
    if (pdfBusy || !current) return;
    setPdfBusy(true);
    setPdfError("");
    try {
      const body: Record<string, string> = {
        profile_id: id,
        report_type: REPORT_TYPE,
      };
      if (!legacy && current.reportId) body.report_id = current.reportId;
      const res = await api("reports/pdf", body);
      saveBlob(
        await res.blob(),
        "ASTRA - " + profile.label + " - Natal overview.pdf",
      );
    } catch (e) {
      setPdfError(message(e));
    } finally {
      setPdfBusy(false);
    }
  }

  const sectionCount = current
    ? SECTIONS.filter((s) => current.sections[s.key]).length
    : 0;
  const assigned = new Set(
    current ? Object.values(current.sectionEvidence).flat() : [],
  );
  const otherEvidence = current
    ? [...current.evidence.values()].filter((e) => !assigned.has(e.id))
    : [];

  return (
    <>
      <aside className="report" aria-busy={generating}>
        <Orbits />
        <h2>
          Natal
          <br />
          overview
        </h2>
        <p>AI report for {profile.label}</p>
        {!current && (
          <button
            className="primary"
            onClick={generate}
            disabled={generating}
          >
            {generating
              ? "Generating your report…"
              : error
                ? "Try again"
                : "Generate free report"}
          </button>
        )}
        {generating && (
          <p role="status">
            Reading your saved chart. This can take a minute; please keep this
            page open.
          </p>
        )}
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        {current && (
          <p role="status">
            Your report is ready below.{" "}
            <a href="#natal-report" className="text-action">
              Read it
            </a>
          </p>
        )}
      </aside>

      {current && (
        <article
          id="natal-report"
          className="report-reader"
          aria-labelledby="natal-report-title"
        >
          <header className="reader-head">
            <h2 id="natal-report-title" ref={heading} tabIndex={-1}>
              Natal overview · {profile.label}
            </h2>
            <p className="muted">
              Interpretations are AI-written from your calculated chart. Charts
              shown beside them are your saved calculations.
              {current.model && <> Model: {current.model}.</>}
            </p>
            <div className="reader-actions">
              {current.reportId ? (
                <button
                  className="primary"
                  onClick={() => download(false)}
                  disabled={pdfBusy}
                >
                  <Icon name="download" />
                  {pdfBusy
                    ? "Preparing PDF…"
                    : pdfError
                      ? "Try download again"
                      : "Download this report (PDF)"}
                </button>
              ) : (
                <div className="legacy-note">
                  <p>
                    This server did not return a report ID, so this exact
                    report cannot be downloaded as a PDF.
                  </p>
                  <button onClick={() => download(true)} disabled={pdfBusy}>
                    <Icon name="download" />
                    {pdfBusy
                      ? "Preparing PDF…"
                      : "Legacy: download a separately generated PDF"}
                  </button>
                  <p className="muted">
                    Legacy servers write a new report for the PDF, so its text
                    may differ from what you see here.
                  </p>
                </div>
              )}
              {pdfError && (
                <div role="alert" className="pdf-error">
                  <p className="error">{pdfError}</p>
                  {current.reportId && (
                    <>
                      <p className="muted">
                        If this report has expired, generate a new one. This
                        writes a fresh report.
                      </p>
                      <button onClick={generate} disabled={generating}>
                        Generate a new report
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          </header>

          {chartState === "loading" && (
            <p role="status" className="muted">
              Loading chart visuals…
            </p>
          )}
          {chartState === "error" && (
            <p className="muted">
              Chart visuals are unavailable right now; the report text is
              unaffected.
            </p>
          )}

          {sectionCount === 0 ? (
            <div className="empty">
              <h3>No report text</h3>
              <p>The report came back without any sections.</p>
              <button onClick={generate} disabled={generating}>
                Generate again
              </button>
            </div>
          ) : (
            SECTIONS.map(({ key, title }) => {
              const body = current.sections[key];
              if (!body) return null;
              const items = (current.sectionEvidence[key] ?? [])
                .map((eid) => current.evidence.get(eid))
                .filter((e): e is Evidence => !!e);
              const visual = chart ? visualFor(key, chart) : null;
              return (
                <section
                  key={key}
                  className={"reader-section" + (visual ? " has-visual" : "")}
                  aria-labelledby={"rs-" + key}
                >
                  <div className="reader-text">
                    <h3 id={"rs-" + key}>{title}</h3>
                    <Paragraphs value={body} />
                    <EvidenceList items={items} title="Evidence" />
                  </div>
                  {visual && <div className="reader-visual">{visual}</div>}
                </section>
              );
            })
          )}
          <EvidenceList
            items={otherEvidence}
            title={assigned.size ? "Other evidence" : "Evidence"}
          />
        </article>
      )}
    </>
  );
}

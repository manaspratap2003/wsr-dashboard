import { lazy, Suspense, useState } from "react";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Box,
  ChevronRight,
  CircleAlert,
  Clock3,
  FileText,
  Layers3,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Users,
} from "lucide-react";
import { Badge, Button, PageHeading, StageFooter } from "../components/ui";
import { CustomerTickets, DeliveryScorecard, RegressionMatrix } from "../components/ReportingMatrices";
import ReportingCalendar from "../components/ReportingCalendar";
import type { ProjectReport } from "../types";

import { checks, displayMetric } from "../data/workspace";
import { useWorkspace } from "../lib/store";

const DeliveryChart = lazy(() => import("../components/DeliveryChart"));
const WorkstreamDetails = lazy(() => import("../components/NetflixWorkstreamModal"));

function sparklinePoints(values: number[]): string {
  if (values.length < 2) return "";
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(1, max - min);
  return values
    .map((val, idx) => {
      const x = Math.round((idx / (values.length - 1)) * 84);
      const norm = (val - min) / span;
      const y = Math.round(28 - norm * 24);
      return `${x},${y}`;
    })
    .join(" ");
}

export default function Overview() {
  const { data, navigate, pullData, pulling, changePeriod, createPeriod } = useWorkspace();
  const [range, setRange] = useState(6);
  const [application, setApplication] = useState("all");
  const [activeProject, setActiveProject] = useState<ProjectReport["id"] | null>(null);
  const allProjects = data.projectReports ?? [];
  const selectedProject = allProjects.find((project) => project.id === application);
  const projects = selectedProject ? [selectedProject] : allProjects;
  const m = selectedProject?.metrics ?? data.metrics;
  const weeklyData = selectedProject?.weeklyData ?? data.weeklyData;
  const regressionRows = selectedProject
    ? (selectedProject.regression ? [selectedProject.regression] : [])
    : data.regressionMatrix ?? [];
  const dataKind = selectedProject?.dataKind ?? data.dataKind;
  const deliveryStatus = dataKind === "empty" ? "Awaiting delivery data"
    : dataKind === "sample" ? "Sample data"
    : "Saved delivery data";
  const remaining = checks.filter((c) => !data.resolved.includes(c.id)).length;
  const connected = data.sources.filter((s) => s.connected).length;
  const period = data.periods.find((item) => item.value === data.period);
  const slideCount = data.slides.length;
  const closedSpark = sparklinePoints(weeklyData.map((w) => w.closed));

  const kpis = [
    {
      label: "Tickets closed",
      value: displayMetric(m.closed),
      delta:
        m.delta == null
          ? "No comparison"
          : `${m.delta >= 0 ? "+" : "−"}${Math.abs(m.delta)}`,
      detail: "vs. previous week",
      icon: Layers3,
      up: true,
      color: "blue",
      spark: closedSpark,
    },
    {
      label: "Cycle time",
      value: displayMetric(m.cycle),
      unit: "days",
      delta:
        m.cycleDelta == null
          ? "No comparison"
          : `${m.cycleDelta >= 0 ? "−" : "+"}${Math.abs(m.cycleDelta)} days`,
      detail: "vs. previous week",
      icon: Clock3,
      up: false,
      color: "purple",
      spark: "",
    },
    {
      label: "Continuous Testing (CT)",
      value: displayMetric(m.ct),
      unit: "%",
      delta:
        m.regressionDelta == null
          ? m.ct == null
            ? "Awaiting test source"
            : "Current snapshot"
          : `${m.regressionDelta >= 0 ? "+" : "−"}${Math.abs(m.regressionDelta)} pts`,
      detail: m.ct == null ? "no QA source linked" : "automated pipeline",
      icon: ShieldCheck,
      up: true,
      color: "green",
      spark: "",
    },
    {
      label: "Client incidents",
      value: displayMetric(m.incidents),
      delta:
        m.incidentDelta == null
          ? m.incidents == null
            ? "Awaiting incident source"
            : "Sev 1 / Sev 2"
          : `${m.incidentDelta >= 0 ? "−" : "+"}${Math.abs(m.incidentDelta)}`,
      detail: m.incidents == null ? "no incident source linked" : "reported this week",
      icon: CircleAlert,
      up: false,
      color: "orange",
      spark: "",
    },
  ];

  return (
    <>
      <PageHeading
        eyebrow="STEP 01 OF 05"
        title="Executive Overview"
        description={`Week ending ${period?.ending || data.period} · 5Flow Transformation Program`}
        action={
          <div className="heading-buttons">
            <Button
              variant="secondary"
              onClick={() => {
                void pullData();
              }}
              disabled={pulling || !connected}
            >
              <RefreshCw size={15} className={pulling ? "spinning" : ""} />
              {pulling ? "Pulling data…" : "Pull data"}
            </Button>
            <Button variant="secondary" onClick={() => navigate("sources")}>
              <Box size={15} /> Azure DevOps
            </Button>
            <Button onClick={() => navigate("workstreams")}>
              <Users size={15} /> Continue to Teams
              <ArrowRight size={15} />
            </Button>
          </div>
        }
      />

      <div className="overview-filters" role="group" aria-label="Overview filters">
        <ReportingCalendar period={data.period} periods={data.periods} onChange={changePeriod} onCreate={createPeriod} />
        <label>
          Application
          <select value={selectedProject?.id ?? "all"} onChange={(event) => setApplication(event.target.value)}>
            <option value="all">All applications</option>
            {allProjects.map((project) => <option key={project.id} value={project.id}>{project.name}</option>)}
          </select>
        </label>
      </div>

      {/* Executive Status Bar */}
      <div className="executive-status-bar" role="navigation" aria-label="Executive quick status">
        <div className="status-bar-pill live-indicator">
          {dataKind === "live" && <span className="pulse-dot green" />}
          <span>{deliveryStatus}</span>
        </div>
        <button
          className="status-bar-pill clickable"
          onClick={() => navigate("workstreams")}
          aria-label="View workstream roster"
        >
          <Users size={14} className="text-blue" />
          <span>Step 02: Teams Roster</span>
          <ChevronRight size={13} className="text-muted" />
        </button>
        <button
          className="status-bar-pill clickable"
          onClick={() => navigate("sources")}
          aria-label="View Azure DevOps workstreams"
        >
          <Box size={14} className="text-blue" />
          <span>Step 03: Azure DevOps</span>
          <ChevronRight size={13} className="text-muted" />
        </button>
        <button
          className="status-bar-pill clickable"
          onClick={() => navigate("review")}
          aria-label="View open review items"
        >
          <ShieldCheck size={14} className="text-green" />
          <span>Step 04: Review ({remaining} open)</span>
          <ChevronRight size={13} className="text-muted" />
        </button>
        <button
          className="status-bar-pill clickable"
          onClick={() => navigate("presentation")}
          aria-label="View WSR presentation deck"
        >
          <FileText size={14} className="text-purple" />
          <span>Step 05: WSR Deck ({slideCount} Slides)</span>
          <ChevronRight size={13} className="text-muted" />
        </button>
      </div>

      {/* Key Metric Tiles */}
      <div className="kpi-grid">
        {kpis.map((k) => (
          <article className="metric-card" key={k.label}>
            <div className="metric-label">
              <span>{k.label}</span>
              <k.icon size={17} />
            </div>
            <div className="metric-value">
              {k.value}
              {k.unit && <span>{k.unit}</span>}
            </div>
            <div className="metric-bottom">
              <div>
                <span className="metric-delta">
                  {k.delta !== "No comparison" &&
                    (k.up ? (
                      <ArrowUpRight size={14} />
                    ) : (
                      <ArrowDownRight size={14} />
                    ))}{" "}
                  {k.delta}
                </span>
                <span className="metric-detail">{k.detail}</span>
              </div>
              {k.spark && <svg
                className={`sparkline ${k.color}`}
                width="86"
                height="33"
                viewBox="0 0 86 33"
                aria-hidden="true"
              >
                <polyline
                  points={k.spark}
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>}
            </div>
          </article>
        ))}
      </div>

      {/* Core Split Grid: Intake Chart + Azure Workstream Cards */}
      <div className="dashboard-grid">
        {/* Intake & Throughput */}
        <section className="panel chart-panel">
          <div className="panel-heading">
            <div>
              <h2>Intake & throughput</h2>
              <p>Tickets opened and closed over weekly iterations.</p>
            </div>
            <div className="segmented" aria-label="Chart time range">
              {[4, 6].map((n) => (
                <button
                  key={n}
                  className={range === n ? "selected" : ""}
                  onClick={() => setRange(n)}
                >
                  {n} weeks
                </button>
              ))}
            </div>
          </div>
          <div className="chart-meta">
            <div className="chart-total">
              {displayMetric(m.closed)}
              <span>tickets closed this week</span>
            </div>
            <div className="chart-legend">
              <span>
                <i className="legend-dot blue" />
                Closed
              </span>
              <span>
                <i className="legend-dot gray" />
                Opened
              </span>
            </div>
          </div>
          {weeklyData.length ? (
            <Suspense fallback={<div className="chart-empty" role="status">Loading delivery chart…</div>}>
              <DeliveryChart series={weeklyData.slice(-range)} />
            </Suspense>
          ) : <div className="chart-empty">Pull data to see the delivery trend for this week.</div>}
          <div className="chart-note">
            <TrendingUp size={15} />
            <span>
              {m.closed == null || m.opened == null
                ? "Pull source data to compare intake and closure."
                : m.closed >= m.opened
                  ? "Closures matched or exceeded intake this week."
                  : `${m.opened - m.closed} more tickets opened than closed this week.`}
            </span>
            <span className="small-muted">Tickets / week</span>
          </div>
        </section>

        {/* Workstream Pulse Cards */}
        <section className="panel overview-streams-panel">
          <div className="panel-heading">
            <div>
              <h2>Azure DevOps Workstreams</h2>
              <p>Active project telemetry and sprint delivery.</p>
            </div>
            <Button variant="ghost" onClick={() => navigate("sources")}>
              View All <ArrowRight size={14} />
            </Button>
          </div>

          <div className="overview-workstream-stack">
            {projects.map((report) => {
              const stream = data.workstreams.find((w) => w.id === report.id);
              const isMB = report.id === "mb";
              const health = report.dataKind === "empty" ? "Awaiting pull" : stream?.health ?? "Unrated";
              return (
                <div
                  key={report.id}
                  className="overview-stream-tile"
                  onClick={() => setActiveProject(report.id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setActiveProject(report.id);
                    }
                  }}
                >
                  <div className="tile-top">
                    <div className="tile-brand">
                      <span className={`stream-badge-icon ${isMB ? "purple" : "blue"}`}>
                        {stream?.short || report.id.toUpperCase()}
                      </span>
                      <div>
                        <strong>{report.name} Azure DevOps</strong>
                        <span className="tile-slug">
                          {report.organization} / {report.project}
                        </span>
                      </div>
                    </div>
                    <Badge tone={health === "On track" ? "green" : "orange"}>
                      {health}
                    </Badge>
                  </div>
                  <div className="tile-kpi-row">
                    <div>
                      <strong>{displayMetric(report.metrics.cycle, "d")}</strong>
                      <span>Cycle time</span>
                    </div>
                    <div>
                      <strong>{displayMetric(report.metrics.closed)}</strong>
                      <span>Completed</span>
                    </div>
                    <div>
                      <strong>{displayMetric(report.metrics.opened)}</strong>
                      <span>Opened</span>
                    </div>
                    <div>
                      <strong>{displayMetric(report.metrics.open)}</strong>
                      <span>Open backlog</span>
                    </div>
                  </div>
                  <div className="tile-footer-note">
                    <span>
                      Lead: {stream?.owner || report.wsr?.owner || "Unassigned"} ·{" "}
                      {report.dataKind === "live"
                        ? "Saved Azure data"
                        : report.dataKind === "sample"
                          ? "Sample data"
                          : "Awaiting pull"}
                    </span>
                    <span className="expand-hint">
                      Open deep dive
                      <ChevronRight size={14} />
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>

      <div className="overview-matrices">
        <DeliveryScorecard projects={projects} />
        <CustomerTickets projects={projects} />
        <RegressionMatrix rows={regressionRows} />
      </div>
      {activeProject && (
        <Suspense fallback={<div className="page-loading" role="status">Loading workstream…</div>}>
          <WorkstreamDetails streamId={activeProject} onClose={() => setActiveProject(null)} />
        </Suspense>
      )}

      {/* Clean Bottom Row: Pre-flight Verification & WSR Deck Quick Access */}
      <div className="overview-bottom-row">
        <section className="panel minimal-action-card">
          <div className="action-card-header">
            <span className="action-card-icon green">
              <ShieldCheck size={18} />
            </span>
            <div>
              <h3>Pre-flight Review</h3>
              <p>
                {remaining
                  ? `${remaining} open verification items before sign-off.`
                  : "All data checks verified for this reporting week."}
              </p>
            </div>
          </div>
          <Button variant="secondary" onClick={() => navigate("review")}>
            Review items <ArrowRight size={14} />
          </Button>
        </section>

        <section className="panel minimal-action-card">
          <div className="action-card-header">
            <span className="action-card-icon purple">
              <Sparkles size={18} />
            </span>
            <div>
              <h3>WSR Presentation Deck</h3>
              <p>{slideCount} editable slides formatted from the current reporting week.</p>
            </div>
          </div>
          <Button variant="primary" onClick={() => navigate("presentation")}>
            Preview & Export <ArrowRight size={14} />
          </Button>
        </section>
      </div>

      <StageFooter
        label="Stage 01 of 05 · Program data and telemetry synchronized"
        action="Continue to Teams"
        onNext={() => navigate("workstreams")}
      />
    </>
  );
}

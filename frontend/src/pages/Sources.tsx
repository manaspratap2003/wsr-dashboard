import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  Database,
  DownloadCloud,
  ExternalLink,
  Kanban,
  Maximize2,
  RefreshCw,
  Settings2,
  Server,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import { Badge, Button, Modal, PageHeading, StageFooter } from "../components/ui";
import AzureConnections from "../components/AzureConnections";
import { api } from "../lib/api";
import { displayMetric } from "../data/workspace";
import { useWorkspace } from "../lib/store";
import type { ApiStatus, AzureConnectionStatus, PullRun } from "../types";

const NetflixWorkstreamModal = lazy(() => import("../components/NetflixWorkstreamModal"));

const progressLabels: Record<string, string> = {
  queued: "Queued",
  fetching: "Fetching records",
  fetched: "Ready to save",
  succeeded: "Saved to database",
  failed: "Failed",
};

function formatTime(value: string | null) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        month: "short",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      })
    : "Not yet";
}

function elapsed(run: PullRun) {
  const seconds = Math.max(
    0,
    Math.round(
      ((run.finishedAt ? new Date(run.finishedAt).getTime() : Date.now()) -
        new Date(run.startedAt).getTime()) /
        1000,
    ),
  );
  return seconds < 60
    ? `${seconds}s`
    : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}

export default function Sources() {
  const { data, navigate, notify, pullData, pulling, reloadWorkspace } = useWorkspace();
  const [status, setStatus] = useState<ApiStatus | null>(null);
  const [azureAccounts, setAzureAccounts] = useState<AzureConnectionStatus[]>([]);
  const [error, setError] = useState("");
  const [azureOpen, setAzureOpen] = useState(false);
  const closeAzure = useCallback(() => setAzureOpen(false), []);
  const [checking, setChecking] = useState(false);
  const [expanded, setExpanded] = useState<string | null>(null);
  const [netflixModalStream, setNetflixModalStream] = useState<"mb" | "df" | null>(null);
  const [netflixModalTab, setNetflixModalTab] = useState<"story_board" | "wsr">("story_board");
  const mounted = useRef(true);
  const period = data.period;
  const currentPeriod = useRef(period);
  currentPeriod.current = period;

  const refresh = useCallback(async () => {
    try {
      const [next, azureList] = await Promise.all([
        api<ApiStatus>(`/status?period=${period}`),
        api<AzureConnectionStatus[]>("/azure").catch(() => [] as AzureConnectionStatus[]),
      ]);
      if (mounted.current && currentPeriod.current === period) {
        setStatus((previous) =>
          previous?.period === next.period &&
          previous.checkedAt > next.checkedAt
            ? previous
            : next,
        );
        if (azureList.length) setAzureAccounts(azureList);
        setError("");
      }
      return next;
    } catch (error) {
      if (mounted.current && currentPeriod.current === period)
        setError((error as Error).message);
      return null;
    }
  }, [period]);

  useEffect(() => {
    mounted.current = true;
    let stopped = false;
    let timer: number;
    async function watch() {
      if (document.hidden) {
        timer = window.setTimeout(watch, 5000);
        return;
      }
      const next = await refresh();
      if (!stopped)
        timer = window.setTimeout(watch, next?.activeRun ? 1200 : 5000);
    }
    void watch();
    return () => {
      stopped = true;
      mounted.current = false;
      window.clearTimeout(timer);
    };
  }, [refresh]);

  async function checkHealth() {
    setChecking(true);
    try {
      setStatus(
        await api<ApiStatus>(`/status/check?period=${period}`, {
          method: "POST",
        }),
      );
      notify("Health check complete. Your personal PATs have been verified.");
    } catch (error) {
      notify((error as Error).message);
    } finally {
      setChecking(false);
    }
  }

  async function startPull() {
    try {
      await pullData();
      notify("Data import complete. Your workspace metrics have been updated.");
      await refresh();
    } catch (error) {
      notify((error as Error).message);
    }
  }

  const currentStatus = status;
  const sources = currentStatus?.sources || [];
  const latest =
    currentStatus?.activeRun ||
    (currentStatus?.runs.length ? currentStatus.runs[0] : null);
  const active = currentStatus?.activeRun;
  const configured = sources.some((source) => source.configured && source.adapterReady);
  const healthy = sources.filter(
    (source) => source.health.status === "healthy",
  ).length;
  const saved =
    latest?.results.reduce(
      (total, result) =>
        total + (result.status === "succeeded" ? result.records || 0 : 0),
      0,
    ) || 0;

  // Extract workstream report snapshots
  const dfReport = (data.projectReports || []).find((p) => p.id === "df");
  const mbReport = (data.projectReports || []).find((p) => p.id === "mb");
  const dfAzure = azureAccounts.find((a) => a.id === "df");
  const mbAzure = azureAccounts.find((a) => a.id === "mb");

  const projectBadge = (azureConn: AzureConnectionStatus | undefined) => {
    if (!azureConn) return { label: "Setup pending", tone: "neutral" };
    if (!azureConn.connected) return { label: "Not connected", tone: "neutral" };
    if (azureConn.health === "healthy") return { label: "Healthy", tone: "green" };
    if (azureConn.health === "unreachable") return { label: "Unreachable", tone: "orange" };
    return { label: "PAT saved", tone: "blue" };
  };
  const dfBadge = projectBadge(dfAzure);
  const mbBadge = projectBadge(mbAzure);

  return (
    <>
      <PageHeading
        eyebrow="STEP 03 OF 05"
        title="Azure DevOps"
        description="Personal PAT integrations, sprint telemetry, and live work items for Dragonfly and MediaBox."
        action={
          <div className="heading-buttons">
            <Button
              variant="secondary"
              onClick={() => {
                void checkHealth();
              }}
              disabled={
                checking ||
                !sources.some(
                  (source) => source.configured && source.adapterReady,
                )
              }
            >
              <Stethoscope size={16} className={checking ? "spinning" : ""} />
              {checking ? "Checking…" : "Check APIs"}
            </Button>
            <Button
              onClick={() => {
                void startPull();
              }}
              disabled={pulling || Boolean(active) || !configured}
            >
              <DownloadCloud
                size={16}
                className={pulling || active ? "spinning" : ""}
              />
              {pulling || active ? "Pull in progress" : "Pull data"}
            </Button>
          </div>
        }
      />

      {azureOpen && (
        <Modal
          title="Azure DevOps Settings"
          subtitle="Configure personal PATs for Dragonfly and Mediabox."
          onClose={closeAzure}
          wide
        >
          <AzureConnections
            onChanged={async () => {
              await refresh();
              await reloadWorkspace();
            }}
          />
        </Modal>
      )}

      {/* Netflix-style Expand Popup Modal */}
      {netflixModalStream && (
        <Suspense fallback={<div className="page-loading" role="status">Loading workstream view…</div>}>
          <NetflixWorkstreamModal
            streamId={netflixModalStream}
            initialTab={netflixModalTab}
            onClose={() => setNetflixModalStream(null)}
          />
        </Suspense>
      )}

      {/* Live Status Header Strip */}
      <div className="status-live-line">
        <span className={`little-dot ${error ? "orange" : "green"}`} />
        <span>{error ? "Status connection interrupted" : "Live status"}</span>
        <span className="status-live-detail">
          {currentStatus
            ? `Updated ${new Date(currentStatus.checkedAt).toLocaleTimeString()}`
            : "Checking workspace services…"}
        </span>
        <button
          className="text-button"
          onClick={() => {
            void refresh();
          }}
        >
          <RefreshCw size={12} />
          Refresh status
        </button>
      </div>
      {error && (
        <div className="info-strip" role="alert">
          <CircleAlert size={18} />
          <p>{error} The information below may be out of date.</p>
        </div>
      )}

      {/* System Service Health Cards */}
      <div className="service-status-grid">
        <article className="panel service-status">
          <span className="soft-icon blue">
            <Server size={19} />
          </span>
          <div>
            <span>Application API</span>
            <strong>
              {error
                ? "Unavailable"
                : currentStatus
                  ? "Responding"
                  : "Checking…"}
            </strong>
          </div>
          <Badge tone={!error && currentStatus ? "green" : "neutral"}>
            {!error && currentStatus ? "Online" : "Unknown"}
          </Badge>
        </article>
        <article className="panel service-status">
          <span className="soft-icon green">
            <Database size={19} />
          </span>
          <div>
            <span>PostgreSQL</span>
            <strong>
              {error
                ? "Status unknown"
                : currentStatus
                  ? "Ready to store data"
                  : "Checking…"}
            </strong>
          </div>
          <small>
            {!error && currentStatus
              ? `${currentStatus.database.latencyMs} ms`
              : "—"}
          </small>
        </article>
        <article className="panel service-status">
          <span className="soft-icon purple">
            <Activity size={19} />
          </span>
          <div>
            <span>Azure DevOps APIs</span>
            <strong>
              {healthy} of {sources.length || data.sources.length} verified
              healthy
            </strong>
          </div>
          <small>
            {sources.filter((source) => source.configured).length} configured
          </small>
        </article>
      </div>

      {/* On-Demand Import Monitor */}
      <section
        className={`panel pull-monitor ${active ? "is-active" : ""}`}
        aria-label="Live pull monitor"
      >
        <div className="panel-heading">
          <div>
            <div className="eyebrow">ON-DEMAND IMPORT</div>
            <h2>
              {active
                ? "Bringing your latest data into view"
                : latest
                  ? "Your latest data pull"
                  : "Ready when your APIs are"}
            </h2>
            <p>
              {active
                ? "Pulling delivery work items directly from Azure DevOps."
                : latest
                  ? `Last import ${formatTime(latest.finishedAt || latest.startedAt)}`
                  : "Save your personal Azure PATs to start pulling data."}
            </p>
          </div>
          <div className="heading-buttons">
            <Badge tone={active ? "blue" : latest?.status === "succeeded" ? "green" : "neutral"}>
              {active ? "Importing" : latest?.status || "Idle"}
            </Badge>
          </div>
        </div>
        {active && (
          <div className="pull-monitor-stepper" role="progressbar">
            <div className={`step-item ${["fetching", "saving", "completed"].includes(active.phase) ? "done" : "active"}`}>
              <div className="step-circle"><Check size={14} /></div>
              <span>01 Fetch from APIs</span>
            </div>
            <div className="step-line" />
            <div className={`step-item ${active.phase === "saving" ? "active" : active.phase === "completed" ? "done" : "waiting"}`}>
              <div className="step-circle"><Check size={14} /></div>
              <span>02 Save to database</span>
            </div>
            <div className="step-line" />
            <div className={`step-item ${active.phase === "completed" ? "done" : "waiting"}`}>
              <div className="step-circle"><Check size={14} /></div>
              <span>03 Update workspace</span>
            </div>
          </div>
        )}
        {latest && (
          <div className="pull-monitor-footer">
            <span>
              <Clock3 size={13} />
              {elapsed(latest)}
            </span>
            <span>
              <Database size={13} />
              {saved.toLocaleString()} records saved
            </span>
            <span>
              {latest.finishedAt
                ? `Finished ${formatTime(latest.finishedAt)}`
                : "Updates appear as each project responds"}
            </span>
          </div>
        )}
      </section>

      {/* SECTION: DragonFly & MediaBox Azure DevOps Cards Side-by-Side */}
      <div className="section-line status-section-heading">
        <div>
          <h2>Azure DevOps Projects</h2>
          <span className="small-muted">
            Dedicated project integrations. Click Expand on either card for a smooth deep-dive popup.
          </span>
        </div>
        <Button variant="secondary" onClick={() => setAzureOpen(true)}>
          <Settings2 size={15} /> Manage PATs
        </Button>
      </div>

      <div className="azure-workstream-grid">
        {/* Card 1: DragonFly Azure DevOps */}
        <article className="panel azure-project-card dragonfly-card">
          <div className="azure-card-top">
            <div className="azure-logo-group">
              <span className="azure-brand-icon">A</span>
              <div>
                <h3>Dragonfly Azure DevOps</h3>
                <span className="azure-project-slug">
                  sgsintl / SGSCO.Dragonfly
                </span>
              </div>
            </div>
            <Badge tone={dfBadge.tone}>
              {dfBadge.label}
            </Badge>
          </div>

          <p className="azure-card-desc">
            {data.workstreams.find((w) => w.id === "df")?.description || "Product improvements, QC Assist artwork validation, and delivery workflow."}
          </p>

          <div className="azure-card-kpis">
            <div className="kpi-cell">
              <strong>{displayMetric(dfReport?.metrics.cycle, "d")}</strong>
              <span>Cycle time</span>
            </div>
            <div className="kpi-cell">
              <strong>{displayMetric(dfReport?.metrics.closed)}</strong>
              <span>Completed</span>
            </div>
            <div className="kpi-cell">
              <strong>{displayMetric(dfReport?.metrics.open)}</strong>
              <span>Open backlog</span>
            </div>
            <div className="kpi-cell highlight">
              <strong>{displayMetric(dfReport?.analysis?.in_progress_count)}</strong>
              <span>In progress WIP</span>
            </div>
          </div>

          <div className="azure-card-highlight">
            <Sparkles size={14} className="text-blue" />
            <span>
              <strong>Snapshot:</strong>{" "}
              {dfReport?.warnings?.[0] || "Connect your personal PAT and pull data to inspect live Dragonfly telemetry."}
            </span>
          </div>

          <div className="azure-card-footer">
            <div className="footer-left">
              <Button variant="secondary" onClick={() => setAzureOpen(true)}>
                <Settings2 size={14} /> Configure PAT
              </Button>
              <Button
                variant="ghost"
                onClick={() => window.open(dfReport?.url || "https://sgsintl.visualstudio.com/SGSCO.Dragonfly", "_blank", "noopener,noreferrer")}
              >
                <ExternalLink size={14} /> Azure Portal
              </Button>
            </div>
            <div className="azure-card-actions">
              <Button
                variant="primary"
                className="expand-deep-btn"
                onClick={() => {
                  setNetflixModalTab("story_board");
                  setNetflixModalStream("df");
                }}
              >
                <Kanban size={15} /> Story Board
              </Button>
              <Button
                variant="secondary"
                className="expand-deep-btn"
                onClick={() => {
                  setNetflixModalTab("wsr");
                  setNetflixModalStream("df");
                }}
              >
                <Maximize2 size={15} /> Deep Dive
              </Button>
            </div>
          </div>
        </article>

        {/* Card 2: MediaBox Azure DevOps */}
        <article className="panel azure-project-card mediabox-card">
          <div className="azure-card-top">
            <div className="azure-logo-group">
              <span className="azure-brand-icon purple">A</span>
              <div>
                <h3>MediaBox Azure DevOps</h3>
                <span className="azure-project-slug">
                  sgsco-cft / Mediabox
                </span>
              </div>
            </div>
            <Badge tone={mbBadge.tone}>
              {mbBadge.label}
            </Badge>
          </div>

          <p className="azure-card-desc">
            {data.workstreams.find((w) => w.id === "mb")?.description || "Media workflows, platform reliability, and client support delivery."}
          </p>

          <div className="azure-card-kpis">
            <div className="kpi-cell">
              <strong>{displayMetric(mbReport?.metrics.cycle, "d")}</strong>
              <span>Cycle time</span>
            </div>
            <div className="kpi-cell">
              <strong>{displayMetric(mbReport?.metrics.closed)}</strong>
              <span>Completed</span>
            </div>
            <div className="kpi-cell">
              <strong>{displayMetric(mbReport?.metrics.open)}</strong>
              <span>Open backlog</span>
            </div>
            <div className="kpi-cell highlight">
              <strong>{displayMetric(mbReport?.analysis?.in_progress_count)}</strong>
              <span>In progress WIP</span>
            </div>
          </div>

          <div className="azure-card-highlight">
            <Sparkles size={14} className="text-purple" />
            <span>
              <strong>Snapshot:</strong>{" "}
              {mbReport?.warnings?.[0] || "Connect your personal PAT and pull data to inspect live MediaBox telemetry."}
            </span>
          </div>

          <div className="azure-card-footer">
            <div className="footer-left">
              <Button variant="secondary" onClick={() => setAzureOpen(true)}>
                <Settings2 size={14} /> Configure PAT
              </Button>
              <Button
                variant="ghost"
                onClick={() => window.open(mbReport?.url || "https://dev.azure.com/sgsco-cft/Mediabox", "_blank", "noopener,noreferrer")}
              >
                <ExternalLink size={14} /> Azure Portal
              </Button>
            </div>
            <div className="azure-card-actions">
              <Button
                variant="primary"
                className="expand-deep-btn"
                onClick={() => {
                  setNetflixModalTab("story_board");
                  setNetflixModalStream("mb");
                }}
              >
                <Kanban size={15} /> Story Board
              </Button>
              <Button
                variant="secondary"
                className="expand-deep-btn"
                onClick={() => {
                  setNetflixModalTab("wsr");
                  setNetflixModalStream("mb");
                }}
              >
                <Maximize2 size={15} /> Deep Dive
              </Button>
            </div>
          </div>
        </article>
      </div>

      {/* Styled Pull History Section */}
      <section className="panel pull-history">
        <div className="panel-heading">
          <div>
            <h2>Pull history</h2>
            <p>Recent synchronization records for this reporting week.</p>
          </div>
          <Badge>{currentStatus?.runs.length || 0} runs recorded</Badge>
        </div>
        {currentStatus?.runs.length ? (
          <div className="pull-history-list">
            {currentStatus.runs.slice(0, 8).map((run) => (
              <div className="pull-history-card-item" key={run.id}>
                <div
                  className="history-card-header"
                  onClick={() =>
                    setExpanded(expanded === run.id ? null : run.id)
                  }
                  role="button"
                  tabIndex={0}
                  aria-expanded={expanded === run.id}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      setExpanded(expanded === run.id ? null : run.id);
                    }
                  }}
                >
                  <span className="history-run-icon">
                    <Database size={16} />
                  </span>
                  <div className="history-meta-title">
                    <strong>{formatTime(run.startedAt)}</strong>
                    <small>
                      {
                        run.results.filter(
                          (result) => result.status === "succeeded",
                        ).length
                      }{" "}
                      sources saved · {elapsed(run)}
                    </small>
                  </div>
                  <Badge
                    tone={
                      run.status === "succeeded"
                        ? "green"
                        : run.status === "running"
                          ? "blue"
                          : "orange"
                    }
                  >
                    {run.status}
                  </Badge>
                  <ChevronRight
                    size={15}
                    className={`history-arrow-icon ${expanded === run.id ? "expanded" : ""}`}
                  />
                </div>
                {expanded === run.id && (
                  <div className="history-expanded">
                    {run.results.map((result, index) => (
                      <p key={result.source || index}>
                        <strong>
                          {data.sources.find(
                            (source) => source.id === result.source,
                          )?.name || "Azure DevOps"}
                        </strong>
                        <span>
                          {result.error ||
                            `${result.records || 0} records · ${progressLabels[result.status || "queued"]}`}
                        </span>
                      </p>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <div className="history-empty">
            <Clock3 size={20} />
            <p>No pulls for this week yet.</p>
            <span>Your import results will appear here.</span>
          </div>
        )}
      </section>

      <StageFooter
        label="Stage 03 of 05 · Azure DevOps telemetry and work items synchronized"
        action="Continue to Review"
        onNext={() => navigate("review")}
      />
    </>
  );
}

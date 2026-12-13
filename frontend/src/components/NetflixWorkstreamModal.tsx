import { createPortal } from "react-dom";
import { useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Building2,
  Calendar,
  Check,
  Clock,
  ExternalLink,
  FolderKanban,
  GitBranch,
  Kanban,
  Layers,
  Lightbulb,
  ListTodo,
  RefreshCw,
  Search,
  SkipForward,
  Sparkles,
  Target,
  Users,
  Wrench,
  X,
  Zap,
} from "lucide-react";
import { Badge, Button, useDialogAccessibility } from "./ui";
import { CustomerTickets, DeliveryScorecard, RegressionMatrix } from "./ReportingMatrices";
import { useWorkspace } from "../lib/store";
import StoryBoard from "./StoryBoard";
import type { ProjectWsrData, ProjectWsrItem } from "../types";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

interface Props {
  streamId: "mb" | "df" | null;
  initialTab?: "wsr" | "story_board" | "delivery" | "sc" | "plan" | "azure_items" | "pipelines";
  onClose: () => void;
}

export default function NetflixWorkstreamModal({ streamId, initialTab, onClose }: Props) {
  const { data, navigate } = useWorkspace();
  const [activeTab, setActiveTab] = useState<
    "wsr" | "story_board" | "delivery" | "sc" | "plan" | "azure_items" | "pipelines"
  >(initialTab || "story_board");
  const [itemFilter, setItemFilter] = useState<"updated" | "non_updated">(
    "updated",
  );
  const [planPriority, setPlanPriority] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState("");

  const dialogRef = useRef<HTMLDivElement>(null);
  useDialogAccessibility(Boolean(streamId), onClose, dialogRef);

  if (!streamId) return null;

  const projectReport = (data.projectReports || []).find(
    (p) => p.id === streamId,
  );
  const wsr: ProjectWsrData = projectReport?.wsr || {};
  const isMB = streamId === "mb";
  const projects = projectReport ? [projectReport] : [];
  const hasSampleWsr = Boolean(wsr.is_sample_wsr);

  const dm = wsr.delivery_metrics || {};
  const sc = wsr.sc_metrics || {};
  const plan = wsr.delivery_plan || [];
  const weeklyItems = wsr.weekly_items || { updated: [], non_updated: [] };
  const pipelines = wsr.pipelines || [];

  const displayItems: ProjectWsrItem[] =
    itemFilter === "updated" ? weeklyItems.updated : weeklyItems.non_updated;
  const filteredDisplayItems = (displayItems || []).filter((item) =>
    `${item.id} ${item.title} ${item.type} ${item.assigned_to || ""}`
      .toLowerCase()
      .includes(searchQuery.toLowerCase()),
  );

  const filteredPlan = plan.filter((p) => {
    if (planPriority !== "all" && p.priority !== planPriority) return false;
    if (
      searchQuery &&
      !JSON.stringify(p).toLowerCase().includes(searchQuery.toLowerCase())
    )
      return false;
    return true;
  });

  return createPortal(
    <div
      className="netflix-modal-backdrop"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        ref={dialogRef}
        className={`netflix-modal-dialog ${isMB ? "theme-mediabox" : "theme-dragonfly"}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="netflix-modal-title"
        tabIndex={-1}
      >
        {/* Netflix Hero Banner Header */}
        <div className="netflix-hero-banner">
          <button
            className="netflix-close-btn"
            onClick={onClose}
            aria-label="Close dialog"
          >
            <X size={18} />
          </button>

          <div className="netflix-hero-content">
            <div className="netflix-badge-row">
              <span className="netflix-source-pill">
                <span className="ado-icon-dot" />
                Azure DevOps · {wsr.organization} / {wsr.project}
              </span>
              <span className="apple-status-pill">
                {projectReport?.dataKind === "sample" ? "Sample data" : projectReport?.dataKind === "live" ? "Saved Azure data" : "Awaiting pull"}
              </span>
              <span className="netflix-meta-pill">
                <Calendar size={13} />
                Week ending {data.periods.find((week) => week.value === data.period)?.ending || data.period}
              </span>
            </div>

            <h1 id="netflix-modal-title" className="netflix-hero-title">
              {isMB ? "MediaBox Azure DevOps" : "Dragonfly Azure DevOps"}
            </h1>

            <p className="netflix-hero-desc">
              Workstream Lead: <strong>{wsr.owner}</strong> · Quality & SC:{" "}
              <strong>{isMB ? "Estela / Winter SC" : "Vijai / QA Team"}</strong>{" "}
              · Phase: <strong>DELIVERY</strong>
            </p>

            <div className="netflix-hero-actions">
              <Button
                variant="primary"
                onClick={() => {
                  onClose();
                  navigate("presentation");
                }}
              >
                View in WSR Deck
              </Button>
              <Button
                variant="secondary"
                onClick={() => window.open(wsr.url, "_blank")}
              >
                <ExternalLink size={14} />
                Open in dev.azure.com
              </Button>
            </div>
          </div>
        </div>

        {/* Apple Segmented Bar inside Modal */}
        <div className="netflix-segmented-wrap">
          <div className="apple-segmented-bar" role="tablist">
            <button
              role="tab"
              aria-selected={activeTab === "story_board"}
              className={`apple-segment-btn ${activeTab === "story_board" ? "active" : ""}`}
              onClick={() => setActiveTab("story_board")}
            >
              <Kanban size={15} />
              Azure Story Board
            </button>
            <button
              role="tab"
              aria-selected={activeTab === "wsr"}
              className={`apple-segment-btn ${activeTab === "wsr" ? "active" : ""}`}
              onClick={() => setActiveTab("wsr")}
            >
              <Sparkles size={15} />
              Executive WSR
            </button>
            <button
              role="tab"
              aria-selected={activeTab === "delivery"}
              className={`apple-segment-btn ${activeTab === "delivery" ? "active" : ""}`}
              onClick={() => setActiveTab("delivery")}
            >
              <BarChart3 size={15} />
              Delivery Scorecard
            </button>
            <button
              role="tab"
              aria-selected={activeTab === "sc"}
              className={`apple-segment-btn ${activeTab === "sc" ? "active" : ""}`}
              onClick={() => setActiveTab("sc")}
            >
              <Users size={15} />
              Customer Tickets
            </button>
            <button
              role="tab"
              aria-selected={activeTab === "plan"}
              className={`apple-segment-btn ${activeTab === "plan" ? "active" : ""}`}
              onClick={() => setActiveTab("plan")}
            >
              <ListTodo size={15} />
              Delivery Plan ({plan.length})
            </button>
            <button
              role="tab"
              aria-selected={activeTab === "azure_items"}
              className={`apple-segment-btn ${activeTab === "azure_items" ? "active" : ""}`}
              onClick={() => setActiveTab("azure_items")}
            >
              <Layers size={15} />
              Weekly Azure Items (
              {(weeklyItems.updated?.length || 0) +
                (weeklyItems.non_updated?.length || 0)}
              )
            </button>
            <button
              role="tab"
              aria-selected={activeTab === "pipelines"}
              className={`apple-segment-btn ${activeTab === "pipelines" ? "active" : ""}`}
              onClick={() => setActiveTab("pipelines")}
            >
              <GitBranch size={15} />
              CI/CD Pipelines ({pipelines.length})
            </button>
          </div>
        </div>

        {/* Modal Scrollable Body */}
        <div className="netflix-modal-body">
          {/* Tab 0: Azure Story Board */}
          {activeTab === "story_board" && streamId && (
            <StoryBoard streamId={streamId} period={data.period} />
          )}

          {/* Tab 1: Executive WSR */}
          {activeTab === "wsr" && !hasSampleWsr && (
            <div className="apple-card">
              <div className="apple-card-header">
                <span className="apple-card-icon blue">📋</span>
                <div>
                  <h3>Executive WSR Narrative</h3>
                  <p>Live period: {data.period}</p>
                </div>
              </div>
              <p className="text-secondary">
                No static executive WSR narrative is attached to live or empty reporting weeks. Use{" "}
                <strong>Azure Story Board</strong> for saved work items or{" "}
                <strong>Review & Sign-Off</strong> to draft weekly commentary with AI.
              </p>
            </div>
          )}
          {activeTab === "wsr" && hasSampleWsr && (
            <div className="apple-quadrant-grid">
              <div className="apple-card quadrant-card">
                <div className="apple-card-header">
                  <span className="apple-card-icon blue">
                    <Target size={18} />
                  </span>
                  <div>
                    <h3>Strategic Update</h3>
                    <p>What this means for the program</p>
                  </div>
                </div>
                <ul className="apple-bullet-list">
                  {(wsr.strategic_update || []).map(
                    (item: string, i: number) => (
                      <li key={i}>{item}</li>
                    ),
                  )}
                </ul>
              </div>

              <div className="apple-card quadrant-card">
                <div className="apple-card-header">
                  <span className="apple-card-icon teal">
                    <Wrench size={18} />
                  </span>
                  <div>
                    <h3>This Week — Delivery Highlights</h3>
                    <p>Engineering & Solution Consulting updates</p>
                  </div>
                </div>
                <div className="highlights-block">
                  <h4 className="subheading-accent">Engineering</h4>
                  <ul className="apple-bullet-list">
                    {(wsr.highlights?.engineering || []).map(
                      (item: string, i: number) => (
                        <li key={i}>{item}</li>
                      ),
                    )}
                  </ul>
                  <h4 className="subheading-accent mt-3">
                    Solution Consulting
                  </h4>
                  <ul className="apple-bullet-list">
                    {(wsr.highlights?.solution_consulting || []).map(
                      (item: string, i: number) => (
                        <li key={i}>{item}</li>
                      ),
                    )}
                  </ul>
                </div>
              </div>

              <div className="apple-card quadrant-card alert-tint">
                <div className="apple-card-header">
                  <span className="apple-card-icon red">
                    <AlertTriangle size={18} />
                  </span>
                  <div>
                    <h3>Blockers & Risks</h3>
                    <p>Needs leadership attention & mitigation</p>
                  </div>
                </div>
                <div className="risks-list">
                  {(wsr.blockers_risks || []).map((r, i) => (
                    <div key={i} className="risk-item">
                      <strong>{r.title}</strong>
                      <p>{r.detail}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="apple-card quadrant-card">
                <div className="apple-card-header">
                  <span className="apple-card-icon purple">
                    <SkipForward size={18} />
                  </span>
                  <div>
                    <h3>Next Week Focus</h3>
                    <p>Commitments & target deliverables</p>
                  </div>
                </div>
                <ul className="apple-bullet-list">
                  {(wsr.next_week_focus || []).map(
                    (item: string, i: number) => (
                      <li key={i}>{item}</li>
                    ),
                  )}
                </ul>
              </div>
            </div>
          )}

          {/* Tab 2: Delivery Scorecard */}
          {activeTab === "delivery" && (
            <div className="apple-tab-content">
              <DeliveryScorecard projects={projects} />
              <RegressionMatrix rows={projectReport?.regression ? [projectReport.regression] : []} />
              {dm.velocity_iterations?.length ? <div className="apple-charts-grid">
                <div className="apple-card chart-card">
                  <div className="apple-card-header">
                    <span className="apple-card-icon blue">
                      <BarChart3 size={18} />
                    </span>
                    <div>
                      <h3>Sprint Velocity History</h3>
                      <p>Planned vs. Completed Story Points</p>
                    </div>
                  </div>
                  <div className="chart-box chart-box-tall">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={dm.velocity_iterations || []}>
                        <XAxis
                          dataKey="sprint"
                          stroke="var(--text-secondary)"
                          fontSize={12}
                          tickLine={false}
                        />
                        <YAxis stroke="var(--text-secondary)" fontSize={12} tickLine={false} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: "10px",
                            backgroundColor: "var(--surface)",
                            color: "var(--ink)",
                            boxShadow: "var(--shadow)",
                            border: "1px solid var(--border)",
                          }}
                        />
                        <Bar
                          dataKey="completed"
                          name="Completed SP"
                          fill="var(--blue)"
                          radius={[4, 4, 0, 0]}
                        />
                        <Bar
                          dataKey="planned"
                          name="Planned SP"
                          fill="var(--chart-muted)"
                          radius={[4, 4, 0, 0]}
                        />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>

              </div> : null}

              {hasSampleWsr && <div className="apple-card mt-4">
                <div className="apple-card-header">
                  <span className="apple-card-icon green">
                    <Zap size={18} />
                  </span>
                  <div>
                    <h3>
                      {isMB
                        ? "Regression Suite Composition & Execution Details"
                        : "Automated Release Pipeline vs Manual QA"}
                    </h3>
                    <p>Read-only continuous testing metrics</p>
                  </div>
                </div>
                {isMB ? (
                  <div className="apple-table-wrap">
                    <table className="apple-table">
                      <thead>
                        <tr>
                          <th>Regression Component</th>
                          <th>Workflows / Scripts</th>
                          <th>Runtime</th>
                          <th>Status</th>
                        </tr>
                      </thead>
                      <tbody>
                        {(dm.regression_suite?.items || []).map(
                          (item, i) => (
                            <tr key={i}>
                              <td className="font-semibold">{item.name}</td>
                              <td>Automated Regression Suite</td>
                              <td>
                                <strong>{item.hours} hours</strong>
                              </td>
                              <td>
                                <Badge tone="green">Passed</Badge>
                              </td>
                            </tr>
                          ),
                        )}
                      </tbody>
                    </table>
                  </div>
                ) : dm.release_validation_time ? (
                  <div className="pipeline-comparison-banner">
                    <div className="pipe-box manual">
                      <span className="pipe-label">Manual QA Effort</span>
                      <span className="pipe-val">
                        {dm.release_validation_time.manual_qa || "—"}
                      </span>
                      <span className="pipe-desc">
                        Historical QA cycle per release
                      </span>
                    </div>
                    <div className="pipe-arrow" aria-hidden="true">
                      <ArrowRight size={20} />
                    </div>
                    <div className="pipe-box auto">
                      <span className="pipe-label">Automated Pipeline</span>
                      <span className="pipe-val">
                        {dm.release_validation_time.automated_pipeline || "—"}
                      </span>
                      <span className="pipe-desc">
                        Full automated verification in sandbox
                      </span>
                    </div>
                    {dm.release_validation_time.narrative && (
                      <div className="pipe-summary">
                        <Lightbulb size={16} className="text-blue" />
                        <span>{dm.release_validation_time.narrative}</span>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-secondary">
                    Pipeline QA duration metrics require CI/CD pipeline integration.
                  </p>
                )}
              </div>}
            </div>
          )}

          {/* Tab 3: SC Metrics */}
          {activeTab === "sc" && (
            <div className="apple-tab-content">
              <CustomerTickets projects={projects} />
              {hasSampleWsr && <div className="apple-tab-content">
              <div className="apple-stats-row">
                <div className="apple-stat-card">
                  <span className="stat-label">Total SC Tickets</span>
                  <div className="stat-val-group">
                    <span className="stat-num">{sc.total_tickets || 0}</span>
                    <span className="stat-unit">tickets</span>
                  </div>
                  <span className="stat-hint">
                    {sc.closed || 0} closed · {sc.open || 0} open
                  </span>
                </div>

                <div className="apple-stat-card">
                  <span className="stat-label">Ticket Tiers</span>
                  <div className="stat-val-group">
                    <span className="stat-num">{sc.l1_l2 || 0}</span>
                    <span className="stat-unit">L1/L2</span>
                  </div>
                  <span className="stat-hint">
                    Current L3: {sc.current_l3} · New L3: {sc.new_additions_l3}
                  </span>
                </div>

                <div className="apple-stat-card highlight-green">
                  <span className="stat-label">First Time Right (FTR)</span>
                  <div className="stat-val-group">
                    <span className="stat-num">
                      {sc.quality_metrics?.ftr_resolution != null
                        ? `${sc.quality_metrics.ftr_resolution}%`
                        : "—"}
                    </span>
                  </div>
                  <span className="stat-hint">
                    {sc.quality_metrics
                      ? "0% requiring >1 customer interaction"
                      : "Awaiting ServiceNow / Portal integration"}
                  </span>
                </div>

                <div className="apple-stat-card">
                  <span className="stat-label">24h SLA Acknowledgement</span>
                  <div className="stat-val-group">
                    <span className="stat-num">
                      {sc.quality_metrics?.acknowledged_24h != null
                        ? `${sc.quality_metrics.acknowledged_24h}%`
                        : "—"}
                    </span>
                  </div>
                  <span className="stat-hint">
                    {sc.quality_metrics
                      ? "100% queries acknowledged in SLA"
                      : "Awaiting ServiceNow / Portal integration"}
                  </span>
                </div>
              </div>

              <div className="apple-charts-grid">
                <div className="apple-card">
                  <div className="apple-card-header">
                    <span className="apple-card-icon purple">
                      <FolderKanban size={18} />
                    </span>
                    <div>
                      <h3>Top Categories by Volume</h3>
                      <p>Highest frequency ticket classifications</p>
                    </div>
                  </div>
                  <div className="category-bars">
                    {(sc.top_categories || []).map((cat, i) => (
                      <div key={i} className="cat-bar-row">
                        <span className="cat-name">{cat.name}</span>
                        <div className="cat-progress-bg">
                          <div
                            className="cat-progress-fill"
                            style={{
                              width: `${Math.min(
                                100,
                                (cat.count /
                                  ((sc.top_categories || [])[0]?.count || 1)) *
                                  100,
                              )}%`,
                            }}
                          />
                        </div>
                        <span className="cat-count">{cat.count}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="apple-card">
                  <div className="apple-card-header">
                    <span className="apple-card-icon green">
                      <Building2 size={18} />
                    </span>
                    <div>
                      <h3>Top Clients</h3>
                      <p>Ticket volume by enterprise brand</p>
                    </div>
                  </div>
                  <div className="category-bars">
                    {(sc.top_clients || []).map((client, i) => (
                      <div key={i} className="cat-bar-row">
                        <span className="cat-name">{client.name}</span>
                        <div className="cat-progress-bg">
                          <div
                            className="cat-progress-fill green"
                            style={{
                              width: `${Math.min(
                                100,
                                (client.count /
                                  ((sc.top_clients || [])[0]?.count || 1)) *
                                  100,
                              )}%`,
                            }}
                          />
                        </div>
                        <span className="cat-count">{client.count}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="apple-card mt-4">
                <div className="apple-card-header">
                  <span className="apple-card-icon blue">
                    <Calendar size={18} />
                  </span>
                  <div>
                    <h3>Daily Closures Trend</h3>
                    <p>Support & consulting resolution cadence</p>
                  </div>
                </div>
                <div className="daily-closures-grid">
                  {(sc.daily_closures || []).map((day, i) => (
                    <div key={i} className="closure-pill">
                      <span className="day-name">{day.date}</span>
                      <span className="day-count">{day.count} closed</span>
                    </div>
                  ))}
                </div>
              </div>
              </div>}
            </div>
          )}

          {/* Tab 4: Delivery Plan */}
          {activeTab === "plan" && (
            <div className="apple-tab-content">
              <div className="apple-table-toolbar">
                <div className="toolbar-left">
                  <div className="apple-segmented-filter">
                    <button
                      className={planPriority === "all" ? "active" : ""}
                      onClick={() => setPlanPriority("all")}
                    >
                      All Priorities
                    </button>
                    <button
                      className={planPriority === "P0" ? "active" : ""}
                      onClick={() => setPlanPriority("P0")}
                    >
                      P0 Critical
                    </button>
                    <button
                      className={planPriority === "P1" ? "active" : ""}
                      onClick={() => setPlanPriority("P1")}
                    >
                      P1 High
                    </button>
                    <button
                      className={planPriority === "P2" ? "active" : ""}
                      onClick={() => setPlanPriority("P2")}
                    >
                      P2 Normal
                    </button>
                  </div>
                </div>
                <div className="toolbar-right">
                  <div className="apple-search-wrap">
                    <Search size={14} />
                    <input
                      type="text"
                      placeholder="Filter delivery items…"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                    />
                  </div>
                </div>
              </div>

              <div className="apple-card p-0">
                <div className="apple-table-wrap">
                  <table className="apple-table">
                    <thead>
                      <tr>
                        <th style={{ width: 45 }}>#</th>
                        <th>{isMB ? "Work Item" : "Feature"}</th>
                        <th style={{ width: 80 }}>Priority</th>
                        <th style={{ width: 110 }}>Type</th>
                        <th style={{ width: 140 }}>
                          {isMB ? "Owner" : "QA Ownership"}
                        </th>
                        <th style={{ width: 120 }}>
                          {isMB ? "Status" : "Due Sprint"}
                        </th>
                        <th>Dependencies / Notes</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredPlan.map((row, i) => {
                        const isP0 = row.priority === "P0";
                        const isP1 = row.priority === "P1";
                        const isP2 = row.priority === "P2";
                        const isDone =
                          row.status === "Complete" ||
                          row.status === "Completed";
                        return (
                          <tr key={i}>
                            <td className="text-muted">{row.num || i + 1}</td>
                            <td className="font-semibold text-strong">
                              {row.work_item || row.feature}
                            </td>
                            <td>
                              <span
                                className={`apple-tag ${isP0 ? "tag-p0" : isP1 ? "tag-p1" : isP2 ? "tag-p2" : "tag-default"}`}
                              >
                                {row.priority}
                              </span>
                            </td>
                            <td>
                              <span className="apple-type-badge">
                                {row.type}
                              </span>
                            </td>
                            <td>
                              {row.owner || row.qa_ownership || "Dev Team"}
                            </td>
                            <td>
                              <span
                                className={`apple-status-tag ${isDone ? "done" : row.status === "InProgress" ? "inprogress" : "pending"}`}
                              >
                                {row.status || row.due_sprint}
                              </span>
                            </td>
                            <td className="text-secondary text-sm">
                              {row.dependencies || "—"}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* Tab 5: Weekly Azure Work Items */}
          {activeTab === "azure_items" && (
            <div className="apple-tab-content">
              <div className="apple-table-toolbar">
                <div className="toolbar-left">
                  <div className="apple-segmented-filter">
                    <button
                      className={itemFilter === "updated" ? "active" : ""}
                      onClick={() => setItemFilter("updated")}
                    >
                      <RefreshCw size={13} />
                      Updated This Week ({weeklyItems.updated?.length || 0})
                    </button>
                    <button
                      className={itemFilter === "non_updated" ? "active" : ""}
                      onClick={() => setItemFilter("non_updated")}
                    >
                      <Clock size={13} />
                      Non-Updated / Aged Backlog (
                      {weeklyItems.non_updated?.length || 0})
                    </button>
                  </div>
                </div>
                <div className="toolbar-right">
                  <div className="apple-search-wrap">
                    <Search size={14} />
                    <input
                      type="text"
                      placeholder="Search work items by ID, title, or assignee…"
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                    />
                  </div>
                </div>
              </div>

              <div className="apple-card p-0">
                <div className="apple-table-wrap">
                  <table className="apple-table">
                    <thead>
                      <tr>
                        <th style={{ width: 90 }}>ID</th>
                        <th>Work Item Title</th>
                        <th style={{ width: 110 }}>Type</th>
                        <th style={{ width: 110 }}>State</th>
                        <th style={{ width: 90 }}>Priority</th>
                        <th style={{ width: 150 }}>Assigned To</th>
                        <th style={{ width: 130 }}>Iteration</th>
                        <th style={{ width: 140 }}>Changed Date</th>
                        <th style={{ width: 70 }}>Link</th>
                      </tr>
                    </thead>
                    <tbody>
                      {filteredDisplayItems.map((item, i) => (
                        <tr key={i}>
                          <td>
                            <span className="item-id-pill">#{item.id}</span>
                          </td>
                          <td className="font-semibold text-strong">
                            {item.title}
                          </td>
                          <td>
                            <span className="apple-type-badge">
                              {item.type}
                            </span>
                          </td>
                          <td>
                            <Badge
                              tone={
                                item.state === "Closed" ||
                                item.state === "Completed"
                                  ? "green"
                                  : item.state === "Active" ||
                                      item.state === "InProgress"
                                    ? "blue"
                                    : "orange"
                              }
                            >
                              {item.state}
                            </Badge>
                          </td>
                          <td>
                            <span
                              className={`apple-tag tag-p${item.priority || 2}`}
                            >
                              P{item.priority || 2}
                            </span>
                          </td>
                          <td>{item.assigned_to || "Unassigned"}</td>
                          <td className="text-muted text-sm">
                            {item.iteration}
                          </td>
                          <td className="text-muted text-sm">
                            {item.changed_at
                              ? new Date(item.changed_at).toLocaleDateString()
                              : "—"}
                          </td>
                          <td>
                            <a
                              href={item.url}
                              target="_blank"
                              rel="noreferrer"
                              className="table-ext-link"
                              title="View in Azure DevOps"
                            >
                              <ExternalLink size={14} />
                            </a>
                          </td>
                        </tr>
                      ))}
                      {!filteredDisplayItems.length && (
                        <tr>
                          <td
                            colSpan={9}
                            className="text-center py-8 text-muted"
                          >
                            No work items matched the selected filter.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* Tab 6: CI/CD Pipelines */}
          {activeTab === "pipelines" && (
            <div className="apple-tab-content">
              <div className="apple-card p-0">
                <div className="apple-table-wrap">
                  <table className="apple-table">
                    <thead>
                      <tr>
                        <th>Pipeline Name</th>
                        <th>Target Branch</th>
                        <th>Execution Duration</th>
                        <th>Latest Run</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {pipelines.map((pipe, i) => (
                        <tr key={i}>
                          <td className="font-semibold text-strong">
                            <div className="pipeline-title-group">
                              <GitBranch size={15} className="text-secondary" />
                              <span>{pipe.name}</span>
                            </div>
                          </td>
                          <td>
                            <code className="branch-code">{pipe.branch}</code>
                          </td>
                          <td>
                            <div className="duration-pill">
                              <Clock size={13} />
                              <span>{pipe.duration}</span>
                            </div>
                          </td>
                          <td className="text-muted text-sm">
                            {new Date(pipe.last_run).toLocaleString()}
                          </td>
                          <td>
                            <span className="apple-status-pill">
                              <Check size={13} />
                              {pipe.status}
                            </span>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}

import { createPortal } from "react-dom";
import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  BarChart3,
  Bot,
  CheckCircle2,
  Clock,
  ExternalLink,
  Kanban,
  Layers,
  ListTodo,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  Sparkles,
  User,
  Users,
  Wand2,
} from "lucide-react";
import { Badge, Button, useDialogAccessibility } from "./ui";
import { api } from "../lib/api";
import ItemDetailDrawer from "./ItemDetailDrawer";
import type {
  AskBoardResponse,
  BoardAgingItem,
  BoardItemsResponse,
  BoardSummaryResponse,
  RiskBriefResponse,
} from "../types";

interface Props {
  streamId: "df" | "mb";
  period: string;
}

export default function StoryBoard({ streamId, period }: Props) {
  const [view, setView] = useState<
    "analysis" | "customer" | "stories" | "backlog" | "catalog"
  >("analysis");

  // Summary & Board Metadata
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [summary, setSummary] = useState<BoardSummaryResponse | null>(null);

  // Paginated Items
  const [loadingItems, setLoadingItems] = useState(false);
  const [itemsData, setItemsData] = useState<BoardItemsResponse>({
    items: [],
    total: 0,
    page: 1,
    page_size: 25,
    total_pages: 1,
  });

  // Filters (with debounced text inputs)
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [filterType, setFilterType] = useState("");
  const [filterState, setFilterState] = useState("");
  const [filterPriority, setFilterPriority] = useState<string>("");
  const [filterAssignee, setFilterAssignee] = useState("");
  const [debouncedAssignee, setDebouncedAssignee] = useState("");
  const [customerOnly, setCustomerOnly] = useState(false);
  const [page, setPage] = useState(1);

  // Selected Item for Drawer
  const [selectedItemId, setSelectedItemId] = useState<string | number | null>(null);

  // Inactivity Drilldown Modal
  const [drilldownTitle, setDrilldownTitle] = useState<string | null>(null);
  const [drilldownItems, setDrilldownItems] = useState<BoardAgingItem[]>([]);
  const drilldownRef = useRef<HTMLDivElement>(null);
  const closeDrilldown = useCallback(() => setDrilldownTitle(null), []);
  useDialogAccessibility(Boolean(drilldownTitle), closeDrilldown, drilldownRef);

  // AI State
  const [aiStatus, setAiStatus] = useState<{ enabled: boolean; active: boolean; model?: string }>({ enabled: false, active: false });
  const [riskBriefLoading, setRiskBriefLoading] = useState(false);
  const [riskBriefData, setRiskBriefData] = useState<RiskBriefResponse | null>(null);
  const [showRiskModal, setShowRiskModal] = useState(false);
  const riskModalRef = useRef<HTMLDivElement>(null);
  const closeRiskModal = useCallback(() => setShowRiskModal(false), []);
  useDialogAccessibility(showRiskModal, closeRiskModal, riskModalRef);

  // Ask the Board
  const [askQuestion, setAskQuestion] = useState("");
  const [askLoading, setAskLoading] = useState(false);
  const [askResult, setAskResult] = useState<AskBoardResponse | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedSearch(search), 250);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedAssignee(filterAssignee), 250);
    return () => window.clearTimeout(timer);
  }, [filterAssignee]);

  // Load summary and board structure
  const fetchSummary = useCallback(() => {
    setLoadingSummary(true);
    api<BoardSummaryResponse>(`/workstreams/${streamId}/boards/summary?period=${period}`)
      .then((res) => {
        setSummary(res);
        setLoadingSummary(false);
      })
      .catch(() => {
        setLoadingSummary(false);
      });
  }, [streamId, period]);

  useEffect(() => {
    fetchSummary();
  }, [fetchSummary]);

  // Check AI status
  useEffect(() => {
    api<{ enabled: boolean; active: boolean; model?: string }>("/status/ai")
      .then((res) => setAiStatus(res))
      .catch(() => setAiStatus({ enabled: false, active: false }));
  }, []);

  // Fetch paginated items when view or filters change (with AbortController)
  useEffect(() => {
    if (view === "analysis") return;

    const controller = new AbortController();
    const pageSize = view === "stories" ? 100 : 25;

    if (view === "catalog") {
      setLoadingItems(true);
      api<BoardItemsResponse>(
        `/workstreams/${streamId}/boards/live-catalog?page=${page}&page_size=${pageSize}&search=${encodeURIComponent(debouncedSearch)}`,
        { signal: controller.signal },
      )
        .then((res) => {
          setItemsData({
            items: res.items,
            total: res.total,
            page: res.page,
            page_size: res.page_size,
            total_pages: Math.max(1, Math.ceil(res.total / res.page_size)),
          });
          setLoadingItems(false);
        })
        .catch((err) => {
          if ((err as Error).name !== "AbortError") setLoadingItems(false);
        });
      return () => controller.abort();
    }

    setLoadingItems(true);
    const params = new URLSearchParams({
      period,
      view,
      page: String(page),
      page_size: String(pageSize),
    });
    if (debouncedSearch) params.append("search", debouncedSearch);
    if (filterType) params.append("item_type", filterType);
    if (filterState) params.append("state", filterState);
    if (filterPriority) params.append("priority", filterPriority);
    if (debouncedAssignee) params.append("assignee", debouncedAssignee);
    if (customerOnly || view === "customer") params.append("customer_only", "true");

    api<BoardItemsResponse>(`/workstreams/${streamId}/boards/items?${params.toString()}`, {
      signal: controller.signal,
    })
      .then((res) => {
        setItemsData(res);
        setLoadingItems(false);
      })
      .catch((err) => {
        if ((err as Error).name !== "AbortError") setLoadingItems(false);
      });

    return () => controller.abort();
  }, [streamId, period, view, debouncedSearch, filterType, filterState, filterPriority, debouncedAssignee, customerOnly, page]);

  // Trigger on-demand Risk Brief
  const handleRunRiskBrief = () => {
    setShowRiskModal(true);
    setRiskBriefLoading(true);
    api<{ brief: RiskBriefResponse }>(`/workstreams/${streamId}/ai/risk-brief`, {
      method: "POST",
      body: JSON.stringify({ period }),
    })
      .then((res) => {
        setRiskBriefData(res.brief);
        setRiskBriefLoading(false);
      })
      .catch((err) => {
        setRiskBriefData({
          summary: "AI Risk Brief generation unavailable.",
          risk_items: [],
          error: err instanceof Error ? err.message : "OpenAI connection failed",
        });
        setRiskBriefLoading(false);
      });
  };

  // Submit Ask the Board question
  const handleAskBoard = (e: React.FormEvent) => {
    e.preventDefault();
    if (!askQuestion.trim()) return;

    setAskLoading(true);
    setAskResult(null);

    api<AskBoardResponse>(`/workstreams/${streamId}/ai/ask-board`, {
      method: "POST",
      body: JSON.stringify({ period, question: askQuestion.trim() }),
    })
      .then((res) => {
        setAskResult(res);
        setAskLoading(false);
      })
      .catch((err) => {
        setAskResult({
          supported: false,
          explanation: err instanceof Error ? err.message : "Query failed",
        });
        setAskLoading(false);
      });
  };

  const analysis = summary?.analysis;
  const pulse = summary?.pulse;
  const boardMeta = summary?.board;

  return (
    <div className="story-board-container">
      {/* 1. Story Board Sub-Header & Navigation */}
      <div className="story-board-header">
        <div className="story-board-title-block">
          <div className="board-badge-row">
            <span className="source-health-chip">
              <span className="dot pulse" />
              {boardMeta?.source === "azure_boards_api"
                ? `Azure Board: ${boardMeta?.board || "Stories"}`
                : "Workflow State Grouping"}
            </span>
            <span className="cutoff-chip">
              <Clock size={12} />
              Cutoff: {summary?.snapshot_cutoff ? new Date(summary.snapshot_cutoff).toLocaleDateString() : period}
            </span>
            {summary?.customer_rule_configured ? (
              <span className="rule-chip configured">
                Rule: {summary.customer_rule}
              </span>
            ) : (
              <span className="rule-chip unconfigured" title="Customer ticket classification rule is unset">
                <AlertTriangle size={12} />
                Customer rule needs config
              </span>
            )}
            {aiStatus.active && (
              <span className="source-health-chip ai-chip" title={`Model: ${aiStatus.model}`}>
                <Sparkles size={12} />
                OpenAI Active
              </span>
            )}
            <button
              type="button"
              className="cutoff-chip cutoff-sync-btn"
              onClick={fetchSummary}
              title="Refresh board metadata"
              disabled={loadingSummary}
            >
              <RefreshCw size={11} className={loadingSummary ? "spin" : ""} />
              Sync
            </button>
          </div>
          <h2>Delivery Story Board</h2>
          <p>
            Weekly changes, items needing action, and supporting Azure records for {summary?.project?.name || streamId.toUpperCase()}.
          </p>
        </div>

        {/* View Switcher Dropdown / Segmented Bar */}
        <div className="story-board-controls">
          <div className="board-view-tabs" role="tablist">
            <button
              className={`board-view-btn ${view === "analysis" ? "active" : ""}`}
              onClick={() => { setView("analysis"); setPage(1); }}
              role="tab"
              aria-selected={view === "analysis"}
            >
              <BarChart3 size={14} />
              Board Analysis
            </button>
            <button
              className={`board-view-btn ${view === "customer" ? "active" : ""}`}
              onClick={() => { setView("customer"); setPage(1); }}
              role="tab"
              aria-selected={view === "customer"}
            >
              <Users size={14} />
              Customer Tickets
            </button>
            <button
              className={`board-view-btn ${view === "stories" ? "active" : ""}`}
              onClick={() => { setView("stories"); setPage(1); }}
              role="tab"
              aria-selected={view === "stories"}
            >
              <Kanban size={14} />
              User Stories
            </button>
            <button
              className={`board-view-btn ${view === "backlog" ? "active" : ""}`}
              onClick={() => { setView("backlog"); setPage(1); }}
              role="tab"
              aria-selected={view === "backlog"}
            >
              <ListTodo size={14} />
              Backlog & Defects
            </button>
            <button
              className={`board-view-btn ${view === "catalog" ? "active" : ""}`}
              onClick={() => { setView("catalog"); setPage(1); }}
              role="tab"
              aria-selected={view === "catalog"}
              title="Query Live Azure Catalog outside weekly KPI cohort"
            >
              <Layers size={14} />
              Live Azure Catalog
            </button>
          </div>

          {/* AI Risk Brief & Ask Intelligence Trigger */}
          <div className="board-ai-actions">
            <Button
              variant="secondary"
              className="ai-brief-btn"
              onClick={handleRunRiskBrief}
              title="Generate on-demand Risk Brief with source evidence links"
            >
              <Sparkles size={14} className="text-purple" />
              Risk Brief
            </Button>
          </div>
        </div>
      </div>

      {/* 2. Customer Ticket Classification Warning Banner if unconfigured */}
      {!summary?.customer_rule_configured && (
        <div className="customer-rule-alert-banner">
          <AlertCircle size={16} />
          <div>
            <strong>Customer ticket classification needs configuration:</strong>
            <span> Set <code>AZURE_{streamId.toUpperCase()}_CUSTOMER_RULE</code> in project <code>.env</code> (e.g. <code>tag:Customer</code> or <code>type:Customer Issue</code>). All items remain discoverable in the backlog.</span>
          </div>
        </div>
      )}

      {/* 3. VIEW 1: BOARD ANALYSIS */}
      {view === "analysis" && (
        <div className="board-analysis-view">
          <section className="analysis-section-card board-week-brief">
            <h3>Weekly delivery brief</h3>
            {pulse ? <>
              <p>Snapshot through {new Date(pulse.cutoff).toLocaleString()}. {pulse.opened} opened, {pulse.completed} completed and in the reporting window. {pulse.updated == null ? "Update history is unavailable." : `${pulse.updated} updated.`} {summary?.customer_rule_configured ? ` ${pulse.customer_open} unresolved customer items at cutoff.` : " Customer classification is unavailable."}</p>
              <h4>Needs action · {pulse.attention.length}</h4>
              {!pulse.has_change_history ? <p>Pull this project again to populate priority and activity details.</p> : pulse.attention.length ? <ul>
                {pulse.attention.slice(0, 6).map((item: { id: string; title: string; priority: number; age_days: number; action: string }) => (
                  <li key={item.id}>
                    <button className="text-button" onClick={() => setSelectedItemId(item.id)}>
                      #{item.id} {item.title}
                    </button>
                    <span>P{item.priority} · {item.age_days}d since update · {item.action}</span>
                  </li>
                ))}
              </ul> : <p>No P1/P2 items were unassigned or idle for 14 days in this snapshot.</p>}
            </> : <p>Pull this project for the selected period to see weekly activity and items that need action.</p>}
          </section>
          {/* Top 4 KPI Metrics */}
          <div className="analysis-kpi-grid">
            <div className="analysis-kpi-card">
              <span className="kpi-label">Total Saved Scope</span>
              <strong className="kpi-value">{analysis?.total_tickets ?? "—"}</strong>
              <small className="kpi-subtext">Delivery cohort items</small>
            </div>
            <div className="analysis-kpi-card">
              <span className="kpi-label">Open Backlog</span>
              <strong className="kpi-value">{analysis?.open_count ?? "—"}</strong>
              <small className="kpi-subtext">Active & proposed work</small>
            </div>
            <div className="analysis-kpi-card">
              <span className="kpi-label">In Progress (WIP)</span>
              <strong className="kpi-value text-blue">{analysis?.in_progress_count ?? "—"}</strong>
              <small className="kpi-subtext">Currently executing</small>
            </div>
            <div className="analysis-kpi-card">
              <span className="kpi-label">Completed in Snapshot</span>
              <strong className="kpi-value text-green">{analysis?.completed_count ?? "—"}</strong>
              <small className="kpi-subtext">Resolved / closed</small>
            </div>
          </div>

          {/* Inactivity Alert Cards (7d & 14d aging alerts) */}
          <div className="analysis-aging-row">
            <div
              className={`aging-alert-card warning ${(analysis?.inactive_7d_count ?? 0) > 0 ? "has-items" : ""}`}
              onClick={() => {
                if (analysis?.inactive_7d_items?.length) {
                  setDrilldownTitle("Open Items Inactive for 7+ Days");
                  setDrilldownItems(analysis.inactive_7d_items);
                }
              }}
              onKeyDown={(e) => {
                if ((e.key === "Enter" || e.key === " ") && analysis?.inactive_7d_items?.length) {
                  e.preventDefault();
                  setDrilldownTitle("Open Items Inactive for 7+ Days");
                  setDrilldownItems(analysis.inactive_7d_items);
                }
              }}
              role="button"
              tabIndex={0}
            >
              <div className="aging-card-icon">
                <Clock size={20} />
              </div>
              <div className="aging-card-info">
                <h3>{analysis?.inactive_7d_count ?? 0} Items Inactive for 7+ Days</h3>
                <p>No status or metadata changes recorded in the past 7 days prior to snapshot cutoff.</p>
              </div>
              <span className="drilldown-link">
                Inspect Items <ArrowRight size={13} />
              </span>
            </div>

            <div
              className={`aging-alert-card danger ${(analysis?.inactive_14d_count ?? 0) > 0 ? "has-items" : ""}`}
              onClick={() => {
                if (analysis?.inactive_14d_items?.length) {
                  setDrilldownTitle("Critical Aging: Inactive for 14+ Days");
                  setDrilldownItems(analysis.inactive_14d_items);
                }
              }}
              onKeyDown={(e) => {
                if ((e.key === "Enter" || e.key === " ") && analysis?.inactive_14d_items?.length) {
                  e.preventDefault();
                  setDrilldownTitle("Critical Aging: Inactive for 14+ Days");
                  setDrilldownItems(analysis.inactive_14d_items);
                }
              }}
              role="button"
              tabIndex={0}
            >
              <div className="aging-card-icon">
                <ShieldAlert size={20} />
              </div>
              <div className="aging-card-info">
                <h3>{analysis?.inactive_14d_count ?? 0} Items Inactive for 14+ Days</h3>
                <p>Stale work items at risk of exceeding delivery sprint cycle times.</p>
              </div>
              <span className="drilldown-link">
                Inspect Items <ArrowRight size={13} />
              </span>
            </div>
          </div>

          {/* Column WIP Distribution Against Limits */}
          <div className="analysis-section-card">
            <div className="section-card-header">
              <h3>Board Column Distribution & WIP Limits</h3>
              <p>Work-in-progress counts mapped against configured Azure board limits.</p>
            </div>
            <div className="column-wip-grid">
              {(analysis?.column_distribution || []).map((col) => (
                <div key={col.column_id} className={`column-wip-card ${col.is_exceeded ? "exceeded" : ""}`}>
                  <div className="col-wip-top">
                    <span className="col-name">{col.name}</span>
                    {col.wip_limit > 0 ? (
                      <span className={`wip-pill ${col.is_exceeded ? "exceeded" : ""}`}>
                        {col.count} / {col.wip_limit} WIP
                      </span>
                    ) : (
                      <span className="wip-pill infinite">{col.count} items</span>
                    )}
                  </div>
                  {col.wip_limit > 0 && (
                    <div className="wip-progress-track">
                      <div
                        className={`wip-progress-fill ${col.is_exceeded ? "exceeded" : ""}`}
                        style={{ width: `${Math.min(100, (col.count / col.wip_limit) * 100)}%` }}
                      />
                    </div>
                  )}
                  {col.is_exceeded && (
                    <span className="wip-warning-text">
                      <AlertTriangle size={11} /> WIP limit exceeded by {col.count - col.wip_limit}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* Iteration Estimates & Assignee Workload Grid */}
          <div className="analysis-split-grid">
            {/* Iterations Estimates with Coverage */}
            <div className="analysis-section-card">
              <div className="section-card-header">
                <h3>Estimates by Iteration</h3>
                <p>Story points and estimation coverage across project iterations.</p>
              </div>
              <div className="table-responsive">
                <table className="analysis-table">
                  <thead>
                    <tr>
                      <th>Iteration</th>
                      <th>Items</th>
                      <th>Estimated</th>
                      <th>Coverage</th>
                      <th>Points</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(analysis?.estimates_by_iteration || []).slice(0, 6).map((it, i) => (
                      <tr key={i}>
                        <td className="font-semibold">{it.iteration.split("\\").pop()}</td>
                        <td>{it.total_items}</td>
                        <td>{it.estimated_items}</td>
                        <td>
                          <div className="coverage-bar-cell">
                            <span>{it.coverage_pct}%</span>
                            <div className="coverage-bar-track">
                              <div className="coverage-bar-fill" style={{ width: `${it.coverage_pct}%` }} />
                            </div>
                          </div>
                        </td>
                        <td><strong>{it.total_points} SP</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Assignee Workload */}
            <div className="analysis-section-card">
              <div className="section-card-header">
                <h3>Workload by Assignee</h3>
                <p>Open tickets and active WIP distribution across engineers.</p>
              </div>
              <div className="table-responsive">
                <table className="analysis-table">
                  <thead>
                    <tr>
                      <th>Assignee</th>
                      <th>Open</th>
                      <th>In Progress</th>
                      <th>Points</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(analysis?.workload_by_assignee || []).slice(0, 6).map((who, i) => (
                      <tr key={i}>
                        <td className="font-semibold flex-cell">
                          <User size={13} className="text-muted" />
                          {who.assignee}
                        </td>
                        <td>{who.open_items}</td>
                        <td><span className="badge-tag blue">{who.in_progress_items}</span></td>
                        <td><strong>{who.story_points ? `${who.story_points} SP` : "—"}</strong></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          {/* Ask the Board Semantic Intelligence Section */}
          <div className="ask-board-section">
            <div className="ask-board-header">
              <span className="soft-icon purple">
                <Bot size={18} />
              </span>
              <div>
                <h3>Ask the Board (Natural Language Query)</h3>
                <p>
                  Translate questions into safe read-only filters over the saved project cohort. All counts and matching records are verified in Python.
                </p>
              </div>
            </div>
            <form onSubmit={handleAskBoard} className="ask-board-form">
              <input
                type="text"
                value={askQuestion}
                onChange={(e) => setAskQuestion(e.target.value)}
                placeholder="e.g. Which high priority bugs have been open for more than 7 days without an assignee?"
                className="ask-board-input"
              />
              <Button type="submit" variant="primary" disabled={askLoading || !askQuestion.trim()}>
                {askLoading ? <Loader2 size={14} className="spin-icon" /> : <Wand2 size={14} />}
                Ask
              </Button>
            </form>

            {askResult && (
              <div className="ask-result-card">
                {askResult.supported ? (
                  <>
                    <div className="ask-result-meta">
                      <CheckCircle2 size={16} className="text-green" />
                      <span>{askResult.explanation}</span>
                      <Badge tone="blue">{askResult.count} matches found</Badge>
                    </div>
                    {askResult.matching_items && askResult.matching_items.length > 0 && (
                      <div className="ask-matches-list">
                        {askResult.matching_items.map((m) => (
                          <div
                            key={m.id}
                            className="ask-match-item"
                            onClick={() => setSelectedItemId(m.id)}
                            onKeyDown={(e) => {
                              if (e.key === "Enter" || e.key === " ") {
                                e.preventDefault();
                                setSelectedItemId(m.id);
                              }
                            }}
                            role="button"
                            tabIndex={0}
                          >
                            <span className="match-id">#{m.id}</span>
                            <span className="match-title">{m.title}</span>
                            {m.priority != null && (
                              <Badge tone={m.priority <= 2 ? "orange" : "slate"}>P{m.priority}</Badge>
                            )}
                            <span className="match-assigned">{m.assigned_to}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                ) : (
                  <div className="ask-unsupported">
                    <AlertTriangle size={16} className="text-amber" />
                    <span>{askResult.explanation}</span>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* 4. VIEWS 2, 3, 4, 5: ITEM TABLES & KANBAN */}
      {view !== "analysis" && (
        <div className="board-items-container">
          {/* Filter Bar */}
          <div className="board-filter-bar">
            <div className="search-box">
              <Search size={14} className="search-icon" />
              <input
                type="text"
                placeholder={view === "catalog" ? "Search live Azure catalog by title..." : "Search saved work items by ID, title, tags..."}
                value={search}
                onChange={(e) => { setSearch(e.target.value); setPage(1); }}
                className="board-search-input"
              />
            </div>

            {view !== "catalog" && (
              <div className="filter-dropdowns">
                <select
                  value={filterType}
                  onChange={(e) => { setFilterType(e.target.value); setPage(1); }}
                  className="filter-select"
                >
                  <option value="">All Types</option>
                  <option value="User Story">User Story</option>
                  <option value="Bug">Bug</option>
                  <option value="Task">Task</option>
                  <option value="Feature">Feature</option>
                </select>

                <select
                  value={filterState}
                  onChange={(e) => { setFilterState(e.target.value); setPage(1); }}
                  className="filter-select"
                >
                  <option value="">All States</option>
                  <option value="open">Proposed / New</option>
                  <option value="active">Active / In Progress</option>
                  <option value="waiting">In Review / Waiting</option>
                  <option value="completed">Completed / Closed</option>
                </select>

                <select
                  value={filterPriority}
                  onChange={(e) => { setFilterPriority(e.target.value); setPage(1); }}
                  className="filter-select"
                >
                  <option value="">All Priorities</option>
                  <option value="1">P1 (Critical)</option>
                  <option value="2">P2 (High)</option>
                  <option value="3">P3 (Medium)</option>
                  <option value="4">P4 (Low)</option>
                </select>

                <input
                  type="text"
                  placeholder="Filter assignee..."
                  value={filterAssignee}
                  onChange={(e) => { setFilterAssignee(e.target.value); setPage(1); }}
                  className="filter-select"
                  style={{ minWidth: 130 }}
                />

                {view !== "customer" && (
                  <label className="filter-checkbox-label">
                    <input
                      type="checkbox"
                      checked={customerOnly}
                      onChange={(e) => { setCustomerOnly(e.target.checked); setPage(1); }}
                    />
                    <span>Customer Classified</span>
                  </label>
                )}
              </div>
            )}
          </div>

          {/* VIEW 3: USER STORIES KANBAN */}
          {view === "stories" && (
            <>
              <div className="kanban-board-scroll">
                <div className="kanban-board-grid">
                  {(boardMeta?.columns || []).map((col) => {
                    const colItems = (itemsData.items || []).filter((item) => {
                      if (item.board_column && item.board_column.toLowerCase() === col.name.toLowerCase()) return true;
                      if (col.category && item.state_category === col.category) return true;
                      return false;
                    });

                    return (
                      <div key={col.id} className="kanban-column">
                        <div className="kanban-col-header">
                          <h4>{col.name}</h4>
                          <span className="col-count">{colItems.length}</span>
                        </div>
                        <div className="kanban-cards-stack">
                          {colItems.length === 0 ? (
                            <div className="kanban-empty-drop">No stories in this stage</div>
                          ) : (
                            colItems.map((item) => (
                              <div
                                key={item.id}
                                className="kanban-story-card"
                                onClick={() => setSelectedItemId(item.id)}
                                onKeyDown={(e) => {
                                  if (e.key === "Enter" || e.key === " ") {
                                    e.preventDefault();
                                    setSelectedItemId(item.id);
                                  }
                                }}
                                role="button"
                                tabIndex={0}
                              >
                                <div className="card-top-meta">
                                  <span className="story-id">#{item.id}</span>
                                  {item.story_points !== null && item.story_points !== undefined && (
                                    <span className="sp-pill">{item.story_points} SP</span>
                                  )}
                                </div>
                                <h5 className="story-card-title">{item.title}</h5>
                                <div className="card-bottom-meta">
                                  {item.priority && (
                                    <Badge tone={item.priority <= 2 ? "orange" : "slate"}>P{item.priority}</Badge>
                                  )}
                                  <span className="card-assignee">{item.assigned_to}</span>
                                </div>
                              </div>
                            ))
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
              <div className="table-pagination-row">
                <span className="pagination-info">
                  Showing page {itemsData.page} of {itemsData.total_pages} ({itemsData.total} total stories)
                </span>
                <div className="pagination-buttons">
                  <Button
                    variant="secondary"
                    disabled={itemsData.page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={itemsData.page >= itemsData.total_pages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </>
          )}

          {/* VIEW 2, 4, 5: TABLE LIST (Backlog, Customer Tickets, Catalog) */}
          {view !== "stories" && (
            <div className="board-table-wrapper">
              {loadingItems ? (
                <div className="table-loading-view">
                  <Loader2 size={28} className="spin-icon" />
                  <p>Loading items from Azure DevOps...</p>
                </div>
              ) : itemsData.items.length === 0 ? (
                <div className="table-empty-view">
                  <p>No work items match the selected criteria.</p>
                </div>
              ) : (
                <table className="board-data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Title</th>
                      <th>Type</th>
                      <th>State</th>
                      <th>Priority</th>
                      <th>Estimate</th>
                      <th>Iteration</th>
                      <th>Assigned To</th>
                      {view === "customer" && <th>Customer Flag</th>}
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {itemsData.items.map((item) => (
                      <tr
                        key={item.id}
                        className={`table-item-row ${item.customer_classified ? "customer-highlight" : ""}`}
                        onClick={() => setSelectedItemId(item.id)}
                      >
                        <td className="item-id-cell">
                          <strong>#{item.id}</strong>
                        </td>
                        <td className="item-title-cell">
                          <span className="title-text">{item.title}</span>
                          {item.tags && item.tags.length > 0 && (
                            <div className="item-tags-row">
                              {item.tags.slice(0, 3).map((t, ti) => (
                                <span key={ti} className="mini-tag">{t}</span>
                              ))}
                            </div>
                          )}
                        </td>
                        <td>
                          <span className="badge-tag">{item.type}</span>
                        </td>
                        <td>
                          <Badge tone={item.state === "Completed" || item.state === "Closed" || item.state === "Done" ? "green" : "blue"}>
                            {item.state}
                          </Badge>
                        </td>
                        <td>
                          {item.priority ? (
                            <Badge tone={item.priority <= 2 ? "orange" : "slate"}>P{item.priority}</Badge>
                          ) : "—"}
                        </td>
                        <td>
                          {item.story_points ? <strong>{item.story_points} SP</strong> : "—"}
                        </td>
                        <td className="iteration-cell">
                          {item.iteration_path ? item.iteration_path.split("\\").pop() : "—"}
                        </td>
                        <td className="assignee-cell">
                          <User size={12} className="text-muted" />
                          <span>{item.assigned_to}</span>
                        </td>
                        {view === "customer" && (
                          <td>
                            {item.customer_classified ? (
                              <Badge tone="green">Verified Customer</Badge>
                            ) : (
                              <Badge tone="slate">Standard</Badge>
                            )}
                          </td>
                        )}
                        <td className="action-cell">
                          <button
                            type="button"
                            className="inspect-btn"
                            onClick={(e) => {
                              e.stopPropagation();
                              setSelectedItemId(item.id);
                            }}
                          >
                            Inspect
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              {/* Pagination Controls */}
              <div className="table-pagination-row">
                <span className="pagination-info">
                  Showing page {itemsData.page} of {itemsData.total_pages} ({itemsData.total} total items)
                </span>
                <div className="pagination-buttons">
                  <Button
                    variant="secondary"
                    disabled={itemsData.page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                  >
                    Previous
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={itemsData.page >= itemsData.total_pages}
                    onClick={() => setPage((p) => p + 1)}
                  >
                    Next
                  </Button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 5. ITEM DETAIL DRAWER */}
      <ItemDetailDrawer
        streamId={streamId}
        itemId={selectedItemId}
        period={period}
        onClose={() => setSelectedItemId(null)}
      />

      {/* 6. DRILLDOWN MODAL FOR AGING INACTIVE ITEMS */}
      {drilldownTitle && createPortal(
        <div className="drilldown-modal-overlay" onClick={closeDrilldown}>
          <div
            ref={drilldownRef}
            className="drilldown-modal"
            role="dialog"
            aria-modal="true"
            aria-label={drilldownTitle}
            tabIndex={-1}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="drilldown-modal-header">
              <h3>{drilldownTitle}</h3>
              <button
                type="button"
                className="modal-close-icon"
                aria-label="Close aging items dialog"
                onClick={closeDrilldown}
              >
                &times;
              </button>
            </div>
            <div className="drilldown-modal-body">
              <table className="analysis-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Title</th>
                    <th>State</th>
                    <th>Priority</th>
                    <th>Days Inactive</th>
                    <th>Assigned To</th>
                    <th>Action</th>
                  </tr>
                </thead>
                <tbody>
                  {drilldownItems.map((item) => (
                    <tr key={item.id}>
                      <td><strong>#{item.id}</strong></td>
                      <td>{item.title}</td>
                      <td><Badge tone="blue">{item.state}</Badge></td>
                      <td>{item.priority ? <Badge tone={item.priority <= 2 ? "orange" : "slate"}>P{item.priority}</Badge> : "—"}</td>
                      <td><strong className="text-amber">{item.age_days}d</strong></td>
                      <td>{item.assigned_to}</td>
                      <td>
                        <button
                          type="button"
                          className="inspect-btn"
                          onClick={() => {
                            setDrilldownTitle(null);
                            setSelectedItemId(item.id);
                          }}
                        >
                          Inspect
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>,
        document.body,
      )}

      {/* 7. ON-DEMAND RISK BRIEF MODAL */}
      {showRiskModal && createPortal(
        <div className="risk-modal-overlay" onClick={closeRiskModal}>
          <div
            ref={riskModalRef}
            className="risk-modal"
            role="dialog"
            aria-modal="true"
            aria-label="Executive Risk Brief"
            tabIndex={-1}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="risk-modal-header">
              <div className="inline-title">
                <Sparkles size={20} className="text-purple" />
                <div>
                  <h3>Executive Risk Brief</h3>
                  <p>AI synthesized findings substantiated with server-verified Azure evidence links</p>
                </div>
              </div>
              <button
                type="button"
                className="modal-close-icon"
                aria-label="Close risk brief"
                onClick={closeRiskModal}
              >
                &times;
              </button>
            </div>
            <div className="risk-modal-body">
              {riskBriefLoading ? (
                <div className="risk-loading">
                  <Loader2 size={32} className="spin-icon" />
                  <p>Analyzing telemetry facts and synthesizing verified delivery risks...</p>
                </div>
              ) : riskBriefData ? (
                <div className="risk-content">
                  <div className="risk-summary-callout">
                    <strong>Executive Synthesis:</strong>
                    <p>{riskBriefData.summary}</p>
                    {riskBriefData.error && (
                      <p className="form-error">{riskBriefData.error}</p>
                    )}
                  </div>
                  <div className="risk-items-list">
                    {(riskBriefData.risk_items || []).map((r, idx) => (
                      <div key={idx} className="risk-item-card">
                        <div className="risk-item-top">
                          <h4>{r.title}</h4>
                        </div>
                        <p className="risk-analysis">{r.analysis}</p>
                        <div className="risk-action-box">
                          <strong>Recommended Action:</strong>
                          <span>{r.recommended_action}</span>
                        </div>
                        {r.evidence && r.evidence.length > 0 && (
                          <div className="risk-evidence-row">
                            <span className="evidence-label">Verified Azure Items:</span>
                            {r.evidence.map((ev) => (
                              <a
                                key={ev.id}
                                href={ev.url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="evidence-link-pill"
                              >
                                #{ev.id} <ExternalLink size={10} />
                              </a>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ) : null}
            </div>
          </div>
        </div>,
        document.body,
      )}
    </div>
  );
}

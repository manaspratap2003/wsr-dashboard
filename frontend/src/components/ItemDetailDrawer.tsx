import { createPortal } from "react-dom";
import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Clock,
  ExternalLink,
  FileText,
  History,
  Layers,
  Link2,
  Loader2,
  MessageSquare,
  Paperclip,
  Tag,
  User,
  X,
} from "lucide-react";
import { Badge, useDialogAccessibility } from "./ui";
import { api } from "../lib/api";
import { sanitizeHtml } from "../lib/sanitize";
import type { ItemDetail } from "../types";

interface Props {
  streamId: "df" | "mb";
  itemId: string | number | null;
  period: string;
  onClose: () => void;
}

export default function ItemDetailDrawer({
  streamId,
  itemId,
  period,
  onClose,
}: Props) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<ItemDetail | null>(null);
  const [activeTab, setActiveTab] = useState<
    "overview" | "description" | "criteria" | "relations" | "comments" | "history"
  >("overview");
  const drawerRef = useRef<HTMLDivElement>(null);

  useDialogAccessibility(Boolean(itemId), onClose, drawerRef);

  useEffect(() => {
    if (!itemId) {
      setData(null);
      setError(null);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    api<ItemDetail>(`/workstreams/${streamId}/boards/items/${itemId}`, {
      signal: controller.signal,
    })
      .then((res) => {
        setData(res);
        setLoading(false);
      })
      .catch((err) => {
        if ((err as Error).name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load work item details.");
        setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, [streamId, itemId]);

  if (!itemId) return null;

  return createPortal(
    <div className="item-drawer-overlay" onClick={onClose} role="dialog" aria-modal="true" aria-label={data?.title || `Work item #${itemId}`}>
      <div
        ref={drawerRef}
        className="item-drawer"
        onClick={(e) => e.stopPropagation()}
        tabIndex={-1}
      >
        {/* Drawer Header */}
        <div className="item-drawer-header">
          <div className="item-drawer-title-row">
            <span className="drawer-item-type-badge">
              {data?.work_item_type || "Work Item"} #{itemId}
            </span>
            <div className="drawer-actions">
              {data?.url && (
                <a
                  href={data.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="open-azure-btn"
                  title="Open in Azure DevOps"
                >
                  <ExternalLink size={14} />
                  Open in Azure DevOps
                </a>
              )}
              <button
                type="button"
                className="drawer-close-btn"
                onClick={onClose}
                aria-label="Close drawer"
              >
                <X size={18} />
              </button>
            </div>
          </div>

          <h2 className="drawer-title">{data?.title || `Loading work item #${itemId}...`}</h2>

          {/* Historical context banner */}
          <div className="drawer-historical-banner">
            <Clock size={13} />
            <span>
              Reporting week ending <strong>{period}</strong>. Work item details and discussion retrieved live from Azure DevOps.
            </span>
          </div>

          {/* Quick Meta Chips */}
          {data && (
            <div className="drawer-chips-row">
              <Badge tone={data.state === "Closed" || data.state === "Completed" || data.state === "Done" ? "green" : "blue"}>
                {data.state}
              </Badge>
              {data.priority && (
                <Badge tone={data.priority <= 2 ? "orange" : "slate"}>
                  P{data.priority}
                </Badge>
              )}
              {data.story_points !== null && data.story_points !== undefined && (
                <Badge tone="purple">
                  {data.story_points} SP
                </Badge>
              )}
              {data.assigned_to && (
                <span className="drawer-chip-assigned">
                  <User size={12} />
                  {data.assigned_to}
                </span>
              )}
            </div>
          )}

          {/* Drawer Tabs */}
          <div className="drawer-tab-bar" role="tablist">
            <button
              className={`drawer-tab-btn ${activeTab === "overview" ? "active" : ""}`}
              onClick={() => setActiveTab("overview")}
              role="tab"
              aria-selected={activeTab === "overview"}
            >
              <Layers size={14} />
              Overview
            </button>
            <button
              className={`drawer-tab-btn ${activeTab === "description" ? "active" : ""}`}
              onClick={() => setActiveTab("description")}
              role="tab"
              aria-selected={activeTab === "description"}
            >
              <FileText size={14} />
              Description
            </button>
            <button
              className={`drawer-tab-btn ${activeTab === "criteria" ? "active" : ""}`}
              onClick={() => setActiveTab("criteria")}
              role="tab"
              aria-selected={activeTab === "criteria"}
            >
              <FileText size={14} />
              Criteria
            </button>
            <button
              className={`drawer-tab-btn ${activeTab === "relations" ? "active" : ""}`}
              onClick={() => setActiveTab("relations")}
              role="tab"
              aria-selected={activeTab === "relations"}
            >
              <Link2 size={14} />
              Links ({data?.relations?.length || 0})
            </button>
            <button
              className={`drawer-tab-btn ${activeTab === "comments" ? "active" : ""}`}
              onClick={() => setActiveTab("comments")}
              role="tab"
              aria-selected={activeTab === "comments"}
            >
              <MessageSquare size={14} />
              Discussion ({data?.comments?.length || 0})
            </button>
            <button
              className={`drawer-tab-btn ${activeTab === "history" ? "active" : ""}`}
              onClick={() => setActiveTab("history")}
              role="tab"
              aria-selected={activeTab === "history"}
            >
              <History size={14} />
              History ({data?.history?.length || 0})
            </button>
          </div>
        </div>

        {/* Drawer Body */}
        <div className="item-drawer-body">
          {loading && (
            <div className="drawer-loading-view">
              <Loader2 size={32} className="spin-icon" />
              <p>Fetching work item details and discussion from Azure DevOps...</p>
            </div>
          )}

          {error && (
            <div className="drawer-error-view">
              <AlertCircle size={28} className="text-red" />
              <h3>Failed to load item detail</h3>
              <p>{error}</p>
            </div>
          )}

          {!loading && !error && data && (
            <div className="drawer-tab-panel">
              {/* Tab 1: Overview */}
              {activeTab === "overview" && (
                <div className="drawer-overview-grid">
                  <div className="drawer-meta-section">
                    <h3>Classification & Planning</h3>
                    <div className="drawer-meta-table">
                      <div className="meta-row">
                        <span className="meta-label">Area Path</span>
                        <span className="meta-value">{data.area_path || "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Iteration</span>
                        <span className="meta-value">{data.iteration_path || "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Reason</span>
                        <span className="meta-value">{data.reason || "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Severity</span>
                        <span className="meta-value">{data.severity || "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Board Column</span>
                        <span className="meta-value">{data.board_column || "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Board Swimlane</span>
                        <span className="meta-value">{data.board_lane || "Default"}</span>
                      </div>
                    </div>
                  </div>

                  <div className="drawer-meta-section">
                    <h3>People & Dates</h3>
                    <div className="drawer-meta-table">
                      <div className="meta-row">
                        <span className="meta-label">Assigned To</span>
                        <span className="meta-value">{data.assigned_to}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Created By</span>
                        <span className="meta-value">{data.created_by || "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Created Date</span>
                        <span className="meta-value">{data.created_at ? new Date(data.created_at).toLocaleString() : "—"}</span>
                      </div>
                      <div className="meta-row">
                        <span className="meta-label">Changed Date</span>
                        <span className="meta-value">{data.changed_at ? new Date(data.changed_at).toLocaleString() : "—"}</span>
                      </div>
                    </div>
                  </div>

                  {data.tags && data.tags.length > 0 && (
                    <div className="drawer-meta-section">
                      <h3>Tags</h3>
                      <div className="drawer-tags-wrap">
                        {data.tags.map((tag: string, i: number) => (
                          <span key={i} className="drawer-tag-pill">
                            <Tag size={11} />
                            {tag}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Tab 2: Description */}
              {activeTab === "description" && (
                <div className="drawer-rich-content">
                  {data.description ? (
                    <div
                      className="rich-html-rendered"
                      dangerouslySetInnerHTML={{ __html: sanitizeHtml(data.description) }}
                    />
                  ) : (
                    <p className="drawer-empty-text">No description provided in Azure DevOps.</p>
                  )}
                </div>
              )}

              {/* Tab 3: Acceptance Criteria */}
              {activeTab === "criteria" && (
                <div className="drawer-rich-content">
                  {data.acceptance_criteria ? (
                    <div
                      className="rich-html-rendered"
                      dangerouslySetInnerHTML={{ __html: sanitizeHtml(data.acceptance_criteria) }}
                    />
                  ) : (
                    <p className="drawer-empty-text">No acceptance criteria or repro steps recorded.</p>
                  )}
                </div>
              )}

              {/* Tab 4: Links & Relations */}
              {activeTab === "relations" && (
                <div className="drawer-relations-list">
                  {(!data.relations || data.relations.length === 0) ? (
                    <p className="drawer-empty-text">No linked work items or attachments found.</p>
                  ) : (
                    data.relations.map((rel, idx) => (
                      <div key={idx} className="drawer-relation-card">
                        <div className="rel-icon">
                          {rel.is_work_item ? <Link2 size={16} /> : <Paperclip size={16} />}
                        </div>
                        <div className="rel-details">
                          <span className="rel-type">{rel.name || rel.rel}</span>
                          <span className="rel-title">
                            {rel.is_work_item ? `Work Item #${rel.target_id}` : rel.url}
                          </span>
                          {rel.comment && <span className="rel-comment">{rel.comment}</span>}
                        </div>
                        {rel.url && (
                          <a
                            href={rel.url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="rel-link"
                          >
                            <ExternalLink size={13} />
                          </a>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Tab 5: Comments / Discussion */}
              {activeTab === "comments" && (
                <div className="drawer-comments-stream">
                  {(!data.comments || data.comments.length === 0) ? (
                    <p className="drawer-empty-text">No comments in discussion stream.</p>
                  ) : (
                    data.comments.map((c, idx) => (
                      <div key={idx} className="drawer-comment-card">
                        <div className="comment-header">
                          <div className="comment-author">
                            <User size={13} />
                            <strong>{c.author || "Azure User"}</strong>
                          </div>
                          <span className="comment-date">
                            {c.created_at ? new Date(c.created_at).toLocaleString() : ""}
                          </span>
                        </div>
                        <div
                          className="comment-text rich-html-rendered"
                          dangerouslySetInnerHTML={{ __html: sanitizeHtml(c.text) }}
                        />
                      </div>
                    ))
                  )}
                </div>
              )}

              {/* Tab 6: History */}
              {activeTab === "history" && (
                <div className="drawer-history-timeline">
                  {(!data.history || data.history.length === 0) ? (
                    <p className="drawer-empty-text">No revision history available.</p>
                  ) : (
                    data.history.map((rev, idx) => (
                      <div key={idx} className="drawer-history-node">
                        <div className="history-dot" />
                        <div className="history-content">
                          <div className="history-title-row">
                            <span className="history-rev">Rev {rev.rev}</span>
                            <span className="history-author">{rev.changed_by || "System"}</span>
                            <span className="history-date">
                              {rev.changed_date ? new Date(rev.changed_date).toLocaleString() : ""}
                            </span>
                          </div>
                          {rev.state && (
                            <span className="history-state-change">State: {rev.state}</span>
                          )}
                          {rev.reason && (
                            <span className="history-reason">Reason: {rev.reason}</span>
                          )}
                          {rev.comment && (
                            <p className="history-comment">{rev.comment}</p>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>,
    document.body,
  );
}

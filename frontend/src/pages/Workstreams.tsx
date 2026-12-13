import { lazy, Suspense, useCallback, useState } from "react";
import {
  ArrowDown,
  ArrowUpRight,
  Check,
  ChevronRight,
  Plus,
  Search,
  Settings2,
  Trash2,
  Users,
} from "lucide-react";
import {
  Avatar,
  Badge,
  Button,
  Modal,
  PageHeading,
  StageFooter,
} from "../components/ui";
import { useWorkspace } from "../lib/store";
import type { Health, Workstream } from "../types";
import { displayMetric } from "../data/workspace";

const NetflixWorkstreamModal = lazy(() => import("../components/NetflixWorkstreamModal"));

export default function Workstreams() {
  const { data, saveWorkstream, deleteWorkstream, notify, navigate } = useWorkspace();
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState("All workstreams");
  const [editing, setEditing] = useState<Workstream | null>(null);
  const [adding, setAdding] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState<Workstream | null>(null);
  const [storyBoardStream, setStoryBoardStream] = useState<"df" | "mb" | null>(null);
  const close = useCallback(() => {
    setEditing(null);
    setAdding(false);
  }, []);
  const filtered = data.workstreams.filter(
    (w) =>
      `${w.name} ${w.owner}`.toLowerCase().includes(search.toLowerCase()) &&
      (filter === "All workstreams" || w.health === filter),
  );
  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      await saveWorkstream(editing, adding);
      notify(adding ? "Workstream added." : "Workstream updated.");
      close();
    } catch (error) {
      notify((error as Error).message);
    }
  };
  const add = () => {
    setAdding(true);
    setEditing({
      id: "",
      name: "",
      short: "",
      color: "blue",
      description: "",
      owner: "",
      source: "Azure DevOps",
      open: 0,
      closed: 0,
      health: "On track",
      progress: 0,
    });
  };
  const removeWorkstream = async () => {
    if (!confirmDelete) return;
    try {
      await deleteWorkstream(confirmDelete.id);
      notify(`Removed ${confirmDelete.name}.`);
      setConfirmDelete(null);
      close();
    } catch (error) {
      notify((error as Error).message);
    }
  };
  return (
    <>
      <PageHeading
        eyebrow="STEP 02 OF 05"
        title="Teams & Workstreams"
        description="Keep owners, workstream health, and team delivery roster aligned."
        action={
          <Button onClick={add}>
            <Plus size={16} />
            Add workstream
          </Button>
        }
      />
      <div className="workstream-stats">
        <div>
          <span className="soft-icon blue">
            <Users size={19} />
          </span>
          <strong>
            {data.workstreams.length}
            <span>workstreams</span>
          </strong>
        </div>
        <div>
          <span className="little-dot green" />
          <strong>
            {data.workstreams.filter((w) => w.health === "On track").length}
            <span>on track</span>
          </strong>
        </div>
        <div>
          <span className="little-dot orange" />
          <strong>
            {
              data.workstreams.filter((w) => w.health === "Needs attention")
                .length
            }
            <span>need attention</span>
          </strong>
        </div>
        <p>Shared workspace</p>
      </div>
      <div className="toolbar">
        <label className="search-field">
          <Search size={17} />
          <input
            aria-label="Search workstreams"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search workstreams or people…"
          />
        </label>
        <label className="select-wrap">
          <Settings2 size={15} />
          <select
            aria-label="Filter workstreams"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option>All workstreams</option>
            <option>On track</option>
            <option>Needs attention</option>
          </select>
        </label>
      </div>
      <div className="workstream-grid">
        {filtered.map((w) => (
          <article className="panel workstream-card" key={w.id}>
            <div className="source-top">
              <span className={`workstream-icon large ${w.color}`}>
                {w.short}
              </span>
              <Badge tone={w.health === "On track" ? "green" : "orange"}>
                {w.health}
              </Badge>
            </div>
            <h2>{w.name}</h2>
            <p className="workstream-desc">{w.description}</p>
            <div className="ws-number-row">
              <div>
                <strong>{displayMetric(w.open)}</strong>
                <span>Open tickets</span>
              </div>
              <div>
                <strong>{displayMetric(w.closed)}</strong>
                <span>Closed this week</span>
              </div>
              <div className="ws-source">
                <span>A</span>
                <small>{w.source || "Azure DevOps"}</small>
              </div>
            </div>
            <div className="progress-label">
              <span>Delivery progress</span>
              <strong>{w.progress}%</strong>
            </div>
            <div className="progress-track">
              <div className={w.color} style={{ width: `${w.progress}%` }} />
            </div>
            <div className="ws-card-footer">
              <div className="owner">
                <Avatar name={w.owner} />
                <span>{w.owner}</span>
              </div>
              <div className="ws-card-actions">
                {(w.id === "df" || w.id === "mb") && (
                  <Button
                    variant="secondary"
                    onClick={() => setStoryBoardStream(w.id as "df" | "mb")}
                  >
                    Story Board
                    <ChevronRight size={15} />
                  </Button>
                )}
                <button
                  className="text-button"
                  onClick={() =>
                    setEditing(
                      data.workstreams.find((item) => item.id === w.id) || w,
                    )
                  }
                >
                  Edit details
                  <ChevronRight size={15} />
                </button>
              </div>
            </div>
          </article>
        ))}
      </div>
      {!filtered.length && (
        <div className="empty-state">
          <Search size={28} />
          <h2>No matching workstreams</h2>
          <p>Try another name or reset your filters.</p>
          <Button
            variant="secondary"
            onClick={() => {
              setSearch("");
              setFilter("All workstreams");
            }}
          >
            Clear filters
          </Button>
        </div>
      )}
      <div className="quiet-note">
        <Check size={16} />
        <span>Workstream updates are saved in PostgreSQL.</span>
        <ArrowDown size={14} />
      </div>
      <StageFooter
        label="Stage 02 of 05 · Workstream ownership and delivery health synchronized"
        action="Continue to Azure DevOps"
        onNext={() => navigate("sources")}
      />
      {/* Netflix-style Story Board Modal */}
      {storyBoardStream && (
        <Suspense fallback={<div className="page-loading" role="status">Loading Story Board…</div>}>
          <NetflixWorkstreamModal
            streamId={storyBoardStream}
            initialTab="story_board"
            onClose={() => setStoryBoardStream(null)}
          />
        </Suspense>
      )}

      {editing && (
        <Modal
          title={adding ? "A new workstream" : `Edit ${editing.name}`}
          subtitle="Keep your team, ownership and reporting details together."
          onClose={close}
        >
          <form onSubmit={save} className="form-stack">
            <label>
              Workstream name
              <input
                required
                maxLength={60}
                value={editing.name}
                onChange={(e) =>
                  setEditing({ ...editing, name: e.target.value })
                }
              />
            </label>
            <label>
              Description
              <textarea
                required
                rows={2}
                maxLength={300}
                value={editing.description}
                onChange={(e) =>
                  setEditing({ ...editing, description: e.target.value })
                }
              />
            </label>
            <div className="form-columns">
              <label>
                Owner
                <input
                  required
                  value={editing.owner}
                  onChange={(e) =>
                    setEditing({ ...editing, owner: e.target.value })
                  }
                />
              </label>
              <label>
                Source
                <select
                  value={editing.source}
                  onChange={(e) =>
                    setEditing({ ...editing, source: e.target.value })
                  }
                >
                  {["Azure DevOps"].map(
                    (s) => (
                      <option key={s}>{s}</option>
                    ),
                  )}
                </select>
              </label>
            </div>
            <label>
              Health
              <select
                value={editing.health}
                onChange={(e) =>
                  setEditing({ ...editing, health: e.target.value as Health })
                }
              >
                <option>On track</option>
                <option>Needs attention</option>
              </select>
            </label>
            <label>
              Delivery progress · {editing.progress}%
              <input
                type="range"
                min="0"
                max="100"
                value={editing.progress}
                onChange={(e) =>
                  setEditing({ ...editing, progress: Number(e.target.value) })
                }
              />
            </label>
            <div className="modal-actions">
              {!adding && editing.id && (
                <Button
                  type="button"
                  variant="ghost"
                  className="disconnect-btn"
                  onClick={() => setConfirmDelete(editing)}
                >
                  <Trash2 size={14} />
                  Delete
                </Button>
              )}
              <Button type="button" variant="secondary" onClick={close}>
                Cancel
              </Button>
              <Button type="submit">
                Save workstream
                <ArrowUpRight size={15} />
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {confirmDelete && (
        <Modal
          title={`Delete ${confirmDelete.name}?`}
          subtitle="This removes the workstream card from the roster. Saved Azure snapshots remain intact."
          onClose={() => setConfirmDelete(null)}
        >
          <div className="modal-actions">
            <Button
              type="button"
              variant="secondary"
              onClick={() => setConfirmDelete(null)}
            >
              Keep workstream
            </Button>
            <Button type="button" onClick={() => void removeWorkstream()}>
              Confirm delete
            </Button>
          </div>
        </Modal>
      )}
    </>
  );
}

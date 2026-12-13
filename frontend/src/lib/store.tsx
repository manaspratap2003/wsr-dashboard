import { createContext, useContext, useEffect, useRef, useState } from "react";
import type { ReactNode } from "react";
import { initialState } from "../data/workspace";
import { api, ApiError, downloadReport, setCsrfToken } from "./api";
import { useTheme } from "./theme";
import type {
  PullRun,
  ReportSlide,
  SavedReport,
  Session,
  Stage,
  Workstream,
  WorkspaceState,
} from "../types";

type Draft = Pick<WorkspaceState, "notes" | "focus" | "resolved" | "aiDraft">;

const VALID_STAGES: Stage[] = ["overview", "workstreams", "sources", "review", "presentation"];

function readUrlState(): { stage: Stage; period: string } {
  const params = new URLSearchParams(window.location.search);
  const rawStage = params.get("stage");
  const stage: Stage = VALID_STAGES.includes(rawStage as Stage) ? (rawStage as Stage) : "overview";
  const rawPeriod = params.get("period") || "";
  const period = /^\d{4}-\d{2}-\d{2}$/.test(rawPeriod) ? rawPeriod : "";
  return { stage, period };
}

function writeUrlState(stage: Stage, period: string, replace = false) {
  const url = new URL(window.location.href);
  url.searchParams.set("stage", stage);
  if (period) url.searchParams.set("period", period);
  else url.searchParams.delete("period");
  const nextHref = `${url.pathname}${url.search}${url.hash}`;
  if (replace) {
    window.history.replaceState({ stage, period }, "", nextHref);
  } else if (`${window.location.pathname}${window.location.search}${window.location.hash}` !== nextHref) {
    window.history.pushState({ stage, period }, "", nextHref);
  }
}

function useWorkspaceState() {
  const theme = useTheme();
  const initialUrl = readUrlState();
  const [data, setData] = useState<WorkspaceState>(initialState);
  const dataRef = useRef(data);
  const [stage, setStage] = useState<Stage>(initialUrl.stage);
  const [session, setSession] = useState<Session | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [authConfig, setAuthConfig] = useState({ ssoEnabled: false });
  const [toast, setToast] = useState("");
  const [saveStatus, setSaveStatus] = useState<"saved" | "saving" | "error">(
    "saved",
  );
  const [pulling, setPulling] = useState(false);
  const [pullRuns, setPullRuns] = useState<PullRun[]>([]);
  const pending = useRef<{ period: string; draft: Draft } | null>(null);
  const timer = useRef<number | null>(null);
  const saveQueue = useRef<Promise<void>>(Promise.resolve());
  const draftGeneration = useRef(0);
  const workspaceRequest = useRef(0);
  const versions = useRef<Record<string, number>>({});

  function acceptWorkspace(next: WorkspaceState, syncUrl = false) {
    versions.current[next.period] = next.version;
    dataRef.current = next;
    setData(next);
    if (syncUrl) writeUrlState(stage, next.period, true);
  }

  useEffect(() => {
    let active = true;
    async function restore() {
      const config = await api<{ ssoEnabled: boolean }>("/auth/config").catch(
        () => ({ ssoEnabled: false }),
      );
      if (active) setAuthConfig(config);
      try {
        const result = await api<{ user: Session; csrfToken: string }>(
          "/auth/me",
        );
        setCsrfToken(result.csrfToken);
        const query = initialUrl.period ? `?period=${initialUrl.period}` : "";
        const workspace = await api<WorkspaceState>(`/workspace${query}`).catch(() =>
          api<WorkspaceState>("/workspace"),
        );
        if (active) {
          acceptWorkspace(workspace, true);
          setSession(result.user);
        }
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 401) && active)
          setToast(
            error instanceof Error
              ? error.message
              : "Session could not be loaded.",
          );
      } finally {
        if (active) setAuthLoading(false);
      }
    }
    void restore();
    const expired = () => {
      setSession(null);
      setCsrfToken("");
      setToast("Your session expired. Please sign in again.");
    };
    const onPopState = () => {
      const next = readUrlState();
      setStage(next.stage);
      if (next.period && next.period !== dataRef.current.period) {
        void reloadWorkspace(next.period).catch(() => {});
      }
    };
    window.addEventListener("wsr:session-expired", expired);
    window.addEventListener("popstate", onPopState);
    return () => {
      active = false;
      window.removeEventListener("wsr:session-expired", expired);
      window.removeEventListener("popstate", onPopState);
    };
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timeout = window.setTimeout(() => setToast(""), 5000);
    return () => window.clearTimeout(timeout);
  }, [toast]);

  async function login(email: string, password: string) {
    const result = await api<{ user: Session; csrfToken: string }>(
      "/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) },
    );
    setCsrfToken(result.csrfToken);
    const destination = readUrlState();
    const workspace = await api<WorkspaceState>(
      destination.period ? `/workspace?period=${destination.period}` : "/workspace",
    ).catch((error) => {
      if (destination.period && error instanceof ApiError && [404, 422].includes(error.status))
        return api<WorkspaceState>("/workspace");
      throw error;
    });
    acceptWorkspace(workspace);
    setStage(destination.stage);
    writeUrlState(destination.stage, workspace.period, true);
    setSession(result.user);
    setToast("Signed in. Your workspace is ready.");
  }

  function flushDraft(): Promise<void> {
    if (timer.current) {
      window.clearTimeout(timer.current);
      timer.current = null;
    }
    const change = pending.current;
    pending.current = null;
    if (change) {
      const { aiDraft, ...draft } = change.draft;
      saveQueue.current = saveQueue.current
        .catch(() => {})
        .then(async () => {
          try {
            const result = await api<{
              version: number;
              slides: ReportSlide[];
            }>(`/periods/${change.period}/draft`, {
              method: "PATCH",
              body: JSON.stringify({
                ...draft,
                ai_draft: aiDraft,
                version: versions.current[change.period],
              }),
            });
            versions.current[change.period] = result.version;
            if (!pending.current) {
              setSaveStatus("saved");
              if (dataRef.current.period === change.period) {
                const next = {
                  ...dataRef.current,
                  version: result.version,
                  slides: result.slides,
                };
                dataRef.current = next;
                setData(next);
              }
            }
          } catch (error) {
            setSaveStatus("error");
            setToast(
              error instanceof Error
                ? error.message
                : "Your changes could not be saved.",
            );
            throw error;
          }
        });
    }
    return saveQueue.current;
  }

  function updateDraft(change: Partial<Draft>) {
    draftGeneration.current += 1;
    const next = { ...dataRef.current, ...change };
    dataRef.current = next;
    setData(next);
    pending.current = {
      period: next.period,
      draft: {
        notes: next.notes,
        focus: next.focus,
        resolved: next.resolved,
        aiDraft: "aiDraft" in change ? change.aiDraft : pending.current?.draft.aiDraft,
      },
    };
    setSaveStatus("saving");
    if (timer.current) window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => {
      void flushDraft().catch(() => {});
    }, 450);
  }

  async function reloadWorkspace(period = dataRef.current.period) {
    const request = ++workspaceRequest.current;
    await flushDraft();
    const generation = draftGeneration.current;
    const workspace = await api<WorkspaceState>(`/workspace?period=${period}`);
    if (request !== workspaceRequest.current) return;
    const latest = dataRef.current;
    acceptWorkspace(
      generation !== draftGeneration.current && latest.period === period
        ? {
            ...workspace,
            notes: latest.notes,
            focus: latest.focus,
            resolved: latest.resolved,
            aiDraft: latest.aiDraft,
          }
        : workspace,
    );
  }

  async function changePeriod(period: string) {
    try {
      await reloadWorkspace(period);
      writeUrlState(stage, period);
    } catch (error) {
      setToast((error as Error).message);
    }
  }

  async function createPeriod(period: string) {
    await flushDraft();
    const workspace = await api<WorkspaceState>(`/periods/${period}`, { method: "POST" });
    acceptWorkspace(workspace);
    writeUrlState(stage, workspace.period);
  }

  async function logout() {
    try {
      await flushDraft();
    } catch {
      setToast(
        "Your latest edits could not be saved. Resolve the save error before signing out.",
      );
      return;
    }
    try {
      await api("/auth/logout", { method: "POST" });
      setSession(null);
      setCsrfToken("");
      setToast("");
      acceptWorkspace(initialState);
    } catch (error) {
      setToast((error as Error).message);
    }
  }

  async function saveWorkstream(workstream: Workstream, creating: boolean) {
    const {
      name,
      description,
      owner,
      source,
      health,
      progress,
      color,
      version,
    } = workstream;
    await api(creating ? "/workstreams" : `/workstreams/${workstream.id}`, {
      method: creating ? "POST" : "PUT",
      body: JSON.stringify({
        name,
        description,
        owner,
        source,
        health,
        progress,
        color,
        ...(creating ? {} : { version }),
      }),
    });
    await reloadWorkspace();
  }

  async function deleteWorkstream(id: string) {
    await api(`/workstreams/${id}`, { method: "DELETE" });
    await reloadWorkspace();
  }

  async function pullData() {
    if (pulling) return;
    setPulling(true);
    try {
      await flushDraft();
      const generation = draftGeneration.current;
      const period = dataRef.current.period;
      const result = await api<{ run: PullRun; workspace: WorkspaceState }>(
        "/pulls",
        { method: "POST", body: JSON.stringify({ period }) },
      );
      // Read the saved view again after queued edits, respecting a week changed during the pull.
      await flushDraft();
      const selectedPeriod = dataRef.current.period;
      const workspace = await api<WorkspaceState>(
        `/workspace?period=${selectedPeriod}`,
      );
      const latest = dataRef.current;
      if (latest.period === selectedPeriod) {
        acceptWorkspace(
          generation !== draftGeneration.current
            ? {
                ...workspace,
                notes: latest.notes,
                focus: latest.focus,
                resolved: latest.resolved,
                aiDraft: latest.aiDraft,
              }
            : workspace,
        );
      }
      setPullRuns(await api<PullRun[]>("/pulls"));
      setToast(
        result.run.status === "succeeded"
          ? "Data pulled from your connected sources."
          : result.run.status === "partial"
            ? "Some sources failed. Check the pull results below."
            : "No sources completed. Check the pull results below.",
      );
    } catch (error) {
      setToast((error as Error).message);
    } finally {
      setPulling(false);
    }
  }

  async function loadPullHistory() {
    try {
      setPullRuns(await api<PullRun[]>("/pulls"));
    } catch (error) {
      setToast((error as Error).message);
    }
  }

  async function exportReport(selection: number[], title: string, slideIds: string[]) {
    await flushDraft();
    const report = await api<SavedReport>("/reports", {
      method: "POST",
      body: JSON.stringify({
        period: dataRef.current.period,
        title,
        selection,
        slide_ids: slideIds,
      }),
    });
    const next = {
      ...dataRef.current,
      reports: [report, ...dataRef.current.reports].slice(0, 50),
    };
    dataRef.current = next;
    setData(next);
    await downloadReport(report);
    return report;
  }

  const navigate = (next: Stage) => {
    setStage(next);
    writeUrlState(next, dataRef.current.period);
    window.scrollTo({
      top: 0,
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "auto"
        : "smooth",
    });
  };
  return {
    theme,
    data,
    stage,
    navigate,
    session,
    toast,
    notify: setToast,
    authLoading,
    authConfig,
    login,
    logout,
    changePeriod,
    createPeriod,
    updateDraft,
    saveStatus,
    reloadWorkspace,
    saveWorkstream,
    deleteWorkstream,
    pullData,
    pulling,
    pullRuns,
    loadPullHistory,
    exportReport,
  };
}

type Workspace = ReturnType<typeof useWorkspaceState>;
const WorkspaceContext = createContext<Workspace | null>(null);
export function WorkspaceProvider({ children }: { children: ReactNode }) {
  return (
    <WorkspaceContext.Provider value={useWorkspaceState()}>
      {children}
    </WorkspaceContext.Provider>
  );
}
export function useWorkspace() {
  const context = useContext(WorkspaceContext);
  if (!context) throw new Error("Workspace provider missing");
  return context;
}

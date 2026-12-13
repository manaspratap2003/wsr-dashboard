export type Stage =
  | "overview"
  | "sources"
  | "workstreams"
  | "review"
  | "presentation";
export type Health = "On track" | "Needs attention";

export interface Workstream {
  id: string;
  name: string;
  short: string;
  color: string;
  description: string;
  owner: string;
  source: string;
  open: number | null;
  closed: number | null;
  health: Health;
  progress: number;
  version?: number;
}

export interface Source {
  id: string;
  name: string;
  description: string;
  color: string;
  initials: string;
  connected: boolean;
  url: string;
  scope: string;
  authType: "bearer" | "basic" | "pat";
  username: string;
  hasCredentials: boolean;
  adapterReady: boolean;
  version: number;
  lastPullAt: string | null;
  lastError: string | null;
}

export interface AzureConnectionStatus {
  id: string;
  name: string;
  organization: string;
  project: string;
  url: string;
  connected: boolean;
  health: string;
  checkedAt: string | null;
}

export interface SavedReport {
  id: string;
  title: string;
  date: string;
  createdAt: string;
  status: "creating" | "ready" | "failed";
  dataKind: string;
}

export interface Session {
  name: string;
  email: string;
  method: "manual" | "sso";
}

export interface ReportSlide {
  id: string;
  section?: string;
  dataKind?: "empty" | "sample" | "live";
  title: string;
  subtitle: string;
  kind: "cover" | "metrics" | "table" | "flow" | "text" | "chart";
  metrics?: { label: string; value: string; detail: string }[];
  headers?: string[];
  rows?: (string | number)[][];
  row_links?: (string | null)[];
  paragraphs?: string[];
  series?: WeeklyPoint[];
  speaker_notes?: string;
  chart?: { labels: string[]; series: { name: string; values: number[] }[] };
}

export interface WeeklyPoint {
  week: string;
  opened: number;
  closed: number;
}

export interface ReportingPeriod {
  value: string;
  label: string;
  ending: string;
}

export interface BoardColumn {
  id: string;
  name: string;
  wip_limit?: number;
  column_type?: string;
  category?: string;
  state_mappings?: Record<string, string>;
}

export interface BoardMeta {
  resolved?: boolean;
  source?: string;
  fallback_reason?: string;
  team?: string;
  board?: string;
  columns: BoardColumn[];
  swimlanes?: { id: string; name: string; color?: string | null }[];
}

export interface BoardAgingItem {
  id: string;
  title: string;
  type: string;
  state: string;
  priority: number | null;
  assigned_to: string;
  age_days: number;
  url: string | null;
}

export interface BoardAnalysis {
  total_tickets: number;
  open_count: number;
  in_progress_count: number;
  completed_count: number;
  column_distribution: {
    column_id: string;
    name: string;
    count: number;
    wip_limit: number;
    column_type: string;
    is_exceeded: boolean;
  }[];
  status_distribution: { state: string; count: number }[];
  inactive_7d_count: number;
  inactive_7d_items?: BoardAgingItem[];
  inactive_14d_count: number;
  inactive_14d_items?: BoardAgingItem[];
  estimates_by_iteration: {
    iteration: string;
    total_items: number;
    estimated_items: number;
    coverage_pct: number;
    total_points: number;
  }[];
  workload_by_assignee: {
    assignee: string;
    open_items: number;
    in_progress_items: number;
    story_points: number;
  }[];
}

export interface DeliveryPulse {
  has_change_history: boolean;
  window_start: string;
  cutoff: string;
  opened: number;
  completed: number;
  updated: number | null;
  customer_open: number | null;
  attention: {
    id: string;
    title: string;
    priority: number;
    age_days: number;
    action: string;
    url: string | null;
  }[];
}

export interface ProjectWsrItem {
  id: string;
  title: string;
  type: string;
  state: string;
  priority?: number;
  assigned_to?: string;
  changed_at?: string | null;
  iteration?: string;
  url?: string;
}

export interface ProjectWsrData {
  id?: string;
  name?: string;
  short?: string;
  organization?: string;
  project?: string;
  url?: string;
  owner?: string;
  period?: string;
  is_sample_wsr?: boolean;
  strategic_update?: string[];
  highlights?: {
    engineering?: string[];
    solution_consulting?: string[];
  };
  blockers_risks?: { title: string; detail: string }[];
  next_week_focus?: string[];
  delivery_metrics?: {
    cycle_time_days?: number | null;
    cycle_time_label?: string;
    average_velocity?: number;
    velocity_iterations?: { sprint: string; planned: number; completed: number }[];
    customer_tickets?: {
      total_worked_on?: number;
      closed?: number;
      new_this_week?: number;
      breakdown?: { name: string; count: number; color: string }[];
    };
    regression_suite?: {
      total_hours?: number;
      items?: { name: string; hours: number }[];
    };
    release_validation_time?: {
      manual_qa?: string;
      automated_pipeline?: string;
      narrative?: string;
    };
  };
  sc_metrics?: {
    total_tickets?: number;
    closed?: number;
    open?: number;
    l1_l2?: number;
    current_l3?: number;
    new_additions_l3?: number;
    quality_metrics?: { ftr_resolution?: number; acknowledged_24h?: number };
    top_categories?: { name: string; count: number }[];
    top_clients?: { name: string; count: number }[];
    daily_closures?: { date: string; count: number }[];
  };
  delivery_plan?: {
    num?: number;
    work_item?: string;
    feature?: string;
    priority?: string;
    type?: string;
    owner?: string;
    qa_ownership?: string;
    status?: string;
    due_sprint?: string;
    dependencies?: string;
  }[];
  weekly_items?: {
    updated: ProjectWsrItem[];
    non_updated: ProjectWsrItem[];
    total_updated?: number;
    total_non_updated?: number;
  };
  pipelines?: {
    name: string;
    branch: string;
    duration: string;
    last_run: string;
    status: string;
  }[];
}

export interface CustomerTicketMatrix {
  scTotal: number | null;
  scClosed: number | null;
  scOpen: number | null;
  scAwaitingInfo: number | null;
  scAwaitingChange: number | null;
  scWindow: string | null;
  customerRaised: number | null;
  customerClosed: number | null;
  customerOpen: number | null;
  slaBreaches: number | null;
}

export interface DeliveryScorecard {
  opened: number | null;
  completed: number | null;
  updated: number | null;
  backlog: number | null;
  cycleDays: number | null;
  velocity: number | null;
}

export interface RegressionMatrixRow {
  application: string;
  dataKind: "empty" | "sample" | "live";
  cases: number | null;
  automatedCases: number | null;
  automatedCoverage: number | null;
  caught: number | null;
  escaped: number | null;
  ct: number | null;
  flaky: number | null;
  execution: string | null;
}

export interface ProjectReport {
  id: "df" | "mb";
  name: string;
  project: string;
  organization: string;
  url: string;
  dataKind: "empty" | "sample" | "live";
  metrics: Record<string, number | null>;
  weeklyData: WeeklyPoint[];
  warnings: string[];
  analysis: BoardAnalysis | null;
  pulse: DeliveryPulse | null;
  savedAt: string | null;
  wsr: ProjectWsrData;
  customerTickets?: CustomerTicketMatrix;
  deliveryScorecard?: DeliveryScorecard;
  regression?: RegressionMatrixRow;
}

export interface BoardSummaryResponse {
  stream_id: string;
  project: { name: string; organization: string; project: string; url: string };
  period: string;
  board: BoardMeta;
  customer_rule: string | null;
  customer_rule_configured: boolean;
  snapshot_cutoff: string;
  pulled_at: string | null;
  total_saved_tickets: number;
  analysis: BoardAnalysis;
  pulse: DeliveryPulse | null;
  warnings: string[];
}

export interface BoardItem {
  id: string | number;
  external_id?: string;
  title: string;
  type: string;
  state: string;
  state_category?: string;
  priority: number | null;
  assigned_to: string;
  area_path?: string | null;
  iteration_path?: string | null;
  iteration?: string | null;
  created_at?: string | null;
  changed_at?: string | null;
  story_points?: number | null;
  parent_id?: number | null;
  board_column?: string | null;
  board_lane?: string | null;
  tags?: string[];
  customer_classified?: boolean;
  customer_name?: string | null;
  url?: string | null;
}

export interface BoardItemsResponse {
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  items: BoardItem[];
}

export interface ItemDetail {
  id: number;
  title: string;
  work_item_type: string;
  state: string;
  reason: string | null;
  area_path: string | null;
  iteration_path: string | null;
  created_at: string | null;
  created_by: string | null;
  changed_at: string | null;
  changed_by: string | null;
  assigned_to: string;
  assigned_email: string | null;
  priority: number | null;
  severity: string | null;
  story_points: number | null;
  description: string;
  acceptance_criteria: string;
  tags: string[];
  board_column: string | null;
  board_lane: string | null;
  board_done: boolean | null;
  url: string;
  project_name: string;
  organization: string;
  relations: {
    rel: string;
    name: string;
    url: string;
    target_id: string | null;
    comment: string | null;
    is_work_item: boolean;
  }[];
  comments: {
    id: number | null;
    text: string;
    author: string;
    created_at: string | null;
  }[];
  history: {
    rev: number;
    changed_date: string | null;
    changed_by: string | null;
    state: string | null;
    reason: string | null;
    comment: string | null;
  }[];
  fetched_at: string;
}

export interface RiskBriefResponse {
  summary: string;
  error?: string;
  risk_items: {
    title: string;
    analysis: string;
    recommended_action: string;
    evidence?: { id: number; url: string }[];
  }[];
}

export interface AskBoardResponse {
  supported: boolean;
  explanation: string;
  count?: number;
  matching_items?: {
    id: string;
    title: string;
    type: string;
    state: string;
    priority: number | null;
    assigned_to: string;
    url: string | null;
  }[];
}

export interface WorkspaceState {
  sources: Source[];
  workstreams: Workstream[];
  notes: string;
  focus: string;
  resolved: string[];
  speakerNotes?: Record<string, string>;
  aiDraft?: Record<string, unknown> | null;
  approvedTakeaways?: Record<string, string[]>;
  reports: SavedReport[];
  period: string;
  version: number;
  periods: ReportingPeriod[];
  timezone: string;
  dataKind: "empty" | "sample" | "live";
  metrics: Record<string, number | null>;
  weeklyData: WeeklyPoint[];
  slides: ReportSlide[];
  tables: Record<string, string[][]>;
  projectReports?: ProjectReport[];
  regressionMatrix?: RegressionMatrixRow[];
  freshness: {
    source: string;
    pulledAt: string | null;
    status: string;
    error: string | null;
  }[];
}

export interface PullRun {
  id: string;
  period: string;
  status: "running" | "succeeded" | "partial" | "failed";
  phase: "fetching" | "saving" | "completed" | "failed";
  startedAt: string;
  finishedAt: string | null;
  results: {
    source?: string;
    status?: string;
    records?: number;
    error?: string;
  }[];
}

export interface ApiStatus {
  checkedAt: string;
  period: string;
  api: { status: string };
  database: { status: string; latencyMs: number };
  sources: {
    id: string;
    name: string;
    description: string;
    color: string;
    initials: string;
    configured: boolean;
    adapterReady: boolean;
    url: string;
    scope: string;
    health: {
      status: string;
      message: string;
      checkedAt: string | null;
      latencyMs: number | null;
    };
    lastSavedAt: string | null;
    recordCount: number | null;
    lastError: string | null;
    scopeChanged: boolean;
    warnings?: string[];
  }[];
  runs: PullRun[];
  activeRun: PullRun | null;
}

import type { WorkspaceState } from "../types";

export const initialState: WorkspaceState = {
  period: "",
  version: 1,
  periods: [],
  timezone: "Asia/Kolkata",
  dataKind: "empty",
  sources: [],
  workstreams: [],
  notes: "",
  focus: "",
  resolved: [],
  reports: [],
  metrics: {},
  weeklyData: [],
  tables: {},
  slides: [],
  freshness: [],
};

export const checks = [
  {
    id: "cycle",
    title: "Confirm the cycle-time definition",
    detail: "Confirm that the reporting method matches your Azure DevOps source data.",
    label: "Metric definition",
    color: "blue",
  },
];

export function displayMetric(value: number | null | undefined, suffix = "") {
  return value == null ? "—" : `${value}${suffix}`;
}

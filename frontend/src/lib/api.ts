const API_URL = import.meta.env.VITE_API_URL || "/api/v1";
const TOKEN_KEY = "token";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

// FastAPI sends errors as {detail: "text"} or {detail: [{msg, loc}, ...]}
function readDetail(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: string; loc?: unknown[] };
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : "";
    return field ? `${field}: ${first.msg}` : (first.msg ?? fallback);
  }
  return fallback;
}

async function send(path: string, options: RequestInit): Promise<Response> {
  const headers = new Headers(options.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  try {
    return await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await send(path, options);
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(readDetail(body, `Request failed (${response.status})`), response.status);
  }
  return body as T;
}

/* ---------- Types ---------- */

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface DatasetItem {
  id: string;
  original_filename: string;
  file_type: string;
  row_count: number;
  column_count: number;
  status: string;
  created_at: string;
}

export interface ChartSpec {
  chart_type: "histogram" | "bar" | "scatter" | "line";
  title: string;
  x_label: string;
  y_label: string;
  data: Record<string, string | number>[];
}

export interface Insight {
  category: string;
  title: string;
  description: string;
  severity: "info" | "warning" | "critical";
}

export interface AgentLog {
  agent_name: string;
  status: "completed" | "failed";
  duration_seconds: number;
  error_message: string | null;
}

export interface Outlier {
  column: string;
  count: number;
  normal_range: [number, number];
  mean: number;
  examples: { row_index: number; value: number; z_score: number }[];
}

export interface Anomalies {
  row_count: number;
  enough_data: boolean;
  outliers: Outlier[];
  duplicate_rows: number;
  high_missing_columns: { column: string; missing_percent: number }[];
  total_flagged: number;
}

export interface ForecastPoint {
  date: string;
  value: number;
  lower: number;
  upper: number;
}

export interface ForecastSeries {
  column: string;
  aggregation: "sum" | "mean";
  frequency: "day" | "week" | "month";
  method: string;
  history_points: number;
  history: { date: string; value: number }[];
  forecast: ForecastPoint[];
  change_percent: number;
  direction: "up" | "down" | "flat";
  backtest_error_percent: number | null;
}

export interface Forecast {
  possible: boolean;
  reason: string | null;
  date_column?: string;
  frequency?: string;
  forecasts: ForecastSeries[];
}

export interface EdaStats {
  numerical_summary?: Record<string, { mean: number; median: number; std: number; min: number; max: number }>;
  correlations?: { column_a: string; column_b: string; correlation: number }[];
}

export interface Analysis {
  id: string;
  understanding_summary: string | null;
  cleaning_recommendations: string[] | null;
  eda_stats: EdaStats | null;
  eda_summary: string | null;
  anomalies: Anomalies | null;
  anomaly_summary: string | null;
  forecast: Forecast | null;
  forecast_summary: string | null;
  charts: ChartSpec[] | null;
  insights: Insight[] | null;
  agent_logs: AgentLog[] | null;
  errors: string[] | null;
}

export interface AnalysisListItem {
  id: string;
  dataset_id: string;
  status: string;
  created_at: string;
}

export type AskResultData =
  | { type: "scalar"; value: string | number | boolean | null }
  | { type: "list"; items: (string | number | boolean | null)[]; total_items: number }
  | { type: "dict"; items: Record<string, string | number | boolean | null> }
  | { type: "table"; columns: string[]; rows: Record<string, string | number | boolean | null>[]; total_rows: number };

export interface AskResponse {
  conversation_id: string;
  answered: boolean;
  answer: string;
  code: string | null;
  result: AskResultData | null;
}

/* ---------- Calls ---------- */

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (full_name: string, email: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name, email, password }),
    }),
  me: () => request<User>("/auth/me"),

  datasets: () => request<DatasetItem[]>("/datasets"),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DatasetItem>("/datasets/upload", { method: "POST", body: form });
  },

  analyze: async (datasetId: string): Promise<Analysis> => {
    const run = await request<Omit<Analysis, "id"> & { analysis_id: string }>(`/datasets/${datasetId}/analyze`, {
      method: "POST",
    });
    return { ...run, id: run.analysis_id };
  },
  analyses: () => request<AnalysisListItem[]>("/analyses"),
  analysis: (id: string) => request<Analysis>(`/analyses/${id}`),

  ask: (datasetId: string, question: string, conversationId: string | null) =>
    request<AskResponse>(`/datasets/${datasetId}/ask`, {
      method: "POST",
      body: JSON.stringify({ question, conversation_id: conversationId }),
    }),

  // The report needs the login token, so a plain link will not work: fetch it, then save it.
  downloadReport: async (analysisId: string) => {
    const response = await send(`/analyses/${analysisId}/report`, {});
    if (!response.ok) throw new ApiError("Could not build the report.", response.status);
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `report_${analysisId}.pdf`;
    link.click();
    URL.revokeObjectURL(url);
  },
};
const API_URL = import.meta.env.VITE_API_URL || "/api/v1";
const TOKEN_KEY = "token";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

// FastAPI sends errors as {detail: "text"} or {detail: [{msg, loc}, ...]}
function readDetail(body: unknown, fallback: string): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { msg?: string; loc?: unknown[] };
    const field = Array.isArray(first.loc) ? String(first.loc[first.loc.length - 1]) : "";
    return field ? `${field}: ${first.msg}` : (first.msg ?? fallback);
  }
  return fallback;
}

async function send(path: string, options: RequestInit): Promise<Response> {
  const headers = new Headers(options.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (options.body && !(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  try {
    return await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw new ApiError("Cannot reach the server. Is the backend running?", 0);
  }
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await send(path, options);
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(readDetail(body, `Request failed (${response.status})`), response.status);
  }
  return body as T;
}

/* ---------- Types ---------- */

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface DatasetItem {
  id: string;
  original_filename: string;
  file_type: string;
  row_count: number;
  column_count: number;
  status: string;
  created_at: string;
}

export interface ChartSpec {
  chart_type: "histogram" | "bar" | "scatter" | "line";
  title: string;
  x_label: string;
  y_label: string;
  data: Record<string, string | number>[];
}

export interface Insight {
  category: string;
  title: string;
  description: string;
  severity: "info" | "warning" | "critical";
}

export interface AgentLog {
  agent_name: string;
  status: "completed" | "failed";
  duration_seconds: number;
  error_message: string | null;
}

export interface Outlier {
  column: string;
  count: number;
  normal_range: [number, number];
  mean: number;
  examples: { row_index: number; value: number; z_score: number }[];
}

export interface Anomalies {
  row_count: number;
  enough_data: boolean;
  outliers: Outlier[];
  duplicate_rows: number;
  high_missing_columns: { column: string; missing_percent: number }[];
  total_flagged: number;
}

export interface EdaStats {
  numerical_summary?: Record<string, { mean: number; median: number; std: number; min: number; max: number }>;
  correlations?: { column_a: string; column_b: string; correlation: number }[];
}

export interface Analysis {
  id: string;
  understanding_summary: string | null;
  cleaning_recommendations: string[] | null;
  eda_stats: EdaStats | null;
  eda_summary: string | null;
  anomalies: Anomalies | null;
  anomaly_summary: string | null;
  charts: ChartSpec[] | null;
  insights: Insight[] | null;
  agent_logs: AgentLog[] | null;
  errors: string[] | null;
}

export interface AnalysisListItem {
  id: string;
  dataset_id: string;
  status: string;
  created_at: string;
}

export type AskResultData =
  | { type: "scalar"; value: string | number | boolean | null }
  | { type: "list"; items: (string | number | boolean | null)[]; total_items: number }
  | { type: "dict"; items: Record<string, string | number | boolean | null> }
  | { type: "table"; columns: string[]; rows: Record<string, string | number | boolean | null>[]; total_rows: number };

export interface AskResponse {
  conversation_id: string;
  answered: boolean;
  answer: string;
  code: string | null;
  result: AskResultData | null;
}

/* ---------- Calls ---------- */

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  register: (full_name: string, email: string, password: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ full_name, email, password }),
    }),
  me: () => request<User>("/auth/me"),

  datasets: () => request<DatasetItem[]>("/datasets"),
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<DatasetItem>("/datasets/upload", { method: "POST", body: form });
  },

  analyze: async (datasetId: string): Promise<Analysis> => {
    const run = await request<Omit<Analysis, "id"> & { analysis_id: string }>(`/datasets/${datasetId}/analyze`, {
      method: "POST",
    });
    return { ...run, id: run.analysis_id };
  },
  analyses: () => request<AnalysisListItem[]>("/analyses"),
  analysis: (id: string) => request<Analysis>(`/analyses/${id}`),

  ask: (datasetId: string, question: string, conversationId: string | null) =>
    request<AskResponse>(`/datasets/${datasetId}/ask`, {
      method: "POST",
      body: JSON.stringify({ question, conversation_id: conversationId }),
    }),

  // The report needs the login token, so a plain link will not work: fetch it, then save it.
  downloadReport: async (analysisId: string) => {
    const response = await send(`/analyses/${analysisId}/report`, {});
    if (!response.ok) throw new ApiError("Could not build the report.", response.status);
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement("a");
    link.href = url;
    link.download = `report_${analysisId}.pdf`;
    link.click();
    URL.revokeObjectURL(url);
  },
};

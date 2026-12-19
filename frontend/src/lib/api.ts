import type {
  AdminJobsRequest,
  AgentRunCreate,
  ApplicationCreate,
  ApplicationUpdate,
  ConfirmActionsRequest,
  SavedSearchCreate,
  SavedSearchUpdate,
  ProfileUpdate,
  UnsubscribeRequest,
} from "./api-types";
import type {
  AgentRun,
  AgentRunListResponse,
  Application,
  ApplicationListResponse,
  Job,
  JobListResponse,
  OutboxItem,
  OutboxListResponse,
  Profile,
  SavedSearch,
  SavedSearchListResponse,
} from "./types";

let accessToken: string | null = null;

export function setAccessToken(token: string | null): void {
  accessToken = token;
}

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

type QueryValue = string | number | boolean | undefined | null | string[];

function buildQuery(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) {
      for (const item of value) search.append(key, item);
    } else {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.headers as Record<string, string> | undefined),
  };
  if (options.body !== undefined && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (accessToken) {
    headers["Authorization"] = `Bearer ${accessToken}`;
  }
  const response = await fetch(path, { ...options, headers });
  if (!response.ok) {
    let detail = response.statusText || `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload?.detail !== undefined) {
        detail =
          typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail);
      }
    } catch {
      // keep status text
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => apiFetch<{ status: string }>("/api/health"),

  me: () => apiFetch<Profile>("/api/me"),
  updateMe: (body: ProfileUpdate) =>
    apiFetch<Profile>("/api/me", { method: "PATCH", body: JSON.stringify(body) }),
  deleteMe: () => apiFetch<{ deleted: boolean }>("/api/me", { method: "DELETE" }),

  jobs: (params: Record<string, QueryValue>) =>
    apiFetch<JobListResponse>(`/api/jobs${buildQuery(params)}`),
  recommended: (limit = 20) =>
    apiFetch<JobListResponse>(`/api/jobs/recommended${buildQuery({ limit })}`),
  job: (jobId: string) => apiFetch<Job>(`/api/jobs/${encodeURIComponent(jobId)}`),
  saveJob: (jobId: string) =>
    apiFetch<Application>(`/api/jobs/${encodeURIComponent(jobId)}/save`, { method: "POST" }),
  unsaveJob: (jobId: string) =>
    apiFetch<{ saved: boolean; jobId: string }>(
      `/api/jobs/${encodeURIComponent(jobId)}/save`,
      { method: "DELETE" },
    ),

  applications: (params: Record<string, QueryValue> = {}) =>
    apiFetch<ApplicationListResponse>(`/api/applications${buildQuery(params)}`),
  createApplication: (body: ApplicationCreate) =>
    apiFetch<Application>("/api/applications", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateApplication: (jobId: string, body: ApplicationUpdate) =>
    apiFetch<Application>(`/api/applications/${encodeURIComponent(jobId)}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),

  savedSearches: (params: Record<string, QueryValue> = {}) =>
    apiFetch<SavedSearchListResponse>(`/api/saved-searches${buildQuery(params)}`),
  createSavedSearch: (body: SavedSearchCreate) =>
    apiFetch<SavedSearch>("/api/saved-searches", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  updateSavedSearch: (searchId: string, body: SavedSearchUpdate) =>
    apiFetch<SavedSearch>(`/api/saved-searches/${encodeURIComponent(searchId)}`, {
      method: "PATCH",
      body: JSON.stringify(body),
    }),
  deleteSavedSearch: (searchId: string) =>
    apiFetch<{ deleted: boolean; searchId: string }>(
      `/api/saved-searches/${encodeURIComponent(searchId)}`,
      { method: "DELETE" },
    ),

  agentRuns: (params: Record<string, QueryValue> = {}) =>
    apiFetch<AgentRunListResponse>(`/api/agent/runs${buildQuery(params)}`),
  startRun: (body: AgentRunCreate) =>
    apiFetch<AgentRun>("/api/agent/runs", { method: "POST", body: JSON.stringify(body) }),
  run: (runId: string) => apiFetch<AgentRun>(`/api/agent/runs/${encodeURIComponent(runId)}`),
  confirmRun: (runId: string, actionIds?: string[]) => {
    const body: ConfirmActionsRequest = actionIds ? { actionIds } : {};
    return apiFetch<AgentRun>(`/api/agent/runs/${encodeURIComponent(runId)}/confirm`, {
      method: "POST",
      body: JSON.stringify(body),
    });
  },

  unsubscribe: (body: UnsubscribeRequest) =>
    apiFetch<{ unsubscribed: boolean }>("/api/unsubscribe", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  adminLoadJobs: (body: AdminJobsRequest) =>
    apiFetch<{ created: number; updated: number }>("/api/admin/jobs", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  adminOutbox: (params: Record<string, QueryValue> = {}) =>
    apiFetch<OutboxListResponse>(`/api/admin/outbox${buildQuery(params)}`),
  adminRetryOutbox: (key: string) =>
    apiFetch<OutboxItem>(`/api/admin/outbox/${encodeURIComponent(key)}/retry`, {
      method: "POST",
    }),
};

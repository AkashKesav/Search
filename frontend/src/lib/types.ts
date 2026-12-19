import type { JobIn, SavedSearchFilters } from "./api-types";

export type ApplicationStatus = "saved" | "applied" | "interview" | "offer" | "rejected" | "withdrawn";
export type ApplicationStatusFilter = ApplicationStatus;
export type SearchFrequency = "daily" | "weekly";

export const APPLICATION_STATUSES: ApplicationStatus[] = [
  "saved",
  "applied",
  "interview",
  "offer",
  "rejected",
  "withdrawn",
];

export interface Job {
  jobId: string;
  title: string;
  company: string;
  location: string;
  country: string;
  remote: boolean;
  seniority: string;
  visaSponsorship: boolean;
  salaryMin: number | null;
  salaryMax: number | null;
  deadline: number | null;
  tags: string[];
  postedAt: number;
  status: string;
  url: string;
  description?: string;
  saved?: boolean;
}

export interface JobListResponse {
  items: Job[];
  nextToken: string | null;
}

export interface Profile {
  userId: string;
  role?: string;
  email?: string | null;
  emailOptIn: boolean;
  skills: string[];
  targetRoles: string[];
  locations: string[];
  needsVisaSponsorship: boolean;
  resumeText: string;
  createdAt?: number;
  updatedAt?: number;
}

export interface Application {
  userId?: string;
  jobId: string;
  job?: Job | null;
  status: ApplicationStatus;
  notes: string;
  appliedAt?: number | null;
  deadline?: number | null;
  deadlineDay?: string | null;
  savedAt?: number;
  createdAt?: number;
  updatedAt?: number;
}

export interface ApplicationListResponse {
  items: Application[];
  nextToken: string | null;
}

export interface SavedSearch {
  userId?: string;
  searchId: string;
  name: string;
  filters: SavedSearchFilters;
  frequency: SearchFrequency;
  enabled: boolean;
  nextRunAt?: number | null;
  lastRunAt?: number | null;
  createdAt?: number;
  updatedAt?: number;
}

export interface SavedSearchListResponse {
  items: SavedSearch[];
  nextToken: string | null;
}

export interface AgentStep {
  type?: string;
  text?: string;
  tool?: string;
  input?: Record<string, unknown>;
  result?: unknown;
  actionId?: string;
  [key: string]: unknown;
}

export interface ProposedAction {
  id: string;
  tool: string;
  input: Record<string, unknown>;
  description?: string;
  status: "proposed" | "applied" | "failed";
  result?: unknown;
  error?: string;
}

export interface AgentRun {
  runId: string;
  status: "PENDING" | "RUNNING" | "COMPLETED" | "FAILED";
  message: string;
  steps: AgentStep[];
  result: string | null;
  proposedActions: ProposedAction[];
  usage: { inputTokens?: number; outputTokens?: number; [key: string]: unknown };
  error: string | null;
  createdAt?: number;
  updatedAt?: number;
}

export interface AgentRunListResponse {
  items: AgentRun[];
  nextToken: string | null;
}

export interface OutboxItem {
  idempotencyKey: string;
  userId?: string;
  template?: string;
  data?: Record<string, unknown>;
  status: string;
  attempts?: number;
  nextAttemptAt?: number;
  createdAt?: number;
  lastError?: string;
}

export interface OutboxListResponse {
  items: OutboxItem[];
  nextToken: string | null;
}

export type { JobIn, SavedSearchFilters };

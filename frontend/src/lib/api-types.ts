// Generated from openapi.json by scripts/generate-api.mjs. Do not edit manually.

export interface AdminJobsRequest {
  jobs: JobIn[];
}

export interface AgentRunCreate {
  clientRequestId?: string | null;
  message: string;
}

export interface ApplicationCreate {
  jobId: string;
  notes?: string;
  status?: "saved" | "applied" | "interview" | "offer" | "rejected" | "withdrawn";
}

export interface ApplicationUpdate {
  notes?: string | null;
  status?: "saved" | "applied" | "interview" | "offer" | "rejected" | "withdrawn" | null;
}

export interface ConfirmActionsRequest {
  actionIds?: string[] | null;
}

export interface HTTPValidationError {
  detail?: ValidationError[];
}

export interface JobIn {
  company: string;
  country?: string;
  deadline?: number | null;
  description?: string;
  jobId: string;
  location?: string;
  postedAt: number;
  remote?: boolean;
  salaryMax?: number | null;
  salaryMin?: number | null;
  seniority?: string;
  status?: "OPEN" | "CLOSED" | "FILLED" | "EXPIRED";
  tags?: string[];
  title: string;
  url?: string;
  visaSponsorship?: boolean;
}

export interface ProfileUpdate {
  emailOptIn?: boolean | null;
  locations?: string[] | null;
  needsVisaSponsorship?: boolean | null;
  resumeText?: string | null;
  skills?: string[] | null;
  targetRoles?: string[] | null;
}

export interface SavedSearchCreate {
  enabled?: boolean;
  filters?: SavedSearchFilters;
  frequency?: "daily" | "weekly";
  name: string;
}

export interface SavedSearchFilters {
  country?: string | null;
  deadlineBefore?: number | null;
  minSalary?: number | null;
  q?: string;
  remote?: boolean | null;
  seniority?: string | null;
  tags?: string[];
  visa?: boolean | null;
}

export interface SavedSearchUpdate {
  enabled?: boolean | null;
  filters?: SavedSearchFilters | null;
  frequency?: "daily" | "weekly" | null;
  name?: string | null;
}

export interface UnsubscribeRequest {
  token: string;
}

export interface ValidationError {
  ctx?: Record<string, unknown>;
  input?: unknown;
  loc: string | number[];
  msg: string;
  type: string;
}

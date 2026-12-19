"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { AuthGate } from "@/components/AuthForm";
import { api, ApiError } from "@/lib/api";
import {
  APPLICATION_STATUSES,
  type Application,
  type ApplicationStatus,
} from "@/lib/types";

function formatDate(epoch?: number | null): string {
  if (!epoch) return "-";
  return new Date(epoch * 1000).toLocaleDateString();
}

function ApplicationRow({ application }: { application: Application }) {
  const queryClient = useQueryClient();
  const [notes, setNotes] = useState(application.notes ?? "");

  const updateMutation = useMutation({
    mutationFn: (body: { status?: ApplicationStatus; notes?: string }) =>
      api.updateApplication(application.jobId, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const unsaveMutation = useMutation({
    mutationFn: () => api.unsaveJob(application.jobId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["applications"] });
    },
  });

  const job = application.job;
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <Link
            href={`/jobs/detail/?id=${encodeURIComponent(application.jobId)}`}
            className="font-semibold text-slate-900 hover:underline"
          >
            {job?.title ?? application.jobId}
          </Link>
          <p className="text-sm text-slate-600">
            {job?.company ?? ""}
            {job?.location ? ` · ${job.location}` : ""}
          </p>
          {application.deadline ? (
            <p className="text-xs text-slate-500">
              Deadline {formatDate(application.deadline)}
            </p>
          ) : null}
        </div>
        <div className="flex items-center gap-2">
          <select
            value={application.status}
            onChange={(event) =>
              updateMutation.mutate({ status: event.target.value as ApplicationStatus })
            }
            className="rounded border border-slate-300 px-2 py-1 text-sm"
          >
            {APPLICATION_STATUSES.map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </select>
          {application.status === "saved" ? (
            <button
              onClick={() => unsaveMutation.mutate()}
              className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-50"
            >
              Unsave
            </button>
          ) : null}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <input
          value={notes}
          onChange={(event) => setNotes(event.target.value)}
          placeholder="Notes"
          className="min-w-[200px] flex-1 rounded border border-slate-300 px-3 py-1 text-sm"
        />
        <button
          onClick={() => updateMutation.mutate({ notes })}
          disabled={updateMutation.isPending}
          className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60"
        >
          Save notes
        </button>
      </div>
      {updateMutation.error || unsaveMutation.error ? (
        <p className="mt-2 text-sm text-red-600">
          {((updateMutation.error ?? unsaveMutation.error) as Error)?.message ?? "Action failed."}
        </p>
      ) : null}
    </div>
  );
}

function ApplicationsView() {
  const [status, setStatus] = useState("");
  const query = useQuery({
    queryKey: ["applications", status],
    queryFn: () => api.applications({ limit: 50, status: status || undefined }),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Applications</h1>
        <select
          value={status}
          onChange={(event) => setStatus(event.target.value)}
          className="rounded border border-slate-300 px-2 py-1 text-sm"
        >
          <option value="">All statuses</option>
          {APPLICATION_STATUSES.map((value) => (
            <option key={value} value={value}>
              {value}
            </option>
          ))}
        </select>
      </div>
      {query.isLoading ? <p className="text-slate-500">Loading...</p> : null}
      {query.error ? (
        <p className="text-red-600">
          {query.error instanceof ApiError ? query.error.message : "Failed to load applications."}
        </p>
      ) : null}
      {query.data && query.data.items.length === 0 ? (
        <p className="text-slate-500">
          No applications yet. <Link href="/jobs/" className="underline">Browse jobs</Link>.
        </p>
      ) : null}
      <div className="space-y-3">
        {query.data?.items.map((application) => (
          <ApplicationRow key={application.jobId} application={application} />
        ))}
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <AuthGate>
      <ApplicationsView />
    </AuthGate>
  );
}

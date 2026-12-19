"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { AuthGate } from "@/components/AuthForm";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { JobIn } from "@/lib/types";

function AdminView() {
  const { isAdmin } = useAuth();
  const queryClient = useQueryClient();
  const [seedText, setSeedText] = useState("");
  const [loadMessage, setLoadMessage] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const outboxQuery = useQuery({
    queryKey: ["outbox"],
    queryFn: () => api.adminOutbox({ limit: 50 }),
    enabled: isAdmin,
  });

  const loadMutation = useMutation({
    mutationFn: (jobs: JobIn[]) => api.adminLoadJobs({ jobs }),
    onSuccess: (result) => {
      setLoadMessage(`Loaded ${result.created} new jobs and updated ${result.updated}.`);
      void queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (error) => {
      setLoadError(error instanceof ApiError ? error.message : "Failed to load jobs.");
    },
  });

  const retryMutation = useMutation({
    mutationFn: (key: string) => api.adminRetryOutbox(key),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["outbox"] });
    },
  });

  function handleLoad(event: FormEvent) {
    event.preventDefault();
    setLoadMessage(null);
    setLoadError(null);
    try {
      const parsed = JSON.parse(seedText);
      const jobs: JobIn[] = Array.isArray(parsed) ? parsed : parsed.jobs;
      if (!Array.isArray(jobs) || jobs.length === 0) {
        throw new Error("Expected a non-empty array of jobs or an object with a jobs array.");
      }
      loadMutation.mutate(jobs);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : "Invalid JSON.");
    }
  }

  if (!isAdmin) {
    return (
      <p className="text-slate-600">
        Admin role required. Ask an administrator to set app_metadata.role to admin on your user.
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Admin</h1>
      <form onSubmit={handleLoad} className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="font-semibold text-slate-900">Load jobs</h2>
        <p className="text-sm text-slate-600">
          Paste the contents of jobs_seed.json and load it into the catalogue.
        </p>
        <textarea
          value={seedText}
          onChange={(event) => setSeedText(event.target.value)}
          rows={10}
          placeholder='{"jobs": [...]}'
          className="w-full rounded border border-slate-300 px-3 py-2 font-mono text-xs"
        />
        <button
          type="submit"
          disabled={loadMutation.isPending || !seedText.trim()}
          className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700 disabled:opacity-60"
        >
          {loadMutation.isPending ? "Loading..." : "Load jobs"}
        </button>
        {loadMessage ? <p className="text-sm text-green-700">{loadMessage}</p> : null}
        {loadError ? <p className="text-sm text-red-600">{loadError}</p> : null}
      </form>

      <div className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
        <div className="flex items-center justify-between">
          <h2 className="font-semibold text-slate-900">Outbox</h2>
          <button
            onClick={() => void outboxQuery.refetch()}
            className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-50"
          >
            Refresh
          </button>
        </div>
        {outboxQuery.isLoading ? <p className="text-sm text-slate-500">Loading...</p> : null}
        {outboxQuery.error ? (
          <p className="text-sm text-red-600">
            {outboxQuery.error instanceof ApiError
              ? outboxQuery.error.message
              : "Failed to load outbox."}
          </p>
        ) : null}
        {outboxQuery.data?.items.length === 0 ? (
          <p className="text-sm text-slate-500">No emails in the outbox.</p>
        ) : null}
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase text-slate-500">
              <tr>
                <th className="py-2 pr-3">Key</th>
                <th className="py-2 pr-3">Template</th>
                <th className="py-2 pr-3">Status</th>
                <th className="py-2 pr-3">Attempts</th>
                <th className="py-2 pr-3">Error</th>
                <th className="py-2" />
              </tr>
            </thead>
            <tbody>
              {outboxQuery.data?.items.map((item) => (
                <tr key={item.idempotencyKey} className="border-t border-slate-100">
                  <td className="py-2 pr-3 font-mono text-xs">{item.idempotencyKey}</td>
                  <td className="py-2 pr-3">{item.template ?? "-"}</td>
                  <td className="py-2 pr-3">{item.status}</td>
                  <td className="py-2 pr-3">{item.attempts ?? 0}</td>
                  <td className="py-2 pr-3 text-xs text-red-600">{item.lastError ?? ""}</td>
                  <td className="py-2">
                    {item.status === "FAILED" ? (
                      <button
                        onClick={() => retryMutation.mutate(item.idempotencyKey)}
                        disabled={retryMutation.isPending}
                        className="rounded border border-slate-300 px-2 py-1 text-xs text-slate-700 hover:bg-slate-50"
                      >
                        Retry
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <AuthGate>
      <AdminView />
    </AuthGate>
  );
}

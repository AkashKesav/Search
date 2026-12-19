"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

function formatDate(epoch?: number | null): string {
  if (!epoch) return "-";
  return new Date(epoch * 1000).toLocaleDateString();
}

function JobDetail() {
  const params = useSearchParams();
  const jobId = params.get("id") ?? "";
  const { session } = useAuth();
  const queryClient = useQueryClient();

  const jobQuery = useQuery({
    queryKey: ["job", jobId, Boolean(session)],
    queryFn: () => api.job(jobId),
    enabled: Boolean(jobId),
  });

  const saveMutation = useMutation({
    mutationFn: (saved: boolean): Promise<unknown> =>
      saved ? api.unsaveJob(jobId) : api.saveJob(jobId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["job", jobId] });
      void queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  const trackMutation = useMutation({
    mutationFn: () => api.createApplication({ jobId, status: "applied", notes: "" }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["job", jobId] });
    },
  });

  if (!jobId) {
    return <p className="text-slate-500">No job selected.</p>;
  }
  if (jobQuery.isLoading) {
    return <p className="text-slate-500">Loading job...</p>;
  }
  if (jobQuery.error || !jobQuery.data) {
    return (
      <p className="text-red-600">
        {jobQuery.error instanceof ApiError ? jobQuery.error.message : "Job not found."}
      </p>
    );
  }

  const job = jobQuery.data;
  return (
    <div className="space-y-4">
      <Link href="/jobs/" className="text-sm text-slate-600 hover:underline">
        Back to jobs
      </Link>
      <div className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="text-2xl font-semibold text-slate-900">{job.title}</h1>
        <p className="mt-1 text-slate-600">
          {job.company} · {job.location || job.country}
          {job.remote ? " · Remote" : ""}
        </p>
        <div className="mt-3 flex flex-wrap gap-2 text-xs">
          {job.seniority ? (
            <span className="rounded bg-slate-100 px-2 py-1 text-slate-700">{job.seniority}</span>
          ) : null}
          {job.visaSponsorship ? (
            <span className="rounded bg-blue-50 px-2 py-1 text-blue-700">Visa sponsorship</span>
          ) : null}
          {job.tags.map((tag) => (
            <span key={tag} className="rounded bg-slate-100 px-2 py-1 text-slate-600">
              {tag}
            </span>
          ))}
        </div>
        <dl className="mt-4 grid grid-cols-2 gap-2 text-sm">
          <div>
            <dt className="text-slate-500">Posted</dt>
            <dd>{formatDate(job.postedAt)}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Deadline</dt>
            <dd>{job.deadline ? formatDate(job.deadline) : "Not specified"}</dd>
          </div>
          <div>
            <dt className="text-slate-500">Salary</dt>
            <dd>
              {job.salaryMin || job.salaryMax
                ? `$${job.salaryMin ?? 0} - $${job.salaryMax ?? job.salaryMin ?? 0}`
                : "Not listed"}
            </dd>
          </div>
          <div>
            <dt className="text-slate-500">Status</dt>
            <dd>{job.status}</dd>
          </div>
        </dl>
        <div className="mt-4 whitespace-pre-wrap text-sm text-slate-700">
          {job.description || "No description provided."}
        </div>
        {session ? (
          <div className="mt-6 flex flex-wrap gap-3">
            <button
              onClick={() => saveMutation.mutate(Boolean(job.saved))}
              disabled={saveMutation.isPending}
              className="rounded border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              {job.saved ? "Unsave job" : "Save job"}
            </button>
            <button
              onClick={() => trackMutation.mutate()}
              disabled={trackMutation.isPending}
              className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700 disabled:opacity-60"
            >
              Mark as applied
            </button>
            <Link
              href="/applications/"
              className="rounded border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            >
              Open tracker
            </Link>
          </div>
        ) : (
          <p className="mt-6 text-sm text-slate-500">
            <Link href="/profile/" className="underline">
              Sign in
            </Link>{" "}
            to save this job and track your application.
          </p>
        )}
        {saveMutation.error || trackMutation.error ? (
          <p className="mt-3 text-sm text-red-600">
            {(saveMutation.error ?? trackMutation.error) instanceof ApiError
              ? (saveMutation.error ?? trackMutation.error)?.message
              : "Action failed."}
          </p>
        ) : null}
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<p className="text-slate-500">Loading...</p>}>
      <JobDetail />
    </Suspense>
  );
}

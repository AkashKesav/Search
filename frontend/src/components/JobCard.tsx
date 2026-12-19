"use client";

import Link from "next/link";

import type { Job } from "@/lib/types";

function formatDate(epoch?: number | null): string {
  if (!epoch) return "-";
  return new Date(epoch * 1000).toLocaleDateString();
}

function formatSalary(job: Job): string {
  if (!job.salaryMin && !job.salaryMax) return "Salary not listed";
  const fmt = (value: number) => `$${Math.round(value / 1000)}k`;
  if (job.salaryMin && job.salaryMax) return `${fmt(job.salaryMin)} - ${fmt(job.salaryMax)}`;
  return job.salaryMin ? `From ${fmt(job.salaryMin)}` : `Up to ${fmt(job.salaryMax ?? 0)}`;
}

export function JobCard({
  job,
  onToggleSave,
  saving,
}: {
  job: Job;
  onToggleSave?: (job: Job) => void;
  saving?: boolean;
}) {
  return (
    <article className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <Link
            href={`/jobs/detail/?id=${encodeURIComponent(job.jobId)}`}
            className="text-base font-semibold text-slate-900 hover:underline"
          >
            {job.title}
          </Link>
          <p className="text-sm text-slate-600">
            {job.company} · {job.location || job.country}
            {job.remote ? " · Remote" : ""}
          </p>
        </div>
        <div className="text-right text-xs text-slate-500">
          <div>Posted {formatDate(job.postedAt)}</div>
          {job.deadline ? <div>Apply by {formatDate(job.deadline)}</div> : null}
        </div>
      </div>
      <div className="mt-3 flex flex-wrap gap-2 text-xs">
        {job.seniority ? (
          <span className="rounded bg-slate-100 px-2 py-1 text-slate-700">{job.seniority}</span>
        ) : null}
        {job.visaSponsorship ? (
          <span className="rounded bg-blue-50 px-2 py-1 text-blue-700">Visa sponsorship</span>
        ) : null}
        {job.saved ? (
          <span className="rounded bg-green-50 px-2 py-1 text-green-700">Saved</span>
        ) : null}
        {job.tags.map((tag) => (
          <span key={tag} className="rounded bg-slate-100 px-2 py-1 text-slate-600">
            {tag}
          </span>
        ))}
      </div>
      <div className="mt-3 flex items-center justify-between gap-3">
        <span className="text-sm text-slate-600">{formatSalary(job)}</span>
        {onToggleSave ? (
          <button
            onClick={() => onToggleSave(job)}
            disabled={saving}
            className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            {job.saved ? "Unsave" : "Save"}
          </button>
        ) : null}
      </div>
    </article>
  );
}

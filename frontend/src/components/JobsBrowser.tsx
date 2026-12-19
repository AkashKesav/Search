"use client";

import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Job } from "@/lib/types";
import { JobCard } from "./JobCard";

export function JobsBrowser() {
  const { session } = useAuth();
  const queryClient = useQueryClient();
  const [input, setInput] = useState("");
  const [q, setQ] = useState("");
  const [remote, setRemote] = useState(false);
  const [visa, setVisa] = useState(false);
  const [seniority, setSeniority] = useState("");
  const [country, setCountry] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [tags, setTags] = useState("");
  const [recommended, setRecommended] = useState(false);

  const parsedTags = tags
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);

  const filters = {
    q,
    remote: remote ? "true" : undefined,
    visa: visa ? "true" : undefined,
    seniority: seniority || undefined,
    country: country.trim() || undefined,
    minSalary: minSalary ? Number(minSalary) : undefined,
    tags: parsedTags,
  };

  const query = useInfiniteQuery({
    queryKey: ["jobs", recommended, filters, Boolean(session)],
    queryFn: ({ pageParam }) =>
      recommended
        ? api.recommended()
        : api.jobs({ ...filters, nextToken: pageParam ?? undefined }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (lastPage) => lastPage.nextToken ?? undefined,
    enabled: !recommended || Boolean(session),
  });

  const jobs = query.data?.pages.flatMap((page) => page.items) ?? [];

  const toggleSave = useMutation({
    mutationFn: (job: Job): Promise<unknown> =>
      job.saved ? api.unsaveJob(job.jobId) : api.saveJob(job.jobId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  function handleSearch(event: FormEvent) {
    event.preventDefault();
    setQ(input.trim());
  }

  return (
    <div className="space-y-4">
      <form onSubmit={handleSearch} className="rounded-lg border border-slate-200 bg-white p-4">
        <div className="flex flex-wrap gap-3">
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Search by meaning, title, company or skill"
            className="min-w-[240px] flex-1 rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700"
          >
            Search
          </button>
          {session ? (
            <button
              type="button"
              onClick={() => setRecommended((value) => !value)}
              className={`rounded border px-4 py-2 text-sm ${
                recommended
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-300 text-slate-700 hover:bg-slate-50"
              }`}
            >
              Recommended for you
            </button>
          ) : null}
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-slate-700">
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={remote} onChange={(event) => setRemote(event.target.checked)} />
            Remote
          </label>
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={visa} onChange={(event) => setVisa(event.target.checked)} />
            Visa sponsorship
          </label>
          <select
            value={seniority}
            onChange={(event) => setSeniority(event.target.value)}
            className="rounded border border-slate-300 px-2 py-1"
          >
            <option value="">Any seniority</option>
            <option value="intern">Intern</option>
            <option value="junior">Junior</option>
            <option value="mid">Mid</option>
            <option value="senior">Senior</option>
            <option value="lead">Lead</option>
          </select>
          <input
            value={country}
            onChange={(event) => setCountry(event.target.value)}
            placeholder="Country"
            className="w-32 rounded border border-slate-300 px-2 py-1"
          />
          <input
            value={minSalary}
            onChange={(event) => setMinSalary(event.target.value)}
            placeholder="Min salary"
            type="number"
            min={0}
            className="w-32 rounded border border-slate-300 px-2 py-1"
          />
          <input
            value={tags}
            onChange={(event) => setTags(event.target.value)}
            placeholder="Tags (comma separated)"
            className="w-48 rounded border border-slate-300 px-2 py-1"
          />
        </div>
      </form>

      {query.isLoading ? <p className="text-slate-500">Loading jobs...</p> : null}
      {query.error ? (
        <p className="text-red-600">
          {query.error instanceof ApiError ? query.error.message : "Failed to load jobs."}
        </p>
      ) : null}
      {toggleSave.error ? (
        <p className="text-red-600">
          {toggleSave.error instanceof ApiError ? toggleSave.error.message : "Save failed."}
        </p>
      ) : null}
      {!query.isLoading && jobs.length === 0 ? (
        <p className="text-slate-500">No jobs match those filters.</p>
      ) : null}

      <div className="grid gap-4 md:grid-cols-2">
        {jobs.map((job) => (
          <JobCard
            key={job.jobId}
            job={job}
            onToggleSave={session ? (target) => toggleSave.mutate(target) : undefined}
            saving={toggleSave.isPending}
          />
        ))}
      </div>

      {query.hasNextPage ? (
        <div className="flex justify-center">
          <button
            onClick={() => void query.fetchNextPage()}
            disabled={query.isFetchingNextPage}
            className="rounded border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            {query.isFetchingNextPage ? "Loading..." : "Load more"}
          </button>
        </div>
      ) : null}
    </div>
  );
}

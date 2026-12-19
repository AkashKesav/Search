"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { AuthGate } from "@/components/AuthForm";
import { api, ApiError } from "@/lib/api";
import type { SavedSearch } from "@/lib/types";

function formatDate(epoch?: number | null): string {
  if (!epoch) return "-";
  return new Date(epoch * 1000).toLocaleString();
}

function SearchRow({ search }: { search: SavedSearch }) {
  const queryClient = useQueryClient();
  const toggleMutation = useMutation({
    mutationFn: () => api.updateSavedSearch(search.searchId, { enabled: !search.enabled }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["savedSearches"] });
    },
  });
  const deleteMutation = useMutation({
    mutationFn: () => api.deleteSavedSearch(search.searchId),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["savedSearches"] });
    },
  });

  const filters = search.filters ?? {};
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-semibold text-slate-900">{search.name}</h2>
          <p className="text-sm text-slate-600">
            {search.frequency} · {search.enabled ? "enabled" : "paused"} · next run{" "}
            {search.enabled ? formatDate(search.nextRunAt) : "-"}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {[
              filters.q ? `q: ${filters.q}` : "",
              filters.remote ? "remote" : "",
              filters.visa ? "visa sponsorship" : "",
              filters.seniority ? `seniority: ${filters.seniority}` : "",
              filters.country ? `country: ${filters.country}` : "",
              filters.minSalary ? `min salary: ${filters.minSalary}` : "",
            ]
              .filter(Boolean)
              .join(" · ") || "No filters"}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => toggleMutation.mutate()}
            disabled={toggleMutation.isPending}
            className="rounded border border-slate-300 px-3 py-1 text-sm text-slate-700 hover:bg-slate-50"
          >
            {search.enabled ? "Pause" : "Resume"}
          </button>
          <button
            onClick={() => {
              if (window.confirm("Delete this saved search?")) deleteMutation.mutate();
            }}
            disabled={deleteMutation.isPending}
            className="rounded border border-red-300 px-3 py-1 text-sm text-red-600 hover:bg-red-50"
          >
            Delete
          </button>
        </div>
      </div>
    </div>
  );
}

function SearchesView() {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [q, setQ] = useState("");
  const [remote, setRemote] = useState(false);
  const [visa, setVisa] = useState(false);
  const [seniority, setSeniority] = useState("");
  const [country, setCountry] = useState("");
  const [minSalary, setMinSalary] = useState("");
  const [frequency, setFrequency] = useState<"daily" | "weekly">("daily");

  const query = useQuery({
    queryKey: ["savedSearches"],
    queryFn: () => api.savedSearches({ limit: 50 }),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      api.createSavedSearch({
        name,
        frequency,
        enabled: true,
        filters: {
          q: q.trim(),
          remote: remote ? true : undefined,
          visa: visa ? true : undefined,
          seniority: seniority || undefined,
          country: country.trim() || undefined,
          minSalary: minSalary ? Number(minSalary) : undefined,
          tags: [],
        },
      }),
    onSuccess: () => {
      setName("");
      setQ("");
      setRemote(false);
      setVisa(false);
      setSeniority("");
      setCountry("");
      setMinSalary("");
      void queryClient.invalidateQueries({ queryKey: ["savedSearches"] });
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    createMutation.mutate();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Saved searches</h1>
      <form onSubmit={handleSubmit} className="rounded-lg border border-slate-200 bg-white p-4">
        <h2 className="mb-3 font-semibold text-slate-900">Create a saved search</h2>
        <div className="grid gap-3 md:grid-cols-2">
          <input
            required
            value={name}
            onChange={(event) => setName(event.target.value)}
            placeholder="Name"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            value={q}
            onChange={(event) => setQ(event.target.value)}
            placeholder="Search text"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={frequency}
            onChange={(event) => setFrequency(event.target.value as "daily" | "weekly")}
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
          </select>
          <select
            value={seniority}
            onChange={(event) => setSeniority(event.target.value)}
            className="rounded border border-slate-300 px-3 py-2 text-sm"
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
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            value={minSalary}
            onChange={(event) => setMinSalary(event.target.value)}
            type="number"
            min={0}
            placeholder="Minimum salary"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-4 text-sm text-slate-700">
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={remote} onChange={(event) => setRemote(event.target.checked)} />
            Remote
          </label>
          <label className="flex items-center gap-1">
            <input type="checkbox" checked={visa} onChange={(event) => setVisa(event.target.checked)} />
            Visa sponsorship
          </label>
          <button
            type="submit"
            disabled={createMutation.isPending}
            className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700 disabled:opacity-60"
          >
            Create saved search
          </button>
        </div>
        {createMutation.error ? (
          <p className="mt-2 text-sm text-red-600">
            {createMutation.error instanceof ApiError
              ? createMutation.error.message
              : "Failed to create saved search."}
          </p>
        ) : null}
      </form>
      {query.isLoading ? <p className="text-slate-500">Loading...</p> : null}
      {query.error ? (
        <p className="text-red-600">
          {query.error instanceof ApiError ? query.error.message : "Failed to load saved searches."}
        </p>
      ) : null}
      {query.data && query.data.items.length === 0 ? (
        <p className="text-slate-500">No saved searches yet.</p>
      ) : null}
      <div className="space-y-3">
        {query.data?.items.map((search) => (
          <SearchRow key={search.searchId} search={search} />
        ))}
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <AuthGate>
      <SearchesView />
    </AuthGate>
  );
}

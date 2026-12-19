"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";

import { AuthGate } from "@/components/AuthForm";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

function ProfileView() {
  const { session, signOut } = useAuth();
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["me"], queryFn: api.me });

  const [skills, setSkills] = useState("");
  const [targetRoles, setTargetRoles] = useState("");
  const [locations, setLocations] = useState("");
  const [needsVisa, setNeedsVisa] = useState(false);
  const [resumeText, setResumeText] = useState("");
  const [emailOptIn, setEmailOptIn] = useState(true);
  const [savedMessage, setSavedMessage] = useState<string | null>(null);

  useEffect(() => {
    if (!query.data) return;
    setSkills((query.data.skills ?? []).join(", "));
    setTargetRoles((query.data.targetRoles ?? []).join(", "));
    setLocations((query.data.locations ?? []).join(", "));
    setNeedsVisa(Boolean(query.data.needsVisaSponsorship));
    setResumeText(query.data.resumeText ?? "");
    setEmailOptIn(query.data.emailOptIn !== false);
  }, [query.data]);

  const splitList = (value: string) =>
    value
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

  const updateMutation = useMutation({
    mutationFn: () =>
      api.updateMe({
        skills: splitList(skills),
        targetRoles: splitList(targetRoles),
        locations: splitList(locations),
        needsVisaSponsorship: needsVisa,
        resumeText,
        emailOptIn,
      }),
    onSuccess: (profile) => {
      queryClient.setQueryData(["me"], profile);
      setSavedMessage("Profile saved.");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => api.deleteMe(),
    onSuccess: async () => {
      await signOut();
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setSavedMessage(null);
    updateMutation.mutate();
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold text-slate-900">Profile</h1>
      {query.isLoading ? <p className="text-slate-500">Loading...</p> : null}
      {query.error ? (
        <p className="text-red-600">
          {query.error instanceof ApiError ? query.error.message : "Failed to load profile."}
        </p>
      ) : null}
      <form onSubmit={handleSubmit} className="space-y-3 rounded-lg border border-slate-200 bg-white p-4">
        <div className="text-sm text-slate-600">
          Signed in as <span className="font-medium text-slate-900">{session?.user.email}</span>
          {query.data?.role ? ` (${query.data.role})` : ""}
        </div>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">Skills (comma separated)</span>
          <input
            value={skills}
            onChange={(event) => setSkills(event.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">Target roles (comma separated)</span>
          <input
            value={targetRoles}
            onChange={(event) => setTargetRoles(event.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">Locations (comma separated)</span>
          <input
            value={locations}
            onChange={(event) => setLocations(event.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">Resume text</span>
          <textarea
            value={resumeText}
            onChange={(event) => setResumeText(event.target.value)}
            rows={6}
            maxLength={20000}
            className="w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <div className="flex flex-wrap gap-4 text-sm text-slate-700">
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={needsVisa}
              onChange={(event) => setNeedsVisa(event.target.checked)}
            />
            I need visa sponsorship
          </label>
          <label className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={emailOptIn}
              onChange={(event) => setEmailOptIn(event.target.checked)}
            />
            Email me job alerts and reminders
          </label>
        </div>
        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={updateMutation.isPending}
            className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700 disabled:opacity-60"
          >
            Save profile
          </button>
          {savedMessage ? <span className="text-sm text-green-700">{savedMessage}</span> : null}
          {updateMutation.error ? (
            <span className="text-sm text-red-600">
              {updateMutation.error instanceof ApiError
                ? updateMutation.error.message
                : "Failed to save profile."}
            </span>
          ) : null}
        </div>
      </form>
      <div className="rounded-lg border border-red-200 bg-red-50 p-4">
        <h2 className="font-semibold text-red-800">Delete account</h2>
        <p className="mt-1 text-sm text-red-700">
          This removes your profile, applications, saved searches and assistant runs.
        </p>
        <button
          onClick={() => {
            if (window.confirm("Delete your account and all data?")) deleteMutation.mutate();
          }}
          disabled={deleteMutation.isPending}
          className="mt-3 rounded border border-red-400 px-4 py-2 text-sm text-red-700 hover:bg-red-100 disabled:opacity-60"
        >
          {deleteMutation.isPending ? "Deleting..." : "Delete my account"}
        </button>
        {deleteMutation.error ? (
          <p className="mt-2 text-sm text-red-700">
            {deleteMutation.error instanceof ApiError
              ? deleteMutation.error.message
              : "Failed to delete account."}
          </p>
        ) : null}
      </div>
    </div>
  );
}

export default function Page() {
  return (
    <AuthGate>
      <ProfileView />
    </AuthGate>
  );
}

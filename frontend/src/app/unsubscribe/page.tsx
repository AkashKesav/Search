"use client";

import { useMutation } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { api, ApiError } from "@/lib/api";

function UnsubscribeView() {
  const params = useSearchParams();
  const token = params.get("token") ?? "";

  const mutation = useMutation({
    mutationFn: () => api.unsubscribe({ token }),
  });

  if (!token) {
    return <p className="text-slate-500">No unsubscribe token was provided.</p>;
  }

  return (
    <div className="mx-auto max-w-md space-y-4 rounded-lg border border-slate-200 bg-white p-6">
      <h1 className="text-xl font-semibold text-slate-900">Unsubscribe</h1>
      <p className="text-sm text-slate-600">
        Click the button below to stop receiving job alert, digest and reminder emails.
      </p>
      <button
        onClick={() => mutation.mutate()}
        disabled={mutation.isPending || mutation.isSuccess}
        className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700 disabled:opacity-60"
      >
        {mutation.isSuccess ? "Unsubscribed" : mutation.isPending ? "Working..." : "Confirm unsubscribe"}
      </button>
      {mutation.isSuccess ? (
        <p className="text-sm text-green-700">You will no longer receive emails.</p>
      ) : null}
      {mutation.error ? (
        <p className="text-sm text-red-600">
          {mutation.error instanceof ApiError ? mutation.error.message : "Unsubscribe failed."}
        </p>
      ) : null}
    </div>
  );
}

export default function Page() {
  return (
    <Suspense fallback={<p className="text-slate-500">Loading...</p>}>
      <UnsubscribeView />
    </Suspense>
  );
}

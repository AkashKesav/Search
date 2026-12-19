"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { AuthGate } from "@/components/AuthForm";
import { api, ApiError } from "@/lib/api";
import type { AgentRun, ProposedAction } from "@/lib/types";

function newRequestId(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function StepTrace({ steps }: { steps: AgentRun["steps"] }) {
  if (!steps?.length) return null;
  return (
    <div className="mt-3 space-y-2">
      <h3 className="text-sm font-semibold text-slate-700">Step trace</h3>
      {steps.map((step, index) => (
        <div key={index} className="rounded border border-slate-200 bg-slate-50 p-2 text-xs">
          <div className="font-medium text-slate-700">
            {step.type === "tool"
              ? `Tool: ${step.tool ?? "unknown"}`
              : step.type === "confirmed_action"
                ? `Confirmed: ${step.tool ?? "unknown"}`
                : step.type === "text"
                  ? "Assistant text"
                  : (step.type ?? "Step")}
          </div>
          {step.text ? <p className="mt-1 whitespace-pre-wrap text-slate-600">{step.text}</p> : null}
          {step.input ? (
            <pre className="mt-1 overflow-x-auto whitespace-pre-wrap text-slate-600">
              input: {JSON.stringify(step.input)}
            </pre>
          ) : null}
          {step.result !== undefined ? (
            <pre className="mt-1 overflow-x-auto whitespace-pre-wrap text-slate-600">
              result: {JSON.stringify(step.result)}
            </pre>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function ProposedActions({
  run,
  onConfirm,
  confirming,
}: {
  run: AgentRun;
  onConfirm: (action: ProposedAction) => void;
  confirming: boolean;
}) {
  const actions = run.proposedActions ?? [];
  if (actions.length === 0) return null;
  return (
    <div className="mt-4 space-y-2">
      <h3 className="text-sm font-semibold text-slate-700">Proposed actions</h3>
      {actions.map((action) => (
        <div
          key={action.id}
          className="flex flex-wrap items-center justify-between gap-2 rounded border border-amber-200 bg-amber-50 p-3 text-sm"
        >
          <div>
            <div className="font-medium text-slate-900">{action.tool}</div>
            <div className="text-xs text-slate-600">{JSON.stringify(action.input)}</div>
            <div className="text-xs text-slate-500">status: {action.status}</div>
          </div>
          {action.status === "proposed" ? (
            <button
              onClick={() => onConfirm(action)}
              disabled={confirming}
              className="rounded bg-slate-900 px-3 py-1 text-white hover:bg-slate-700 disabled:opacity-60"
            >
              Confirm
            </button>
          ) : null}
        </div>
      ))}
    </div>
  );
}

function AssistantView() {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState("");
  const [activeRunId, setActiveRunId] = useState<string | null>(null);

  const runsQuery = useQuery({
    queryKey: ["agentRuns"],
    queryFn: () => api.agentRuns({ limit: 20 }),
  });

  const runQuery = useQuery({
    queryKey: ["agentRun", activeRunId],
    queryFn: () => api.run(activeRunId as string),
    enabled: Boolean(activeRunId),
    refetchInterval: (query) => {
      const status = query.state.data?.status;
      return status === "PENDING" || status === "RUNNING" ? 1500 : false;
    },
  });

  const startMutation = useMutation({
    mutationFn: (text: string) =>
      api.startRun({ message: text, clientRequestId: newRequestId() }),
    onSuccess: (run) => {
      setActiveRunId(run.runId);
      setMessage("");
      void queryClient.invalidateQueries({ queryKey: ["agentRuns"] });
    },
  });

  const confirmMutation = useMutation({
    mutationFn: ({ runId, actionId }: { runId: string; actionId: string }) =>
      api.confirmRun(runId, [actionId]),
    onSuccess: (updated) => {
      queryClient.setQueryData(["agentRun", updated.runId], updated);
      void queryClient.invalidateQueries({ queryKey: ["agentRuns"] });
      void queryClient.invalidateQueries({ queryKey: ["applications"] });
      void queryClient.invalidateQueries({ queryKey: ["savedSearches"] });
    },
  });

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!message.trim()) return;
    startMutation.mutate(message.trim());
  }

  const activeRun = runQuery.data;
  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold text-slate-900">Assistant</h1>
        <form onSubmit={handleSubmit} className="rounded-lg border border-slate-200 bg-white p-4">
          <textarea
            value={message}
            onChange={(event) => setMessage(event.target.value)}
            rows={3}
            maxLength={4000}
            placeholder="Ask the assistant to find jobs, save one, or update your tracker..."
            className="w-full rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="mt-2 flex items-center justify-between">
            <span className="text-xs text-slate-500">{message.length}/4000</span>
            <button
              type="submit"
              disabled={startMutation.isPending || !message.trim()}
              className="rounded bg-slate-900 px-4 py-2 text-sm text-white hover:bg-slate-700 disabled:opacity-60"
            >
              {startMutation.isPending ? "Starting..." : "Send"}
            </button>
          </div>
          {startMutation.error ? (
            <p className="mt-2 text-sm text-red-600">
              {startMutation.error instanceof ApiError
                ? startMutation.error.message
                : "Failed to start run."}
            </p>
          ) : null}
        </form>

        {activeRun ? (
          <div className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold text-slate-900">Run {activeRun.runId}</h2>
              <span
                className={`rounded px-2 py-1 text-xs font-medium ${
                  activeRun.status === "COMPLETED"
                    ? "bg-green-100 text-green-800"
                    : activeRun.status === "FAILED"
                      ? "bg-red-100 text-red-800"
                      : "bg-blue-100 text-blue-800"
                }`}
              >
                {activeRun.status}
              </span>
            </div>
            <p className="mt-2 text-sm text-slate-600">You asked: {activeRun.message}</p>
            {activeRun.result ? (
              <div className="mt-3 whitespace-pre-wrap rounded bg-slate-50 p-3 text-sm text-slate-800">
                {activeRun.result}
              </div>
            ) : null}
            {activeRun.error ? (
              <p className="mt-2 text-sm text-red-600">Error: {activeRun.error}</p>
            ) : null}
            <StepTrace steps={activeRun.steps} />
            <ProposedActions
              run={activeRun}
              confirming={confirmMutation.isPending}
              onConfirm={(action) =>
                confirmMutation.mutate({ runId: activeRun.runId, actionId: action.id })
              }
            />
            {confirmMutation.error ? (
              <p className="mt-2 text-sm text-red-600">
                {confirmMutation.error instanceof ApiError
                  ? confirmMutation.error.message
                  : "Confirmation failed."}
              </p>
            ) : null}
            <p className="mt-3 text-xs text-slate-500">
              Tokens: {activeRun.usage?.inputTokens ?? 0} in / {activeRun.usage?.outputTokens ?? 0} out
            </p>
          </div>
        ) : null}
      </div>

      <aside className="space-y-2">
        <h2 className="text-sm font-semibold text-slate-700">Recent runs</h2>
        {runsQuery.isLoading ? <p className="text-sm text-slate-500">Loading...</p> : null}
        {runsQuery.data?.items.length === 0 ? (
          <p className="text-sm text-slate-500">No runs yet.</p>
        ) : null}
        <div className="space-y-2">
          {runsQuery.data?.items.map((run) => (
            <button
              key={run.runId}
              onClick={() => setActiveRunId(run.runId)}
              className={`w-full rounded border p-2 text-left text-xs ${
                activeRunId === run.runId
                  ? "border-slate-900 bg-slate-50"
                  : "border-slate-200 bg-white hover:bg-slate-50"
              }`}
            >
              <div className="font-medium text-slate-800">{run.status}</div>
              <div className="line-clamp-2 text-slate-600">{run.message}</div>
            </button>
          ))}
        </div>
        <Link href="/applications/" className="block text-sm text-slate-600 underline">
          Open applications
        </Link>
      </aside>
    </div>
  );
}

export default function Page() {
  return (
    <AuthGate>
      <AssistantView />
    </AuthGate>
  );
}

"use client";

import { useState, type ReactNode } from "react";

import { useAuth } from "@/lib/auth";

export function AuthForm() {
  const { signIn, signUp, signInMagicLink, configured } = useAuth();
  const [mode, setMode] = useState<"signin" | "signup">("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  if (!configured) {
    return (
      <div className="rounded border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
        Supabase is not configured. Set NEXT_PUBLIC_SUPABASE_URL and
        NEXT_PUBLIC_SUPABASE_ANON_KEY before building the site.
      </div>
    );
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    setMessage(null);
    const result = mode === "signin" ? await signIn(email, password) : await signUp(email, password);
    if (result) {
      setError(result);
    } else if (mode === "signup") {
      setMessage("Account created. Check your email if confirmation is enabled, or sign in.");
    }
    setBusy(false);
  }

  async function handleMagicLink() {
    if (!email) {
      setError("Enter your email first.");
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    const result = await signInMagicLink(email);
    if (result) setError(result);
    else setMessage("Magic link sent. Check your inbox.");
    setBusy(false);
  }

  return (
    <div className="mx-auto max-w-md rounded-lg border border-slate-200 bg-white p-6 shadow-sm">
      <div className="mb-4 flex gap-2">
        <button
          type="button"
          onClick={() => setMode("signin")}
          className={`rounded px-3 py-1 text-sm ${mode === "signin" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"}`}
        >
          Sign in
        </button>
        <button
          type="button"
          onClick={() => setMode("signup")}
          className={`rounded px-3 py-1 text-sm ${mode === "signup" ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-700"}`}
        >
          Sign up
        </button>
      </div>
      <form onSubmit={handleSubmit} className="space-y-3">
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">Email</span>
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block text-slate-700">Password</span>
          <input
            type="password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            className="w-full rounded border border-slate-300 px-3 py-2"
          />
        </label>
        {error ? <p className="text-sm text-red-600">{error}</p> : null}
        {message ? <p className="text-sm text-green-700">{message}</p> : null}
        <button
          type="submit"
          disabled={busy}
          className="w-full rounded bg-slate-900 px-3 py-2 text-white hover:bg-slate-700 disabled:opacity-60"
        >
          {busy ? "Working..." : mode === "signin" ? "Sign in" : "Create account"}
        </button>
        <button
          type="button"
          onClick={handleMagicLink}
          disabled={busy}
          className="w-full rounded border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
        >
          Email me a magic link
        </button>
      </form>
    </div>
  );
}

export function AuthGate({ children }: { children: ReactNode }) {
  const { session, loading } = useAuth();
  if (loading) {
    return <p className="py-10 text-center text-slate-500">Loading...</p>;
  }
  if (!session) {
    return (
      <div className="py-6">
        <h1 className="mb-4 text-center text-xl font-semibold text-slate-900">
          Sign in to continue
        </h1>
        <AuthForm />
      </div>
    );
  }
  return <>{children}</>;
}

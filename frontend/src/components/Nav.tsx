"use client";

import Link from "next/link";
import { useAuth } from "@/lib/auth";

const links = [
  { href: "/jobs/", label: "Jobs" },
  { href: "/applications/", label: "Applications" },
  { href: "/searches/", label: "Saved searches" },
  { href: "/assistant/", label: "Assistant" },
  { href: "/profile/", label: "Profile" },
];

export function Nav() {
  const { session, isAdmin, signOut } = useAuth();
  return (
    <header className="border-b border-slate-200 bg-white">
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-3">
        <Link href="/" className="text-lg font-semibold text-slate-900">
          Job Search
        </Link>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          {links.map((link) => (
            <Link key={link.href} href={link.href} className="text-slate-600 hover:text-slate-900">
              {link.label}
            </Link>
          ))}
          {isAdmin ? (
            <Link href="/admin/" className="text-slate-600 hover:text-slate-900">
              Admin
            </Link>
          ) : null}
        </div>
        <div className="ml-auto flex items-center gap-3 text-sm">
          {session ? (
            <>
              <span className="text-slate-500">{session.user.email}</span>
              <button
                onClick={() => void signOut()}
                className="rounded border border-slate-300 px-3 py-1 text-slate-700 hover:bg-slate-50"
              >
                Sign out
              </button>
            </>
          ) : (
            <Link
              href="/profile/"
              className="rounded bg-slate-900 px-3 py-1 text-white hover:bg-slate-700"
            >
              Sign in
            </Link>
          )}
        </div>
      </nav>
    </header>
  );
}

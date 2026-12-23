"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { ApiClientError, apiFetch } from "@/lib/api";

function ConfirmCollegeEmailInner() {
  const params = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setDone(false);
    setSubmitting(true);
    try {
      await apiFetch("/identity/college-email/confirm", {
        method: "POST",
        body: JSON.stringify({ token: token.trim() }),
      });
      setDone(true);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Could not confirm this college email token."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-md px-4 py-14">
      <div className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
        <h1 className="text-xl font-semibold text-obsidian">Confirm college email</h1>
        <p className="mt-1 text-sm text-slate-600">
          Confirming proves ownership of your institutional email. Your identity review remains{" "}
          <strong>pending</strong> until an administrator approves it manually.
        </p>

        {done ? (
          <div
            className="mt-4 flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3.5 text-sm text-emerald-900"
            role="status"
          >
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>College email confirmed and queued for manual administrator review.</span>
          </div>
        ) : null}

        {error ? (
          <div
            className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3.5 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : null}

        {!done ? (
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div>
              <label htmlFor="college-token" className="block text-sm font-medium text-slate-700">
                Confirmation token
              </label>
              <input
                id="college-token"
                type="text"
                required
                value={token}
                onChange={(e) => setToken(e.target.value)}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs"
              />
            </div>
            <button
              type="submit"
              disabled={submitting}
              className="flex w-full items-center justify-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
              <span>Confirm college email</span>
            </button>
          </form>
        ) : null}

        <p className="mt-5 text-center text-sm">
          <Link href="/profile#identity" className="font-medium text-skybrand-deep hover:underline">
            Return to Identity &amp; Profile
          </Link>
        </p>
      </div>
    </div>
  );
}

export default function ConfirmCollegeEmailPage() {
  return (
    <main id="main-content" className="min-h-screen bg-canvas">
      <Suspense fallback={<p className="p-8 text-center text-sm text-slate-600">Loading...</p>}>
        <ConfirmCollegeEmailInner />
      </Suspense>
    </main>
  );
}

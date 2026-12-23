"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { ApiClientError, apiFetch } from "@/lib/api";

function VerifyEmailInner() {
  const params = useSearchParams();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [resendEmail, setResendEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [resending, setResending] = useState(false);
  const [status, setStatus] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleVerify = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setStatus(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{ message: string }>("/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ token: token.trim() }),
      });
      setStatus(res.message);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Verification failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setStatus(null);
    setResending(true);
    try {
      const res = await apiFetch<{ message: string }>("/auth/resend-verification", {
        method: "POST",
        body: JSON.stringify({ email: resendEmail }),
      });
      setStatus(res.message);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not resend link.");
    } finally {
      setResending(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-obsidian">Verify email ownership</h1>
        <p className="mt-1 text-sm text-slate-600">
          Paste the token from the backend dev console link. Identity review and skill verification
          remain separate statuses.
        </p>
      </div>

      {status ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-sm text-emerald-900"
          role="status"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{status}</span>
        </div>
      ) : null}

      {error ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-900"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : null}

      <form onSubmit={handleVerify} className="space-y-3">
        <div>
          <label htmlFor="verify-token" className="block text-sm font-medium text-slate-700">
            Verification token
          </label>
          <input
            id="verify-token"
            type="text"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 font-mono text-xs text-obsidian"
          />
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="flex w-full items-center justify-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          <span>Verify email</span>
        </button>
      </form>

      <div className="border-t border-slate-200 pt-5">
        <h2 className="text-sm font-semibold text-obsidian">Need a new link?</h2>
        <form onSubmit={handleResend} className="mt-2 flex gap-2">
          <input
            type="email"
            required
            aria-label="Email for verification resend"
            placeholder="you@example.com"
            value={resendEmail}
            onChange={(e) => setResendEmail(e.target.value)}
            className="min-w-0 flex-1 rounded-xl border border-slate-300 px-3 py-2 text-sm text-obsidian"
          />
          <button
            type="submit"
            disabled={resending}
            className="rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm font-medium text-slate-700 hover:bg-subtle disabled:opacity-60"
          >
            Resend
          </button>
        </form>
      </div>

      <p className="text-center text-sm text-slate-600">
        <Link href="/auth/login" className="font-medium text-skybrand-deep hover:underline">
          Back to sign in
        </Link>
      </p>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<p className="text-sm text-slate-600">Loading verification form...</p>}>
      <VerifyEmailInner />
    </Suspense>
  );
}

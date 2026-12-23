"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AlertCircle, Loader2 } from "lucide-react";

import { useAuth, type AuthUser } from "@/components/AuthProvider";
import { ApiClientError, apiFetch } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const { setAuthenticatedUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const user = await apiFetch<AuthUser>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setAuthenticatedUser(user);
      router.push("/dashboard");
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.status === 429 && typeof err.details?.retry_after_seconds === "number") {
          setError(`${err.message} Retry in ~${err.details.retry_after_seconds}s.`);
        } else {
          setError(err.message);
        }
      } else {
        setError("Unable to sign in right now. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <h1 className="text-xl font-semibold text-obsidian">Sign in to SkillProof</h1>
      <p className="mt-1 text-sm text-slate-600">
        Access your Digital Skill Passport, projects, or role workspace.
      </p>

      {error ? (
        <div
          className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-sm text-red-900"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : null}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div>
          <label htmlFor="email" className="block text-sm font-medium text-slate-700">
            Email address
          </label>
          <input
            id="email"
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-obsidian"
          />
        </div>

        <div>
          <div className="flex items-center justify-between">
            <label htmlFor="password" className="block text-sm font-medium text-slate-700">
              Password
            </label>
            <Link
              href="/auth/forgot-password"
              className="text-xs font-medium text-skybrand-deep hover:underline"
            >
              Forgot password?
            </Link>
          </div>
          <input
            id="password"
            type="password"
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-obsidian"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="sp-btn-lime flex w-full py-2.5 text-sm font-bold uppercase tracking-wider"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          <span>{submitting ? "Signing in..." : "Sign in"}</span>
        </button>
      </form>

      <p className="mt-5 text-center text-sm text-slate-600">
        New to SkillProof?{" "}
        <Link href="/auth/register" className="font-medium text-skybrand-deep hover:underline">
          Create an account
        </Link>
      </p>
    </div>
  );
}

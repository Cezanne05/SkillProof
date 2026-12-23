"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { ApiClientError, apiFetch } from "@/lib/api";

interface RegisterResponse {
  message: string;
}

export default function RegisterPage() {
  const [fullName, setFullName] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"candidate" | "recruiter">("candidate");
  const [ageConfirmed, setAgeConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    if (!ageConfirmed) {
      setError("You must confirm that you are 18 years or older to create an account.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await apiFetch<RegisterResponse>("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          email,
          password,
          full_name: fullName,
          display_name: displayName,
          role,
          age_confirmed_18_plus: ageConfirmed,
        }),
      });
      setSuccess(res.message);
    } catch (err) {
      if (err instanceof ApiClientError) {
        setError(err.message);
      } else {
        setError("Could not create account. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  if (success) {
    return (
      <div className="space-y-4">
        <div
          className="flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-900"
          role="status"
        >
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
          <div>
            <h1 className="font-semibold">Account created</h1>
            <p className="mt-1">{success}</p>
            <p className="mt-2 text-xs text-emerald-800">
              In development, copy the verification link printed in the backend container logs.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-3 pt-2">
          <Link
            href="/auth/verify-email"
            className="rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
          >
            Verify email token
          </Link>
          <Link
            href="/auth/login"
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-subtle"
          >
            Go to sign in
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-xl font-semibold text-obsidian">Create your account</h1>
      <p className="mt-1 text-sm text-slate-600">
        Pilot accounts are for users aged 18 or older. Verification emails print to the dev console.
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
        <fieldset>
          <legend className="text-xs font-medium text-slate-700">Account type</legend>
          <div className="mt-1.5 grid grid-cols-2 gap-2">
            {(["candidate", "recruiter"] as const).map((option) => (
              <label
                key={option}
                className={`flex cursor-pointer items-center justify-center rounded-lg border px-3 py-2 text-sm font-medium ${
                  role === option
                    ? "border-obsidian bg-obsidian text-white"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-subtle"
                }`}
              >
                <input
                  type="radio"
                  name="role"
                  value={option}
                  checked={role === option}
                  onChange={() => setRole(option)}
                  className="sr-only"
                />
                {option === "candidate" ? "Candidate" : "Recruiter"}
              </label>
            ))}
          </div>
          {role === "recruiter" ? (
            <p className="mt-1.5 text-xs text-amber-800">
              Recruiter accounts require administrator approval before publishing jobs or reviewing applicants.
            </p>
          ) : (
            <p className="mt-1.5 text-xs text-slate-600">
              New candidates receive 120 SkillBarter minutes (2 credits) via an append-only ledger entry.
            </p>
          )}
        </fieldset>

        <div>
          <label htmlFor="full-name" className="block text-sm font-medium text-slate-700">
            Full name (private)
          </label>
          <input
            id="full-name"
            type="text"
            required
            minLength={2}
            maxLength={120}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-obsidian"
          />
        </div>

        <div>
          <label htmlFor="display-name" className="block text-sm font-medium text-slate-700">
            Public display alias
          </label>
          <input
            id="display-name"
            type="text"
            required
            minLength={2}
            maxLength={80}
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="e.g. Maya P."
            className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-obsidian"
          />
          <p className="mt-1 text-xs text-slate-600">
            Shown on public credentials instead of your email or private documents.
          </p>
        </div>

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
          <label htmlFor="password" className="block text-sm font-medium text-slate-700">
            Password
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={10}
            maxLength={128}
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm text-obsidian"
          />
          <p className="mt-1 text-xs text-slate-600">At least 10 characters.</p>
        </div>

        <label className="flex items-start gap-2.5 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={ageConfirmed}
            onChange={(e) => setAgeConfirmed(e.target.checked)}
            required
            className="mt-1 h-4 w-4 rounded border-slate-300 text-skybrand-mid"
          />
          <span>I confirm that I am 18 years of age or older.</span>
        </label>

        <button
          type="submit"
          disabled={submitting}
          className="sp-btn-lime flex w-full py-2.5 text-sm font-bold uppercase tracking-wider"
        >
          {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
          <span>{submitting ? "Creating account..." : "Create account"}</span>
        </button>
      </form>

      <p className="mt-5 text-center text-sm text-slate-600">
        Already have an account?{" "}
        <Link href="/auth/login" className="font-medium text-skybrand-deep hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}

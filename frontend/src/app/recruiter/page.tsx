"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Plus, ShieldAlert, Users } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface RecruiterJob {
  id: string;
  title: string;
  company_name: string;
  location: string;
  status: "draft" | "published" | "closed";
  requirements: { skill_name: string; required_score: number; importance_weight: number }[];
}

export default function RecruiterDashboardPage() {
  const { user } = useAuth();
  const isRecruiter = Boolean(user?.roles.includes("recruiter"));
  const approved = user?.recruiter_approval_status === "approved";

  const [jobs, setJobs] = useState<RecruiterJob[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!isRecruiter || !approved) {
      setLoading(false);
      return;
    }
    try {
      setJobs(await apiFetch<RecruiterJob[]>("/recruiter/jobs"));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load your jobs.");
    } finally {
      setLoading(false);
    }
  }, [isRecruiter, approved]);

  useEffect(() => {
    void load();
  }, [load]);

  const publishJob = async (id: string) => {
    try {
      await apiFetch(`/recruiter/jobs/${id}/publish`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not publish job.");
    }
  };

  return (
    <AppShell title="Recruiter Dashboard">
      {!isRecruiter ? (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
          <ShieldAlert className="h-5 w-5 shrink-0" aria-hidden="true" />
          <span>Recruiter role required.</span>
        </div>
      ) : !approved ? (
        <div className="flex items-start gap-3 rounded-lg border border-amber-200 bg-amber-50 p-5 text-sm text-amber-950" role="status">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden="true" />
          <div>
            <h2 className="font-semibold">Administrator approval required</h2>
            <p className="mt-1">
              Your recruiter account status is{" "}
              <span className="font-mono font-semibold">{user?.recruiter_approval_status}</span>.
              Once an administrator approves your account, you can publish jobs and view applicants
              who apply to them.
            </p>
          </div>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-600">
              You only see applicants to your own jobs and only the evidence each candidate chose
              to share. Matching is advisory — never auto-reject.
            </p>
            <Link
              href="/recruiter/jobs/new"
              className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Create job</span>
            </Link>
          </div>

          {error ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : loading ? (
            <p className="text-sm text-slate-600" aria-busy="true">
              Loading your jobs...
            </p>
          ) : jobs.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
              No jobs created yet.
            </div>
          ) : (
            <div className="space-y-3">
              {jobs.map((job) => (
                <article
                  key={job.id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-base font-semibold text-obsidian">{job.title}</h2>
                      <StatusPill
                        status={job.status === "published" ? "verified" : "pending"}
                        label={job.status}
                      />
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      {job.company_name} · {job.location} ·{" "}
                      {job.requirements.map((r) => `${r.skill_name} ${Math.round(r.required_score)}+`).join(", ")}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {job.status === "draft" ? (
                      <button
                        type="button"
                        onClick={() => void publishJob(job.id)}
                        className="rounded-full bg-obsidian px-3.5 py-1.5 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                      >
                        Publish
                      </button>
                    ) : null}
                    <Link
                      href={`/recruiter/jobs/${job.id}/applicants`}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-subtle"
                    >
                      <Users className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Applicants</span>
                    </Link>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}

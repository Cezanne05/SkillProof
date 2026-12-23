"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowRight, Briefcase } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { ApiClientError, apiFetch } from "@/lib/api";

interface JobItem {
  id: string;
  title: string;
  company_name: string;
  location: string;
  employment_type: string;
  description: string;
  advisory_match_pct?: number;
  verified_count?: number;
  unverified_count?: number;
  requirements: {
    skill_name: string;
    required_score: number;
    importance_weight: number;
  }[];
}

export default function JobsPage() {
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<JobItem[]>("/jobs")
      .then((res) => setJobs(res))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load jobs.")
      )
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell title="Jobs & Gap Reports">
      <div className="space-y-5">
        <div className="rounded-lg border border-skybrand-bright/30 bg-skybrand-soft px-4 py-3 text-xs text-obsidian">
          Job matching is strictly <strong>advisory</strong> and never auto-rejects candidates. You
          may apply even with unmet or unverified skills.
        </div>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading published jobs...
          </p>
        ) : error ? (
          <div
            className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
            <Briefcase className="mx-auto h-8 w-8 text-slate-400" aria-hidden="true" />
            <p className="mt-2 text-sm text-slate-600">No published jobs yet.</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {jobs.map((job) => (
              <article
                key={job.id}
                className="flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <h2 className="text-base font-semibold text-obsidian">{job.title}</h2>
                      <p className="text-xs text-slate-600">
                        {job.company_name} · {job.location} · {job.employment_type}
                      </p>
                    </div>
                    {typeof job.advisory_match_pct === "number" ? (
                      <div className="rounded-2xl bg-obsidian px-3 py-2 text-right text-white">
                        <span className="block text-[10px] font-semibold uppercase tracking-wide text-limeaccent">
                          Advisory match
                        </span>
                        <span className="font-mono text-sm font-semibold tabular-nums text-white">
                          {job.advisory_match_pct.toFixed(1)}%
                        </span>
                      </div>
                    ) : null}
                  </div>

                  <p className="mt-3 line-clamp-2 text-sm text-slate-600">{job.description}</p>

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {job.requirements.map((r) => (
                      <span
                        key={r.skill_name}
                        className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs text-slate-700"
                      >
                        {r.skill_name}: {Math.round(r.required_score)}+ (w{r.importance_weight})
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                  <Link
                    href={`/jobs/${job.id}/gap-report`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-skybrand-deep hover:underline"
                  >
                    <span>View gap report</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                  <Link
                    href={`/jobs/${job.id}`}
                    className="rounded-full bg-obsidian px-3.5 py-1.5 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                  >
                    Details &amp; Apply
                  </Link>
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface GapRow {
  skill_slug: string;
  skill_name: string;
  candidate_score: number | null;
  coverage_pct: number;
  verification_status: "verified" | "unverified";
  required_score: number;
  importance_weight: number;
  ratio: number;
  weighted_contribution: number;
  match_label: string;
  action: "meets" | "find_educator" | "complete_assessment" | "submit_project_evidence";
}

interface GapReport {
  job_id: string;
  job_title: string;
  company_name: string;
  advisory_only: boolean;
  auto_reject: boolean;
  formula: string;
  match_pct: number;
  total_weight: number;
  rows: GapRow[];
}

export default function GapReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<GapReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<GapReport>(`/jobs/${id}/gap-report`)
      .then((res) => setReport(res))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load gap report.")
      )
      .finally(() => setLoading(false));
  }, [id]);

  return (
    <AppShell title="Skill Gap Report">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link
            href="/jobs"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to jobs</span>
          </Link>
          <Link
            href={`/jobs/${id}`}
            className="rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
          >
            Apply to this job (even with gaps)
          </Link>
        </div>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Calculating skill gap report...
          </p>
        ) : error || !report ? (
          <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error || "Gap report unavailable."}</span>
          </div>
        ) : (
          <>
            <div className="rounded-lg border border-skybrand-bright/30 bg-skybrand-soft p-4 text-sm text-obsidian">
              <p className="font-semibold">
                {report.job_title} — {report.company_name}
              </p>
              <p className="mt-1 text-xs">
                Advisory matching only — never auto-rejects. Unverified skills add 0 to the match
                and are labelled <strong>Unverified</strong>, never Failed.
              </p>
              <div className="mt-3 flex flex-wrap items-baseline gap-4">
                <span className="text-2xl font-semibold tabular-nums text-obsidian">
                  {report.match_pct.toFixed(2)}% match
                </span>
                <span className="font-mono text-xs text-skybrand-deep">{report.formula}</span>
              </div>
            </div>

            <div
              className="overflow-x-auto rounded-2xl border border-slate-200/90 bg-white transition-all duration-200"
              tabIndex={0}
              role="region"
              aria-label="Skill gap report"
            >
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <caption className="sr-only">Skill gap report breakdown</caption>
                <thead className="bg-subtle text-left text-xs font-medium text-slate-600">
                  <tr>
                    <th scope="col" className="px-4 py-3">Skill</th>
                    <th scope="col" className="px-4 py-3">Candidate Score</th>
                    <th scope="col" className="px-4 py-3 text-right">Coverage</th>
                    <th scope="col" className="px-4 py-3">Verification</th>
                    <th scope="col" className="px-4 py-3 text-right">Job Req.</th>
                    <th scope="col" className="px-4 py-3 text-right">Weight</th>
                    <th scope="col" className="px-4 py-3 text-right">Contribution</th>
                    <th scope="col" className="px-4 py-3">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {report.rows.map((r) => (
                    <tr key={r.skill_slug}>
                      <td className="px-4 py-3 font-medium text-obsidian">{r.skill_name}</td>
                      <td className="px-4 py-3 tabular-nums text-slate-800">
                        {r.verification_status === "verified" && r.candidate_score !== null
                          ? Math.round(r.candidate_score)
                          : "Unverified"}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums text-slate-700">
                        {Math.round(r.coverage_pct)}%
                      </td>
                      <td className="px-4 py-3">
                        <StatusPill
                          status={r.verification_status}
                          label={r.match_label}
                        />
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums text-slate-800">
                        {Math.round(r.required_score)}
                      </td>
                      <td className="px-4 py-3 text-right tabular-nums text-slate-600">
                        {r.importance_weight}
                      </td>
                      <td className="px-4 py-3 text-right font-mono text-xs tabular-nums text-slate-700">
                        {r.weighted_contribution.toFixed(2)} / {r.importance_weight}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">
                        {r.action === "meets" ? (
                          <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Meets
                          </span>
                        ) : r.action === "find_educator" ? (
                          <Link
                            href={`/educators?skill=${r.skill_slug}`}
                            className="font-semibold text-skybrand-deep hover:underline"
                          >
                            Find educator
                          </Link>
                        ) : r.action === "submit_project_evidence" ? (
                          <Link
                            href="/projects/new"
                            className="font-semibold text-skybrand-deep hover:underline"
                          >
                            Submit project evidence
                          </Link>
                        ) : (
                          <Link
                            href={`/assessments/${r.skill_slug}`}
                            className="font-semibold text-skybrand-deep hover:underline"
                          >
                            Complete assessment
                          </Link>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}

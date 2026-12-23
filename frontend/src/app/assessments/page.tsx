"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowRight, ClipboardList } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { CompetencyReadout } from "@/components/CompetencyReadout";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface AssessmentSummary {
  id: string;
  skill_slug: string;
  skill_name: string;
  skill_category: string;
  title: string;
  question_count: number;
  current_score: number | null;
  current_coverage_pct: number;
  current_verification_status: "verified" | "unverified";
}

interface AttemptItem {
  id: string;
  skill_slug: string;
  skill_name: string;
  status: "submitted" | "under_review" | "graded";
  mcq_score: number | null;
  mentor_task_score: number | null;
  submitted_at: string;
}

export default function AssessmentsPage() {
  const [items, setItems] = useState<AssessmentSummary[]>([]);
  const [attempts, setAttempts] = useState<AttemptItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<AssessmentSummary[]>("/assessments"),
      apiFetch<AttemptItem[]>("/assessments/attempts/me"),
    ])
      .then(([a, att]) => {
        if (!active) return;
        setItems(a);
        setAttempts(att);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiClientError ? err.message : "Could not load assessments.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell title="Practical Assessments">
      <div className="space-y-6">
        <div className="rounded-lg border border-slate-200 bg-subtle px-4 py-3 text-xs text-slate-700">
          Practical assessments combine conceptual questions with a written task submission graded
          by a human mentor (suggested default blend: 40% MCQ / 60% task).{" "}
          <strong className="font-semibold text-obsidian">
            No untrusted candidate code is executed on the server.
          </strong>
        </div>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading assessments...
          </p>
        ) : error ? (
          <div
            className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {items.map((item) => (
                <div key={item.id} className="flex flex-col gap-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4">
                  <CompetencyReadout
                    skillName={item.skill_name}
                    score={item.current_score}
                    coveragePct={item.current_coverage_pct}
                    verificationStatus={item.current_verification_status}
                    requirementNote={`${item.title} · ${item.question_count} questions + mentor task`}
                  />
                  <div className="flex items-center justify-between px-1">
                    <span className="text-xs text-slate-500">{item.skill_category}</span>
                    <Link
                      href={`/assessments/${item.skill_slug}`}
                      className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-3.5 py-1.5 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                    >
                      <ClipboardList className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>
                        {item.current_verification_status === "verified"
                          ? "Reassess skill"
                          : "Take assessment"}
                      </span>
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </div>
                </div>
              ))}
            </div>

            <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200">
              <div className="border-b border-slate-200 px-5 py-3.5">
                <h2 className="text-sm font-semibold text-obsidian">Your Assessment Attempts</h2>
              </div>
              {attempts.length === 0 ? (
                <p className="p-5 text-sm text-slate-600">
                  No attempts submitted yet. Choose any skill above to begin.
                </p>
              ) : (
                <div
                  className="overflow-x-auto"
                  tabIndex={0}
                  role="region"
                  aria-label="Assessment attempts"
                >
                  <table className="min-w-full divide-y divide-slate-200 text-sm">
                    <caption className="sr-only">Assessment attempt history</caption>
                    <thead className="bg-subtle text-left text-xs font-medium text-slate-600">
                      <tr>
                        <th scope="col" className="px-4 py-2.5">Skill</th>
                        <th scope="col" className="px-4 py-2.5">Status</th>
                        <th scope="col" className="px-4 py-2.5 text-right">MCQ</th>
                        <th scope="col" className="px-4 py-2.5 text-right">Mentor Task</th>
                        <th scope="col" className="px-4 py-2.5">Submitted</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {attempts.map((a) => (
                        <tr key={a.id}>
                          <td className="px-4 py-2.5 font-medium text-obsidian">{a.skill_name}</td>
                          <td className="px-4 py-2.5">
                            <StatusPill
                              status={a.status === "graded" ? "verified" : "pending"}
                              label={a.status.replace("_", " ")}
                            />
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                            {a.mcq_score !== null ? `${Math.round(a.mcq_score)}%` : "—"}
                          </td>
                          <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                            {a.mentor_task_score !== null
                              ? `${Math.round(a.mentor_task_score)} / 100`
                              : "Pending"}
                          </td>
                          <td className="px-4 py-2.5 font-mono text-xs text-slate-500">
                            {a.submitted_at.replace("T", " ").slice(0, 16)} UTC
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}

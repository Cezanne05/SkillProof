"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, Copy, ExternalLink, GraduationCap } from "lucide-react";

import { AccountStatusStrip } from "@/components/AccountStatusStrip";
import { AppShell } from "@/components/AppShell";
import { type VerificationStatuses } from "@/components/AuthProvider";
import { CompetencyReadout } from "@/components/CompetencyReadout";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface PassportData {
  display_name: string;
  statuses: VerificationStatuses;
  skills: {
    skill_id: string;
    skill_slug: string;
    skill_name: string;
    category: string;
    score: number | null;
    coverage_pct: number;
    verification_status: "verified" | "unverified";
    teaching_eligible: boolean;
    scoring_config_version: number | null;
    components: {
      component_key: string;
      weight_pct: number;
      score: number | null;
      component_status: "scored" | "unverified";
      carried_forward: boolean;
    }[];
  }[];
  evaluation_history: {
    id: string;
    skill_name: string;
    revision_number: number;
    status: string;
    computed_score: number | null;
    coverage_pct: number;
    verification_status: "verified" | "unverified";
    mentor_feedback: string | null;
    scoring_config_version: number | null;
    finalized_at: string | null;
  }[];
  credentials: {
    id: string;
    public_token: string;
    skill_name: string;
    status: "active" | "revoked";
    score: number | null;
    coverage_pct: number | null;
    issued_at: string;
    revocation_reason_code: string | null;
  }[];
  learning_activity: {
    session_id: string;
    role: string;
    skill_name: string;
    mode: string;
    duration_minutes: number;
    status: string;
    affects_score: boolean;
    created_at: string;
  }[];
}

export default function PassportPage() {
  const [data, setData] = useState<PassportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copiedToken, setCopiedToken] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<PassportData>("/passport")
      .then((res) => setData(res))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load Skill Passport.")
      )
      .finally(() => setLoading(false));
  }, []);

  const copyShareUrl = async (token: string) => {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/credentials/${token}`);
      setCopiedToken(token);
      setTimeout(() => setCopiedToken(null), 1500);
    } catch {
      // ignore clipboard restriction
    }
  };

  return (
    <AppShell title="Digital Skill Passport">
      {loading ? (
        <p className="text-sm text-slate-600" aria-busy="true">
          Loading passport...
        </p>
      ) : error ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : data ? (
        <div className="space-y-6">
          <div className="flex flex-wrap items-end justify-between gap-2">
            <div>
              <h2 className="text-xl font-semibold text-obsidian">{data.display_name}</h2>
              <p className="text-xs text-slate-600">
                Public alias only — email, real identity documents, and raw uploads stay private.
              </p>
            </div>
            <Link
              href="/assessments"
              className="rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
            >
              Take / Reassess Skill
            </Link>
          </div>

          <AccountStatusStrip statuses={data.statuses} />

          <section className="space-y-3">
            <h3 className="text-sm font-semibold text-obsidian">
              Competency Snapshot (Score, Coverage &amp; Verification Status)
            </h3>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {data.skills.map((s) => (
                <div key={s.skill_id} className="space-y-2 rounded-lg border border-slate-200 bg-subtle p-3">
                  <CompetencyReadout
                    skillName={s.skill_name}
                    score={s.score}
                    coveragePct={s.coverage_pct}
                    verificationStatus={s.verification_status}
                    requirementNote={
                      s.scoring_config_version
                        ? `Scoring config v${s.scoring_config_version}`
                        : "No finalized evaluation yet"
                    }
                  />
                  {s.teaching_eligible ? (
                    <div className="flex items-center gap-1.5 px-1 text-xs font-medium text-emerald-800">
                      <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Eligible Peer Educator (verified score 70+)</span>
                    </div>
                  ) : null}
                  {s.components.length > 0 ? (
                    <details className="px-1 text-xs text-slate-600">
                      <summary className="cursor-pointer font-medium text-skybrand-deep">
                        View component breakdown
                      </summary>
                      <ul className="mt-2 space-y-1 border-t border-slate-200 pt-2">
                        {s.components.map((c) => (
                          <li key={c.component_key} className="flex items-center justify-between gap-2">
                            <span>
                              {c.component_key.replace(/_/g, " ")} ({c.weight_pct}%)
                              {c.carried_forward ? " · carried forward" : ""}
                            </span>
                            <span className="font-mono tabular-nums text-obsidian">
                              {c.score !== null ? `${Math.round(c.score)}` : "Unverified"}
                            </span>
                          </li>
                        ))}
                      </ul>
                    </details>
                  ) : null}
                </div>
              ))}
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200">
            <div className="border-b border-slate-200 px-5 py-3.5">
              <h3 className="text-sm font-semibold text-obsidian">Issued Credentials (Ed25519 Signed)</h3>
            </div>
            {data.credentials.length === 0 ? (
              <p className="p-5 text-sm text-slate-600">
                No signed credentials issued yet. Credentials issue automatically when a skill is
                verified (practical + 1 component + 55% coverage) and identity review is approved.
              </p>
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.credentials.map((cred) => (
                  <li key={cred.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-sm font-semibold text-obsidian">{cred.skill_name}</span>
                        <StatusPill
                          status={cred.status === "active" ? "verified" : "revoked"}
                          label={cred.status === "active" ? "Active" : "Revoked"}
                        />
                      </div>
                      <p className="mt-0.5 font-mono text-xs text-slate-500">
                        {cred.public_token} · Issued {cred.issued_at.slice(0, 10)}
                        {cred.revocation_reason_code ? ` · ${cred.revocation_reason_code}` : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => void copyShareUrl(cred.public_token)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-subtle"
                      >
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>{copiedToken === cred.public_token ? "Copied link" : "Copy link"}</span>
                      </button>
                      <Link
                        href={`/credentials/${cred.public_token}`}
                        className="inline-flex items-center gap-1 rounded-full bg-skybrand-soft px-3 py-1.5 text-xs font-semibold text-skybrand-deep transition-colors hover:bg-skybrand-light/40"
                      >
                        <span>Public check</span>
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200">
            <div className="border-b border-slate-200 px-5 py-3.5">
              <h3 className="text-sm font-semibold text-obsidian">Evaluation History</h3>
            </div>
            {data.evaluation_history.length === 0 ? (
              <p className="p-5 text-sm text-slate-600">No finalized evaluations recorded yet.</p>
            ) : (
              <div
                className="overflow-x-auto"
                tabIndex={0}
                role="region"
                aria-label="Evaluation history"
              >
                <table className="min-w-full divide-y divide-slate-200 text-sm">
                  <caption className="sr-only">Historical evaluations</caption>
                  <thead className="bg-subtle text-left text-xs font-medium text-slate-600">
                    <tr>
                      <th scope="col" className="px-4 py-2.5">Skill</th>
                      <th scope="col" className="px-4 py-2.5">Rev</th>
                      <th scope="col" className="px-4 py-2.5 text-right">Score</th>
                      <th scope="col" className="px-4 py-2.5 text-right">Coverage</th>
                      <th scope="col" className="px-4 py-2.5">Verification</th>
                      <th scope="col" className="px-4 py-2.5">Feedback</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.evaluation_history.map((h) => (
                      <tr key={h.id}>
                        <td className="px-4 py-2.5 font-medium text-obsidian">{h.skill_name}</td>
                        <td className="px-4 py-2.5 font-mono text-xs text-slate-600">
                          r{h.revision_number}
                          {h.scoring_config_version ? ` (cfg v${h.scoring_config_version})` : ""}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-obsidian">
                          {h.computed_score !== null ? Math.round(h.computed_score) : "—"}
                        </td>
                        <td className="px-4 py-2.5 text-right tabular-nums text-slate-700">
                          {Math.round(h.coverage_pct)}%
                        </td>
                        <td className="px-4 py-2.5">
                          <StatusPill status={h.verification_status} />
                        </td>
                        <td className="px-4 py-2.5 text-xs text-slate-600">
                          {h.mentor_feedback || "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200">
            <div className="border-b border-slate-200 px-5 py-3.5">
              <h3 className="text-sm font-semibold text-obsidian">
                SkillBarter Learning Activity (Does not change score)
              </h3>
            </div>
            {data.learning_activity.length === 0 ? (
              <p className="p-5 text-sm text-slate-600">No learning sessions recorded yet.</p>
            ) : (
              <ul className="divide-y divide-slate-100 text-sm">
                {data.learning_activity.map((la) => (
                  <li key={la.session_id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3">
                    <span>
                      <strong className="font-medium text-obsidian">{la.skill_name}</strong> ·{" "}
                      {la.role} · {la.mode.replace("_", " ")} ({la.duration_minutes} min)
                    </span>
                    <span className="text-xs text-slate-500">
                      {la.status} · Does not alter score
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      ) : null}
    </AppShell>
  );
}

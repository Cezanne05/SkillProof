"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, Download, ExternalLink } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface Applicant {
  application_id: string;
  candidate_display_name: string;
  identity_review_status: string;
  status: string;
  cover_note: string | null;
  match_snapshot: {
    match_pct: number;
    rows: { skill_name: string; match_label: string; candidate_score: number | null }[];
  };
  shared_evidence: { id: string; version_number: number; original_filename: string }[];
  shared_credentials: { id: string; public_token: string; skill_name: string; status: string }[];
  submitted_at: string;
}

const MANUAL_STATUSES = ["under_review", "shortlisted", "interview", "offered", "rejected"] as const;

export default function JobApplicantsPage() {
  const { id } = useParams<{ id: string }>();
  const [applicants, setApplicants] = useState<Applicant[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setApplicants(await apiFetch<Applicant[]>(`/recruiter/jobs/${id}/applicants`));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load applicants.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const updateStatus = async (appId: string, status: string) => {
    try {
      await apiFetch(`/recruiter/applications/${appId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not update status.");
    }
  };

  return (
    <AppShell title="Job Applicants">
      <div className="space-y-5">
        <Link href="/recruiter" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-obsidian">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to recruiter dashboard</span>
        </Link>

        <p className="rounded-lg border border-slate-200 bg-subtle px-4 py-2.5 text-xs text-slate-700">
          Showing only applicants to your job and only evidence explicitly shared by each candidate.
          Identity documents are never shared with recruiters.
        </p>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading applicants...
          </p>
        ) : error ? (
          <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : applicants.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
            No applicants yet.
          </div>
        ) : (
          <div className="space-y-4">
            {applicants.map((a) => (
              <article key={a.application_id} className="space-y-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-obsidian">
                      {a.candidate_display_name}
                    </h2>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-600">
                      <StatusPill
                        status={a.identity_review_status === "approved" ? "verified" : "pending"}
                        label={`Identity: ${a.identity_review_status}`}
                      />
                      <span className="font-mono font-semibold text-obsidian">
                        Advisory match: {a.match_snapshot.match_pct.toFixed(1)}%
                      </span>
                    </div>
                  </div>
                  <select
                    aria-label={`Application status for ${a.candidate_display_name}`}
                    value={a.status}
                    onChange={(e) => void updateStatus(a.application_id, e.target.value)}
                    className="rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-1.5 text-xs font-medium"
                  >
                    <option value="submitted">submitted</option>
                    {MANUAL_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st.replace("_", " ")}
                      </option>
                    ))}
                  </select>
                </div>

                {a.cover_note ? <p className="text-sm text-slate-700">{a.cover_note}</p> : null}

                <div className="flex flex-wrap gap-2 text-xs">
                  {a.match_snapshot.rows.map((r) => (
                    <span key={r.skill_name} className="rounded bg-slate-100 px-2 py-1 text-slate-700">
                      {r.skill_name}:{" "}
                      {r.match_label === "Unverified"
                        ? "Unverified"
                        : `${Math.round(r.candidate_score ?? 0)}`}
                    </span>
                  ))}
                </div>

                <div className="flex flex-wrap gap-3 border-t border-slate-100 pt-3 text-xs">
                  {a.shared_credentials.map((c) => (
                    <Link
                      key={c.id}
                      href={`/credentials/${c.public_token}`}
                      className="inline-flex items-center gap-1 font-medium text-skybrand-deep hover:underline"
                    >
                      <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{c.skill_name} credential ({c.status})</span>
                    </Link>
                  ))}
                  {a.shared_evidence.map((ev) => (
                    <a
                      key={ev.id}
                      href={`/api/v1/evidence/${ev.id}/download`}
                      className="inline-flex items-center gap-1 font-medium text-skybrand-deep hover:underline"
                    >
                      <Download className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>v{ev.version_number} {ev.original_filename}</span>
                    </a>
                  ))}
                  {a.shared_credentials.length === 0 && a.shared_evidence.length === 0 ? (
                    <span className="text-slate-500">No files or credentials shared.</span>
                  ) : null}
                </div>
              </article>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

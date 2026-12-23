"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { ApiClientError, apiFetch } from "@/lib/api";

interface JobDetail {
  id: string;
  title: string;
  company_name: string;
  location: string;
  employment_type: string;
  description: string;
  requirements: {
    skill_id: string;
    skill_name: string;
    required_score: number;
    importance_weight: number;
  }[];
}

interface ShareableItems {
  evidence_versions: {
    id: string;
    project_title: string;
    version_number: number;
    original_filename: string;
  }[];
  credentials: {
    id: string;
    public_token: string;
    skill_name: string;
    score: number | null;
  }[];
}

export default function JobDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [job, setJob] = useState<JobDetail | null>(null);
  const [shareable, setShareable] = useState<ShareableItems>({
    evidence_versions: [],
    credentials: [],
  });
  const [selectedEv, setSelectedEv] = useState<string[]>([]);
  const [selectedCreds, setSelectedCreds] = useState<string[]>([]);
  const [coverNote, setCoverNote] = useState("");
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [appliedMsg, setAppliedMsg] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<JobDetail>(`/jobs/${id}`),
      apiFetch<ShareableItems>("/applications/shareable-items").catch(() => ({
        evidence_versions: [],
        credentials: [],
      })),
    ])
      .then(([j, s]) => {
        setJob(j);
        setShareable(s);
      })
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load job.")
      )
      .finally(() => setLoading(false));
  }, [id]);

  const toggle = (list: string[], val: string, setter: (v: string[]) => void) => {
    setter(list.includes(val) ? list.filter((i) => i !== val) : [...list, val]);
  };

  const handleApply = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setAppliedMsg(null);
    setSubmitting(true);
    try {
      const res = await apiFetch<{ advisory_match_pct: number }>(`/jobs/${id}/applications`, {
        method: "POST",
        body: JSON.stringify({
          cover_note: coverNote.trim() || null,
          shared_evidence_version_ids: selectedEv,
          shared_credential_ids: selectedCreds,
        }),
      });
      setAppliedMsg(
        `Application submitted! Advisory match snapshot recorded: ${res.advisory_match_pct.toFixed(1)}%. Only the evidence you checked was shared.`
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Application failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell title={job ? job.title : "Job Detail"}>
      <div className="mx-auto max-w-3xl space-y-5">
        <div className="flex items-center justify-between">
          <Link
            href="/jobs"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to jobs</span>
          </Link>
          <Link
            href={`/jobs/${id}/gap-report`}
            className="text-sm font-medium text-skybrand-deep hover:underline"
          >
            Open Gap Report
          </Link>
        </div>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading job...
          </p>
        ) : !job ? (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
            {error || "Job not found."}
          </div>
        ) : (
          <>
            <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
              <h2 className="text-xl font-semibold text-obsidian">{job.title}</h2>
              <p className="mt-1 text-sm text-slate-600">
                {job.company_name} · {job.location} · {job.employment_type}
              </p>
              <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-slate-700">
                {job.description}
              </p>
              <h3 className="mt-5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                Weighted Skill Requirements
              </h3>
              <ul className="mt-2 divide-y divide-slate-100 rounded-lg border border-slate-200 text-sm">
                {job.requirements.map((r) => (
                  <li key={r.skill_id} className="flex items-center justify-between px-4 py-2.5">
                    <span className="font-medium text-obsidian">{r.skill_name}</span>
                    <span className="font-mono text-xs text-slate-600">
                      Min score: {Math.round(r.required_score)} · Weight: {r.importance_weight}
                    </span>
                  </li>
                ))}
              </ul>
            </section>

            <form
              onSubmit={handleApply}
              className="space-y-4 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6"
            >
              <div>
                <h2 className="text-base font-semibold text-obsidian">
                  Apply (Even With Skill Gaps)
                </h2>
                <p className="mt-0.5 text-xs text-slate-600">
                  Recruiters see <strong>only</strong> the evidence versions and signed credentials
                  you explicitly select below. One application per job.
                </p>
              </div>

              {appliedMsg ? (
                <div
                  className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-3 text-sm text-emerald-900"
                  role="status"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{appliedMsg}</span>
                </div>
              ) : null}

              {error ? (
                <div
                  className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-3 text-sm text-red-900"
                  role="alert"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{error}</span>
                </div>
              ) : null}

              {shareable.credentials.length > 0 ? (
                <fieldset>
                  <legend className="text-xs font-semibold text-slate-700">
                    Share signed credentials
                  </legend>
                  <div className="mt-1.5 space-y-1.5">
                    {shareable.credentials.map((c) => (
                      <label
                        key={c.id}
                        className="flex items-center gap-2 rounded border border-slate-200 px-3 py-2 text-xs text-slate-700"
                      >
                        <input
                          type="checkbox"
                          checked={selectedCreds.includes(c.id)}
                          onChange={() => toggle(selectedCreds, c.id, setSelectedCreds)}
                          className="h-4 w-4 rounded border-slate-300 text-skybrand-mid"
                        />
                        <span>
                          <strong>{c.skill_name}</strong> ({c.public_token})
                        </span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ) : null}

              {shareable.evidence_versions.length > 0 ? (
                <fieldset>
                  <legend className="text-xs font-semibold text-slate-700">
                    Share private project evidence versions
                  </legend>
                  <div className="mt-1.5 space-y-1.5">
                    {shareable.evidence_versions.map((ev) => (
                      <label
                        key={ev.id}
                        className="flex items-center gap-2 rounded border border-slate-200 px-3 py-2 text-xs text-slate-700"
                      >
                        <input
                          type="checkbox"
                          checked={selectedEv.includes(ev.id)}
                          onChange={() => toggle(selectedEv, ev.id, setSelectedEv)}
                          className="h-4 w-4 rounded border-slate-300 text-skybrand-mid"
                        />
                        <span>
                          <strong>{ev.project_title}</strong> — v{ev.version_number} ({ev.original_filename})
                        </span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ) : null}

              <div>
                <label htmlFor="cover-note" className="block text-xs font-semibold text-slate-700">
                  Cover note (optional)
                </label>
                <textarea
                  id="cover-note"
                  rows={3}
                  maxLength={2000}
                  value={coverNote}
                  onChange={(e) => setCoverNote(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
                >
                  {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
                  <span>Submit application</span>
                </button>
              </div>
            </form>
          </>
        )}
      </div>
    </AppShell>
  );
}

"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Download,
  Loader2,
  Sparkles,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { HashDisclaimer } from "@/components/HashDisclaimer";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface EvalComponent {
  component_key: string;
  weight_pct: number;
  score: number | null;
  component_status: "scored" | "unverified";
  carried_forward: boolean;
  rationale: string | null;
}

interface EvaluationItem {
  id: string;
  skill_slug: string;
  skill_name: string;
  revision_number: number;
  status: string;
  computed_score: number | null;
  coverage_pct: number;
  verification_status: "verified" | "unverified";
  defence_notes: string | null;
  mentor_feedback: string | null;
  components: EvalComponent[];
}

interface AssignmentDetail {
  assignment_id: string;
  kind: "project" | "assessment";
  status: string;
  candidate_display_name: string;
  candidate_identity_status: string;
  scoring_config: {
    version_number: number;
    min_verified_coverage_pct: number;
    weights: Record<string, number>;
  };
  project: {
    id: string;
    title: string;
    description: string;
    individual_contribution: string;
    status: string;
    evidence_versions: {
      id: string;
      version_number: number;
      original_filename: string;
      sha256_hash: string;
    }[];
  } | null;
  assessment_attempt: {
    id: string;
    title: string;
    mcq_score: number | null;
    mentor_task_score: number | null;
    task_prompt: string;
    task_submission_text: string;
    task_attachment_name: string | null;
  } | null;
  evaluations: EvaluationItem[];
}

interface AiResp {
  available: boolean;
  message: string;
  suggestions: string[];
}

export default function MentorReviewDetailPage() {
  const { id } = useParams<{ id: string }>();
  const [data, setData] = useState<AssignmentDetail | null>(null);
  const [selectedEvalIdx, setSelectedEvalIdx] = useState(0);
  const [scores, setScores] = useState<Record<string, string>>({});
  const [defenceNotes, setDefenceNotes] = useState("");
  const [feedback, setFeedback] = useState("");
  const [mentorTaskScore, setMentorTaskScore] = useState("");
  const [aiResult, setAiResult] = useState<AiResp | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiUsed, setAiUsed] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const hydrateForm = useCallback((ev: EvaluationItem | undefined, attemptTaskScore?: number | null) => {
    if (!ev) return;
    const next: Record<string, string> = {};
    for (const c of ev.components) {
      next[c.component_key] = c.score !== null ? String(Math.round(c.score)) : "";
    }
    setScores(next);
    setDefenceNotes(ev.defence_notes ?? "");
    setFeedback(ev.mentor_feedback ?? "");
    if (attemptTaskScore !== undefined && attemptTaskScore !== null) {
      setMentorTaskScore(String(Math.round(attemptTaskScore)));
    }
  }, []);

  const load = useCallback(async () => {
    setError(null);
    try {
      const res = await apiFetch<AssignmentDetail>(`/mentor/assignments/${id}`);
      setData(res);
      hydrateForm(res.evaluations[0], res.assessment_attempt?.mentor_task_score);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load assignment.");
    } finally {
      setLoading(false);
    }
  }, [id, hydrateForm]);

  useEffect(() => {
    void load();
  }, [load]);

  const activeEval = data?.evaluations[selectedEvalIdx];

  const preview = useMemo(() => {
    if (!activeEval || !data) return { score: null as number | null, coverage: 0, verified: false };
    let weightSum = 0;
    let weighted = 0;
    let count = 0;
    let hasPractical = false;
    for (const c of activeEval.components) {
      const raw = (scores[c.component_key] ?? "").trim();
      if (raw === "") continue;
      const num = Number(raw);
      if (Number.isNaN(num) || num < 0 || num > 100) continue;
      weightSum += c.weight_pct;
      weighted += c.weight_pct * num;
      count += 1;
      if (c.component_key === "practical_assessment") hasPractical = true;
    }
    const cov = Math.round(weightSum);
    const sc = weightSum > 0 ? Math.round((weighted / weightSum) * 100) / 100 : null;
    const verified =
      hasPractical && count >= 2 && cov >= data.scoring_config.min_verified_coverage_pct;
    return { score: sc, coverage: cov, verified };
  }, [activeEval, data, scores]);

  const askAi = async (mode: "defence_questions" | "feedback_draft") => {
    setAiLoading(true);
    try {
      const res = await apiFetch<AiResp>(`/mentor/assignments/${id}/ai-suggest`, {
        method: "POST",
        body: JSON.stringify({ mode }),
      });
      setAiResult(res);
    } catch {
      setAiResult({
        available: false,
        message: "Local AI assistant is offline. Continue manual review below.",
        suggestions: [],
      });
    } finally {
      setAiLoading(false);
    }
  };

  const buildComponentsPayload = () =>
    (activeEval?.components ?? []).map((c) => {
      const raw = (scores[c.component_key] ?? "").trim();
      return {
        component_key: c.component_key,
        score: raw === "" ? null : Number(raw),
        rationale: c.rationale,
      };
    });

  const submitDecision = async (decision: "draft" | "approve" | "request_revision" | "reject") => {
    if (!activeEval) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const taskScoreVal = mentorTaskScore.trim() === "" ? null : Number(mentorTaskScore);
      const body = {
        components: buildComponentsPayload(),
        defence_notes: defenceNotes.trim() || null,
        mentor_feedback: feedback.trim() || null,
        mentor_task_score: taskScoreVal,
        ai_draft_used: aiUsed,
      };
      if (decision === "draft") {
        await apiFetch(`/mentor/evaluations/${activeEval.id}/draft`, {
          method: "PUT",
          body: JSON.stringify(body),
        });
        setNotice("Draft saved.");
      } else {
        const res = await apiFetch<{ issued_credential_token?: string | null }>(
          `/mentor/evaluations/${activeEval.id}/finalize`,
          {
            method: "POST",
            body: JSON.stringify({ ...body, decision }),
          }
        );
        setNotice(
          decision === "approve"
            ? res.issued_credential_token
              ? `Approved & finalized! Signed credential issued: ${res.issued_credential_token}`
              : "Approved & finalized. Skill Passport updated."
            : `Evaluation marked '${decision.replace("_", " ")}'.`
        );
      }
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not save review.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <AppShell title="Mentor Review Workspace">
      <div className="space-y-5">
        <Link
          href="/mentor"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to queue</span>
        </Link>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading review workspace...
          </p>
        ) : !data || !activeEval ? (
          <div
            className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error || "Assignment not found."}</span>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="space-y-5">
              <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="text-base font-semibold text-obsidian">
                    Candidate: {data.candidate_display_name}
                  </h2>
                  <StatusPill
                    status={data.candidate_identity_status === "approved" ? "verified" : "pending"}
                    label={`Identity: ${data.candidate_identity_status}`}
                  />
                </div>
                {data.project ? (
                  <div className="mt-4 space-y-3">
                    <h3 className="text-sm font-semibold text-obsidian">{data.project.title}</h3>
                    <p className="text-sm text-slate-700">{data.project.description}</p>
                    <div className="rounded bg-subtle p-3 text-xs text-slate-700">
                      <strong className="block text-obsidian">Declared Individual Contribution:</strong>
                      {data.project.individual_contribution}
                    </div>
                    <HashDisclaimer />
                    <ul className="space-y-2">
                      {data.project.evidence_versions.map((ev) => (
                        <li
                          key={ev.id}
                          className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs"
                        >
                          <span className="truncate font-medium text-slate-800">
                            v{ev.version_number} · {ev.original_filename}
                          </span>
                          <a
                            href={`/api/v1/evidence/${ev.id}/download`}
                            className="inline-flex shrink-0 items-center gap-1 font-medium text-skybrand-deep hover:underline"
                          >
                            <Download className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Download</span>
                          </a>
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {data.assessment_attempt ? (
                  <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
                    <h3 className="text-sm font-semibold text-obsidian">
                      {data.assessment_attempt.title}
                    </h3>
                    <p className="text-xs text-slate-600">
                      MCQ score:{" "}
                      <strong>
                        {data.assessment_attempt.mcq_score !== null
                          ? `${Math.round(data.assessment_attempt.mcq_score)}%`
                          : "—"}
                      </strong>
                    </p>
                    <p className="text-xs text-slate-600">{data.assessment_attempt.task_prompt}</p>
                    <div className="rounded bg-subtle p-3 text-xs whitespace-pre-line text-slate-800">
                      {data.assessment_attempt.task_submission_text}
                    </div>
                  </div>
                ) : null}
              </section>

              <section className="space-y-3 rounded-lg border border-violet-200 bg-violet-50/70 p-5">
                <div className="flex items-center gap-2 text-sm font-semibold text-violet-900">
                  <Sparkles className="h-4 w-4" aria-hidden="true" />
                  <span>AI Advisory Draft (Optional — Mentor Finalizes)</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    disabled={aiLoading}
                    onClick={() => void askAi("defence_questions")}
                    className="rounded-lg border border-violet-300 bg-white px-3 py-1.5 text-xs font-medium text-violet-900 hover:bg-violet-50 disabled:opacity-60"
                  >
                    Suggest defence questions
                  </button>
                  <button
                    type="button"
                    disabled={aiLoading}
                    onClick={() => void askAi("feedback_draft")}
                    className="rounded-lg border border-violet-300 bg-white px-3 py-1.5 text-xs font-medium text-violet-900 hover:bg-violet-50 disabled:opacity-60"
                  >
                    Draft feedback
                  </button>
                </div>
                {aiResult ? (
                  <div className="space-y-2 rounded bg-white p-3 text-xs text-slate-700">
                    <p className="font-medium text-violet-900">{aiResult.message}</p>
                    {aiResult.suggestions.length > 0 ? (
                      <>
                        <ul className="list-disc space-y-1 pl-4">
                          {aiResult.suggestions.map((line, i) => (
                            <li key={i}>{line}</li>
                          ))}
                        </ul>
                        <button
                          type="button"
                          onClick={() => {
                            setFeedback((prev) =>
                              `${prev ? `${prev}\n` : ""}${aiResult.suggestions.join("\n")}`
                            );
                            setAiUsed(true);
                          }}
                          className="text-xs font-medium text-skybrand-deep hover:underline"
                        >
                          Copy into feedback draft
                        </button>
                      </>
                    ) : null}
                  </div>
                ) : null}
              </section>
            </div>

            <section className="space-y-4 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5">
              {data.evaluations.length > 1 ? (
                <div className="flex flex-wrap gap-2">
                  {data.evaluations.map((ev, idx) => (
                    <button
                      key={ev.id}
                      type="button"
                      onClick={() => {
                        setSelectedEvalIdx(idx);
                        hydrateForm(ev);
                      }}
                      className={`rounded-full border px-3 py-1 text-xs font-medium ${
                        idx === selectedEvalIdx
                          ? "border-obsidian bg-obsidian text-white"
                          : "border-slate-300 bg-white text-slate-700"
                      }`}
                    >
                      {ev.skill_name}
                    </button>
                  ))}
                </div>
              ) : null}

              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-obsidian">
                  Rubric: {activeEval.skill_name} (rev {activeEval.revision_number})
                </h2>
                <span className="font-mono text-xs text-slate-500">
                  cfg v{data.scoring_config.version_number}
                </span>
              </div>

              {notice ? (
                <div
                  className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2.5 text-xs text-emerald-900"
                  role="status"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{notice}</span>
                </div>
              ) : null}

              {error ? (
                <div
                  className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-900"
                  role="alert"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{error}</span>
                </div>
              ) : null}

              <div className="grid grid-cols-3 gap-2 rounded-lg border border-slate-200 bg-subtle p-3 text-center text-xs">
                <div>
                  <span className="block text-slate-500">Score Preview</span>
                  <strong className="mt-0.5 block text-base tabular-nums text-obsidian">
                    {preview.score !== null ? preview.score.toFixed(1) : "—"}
                  </strong>
                </div>
                <div>
                  <span className="block text-slate-500">Coverage</span>
                  <strong className="mt-0.5 block text-base tabular-nums text-obsidian">
                    {preview.coverage}%
                  </strong>
                </div>
                <div>
                  <span className="block text-slate-500">Verification</span>
                  <div className="mt-0.5">
                    <StatusPill status={preview.verified ? "verified" : "unverified"} />
                  </div>
                </div>
              </div>

              <div className="space-y-3">
                {data.assessment_attempt ? (
                  <div>
                    <label
                      htmlFor="mentor-task-score"
                      className="block text-xs font-medium text-slate-700"
                    >
                      Mentor task grade (0–100, optional input)
                    </label>
                    <input
                      id="mentor-task-score"
                      type="number"
                      min={0}
                      max={100}
                      disabled={activeEval.status === "finalized"}
                      value={mentorTaskScore}
                      onChange={(e) => setMentorTaskScore(e.target.value)}
                      className="mt-1 block w-32 rounded-xl border border-slate-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                ) : null}

                {activeEval.components.map((c) => (
                  <div key={c.component_key} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 p-3">
                    <div>
                      <label
                        htmlFor={`comp-${c.component_key}`}
                        className="text-sm font-medium capitalize text-obsidian"
                      >
                        {c.component_key.replace(/_/g, " ")} ({c.weight_pct}%)
                      </label>
                      {c.carried_forward ? (
                        <span className="ml-2 text-xs text-skybrand-deep">carried forward</span>
                      ) : null}
                      <p className="text-xs text-slate-500">Leave blank to keep Unverified (never 0).</p>
                    </div>
                    <input
                      id={`comp-${c.component_key}`}
                      type="number"
                      min={0}
                      max={100}
                      disabled={activeEval.status === "finalized"}
                      placeholder="Unverified"
                      value={scores[c.component_key] ?? ""}
                      onChange={(e) =>
                        setScores((prev) => ({ ...prev, [c.component_key]: e.target.value }))
                      }
                      className="w-28 rounded-xl border border-slate-300 px-3 py-1.5 text-sm tabular-nums"
                    />
                  </div>
                ))}
              </div>

              <div>
                <label htmlFor="defence-notes" className="block text-xs font-medium text-slate-700">
                  Project defence notes (private)
                </label>
                <textarea
                  id="defence-notes"
                  rows={2}
                  disabled={activeEval.status === "finalized"}
                  value={defenceNotes}
                  onChange={(e) => setDefenceNotes(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label htmlFor="mentor-feedback" className="block text-xs font-medium text-slate-700">
                  Mentor feedback (shown in candidate&apos;s private Passport history)
                </label>
                <textarea
                  id="mentor-feedback"
                  rows={3}
                  disabled={activeEval.status === "finalized"}
                  value={feedback}
                  onChange={(e) => setFeedback(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              {activeEval.status === "finalized" ? (
                <p className="rounded bg-slate-100 px-3 py-2 text-xs text-slate-700">
                  This evaluation is finalized and immutable.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2 pt-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void submitDecision("draft")}
                    className="rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle.5 py-2 text-xs font-medium text-slate-700 hover:bg-subtle disabled:opacity-60"
                  >
                    Save draft
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void submitDecision("request_revision")}
                    className="rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2 text-xs font-medium text-amber-900 hover:bg-amber-100 disabled:opacity-60"
                  >
                    Request revision
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void submitDecision("reject")}
                    className="rounded-lg border border-red-200 bg-white px-3.5 py-2 text-xs font-medium text-red-700 hover:bg-red-50 disabled:opacity-60"
                  >
                    Reject
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void submitDecision("approve")}
                    className="ml-auto inline-flex items-center gap-1.5 rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
                  >
                    {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
                    <span>Approve &amp; Finalize</span>
                  </button>
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </AppShell>
  );
}

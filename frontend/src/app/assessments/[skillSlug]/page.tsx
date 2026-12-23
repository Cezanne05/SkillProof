"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { ApiClientError, apiFetch } from "@/lib/api";

interface AssessmentDetail {
  id: string;
  skill_slug: string;
  skill_name: string;
  title: string;
  instructions: string;
  task_prompt: string;
  no_code_execution_notice: string;
  questions: {
    id: string;
    prompt: string;
    options: { id: string; text: string }[];
  }[];
}

interface SubmittedAttempt {
  id: string;
  mcq_score: number | null;
  status: string;
}

export default function TakeAssessmentPage() {
  const { skillSlug } = useParams<{ skillSlug: string }>();
  const [assessment, setAssessment] = useState<AssessmentDetail | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [taskText, setTaskText] = useState("");
  const [attachment, setAttachment] = useState<File | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState<SubmittedAttempt | null>(null);

  useEffect(() => {
    apiFetch<AssessmentDetail>(`/assessments/${skillSlug}`)
      .then((data) => setAssessment(data))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load assessment.")
      )
      .finally(() => setLoading(false));
  }, [skillSlug]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!assessment) return;
    setError(null);
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("answers_json", JSON.stringify(answers));
      fd.append("task_submission_text", taskText);
      if (attachment) fd.append("attachment", attachment);

      const res = await apiFetch<SubmittedAttempt>(`/assessments/${skillSlug}/attempts`, {
        method: "POST",
        body: fd,
      });
      setSubmitted(res);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell title={assessment ? assessment.title : "Practical Assessment"}>
      <div className="mx-auto max-w-3xl space-y-5">
        <Link
          href="/assessments"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to assessments</span>
        </Link>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading assessment...
          </p>
        ) : submitted ? (
          <div className="space-y-4 rounded-lg border border-emerald-200 bg-emerald-50 p-6 text-emerald-950">
            <div className="flex items-start gap-2.5">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700" aria-hidden="true" />
              <div>
                <h2 className="text-base font-semibold">Assessment submitted for mentor grading</h2>
                <p className="mt-1 text-sm">
                  MCQ auto-score:{" "}
                  <strong className="tabular-nums">
                    {submitted.mcq_score !== null ? `${Math.round(submitted.mcq_score)}%` : "—"}
                  </strong>
                  . Your written task submission is now queued for a mentor to finalize the{" "}
                  <code>practical_assessment</code> component score (30% weight).
                </p>
              </div>
            </div>
            <div className="flex gap-3">
              <Link
                href="/assessments"
                className="rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
              >
                View attempts
              </Link>
              <Link
                href="/passport"
                className="rounded-lg border border-emerald-300 bg-white px-4 py-2 text-xs font-medium text-emerald-900 hover:bg-emerald-50"
              >
                Go to Skill Passport
              </Link>
            </div>
          </div>
        ) : !assessment ? (
          <div
            className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error || "Assessment not found."}</span>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-6 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
            <div>
              <h2 className="text-lg font-semibold text-obsidian">{assessment.title}</h2>
              <p className="mt-1 text-sm text-slate-600">{assessment.instructions}</p>
              <p className="mt-2 rounded bg-subtle px-3 py-2 text-xs text-slate-700">
                {assessment.no_code_execution_notice}
              </p>
            </div>

            {error ? (
              <div
                className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
                role="alert"
              >
                <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{error}</span>
              </div>
            ) : null}

            <div className="space-y-5">
              {assessment.questions.map((q, idx) => (
                <fieldset key={q.id} className="rounded-lg border border-slate-200 p-4">
                  <legend className="px-1 text-sm font-semibold text-obsidian">
                    Q{idx + 1}. {q.prompt}
                  </legend>
                  <div className="mt-2 space-y-2">
                    {q.options.map((opt) => (
                      <label
                        key={opt.id}
                        className="flex cursor-pointer items-center gap-2.5 rounded-md border border-slate-200 px-3 py-2 text-sm text-slate-700 hover:bg-subtle"
                      >
                        <input
                          type="radio"
                          name={`q-${q.id}`}
                          value={opt.id}
                          checked={answers[q.id] === opt.id}
                          onChange={() =>
                            setAnswers((prev) => ({ ...prev, [q.id]: opt.id }))
                          }
                          required
                          className="h-4 w-4 border-slate-300 text-skybrand-mid"
                        />
                        <span>{opt.text}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ))}
            </div>

            <div className="space-y-3 border-t border-slate-200 pt-5">
              <h3 className="text-sm font-semibold text-obsidian">Practical Task Submission</h3>
              <p className="text-sm text-slate-600">{assessment.task_prompt}</p>
              <textarea
                required
                minLength={20}
                rows={5}
                value={taskText}
                onChange={(e) => setTaskText(e.target.value)}
                placeholder="Write your clear engineering explanation, trade-offs, and pseudo-code/schema..."
                className="block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div>
                <label htmlFor="task-att" className="block text-xs font-medium text-slate-700">
                  Optional safe attachment (PDF, PNG, TXT, MD, JSON, ZIP — max 20 MB)
                </label>
                <input
                  id="task-att"
                  type="file"
                  accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,.csv,.json,.zip"
                  onChange={(e) => setAttachment(e.target.files?.[0] ?? null)}
                  className="mt-1 block text-xs text-slate-600"
                />
              </div>
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
                <span>Submit for mentor review</span>
              </button>
            </div>
          </form>
        )}
      </div>
    </AppShell>
  );
}

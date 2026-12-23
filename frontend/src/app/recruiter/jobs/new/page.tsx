"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, Loader2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { ApiClientError, apiFetch } from "@/lib/api";

interface Skill {
  id: string;
  name: string;
}

interface ReqDraft {
  skill_id: string;
  required_score: number;
  importance_weight: number;
}

export default function NewRecruiterJobPage() {
  const router = useRouter();
  const [skills, setSkills] = useState<Skill[]>([]);
  const [title, setTitle] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [location, setLocation] = useState("");
  const [employmentType, setEmploymentType] = useState("Full-time");
  const [description, setDescription] = useState("");
  const [reqs, setReqs] = useState<ReqDraft[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Skill[]>("/skills").then((list) => {
      setSkills(list);
      if (list.length > 0) {
        setReqs([{ skill_id: list[0].id, required_score: 70, importance_weight: 2 }]);
      }
    });
  }, []);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await apiFetch<{ id: string }>("/recruiter/jobs", {
        method: "POST",
        body: JSON.stringify({
          title,
          company_name: companyName,
          location,
          employment_type: employmentType,
          description,
          requirements: reqs,
        }),
      });
      await apiFetch(`/recruiter/jobs/${created.id}/publish`, { method: "POST" });
      router.push("/recruiter");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not publish job.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell title="Publish New Job">
      <div className="mx-auto max-w-3xl space-y-5">
        <Link href="/recruiter" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-obsidian">
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to recruiter dashboard</span>
        </Link>

        <form onSubmit={handleSubmit} className="space-y-4 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
          {error ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900" role="alert">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : null}

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="j-title" className="block text-sm font-medium text-slate-700">Job title</label>
              <input id="j-title" required value={title} onChange={(e) => setTitle(e.target.value)} className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="j-company" className="block text-sm font-medium text-slate-700">Company</label>
              <input id="j-company" required value={companyName} onChange={(e) => setCompanyName(e.target.value)} className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="j-loc" className="block text-sm font-medium text-slate-700">Location</label>
              <input id="j-loc" required value={location} onChange={(e) => setLocation(e.target.value)} className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
            <div>
              <label htmlFor="j-type" className="block text-sm font-medium text-slate-700">Employment type</label>
              <input id="j-type" required value={employmentType} onChange={(e) => setEmploymentType(e.target.value)} className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
            </div>
          </div>

          <div>
            <label htmlFor="j-desc" className="block text-sm font-medium text-slate-700">Description</label>
            <textarea id="j-desc" required minLength={10} rows={3} value={description} onChange={(e) => setDescription(e.target.value)} className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
          </div>

          <div className="space-y-2 border-t border-slate-100 pt-4">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-800">Skill requirements</span>
              <button
                type="button"
                onClick={() => {
                  if (skills.length > 0) {
                    setReqs((prev) => [
                      ...prev,
                      { skill_id: skills[0].id, required_score: 70, importance_weight: 1 },
                    ]);
                  }
                }}
                className="text-xs font-medium text-skybrand-deep hover:underline"
              >
                + Add skill
              </button>
            </div>
            {reqs.map((r, idx) => (
              <div key={idx} className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select
                  aria-label={`Requirement ${idx + 1} skill`}
                  value={r.skill_id}
                  onChange={(e) =>
                    setReqs((prev) =>
                      prev.map((item, i) => (i === idx ? { ...item, skill_id: e.target.value } : item))
                    )
                  }
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-sm"
                >
                  {skills.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
                <input
                  type="number"
                  min={1}
                  max={100}
                  aria-label={`Requirement ${idx + 1} minimum score`}
                  value={r.required_score}
                  onChange={(e) =>
                    setReqs((prev) =>
                      prev.map((item, i) =>
                        i === idx ? { ...item, required_score: Number(e.target.value) } : item
                      )
                    )
                  }
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm tabular-nums"
                />
                <div className="flex gap-2">
                  <input
                    type="number"
                    min={0.5}
                    step={0.5}
                    aria-label={`Requirement ${idx + 1} weight`}
                    value={r.importance_weight}
                    onChange={(e) =>
                      setReqs((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, importance_weight: Number(e.target.value) } : item
                        )
                      )
                    }
                    className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm tabular-nums"
                  />
                  {reqs.length > 1 ? (
                    <button
                      type="button"
                      onClick={() => setReqs((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-xs text-red-700"
                    >
                      Remove
                    </button>
                  ) : null}
                </div>
              </div>
            ))}
          </div>

          <div className="flex justify-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
              <span>Create &amp; publish job</span>
            </button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}

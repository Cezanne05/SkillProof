"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { CompetencyReadout } from "@/components/CompetencyReadout";
import { ApiClientError, apiFetch } from "@/lib/api";

interface EducatorItem {
  educator_user_id: string;
  display_name: string;
  headline: string | null;
  preferred_teaching_mode: string;
  skill_id: string;
  skill_slug: string;
  skill_name: string;
  score: number;
  coverage_pct: number;
  verification_status: "verified" | "unverified";
}

interface SkillOption {
  id: string;
  slug: string;
  name: string;
}

function EducatorsInner() {
  const params = useSearchParams();
  const router = useRouter();
  const [skillFilter, setSkillFilter] = useState(params.get("skill") ?? "");
  const [modeFilter, setModeFilter] = useState<"all" | "credits" | "direct_exchange">("all");
  const [skills, setSkills] = useState<SkillOption[]>([]);
  const [educators, setEducators] = useState<EducatorItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [selected, setSelected] = useState<EducatorItem | null>(null);
  const [bookMode, setBookMode] = useState<"credits" | "direct_exchange">("credits");
  const [duration, setDuration] = useState(60);
  const [exchangeSkillId, setExchangeSkillId] = useState("");
  const [topicNotes, setTopicNotes] = useState("");
  const [booking, setBooking] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = new URLSearchParams();
      if (skillFilter) qs.set("skill_slug", skillFilter);
      if (modeFilter !== "all") qs.set("mode", modeFilter);
      const [edList, skList] = await Promise.all([
        apiFetch<EducatorItem[]>(`/educators?${qs.toString()}`),
        apiFetch<SkillOption[]>("/skills"),
      ]);
      setEducators(edList);
      setSkills(skList);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load educators.");
    } finally {
      setLoading(false);
    }
  }, [skillFilter, modeFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const handleBook = async (e: FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    setError(null);
    setNotice(null);
    setBooking(true);
    try {
      const idemKey = crypto.randomUUID();
      const created = await apiFetch<{ id: string }>("/sessions", {
        method: "POST",
        headers: { "Idempotency-Key": idemKey },
        body: JSON.stringify({
          mode: bookMode,
          educator_user_id: selected.educator_user_id,
          skill_id: selected.skill_id,
          exchange_skill_id: bookMode === "direct_exchange" ? exchangeSkillId : null,
          duration_minutes: duration,
          topic_notes: topicNotes.trim() || null,
        }),
      });
      setSelected(null);
      setNotice("Session requested!");
      router.push(`/sessions/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not request session.");
    } finally {
      setBooking(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="rounded-lg border border-slate-200 bg-subtle px-4 py-3 text-xs text-slate-700">
        Peer educators must hold a <strong>verified score of 70+</strong> in the skill they teach
        and approved identity review. Learning sessions <strong>never change a skill score</strong>{" "}
        — take a reassessment afterward.
      </div>

      <div className="flex flex-wrap gap-3">
        <select
          aria-label="Filter educators by skill"
          value={skillFilter}
          onChange={(e) => setSkillFilter(e.target.value)}
          className="rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
        >
          <option value="">All skills</option>
          {skills.map((s) => (
            <option key={s.id} value={s.slug}>
              {s.name}
            </option>
          ))}
        </select>
        <select
          aria-label="Filter by mode"
          value={modeFilter}
          onChange={(e) =>
            setModeFilter(e.target.value as "all" | "credits" | "direct_exchange")
          }
          className="rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
        >
          <option value="all">Any mode</option>
          <option value="credits">Time credits</option>
          <option value="direct_exchange">Direct exchange</option>
        </select>
      </div>

      {notice ? (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900" role="status">
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          <span>{notice}</span>
        </div>
      ) : null}
      {error ? (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-900" role="alert">
          <AlertCircle className="h-4 w-4" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : null}

      {loading ? (
        <p className="text-sm text-slate-600" aria-busy="true">
          Searching eligible educators...
        </p>
      ) : educators.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
          No eligible peer educators match that filter yet.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {educators.map((ed) => (
            <article
              key={`${ed.educator_user_id}-${ed.skill_id}`}
              className="space-y-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold text-obsidian">{ed.display_name}</h2>
                  <p className="text-xs text-slate-600">
                    {ed.headline || "Verified peer educator"} · Mode:{" "}
                    {ed.preferred_teaching_mode.replace("_", " ")}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setSelected(ed);
                    setError(null);
                  }}
                  className="rounded-full bg-obsidian px-3.5 py-1.5 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                >
                  Request session
                </button>
              </div>
              <CompetencyReadout
                skillName={ed.skill_name}
                score={ed.score}
                coveragePct={ed.coverage_pct}
                verificationStatus={ed.verification_status}
                requirementNote="Identity approved · Meets 70+ teaching threshold"
              />
            </article>
          ))}
        </div>
      )}

      {selected ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
          role="dialog"
          aria-modal="true"
        >
          <form
            onSubmit={handleBook}
            className="w-full max-w-md space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 className="text-lg font-semibold text-obsidian">
              Request {selected.skill_name} session with {selected.display_name}
            </h2>
            <div>
              <label htmlFor="book-mode" className="block text-xs font-medium text-slate-700">
                Exchange mode
              </label>
              <select
                id="book-mode"
                value={bookMode}
                onChange={(e) =>
                  setBookMode(e.target.value as "credits" | "direct_exchange")
                }
                className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
              >
                <option value="credits">Time credits (reserves integer minutes)</option>
                <option value="direct_exchange">Direct skill exchange (0 credits)</option>
              </select>
            </div>
            {bookMode === "direct_exchange" ? (
              <div>
                <label htmlFor="ex-skill" className="block text-xs font-medium text-slate-700">
                  Skill you will teach in return (must be verified 70+)
                </label>
                <select
                  id="ex-skill"
                  required
                  value={exchangeSkillId}
                  onChange={(e) => setExchangeSkillId(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
                >
                  <option value="">Select skill...</option>
                  {skills.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
              </div>
            ) : null}
            <div>
              <label htmlFor="dur-min" className="block text-xs font-medium text-slate-700">
                Duration (integer minutes, 15–240)
              </label>
              <input
                id="dur-min"
                type="number"
                min={15}
                max={240}
                step={15}
                required
                value={duration}
                onChange={(e) => setDuration(Number(e.target.value))}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <div>
              <label htmlFor="topic-notes" className="block text-xs font-medium text-slate-700">
                Topics you want to cover
              </label>
              <textarea
                id="topic-notes"
                rows={3}
                value={topicNotes}
                onChange={(e) => setTopicNotes(e.target.value)}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-medium text-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={booking}
                className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
              >
                {booking ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
                <span>Send request</span>
              </button>
            </div>
          </form>
        </div>
      ) : null}
    </div>
  );
}

export default function EducatorsPage() {
  return (
    <AppShell title="Find Peer Educators">
      <Suspense fallback={<p className="text-sm text-slate-600">Loading educators...</p>}>
        <EducatorsInner />
      </Suspense>
    </AppShell>
  );
}

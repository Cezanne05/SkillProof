"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowRight, ShieldAlert } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface QueueItem {
  assignment_id: string;
  kind: "project" | "assessment";
  status: string;
  assigned_at: string;
  candidate_display_name: string;
  title: string;
  mcq_score?: number | null;
  skills: { id: string; slug: string; name: string }[];
}

export default function MentorQueuePage() {
  const { user } = useAuth();
  const isMentor = Boolean(user?.roles.includes("mentor"));
  const [filter, setFilter] = useState<"all" | "assigned" | "completed">("all");
  const [items, setItems] = useState<QueueItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isMentor) {
      setLoading(false);
      return;
    }
    setLoading(true);
    apiFetch<QueueItem[]>(`/mentor/queue?status=${filter}`)
      .then((res) => setItems(res))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load mentor queue.")
      )
      .finally(() => setLoading(false));
  }, [isMentor, filter]);

  return (
    <AppShell title="Mentor Review Queue">
      {!isMentor ? (
        <div
          className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
          role="alert"
        >
          <ShieldAlert className="h-5 w-5 shrink-0" aria-hidden="true" />
          <span>Mentor role is required to access this queue.</span>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-2">
            {(["all", "assigned", "completed"] as const).map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setFilter(st)}
                className={`rounded-full border px-3 py-1 text-xs font-medium capitalize ${
                  filter === st
                    ? "border-obsidian bg-obsidian text-white"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-subtle"
                }`}
              >
                {st}
              </button>
            ))}
          </div>

          {loading ? (
            <p className="text-sm text-slate-600" aria-busy="true">
              Loading assigned reviews...
            </p>
          ) : error ? (
            <div
              className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
              role="alert"
            >
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
              No assigned submissions in this view.
            </div>
          ) : (
            <div className="space-y-3">
              {items.map((item) => (
                <article
                  key={item.assignment_id}
                  className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5"
                >
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium uppercase text-slate-700">
                        {item.kind}
                      </span>
                      <h2 className="text-base font-semibold text-obsidian">{item.title}</h2>
                      <StatusPill
                        status={item.status === "completed" ? "verified" : "pending"}
                        label={item.status}
                      />
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      Candidate: <strong>{item.candidate_display_name}</strong> · Skills:{" "}
                      {item.skills.map((s) => s.name).join(", ")}
                      {typeof item.mcq_score === "number" ? ` · MCQ: ${Math.round(item.mcq_score)}%` : ""}
                    </p>
                  </div>
                  <Link
                    href={`/mentor/reviews/${item.assignment_id}`}
                    className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                  >
                    <span>Open review</span>
                    <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </article>
              ))}
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}

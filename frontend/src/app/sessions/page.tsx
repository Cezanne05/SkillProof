"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowRight } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface SessionSummary {
  id: string;
  mode: "credits" | "direct_exchange";
  status: string;
  learner_display_name: string;
  educator_display_name: string;
  skill_name: string;
  exchange_skill_name: string | null;
  duration_minutes: number;
  created_at: string;
}

export default function SessionsPage() {
  const [role, setRole] = useState<"all" | "learner" | "educator">("all");
  const [items, setItems] = useState<SessionSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    apiFetch<SessionSummary[]>(`/sessions?role=${role}`)
      .then((res) => setItems(res))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Could not load sessions.")
      )
      .finally(() => setLoading(false));
  }, [role]);

  return (
    <AppShell title="SkillBarter Sessions">
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex gap-2">
            {(["all", "learner", "educator"] as const).map((r) => (
              <button
                key={r}
                type="button"
                onClick={() => setRole(r)}
                className={`rounded-full border px-3 py-1 text-xs font-medium capitalize ${
                  role === r
                    ? "border-obsidian bg-obsidian text-white"
                    : "border-slate-300 bg-white text-slate-700"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
          <Link
            href="/educators"
            className="rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
          >
            Find Educator
          </Link>
        </div>

        <p className="rounded-lg border border-slate-200 bg-subtle px-4 py-2.5 text-xs text-slate-700">
          Sessions transfer credits only after <strong>both</strong> participants confirm completion.
          Sessions never change competency scores — reassess afterward to update your Passport.
        </p>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading sessions...
          </p>
        ) : error ? (
          <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : items.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
            No learning sessions yet.
          </div>
        ) : (
          <div className="space-y-3">
            {items.map((s) => (
              <Link
                key={s.id}
                href={`/sessions/${s.id}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-skybrand-bright/60 hover:shadow-[0_14px_30px_-18px_rgba(6,86,155,0.28)]"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-semibold text-obsidian">{s.skill_name}</h2>
                    <StatusPill
                      status={
                        s.status === "completed" || s.status === "resolved"
                          ? "verified"
                          : s.status === "disputed"
                            ? "revoked"
                            : s.status === "cancelled" || s.status === "declined"
                              ? "unverified"
                              : "pending"
                      }
                      label={s.status.replace("_", " ")}
                    />
                  </div>
                  <p className="mt-1 text-xs text-slate-600">
                    {s.learner_display_name} learning from {s.educator_display_name} ·{" "}
                    {s.mode === "direct_exchange"
                      ? `Direct exchange (for ${s.exchange_skill_name})`
                      : `${s.duration_minutes} min credits`}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-medium text-skybrand-deep">
                  Manage <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </span>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

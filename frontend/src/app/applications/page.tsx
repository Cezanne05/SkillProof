"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface MyApplication {
  id: string;
  job_id: string;
  job_title: string;
  company_name: string;
  status: string;
  advisory_match_pct: number | null;
  shared_evidence_count: number;
  shared_credential_count: number;
  submitted_at: string;
}

export default function ApplicationsPage() {
  const [items, setItems] = useState<MyApplication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setItems(await apiFetch<MyApplication[]>("/applications/me"));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load applications.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const withdraw = async (id: string) => {
    try {
      await apiFetch(`/applications/${id}/withdraw`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not withdraw.");
    }
  };

  return (
    <AppShell title="My Applications">
      {loading ? (
        <p className="text-sm text-slate-600" aria-busy="true">
          Loading applications...
        </p>
      ) : error ? (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{error}</span>
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-sm text-slate-600">
          No job applications yet.{" "}
          <Link href="/jobs" className="font-medium text-skybrand-deep hover:underline">
            Browse jobs
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((a) => (
            <article key={a.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5">
              <div>
                <div className="flex items-center gap-2">
                  <h2 className="text-base font-semibold text-obsidian">{a.job_title}</h2>
                  <StatusPill
                    status={a.status === "withdrawn" || a.status === "rejected" ? "unverified" : "pending"}
                    label={a.status.replace("_", " ")}
                  />
                </div>
                <p className="mt-0.5 text-xs text-slate-600">
                  {a.company_name} · Advisory match:{" "}
                  {typeof a.advisory_match_pct === "number"
                    ? `${a.advisory_match_pct.toFixed(1)}%`
                    : "—"}{" "}
                  · Shared: {a.shared_credential_count} credential(s), {a.shared_evidence_count} file(s)
                </p>
              </div>
              {a.status !== "withdrawn" ? (
                <button
                  type="button"
                  onClick={() => void withdraw(a.id)}
                  className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-subtle"
                >
                  Withdraw
                </button>
              ) : null}
            </article>
          ))}
        </div>
      )}
    </AppShell>
  );
}

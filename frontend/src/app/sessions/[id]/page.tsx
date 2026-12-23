"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AlertCircle, ArrowLeft, CheckCircle2, Loader2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface SessionDetail {
  id: string;
  mode: "credits" | "direct_exchange";
  status: string;
  learner_user_id: string;
  learner_display_name: string;
  educator_user_id: string;
  educator_display_name: string;
  skill_slug: string;
  skill_name: string;
  exchange_skill_name: string | null;
  duration_minutes: number;
  topic_notes: string | null;
  learner_confirmed_at: string | null;
  educator_confirmed_at: string | null;
  dispute: { id: string; status: string; reason: string; resolution_type: string | null } | null;
}

export default function SessionDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { user, refresh } = useAuth();
  const [sess, setSess] = useState<SessionDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [disputeReason, setDisputeReason] = useState("");
  const [showDispute, setShowDispute] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setSess(await apiFetch<SessionDetail>(`/sessions/${id}`));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load session.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const act = async (action: "accept" | "decline" | "cancel" | "confirm") => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await apiFetch(`/sessions/${id}/${action}`, {
        method: "POST",
        body: action === "confirm" ? JSON.stringify({ notes: "Confirmed via UI" }) : undefined,
      });
      setNotice(`Session ${action} succeeded.`);
      await load();
      await refresh();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : `Could not ${action} session.`);
    } finally {
      setBusy(false);
    }
  };

  const submitDispute = async () => {
    setBusy(true);
    setError(null);
    try {
      await apiFetch(`/sessions/${id}/disputes`, {
        method: "POST",
        body: JSON.stringify({ reason: disputeReason }),
      });
      setShowDispute(false);
      setNotice("Dispute opened and routed to an administrator.");
      await load();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not open dispute.");
    } finally {
      setBusy(false);
    }
  };

  const isEducator = user?.id === sess?.educator_user_id;

  return (
    <AppShell title="Session Detail">
      <div className="mx-auto max-w-3xl space-y-5">
        <Link
          href="/sessions"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to sessions</span>
        </Link>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading session...
          </p>
        ) : !sess ? (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
            {error || "Session not found."}
          </div>
        ) : (
          <div className="space-y-5 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <h2 className="text-lg font-semibold text-obsidian">{sess.skill_name}</h2>
                <p className="text-xs text-slate-600">
                  Learner: <strong>{sess.learner_display_name}</strong> · Educator:{" "}
                  <strong>{sess.educator_display_name}</strong>
                </p>
              </div>
              <StatusPill
                status={
                  sess.status === "completed" || sess.status === "resolved"
                    ? "verified"
                    : sess.status === "disputed"
                      ? "revoked"
                      : "pending"
                }
                label={sess.status.replace("_", " ")}
              />
            </div>

            {notice ? (
              <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900" role="status">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>{notice}</span>
              </div>
            ) : null}
            {error ? (
              <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900" role="alert">
                <AlertCircle className="h-4 w-4" aria-hidden="true" />
                <span>{error}</span>
              </div>
            ) : null}

            <dl className="grid grid-cols-1 gap-3 text-sm sm:grid-cols-3">
              <div className="rounded bg-subtle p-3">
                <dt className="text-xs text-slate-500">Mode</dt>
                <dd className="mt-0.5 font-medium text-obsidian">
                  {sess.mode === "direct_exchange"
                    ? `Direct Exchange (for ${sess.exchange_skill_name})`
                    : `${sess.duration_minutes} min credits`}
                </dd>
              </div>
              <div className="rounded bg-subtle p-3">
                <dt className="text-xs text-slate-500">Learner Confirmed</dt>
                <dd className="mt-0.5 font-medium text-obsidian">
                  {sess.learner_confirmed_at ? "Confirmed" : "Pending"}
                </dd>
              </div>
              <div className="rounded bg-subtle p-3">
                <dt className="text-xs text-slate-500">Educator Confirmed</dt>
                <dd className="mt-0.5 font-medium text-obsidian">
                  {sess.educator_confirmed_at ? "Confirmed" : "Pending"}
                </dd>
              </div>
            </dl>

            {sess.topic_notes ? (
              <p className="text-sm text-slate-700">
                <strong className="text-obsidian">Notes:</strong> {sess.topic_notes}
              </p>
            ) : null}

            {sess.dispute ? (
              <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-xs text-red-900">
                <p className="font-semibold">Dispute ({sess.dispute.status})</p>
                <p className="mt-1">{sess.dispute.reason}</p>
                {sess.dispute.resolution_type ? (
                  <p className="mt-1 font-mono">Resolution: {sess.dispute.resolution_type}</p>
                ) : null}
              </div>
            ) : null}

            <div className="flex flex-wrap gap-2 border-t border-slate-100 pt-4">
              {sess.status === "requested" && isEducator ? (
                <>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void act("accept")}
                    className="rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                  >
                    Accept
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void act("decline")}
                    className="rounded-lg border border-red-200 px-4 py-2 text-xs font-medium text-red-700"
                  >
                    Decline
                  </button>
                </>
              ) : null}

              {sess.status === "requested" || sess.status === "accepted" ? (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void act("cancel")}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-subtle"
                >
                  Cancel &amp; release reservation
                </button>
              ) : null}

              {sess.status === "accepted" || sess.status === "awaiting_confirmation" ? (
                <>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void act("confirm")}
                    className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                  >
                    {busy ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" /> : null}
                    <span>Confirm completion</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowDispute((v) => !v)}
                    className="rounded-lg border border-red-200 px-3.5 py-2 text-xs font-medium text-red-700"
                  >
                    Open dispute
                  </button>
                </>
              ) : null}

              {sess.status === "completed" ? (
                <Link
                  href={`/assessments/${sess.skill_slug}`}
                  className="rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
                >
                  Reassess {sess.skill_name} now
                </Link>
              ) : null}
            </div>

            {showDispute ? (
              <div className="space-y-2 rounded-lg border border-slate-200 bg-subtle p-4">
                <label htmlFor="disp-reason" className="block text-xs font-medium text-slate-700">
                  Dispute reason (reviewed by administrator)
                </label>
                <textarea
                  id="disp-reason"
                  rows={2}
                  value={disputeReason}
                  onChange={(e) => setDisputeReason(e.target.value)}
                  className="block w-full rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
                />
                <button
                  type="button"
                  disabled={busy || disputeReason.trim().length < 10}
                  onClick={() => void submitDispute()}
                  className="rounded-lg bg-red-600 px-3.5 py-1.5 text-xs font-medium text-white disabled:opacity-50"
                >
                  Submit dispute
                </button>
              </div>
            ) : null}
          </div>
        )}
      </div>
    </AppShell>
  );
}

"use client";

import { useCallback, useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Download, ShieldAlert, Trash2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

type TabKey = "identity" | "recruiters" | "disputes" | "credentials" | "scoring" | "audit";

interface AdminIdentityItem {
  id: string;
  candidate_email: string;
  candidate_full_name: string;
  candidate_display_name: string;
  email_verified: boolean;
  evidence_type: string;
  college_email: string | null;
  college_email_confirmed_at: string | null;
  document_original_name: string | null;
  document_available: boolean;
  document_deleted_at: string | null;
  status: "pending" | "approved" | "rejected";
  retention_delete_after: string | null;
}

interface AdminRecruiter {
  user_id: string;
  email: string;
  display_name: string;
  recruiter_approval_status: string;
  email_verified: boolean;
}

interface AdminDispute {
  id: string;
  session_id: string;
  session_mode: string;
  duration_minutes: number;
  opened_by_display_name: string;
  reason: string;
  status: string;
  resolution_type: string | null;
}

interface AdminCredential {
  id: string;
  public_token: string;
  holder_display_name: string;
  skill_name: string;
  status: "active" | "revoked";
  revocation_reason_code: string | null;
}

interface ScoringCfg {
  id: string;
  version_number: number;
  practical_assessment_weight: number;
  project_quality_weight: number;
  project_defence_weight: number;
  individual_contribution_weight: number;
  mentor_evaluation_weight: number;
  min_verified_coverage_pct: number;
  min_teaching_score: number;
  is_active: boolean;
}

interface AuditEntry {
  id: string;
  action: string;
  entity_type: string;
  actor_role_snapshot: string | null;
  created_at: string;
}

export default function AdminConsolePage() {
  const { user } = useAuth();
  const isAdmin = Boolean(user?.roles.includes("admin"));
  const [tab, setTab] = useState<TabKey>("identity");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [identityItems, setIdentityItems] = useState<AdminIdentityItem[]>([]);
  const [recruiters, setRecruiters] = useState<AdminRecruiter[]>([]);
  const [disputes, setDisputes] = useState<AdminDispute[]>([]);
  const [credentials, setCredentials] = useState<AdminCredential[]>([]);
  const [configs, setConfigs] = useState<ScoringCfg[]>([]);
  const [audits, setAudits] = useState<AuditEntry[]>([]);

  const loadTab = useCallback(async () => {
    if (!isAdmin) return;
    setError(null);
    try {
      if (tab === "identity") {
        const res = await apiFetch<{ items: AdminIdentityItem[] }>("/admin/identity-reviews?status=all&page=1&page_size=50");
        setIdentityItems(res.items);
      } else if (tab === "recruiters") {
        setRecruiters(await apiFetch<AdminRecruiter[]>("/admin/recruiters"));
      } else if (tab === "disputes") {
        setDisputes(await apiFetch<AdminDispute[]>("/admin/disputes"));
      } else if (tab === "credentials") {
        setCredentials(await apiFetch<AdminCredential[]>("/admin/credentials"));
      } else if (tab === "scoring") {
        setConfigs(await apiFetch<ScoringCfg[]>("/admin/scoring-configs"));
      } else if (tab === "audit") {
        const res = await apiFetch<{ items: AuditEntry[] }>("/admin/audit-logs?page=1&page_size=50");
        setAudits(res.items);
      }
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load admin data.");
    }
  }, [isAdmin, tab]);

  useEffect(() => {
    void loadTab();
  }, [loadTab]);

  const act = async (fn: () => Promise<void>, successMsg: string) => {
    setError(null);
    setNotice(null);
    try {
      await fn();
      setNotice(successMsg);
      await loadTab();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Action failed.");
    }
  };

  const tabs: { key: TabKey; label: string }[] = [
    { key: "identity", label: "Identity Reviews" },
    { key: "recruiters", label: "Recruiter Approvals" },
    { key: "disputes", label: "Disputes" },
    { key: "credentials", label: "Credentials" },
    { key: "scoring", label: "Scoring Config" },
    { key: "audit", label: "Audit Log" },
  ];

  return (
    <AppShell title="Admin Console">
      {!isAdmin ? (
        <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900" role="alert">
          <ShieldAlert className="h-5 w-5 shrink-0" aria-hidden="true" />
          <span>Administrator privileges are required.</span>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3" role="tablist">
            {tabs.map((t) => (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={tab === t.key}
                onClick={() => setTab(t.key)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                  tab === t.key
                    ? "bg-skybrand-mid text-white"
                    : "border border-slate-200 bg-white text-slate-700 hover:bg-subtle"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {notice ? (
            <div className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-900" role="status">
              <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{notice}</span>
            </div>
          ) : null}
          {error ? (
            <div className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-900" role="alert">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : null}

          {tab === "identity" ? (
            <div className="space-y-3">
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() =>
                    void act(
                      async () => {
                        await apiFetch("/admin/identity-reviews/purge-expired", {
                          method: "POST",
                          body: JSON.stringify({ dry_run: true }),
                        });
                      },
                      "90-day retention dry run completed (check audit/API response)."
                    )
                  }
                  className="rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-1.5 text-xs font-medium text-slate-700"
                >
                  Dry-run 90-day purge
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void act(
                      async () => {
                        await apiFetch("/admin/identity-reviews/purge-expired", {
                          method: "POST",
                          body: JSON.stringify({ dry_run: false }),
                        });
                      },
                      "Expired identity documents purged."
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-red-200 bg-red-50 px-3 py-1.5 text-xs font-medium text-red-800"
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" /> Purge expired
                </button>
              </div>
              {identityItems.map((item) => (
                <article key={item.id} className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-sm font-semibold text-obsidian">
                        {item.candidate_full_name} ({item.candidate_email})
                      </p>
                      <p className="text-xs text-slate-600">
                        {item.evidence_type === "college_email"
                          ? item.college_email
                          : item.document_original_name}
                        {item.email_verified ? " · Primary email verified" : " · Email unverified"}
                      </p>
                    </div>
                    <StatusPill
                      status={item.status === "approved" ? "verified" : item.status === "rejected" ? "revoked" : "pending"}
                      label={item.status}
                    />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    {item.document_available ? (
                      <a href={`/api/v1/identity/reviews/${item.id}/document`} className="inline-flex items-center gap-1 text-xs font-medium text-skybrand-deep hover:underline">
                        <Download className="h-3.5 w-3.5" aria-hidden="true" /> Download doc
                      </a>
                    ) : null}
                    {item.status === "pending" ? (
                      <>
                        <button
                          type="button"
                          onClick={() =>
                            void act(async () => {
                              await apiFetch(`/admin/identity-reviews/${item.id}/decide`, {
                                method: "POST",
                                body: JSON.stringify({ decision: "approved" }),
                              });
                            }, "Identity review approved.")
                          }
                          className="rounded-full bg-obsidian px-3.5 py-1 text-xs font-semibold text-white transition-all duration-200 hover:bg-obsidian-soft"
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            void act(async () => {
                              await apiFetch(`/admin/identity-reviews/${item.id}/decide`, {
                                method: "POST",
                                body: JSON.stringify({ decision: "rejected" }),
                              });
                            }, "Identity review rejected.")
                          }
                          className="rounded-lg border border-red-200 px-3 py-1 text-xs font-medium text-red-700"
                        >
                          Reject
                        </button>
                      </>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
          ) : null}

          {tab === "recruiters" ? (
            <div className="space-y-3">
              {recruiters.map((r) => (
                <article key={r.user_id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4">
                  <div>
                    <p className="text-sm font-semibold text-obsidian">{r.display_name} ({r.email})</p>
                    <p className="text-xs text-slate-600">Email verified: {String(r.email_verified)}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusPill status={r.recruiter_approval_status === "approved" ? "verified" : "pending"} label={r.recruiter_approval_status} />
                    {r.recruiter_approval_status !== "approved" ? (
                      <button
                        type="button"
                        onClick={() =>
                          void act(async () => {
                            await apiFetch(`/admin/recruiters/${r.user_id}/decide`, {
                              method: "POST",
                              body: JSON.stringify({ decision: "approved" }),
                            });
                          }, "Recruiter approved.")
                        }
                        className="rounded-full bg-obsidian px-3.5 py-1 text-xs font-semibold text-white transition-all duration-200 hover:bg-obsidian-soft"
                      >
                        Approve
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() =>
                          void act(async () => {
                            await apiFetch(`/admin/recruiters/${r.user_id}/decide`, {
                              method: "POST",
                              body: JSON.stringify({ decision: "suspended" }),
                            });
                          }, "Recruiter suspended.")
                        }
                        className="rounded-lg border border-red-200 px-3 py-1 text-xs font-medium text-red-700"
                      >
                        Suspend
                      </button>
                    )}
                  </div>
                </article>
              ))}
            </div>
          ) : null}

          {tab === "disputes" ? (
            <div className="space-y-3">
              {disputes.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-600">
                  No disputes opened.
                </p>
              ) : (
                disputes.map((d) => (
                  <article key={d.id} className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4">
                    <div className="flex items-center justify-between">
                      <p className="text-sm font-semibold text-obsidian">
                        {d.opened_by_display_name} · {d.duration_minutes} min ({d.session_mode})
                      </p>
                      <StatusPill status={d.status === "resolved" ? "verified" : "revoked"} label={d.status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-700">{d.reason}</p>
                    {d.status !== "resolved" ? (
                      <div className="mt-3 flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            void act(async () => {
                              await apiFetch(`/admin/disputes/${d.id}/resolve`, {
                                method: "POST",
                                body: JSON.stringify({
                                  resolution_type: d.session_mode === "credits" ? "refund_learner" : "direct_exchange_closed",
                                }),
                              });
                            }, "Dispute resolved.")
                          }
                          className="rounded-full bg-obsidian px-3.5 py-1 text-xs font-semibold text-white transition-all duration-200 hover:bg-obsidian-soft"
                        >
                          {d.session_mode === "credits" ? "Refund learner" : "Close exchange"}
                        </button>
                        {d.session_mode === "credits" ? (
                          <button
                            type="button"
                            onClick={() =>
                              void act(async () => {
                                await apiFetch(`/admin/disputes/${d.id}/resolve`, {
                                  method: "POST",
                                  body: JSON.stringify({ resolution_type: "pay_educator" }),
                                });
                              }, "Paid educator and resolved dispute.")
                            }
                            className="rounded-xl border border-slate-300 px-3 py-1 text-xs font-medium text-slate-700"
                          >
                            Pay educator
                          </button>
                        ) : null}
                      </div>
                    ) : null}
                  </article>
                ))
              )}
            </div>
          ) : null}

          {tab === "credentials" ? (
            <div className="space-y-3">
              {credentials.map((c) => (
                <article key={c.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4">
                  <div>
                    <p className="text-sm font-semibold text-obsidian">
                      {c.skill_name} — {c.holder_display_name}
                    </p>
                    <p className="font-mono text-xs text-slate-500">{c.public_token}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusPill status={c.status === "active" ? "verified" : "revoked"} label={c.status} />
                    {c.status === "active" ? (
                      <button
                        type="button"
                        onClick={() =>
                          void act(async () => {
                            await apiFetch(`/admin/credentials/${c.id}/revoke`, {
                              method: "POST",
                              body: JSON.stringify({ reason_code: "ADMIN_REVOCATION" }),
                            });
                          }, "Credential revoked immediately.")
                        }
                        className="rounded-lg border border-red-200 px-3 py-1 text-xs font-medium text-red-700"
                      >
                        Revoke
                      </button>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
          ) : null}

          {tab === "scoring" ? (
            <div className="space-y-3">
              {configs.map((cfg) => (
                <article key={cfg.id} className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4 text-sm">
                  <div className="flex items-center justify-between">
                    <h2 className="font-semibold text-obsidian">Config Version v{cfg.version_number}</h2>
                    <StatusPill status={cfg.is_active ? "verified" : "unverified"} label={cfg.is_active ? "Active" : "Archived"} />
                  </div>
                  <p className="mt-2 font-mono text-xs text-slate-700">
                    Practical {cfg.practical_assessment_weight}% · Project {cfg.project_quality_weight}% ·
                    Defence {cfg.project_defence_weight}% · Contribution {cfg.individual_contribution_weight}% ·
                    Mentor {cfg.mentor_evaluation_weight}%
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Min verified coverage: {cfg.min_verified_coverage_pct}% · Min teaching score: {cfg.min_teaching_score}
                  </p>
                </article>
              ))}
            </div>
          ) : null}

          {tab === "audit" ? (
            <div
              className="overflow-x-auto rounded-2xl border border-slate-200/90 bg-white transition-all duration-200"
              tabIndex={0}
              role="region"
              aria-label="Audit log"
            >
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <caption className="sr-only">Immutable audit log entries</caption>
                <thead className="bg-subtle text-left font-medium text-slate-600">
                  <tr>
                    <th scope="col" className="px-4 py-2.5">Timestamp (UTC)</th>
                    <th scope="col" className="px-4 py-2.5">Action</th>
                    <th scope="col" className="px-4 py-2.5">Entity</th>
                    <th scope="col" className="px-4 py-2.5">Role</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {audits.map((a) => (
                    <tr key={a.id}>
                      <td className="whitespace-nowrap px-4 py-2 font-mono text-slate-500">
                        {a.created_at.replace("T", " ").slice(0, 19)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-2 font-mono text-obsidian">{a.action}</td>
                      <td className="px-4 py-2 text-slate-600">{a.entity_type}</td>
                      <td className="px-4 py-2 text-slate-600">{a.actor_role_snapshot || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      )}
    </AppShell>
  );
}

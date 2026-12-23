"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Download, FileUp, Loader2, MailCheck, ShieldCheck } from "lucide-react";

import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

export interface IdentityReviewItem {
  id: string;
  evidence_type: "college_email" | "institutional_document";
  college_email: string | null;
  college_email_confirmed_at: string | null;
  document_original_name: string | null;
  document_mime_type: string | null;
  document_size_bytes: number | null;
  document_sha256: string | null;
  document_available: boolean;
  document_deleted_at: string | null;
  status: "pending" | "approved" | "rejected";
  decision_notes: string | null;
  decided_at: string | null;
  retention_delete_after: string | null;
  created_at: string;
}

function statusPillProps(status: IdentityReviewItem["status"]) {
  if (status === "approved") return { status: "verified" as const, label: "Approved" };
  if (status === "rejected") return { status: "revoked" as const, label: "Rejected" };
  return { status: "pending" as const, label: "Pending review" };
}

function formatBytes(bytes: number | null): string {
  if (!bytes) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function IdentityReviewSection({
  emailVerified,
  onStatusChanged,
}: {
  emailVerified: boolean;
  onStatusChanged: () => Promise<void>;
}) {
  const [reviews, setReviews] = useState<IdentityReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [mode, setMode] = useState<"college_email" | "document">("college_email");
  const [collegeEmail, setCollegeEmail] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const loadReviews = useCallback(async () => {
    setLoadError(null);
    try {
      const items = await apiFetch<IdentityReviewItem[]>("/identity/reviews/me");
      setReviews(items);
    } catch (err) {
      setLoadError(
        err instanceof ApiClientError ? err.message : "Could not load identity review history."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadReviews();
  }, [loadReviews]);

  const hasApproved = reviews.some((r) => r.status === "approved");
  const hasPending = reviews.some((r) => r.status === "pending");
  const canSubmit = emailVerified && !hasApproved && !hasPending;

  const handleCollegeSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setActionError(null);
    setActionMsg(null);
    setSubmitting(true);
    try {
      await apiFetch<IdentityReviewItem>("/identity/college-email", {
        method: "POST",
        body: JSON.stringify({ college_email: collegeEmail }),
      });
      setCollegeEmail("");
      setActionMsg(
        "College email submitted. Check the backend console for the confirmation link. An administrator will review it manually."
      );
      await loadReviews();
      await onStatusChanged();
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Submission failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDocumentSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) {
      setActionError("Select a PDF, PNG, JPG, or JPEG file first.");
      return;
    }
    setActionError(null);
    setActionMsg(null);
    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      await apiFetch<IdentityReviewItem>("/identity/document", {
        method: "POST",
        body: formData,
      });
      setFile(null);
      setActionMsg(
        "Institutional document uploaded privately and queued for manual administrator review."
      );
      await loadReviews();
      await onStatusChanged();
    } catch (err) {
      setActionError(err instanceof ApiClientError ? err.message : "Upload failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section
      id="identity"
      className="space-y-5 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="flex items-center gap-2 text-base font-semibold text-obsidian">
            <ShieldCheck className="h-5 w-5 text-skybrand-mid" aria-hidden="true" />
            <span>Identity Review (ProofChain)</span>
          </h2>
          <p className="mt-1 text-xs text-slate-600">
            Separate from account email verification and skill verification. Identity documents are
            stored privately, never shown on public profiles or to recruiters, and are deleted{" "}
            <strong className="font-semibold text-slate-800">90 days</strong> after the review
            decision.
          </p>
        </div>
      </div>

      {actionMsg ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-sm text-emerald-900"
          role="status"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{actionMsg}</span>
        </div>
      ) : null}

      {actionError ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{actionError}</span>
        </div>
      ) : null}

      {!emailVerified ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          Verify your primary account email first before submitting identity evidence.
        </div>
      ) : null}

      {canSubmit ? (
        <div className="space-y-4 rounded-lg border border-slate-200 bg-subtle p-4">
          <div className="flex flex-wrap gap-2" role="tablist" aria-label="Identity evidence type">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "college_email"}
              onClick={() => {
                setMode("college_email");
                setActionError(null);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
                mode === "college_email"
                  ? "border-obsidian bg-obsidian text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              <MailCheck className="h-3.5 w-3.5" aria-hidden="true" />
              <span>College email</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "document"}
              onClick={() => {
                setMode("document");
                setActionError(null);
              }}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium ${
                mode === "document"
                  ? "border-obsidian bg-obsidian text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-100"
              }`}
            >
              <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Institutional document</span>
            </button>
          </div>

          {mode === "college_email" ? (
            <form onSubmit={handleCollegeSubmit} className="space-y-3">
              <div>
                <label
                  htmlFor="college_email"
                  className="block text-sm font-medium text-slate-700"
                >
                  College / university email
                </label>
                <input
                  id="college_email"
                  type="email"
                  required
                  placeholder="you@university.edu"
                  value={collegeEmail}
                  onChange={(e) => setCollegeEmail(e.target.value)}
                  className="mt-1 block w-full max-w-md rounded-full border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
                />
                <p className="mt-1 text-xs text-slate-600">
                  Accepted pilot domains include <code>.edu</code>, <code>.ac.in</code>,{" "}
                  <code>.edu.in</code>, and <code>.ac.uk</code>. Confirming the email still goes to
                  manual admin review.
                </p>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
                <span>Submit college email</span>
              </button>
            </form>
          ) : (
            <form onSubmit={handleDocumentSubmit} className="space-y-3">
              <div>
                <label htmlFor="identity_doc" className="block text-sm font-medium text-slate-700">
                  Private institutional document
                </label>
                <input
                  id="identity_doc"
                  type="file"
                  required
                  accept=".pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg"
                  onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  className="mt-1 block w-full max-w-md text-sm text-slate-700 file:mr-3 file:rounded-lg file:border file:border-slate-300 file:bg-white file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-subtle"
                />
                <p className="mt-1 text-xs text-slate-600">
                  Allowed: PDF, PNG, JPG, JPEG (max 10 MB, content signature validated server-side).
                  Deleted 90 days after decision.
                </p>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
              >
                {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
                <span>Upload for manual review</span>
              </button>
            </form>
          )}
        </div>
      ) : null}

      <div className="space-y-2">
        <h3 className="text-sm font-semibold text-obsidian">Submission history</h3>
        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading identity reviews...
          </p>
        ) : loadError ? (
          <div
            className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{loadError}</span>
          </div>
        ) : reviews.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-slate-300 px-4 py-5 text-sm text-slate-600">
            No identity review submitted yet. Submit a college email or institutional document above
            when you are ready to request public credentials, teach on SkillBarter, or apply to jobs.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <caption className="sr-only">Identity review submission history</caption>
              <thead className="bg-subtle text-left text-xs font-medium text-slate-600">
                <tr>
                  <th scope="col" className="px-4 py-2.5">Type</th>
                  <th scope="col" className="px-4 py-2.5">Evidence</th>
                  <th scope="col" className="px-4 py-2.5">Status</th>
                  <th scope="col" className="px-4 py-2.5">Notes / Retention</th>
                  <th scope="col" className="px-4 py-2.5">File</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {reviews.map((item) => {
                  const pill = statusPillProps(item.status);
                  return (
                    <tr key={item.id}>
                      <td className="whitespace-nowrap px-4 py-3 text-xs font-medium text-slate-700">
                        {item.evidence_type === "college_email"
                          ? "College email"
                          : "Institutional doc"}
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-700">
                        {item.evidence_type === "college_email" ? (
                          <div>
                            <p className="font-mono text-obsidian">{item.college_email}</p>
                            <p className="mt-0.5 text-slate-500">
                              {item.college_email_confirmed_at
                                ? "Ownership confirmed"
                                : "Awaiting email confirmation"}
                            </p>
                          </div>
                        ) : (
                          <div>
                            <p className="font-medium text-obsidian">
                              {item.document_original_name}
                            </p>
                            <p className="mt-0.5 text-slate-500">
                              {formatBytes(item.document_size_bytes)}
                              {item.document_sha256
                                ? ` · SHA-256 ${item.document_sha256.slice(0, 12)}…`
                                : ""}
                            </p>
                          </div>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3">
                        <StatusPill status={pill.status} label={pill.label} />
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-600">
                        {item.decision_notes ? <p>{item.decision_notes}</p> : <p>—</p>}
                        {item.document_deleted_at ? (
                          <p className="mt-1 text-slate-500">
                            Document purged on {item.document_deleted_at.slice(0, 10)}
                          </p>
                        ) : item.retention_delete_after ? (
                          <p className="mt-1 text-slate-500">
                            Scheduled deletion after {item.retention_delete_after.slice(0, 10)}
                          </p>
                        ) : null}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3 text-xs">
                        {item.document_available ? (
                          <a
                            href={`/api/v1/identity/reviews/${item.id}/document`}
                            className="inline-flex items-center gap-1 font-medium text-skybrand-deep hover:underline"
                          >
                            <Download className="h-3.5 w-3.5" aria-hidden="true" />
                            <span>Download</span>
                          </a>
                        ) : (
                          <span className="text-slate-400">
                            {item.document_deleted_at ? "Purged" : "—"}
                          </span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}

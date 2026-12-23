"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Copy,
  Download,
  FileUp,
  Loader2,
  Send,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { HashDisclaimer } from "@/components/HashDisclaimer";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface Skill {
  id: string;
  slug: string;
  name: string;
}

interface EvidenceVersion {
  id: string;
  version_number: number;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  change_note: string | null;
  created_at: string;
}

interface ProjectDetail {
  id: string;
  title: string;
  description: string;
  individual_contribution: string;
  repo_url: string | null;
  demo_url: string | null;
  status: "draft" | "submitted" | "under_review" | "revision_requested" | "approved" | "rejected";
  latest_version_number: number;
  skills: Skill[];
  evidence_versions: EvidenceVersion[];
  assignment: {
    mentor_display_name: string;
    status: string;
  } | null;
}

interface IntegrityResult {
  version_id: string;
  matches: boolean;
  file_missing: boolean;
  expected_sha256: string;
  computed_sha256: string | null;
  checked_at: string;
}

function fmtSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function statusPillProps(status: ProjectDetail["status"]) {
  if (status === "approved") return { status: "verified" as const, label: "Approved" };
  if (status === "rejected") return { status: "revoked" as const, label: "Rejected" };
  if (status === "submitted" || status === "under_review" || status === "revision_requested") {
    return { status: "pending" as const, label: status.replace("_", " ") };
  }
  return { status: "unverified" as const, label: "Draft" };
}

export default function ProjectDetailPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;

  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [file, setFile] = useState<File | null>(null);
  const [changeNote, setChangeNote] = useState("");
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [integrityById, setIntegrityById] = useState<Record<string, IntegrityResult>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const loadProject = useCallback(async () => {
    setError(null);
    try {
      const data = await apiFetch<ProjectDetail>(`/projects/${projectId}`);
      setProject(data);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not load project.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void loadProject();
  }, [loadProject]);

  const editable =
    project?.status === "draft" || project?.status === "revision_requested";

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError("Choose a file to upload first.");
      return;
    }
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (changeNote.trim()) {
        fd.append("change_note", changeNote.trim());
      }
      const version = await apiFetch<EvidenceVersion>(`/projects/${projectId}/evidence`, {
        method: "POST",
        body: fd,
      });
      setFile(null);
      setChangeNote("");
      setNotice(
        `Uploaded immutable evidence v${version.version_number} (SHA-256 recorded). Prior versions remain unchanged.`
      );
      await loadProject();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Evidence upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleVerify = async (versionId: string) => {
    setVerifyingId(versionId);
    setError(null);
    try {
      const res = await apiFetch<IntegrityResult>(`/evidence/${versionId}/verify-integrity`, {
        method: "POST",
      });
      setIntegrityById((prev) => ({ ...prev, [versionId]: res }));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Integrity check failed.");
    } finally {
      setVerifyingId(null);
    }
  };

  const handleSubmitForReview = async () => {
    setError(null);
    setNotice(null);
    setSubmitting(true);
    try {
      const updated = await apiFetch<ProjectDetail>(`/projects/${projectId}/submit`, {
        method: "POST",
      });
      setProject(updated);
      setNotice(
        updated.assignment
          ? `Project submitted and assigned to ${updated.assignment.mentor_display_name} for mentor review.`
          : "Project submitted for mentor review."
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not submit project.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopyHash = async (versionId: string, hash: string) => {
    try {
      await navigator.clipboard.writeText(hash);
      setCopiedId(versionId);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      // Clipboard may be blocked in restricted browser contexts.
    }
  };

  return (
    <AppShell title={project ? project.title : "Project Detail"}>
      <div className="space-y-6">
        <Link
          href="/projects"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to projects</span>
        </Link>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading project details...
          </p>
        ) : !project ? (
          <div
            className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error || "Project not found."}</span>
          </div>
        ) : (
          <>
            {notice ? (
              <div
                className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900"
                role="status"
              >
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{notice}</span>
              </div>
            ) : null}

            {error ? (
              <div
                className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900"
                role="alert"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <span>{error}</span>
              </div>
            ) : null}

            <section className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold text-obsidian">{project.title}</h2>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {project.skills.map((skill) => (
                      <span
                        key={skill.id}
                        className="rounded-full bg-skybrand-soft px-2.5 py-0.5 text-xs font-semibold text-skybrand-deep"
                      >
                        {skill.name}
                      </span>
                    ))}
                  </div>
                </div>
                <StatusPill {...statusPillProps(project.status)} />
              </div>

              <div className="mt-5 grid grid-cols-1 gap-5 md:grid-cols-2">
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Description
                  </h3>
                  <p className="mt-1.5 whitespace-pre-line text-sm text-slate-700">
                    {project.description}
                  </p>
                </div>
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Individual Contribution
                  </h3>
                  <p className="mt-1.5 whitespace-pre-line text-sm text-slate-700">
                    {project.individual_contribution}
                  </p>
                </div>
              </div>

              {project.assignment ? (
                <p className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-600">
                  Assigned mentor:{" "}
                  <strong className="font-semibold text-obsidian">
                    {project.assignment.mentor_display_name}
                  </strong>{" "}
                  ({project.assignment.status})
                </p>
              ) : null}

              {editable ? (
                <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
                  <p className="text-xs text-slate-600">
                    Upload at least one evidence version before submitting for mentor review.
                  </p>
                  <button
                    type="button"
                    disabled={submitting || project.evidence_versions.length === 0}
                    onClick={() => void handleSubmitForReview()}
                    className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-50"
                  >
                    {submitting ? (
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                    ) : (
                      <Send className="h-4 w-4" aria-hidden="true" />
                    )}
                    <span>Submit for mentor review</span>
                  </button>
                </div>
              ) : null}
            </section>

            <section className="space-y-4 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6">
              <div>
                <h2 className="text-base font-semibold text-obsidian">
                  Immutable Evidence Versions (ProofChain)
                </h2>
                <p className="mt-0.5 text-xs text-slate-600">
                  Every upload creates a new immutable version stored privately outside the web
                  root. Existing versions cannot be edited or deleted.
                </p>
              </div>

              <HashDisclaimer />

              {editable ? (
                <form
                  onSubmit={handleUpload}
                  className="space-y-3 rounded-lg border border-slate-200 bg-subtle p-4"
                >
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div>
                      <label
                        htmlFor="evidence-file"
                        className="block text-xs font-medium text-slate-700"
                      >
                        Evidence file (max 20 MB)
                      </label>
                      <input
                        id="evidence-file"
                        type="file"
                        required
                        accept=".pdf,.png,.jpg,.jpeg,.webp,.txt,.md,.csv,.json,.zip"
                        onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                        className="mt-1 block w-full text-sm text-slate-700 file:mr-3 file:rounded-lg file:border file:border-slate-300 file:bg-white file:px-3 file:py-1.5 file:text-xs file:font-medium file:text-slate-700 hover:file:bg-subtle"
                      />
                    </div>
                    <div>
                      <label
                        htmlFor="change-note"
                        className="block text-xs font-medium text-slate-700"
                      >
                        Change note (optional)
                      </label>
                      <input
                        id="change-note"
                        type="text"
                        maxLength={500}
                        placeholder="e.g. Initial architecture report + screenshots"
                        value={changeNote}
                        onChange={(e) => setChangeNote(e.target.value)}
                        className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-1.5 text-sm"
                      />
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs text-slate-500">
                      Allow-listed: PDF, PNG, JPG, JPEG, WebP, TXT, MD, CSV, JSON, ZIP (magic-byte
                      checked).
                    </span>
                    <button
                      type="submit"
                      disabled={uploading}
                      className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-4 py-2 text-xs font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
                    >
                      {uploading ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      ) : (
                        <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      <span>Upload new version</span>
                    </button>
                  </div>
                </form>
              ) : null}

              {project.evidence_versions.length === 0 ? (
                <p className="rounded-2xl border border-dashed border-slate-300 px-4 py-6 text-center text-sm text-slate-600">
                  No evidence uploaded yet. Upload your first file above to record v1 and its
                  SHA-256 hash.
                </p>
              ) : (
                <div className="space-y-3">
                  {project.evidence_versions.map((ev) => {
                    const check = integrityById[ev.id];
                    return (
                      <article
                        key={ev.id}
                        className="rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-4"
                      >
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
                                v{ev.version_number}
                              </span>
                              <h3 className="text-sm font-semibold text-obsidian">
                                {ev.original_filename}
                              </h3>
                            </div>
                            <p className="mt-1 text-xs text-slate-600">
                              {fmtSize(ev.file_size_bytes)} · {ev.mime_type} ·{" "}
                              {ev.created_at.replace("T", " ").slice(0, 19)} UTC
                            </p>
                            {ev.change_note ? (
                              <p className="mt-1 text-xs text-slate-700">{ev.change_note}</p>
                            ) : null}
                          </div>

                          <div className="flex flex-wrap items-center gap-2">
                            <button
                              type="button"
                              disabled={verifyingId === ev.id}
                              onClick={() => void handleVerify(ev.id)}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-subtle disabled:opacity-60"
                            >
                              {verifyingId === ev.id ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                              ) : (
                                <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                              )}
                              <span>Verify integrity</span>
                            </button>
                            <a
                              href={`/api/v1/evidence/${ev.id}/download`}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-skybrand-deep hover:bg-subtle"
                            >
                              <Download className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>Download</span>
                            </a>
                          </div>
                        </div>

                        <div className="mt-3 flex flex-wrap items-center gap-2 rounded bg-subtle px-3 py-2 font-mono text-xs text-slate-700">
                          <span className="font-semibold text-slate-500">SHA-256:</span>
                          <span className="break-all">{ev.sha256_hash}</span>
                          <button
                            type="button"
                            onClick={() => void handleCopyHash(ev.id, ev.sha256_hash)}
                            className="ml-auto inline-flex items-center gap-1 font-sans text-xs font-medium text-skybrand-deep hover:underline"
                          >
                            <Copy className="h-3 w-3" aria-hidden="true" />
                            <span>{copiedId === ev.id ? "Copied" : "Copy"}</span>
                          </button>
                        </div>

                        {check ? (
                          <div
                            className={`mt-2.5 flex items-start gap-2 rounded-lg border px-3 py-2 text-xs ${
                              check.matches
                                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                                : "border-red-200 bg-red-50 text-red-900"
                            }`}
                            role="status"
                          >
                            {check.matches ? (
                              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                            ) : (
                              <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                            )}
                            <div>
                              <p className="font-semibold">
                                {check.matches
                                  ? "Integrity verified: stored bytes match recorded SHA-256."
                                  : check.file_missing
                                    ? "Integrity failed: stored evidence file is missing."
                                    : "Integrity mismatch detected: file bytes differ from recorded SHA-256!"}
                              </p>
                              {!check.matches && check.computed_sha256 ? (
                                <p className="mt-0.5 break-all font-mono">
                                  Computed: {check.computed_sha256}
                                </p>
                              ) : null}
                            </div>
                          </div>
                        ) : null}
                      </article>
                    );
                  })}
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}

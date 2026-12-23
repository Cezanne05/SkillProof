"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, ShieldAlert } from "lucide-react";

import { BrandMark } from "@/components/BrandMark";
import { CompetencyReadout } from "@/components/CompetencyReadout";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface PublicCredential {
  public_token: string;
  status: "active" | "revoked";
  signature_algorithm: string;
  signature_valid: boolean;
  issuer: string;
  holder_display_name: string;
  skill_name: string;
  score: number | null;
  coverage_pct: number;
  verification_status: "verified" | "unverified";
  scoring_config_version: number;
  issued_at: string;
  revoked_at: string | null;
  revocation_reason_code: string | null;
}

export default function PublicCredentialCheckPage() {
  const { token } = useParams<{ token: string }>();
  const [cred, setCred] = useState<PublicCredential | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<PublicCredential>(`/credentials/verify/${token}`)
      .then((res) => setCred(res))
      .catch((err) =>
        setError(err instanceof ApiClientError ? err.message : "Credential could not be verified.")
      )
      .finally(() => setLoading(false));
  }, [token]);

  return (
    <div className="min-h-screen bg-white p-2 sm:p-3 lg:p-4">
      <div className="hero-sky relative overflow-hidden rounded-[28px] px-5 pb-28 pt-5 sm:px-8">
        <div aria-hidden="true" className="cloud-puff -bottom-24 left-[15%] h-64 w-96 animate-cloud-drift" />
        <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-[#043e73]/25" />
        <header className="relative z-10 mx-auto flex max-w-4xl items-center justify-between">
          <Link href="/" className="inline-flex items-center gap-2.5 text-white">
            <BrandMark variant="light" className="h-7 w-7" />
            <span className="text-base font-semibold tracking-tight">SkillProof</span>
          </Link>
          <span className="rounded-full bg-obsidian/55 px-3.5 py-1 text-xs font-medium text-white backdrop-blur-sm">
            Public Credential Check
          </span>
        </header>
      </div>

      <main id="main-content" className="relative z-10 mx-auto -mt-20 w-full max-w-2xl px-2 pb-16">
        {loading ? (
          <div className="rounded-[26px] border border-slate-200 bg-white p-10 text-center text-sm text-slate-700 shadow-sm" aria-busy="true">
            Verifying credential signature...
          </div>
        ) : error || !cred ? (
          <div
            className="flex items-start gap-3 rounded-[26px] border border-red-200 bg-red-50 p-6 text-sm text-red-900 shadow-sm"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
            <div>
              <h1 className="font-semibold">Credential not found</h1>
              <p className="mt-1">{error || "No credential matches that public token."}</p>
            </div>
          </div>
        ) : (
          <div className="animate-scale-in space-y-5 rounded-[28px] border border-slate-200/90 bg-white p-6 shadow-[0_24px_60px_-28px_rgba(6,86,155,0.28)] sm:p-8">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-skybrand-deep">
                  Issued by {cred.issuer}
                </p>
                <h1 className="mt-1 text-2xl font-semibold tracking-tight text-obsidian sm:text-3xl">
                  {cred.skill_name} Credential
                </h1>
                <p className="mt-1 text-sm text-slate-700">
                  Holder alias: <strong className="text-obsidian">{cred.holder_display_name}</strong>
                </p>
              </div>
              <StatusPill
                status={cred.status === "active" ? "verified" : "revoked"}
                label={cred.status === "active" ? "Active" : "Revoked"}
              />
            </div>

            {cred.status === "revoked" ? (
              <div
                className="flex items-start gap-2.5 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900"
                role="alert"
              >
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0" aria-hidden="true" />
                <div>
                  <p className="font-semibold">This credential has been revoked.</p>
                  <p className="mt-0.5 text-xs">
                    Reason code: <span className="font-mono">{cred.revocation_reason_code}</span>
                    {cred.revoked_at ? ` · Revoked on ${cred.revoked_at.slice(0, 10)}` : ""}
                  </p>
                </div>
              </div>
            ) : null}

            <CompetencyReadout
              skillName={cred.skill_name}
              score={cred.score}
              coveragePct={cred.coverage_pct}
              verificationStatus={cred.verification_status}
              requirementNote={`Scoring config v${cred.scoring_config_version} · Issued ${cred.issued_at.slice(0, 10)}`}
            />

            <div
              className={`flex items-center gap-2.5 rounded-2xl px-4 py-3.5 text-sm font-medium ${
                cred.signature_valid
                  ? "bg-obsidian text-white"
                  : "border border-red-200 bg-red-50 text-red-900"
              }`}
              role="status"
            >
              {cred.signature_valid ? (
                <CheckCircle2 className="h-4 w-4 shrink-0 text-limeaccent" aria-hidden="true" />
              ) : (
                <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
              )}
              <span>
                {cred.signature_algorithm} cryptographic signature:{" "}
                <strong className={cred.signature_valid ? "text-limeaccent" : ""}>
                  {cred.signature_valid ? "VALID" : "INVALID"}
                </strong>
              </span>
            </div>

            <p className="rounded-xl bg-subtle px-3.5 py-2 font-mono text-xs text-slate-700">
              Token: {cred.public_token}
            </p>

            <p className="border-t border-slate-100 pt-4 text-xs text-slate-600">
              Privacy protection: No email address, legal name verification documents, raw project
              files, or internal mentor feedback are displayed on this public page.
            </p>
          </div>
        )}
      </main>
    </div>
  );
}

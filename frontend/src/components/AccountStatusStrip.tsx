import Link from "next/link";

import type { VerificationStatuses } from "@/components/AuthProvider";
import { StatusPill } from "@/components/StatusPill";

interface AccountStatusStripProps {
  statuses: VerificationStatuses;
}

const IDENTITY_LABEL_MAP: Record<
  VerificationStatuses["identity_review_status"],
  { pill: "verified" | "pending" | "unverified" | "revoked"; text: string }
> = {
  approved: { pill: "verified", text: "Approved" },
  pending: { pill: "pending", text: "Pending review" },
  not_submitted: { pill: "unverified", text: "Not submitted" },
  rejected: { pill: "revoked", text: "Rejected" },
};

/**
 * Displays account ownership, identity review, and skill verification
 * strictly as three separate statuses per docs/DESIGN.md.
 */
export function AccountStatusStrip({ statuses }: AccountStatusStripProps) {
  const idDisplay = IDENTITY_LABEL_MAP[statuses.identity_review_status];

  return (
    <section
      aria-label="Account verification statuses"
      className="grid grid-cols-1 gap-3 sm:grid-cols-3"
    >
      <div className="sp-card sp-card-hover flex flex-col gap-2 p-4">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          1. Account Ownership
        </span>
        <div>
          <StatusPill
            status={statuses.email_verified ? "verified" : "pending"}
            label={statuses.email_verified ? "Email verified" : "Email unverified"}
          />
        </div>
      </div>

      <div className="sp-card sp-card-hover flex flex-col gap-2 p-4">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          2. Identity Review
        </span>
        <div className="flex flex-wrap items-center gap-2">
          <StatusPill status={idDisplay.pill} label={idDisplay.text} />
          <Link
            href="/profile#identity"
            className="text-xs font-semibold text-skybrand-deep hover:underline"
          >
            Manage
          </Link>
        </div>
      </div>

      <div className="sp-card sp-card-hover flex flex-col gap-2 p-4">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          3. Skill Verification
        </span>
        <div className="flex flex-wrap items-center gap-2">
          <StatusPill
            status={statuses.verified_skills_count > 0 ? "verified" : "unverified"}
            label={`${statuses.verified_skills_count} verified ${
              statuses.verified_skills_count === 1 ? "skill" : "skills"
            }`}
          />
          <Link
            href="/passport"
            className="text-xs font-semibold text-skybrand-deep hover:underline"
          >
            Passport
          </Link>
        </div>
      </div>
    </section>
  );
}

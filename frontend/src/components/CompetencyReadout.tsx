import { StatusPill, type VerificationStatus } from "@/components/StatusPill";

export interface CompetencyReadoutProps {
  skillName: string;
  score: number | null;
  coveragePct: number;
  verificationStatus: Extract<VerificationStatus, "verified" | "unverified">;
  requirementNote?: string;
}

/**
 * Always renders score, coverage, and verification status as three distinct
 * attributes per docs/DESIGN.md. Missing components are never shown as 0.
 */
export function CompetencyReadout({
  skillName,
  score,
  coveragePct,
  verificationStatus,
  requirementNote,
}: CompetencyReadoutProps) {
  const boundedCoverage = Math.max(0, Math.min(100, Math.round(coveragePct)));

  return (
    <div className="sp-card sp-card-hover p-5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold tracking-tight text-obsidian">{skillName}</h3>
          {requirementNote ? (
            <p className="mt-0.5 text-xs text-slate-700">{requirementNote}</p>
          ) : null}
        </div>
        <StatusPill status={verificationStatus} />
      </div>

      <dl className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-3">
        <div>
          <dt className="text-xs font-medium text-slate-600">Score</dt>
          <dd className="mt-1 text-lg font-semibold tabular-nums text-obsidian">
            {score === null ? (
              <span className="text-sm font-semibold text-slate-700">Unverified</span>
            ) : (
              <span>
                {Math.round(score)} / 100
                {verificationStatus === "unverified" ? (
                  <span className="ml-1.5 text-xs font-medium text-amber-900">
                    (provisional)
                  </span>
                ) : null}
              </span>
            )}
          </dd>
        </div>

        <div>
          <dt className="text-xs font-medium text-slate-600">Coverage</dt>
          <dd className="mt-2">
            <div className="flex items-center gap-2">
              <div
                className="h-2 flex-1 overflow-hidden rounded-full bg-subtle"
                role="progressbar"
                aria-label={`${skillName} evidence coverage`}
                aria-valuenow={boundedCoverage}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className={`h-full rounded-full transition-all duration-700 ease-out ${
                    verificationStatus === "verified"
                      ? "bg-gradient-to-r from-skybrand-deep to-skybrand-bright"
                      : "bg-slate-400"
                  }`}
                  style={{ width: `${boundedCoverage}%` }}
                />
              </div>
              <span className="text-sm font-semibold tabular-nums text-obsidian">
                {boundedCoverage}%
              </span>
            </div>
          </dd>
        </div>

        <div>
          <dt className="text-xs font-medium text-slate-600">Status</dt>
          <dd className="mt-1 text-sm font-medium text-obsidian">
            {verificationStatus === "verified" ? "Meets rule (>=55%)" : "Not yet verified"}
          </dd>
        </div>
      </dl>
    </div>
  );
}

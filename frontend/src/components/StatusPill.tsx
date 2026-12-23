import { CheckCircle2, Clock, MinusCircle, ShieldAlert } from "lucide-react";

export type VerificationStatus = "verified" | "unverified" | "pending" | "revoked";

interface StatusPillProps {
  status: VerificationStatus;
  label?: string;
}

const STYLE_MAP: Record<
  VerificationStatus,
  { className: string; defaultLabel: string; Icon: typeof CheckCircle2 }
> = {
  verified: {
    className: "bg-emerald-50 text-emerald-900 border-emerald-200",
    defaultLabel: "Verified",
    Icon: CheckCircle2,
  },
  unverified: {
    className: "bg-subtle text-slate-800 border-slate-200",
    defaultLabel: "Unverified",
    Icon: MinusCircle,
  },
  pending: {
    className: "bg-amber-50 text-amber-900 border-amber-200",
    defaultLabel: "Pending review",
    Icon: Clock,
  },
  revoked: {
    className: "bg-red-50 text-red-900 border-red-200",
    defaultLabel: "Revoked",
    Icon: ShieldAlert,
  },
};

export function StatusPill({ status, label }: StatusPillProps) {
  const { className, defaultLabel, Icon } = STYLE_MAP[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap transition-colors duration-200 ${className}`}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{label ?? defaultLabel}</span>
    </span>
  );
}

import { Info } from "lucide-react";

export function HashDisclaimer() {
  return (
    <div
      className="flex items-start gap-2.5 rounded-2xl border border-skybrand-bright/25 bg-skybrand-soft/80 px-4 py-3 text-xs text-slate-800"
      role="note"
    >
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-skybrand-deep" aria-hidden="true" />
      <p>
        SHA-256 hash detects file changes after upload and does{" "}
        <strong className="font-semibold text-obsidian">not</strong> prove authorship.
      </p>
    </div>
  );
}

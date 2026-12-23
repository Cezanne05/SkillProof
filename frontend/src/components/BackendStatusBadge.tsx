"use client";

import { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { apiFetch, type ReadinessResponse } from "@/lib/api";

type State =
  | { kind: "loading" }
  | { kind: "ready"; data: ReadinessResponse }
  | { kind: "degraded"; message: string };

export function BackendStatusBadge({ tone = "light" }: { tone?: "light" | "hero" }) {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let active = true;
    apiFetch<ReadinessResponse>("/ready")
      .then((data) => {
        if (!active) return;
        setState({ kind: "ready", data });
      })
      .catch(() => {
        if (!active) return;
        setState({
          kind: "degraded",
          message: "API unreachable — start Docker Compose backend.",
        });
      });
    return () => {
      active = false;
    };
  }, []);

  const isHero = tone === "hero";

  if (state.kind === "loading") {
    return (
      <div
        className={`inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-medium backdrop-blur-md transition-all ${
          isHero
            ? "border-white/25 bg-obsidian/70 text-white"
            : "border-slate-200 bg-white text-slate-700"
        }`}
        aria-live="polite"
      >
        <Loader2
          className={`h-3.5 w-3.5 animate-spin ${isHero ? "text-limeaccent" : "text-skybrand-mid"}`}
          aria-hidden="true"
        />
        <span>Checking backend readiness...</span>
      </div>
    );
  }

  if (state.kind === "degraded") {
    return (
      <div
        className={`inline-flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-medium backdrop-blur-md ${
          isHero
            ? "border-amber-300/60 bg-obsidian/80 text-amber-200"
            : "border-amber-200 bg-amber-50 text-amber-900"
        }`}
        role="status"
      >
        <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>{state.message}</span>
      </div>
    );
  }

  return (
    <div
      className={`inline-flex flex-wrap items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-medium backdrop-blur-md ${
        isHero
          ? "border-white/25 bg-obsidian/75 text-white"
          : "border-emerald-200 bg-emerald-50 text-emerald-900"
      }`}
      role="status"
    >
      <CheckCircle2
        className={`h-3.5 w-3.5 shrink-0 ${isHero ? "text-limeaccent" : "text-emerald-700"}`}
        aria-hidden="true"
      />
      <span>
        API {state.data.status} · DB {state.data.database.status} · Storage{" "}
        {state.data.storage.status} · Ollama {state.data.ollama.status}
      </span>
    </div>
  );
}

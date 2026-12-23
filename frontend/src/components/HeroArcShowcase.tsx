"use client";

import { useState } from "react";
import { Award, CheckCircle2, Lock, Plus, TrendingUp } from "lucide-react";

interface ArcCardItem {
  id: string;
  theme: "white" | "obsidian" | "sky" | "lime";
  eyebrow: string;
  title: string;
  metric: string;
  detail: string;
  bar?: number;
}

const ARC_CARDS: ArcCardItem[] = [
  {
    id: "react",
    theme: "white",
    eyebrow: "SkillProof Core",
    title: "React Verified",
    metric: "85 / 100",
    detail: "85% coverage · Meets 75",
    bar: 85,
  },
  {
    id: "sql",
    theme: "white",
    eyebrow: "Gap Action",
    title: "SQL Practice",
    metric: "45 / 100",
    detail: "70% coverage · Find educator",
    bar: 45,
  },
  {
    id: "match",
    theme: "white",
    eyebrow: "Advisory Match",
    title: "Full-Stack Role",
    metric: "61.6%",
    detail: "Never auto-rejects applicants",
    bar: 62,
  },
  {
    id: "proofchain",
    theme: "obsidian",
    eyebrow: "ProofChain",
    title: "Immutable v2 Evidence",
    metric: "SHA-256",
    detail: "Detects file changes, not authorship.",
  },
  {
    id: "skillbarter",
    theme: "sky",
    eyebrow: "SkillBarter",
    title: "Peer Time Credits",
    metric: "120 min",
    detail: "Atomic escrow · Dual confirm",
  },
  {
    id: "credential",
    theme: "lime",
    eyebrow: "Public Check",
    title: "Ed25519 Signed",
    metric: "Active",
    detail: "Zero private data exposed.",
  },
  {
    id: "rubric",
    theme: "white",
    eyebrow: "Rubric Config v1",
    title: "Weighted Evaluation",
    metric: "55%+",
    detail: "Min coverage + practical check",
    bar: 55,
  },
];

// Gentle curved panoramic transforms inspired by the reference 3D card ribbon
const DESKTOP_TRANSFORMS = [
  "translateZ(-70px) rotateY(28deg) translateY(8px) scale(0.9)",
  "translateZ(-32px) rotateY(18deg) translateY(2px) scale(0.95)",
  "translateZ(-6px) rotateY(9deg) translateY(-4px) scale(0.98)",
  "translateZ(18px) rotateY(0deg) translateY(-8px) scale(1.03)",
  "translateZ(-6px) rotateY(-9deg) translateY(-4px) scale(0.98)",
  "translateZ(-32px) rotateY(-18deg) translateY(2px) scale(0.95)",
  "translateZ(-70px) rotateY(-28deg) translateY(8px) scale(0.9)",
];

function cardSurface(theme: ArcCardItem["theme"]): string {
  switch (theme) {
    case "obsidian":
      return "bg-obsidian text-white border-white/15 shadow-[0_24px_48px_-20px_rgba(0,0,0,0.65)]";
    case "sky":
      return "bg-gradient-to-br from-[#28A0F4]/95 to-[#065CA8]/95 text-white border-white/30 backdrop-blur-md shadow-[0_24px_48px_-20px_rgba(4,77,140,0.55)]";
    case "lime":
      return "bg-limeaccent text-obsidian border-obsidian/10 shadow-[0_24px_48px_-20px_rgba(15,20,25,0.35)]";
    default:
      return "bg-white/95 text-obsidian border-white/80 backdrop-blur-md shadow-[0_24px_48px_-22px_rgba(4,77,140,0.45)]";
  }
}

export function HeroArcShowcase() {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  return (
    <div
      className="relative mx-auto mt-10 w-full max-w-[1120px] px-2 sm:mt-12"
      aria-label="Synthetic preview of SkillProof modules"
    >
      {/* Desktop curved 3D ribbon */}
      <div className="arc-stage hidden items-center justify-center py-6 lg:flex">
        <div className="flex items-center justify-center -space-x-2">
          {ARC_CARDS.map((card, idx) => {
            const isHovered = hoveredId === card.id;
            const baseTransform = DESKTOP_TRANSFORMS[idx] ?? "";
            const transform = isHovered
              ? "translateZ(52px) rotateY(0deg) translateY(-16px) scale(1.08)"
              : baseTransform;

            return (
              <div
                key={card.id}
                onMouseEnter={() => setHoveredId(card.id)}
                onMouseLeave={() => setHoveredId(null)}
                onFocus={() => setHoveredId(card.id)}
                onBlur={() => setHoveredId(null)}
                tabIndex={0}
                style={{
                  transform,
                  zIndex: isHovered ? 30 : 10 - Math.abs(idx - 3),
                }}
                className={`arc-card relative flex h-[176px] w-[160px] shrink-0 cursor-default flex-col justify-between rounded-2xl border p-4 text-left focus-visible:outline-2 focus-visible:outline-limeaccent ${cardSurface(
                  card.theme
                )}`}
              >
                <div className="flex items-center justify-between gap-1">
                  <span
                    className={`text-[10px] font-semibold uppercase tracking-wider ${
                      card.theme === "obsidian"
                        ? "text-limeaccent"
                        : card.theme === "sky"
                          ? "text-white/90"
                          : card.theme === "lime"
                            ? "text-obsidian/80"
                            : "text-skybrand-deep"
                    }`}
                  >
                    {card.eyebrow}
                  </span>
                  {card.theme === "obsidian" ? (
                    <Lock className="h-3.5 w-3.5 text-limeaccent" aria-hidden="true" />
                  ) : card.theme === "sky" ? (
                    <Plus className="h-3.5 w-3.5 text-white" aria-hidden="true" />
                  ) : card.theme === "lime" ? (
                    <Award className="h-3.5 w-3.5 text-obsidian" aria-hidden="true" />
                  ) : card.id === "match" ? (
                    <TrendingUp className="h-3.5 w-3.5 text-skybrand-mid" aria-hidden="true" />
                  ) : (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
                  )}
                </div>

                <div>
                  <p className="text-[11px] font-medium opacity-85">{card.title}</p>
                  <p className="mt-1 font-mono text-xl font-bold tracking-tight tabular-nums">
                    {card.metric}
                  </p>
                  {typeof card.bar === "number" ? (
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-skybrand-deep to-skybrand-bright animate-grow-width"
                        style={{ width: `${card.bar}%` }}
                      />
                    </div>
                  ) : null}
                </div>

                <p className="text-[10px] leading-snug opacity-85">{card.detail}</p>
              </div>
            );
          })}
        </div>
      </div>

      {/* Tablet / Mobile responsive clean horizontal grid (no overflow!) */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3 lg:hidden">
        {[ARC_CARDS[0], ARC_CARDS[3], ARC_CARDS[5]].map((card) => (
          <div
            key={card.id}
            className={`flex flex-col justify-between gap-3 rounded-2xl border p-4 text-left transition-transform duration-300 hover:-translate-y-1 ${cardSurface(
              card.theme
            )}`}
          >
            <div className="flex items-center justify-between">
              <span
                className={`text-[10px] font-semibold uppercase tracking-wider ${
                  card.theme === "obsidian"
                    ? "text-limeaccent"
                    : card.theme === "lime"
                      ? "text-obsidian/80"
                      : "text-skybrand-deep"
                }`}
              >
                {card.eyebrow}
              </span>
              {card.theme === "obsidian" ? (
                <Lock className="h-3.5 w-3.5 text-limeaccent" aria-hidden="true" />
              ) : card.theme === "lime" ? (
                <Award className="h-3.5 w-3.5 text-obsidian" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700" aria-hidden="true" />
              )}
            </div>
            <div>
              <p className="text-xs font-medium opacity-85">{card.title}</p>
              <p className="font-mono text-xl font-bold tabular-nums">{card.metric}</p>
            </div>
            <p className="text-[11px] opacity-85">{card.detail}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  Award,
  BookOpen,
  Compass,
  Lightbulb,
  Lock,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";

import { BackendStatusBadge } from "@/components/BackendStatusBadge";
import { BrandMark } from "@/components/BrandMark";
import { CompetencyReadout } from "@/components/CompetencyReadout";
import { HashDisclaimer } from "@/components/HashDisclaimer";
import { HeroArcShowcase } from "@/components/HeroArcShowcase";
import { Reveal } from "@/components/Reveal";

const MARQUEE_ITEMS = [
  { label: "ProofChain · Immutable Evidence", Icon: Lock },
  { label: "SHA-256 Tamper Detection", Icon: ShieldCheck },
  { label: "Ed25519 Signed Credentials", Icon: Award },
  { label: "Advisory Gap Matching", Icon: Compass },
  { label: "SkillBarter Time Credits", Icon: BookOpen },
  { label: "Dual-Confirm Settlement", Icon: Users },
  { label: "Zero Code Execution", Icon: Sparkles },
];

const MODULES = [
  {
    name: "ProofChain",
    tag: "Evidence Layer",
    summary:
      "Manual identity review, immutable versioned project evidence, SHA-256 tamper detection, and signed public credentials. Zero blockchain.",
    Icon: ShieldCheck,
    accent: "bg-obsidian text-limeaccent",
  },
  {
    name: "SkillProof Core",
    tag: "Evaluation Layer",
    summary:
      "Mentor-graded practical assessments, provisional weighted scoring (30/25/20/15/10), transparent job matching, and skill-gap reports.",
    Icon: Compass,
    accent: "bg-skybrand-soft text-skybrand-deep",
  },
  {
    name: "SkillBarter",
    tag: "Peer Learning Layer",
    summary:
      "Learn from verified peer educators (70+ score) via direct skill exchange or atomic integer-minute credits. Sessions never change scores.",
    Icon: BookOpen,
    accent: "bg-limeaccent text-obsidian",
  },
];

const JOURNEY_STEPS = [
  {
    step: "01",
    title: "Submit evidence & assess",
    detail:
      "Upload immutable project versions (SHA-256 recorded) and complete a practical question set plus written task for mentor grading.",
    tone: "bg-white border-slate-200",
  },
  {
    step: "02",
    title: "Mentor review & Passport",
    detail:
      "Mentors finalize rubrics and oral defence notes. Score, coverage, and verification status always remain clearly separated.",
    tone: "bg-subtle border-slate-200/80",
  },
  {
    step: "03",
    title: "Match, learn & reapply",
    detail:
      "Close gaps with peer educators, reassess honestly (preserving history), and apply to target jobs — even with gaps.",
    tone: "bg-obsidian text-white border-obsidian",
  },
];

const ROLE_CHIPS = [
  { initials: "CN", label: "Candidate", cls: "bg-skybrand-deep text-white" },
  { initials: "PE", label: "Educator", cls: "bg-limeaccent text-obsidian" },
  { initials: "MN", label: "Mentor", cls: "bg-obsidian text-white" },
  { initials: "RC", label: "Recruiter", cls: "bg-skybrand-bright text-white" },
  { initials: "AD", label: "Admin", cls: "bg-slate-700 text-white" },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-white text-obsidian">
      {/* Framed rounded sky-blue hero echoing the reference image */}
      <div className="p-2 sm:p-3 lg:p-4">
        <div className="hero-sky relative overflow-hidden rounded-[28px] sm:rounded-[36px]">
          {/* Layered animated daylight cloud puffs */}
          <div
            aria-hidden="true"
            className="cloud-puff-soft -bottom-24 -left-24 h-72 w-96 animate-cloud-drift"
          />
          <div
            aria-hidden="true"
            className="cloud-puff -bottom-28 left-[18%] h-80 w-[28rem] animate-cloud-drift-reverse"
          />
          <div
            aria-hidden="true"
            className="cloud-puff -bottom-24 right-[14%] h-72 w-[30rem] animate-cloud-drift"
          />
          <div
            aria-hidden="true"
            className="cloud-puff-soft -bottom-20 -right-20 h-64 w-80 animate-cloud-drift-reverse"
          />
          {/* Subtle top-to-mid atmospheric scrim guarantees crisp >= 4.5:1 text contrast */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#043e73]/35 via-[#06569b]/20 to-transparent"
          />

          <header className="relative z-20 mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5 sm:px-8 lg:px-10">
            <Link
              href="/"
              className="group inline-flex items-center gap-2.5 text-white focus-visible:outline-limeaccent"
            >
              <BrandMark
                variant="light"
                className="h-7 w-7 transition-transform duration-300 group-hover:scale-105"
              />
              <span className="text-lg font-semibold tracking-tight">SkillProof</span>
            </Link>

            <nav aria-label="Primary" className="hidden items-center gap-7 md:flex">
              <a
                href="#overview"
                className="text-xs font-semibold uppercase tracking-[0.14em] text-white/95 transition-colors hover:text-limeaccent"
              >
                Overview
              </a>
              <a
                href="#modules"
                className="text-xs font-semibold uppercase tracking-[0.14em] text-white/95 transition-colors hover:text-limeaccent"
              >
                Modules
              </a>
              <a
                href="#journey"
                className="text-xs font-semibold uppercase tracking-[0.14em] text-white/95 transition-colors hover:text-limeaccent"
              >
                How it works
              </a>
              <a
                href="#preview"
                className="text-xs font-semibold uppercase tracking-[0.14em] text-white/95 transition-colors hover:text-limeaccent"
              >
                Passport
              </a>
            </nav>

            <div className="flex items-center gap-2.5">
              <Link
                href="/auth/login"
                className="hidden rounded-full bg-white/15 px-4 py-2 text-xs font-semibold uppercase tracking-wider text-white backdrop-blur-sm transition-all duration-200 hover:bg-white/25 sm:inline-flex"
              >
                Sign in
              </Link>
              <Link
                href="/auth/register"
                className="group inline-flex items-center gap-2 rounded-full bg-limeaccent px-4 py-2 text-xs font-bold uppercase tracking-wider text-obsidian transition-all duration-200 hover:-translate-y-0.5 hover:bg-limeaccent-hover sm:px-5 sm:py-2.5"
              >
                <span>Get started</span>
              </Link>
            </div>
          </header>

          <section
            id="main-content"
            className="relative z-10 mx-auto flex max-w-7xl flex-col items-center px-4 pb-10 pt-8 text-center sm:px-8 sm:pb-12 sm:pt-12 lg:pt-14"
          >
            <h1 className="max-w-4xl animate-fade-in-up text-4xl font-medium leading-[1.06] tracking-[-0.035em] text-white sm:text-5xl lg:text-[64px]">
              Proving practical skills
              <span className="block">with real evidence</span>
            </h1>

            <p
              style={{ animationDelay: "100ms" }}
              className="mt-5 max-w-2xl animate-fade-in-up text-sm leading-relaxed text-white/95 sm:text-base"
            >
              Resumes claim skills without proof. SkillProof connects immutable project evidence,
              mentor-reviewed assessments, transparent job-gap reports, and peer learning in one
              Digital Skill Passport.
            </p>

            <div
              style={{ animationDelay: "180ms" }}
              className="mt-7 flex flex-wrap items-center justify-center gap-3 animate-fade-in-up"
            >
              <a
                href="#preview"
                className="inline-flex items-center gap-2 rounded-full bg-obsidian/55 px-5 py-2.5 text-xs font-semibold uppercase tracking-wider text-white backdrop-blur-md transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian/75"
              >
                <span>Preview passport</span>
              </a>
              <Link
                href="/auth/register"
                className="group inline-flex items-center gap-2.5 rounded-full bg-limeaccent py-1.5 pl-5 pr-1.5 text-xs font-bold uppercase tracking-wider text-obsidian shadow-[0_12px_28px_-12px_rgba(15,20,25,0.45)] transition-all duration-200 hover:-translate-y-0.5 hover:bg-limeaccent-hover"
              >
                <span>Get started</span>
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-obsidian text-white transition-transform duration-300 group-hover:rotate-45">
                  <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                </span>
              </Link>
            </div>

            <div style={{ animationDelay: "260ms" }} className="w-full animate-fade-in-up">
              <HeroArcShowcase />
            </div>

            <div
              style={{ animationDelay: "340ms" }}
              className="mt-4 flex flex-col items-center gap-2.5 animate-fade-in-up"
            >
              <BackendStatusBadge tone="hero" />
              <p className="rounded-full bg-obsidian/55 px-3.5 py-1 text-xs font-medium text-white backdrop-blur-sm">
                Synthetic card preview · Zero blockchain · Advisory matching never auto-rejects
              </p>
            </div>
          </section>
        </div>
      </div>

      {/* Crisp infinite marquee strip echoing the logo ribbon below the hero */}
      <div
        className="overflow-hidden border-b border-slate-200/80 bg-white py-6"
        aria-label="Core platform capabilities"
      >
        <div className="marquee-track flex w-max animate-marquee items-center gap-12 px-6">
          {[...MARQUEE_ITEMS, ...MARQUEE_ITEMS].map(({ label, Icon }, i) => (
            <div
              key={`${label}-${i}`}
              className="inline-flex shrink-0 items-center gap-2.5 text-sm font-semibold tracking-tight text-slate-600"
            >
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-subtle text-obsidian">
                <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              </span>
              <span>{label}</span>
            </div>
          ))}
        </div>
      </div>

      <main>
        {/* Editorial Overview Headline + Asymmetric Bento Grid */}
        <section id="overview" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-24 lg:px-8">
          <Reveal className="mx-auto max-w-4xl text-center">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-slate-600">
              • SkillProof Platform
            </p>
            <h2 className="mt-5 text-3xl font-medium leading-[1.15] tracking-[-0.03em] text-obsidian sm:text-5xl">
              An evidence-first platform dedicated to{" "}
              <span className="text-slate-700">proving</span>{" "}
              <span
                aria-hidden="true"
                className="mx-1 inline-flex h-10 w-10 -translate-y-0.5 items-center justify-center rounded-full bg-skybrand-light/45 text-skybrand-deep sm:h-12 sm:w-12"
              >
                <ShieldCheck className="h-5 w-5 sm:h-6 sm:w-6" />
              </span>{" "}
              smarter <span className="text-slate-600">and</span>{" "}
              <span
                aria-hidden="true"
                className="mx-1 inline-flex h-10 w-10 -translate-y-0.5 items-center justify-center rounded-full bg-limeaccent text-obsidian sm:h-12 sm:w-12"
              >
                <Lightbulb className="h-5 w-5 sm:h-6 sm:w-6" />
              </span>{" "}
              <span className="text-slate-600">fairer hiring</span>
            </h2>
          </Reveal>

          <div className="mt-12 grid grid-cols-1 gap-5 lg:grid-cols-3">
            {/* Tall Sky-Blue Bento Card */}
            <Reveal delayMs={60} className="h-full">
              <div className="hero-sky relative flex h-full min-h-[300px] flex-col justify-between overflow-hidden rounded-[26px] p-6 transition-transform duration-300 hover:-translate-y-1">
                <div
                  aria-hidden="true"
                  className="cloud-puff -right-12 -top-12 h-44 w-44 opacity-50"
                />
                <div className="relative flex items-center justify-between">
                  <span className="font-mono text-xs font-bold uppercase tracking-widest text-white">
                    Unified Stack
                  </span>
                  <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white text-obsidian shadow-sm">
                    <Sparkles className="h-4 w-4" aria-hidden="true" />
                  </span>
                </div>

                <div className="relative mt-16 rounded-2xl bg-white p-5 shadow-sm">
                  <p className="font-mono text-4xl font-semibold tracking-tight tabular-nums text-obsidian">
                    3
                  </p>
                  <p className="mt-2 text-sm leading-relaxed text-slate-700">
                    Integrated modules — ProofChain, SkillProof Core &amp; SkillBarter — sharing
                    one account system and PostgreSQL database.
                  </p>
                </div>
              </div>
            </Reveal>

            {/* Center Soft Stone Card */}
            <Reveal delayMs={140} className="h-full">
              <div className="flex h-full min-h-[300px] flex-col justify-between rounded-[26px] border border-slate-200/70 bg-subtle p-6 transition-transform duration-300 hover:-translate-y-1">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
                    Advisory Matching Transparency
                  </p>
                  <p className="mt-2 font-mono text-5xl font-medium tracking-tight tabular-nums text-obsidian">
                    100%
                  </p>
                </div>

                <div className="mt-10 space-y-4">
                  <div className="flex -space-x-2" aria-label="Five platform roles">
                    {ROLE_CHIPS.map((role) => (
                      <span
                        key={role.label}
                        title={role.label}
                        className={`inline-flex h-10 w-10 items-center justify-center rounded-full border-2 border-subtle text-[11px] font-bold transition-transform duration-200 hover:-translate-y-1 ${role.cls}`}
                      >
                        {role.initials}
                      </span>
                    ))}
                  </div>
                  <p className="text-sm leading-relaxed text-slate-700">
                    &ldquo;Every weight, score, coverage percentage, and{" "}
                    <strong className="font-semibold text-obsidian">Unverified</strong> label stays
                    visible — candidates may apply even with gaps.&rdquo;
                  </p>
                </div>
              </div>
            </Reveal>

            {/* Right Stacked Electric Lime + Obsidian Pair */}
            <Reveal delayMs={220} className="flex h-full flex-col gap-5">
              <div className="flex flex-1 flex-col justify-between rounded-[26px] bg-limeaccent p-6 text-obsidian transition-transform duration-300 hover:-translate-y-1">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-obsidian/80">
                    SkillBarter Welcome Grant
                  </p>
                  <p className="mt-2 font-mono text-5xl font-medium tracking-tight tabular-nums">
                    120 min
                  </p>
                </div>
                <p className="mt-6 text-sm leading-relaxed text-obsidian/85">
                  Integer-minute credits stored in an append-only ledger — or trade skills directly
                  with zero credit movement.
                </p>
              </div>

              <div className="flex items-center justify-between gap-4 rounded-[26px] bg-obsidian px-6 py-7 text-white transition-transform duration-300 hover:-translate-y-1">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-slate-300">
                    Min Coverage + Practical
                  </p>
                  <p className="mt-1 text-xs text-slate-300">Required to mark a skill verified</p>
                </div>
                <p className="font-mono text-4xl font-semibold tabular-nums text-limeaccent">
                  55%+
                </p>
              </div>
            </Reveal>
          </div>
        </section>

        {/* Three Modules Section */}
        <section id="modules" className="border-t border-slate-200/80 bg-subtle/60 py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <Reveal className="flex flex-wrap items-end justify-between gap-4">
              <div className="max-w-2xl">
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-skybrand-deep">
                  • Modular Architecture
                </p>
                <h2 className="mt-2 text-2xl font-medium tracking-[-0.025em] text-obsidian sm:text-4xl">
                  Three focused modules, one Digital Skill Passport
                </h2>
              </div>
              <Link href="/auth/register" className="sp-btn-obsidian text-xs uppercase tracking-wider">
                <span>Create account</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Reveal>

            <div className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
              {MODULES.map(({ name, tag, summary, Icon, accent }, idx) => (
                <Reveal key={name} delayMs={idx * 90}>
                  <article className="sp-card sp-card-hover flex h-full flex-col p-6">
                    <div className="flex items-center justify-between">
                      <span
                        className={`flex h-11 w-11 items-center justify-center rounded-2xl ${accent}`}
                      >
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </span>
                      <span className="rounded-full bg-subtle px-2.5 py-1 text-[11px] font-semibold text-slate-700">
                        {tag}
                      </span>
                    </div>
                    <h3 className="mt-5 text-xl font-semibold tracking-tight text-obsidian">
                      {name}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-700">{summary}</p>
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        {/* Core Acceptance Journey */}
        <section id="journey" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8">
          <Reveal>
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-skybrand-deep">
              • Core Journey
            </p>
            <h2 className="mt-2 text-2xl font-medium tracking-[-0.025em] text-obsidian sm:text-4xl">
              From evidence upload to fair application
            </h2>
          </Reveal>

          <ol className="mt-10 grid grid-cols-1 gap-5 md:grid-cols-3">
            {JOURNEY_STEPS.map((item, idx) => (
              <li key={item.step} className="h-full">
                <Reveal delayMs={idx * 90} className="h-full">
                  <div
                    className={`flex h-full flex-col justify-between rounded-[24px] border p-6 transition-all duration-300 hover:-translate-y-1 ${item.tone}`}
                  >
                    <span
                      className={`font-mono text-xs font-bold tracking-widest ${
                        item.step === "03" ? "text-limeaccent" : "text-skybrand-deep"
                      }`}
                    >
                      STEP {item.step}
                    </span>
                    <div className="mt-8">
                      <h3 className="text-lg font-semibold tracking-tight">{item.title}</h3>
                      <p
                        className={`mt-2 text-sm leading-relaxed ${
                          item.step === "03" ? "text-slate-300" : "text-slate-700"
                        }`}
                      >
                        {item.detail}
                      </p>
                    </div>
                  </div>
                </Reveal>
              </li>
            ))}
          </ol>
        </section>

        {/* Live-Style Sample Passport Readout */}
        <section id="preview" className="border-t border-slate-200/80 bg-subtle/60 py-16 sm:py-20">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <Reveal className="max-w-2xl">
              <p className="text-xs font-semibold uppercase tracking-[0.16em] text-skybrand-deep">
                • Digital Skill Passport
              </p>
              <h2 className="mt-2 text-2xl font-medium tracking-[-0.025em] text-obsidian sm:text-4xl">
                Score, coverage &amp; verification — never merged
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-slate-700">
                Sample readout using synthetic data. Missing components stay{" "}
                <strong className="font-semibold text-obsidian">Unverified</strong>, never zero.
              </p>
            </Reveal>

            <div className="mt-8 space-y-4">
              <Reveal delayMs={40}>
                <CompetencyReadout
                  skillName="React"
                  score={85}
                  coveragePct={85}
                  verificationStatus="verified"
                  requirementNote="Target job minimum: 75 — Action: Meets requirement"
                />
              </Reveal>
              <Reveal delayMs={110}>
                <CompetencyReadout
                  skillName="SQL"
                  score={45}
                  coveragePct={70}
                  verificationStatus="verified"
                  requirementNote="Target job minimum: 70 — Action: Find peer educator"
                />
              </Reveal>
              <Reveal delayMs={180}>
                <CompetencyReadout
                  skillName="REST APIs"
                  score={null}
                  coveragePct={0}
                  verificationStatus="unverified"
                  requirementNote="Target job minimum: 70 — Action: Complete assessment"
                />
              </Reveal>
              <Reveal delayMs={240}>
                <HashDisclaimer />
              </Reveal>
            </div>
          </div>
        </section>

        {/* Closing Obsidian Callout Band */}
        <section className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
          <Reveal>
            <div className="hero-sky relative overflow-hidden rounded-[30px] px-6 py-12 text-center sm:px-12 sm:py-16">
              <div
                aria-hidden="true"
                className="cloud-puff -bottom-24 left-[20%] h-64 w-96 animate-cloud-drift"
              />
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-0 bg-obsidian/25"
              />
              <div className="relative z-10 mx-auto max-w-2xl">
                <h2 className="text-3xl font-medium tracking-[-0.03em] text-white sm:text-4xl">
                  Ready to build your Digital Skill Passport?
                </h2>
                <p className="mt-3 text-sm text-white/95 sm:text-base">
                  Create a candidate or recruiter account, verify ownership via dev console logs,
                  and explore the complete evidence-based workflow.
                </p>
                <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
                  <Link
                    href="/auth/register"
                    className="group inline-flex items-center gap-2.5 rounded-full bg-limeaccent py-1.5 pl-5 pr-1.5 text-xs font-bold uppercase tracking-wider text-obsidian transition-all duration-200 hover:-translate-y-0.5 hover:bg-limeaccent-hover"
                  >
                    <span>Create account</span>
                    <span className="flex h-8 w-8 items-center justify-center rounded-full bg-obsidian text-white transition-transform duration-300 group-hover:rotate-45">
                      <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
                    </span>
                  </Link>
                  <Link
                    href="/auth/login"
                    className="rounded-full bg-obsidian/65 px-5 py-2.5 text-xs font-semibold uppercase tracking-wider text-white backdrop-blur-sm transition-all hover:bg-obsidian/85"
                  >
                    Sign in
                  </Link>
                </div>
              </div>
            </div>
          </Reveal>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-7 text-xs text-slate-600 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
          <div className="flex items-center gap-2">
            <BrandMark variant="dark" className="h-5 w-5" />
            <span className="font-semibold text-obsidian">SkillProof</span>
            <span>· Pilot build — no blockchain, no paid APIs, no auto-rejection.</span>
          </div>
          <p className="font-mono text-slate-700">
            ProofChain · SkillProof Core · SkillBarter
          </p>
        </div>
      </footer>
    </div>
  );
}

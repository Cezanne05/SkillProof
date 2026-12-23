import Link from "next/link";
import type { ReactNode } from "react";
import { Award, Lock, ShieldCheck } from "lucide-react";

import { BrandMark } from "@/components/BrandMark";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen grid-cols-1 bg-white p-2 sm:p-3 lg:grid-cols-12 lg:gap-4 lg:p-4">
      {/* Left sky-blue atmosphere showcase panel (desktop) */}
      <aside className="hero-sky relative hidden flex-col justify-between overflow-hidden rounded-[28px] p-10 lg:col-span-5 lg:flex">
        <div
          aria-hidden="true"
          className="cloud-puff -bottom-24 -left-16 h-72 w-96 animate-cloud-drift"
        />
        <div
          aria-hidden="true"
          className="cloud-puff-soft -bottom-20 -right-12 h-64 w-80 animate-cloud-drift-reverse"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-gradient-to-b from-[#043e73]/35 via-transparent to-[#043e73]/25"
        />

        <Link href="/" className="relative z-10 inline-flex items-center gap-2.5 text-white">
          <BrandMark variant="light" className="h-7 w-7" />
          <span className="text-lg font-semibold tracking-tight">SkillProof</span>
        </Link>

        <div className="relative z-10 space-y-6">
          <h2 className="text-3xl font-medium leading-tight tracking-[-0.03em] text-white">
            Evidence first.
            <span className="block text-limeaccent">Fair hiring &amp; peer learning.</span>
          </h2>
          <div className="space-y-3">
            {[
              { Icon: ShieldCheck, label: "Three separate statuses — never merged into one flag." },
              { Icon: Lock, label: "Immutable SHA-256 evidence & private document storage." },
              { Icon: Award, label: "Ed25519 signed credentials with zero private data leaked." },
            ].map(({ Icon, label }) => (
              <div
                key={label}
                className="flex items-center gap-3 rounded-2xl border border-white/20 bg-obsidian/45 px-4 py-3 text-xs text-white backdrop-blur-md"
              >
                <Icon className="h-4 w-4 shrink-0 text-limeaccent" aria-hidden="true" />
                <span>{label}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="relative z-10 inline-block w-fit rounded-full bg-obsidian/55 px-3.5 py-1.5 text-xs font-medium text-white backdrop-blur-sm">
          Advisory matching only · Zero blockchain · Zero untrusted code execution
        </p>
      </aside>

      {/* Right clean auth workspace */}
      <div className="flex flex-col lg:col-span-7">
        <header className="flex items-center justify-between px-3 py-4 sm:px-6 lg:justify-end">
          <Link href="/" className="inline-flex items-center gap-2 lg:hidden">
            <BrandMark variant="dark" className="h-6 w-6" />
            <span className="text-base font-semibold tracking-tight text-obsidian">SkillProof</span>
          </Link>
          <Link
            href="/"
            className="rounded-full border border-slate-200 bg-subtle px-4 py-1.5 text-xs font-semibold text-obsidian transition-colors hover:bg-slate-200/70"
          >
            Back to home
          </Link>
        </header>

        <main
          id="main-content"
          className="flex flex-1 items-center justify-center px-3 py-8 sm:px-6"
        >
          <div className="w-full max-w-md animate-scale-in rounded-[26px] border border-slate-200/90 bg-white p-6 shadow-[0_24px_60px_-32px_rgba(6,86,155,0.22)] sm:p-8">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}

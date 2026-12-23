"use client";

import Link from "next/link";
import { ArrowUpRight, Award, Briefcase, Clock, GraduationCap, ShieldAlert, Wallet } from "lucide-react";

import { AccountStatusStrip } from "@/components/AccountStatusStrip";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";

function formatHours(minutes: number): string {
  const hours = minutes / 60;
  return Number.isInteger(hours) ? `${hours} hr` : `${hours.toFixed(1)} hr`;
}

export default function DashboardPage() {
  const { user } = useAuth();

  return (
    <AppShell title="Dashboard">
      {user ? (
        <div className="space-y-6">
          {/* Sky-blue framed welcome banner mirroring the hero language */}
          <section className="hero-sky relative overflow-hidden rounded-[26px] p-6 text-white sm:p-8">
            <div aria-hidden="true" className="cloud-puff -bottom-24 -right-12 h-56 w-80 animate-cloud-drift" />
            <div aria-hidden="true" className="pointer-events-none absolute inset-0 bg-[#043e73]/25" />
            <div className="relative z-10 flex flex-wrap items-end justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.16em] text-limeaccent">
                  • Workspace Overview
                </p>
                <h2 className="mt-2 text-2xl font-medium tracking-[-0.03em] sm:text-3xl">
                  Welcome back, {user.display_name}
                </h2>
                <p className="mt-1.5 max-w-xl text-sm text-white/95">
                  Account ownership, identity review, and skill verification are tracked separately.
                </p>
              </div>
              {user.roles.includes("candidate") ? (
                <Link
                  href="/passport"
                  className="group inline-flex items-center gap-2 rounded-full bg-limeaccent py-1.5 pl-4 pr-1.5 text-xs font-bold uppercase tracking-wider text-obsidian transition-transform hover:-translate-y-0.5 hover:bg-limeaccent-hover"
                >
                  <span>Open Passport</span>
                  <span className="flex h-7 w-7 items-center justify-center rounded-full bg-obsidian text-white transition-transform duration-300 group-hover:rotate-45">
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </span>
                </Link>
              ) : null}
            </div>
          </section>

          <AccountStatusStrip statuses={user.statuses} />

          {user.roles.includes("recruiter") && user.recruiter_approval_status !== "approved" ? (
            <div
              className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950"
              role="status"
            >
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-800" aria-hidden="true" />
              <div>
                <h3 className="font-semibold">Recruiter approval pending</h3>
                <p className="mt-1">
                  Current status:{" "}
                  <span className="font-mono font-semibold">{user.recruiter_approval_status}</span>.
                  An administrator must approve your account before you can publish jobs or review
                  applicants.
                </p>
              </div>
            </div>
          ) : null}

          {!user.statuses.email_verified ? (
            <div
              className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-5 py-3.5 text-sm text-amber-950"
              role="status"
            >
              <span>
                Your email ownership is not verified yet. Check the backend console for your token.
              </span>
              <Link href="/auth/verify-email" className="sp-btn-obsidian px-4 py-1.5 text-xs">
                Verify email
              </Link>
            </div>
          ) : null}

          {/* Bento summary row */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
            <Link
              href="/passport"
              className="group flex flex-col justify-between rounded-[24px] bg-obsidian p-5 text-white transition-transform duration-300 hover:-translate-y-0.5"
            >
              <div className="flex items-center justify-between text-xs font-medium text-slate-300">
                <span>Verified Skills</span>
                <Award className="h-4 w-4 text-limeaccent" aria-hidden="true" />
              </div>
              <p className="mt-4 font-mono text-4xl font-semibold tabular-nums text-white">
                {user.statuses.verified_skills_count}
              </p>
              <p className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-limeaccent">
                <span>Digital Skill Passport</span>
                <ArrowUpRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
              </p>
            </Link>

            {user.wallet ? (
              <Link
                href="/wallet"
                className="group flex flex-col justify-between rounded-[24px] bg-limeaccent p-5 text-obsidian transition-transform duration-300 hover:-translate-y-0.5"
              >
                <div className="flex items-center justify-between text-xs font-semibold text-obsidian/80">
                  <span>Available Time Credits</span>
                  <Wallet className="h-4 w-4 text-obsidian" aria-hidden="true" />
                </div>
                <p className="mt-4 font-mono text-4xl font-semibold tabular-nums">
                  {user.wallet.available_minutes}m
                </p>
                <p className="mt-2 flex items-center justify-between text-xs font-semibold text-obsidian/85">
                  <span>{formatHours(user.wallet.available_minutes)} available to book</span>
                  <ArrowUpRight
                    className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5"
                    aria-hidden="true"
                  />
                </p>
              </Link>
            ) : null}

            <Link
              href="/profile"
              className="group sp-card sp-card-hover flex flex-col justify-between rounded-[24px] p-5"
            >
              <div className="flex items-center justify-between text-xs font-semibold text-slate-600">
                <span>Active Roles</span>
                <Clock className="h-4 w-4 text-skybrand-deep" aria-hidden="true" />
              </div>
              <p className="mt-4 text-lg font-semibold capitalize text-obsidian">
                {user.roles.join(", ")}
              </p>
              <p className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-skybrand-deep">
                <span>Manage profile &amp; preferences</span>
                <ArrowUpRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5" aria-hidden="true" />
              </p>
            </Link>
          </div>

          <section className="sp-card rounded-[24px] p-5">
            <h3 className="text-sm font-semibold text-obsidian">Core Journey Quick Links</h3>
            <div className="mt-4 flex flex-wrap gap-2.5 text-xs">
              {user.roles.includes("candidate") ? (
                <>
                  <Link href="/projects/new" className="sp-btn-ghost px-4 py-2 text-xs font-semibold">
                    Submit project evidence
                  </Link>
                  <Link href="/assessments" className="sp-btn-ghost px-4 py-2 text-xs font-semibold">
                    Take practical assessment
                  </Link>
                  <Link href="/jobs" className="sp-btn-ghost px-4 py-2 text-xs font-semibold">
                    <Briefcase className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Compare jobs &amp; gaps</span>
                  </Link>
                  <Link href="/educators" className="sp-btn-lime px-4 py-2 text-xs font-bold">
                    <GraduationCap className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Find peer educator</span>
                  </Link>
                </>
              ) : null}
              {user.roles.includes("mentor") ? (
                <Link href="/mentor" className="sp-btn-obsidian px-4 py-2 text-xs">
                  Open mentor review queue
                </Link>
              ) : null}
              {user.roles.includes("recruiter") ? (
                <Link href="/recruiter" className="sp-btn-obsidian px-4 py-2 text-xs">
                  Open recruiter dashboard
                </Link>
              ) : null}
              {user.roles.includes("admin") ? (
                <Link href="/admin" className="sp-btn-obsidian px-4 py-2 text-xs">
                  Open admin console
                </Link>
              ) : null}
            </div>
          </section>
        </div>
      ) : null}
    </AppShell>
  );
}

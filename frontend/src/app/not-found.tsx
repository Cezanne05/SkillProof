import Link from "next/link";

import { BrandMark } from "@/components/BrandMark";

export default function NotFound() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-subtle/60 px-4 py-12">
      <main
        id="main-content"
        className="w-full max-w-md rounded-[26px] border border-slate-200/90 bg-white p-8 text-center shadow-[0_24px_60px_-32px_rgba(6,86,155,0.22)]"
      >
        <div className="mx-auto mb-5 flex h-12 w-12 items-center justify-center rounded-2xl bg-obsidian">
          <BrandMark variant="light" className="h-6 w-6" />
        </div>
        <p className="text-xs font-semibold uppercase tracking-[0.16em] text-skybrand-deep">
          404 · Not Found
        </p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight text-obsidian">
          This page could not be found
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          The route may have moved or does not exist. Use the links below to return to SkillProof.
        </p>
        <div className="mt-6 flex flex-wrap justify-center gap-3">
          <Link href="/auth/login" className="sp-btn-obsidian">
            Sign in
          </Link>
          <Link href="/auth/register" className="sp-btn-lime">
            Create account
          </Link>
          <Link
            href="/"
            className="rounded-full border border-slate-200 bg-subtle px-5 py-2.5 text-sm font-semibold text-obsidian transition-colors hover:bg-slate-200/70"
          >
            Home
          </Link>
        </div>
      </main>
    </div>
  );
}

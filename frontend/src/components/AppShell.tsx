"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Award,
  Briefcase,
  CalendarClock,
  ClipboardCheck,
  ClipboardList,
  FileCheck2,
  FolderGit2,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  Shield,
  User,
  Wallet,
  X,
} from "lucide-react";
import { useState, type ReactNode } from "react";

import { useAuth } from "@/components/AuthProvider";
import { BrandMark } from "@/components/BrandMark";

interface NavItem {
  href: string;
  label: string;
  Icon: typeof LayoutDashboard;
}

function buildNavItems(roles: string[]): NavItem[] {
  const base: NavItem[] = [
    { href: "/dashboard", label: "Dashboard", Icon: LayoutDashboard },
  ];
  if (roles.includes("candidate")) {
    base.push(
      { href: "/passport", label: "Skill Passport", Icon: Award },
      { href: "/projects", label: "Projects & Evidence", Icon: FolderGit2 },
      { href: "/assessments", label: "Assessments", Icon: ClipboardList },
      { href: "/jobs", label: "Jobs & Gap Reports", Icon: Briefcase },
      { href: "/applications", label: "Applications", Icon: FileCheck2 },
      { href: "/educators", label: "Find Educators", Icon: GraduationCap },
      { href: "/sessions", label: "Sessions", Icon: CalendarClock },
      { href: "/wallet", label: "Wallet & Ledger", Icon: Wallet }
    );
  }
  if (roles.includes("recruiter")) {
    base.push({ href: "/recruiter", label: "Recruiter Dashboard", Icon: Briefcase });
  }
  if (roles.includes("mentor")) {
    base.push({ href: "/mentor", label: "Mentor Review Queue", Icon: ClipboardCheck });
  }
  if (roles.includes("admin")) {
    base.push({ href: "/admin", label: "Admin Console", Icon: Shield });
  }
  base.push({ href: "/profile", label: "Profile & Identity", Icon: User });
  return base;
}

export function AppShell({ title, children }: { title: string; children: ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    router.push("/auth/login");
  };

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-subtle/60 px-4">
        <div className="flex items-center gap-3 rounded-full border border-slate-200 bg-white px-5 py-2.5 text-sm font-medium text-obsidian shadow-sm">
          <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-skybrand-bright" aria-hidden="true" />
          <span aria-busy="true">Loading your workspace...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-subtle/60 px-4">
        <div className="w-full max-w-md animate-scale-in rounded-[26px] border border-slate-200 bg-white p-8 text-center shadow-sm">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-obsidian">
            <BrandMark variant="light" className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-obsidian">Sign in required</h1>
          <p className="mt-2 text-sm text-slate-600">
            Please sign in to access your SkillProof workspace.
          </p>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link href="/auth/login" className="sp-btn-obsidian">
              Sign in
            </Link>
            <Link href="/auth/register" className="sp-btn-lime">
              Create account
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const navItems = buildNavItems(user.roles);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link href="/" className="group flex items-center gap-2.5 px-2 py-1.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-obsidian transition-transform duration-200 group-hover:scale-105">
            <BrandMark variant="light" className="h-5 w-5" />
          </span>
          <div>
            <span className="block text-sm font-bold tracking-tight text-obsidian">SkillProof</span>
            <span className="block text-[10px] font-semibold uppercase tracking-widest text-slate-600">
              Evidence OS
            </span>
          </div>
        </Link>

        <nav aria-label="Workspace" className="mt-6 space-y-1">
          {navItems.map(({ href, label, Icon }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            return (
              <Link
                key={label}
                href={href}
                onClick={() => setDrawerOpen(false)}
                className={`group flex items-center gap-2.5 rounded-full px-3.5 py-2 text-sm font-medium transition-all duration-200 ${
                  active
                    ? "bg-obsidian text-white shadow-sm"
                    : "text-slate-700 hover:bg-subtle hover:text-obsidian"
                }`}
              >
                <Icon
                  className={`h-4 w-4 shrink-0 transition-transform duration-200 group-hover:scale-110 ${
                    active ? "text-limeaccent" : "text-slate-600"
                  }`}
                  aria-hidden="true"
                />
                <span className="truncate">{label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-6 rounded-2xl border border-slate-200/80 bg-subtle p-3">
        <p className="truncate text-xs font-semibold text-obsidian">{user.display_name}</p>
        <p className="truncate text-[11px] font-medium capitalize text-slate-600">
          {user.roles.join(", ")}
        </p>
        <button
          type="button"
          onClick={handleLogout}
          className="mt-2.5 flex w-full items-center justify-center gap-2 rounded-full border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-obsidian transition-colors hover:bg-obsidian hover:text-white"
        >
          <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Sign out</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-subtle/60">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 overflow-y-auto border-r border-slate-200/90 bg-white lg:block">
        {sidebarContent}
      </aside>

      {drawerOpen ? (
        <div className="fixed inset-0 z-40 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 animate-fade-in bg-obsidian/40 backdrop-blur-[2px]"
            aria-hidden="true"
            onClick={() => setDrawerOpen(false)}
          />
          <aside className="relative z-50 w-72 max-w-[85vw] animate-slide-in-left overflow-y-auto bg-white shadow-xl">
            <button
              type="button"
              onClick={() => setDrawerOpen(false)}
              className="absolute right-3 top-3 rounded-full p-1.5 text-slate-700 hover:bg-subtle"
              aria-label="Close navigation menu"
            >
              <X className="h-5 w-5" aria-hidden="true" />
            </button>
            {sidebarContent}
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-slate-200/80 bg-white/85 px-4 py-3.5 backdrop-blur-md sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              className="rounded-full p-1.5 text-obsidian hover:bg-subtle lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" aria-hidden="true" />
            </button>
            <h1 className="text-lg font-semibold tracking-tight text-obsidian">{title}</h1>
          </div>
          <span className="hidden rounded-full bg-subtle px-3 py-1 font-mono text-xs text-slate-700 sm:inline">
            {user.email}
          </span>
        </header>

        <main
          id="main-content"
          key={pathname}
          className="mx-auto w-full max-w-6xl flex-1 animate-fade-in-up px-4 py-6 sm:px-6"
        >
          {children}
        </main>
      </div>
    </div>
  );
}

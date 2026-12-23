"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { AlertCircle, ArrowRight, FolderGit2, Plus } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { StatusPill } from "@/components/StatusPill";
import { ApiClientError, apiFetch } from "@/lib/api";

interface Skill {
  id: string;
  slug: string;
  name: string;
  category: string;
}

interface ProjectSummary {
  id: string;
  title: string;
  status: "draft" | "submitted" | "under_review" | "revision_requested" | "approved" | "rejected";
  latest_version_number: number;
  skills: Skill[];
  submitted_at: string | null;
  updated_at: string;
}

function projectPill(status: ProjectSummary["status"]) {
  if (status === "approved") return { status: "verified" as const, label: "Approved" };
  if (status === "rejected") return { status: "revoked" as const, label: "Rejected" };
  if (status === "submitted" || status === "under_review" || status === "revision_requested") {
    return {
      status: "pending" as const,
      label: status.replace("_", " "),
    };
  }
  return { status: "unverified" as const, label: "Draft" };
}

export default function ProjectsPage() {
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    apiFetch<ProjectSummary[]>("/projects")
      .then((data) => {
        if (!active) return;
        setProjects(data);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof ApiClientError ? err.message : "Could not load projects.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <AppShell title="Projects & Evidence">
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-slate-600">
            Create projects, state your individual contribution, and upload immutable versioned
            evidence with SHA-256 tamper detection.
          </p>
          <Link
            href="/projects/new"
            className="inline-flex items-center gap-1.5 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>New project</span>
          </Link>
        </div>

        {loading ? (
          <p className="text-sm text-slate-600" aria-busy="true">
            Loading projects...
          </p>
        ) : error ? (
          <div
            className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
            role="alert"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        ) : projects.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
            <FolderGit2 className="mx-auto h-8 w-8 text-slate-400" aria-hidden="true" />
            <h2 className="mt-3 text-base font-semibold text-obsidian">No projects yet</h2>
            <p className="mt-1 text-sm text-slate-600">
              Start a draft project to upload versioned evidence and request mentor review.
            </p>
            <Link
              href="/projects/new"
              className="mt-4 inline-flex items-center gap-1.5 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Create your first project</span>
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {projects.map((project) => {
              const pill = projectPill(project.status);
              return (
                <Link
                  key={project.id}
                  href={`/projects/${project.id}`}
                  className="group rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-skybrand-bright/60 hover:shadow-[0_14px_30px_-18px_rgba(6,86,155,0.28)]"
                >
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="text-base font-semibold text-obsidian group-hover:text-skybrand-deep">
                      {project.title}
                    </h2>
                    <StatusPill status={pill.status} label={pill.label} />
                  </div>

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {project.skills.map((skill) => (
                      <span
                        key={skill.id}
                        className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700"
                      >
                        {skill.name}
                      </span>
                    ))}
                  </div>

                  <div className="mt-4 flex items-center justify-between text-xs text-slate-600">
                    <span className="font-mono">
                      {project.latest_version_number > 0
                        ? `Latest: v${project.latest_version_number}`
                        : "No evidence uploaded"}
                    </span>
                    <span className="inline-flex items-center gap-1 font-medium text-skybrand-deep">
                      Open <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}

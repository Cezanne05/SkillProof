"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, ArrowLeft, Loader2 } from "lucide-react";

import { AppShell } from "@/components/AppShell";
import { ApiClientError, apiFetch } from "@/lib/api";

interface Skill {
  id: string;
  slug: string;
  name: string;
  category: string;
  description: string;
}

interface CreatedProject {
  id: string;
}

export default function NewProjectPage() {
  const router = useRouter();
  const [skills, setSkills] = useState<Skill[]>([]);
  const [loadingSkills, setLoadingSkills] = useState(true);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [contribution, setContribution] = useState("");
  const [repoUrl, setRepoUrl] = useState("");
  const [demoUrl, setDemoUrl] = useState("");
  const [selectedSkillIds, setSelectedSkillIds] = useState<string[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<Skill[]>("/skills")
      .then((data) => setSkills(data))
      .catch(() => setError("Could not load skills catalog."))
      .finally(() => setLoadingSkills(false));
  }, []);

  const toggleSkill = (id: string) => {
    setSelectedSkillIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (selectedSkillIds.length === 0) {
      setError("Select at least one skill demonstrated by this project.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await apiFetch<CreatedProject>("/projects", {
        method: "POST",
        body: JSON.stringify({
          title,
          description,
          individual_contribution: contribution,
          skill_ids: selectedSkillIds,
          repo_url: repoUrl.trim() || null,
          demo_url: demoUrl.trim() || null,
        }),
      });
      router.push(`/projects/${created.id}`);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Could not create project.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AppShell title="New Project">
      <div className="mx-auto max-w-3xl space-y-5">
        <Link
          href="/projects"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-obsidian"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          <span>Back to projects</span>
        </Link>

        <form
          onSubmit={handleSubmit}
          className="space-y-5 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6"
        >
          <div>
            <h2 className="text-base font-semibold text-obsidian">Create ProofChain Project</h2>
            <p className="mt-1 text-xs text-slate-600">
              Your project starts in <strong>draft</strong> state. Upload immutable evidence
              versions on the next screen before submitting for mentor review.
            </p>
          </div>

          {error ? (
            <div
              className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-sm text-red-900"
              role="alert"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </div>
          ) : null}

          <div>
            <label htmlFor="title" className="block text-sm font-medium text-slate-700">
              Project title
            </label>
            <input
              id="title"
              type="text"
              required
              minLength={3}
              maxLength={160}
              placeholder="e.g. Accessible Task Tracker UI"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="description" className="block text-sm font-medium text-slate-700">
              Project description
            </label>
            <textarea
              id="description"
              required
              minLength={10}
              maxLength={4000}
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Summarize what the project does, architecture, and problem solved."
              className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="contribution" className="block text-sm font-medium text-slate-700">
              Your individual contribution (scored at 15% weight)
            </label>
            <textarea
              id="contribution"
              required
              minLength={10}
              maxLength={4000}
              rows={3}
              value={contribution}
              onChange={(e) => setContribution(e.target.value)}
              placeholder="Be specific about what YOU designed, coded, tested, or documented."
              className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <fieldset>
            <legend className="text-sm font-medium text-slate-700">Tagged skills (1–6)</legend>
            {loadingSkills ? (
              <p className="mt-2 text-xs text-slate-500">Loading skills...</p>
            ) : (
              <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
                {skills.map((skill) => {
                  const selected = selectedSkillIds.includes(skill.id);
                  return (
                    <label
                      key={skill.id}
                      className={`flex cursor-pointer items-start gap-2.5 rounded-lg border p-3 text-sm ${
                        selected
                          ? "border-skybrand-mid bg-skybrand-soft text-obsidian"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-subtle"
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={selected}
                        onChange={() => toggleSkill(skill.id)}
                        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-skybrand-mid"
                      />
                      <span>
                        <span className="font-medium">{skill.name}</span>
                        <span className="block text-xs text-slate-500">{skill.category}</span>
                      </span>
                    </label>
                  );
                })}
              </div>
            )}
          </fieldset>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="repo_url" className="block text-sm font-medium text-slate-700">
                Repository URL (optional)
              </label>
              <input
                id="repo_url"
                type="url"
                placeholder="https://github.com/..."
                value={repoUrl}
                onChange={(e) => setRepoUrl(e.target.value)}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="demo_url" className="block text-sm font-medium text-slate-700">
                Live demo URL (optional)
              </label>
              <input
                id="demo_url"
                type="url"
                placeholder="https://..."
                value={demoUrl}
                onChange={(e) => setDemoUrl(e.target.value)}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-2">
            <Link
              href="/projects"
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-subtle"
            >
              Cancel
            </Link>
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
            >
              {submitting ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
              <span>Create draft project</span>
            </button>
          </div>
        </form>
      </div>
    </AppShell>
  );
}

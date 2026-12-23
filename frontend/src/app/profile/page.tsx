"use client";

import { useEffect, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { AccountStatusStrip } from "@/components/AccountStatusStrip";
import { AppShell } from "@/components/AppShell";
import { useAuth, type VerificationStatuses } from "@/components/AuthProvider";
import { IdentityReviewSection } from "@/components/IdentityReviewSection";
import { ApiClientError, apiFetch } from "@/lib/api";

interface ProfilePayload {
  user_id: string;
  email: string;
  full_name: string;
  display_name: string;
  roles: string[];
  recruiter_approval_status: string;
  statuses: VerificationStatuses;
  headline: string | null;
  bio: string | null;
  location: string | null;
  portfolio_url: string | null;
  is_accepting_learners: boolean;
  preferred_teaching_mode: "credits" | "direct_exchange" | "both";
  show_score_on_public_credential: boolean;
}

export default function ProfilePage() {
  const { refresh } = useAuth();
  const [profile, setProfile] = useState<ProfilePayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  const [displayName, setDisplayName] = useState("");
  const [headline, setHeadline] = useState("");
  const [bio, setBio] = useState("");
  const [location, setLocation] = useState("");
  const [portfolioUrl, setPortfolioUrl] = useState("");
  const [accepting, setAccepting] = useState(true);
  const [teachingMode, setTeachingMode] = useState<"credits" | "direct_exchange" | "both">("both");
  const [showScore, setShowScore] = useState(true);

  useEffect(() => {
    let active = true;
    apiFetch<ProfilePayload>("/profile")
      .then((data) => {
        if (!active) return;
        setProfile(data);
        setDisplayName(data.display_name);
        setHeadline(data.headline ?? "");
        setBio(data.bio ?? "");
        setLocation(data.location ?? "");
        setPortfolioUrl(data.portfolio_url ?? "");
        setAccepting(data.is_accepting_learners);
        setTeachingMode(data.preferred_teaching_mode);
        setShowScore(data.show_score_on_public_credential);
      })
      .catch((err) => {
        if (!active) return;
        setLoadError(err instanceof ApiClientError ? err.message : "Failed to load profile.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaveError(null);
    setSavedMsg(null);
    setSaving(true);
    try {
      const updated = await apiFetch<ProfilePayload>("/profile", {
        method: "PATCH",
        body: JSON.stringify({
          display_name: displayName,
          headline: headline.trim() || null,
          bio: bio.trim() || null,
          location: location.trim() || null,
          portfolio_url: portfolioUrl.trim() || null,
          is_accepting_learners: accepting,
          preferred_teaching_mode: teachingMode,
          show_score_on_public_credential: showScore,
        }),
      });
      setProfile(updated);
      setSavedMsg("Profile saved.");
      await refresh();
    } catch (err) {
      setSaveError(err instanceof ApiClientError ? err.message : "Could not save profile.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell title="Profile & Status">
      {loading ? (
        <p className="text-sm text-slate-600" aria-busy="true">
          Loading profile...
        </p>
      ) : loadError ? (
        <div
          className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-900"
          role="alert"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{loadError}</span>
        </div>
      ) : profile ? (
        <div className="space-y-6">
          <AccountStatusStrip statuses={profile.statuses} />

          <form
            onSubmit={handleSave}
            className="space-y-5 rounded-2xl border border-slate-200/90 bg-white transition-all duration-200 p-6"
          >
            <div>
              <h2 className="text-base font-semibold text-obsidian">Public &amp; Learning Profile</h2>
              <p className="mt-0.5 text-xs text-slate-600">
                Your email ({profile.email}) and full name ({profile.full_name}) stay private and
                never appear on public credential verification links.
              </p>
            </div>

            {savedMsg ? (
              <div
                className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-900"
                role="status"
              >
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                <span>{savedMsg}</span>
              </div>
            ) : null}

            {saveError ? (
              <div
                className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900"
                role="alert"
              >
                <AlertCircle className="h-4 w-4" aria-hidden="true" />
                <span>{saveError}</span>
              </div>
            ) : null}

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="display_name" className="block text-sm font-medium text-slate-700">
                  Public display alias
                </label>
                <input
                  id="display_name"
                  type="text"
                  required
                  minLength={2}
                  maxLength={80}
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="location" className="block text-sm font-medium text-slate-700">
                  Location
                </label>
                <input
                  id="location"
                  type="text"
                  maxLength={120}
                  value={location}
                  onChange={(e) => setLocation(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="headline" className="block text-sm font-medium text-slate-700">
                Headline
              </label>
              <input
                id="headline"
                type="text"
                maxLength={160}
                value={headline}
                onChange={(e) => setHeadline(e.target.value)}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div>
              <label htmlFor="bio" className="block text-sm font-medium text-slate-700">
                Bio
              </label>
              <textarea
                id="bio"
                rows={3}
                maxLength={2000}
                value={bio}
                onChange={(e) => setBio(e.target.value)}
                className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="portfolio_url" className="block text-sm font-medium text-slate-700">
                  Portfolio URL
                </label>
                <input
                  id="portfolio_url"
                  type="url"
                  placeholder="https://..."
                  value={portfolioUrl}
                  onChange={(e) => setPortfolioUrl(e.target.value)}
                  className="mt-1 block w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label htmlFor="teaching_mode" className="block text-sm font-medium text-slate-700">
                  Preferred SkillBarter mode
                </label>
                <select
                  id="teaching_mode"
                  value={teachingMode}
                  onChange={(e) =>
                    setTeachingMode(e.target.value as "credits" | "direct_exchange" | "both")
                  }
                  className="mt-1 block w-full rounded-xl border border-slate-300 bg-white px-3.5 transition-colors hover:bg-subtle py-2 text-sm"
                >
                  <option value="both">Time credits or direct exchange</option>
                  <option value="credits">Time credits only</option>
                  <option value="direct_exchange">Direct exchange only</option>
                </select>
              </div>
            </div>

            <div className="space-y-2.5 border-t border-slate-100 pt-4 text-sm text-slate-700">
              <label className="flex items-center gap-2.5">
                <input
                  type="checkbox"
                  checked={accepting}
                  onChange={(e) => setAccepting(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-skybrand-mid"
                />
                <span>List me as accepting learners when eligible (verified score 70+)</span>
              </label>

              <label className="flex items-center gap-2.5">
                <input
                  type="checkbox"
                  checked={showScore}
                  onChange={(e) => setShowScore(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300 text-skybrand-mid"
                />
                <span>Show numeric score on public credential verification links</span>
              </label>
            </div>

            <div className="flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-2 rounded-full bg-obsidian px-5 py-2 text-sm font-semibold text-white transition-all duration-200 hover:-translate-y-0.5 hover:bg-obsidian-soft disabled:opacity-60"
              >
                {saving ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : null}
                <span>Save changes</span>
              </button>
            </div>
          </form>

          <IdentityReviewSection
            emailVerified={profile.statuses.email_verified}
            onStatusChanged={async () => {
              await refresh();
              const refreshed = await apiFetch<ProfilePayload>("/profile");
              setProfile(refreshed);
            }}
          />
        </div>
      ) : null}
    </AppShell>
  );
}

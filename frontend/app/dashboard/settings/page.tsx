"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  User, Github, ShieldAlert, Loader2, Check, Trash2, Link2, Unlink, Info, ExternalLink, Database,
} from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Label } from "@/components/ui/input";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import { loadProjects } from "@/lib/data";
import { initials } from "@/lib/utils";
import type { Project } from "@/lib/types";

function Toggle({ on, onChange, label, desc }: {
  on: boolean; onChange: (v: boolean) => void; label: string; desc: string;
}) {
  return (
    <div className="flex items-start justify-between gap-4 py-3">
      <div>
        <p className="text-sm font-medium">{label}</p>
        <p className="text-xs text-muted-foreground">{desc}</p>
      </div>
      <button
        type="button" role="switch" aria-checked={on}
        onClick={() => onChange(!on)}
        className={`relative mt-1 h-5 w-9 shrink-0 rounded-full transition-colors ${on ? "bg-foreground" : "bg-border"}`}
      >
        <span className={`absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-all ${on ? "left-[18px]" : "left-0.5"}`} />
      </button>
    </div>
  );
}

export default function SettingsPage() {
  const { user, signOut, deleteAccount } = useAuth();
  const router = useRouter();

  // profile
  const [fullName, setFullName] = useState("");
  const [headline, setHeadline] = useState("");
  const [profileSaved, setProfileSaved] = useState(false);
  const [savingProfile, setSavingProfile] = useState(false);
  const [synced, setSynced] = useState(false);

  // github
  const [ghStatus, setGhStatus] = useState<{ connected: boolean; username: string | null } | null>(null);
  const [ghToken, setGhToken] = useState("");
  const [ghBusy, setGhBusy] = useState(false);
  const [ghError, setGhError] = useState<string | null>(null);
  const [ghFormOpen, setGhFormOpen] = useState(false);

  // supabase
  type SbStatus = { connected: boolean; url_masked: string | null; buckets: { name: string; classes: Record<string, number> }[]; bound?: { project_id: string; project_name: string } | null; error?: string };
  const [sbStatus, setSbStatus] = useState<SbStatus | null>(null);
  const [sbUrl, setSbUrl] = useState("");
  const [sbKey, setSbKey] = useState("");
  const [sbBusy, setSbBusy] = useState(false);
  const [sbError, setSbError] = useState<string | null>(null);
  const [sbFormOpen, setSbFormOpen] = useState(false);

  // privacy toggles
  const [privacy, setPrivacy] = useState({ store_code: true, llm_consent: false, analytics: false });

  // danger zone
  const [projects, setProjects] = useState<Project[]>([]);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [confirmDeleteAccount, setConfirmDeleteAccount] = useState(false);

  useEffect(() => {
    if (user) setFullName(user.full_name || "");
    try {
      const raw = localStorage.getItem("projectiq_privacy");
      if (raw) setPrivacy(JSON.parse(raw));
      setHeadline(localStorage.getItem("projectiq_headline") || "");
    } catch { /* ignore */ }
    api.getSettings().then((s) => {
      setSynced(true);
      if (s.profile.full_name) setFullName(s.profile.full_name);
      if (s.profile.headline) setHeadline(s.profile.headline);
    }).catch(() => setSynced(false));
    api.githubStatus().then(setGhStatus).catch(() => setGhStatus({ connected: false, username: null }));
    api.supabaseStatus().then(setSbStatus).catch(() => setSbStatus({ connected: false, url_masked: null, buckets: [] }));
    loadProjects().then(setProjects).catch(() => setProjects([]));
  }, [user]);

  async function saveProfile(e: React.FormEvent) {
    e.preventDefault();
    setSavingProfile(true);
    localStorage.setItem("projectiq_headline", headline);
    try {
      await api.updateProfile({ full_name: fullName, headline });
      setSynced(true);
    } catch { /* kept locally */ }
    setSavingProfile(false);
    setProfileSaved(true);
    setTimeout(() => setProfileSaved(false), 1800);
  }

  function savePrivacy(next: typeof privacy) {
    setPrivacy(next);
    localStorage.setItem("projectiq_privacy", JSON.stringify(next));
  }

  async function connectGithub() {
    if (!ghToken.trim()) { setGhError("Paste your token first — see the steps below."); return; }
    setGhBusy(true); setGhError(null);
    try {
      const r = await api.githubSaveToken(ghToken.trim());
      setGhStatus({ connected: true, username: r.username });
      setGhToken("");
      setGhFormOpen(false);
    } catch (e: any) {
      setGhError(e?.message || "Couldn't verify that token with GitHub — check it and try again.");
    } finally {
      setGhBusy(false);
    }
  }

  async function disconnectGithub() {
    setGhBusy(true);
    try { await api.githubDisconnect(); } catch { /* ignore */ }
    setGhStatus({ connected: false, username: null });
    setGhBusy(false);
  }

  async function connectSupabase() {
    setSbBusy(true); setSbError(null);
    try {
      const r = await api.supabaseConnect(sbUrl.trim(), sbKey.trim());
      setSbStatus(r);
      setSbKey("");
      setSbFormOpen(false);
    } catch (e) {
      setSbError(e instanceof Error ? e.message : "Connection failed.");
    } finally {
      setSbBusy(false);
    }
  }

  async function disconnectSupabase() {
    setSbBusy(true);
    try { await api.supabaseDisconnect(); } catch { /* ignore */ }
    setSbStatus({ connected: false, url_masked: null, buckets: [] });
    setSbBusy(false);
  }

  async function deleteProject(p: Project) {
    if (!confirm(`Delete "${p.name}"? Its analyses, metrics and bullets will be permanently removed.`)) return;
    setDeleting(p.id);
    try { await api.deleteProject(p.id); } catch { /* demo: local removal only */ }
    setProjects((prev) => prev.filter((x) => x.id !== p.id));
    setDeleting(null);
  }

  async function onDeleteAccount() {
    await deleteAccount();
    router.push("/");
  }

  return (
    <>
      <PageHeader title="Settings" description="Profile, connections, privacy, and account controls." />

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Profile */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2"><User size={15} /> Profile</CardTitle>
            <CardDescription>{synced ? "Saved to your account." : "Saved locally — connects to your account when the service is reachable."}</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="mb-4 flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-secondary text-sm font-semibold">
                {initials(fullName || user?.email)}
              </div>
              <div>
                <p className="text-sm font-medium">{fullName || "Unnamed user"}</p>
                <p className="text-xs text-muted-foreground">{user?.email}</p>
              </div>
            </div>
            <form onSubmit={saveProfile} className="space-y-3">
              <div className="space-y-1.5">
                <Label htmlFor="fullname">Full name</Label>
                <Input id="fullname" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Ada Lovelace" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="headline">Resume headline</Label>
                <Input id="headline" value={headline} onChange={(e) => setHeadline(e.target.value)} placeholder="ML engineer focused on measurable impact" />
              </div>
              <div className="flex items-center gap-3">
                <Button type="submit" size="sm" disabled={savingProfile}>
                  {savingProfile ? <Loader2 size={13} className="animate-spin" /> : <Check size={13} />} Save
                </Button>
                {profileSaved && <span className="text-xs text-emerald-600">Saved</span>}
              </div>
            </form>
          </CardContent>
        </Card>

        {/* GitHub */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2"><Github size={15} /> Connected accounts</CardTitle>
            <CardDescription>Connect once — then all your repositories appear in Add Project.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between rounded-xl border border-border p-4">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-secondary">
                  <Github size={16} />
                </div>
                <div>
                  <p className="text-sm font-medium">GitHub</p>
                  <p className="text-xs text-muted-foreground">
                    {ghStatus === null
                      ? "Checking…"
                      : ghStatus.connected
                        ? `Connected as ${ghStatus.username || "github"}`
                        : "Not connected"}
                  </p>
                </div>
              </div>
              {ghStatus === null ? null : ghStatus.connected ? (
                <Button size="sm" variant="outline" onClick={disconnectGithub} disabled={ghBusy}>
                  <Unlink size={13} /> Disconnect
                </Button>
              ) : (
                <Button size="sm" onClick={() => setGhFormOpen((o) => !o)}>
                  <Link2 size={13} /> Connect
                </Button>
              )}
            </div>

            {ghFormOpen && !ghStatus?.connected && (
              <div className="mt-4 space-y-3 rounded-xl border border-border bg-secondary/40 p-4">
                <ol className="list-decimal space-y-1 pl-4 text-xs leading-relaxed text-muted-foreground">
                  <li>
                    Open{" "}
                    <a href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noreferrer" className="font-medium text-foreground hover:underline">
                      GitHub → Fine-grained token <ExternalLink size={11} className="inline" />
                    </a>
                  </li>
                  <li>Repository access: <strong>All repositories</strong> (or pick specific ones)</li>
                  <li>Permissions → Repository permissions → <strong>Contents: Read-only</strong> — nothing else needed</li>
                  <li>Generate, copy the token, paste it below</li>
                </ol>
                <div className="flex gap-2">
                  <Input
                    type="password" placeholder="github_pat_… or ghp_…"
                    value={ghToken} onChange={(e) => setGhToken(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter") connectGithub(); }}
                  />
                  <Button onClick={connectGithub} disabled={ghBusy}>
                    {ghBusy ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />} Save
                  </Button>
                </div>
                {ghError && <p className="text-xs text-destructive">{ghError}</p>}
                <p className="flex items-start gap-1.5 text-[11px] text-muted-foreground">
                  <Info size={12} className="mt-0.5 shrink-0" />
                  The token stays on the server (encrypted) and is never shown back to the browser. It grants read-only access only — you can disconnect anytime.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Supabase */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2"><Database size={15} /> Data sources</CardTitle>
            <CardDescription>Connect your app&apos;s Supabase — ProjectIQ auto-measures committed samples during analysis. Zero manual steps after connecting.</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex items-center justify-between rounded-xl border border-border p-4">
              <div className="flex items-center gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-secondary">
                  <Database size={16} />
                </div>
                <div>
                  <p className="text-sm font-medium">Supabase Storage</p>
                  <p className="text-xs text-muted-foreground">
                    {sbStatus === null
                      ? "Checking…"
                      : sbStatus.connected
                        ? `Connected (${sbStatus.url_masked || "project"})`
                        : "Not connected"}
                  </p>
                </div>
              </div>
              {sbStatus === null ? null : sbStatus.connected ? (
                <Button size="sm" variant="outline" onClick={disconnectSupabase} disabled={sbBusy}>
                  <Unlink size={13} /> Disconnect
                </Button>
              ) : (
                <Button size="sm" onClick={() => setSbFormOpen((o) => !o)}>
                  <Link2 size={13} /> Connect
                </Button>
              )}
            </div>

            {sbStatus?.connected && sbStatus.buckets.length > 0 && (
              <div className="mt-3 rounded-xl border border-border bg-secondary/40 p-3 text-xs text-muted-foreground">
                <p className="font-medium text-foreground">Measurable data found:</p>
                {sbStatus.bound && (
                  <p className="mt-1">
                    🔒 Data belongs to: <span className="font-medium text-foreground">{sbStatus.bound.project_name}</span> —
                    these samples are measured only for that project&apos;s analyses. Disconnect &amp; reconnect to rebind.
                  </p>
                )}
                <ul className="mt-1 space-y-0.5">
                  {sbStatus.buckets.map((b) => (
                    <li key={b.name}>
                      🪣 <span className="font-mono">{b.name}</span>
                      {Object.keys(b.classes).length > 0
                        ? ` — ${Object.keys(b.classes).length} class folders (${Object.entries(b.classes).slice(0, 4).map(([k, v]) => `${k}: ${v}`).join(", ")}${Object.keys(b.classes).length > 4 ? ", …" : ""})`
                        : " — no class folders yet"}
                    </li>
                  ))}
                </ul>
                <p className="mt-1.5">Next analysis automatically ingests samples from these folders and benchmarks them (green &quot;Measured&quot; badge).</p>
              </div>
            )}
            {sbStatus?.connected && sbStatus.buckets.length === 0 && (
              <p className="mt-3 text-xs text-muted-foreground">Connected, but no storage buckets found. Upload class folders (one folder per person/category) to Storage.</p>
            )}
            {sbStatus?.error && <p className="mt-3 text-xs text-destructive">{sbStatus.error} — disconnect and reconnect to fix.</p>}

            {sbFormOpen && !sbStatus?.connected && (
              <div className="mt-4 space-y-3 rounded-xl border border-border bg-secondary/40 p-4">
                <ol className="list-decimal space-y-1 pl-4 text-xs leading-relaxed text-muted-foreground">
                  <li>Open <a href="https://supabase.com/dashboard" target="_blank" rel="noreferrer" className="font-medium text-foreground hover:underline">supabase.com/dashboard <ExternalLink size={11} className="inline" /></a> → your project</li>
                  <li>⚙️ Project Settings → API → copy <strong>Project URL</strong></li>
                  <li>Same page → <strong>service_role secret</strong> → copy (keep it private)</li>
                  <li>Paste both below — ProjectIQ only downloads small media samples (wav/png/jpg) for measurement</li>
                </ol>
                <Input
                  placeholder="https://xxxx.supabase.co"
                  value={sbUrl} onChange={(e) => setSbUrl(e.target.value)}
                />
                <div className="flex gap-2">
                  <Input
                    type="password" placeholder="service_role key (eyJ…)"
                    value={sbKey} onChange={(e) => setSbKey(e.target.value)}
                    onKeyDown={(e) => { if (e.key === "Enter") connectSupabase(); }}
                  />
                  <Button onClick={connectSupabase} disabled={sbBusy || !sbUrl.trim() || !sbKey.trim()}>
                    {sbBusy ? <Loader2 size={14} className="animate-spin" /> : <Check size={14} />} Save
                  </Button>
                </div>
                {sbError && <p className="text-xs text-destructive">{sbError}</p>}
                <p className="flex items-start gap-1.5 text-[11px] text-muted-foreground">
                  <Info size={12} className="mt-0.5 shrink-0" />
                  Key is stored encrypted on the server and never shown back to the browser. Only Storage files (≤15 MB each, ~120 files max per analysis) are downloaded. Disconnect anytime.
                </p>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Privacy */}
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2"><ShieldAlert size={15} /> Privacy &amp; data</CardTitle>
            <CardDescription>You own your code and data. Controls apply to how it&apos;s processed.</CardDescription>
          </CardHeader>
          <CardContent className="divide-y divide-border/60 [&>div:first-child]:pt-0 [&>div:last-child]:pb-0">
            <Toggle
              on={privacy.store_code}
              onChange={(v) => savePrivacy({ ...privacy, store_code: v })}
              label="Store extracted project files"
              desc="Keep files so analyses can be re-run. Disable to delete files after each analysis."
            />
            <Toggle
              on={privacy.llm_consent}
              onChange={(v) => savePrivacy({ ...privacy, llm_consent: v })}
              label="Allow LLM processing of code summaries"
              desc="Required for narrative summaries and AI resume bullets. Off = only deterministic, local analysis."
            />
            <Toggle
              on={privacy.analytics}
              onChange={(v) => savePrivacy({ ...privacy, analytics: v })}
              label="Product analytics"
              desc="Anonymous usage events. Never includes your code or project content."
            />
          </CardContent>
        </Card>

        {/* Danger zone */}
        <Card className="border-destructive/25">
          <CardHeader className="pb-3">
            <CardTitle className="flex items-center gap-2 text-destructive"><Trash2 size={15} /> Danger zone</CardTitle>
            <CardDescription>Irreversible actions. Please be certain.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <p className="mb-2 text-xs font-medium text-muted-foreground">Delete a project</p>
              {projects.length === 0 ? (
                <p className="text-xs text-muted-foreground">No projects to delete.</p>
              ) : (
                <div className="space-y-1.5">
                  {projects.map((p) => (
                    <div key={p.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2">
                      <span className="truncate text-xs font-medium">{p.name}</span>
                      <Button size="sm" variant="ghost" className="h-7 text-destructive hover:text-destructive" onClick={() => deleteProject(p)} disabled={deleting === p.id}>
                        {deleting === p.id ? <Loader2 size={12} className="animate-spin" /> : <Trash2 size={12} />} Delete
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="rounded-lg border border-destructive/20 bg-destructive/5 p-3">
              <p className="text-xs font-medium text-destructive">Delete account</p>
              <p className="mt-1 text-[11px] text-muted-foreground">
                Removes your profile, projects, analyses, metrics and bullets. Uploaded code is erased permanently.
              </p>
              {confirmDeleteAccount ? (
                <div className="mt-2 flex gap-2">
                  <Button size="sm" variant="destructive" onClick={onDeleteAccount}>Yes, permanently delete</Button>
                  <Button size="sm" variant="ghost" onClick={() => setConfirmDeleteAccount(false)}>Cancel</Button>
                </div>
              ) : (
                <Button size="sm" variant="outline" className="mt-2 border-destructive/30 text-destructive" onClick={() => setConfirmDeleteAccount(true)}>
                  Delete account
                </Button>
              )}
            </div>
          </CardContent>
        </Card>
      </div>

      <div className="mt-6 flex justify-end">
        <Button variant="ghost" size="sm" onClick={async () => { await signOut(); router.push("/"); }}>
          Sign out
        </Button>
      </div>
    </>
  );
}

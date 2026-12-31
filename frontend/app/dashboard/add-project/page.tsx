"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Github, Upload, FolderOpen, FileEdit, Loader2, CheckCircle2, AlertCircle,
  ArrowRight, ShieldCheck, X, Search, RefreshCw, Settings as SettingsIcon,
} from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input, Textarea, Select, Label } from "@/components/ui/input";
import { api } from "@/lib/api";
import { CATEGORY_LABELS } from "@/lib/utils";
import type { AnalysisSummary, Project, RepoInfo } from "@/lib/types";

type Method = "zip" | "github" | "manual";

const METHODS: { id: Method; title: string; desc: string; icon: any }[] = [
  { id: "zip", title: "ZIP or folder", desc: "Upload a .zip (up to 200 MB) or pick a whole folder — we pack it for you.", icon: Upload },
  { id: "github", title: "GitHub repo", desc: "Connect once in Settings and see all your repositories, or analyze any public repo instantly.", icon: Github },
  { id: "manual", title: "Manual details", desc: "Paste key files or describe the stack for a lighter analysis.", icon: FileEdit },
];

const MAX_ZIP_MB = 200;
const SKIP_DIRS = new Set(["node_modules", ".git", ".next", ".venv", "venv", "dist", "build", "__pycache__"]);

function ResultSuccess({ analysis, project }: { analysis: AnalysisSummary; project: Project }) {
  return (
    <Card className="border-emerald-200 bg-emerald-50/50 p-6 animate-scale-in">
      <div className="flex items-center gap-3">
        <CheckCircle2 size={22} className="text-emerald-600" />
        <div>
          <h3 className="font-semibold">Analysis complete</h3>
          <p className="text-sm text-muted-foreground">
            {project.name} · detected as <strong>{CATEGORY_LABELS[project.category] || project.category}</strong>
            {" "}· {analysis.metrics.length} metrics · {analysis.code_quality.files_analyzed ?? "—"} files
          </p>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button size="sm" onClick={() => window.location.href = `/dashboard/projects/${project.id}/metrics`}>
          View metrics dashboard <ArrowRight size={14} />
        </Button>
        <Button size="sm" variant="outline" onClick={() => window.location.href = `/dashboard/projects/${project.id}/resume`}>
          Generate resume bullets
        </Button>
        <Button size="sm" variant="ghost" onClick={() => window.location.href = "/dashboard"}>
          Back to dashboard
        </Button>
      </div>
    </Card>
  );
}

export default function AddProjectPage() {
  const [method, setMethod] = useState<Method>("zip");

  // shared state
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ analysis: AnalysisSummary; project: Project } | null>(null);

  // ZIP state
  const [file, setFile] = useState<File | null>(null);
  const [zipName, setZipName] = useState("");
  const [packing, setPacking] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);

  // Turn the hidden input into a real folder picker (returns every file under
  // the chosen folder with webkitRelativePath). Set via effect: React/TS have
  // no first-class prop for webkitdirectory.
  useEffect(() => {
    folderInput.current?.setAttribute("webkitdirectory", "");
    folderInput.current?.setAttribute("directory", "");
  }, []);

  // GitHub state
  const [ghStatus, setGhStatus] = useState<{ connected: boolean; username: string | null } | null>(null);
  const [repos, setRepos] = useState<RepoInfo[] | null>(null);
  const [repoSearch, setRepoSearch] = useState("");
  const [repoInput, setRepoInput] = useState("");
  const [repoResult, setRepoResult] = useState<{ analysis: AnalysisSummary; project: Project } | null>(null);
  const [repoBusy, setRepoBusy] = useState(false);
  const [repoError, setRepoError] = useState<string | null>(null);

  // Manual state
  const [form, setForm] = useState({
    name: "", description: "", category: "other_software",
    stack: "", githubUrl: "", code: "",
  });
  const [manualError, setManualError] = useState<string | null>(null);
  const [manualBusy, setManualBusy] = useState(false);

  // GitHub status once
  useEffect(() => {
    api.githubStatus().then(setGhStatus).catch(() => setGhStatus({ connected: false, username: null }));
  }, []);

  const acceptFile = useCallback((f: File) => {
    setError(null);
    if (!f.name.toLowerCase().endsWith(".zip")) {
      setError("Only .zip files are accepted — for a folder, use the “Choose folder” button and we'll pack it for you.");
      return;
    }
    if (f.size > MAX_ZIP_MB * 1024 * 1024) {
      setError(`File too large. Maximum ${MAX_ZIP_MB} MB.`);
      return;
    }
    setFile(f);
    setZipName((n) => n || f.name.replace(/\.zip$/i, ""));
  }, []);

  /** Pack a whole folder in the browser (skips node_modules, .git, etc.) */
  async function handleFolderPicked(fileList: FileList) {
    setError(null); setPacking(true); setFile(null);
    try {
      const JSZip = (await import("jszip")).default;
      const zip = new JSZip();
      let count = 0;
      const rootName = (fileList[0] as any)?.webkitRelativePath?.split("/")[0] || "folder-project";
      for (const f of Array.from(fileList)) {
        const rel: string = (f as any).webkitRelativePath || f.name;
        const parts = rel.split("/");
        if (parts.slice(0, -1).some((seg) => SKIP_DIRS.has(seg))) continue;
        if (f.size > 20 * 1024 * 1024) continue; // skip huge single files
        zip.file(rel, f);
        count++;
      }
      if (count === 0) {
        setError("No usable files found in that folder (skipped node_modules/.git/etc.).");
        return;
      }
      const blob = await zip.generateAsync({ type: "blob", compression: "DEFLATE" });
      if (blob.size > MAX_ZIP_MB * 1024 * 1024) {
        setError(`Packed folder is ${(blob.size / 1024 / 1024).toFixed(0)} MB — above the ${MAX_ZIP_MB} MB limit. Remove large assets and try again.`);
        return;
      }
      setFile(new File([blob], `${rootName}.zip`, { type: "application/zip" }));
      setZipName((n) => n || rootName);
    } catch {
      setError("Couldn't pack that folder — try zipping it manually and uploading the .zip.");
    } finally {
      setPacking(false);
    }
  }

  async function analyzeZip() {
    if (!file) return;
    setBusy(true); setError(null); setResult(null);
    try {
      const r = await api.analyzeZip(file, zipName || undefined);
      setResult({ analysis: r.analysis, project: r.project });
    } catch (e: any) {
      setError(e?.message ? `Analysis failed: ${e.message}` : "Analysis is temporarily unavailable — please try again in a few minutes.");
    } finally {
      setBusy(false);
    }
  }

  async function analyzeRepo(fullName: string) {
    if (!fullName) return;
    setRepoBusy(true); setRepoError(null); setRepoResult(null);
    try {
      const r = await api.analyzeGitHub(fullName);
      setRepoResult({ analysis: r.analysis, project: r.project });
    } catch (e: any) {
      const msg = typeof e?.message === "string" ? e.message : "";
      setRepoError(msg ? `Repository analysis failed: ${msg}` : "The service is temporarily unavailable — please try again in a few minutes.");
    } finally {
      setRepoBusy(false);
    }
  }

  function loadRepos() {
    setRepos(null); setRepoError(null);
    api.githubRepos()
      .then((r) => setRepos(r.repos))
      .catch((e) => setRepoError(e?.message || "Couldn't load repositories — connect GitHub in Settings first."));
  }

  async function submitManual(e: React.FormEvent) {
    e.preventDefault();
    setManualError(null);
    if (!form.name.trim()) { setManualError("Project name is required."); return; }
    setManualBusy(true);
    try {
      const r = await api.analyzeManual({
        name: form.name.trim(),
        description: form.description.trim(),
        category: form.category,
        stack: form.stack.trim(),
        github_url: form.githubUrl.trim() || undefined,
        code_files: form.code.trim()
          ? [{ path: "pasted_code.txt", content: form.code }]
          : undefined,
      });
      setResult({ analysis: r.analysis, project: r.project });
    } catch (e: any) {
      setManualError(e?.message || "Analysis is temporarily unavailable — please try again in a few minutes.");
    } finally {
      setManualBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Add Project"
        description="Connect a repository, upload a ZIP or folder, or enter details. The detection engine picks the right analyzers."
      />

      {result && <div className="mb-6"><ResultSuccess analysis={result.analysis} project={result.project} /></div>}

      {/* Method selector */}
      <div className="grid gap-3 sm:grid-cols-3">
        {METHODS.map((m) => (
          <button
            key={m.id}
            onClick={() => { setMethod(m.id); setError(null); }}
            className={`rounded-xl border p-4 text-left transition-all ${
              method === m.id
                ? "border-foreground/60 bg-secondary shadow-sm"
                : "border-border bg-white hover:border-foreground/25 hover:card-shadow-hover"
            }`}
          >
            <div className="flex items-center justify-between">
              <div className={`flex h-9 w-9 items-center justify-center rounded-lg ${method === m.id ? "bg-foreground text-background" : "bg-secondary"}`}>
                <m.icon size={16} />
              </div>
              {method === m.id && <CheckCircle2 size={16} className="text-foreground" />}
            </div>
            <h3 className="mt-3 text-sm font-semibold">{m.title}</h3>
            <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{m.desc}</p>
          </button>
        ))}
      </div>

      <Card className="mt-6 p-6">
        {/* ---------- ZIP / FOLDER ---------- */}
        {method === "zip" && (
          <div className="animate-fade-in">
            <div
              onDragOver={(e) => { e.preventDefault(); setDragOver(true); }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault(); setDragOver(false);
                const f = e.dataTransfer.files?.[0];
                if (f) acceptFile(f);
              }}
              onClick={() => fileInput.current?.click()}
              className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors ${
                dragOver ? "border-foreground bg-secondary" : "border-border hover:border-foreground/40 hover:bg-secondary/50"
              }`}
            >
              <input
                ref={fileInput} type="file" accept=".zip" className="hidden"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) acceptFile(f); }}
              />
              <input
                ref={folderInput} type="file" className="hidden"
                onChange={(e) => { const files = e.target.files; if (files && files.length) handleFolderPicked(files); }}
              />
              {packing ? (
                <>
                  <Loader2 size={24} className="animate-spin text-muted-foreground" />
                  <p className="mt-3 text-sm font-medium">Packing your folder…</p>
                </>
              ) : file ? (
                <>
                  <div className="flex items-center gap-2 rounded-lg border border-border bg-white px-3 py-2">
                    <FolderOpen size={16} />
                    <span className="text-sm font-medium">{file.name}</span>
                    <span className="text-xs text-muted-foreground">({(file.size / 1024 / 1024).toFixed(1)} MB)</span>
                    <button
                      onClick={(e) => { e.stopPropagation(); setFile(null); if (fileInput.current) fileInput.current.value = ""; }}
                      className="ml-1 text-muted-foreground hover:text-foreground"
                    >
                      <X size={14} />
                    </button>
                  </div>
                  <p className="mt-3 text-xs text-muted-foreground">Click to choose a different file or folder</p>
                </>
              ) : (
                <>
                  <Upload size={24} className="text-muted-foreground" />
                  <p className="mt-3 text-sm font-medium">Drop a .zip here, or click to browse</p>
                  <p className="mt-1 text-xs text-muted-foreground">Up to {MAX_ZIP_MB} MB · extracted with path-traversal protection</p>
                </>
              )}
            </div>

            <div className="mt-3 flex items-center gap-3">
              <Button variant="outline" size="sm" onClick={() => folderInput.current?.click()} disabled={packing}>
                <FolderOpen size={14} /> Choose folder (we pack it)
              </Button>
              <p className="text-[11px] text-muted-foreground">
                node_modules, .git and build folders are skipped automatically.
              </p>
            </div>

            {file && (
              <div className="mt-4 space-y-1.5">
                <Label htmlFor="pname">Project name</Label>
                <Input id="pname" value={zipName} onChange={(e) => setZipName(e.target.value)} placeholder="My awesome project" />
              </div>
            )}

            {error && (
              <div className="mt-4 flex items-center gap-2 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2 text-sm text-destructive">
                <AlertCircle size={15} /> {error}
              </div>
            )}

            <div className="mt-4 flex items-center justify-between">
              <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                <ShieldCheck size={13} /> Your code is analyzed statically — never executed.
              </p>
              <Button onClick={analyzeZip} disabled={!file || busy || packing}>
                {busy ? (<><Loader2 size={15} className="animate-spin" /> Analyzing…</>) : (<>Analyze <ArrowRight size={15} /></>)}
              </Button>
            </div>
          </div>
        )}

        {/* ---------- GITHUB ---------- */}
        {method === "github" && (
          <div className="animate-fade-in">
            {/* direct public repo input — always available */}
            <div className="mb-6">
              <h3 className="text-sm font-semibold">Analyze a public repository now</h3>
              <p className="mt-1 text-xs text-muted-foreground">
                Enter <strong>owner/name</strong> — works instantly for public repos. Private repos need a connected account (below).
              </p>
              <div className="mt-3 flex gap-2">
                <Input
                  value={repoInput}
                  onChange={(e) => setRepoInput(e.target.value)}
                  placeholder="owner/repo — e.g. pallets/flask"
                  onKeyDown={(e) => { if (e.key === "Enter" && repoInput.trim()) { e.preventDefault(); analyzeRepo(repoInput.trim()); } }}
                />
                <Button onClick={() => analyzeRepo(repoInput.trim())} disabled={repoBusy || !repoInput.trim()}>
                  {repoBusy ? (<><Loader2 size={15} className="animate-spin" /> Analyzing…</>) : (<>Analyze</>)}
                </Button>
              </div>
              {repoError && (
                <div className="mt-3 flex items-start gap-2 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2 text-sm text-destructive">
                  <AlertCircle size={15} className="mt-0.5 shrink-0" /> {repoError}
                </div>
              )}
              {repoResult && <div className="mt-3"><ResultSuccess analysis={repoResult.analysis} project={repoResult.project} /></div>}
            </div>

            <div className="border-t border-border pt-6">
              <h3 className="text-sm font-semibold">Your repositories</h3>
              {ghStatus === null ? (
                <p className="mt-2 text-sm text-muted-foreground">Checking GitHub connection…</p>
              ) : !ghStatus.connected ? (
                <div className="mt-3 rounded-xl border border-border bg-secondary/40 p-5">
                  <div className="flex items-start gap-3">
                    <Github size={18} className="mt-0.5" />
                    <div className="flex-1">
                      <p className="text-sm font-medium">Connect GitHub to see all your repositories</p>
                      <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                        One-time setup: create a read-only token on GitHub (Settings → Developer settings →
                        Fine-grained tokens → <em>All repositories</em> → <em>Contents: Read-only</em>) and paste it in
                        Settings → Connected accounts. Takes a minute, works for public + private repos.
                      </p>
                      <Button size="sm" variant="outline" className="mt-3" onClick={() => window.location.href = "/dashboard/settings"}>
                        <SettingsIcon size={14} /> Go to Settings → Connect GitHub
                      </Button>
                    </div>
                  </div>
                </div>
              ) : (
                <>
                  <div className="mt-3 flex items-center justify-between">
                    <p className="text-xs text-muted-foreground">
                      Connected as <strong>{ghStatus.username || "github"}</strong>
                    </p>
                    <Button size="sm" variant="ghost" onClick={loadRepos} disabled={repoBusy}>
                      <RefreshCw size={13} className={repoBusy ? "animate-spin" : ""} /> Load repositories
                    </Button>
                  </div>
                  {repos !== null && (
                    <div className="mt-3 flex items-center gap-2">
                      <Search size={14} className="text-muted-foreground" />
                      <Input value={repoSearch} onChange={(e) => setRepoSearch(e.target.value)} placeholder="Filter repositories…" className="h-8 text-xs" />
                    </div>
                  )}
                  {repos === null ? (
                    <p className="mt-3 text-sm text-muted-foreground">
                      Click <strong>Load repositories</strong> to list everything this account can access.
                    </p>
                  ) : repos.length === 0 ? (
                    <p className="mt-3 text-sm text-muted-foreground">No repositories accessible with this token — check its repository access on GitHub.</p>
                  ) : (
                    <div className="mt-3 max-h-80 space-y-2 overflow-y-auto pr-1">
                      {repos
                        .filter((r) => r.full_name.toLowerCase().includes(repoSearch.toLowerCase()))
                        .map((r) => (
                          <button
                            key={r.id}
                            disabled={repoBusy}
                            onClick={() => analyzeRepo(r.full_name)}
                            className="flex w-full items-center justify-between gap-3 rounded-xl border border-border bg-white px-4 py-3 text-left transition-all hover:border-foreground/30 hover:card-shadow-hover disabled:opacity-50"
                          >
                            <div className="min-w-0">
                              <div className="flex items-center gap-2">
                                <Github size={14} className="shrink-0" />
                                <span className="truncate text-sm font-medium">{r.full_name}</span>
                                {r.private && <span className="rounded-full bg-secondary px-2 py-0.5 text-[10px] text-muted-foreground">private</span>}
                              </div>
                              <p className="mt-0.5 truncate text-xs text-muted-foreground">
                                {r.description || "No description"} · {r.language || "unknown language"}
                              </p>
                            </div>
                            <span className="shrink-0 text-xs font-medium text-muted-foreground">
                              {repoBusy ? <Loader2 size={14} className="animate-spin" /> : "Analyze →"}
                            </span>
                          </button>
                        ))}
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        )}

        {/* ---------- MANUAL ---------- */}
        {method === "manual" && (
          <form onSubmit={submitManual} className="animate-fade-in space-y-4">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="mname">Project name *</Label>
                <Input id="mname" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Churn prediction API" />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="mcat">Category</Label>
                <Select id="mcat" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                  <option value="auto">Auto-detect</option>
                  {Object.entries(CATEGORY_LABELS).map(([v, l]) => (
                    <option key={v} value={v}>{l}</option>
                  ))}
                </Select>
              </div>
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="mdesc">Description</Label>
              <Textarea id="mdesc" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="What does the project do?" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="mstack">Technology stack</Label>
              <Input id="mstack" value={form.stack} onChange={(e) => setForm({ ...form, stack: e.target.value })} placeholder="FastAPI, PostgreSQL, scikit-learn, Docker…" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="murl">GitHub URL <span className="text-muted-foreground">(optional)</span></Label>
              <Input id="murl" value={form.githubUrl} onChange={(e) => setForm({ ...form, githubUrl: e.target.value })} placeholder="https://github.com/you/repo" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="mcode">Paste key code <span className="text-muted-foreground">(optional — improves detection)</span></Label>
              <Textarea
                id="mcode" rows={6} className="font-mono text-xs"
                value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })}
                placeholder={"# paste your model training / API route / pipeline code here\n..."}
              />
              <p className="text-[11px] text-muted-foreground">
                Metric values are never inferred from descriptions alone — pasted code is statically analyzed and measured values come only from what can be evidenced.
              </p>
            </div>

            {manualError && (
              <div className="flex items-center gap-2 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2 text-sm text-destructive">
                <AlertCircle size={15} /> {manualError}
              </div>
            )}

            <div className="flex justify-end">
              <Button type="submit" disabled={manualBusy}>
                {manualBusy ? (<><Loader2 size={15} className="animate-spin" /> Analyzing…</>) : (<>Analyze project <ArrowRight size={15} /></>)}
              </Button>
            </div>
          </form>
        )}
      </Card>
    </>
  );
}

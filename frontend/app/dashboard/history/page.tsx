"use client";

import { useCallback, useEffect, useState } from "react";
import { History as HistoryIcon, RefreshCw, Loader2, AlertTriangle } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import { ServiceErrorCard, isAuthError } from "@/components/service-error";
import { ProjectCard } from "@/components/project-card";
import { loadProjects, loadActivity } from "@/lib/data";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/utils";
import type { Project, ActivityLog } from "@/lib/types";

const ACTION_LABELS: Record<string, string> = {
  analysis_completed: "Analysis completed",
  analysis_started: "Analysis started",
  project_created: "Project added",
  project_deleted: "Project deleted",
  bullet_generated: "Resume bullets generated",
  bullets_edited: "Resume bullet edited",
  benchmark_completed: "Benchmark finished",
  project_updated: "Project updated",
};

export default function HistoryPage() {
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [activity, setActivity] = useState<ActivityLog[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [rerunning, setRerunning] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    setProjects(null);
    Promise.all([loadProjects(), loadActivity().catch(() => [] as ActivityLog[])])
      .then(([projects, act]) => {
        setProjects(projects);
        setActivity(act);
      })
      .catch((e) => {
        const msg = e?.message || "The service is temporarily unreachable.";
        if (isAuthError(msg)) { window.location.href = "/login"; return; }
        setError(msg);
      });
  }, []);

  useEffect(() => { load(); }, [load]);

  async function rerun(p: Project) {
    setRerunning(p.id); setError(null);
    try {
      await api.rerunAnalysis(p.id);
      setProjects(await loadProjects());
    } catch (e: any) {
      setError(e?.message || "Re-analysis is temporarily unavailable — please try again in a few minutes.");
    } finally {
      setRerunning(null);
    }
  }

  if (error && projects === null) {
    return (
      <>
        <PageHeader title="Project history" description="Every analysis, rerun, and generation across your projects." />
        <ServiceErrorCard message={error} onRetry={load} />
      </>
    );
  }

  if (projects === null) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 size={22} className="animate-spin text-muted-foreground" />
      </div>
    );
  }

  return (
    <>
      <PageHeader title="Project history" description="Every analysis, rerun, and generation across your projects." />

      {error && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2 text-sm text-destructive">
          <AlertTriangle size={15} /> {error}
        </div>
      )}

      <section>
        <h2 className="mb-3 text-sm font-semibold">All projects</h2>
        {projects.length === 0 ? (
          <EmptyState
            icon={<HistoryIcon size={20} />}
            title="No history yet"
            description="Analyze your first project and every analysis, rerun and generation will be recorded here."
            action={
              <a href="/dashboard/add-project"><Button size="sm">Analyze New Project</Button></a>
            }
          />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {projects.map((p) => (
              <div key={p.id} className="space-y-1.5">
                <ProjectCard project={p} />
                <div className="flex items-center justify-between px-1">
                  <span className="text-[11px] text-muted-foreground">rerun analysis</span>
                  <Button
                    size="sm" variant="ghost" className="h-7 px-2 text-xs"
                    onClick={() => rerun(p)} disabled={rerunning === p.id}
                  >
                    {rerunning === p.id ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />} Rerun
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="mt-8">
        <h2 className="mb-3 text-sm font-semibold">Activity log</h2>
        <Card>
          <CardContent className="p-6">
            {activity.length === 0 ? (
              <p className="text-sm text-muted-foreground">Nothing recorded yet.</p>
            ) : (
              <ol className="relative space-y-5 border-l border-border pl-5">
                {activity.map((a) => (
                  <li key={a.id} className="relative">
                    <span className="absolute -left-[26px] top-1 h-2.5 w-2.5 rounded-full border-2 border-white bg-foreground/50" />
                    <p className="text-sm font-medium">{ACTION_LABELS[a.action] || a.action}</p>
                    <p className="mt-0.5 text-xs text-muted-foreground">
                      {a.metadata?.project ? `${a.metadata.project} · ` : ""}{formatDateTime(a.created_at)}
                    </p>
                    {a.metadata?.count ? <Badge variant="muted" className="mt-1 text-[10px]">× {String(a.metadata.count)}</Badge> : null}
                  </li>
                ))}
              </ol>
            )}
          </CardContent>
        </Card>
      </section>
    </>
  );
}

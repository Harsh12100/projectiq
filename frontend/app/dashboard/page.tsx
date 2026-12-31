"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FolderPlus, FolderKanban, BarChart3, Sparkles, ArrowRight } from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { ProjectCard } from "@/components/project-card";
import { ServiceErrorCard, isAuthError } from "@/components/service-error";
import { DashboardSkeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { CategoryDonut } from "@/components/charts/charts";
import { loadDashboard } from "@/lib/data";
import { CATEGORY_COLORS, formatDateTime, formatNumber } from "@/lib/utils";
import type { DashboardStats } from "@/lib/types";

const ACTION_LABELS: Record<string, string> = {
  analysis_completed: "Analysis completed",
  project_created: "Project added",
  bullet_generated: "Resume bullets generated",
  benchmark_completed: "Benchmark finished",
  project_deleted: "Project deleted",
};

export default function DashboardPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    setStats(null);
    loadDashboard()
      .then(setStats)
      .catch((e) => {
        const msg = e?.message || "The service is temporarily unreachable.";
        if (isAuthError(msg)) { window.location.href = "/login"; return; }
        setError(msg);
      });
  }, []);

  useEffect(() => { load(); }, [load]);

  if (error) {
    return (
      <>
        <PageHeader title="Dashboard" description="Your projects at a glance" />
        <ServiceErrorCard message={error} onRetry={load} />
      </>
    );
  }

  if (!stats) {
    return (
      <>
        <PageHeader title="Dashboard" description="Your projects at a glance" />
        <DashboardSkeleton />
      </>
    );
  }

  const statCards = [
    { label: "Analyzed projects", value: stats.total_projects, icon: FolderKanban, sub: "across all categories" },
    { label: "Recorded metrics", value: stats.total_metrics, icon: BarChart3, sub: "with methodology attached" },
    { label: "Resume bullets", value: stats.total_bullets, icon: Sparkles, sub: "evidence-backed" },
  ];

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Welcome back. Here's what your projects have achieved."
        action={
          <Link href="/dashboard/add-project">
            <Button><FolderPlus size={16} /> Analyze New Project</Button>
          </Link>
        }
      />

      {/* Stats */}
      <div className="grid gap-4 sm:grid-cols-3">
        {statCards.map((s) => (
          <Card key={s.label} className="p-5 transition-all hover:card-shadow-hover">
            <div className="flex items-center justify-between">
              <p className="text-sm text-muted-foreground">{s.label}</p>
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-secondary">
                <s.icon size={15} />
              </div>
            </div>
            <p className="mt-2 text-3xl font-semibold tracking-tight">{formatNumber(s.value)}</p>
            <p className="mt-1 text-xs text-muted-foreground">{s.sub}</p>
          </Card>
        ))}
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        {/* Recent projects */}
        <div className="lg:col-span-2 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Recent projects</h2>
            <Link href="/dashboard/history" className="text-xs font-medium text-muted-foreground hover:text-foreground">
              View all <ArrowRight size={12} className="ml-0.5 inline" />
            </Link>
          </div>
          {stats.recent_projects.length === 0 ? (
            <EmptyState
              icon={<FolderKanban size={20} />}
              title="No projects yet"
              description="Connect a GitHub repo, upload a ZIP, or add project details to get your first measurable metrics."
              action={<Link href="/dashboard/add-project"><Button size="sm"><FolderPlus size={14} /> Analyze New Project</Button></Link>}
            />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {stats.recent_projects.slice(0, 4).map((p) => (
                <ProjectCard key={p.id} project={p} />
              ))}
            </div>
          )}
        </div>

        {/* Right column */}
        <div className="space-y-4">
          <CategoryDonut data={stats.category_distribution} colors={CATEGORY_COLORS} />

          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Recent activity</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {stats.recent_activity.length === 0 && (
                <p className="text-sm text-muted-foreground">Nothing here yet — activity appears as you analyze projects.</p>
              )}
              {stats.recent_activity.slice(0, 5).map((a) => (
                <div key={a.id} className="flex items-start gap-3">
                  <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-foreground/40" />
                  <div className="min-w-0">
                    <p className="text-xs font-medium">
                      {ACTION_LABELS[a.action] || a.action}
                      {a.metadata?.project ? <span className="text-muted-foreground"> · {String(a.metadata.project)}</span> : null}
                    </p>
                    <p className="text-[11px] text-muted-foreground">{formatDateTime(a.created_at)}</p>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </>
  );
}

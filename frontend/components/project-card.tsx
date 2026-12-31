import Link from "next/link";
import { Github, Archive, FileEdit, ChevronRight, FlaskConical } from "lucide-react";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { CATEGORY_LABELS, formatDate, formatMetricValue, shortMetricName, topMetrics } from "@/lib/utils";
import type { Project } from "@/lib/types";

const SOURCE_ICON = { github: Github, zip: Archive, manual: FileEdit } as const;

export function ProjectCard({ project }: { project: Project }) {
  const Icon = SOURCE_ICON[project.source_type] || FileEdit;
  const status = project.latest_analysis?.status ?? "pending";

  return (
    <Link href={`/dashboard/projects/${project.id}/metrics`} className="group block">
      <Card className="p-5 transition-all duration-200 group-hover:card-shadow-hover group-hover:border-foreground/20">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-secondary">
              <Icon size={16} />
            </div>
            <div className="min-w-0">
              <h3 className="truncate text-sm font-semibold">{project.name}</h3>
              <p className="text-xs text-muted-foreground">{CATEGORY_LABELS[project.category] || project.category}</p>
            </div>
          </div>
          <ChevronRight size={16} className="shrink-0 text-muted-foreground transition-transform group-hover:translate-x-0.5 group-hover:text-foreground" />
        </div>

        {project.description && (
          <p className="mt-3 line-clamp-2 text-xs leading-relaxed text-muted-foreground">{project.description}</p>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-1.5">
          {project.languages.slice(0, 3).map((l) => (
            <Badge key={l} variant="muted">{l}</Badge>
          ))}
          {project.frameworks.slice(0, 2).map((f) => (
            <Badge key={f} variant="outline" className="text-[10px]">{f}</Badge>
          ))}
          {project.is_synthetic && <Badge variant="warning" className="text-[10px]"><FlaskConical size={10} /> Demo</Badge>}
        </div>

        {(() => {
          const tops = topMetrics(project.latest_analysis?.metrics, 3);
          if (!tops.length) return null;
          return (
            <div className="mt-3 grid grid-cols-3 gap-1.5">
              {tops.map((m) => (
                <div key={m.id} className="rounded-lg border border-border/70 bg-secondary/40 px-2 py-1.5 text-center">
                  <p className="truncate text-[10px] text-muted-foreground" title={m.name}>{shortMetricName(m.name)}</p>
                  <p className="text-sm font-semibold tracking-tight">
                    {formatMetricValue(m)}
                    {m.verification_status === "experimentally_measured" && <span className="ml-0.5 text-[9px] text-emerald-600">●</span>}
                  </p>
                </div>
              ))}
            </div>
          );
        })()}

        <div className="mt-4 flex items-center justify-between border-t border-border/60 pt-3 text-xs text-muted-foreground">
          <span>
            {project.metrics_count != null ? `${project.metrics_count} metrics` : "Not analyzed"}
          </span>
          <span className={status === "completed" ? "text-emerald-600" : status === "failed" ? "text-destructive" : ""}>
            {status === "completed" ? "Analyzed" : status === "running" ? "Analyzing…" : status === "failed" ? "Failed" : "Pending"}
            {project.updated_at ? ` · ${formatDate(project.updated_at)}` : ""}
          </span>
        </div>
      </Card>
    </Link>
  );
}

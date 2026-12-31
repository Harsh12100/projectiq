"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft, Sparkles, RefreshCw, Loader2, AlertTriangle,
  Gauge, FlaskConical, Lightbulb, Code2, Boxes, TerminalSquare, Database,
  Star,
} from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { EmptyState } from "@/components/ui/empty-state";
import { LatencyChart, ThroughputChart, MetricBarChart } from "@/components/charts/charts";
import { loadProject, loadMetrics } from "@/lib/data";
import { ServiceErrorCard, isAuthError } from "@/components/service-error";
import { api } from "@/lib/api";
import { CATEGORY_LABELS, CATEGORY_COLORS, VERIFICATION_STYLES, formatDate, formatNumber } from "@/lib/utils";
import type { AnalysisSummary, Metric, Project, VerificationStatus, PriorityItem, PriorityMetricsResponse, PriorityWeight } from "@/lib/types";

const WEIGHT_STYLES: Record<PriorityWeight, { label: string; className: string }> = {
  critical: { label: "Critical", className: "border-red-200 bg-red-50 text-red-700" },
  high: { label: "High", className: "border-amber-200 bg-amber-50 text-amber-700" },
  medium: { label: "Medium", className: "border-blue-200 bg-blue-50 text-blue-700" },
  low: { label: "Low", className: "border-border bg-secondary text-muted-foreground" },
};

function fmtValue(value: number | null, unit: string | null): string {
  if (value == null) return "";
  switch (unit) {
    case "ratio": return `${(value * 100).toFixed(value * 100 < 10 ? 1 : 0)}%`;
    case "%": return `${Math.round(value)}%`;
    case "s": return `${value}s`;
    case "ms": return `${value}ms`;
    case "fps": return `${value} fps`;
    case "rps": return `${value} rps`;
    default: return formatNumber(value);
  }
}

function InterviewLine({ item }: { item: PriorityItem }) {
  const [copied, setCopied] = useState(false);
  const line = item.interview
    .replace("{value}", fmtValue(item.value, item.unit))
    .replace("{unit}", "");
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(line);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch { /* clipboard unavailable */ }
  };
  return (
    <div className="mt-2 flex items-start justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2">
      <p className="text-[11px] leading-relaxed text-foreground">
        <span className="mr-1">🗣</span><strong>In an interview, say:</strong> &ldquo;{line}&rdquo;
      </p>
      <button onClick={copy} className="shrink-0 text-[10px] font-medium text-amber-700 hover:underline">
        {copied ? "Copied ✓" : "Copy"}
      </button>
    </div>
  );
}

function PriorityCard({ item }: { item: PriorityItem }) {
  const [open, setOpen] = useState(false);
  const display =
    item.status === "measured"
      ? item.value != null
        ? formatNumber(item.value)
        : item.value_text || "—"
      : "—";

  return (
    <Card className="overflow-hidden">
      <button onClick={() => setOpen(!open)} className="w-full p-5 text-left">
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            {item.status === "measured" && <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-500" />}
            <p className="text-sm text-muted-foreground">{item.label}</p>
          </div>
          <span className={`inline-flex shrink-0 items-center rounded-full border px-2 py-0.5 text-[10px] font-medium ${WEIGHT_STYLES[item.weight].className}`}>
            {WEIGHT_STYLES[item.weight].label}
          </span>
        </div>
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span className="text-2xl font-semibold tracking-tight">{display}</span>
          {item.status === "measured" && item.unit && <span className="text-xs text-muted-foreground">{item.unit}</span>}
          {item.status === "not_measured" && <span className="text-xs text-muted-foreground">Not measured yet</span>}
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-muted-foreground">{item.what}</p>
        <p className="mt-2 text-[11px] text-muted-foreground">{open ? "Hide details ▲" : "Why it matters ▼"}</p>
      </button>
      {open && (
        <div className="animate-fade-in space-y-2 border-t border-border bg-secondary/40 px-5 py-4 text-xs leading-relaxed text-muted-foreground">
          <p><strong className="text-foreground">Why it matters:</strong> {item.why}</p>
          <p><strong className="text-foreground">How much:</strong> {item.how_much}</p>
          {item.status === "measured" && item.metric_name && (
            <p><strong className="text-foreground">Measured as:</strong> {item.metric_name}</p>
          )}
          <p>
            <strong className="text-foreground">{item.status === "measured" ? "Improve:" : "Make it measurable:"}</strong> {item.improve}
          </p>
          {item.status === "measured" && <InterviewLine item={item} />}
        </div>
      )}
    </Card>
  );
}

function EvalSkeleton({ skeleton, title }: { skeleton: string; title: string }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(skeleton);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch { /* clipboard unavailable */ }
  };
  return (
    <div className="mb-3 rounded-xl border border-emerald-200 bg-emerald-50/60 px-4 py-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <button onClick={() => setOpen(!open)} className="flex items-center gap-2 text-left font-medium text-foreground">
          <TerminalSquare size={14} className="text-emerald-700" />
          evaluate.py starter for a {title.toLowerCase()} — {open ? "hide ▲" : "show ▼"}
        </button>
        {open && (
          <button onClick={copy} className="shrink-0 text-[10px] font-medium text-emerald-700 hover:underline">
            {copied ? "Copied ✓" : "Copy"}
          </button>
        )}
      </div>
      {open && (
        <pre className="animate-fade-in mt-2 max-h-72 overflow-auto rounded-lg border border-emerald-200 bg-background px-3 py-2 font-mono text-[11px] leading-relaxed text-foreground">
          {skeleton}
        </pre>
      )}
      <p className="mt-1.5 text-muted-foreground">
        Commit it as <code>evaluate.py</code> in the repo root, wire the TODOs to your real model —
        ProjectIQ runs it on every analysis and fills the green cards from its printed lines.
      </p>
    </div>
  );
}

function PrioritySection({ p }: { p: PriorityMetricsResponse }) {
  return (
    <div className="mb-6">
      <div className="mb-1 flex flex-wrap items-center gap-2">
        <Star size={14} className="text-amber-500" />
        <h3 className="text-sm font-semibold">What matters most — {p.playbook.title}</h3>
        <span className="text-xs text-muted-foreground">
          {p.measured_count}/{p.total} measured
        </span>
      </div>
      <p className="mb-3 text-xs text-muted-foreground">{p.playbook.headline}</p>
      {p.playbook.eval_skeleton && <EvalSkeleton skeleton={p.playbook.eval_skeleton} title={p.playbook.title} />}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {p.items.map((it) => <PriorityCard key={it.key} item={it} />)}
      </div>
    </div>
  );
}

function VerificationBadge({ status }: { status: VerificationStatus }) {
  const s = VERIFICATION_STYLES[status] || VERIFICATION_STYLES.not_measured;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${s.className}`}>
      {s.label}
    </span>
  );
}

function EvalRunnerCard({ projectId }: { projectId: string }) {
  const [copied, setCopied] = useState(false);
  const cmd = `python ~/Desktop/projectiq-source/backend/scripts/projectiq_eval.py --api http://localhost:8000 --project ${projectId} -- python evaluate.py`;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50/60 px-4 py-3 text-xs text-muted-foreground">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <TerminalSquare size={15} className="mt-0.5 shrink-0 text-emerald-700" />
          <div>
            <p className="font-medium text-foreground">Get real numbers — automatically or with one command</p>
            <p className="mt-1">
              ProjectIQ measures automatically, zero setup: a repo&apos;s <code>evaluate.py</code> is run during every
              analysis; committed data — CSV, image folders, or audio folders — gets an automatic baseline benchmark; a
              committed model artifact (.pkl/.joblib) + dataset is evaluated directly. Results appear here with the
              green &quot;Measured&quot; badge. For model-specific numbers on a dataset-only repo, add an{" "}
              <code>evaluate.py</code> (or run the command below inside your project folder with your project&apos;s
              venv active).
            </p>
          </div>
        </div>
        <Button size="sm" variant="outline" onClick={copy} className="h-7 shrink-0 px-2 text-[11px]">
          {copied ? "Copied ✓" : "Copy"}
        </Button>
      </div>
      <pre className="mt-2 overflow-x-auto rounded-lg border border-emerald-200 bg-background px-3 py-2 font-mono text-[11px] leading-relaxed text-foreground">
        {cmd}
      </pre>
      <p className="mt-1.5">
        Replace <code>evaluate.py</code> with the script that trains/evaluates your model. It must print lines like{" "}
        <code>accuracy: 0.91</code> or write a metrics.json in the project folder.
      </p>
    </div>
  );
}

function MetricCard({ metric }: { metric: Metric }) {
  const [open, setOpen] = useState(false);
  const display = metric.value != null ? formatNumber(metric.value) : metric.value_text || "—";

  // Honest progress bar only for bounded units we understand; otherwise no bar.
  let pct: number | null = null;
  if (metric.value != null) {
    if (metric.unit === "%") pct = Math.max(0, Math.min(100, metric.value));
    else if (metric.unit === "ratio") pct = Math.max(0, Math.min(100, metric.value * 100));
  }

  return (
    <Card className="overflow-hidden">
      <button onClick={() => setOpen(!open)} className="w-full p-5 text-left">
        <div className="flex items-start justify-between gap-2">
          <p className="text-sm text-muted-foreground">{metric.name}</p>
          <VerificationBadge status={metric.verification_status} />
        </div>
        <div className="mt-1.5 flex items-baseline gap-1.5">
          <span className="text-2xl font-semibold tracking-tight">{display}</span>
          {metric.unit && <span className="text-xs text-muted-foreground">{metric.unit}</span>}
        </div>
        {pct != null && (
          <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-secondary">
            <div className="h-full rounded-full bg-foreground/70 transition-all" style={{ width: `${pct}%` }} />
          </div>
        )}
        <p className="mt-3 text-[11px] text-muted-foreground">{open ? "Hide evidence ▲" : "Show evidence ▼"}</p>
      </button>
      {open && (
        <div className="space-y-2 border-t border-border bg-secondary/40 px-5 py-4 text-xs leading-relaxed text-muted-foreground animate-fade-in">
          <p><strong className="text-foreground">Methodology:</strong> {metric.methodology}</p>
          {metric.source && <p><strong className="text-foreground">Source:</strong> {metric.source}</p>}
          <p><strong className="text-foreground">Measured:</strong> {formatDate(metric.measured_at)}</p>
          {metric.reproducibility && <p><strong className="text-foreground">Reproducible via:</strong> {metric.reproducibility}</p>}
        </div>
      )}
    </Card>
  );
}

const LEGEND: { s: VerificationStatus; text: string }[] = [
  { s: "automatically_detected", text: "Detected statically from your code" },
  { s: "experimentally_measured", text: "Measured by running tests/benchmarks" },
  { s: "user_provided", text: "Entered by you — not independently verified" },
  { s: "estimated", text: "Estimated with documented assumptions" },
  { s: "not_measured", text: "Cannot be measured — missing data explained" },
];

export default function MetricsPage({ params }: { params: { id: string } }) {
  const id = params?.id;
  const [project, setProject] = useState<Project | null>(null);
  const [analyses, setAnalyses] = useState<AnalysisSummary[]>([]);
  const [metrics, setMetrics] = useState<Metric[] | null>(null);
  const [priority, setPriority] = useState<PriorityMetricsResponse | null>(null);
  const [rerunning, setRerunning] = useState(false);
  const [rerunError, setRerunError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoadError(null); setProject(null); setMetrics(null);
    loadProject(id)
      .then(({ project, analyses }) => {
        setProject(project);
        setAnalyses(analyses);
        const latest = analyses[0];
        if (latest) {
          loadMetrics(latest.id).then((m) => setMetrics(m.length ? m : latest.metrics));
          api.getPriorityMetrics(latest.id).then(setPriority).catch(() => setPriority(null));
        }
        else setMetrics([]);
      })
      .catch((e) => {
        const msg = e?.message || "The service is temporarily unreachable.";
        if (isAuthError(msg)) { window.location.href = "/login"; return; }
        setLoadError(msg);
      });
  }, [id]);

  useEffect(() => { load(); }, [load]);

  async function rerun() {
    if (!project) return;
    setRerunning(true); setRerunError(null);
    try {
      const r = await api.rerunAnalysis(project.id);
      setAnalyses([r.analysis, ...analyses]);
      const m = await api.getMetrics(r.analysis.id);
      setMetrics(m.metrics.length ? m.metrics : r.analysis.metrics);
      api.getPriorityMetrics(r.analysis.id).then(setPriority).catch(() => setPriority(null));
    } catch (e: any) {
      setRerunError(e?.message || "Re-analysis is temporarily unavailable — please try again in a few minutes.");
    } finally {
      setRerunning(false);
    }
  }

  if (loadError) {
    return (
      <>
        <div className="mb-2">
          <Link href="/dashboard" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft size={13} /> Back to dashboard
          </Link>
        </div>
        <PageHeader title="Project" description="Couldn't load this project." />
        <ServiceErrorCard message={loadError} onRetry={load} />
      </>
    );
  }

  if (!project) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 size={22} className="animate-spin text-muted-foreground" />
      </div>
    );
  }

  const analysis = analyses[0];
  const color = CATEGORY_COLORS[project.category] || "#171717";
  const cq = analysis?.code_quality || {};
  const arch = analysis?.architecture || {};
  const grouped = (metrics || []).reduce<Record<string, Metric[]>>((acc, m) => {
    const key = m.category || "general";
    (acc[key] ||= []).push(m);
    return acc;
  }, {});
  const barData = (metrics || [])
    .filter((m) => m.value != null && m.unit === "%")
    .slice(0, 8)
    .map((m) => ({ name: m.name, value: m.value as number, fill: color }));
  const latency = analysis?.latency_series?.length ? analysis.latency_series : [];
  const throughput = analysis?.throughput_series?.length ? analysis.throughput_series : [];

  return (
    <>
      <div className="mb-2">
        <Link href="/dashboard" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
          <ArrowLeft size={13} /> Back to dashboard
        </Link>
      </div>

      <PageHeader
        title={project.name}
        description={project.description || "No description provided."}
        action={
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={rerun} disabled={rerunning}>
              {rerunning ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />} Rerun analysis
            </Button>
            <Link href={`/dashboard/projects/${project.id}/resume`}>
              <Button size="sm"><Sparkles size={14} /> Resume bullets</Button>
            </Link>
          </div>
        }
      />

      {rerunError && (
        <div className="mb-4 flex items-center gap-2 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2 text-sm text-destructive">
          <AlertTriangle size={15} /> {rerunError}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <Badge style={{ backgroundColor: `${color}14`, color }} className="font-medium">
          {CATEGORY_LABELS[project.category] || project.category}
        </Badge>
        {project.languages.map((l) => <Badge key={l} variant="muted">{l}</Badge>)}
        {project.frameworks.slice(0, 4).map((f) => <Badge key={f} variant="outline">{f}</Badge>)}
        {analysis && (
          <span className="text-xs text-muted-foreground">
            Last analyzed {formatDate(analysis.completed_at || analysis.started_at)}
          </span>
        )}
      </div>

      {metrics === null ? (
        <div className="flex h-40 items-center justify-center"><Loader2 className="animate-spin text-muted-foreground" size={20} /></div>
      ) : (
        <Tabs defaultValue="overview" className="mt-6">
          <TabsList>
            <TabsTrigger value="overview">Overview</TabsTrigger>
            <TabsTrigger value="metrics">Metrics ({metrics.length})</TabsTrigger>
            <TabsTrigger value="performance">Performance</TabsTrigger>
            <TabsTrigger value="quality">Code quality</TabsTrigger>
            <TabsTrigger value="architecture">Architecture</TabsTrigger>
            <TabsTrigger value="recommendations">Recommendations</TabsTrigger>
          </TabsList>

          {/* ---- Overview ---- */}
          <TabsContent value="overview">
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <CardHeader className="pb-2"><CardTitle>Analysis summary</CardTitle></CardHeader>
                <CardContent>
                  {analysis?.summary?.overview ? (
                    <p className="text-sm leading-relaxed text-muted-foreground">{analysis.summary.overview}</p>
                  ) : (
                    <p className="text-sm text-muted-foreground">
                      No narrative summary yet for this project. The platform never invents findings the code does not support —
                      measured facts are shown in the Metrics tab.
                    </p>
                  )}
                  <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
                    {[
                      { label: "Lines of code", value: cq.total_loc != null ? cq.total_loc.toLocaleString() : "—" },
                      { label: "Files analyzed", value: cq.files_analyzed ?? "—" },
                      { label: "Metrics", value: metrics.length },
                      { label: "Test files", value: cq.test_files ?? 0 },
                    ].map((s) => (
                      <div key={s.label} className="rounded-lg border border-border bg-secondary/40 p-3">
                        <p className="text-lg font-semibold">{s.value}</p>
                        <p className="text-[11px] text-muted-foreground">{s.label}</p>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2"><CardTitle>Verification legend</CardTitle></CardHeader>
                <CardContent className="space-y-2.5">
                  {LEGEND.map((l) => (
                    <div key={l.s} className="flex items-center gap-2">
                      <VerificationBadge status={l.s} />
                      <span className="text-xs text-muted-foreground">{l.text}</span>
                    </div>
                  ))}
                </CardContent>
              </Card>

              {barData.length > 0 && (
                <Card className="lg:col-span-3">
                  <CardHeader className="pb-2">
                    <CardTitle>Percentage-based metrics</CardTitle>
                    <CardDescription>Measured values — click any metric card above for its methodology</CardDescription>
                  </CardHeader>
                  <CardContent><MetricBarChart data={barData} /></CardContent>
                </Card>
              )}
            </div>
          </TabsContent>

          {/* ---- Metrics ---- */}
          <TabsContent value="metrics">
            {metrics.length === 0 ? (
              <EmptyState
                icon={<Gauge size={20} />}
                title="No metrics recorded"
                description="This analysis did not produce measurable metrics — and nothing is invented. Add tests, datasets, or benchmark configs so the engine has evidence to measure, then rerun."
              />
            ) : (
              <>
                <div className="mb-4 flex items-start gap-3 rounded-xl border border-border bg-secondary/40 px-4 py-3 text-xs text-muted-foreground">
                  <FlaskConical size={15} className="mt-0.5 shrink-0" />
                  <p>
                    Every metric shows its methodology, source and verification level in the evidence panel. Metrics that
                    could not be measured are listed with an explanation of what is missing — values are never fabricated.
                  </p>
                </div>
                {id ? <EvalRunnerCard projectId={id} /> : null}
                {priority && priority.items.length > 0 && <PrioritySection p={priority} />}
                {Object.entries(grouped).map(([group, ms]) => (
                  <div key={group} className="mb-6">
                    <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted-foreground">
                      {group.replace(/_/g, " ")}
                    </h3>
                    <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                      {ms.map((m) => <MetricCard key={m.id} metric={m} />)}
                    </div>
                  </div>
                ))}
              </>
            )}
          </TabsContent>

          {/* ---- Performance ---- */}
          <TabsContent value="performance">
            {latency.length === 0 && throughput.length === 0 ? (
              <EmptyState
                icon={<Gauge size={20} />}
                title="No performance series available"
                description="Latency and throughput charts appear after a benchmark run measures your project under load. Demo projects include clearly labeled synthetic series."
              />
            ) : (
              <div className="grid gap-4 lg:grid-cols-2">
                {latency.length > 0 && (
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle>Latency percentiles</CardTitle>
                      <CardDescription>p50/p95/p99 response time over benchmark duration</CardDescription>
                    </CardHeader>
                    <CardContent><LatencyChart data={latency} /></CardContent>
                  </Card>
                )}
                {throughput.length > 0 && (
                  <Card>
                    <CardHeader className="pb-2">
                      <CardTitle>Throughput profile</CardTitle>
                      <CardDescription>Requests per second under increasing concurrency</CardDescription>
                    </CardHeader>
                    <CardContent><ThroughputChart data={throughput} /></CardContent>
                  </Card>
                )}
              </div>
            )}
          </TabsContent>

          {/* ---- Code quality ---- */}
          <TabsContent value="quality">
            <div className="grid gap-4 sm:grid-cols-3">
              <Card className="p-5">
                <p className="text-sm text-muted-foreground">Avg. complexity</p>
                <p className="mt-1 text-2xl font-semibold">{cq.complexity_avg != null ? cq.complexity_avg.toFixed(1) : "—"}</p>
                <p className="mt-1 text-[11px] text-muted-foreground">Cyclomatic complexity (Radon)</p>
              </Card>
              <Card className="p-5">
                <p className="text-sm text-muted-foreground">Maintainability index</p>
                <p className="mt-1 text-2xl font-semibold">{cq.maintainability_index != null ? `${cq.maintainability_index}/100` : "—"}</p>
                <p className="mt-1 text-[11px] text-muted-foreground">Radon MI score</p>
              </Card>
              <Card className="p-5">
                <p className="text-sm text-muted-foreground">Test coverage</p>
                <p className="mt-1 text-2xl font-semibold">{cq.test_coverage != null ? `${cq.test_coverage}%` : "—"}</p>
                <p className="mt-1 text-[11px] text-muted-foreground">Measured by running pytest-cov in sandbox</p>
              </Card>
            </div>
            <Card className="mt-4">
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2"><Code2 size={15} /> Static analysis narrative</CardTitle>
              </CardHeader>
              <CardContent>
                {analysis?.summary?.code_quality ? (
                  <p className="text-sm leading-relaxed text-muted-foreground">{analysis.summary.code_quality}</p>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    {cq.total_loc != null
                      ? `Statically scanned ${cq.files_analyzed} files / ${cq.total_loc.toLocaleString()} LOC across ${(cq.languages || []).join(", ") || "your codebase"}. Narrative explanation requires an LLM key.`
                      : "A completed analysis scan is needed before quality numbers can be shown — rerun the analysis to populate this section."}
                  </p>
                )}
              </CardContent>
            </Card>
          </TabsContent>

          {/* ---- Architecture ---- */}
          <TabsContent value="architecture">
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader className="pb-2"><CardTitle className="flex items-center gap-2"><Boxes size={15} /> Structure</CardTitle></CardHeader>
                <CardContent>
                  {arch.structure?.length ? (
                    <div className="flex flex-wrap gap-1.5">{arch.structure.map((s) => <Badge key={s} variant="muted">{s}</Badge>)}</div>
                  ) : <p className="text-sm text-muted-foreground">Derived from the project file tree — rerun the analysis to populate this section.</p>}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="pb-2"><CardTitle className="flex items-center gap-2"><TerminalSquare size={15} /> Entry points</CardTitle></CardHeader>
                <CardContent>
                  {arch.entry_points?.length ? (
                    <ul className="space-y-1.5 font-mono text-xs text-muted-foreground">
                      {arch.entry_points.map((e) => <li key={e}>{e}</li>)}
                    </ul>
                  ) : <p className="text-sm text-muted-foreground">No entry points detected.</p>}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="pb-2"><CardTitle>API endpoints</CardTitle></CardHeader>
                <CardContent>
                  {arch.api_endpoints?.length ? (
                    <div className="space-y-1.5">
                      {arch.api_endpoints.map((e, i) => (
                        <div key={i} className="flex items-center gap-2 text-xs">
                          <Badge variant="outline" className="font-mono text-[10px]">{e.method}</Badge>
                          <span className="font-mono">{e.path}</span>
                          <span className="ml-auto text-muted-foreground">{e.file}</span>
                        </div>
                      ))}
                    </div>
                  ) : <p className="text-sm text-muted-foreground">No endpoints detected (static AST scan of framework decorators).</p>}
                </CardContent>
              </Card>
              <Card>
                <CardHeader className="pb-2"><CardTitle className="flex items-center gap-2"><Database size={15} /> Datastores</CardTitle></CardHeader>
                <CardContent>
                  {arch.databases?.length ? (
                    <div className="flex flex-wrap gap-1.5">{arch.databases.map((d) => <Badge key={d} variant="outline">{d}</Badge>)}</div>
                  ) : <p className="text-sm text-muted-foreground">No database technologies detected from config/imports.</p>}
                </CardContent>
              </Card>
            </div>
            {analysis?.summary?.architecture && (
              <Card className="mt-4">
                <CardHeader className="pb-2"><CardTitle>Narrative</CardTitle></CardHeader>
                <CardContent><p className="text-sm leading-relaxed text-muted-foreground">{analysis.summary.architecture}</p></CardContent>
              </Card>
            )}
          </TabsContent>

          {/* ---- Recommendations ---- */}
          <TabsContent value="recommendations">
            <Card>
              <CardHeader className="pb-2">
                <CardTitle className="flex items-center gap-2"><Lightbulb size={15} /> Improvement recommendations</CardTitle>
              </CardHeader>
              <CardContent>
                {analysis?.recommendations?.length ? (
                  <ul className="space-y-3">
                    {analysis.recommendations.map((r, i) => (
                      <li key={i} className="flex items-start gap-3 text-sm">
                        <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-secondary text-[11px] font-semibold">{i + 1}</span>
                        <span className="text-muted-foreground">{r}</span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm text-muted-foreground">
                    Recommendations are generated only from observed findings (missing tests, complexity hotspots, missing CI, etc.).
                    Rerun the analysis to generate them from observed findings.
                  </p>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      )}
    </>
  );
}

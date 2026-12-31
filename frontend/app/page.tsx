import Link from "next/link";
import {
  BarChart3, ArrowRight, Upload, Github, FileText, Sparkles, ShieldCheck,
  FolderSearch, Gauge, FileSpreadsheet, Layers, Check, Brain, Database,
  Smartphone, Globe, Code2, LineChart, Quote,
} from "lucide-react";
import { LandingNav } from "@/components/layout/landing-nav";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { LatencyChart, ThroughputChart, MetricBarChart } from "@/components/charts/charts";
import { SAMPLE_LATENCY_SERIES, SAMPLE_THROUGHPUT, SAMPLE_BULLETS } from "@/lib/sample-data";

const CATEGORIES = [
  { icon: Brain, label: "Machine Learning", desc: "Accuracy, precision, recall, ROC-AUC, cross-validation" },
  { icon: Layers, label: "Deep Learning", desc: "Parameters, model size, latency, memory" },
  { icon: Sparkles, label: "Generative AI / RAG", desc: "Faithfulness, retrieval precision, cost/query" },
  { icon: FileText, label: "NLP", desc: "BLEU, ROUGE, perplexity, F1" },
  { icon: FolderSearch, label: "Computer Vision", desc: "mAP, FPS, precision, recall" },
  { icon: Database, label: "Data Science", desc: "Dataset dims, CV scores, processing time" },
  { icon: Globe, label: "Backend / API", desc: "p50/p95/p99, RPS, error rate" },
  { icon: Code2, label: "Full Stack Web", desc: "Page load, Lighthouse, coverage" },
  { icon: LineChart, label: "Frontend", desc: "Bundle size, render performance" },
  { icon: FileSpreadsheet, label: "Data Engineering", desc: "Throughput, failed records, quality" },
  { icon: Smartphone, label: "Mobile Apps", desc: "Startup time, crash rate" },
  { icon: Gauge, label: "Other Software", desc: "Universal structural metrics" },
];

const STEPS = [
  { n: "01", title: "Connect your project", desc: "GitHub OAuth, ZIP upload, or manual details. Your code never leaves your control without consent." },
  { n: "02", title: "We analyze the codebase", desc: "Category detection, dependency mapping, AST parsing, and sandboxed test execution." },
  { n: "03", title: "Get verified metrics", desc: "Every metric carries methodology, source, and verification status. Nothing fabricated." },
  { n: "04", title: "Export resume bullets", desc: "Evidence-backed achievements with exact numbers, ready for ATS." },
];

const FAQS = [
  { q: "Are the metrics real or estimated?", a: "Every metric is tagged with a verification status. Auto-detected metrics come from your code. Measured metrics come from tests/benchmarks we run in a sandbox. If we can't measure something, we say exactly what's missing instead of inventing a number." },
  { q: "Will you send my private code to an LLM?", a: "Never without explicit consent. Analysis is local. Resume bullet generation uses only extracted metrics — not your source code. You can disable LLM features in settings." },
  { q: "What do I need for ML metrics like accuracy?", a: "Your training/eval script and dataset (or a committed sample). We run your pipeline in a sandbox and report the real results. Without a runnable evaluation, we report `not_measured` and explain why." },
  { q: "Can I delete my projects and data?", a: "Yes. Delete projects individually or your entire account from Settings. Uploaded files, analyses, and tokens are removed." },
  { q: "Is ProjectIQ free?", a: "The Explorer plan is free forever: 3 projects, 5 analyses/month, resume bullets. Pro and Teams add benchmarks, comparison, and more." },
];

const PRICING = [
  {
    name: "Explorer", price: "Free", period: "", highlight: false,
    desc: "For students exploring their first projects.",
    features: ["3 projects", "5 analyses / month", "Resume bullet generator", "Community support"],
  },
  {
    name: "Pro", price: "$12", period: "/month", highlight: true,
    desc: "For job seekers and active builders.",
    features: ["Unlimited projects", "Benchmarks & load tests", "Version comparison", "PDF export", "Priority analysis queue", "Email support"],
  },
  {
    name: "Teams", price: "$29", period: "/month", highlight: false,
    desc: "For labs, clubs, and startups.",
    features: ["Everything in Pro", "Team workspaces", "Public shareable reports", "API access", "SSO"],
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-white text-foreground">
      <LandingNav />

      {/* ============ HERO ============ */}
      <section className="relative overflow-hidden border-b border-border/60">
        <div
          className="pointer-events-none absolute inset-0 opacity-[0.5]"
          style={{ backgroundImage: "radial-gradient(circle at 1px 1px, #e5e5e5 1px, transparent 0)", backgroundSize: "32px 32px" }}
        />
        <div className="relative mx-auto max-w-6xl px-4 pb-20 pt-20 sm:px-6 sm:pt-28">
          <div className="mx-auto max-w-3xl text-center animate-fade-in">
            <Badge variant="outline" className="mb-6 gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Universal project metrics engine
            </Badge>
            <h1 className="text-balance text-4xl font-semibold leading-[1.1] tracking-tight sm:text-6xl">
              Your projects have numbers.<br />
              <span className="text-muted-foreground">Let&apos;s find them.</span>
            </h1>
            <p className="mx-auto mt-6 max-w-xl text-pretty text-base text-muted-foreground sm:text-lg">
              Analyze your codebase, benchmark your projects, discover measurable achievements,
              and turn them into resume-ready impact.
            </p>
            <div className="mt-9 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link href="/signup">
                <Button size="lg" className="w-full sm:w-auto">
                  Analyze Your Project <ArrowRight size={16} />
                </Button>
              </Link>
              <a href="#features">
                <Button size="lg" variant="outline" className="w-full sm:w-auto">Explore Features</Button>
              </a>
            </div>
            <p className="mt-5 text-xs text-muted-foreground">
              Free plan · No credit card · GitHub, ZIP, or manual entry
            </p>
          </div>

          {/* Metric ticker */}
          <div className="mx-auto mt-16 grid max-w-3xl grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { v: "91.4%", l: "ROC-AUC (measured)" },
              { v: "18.4ms", l: "p50 inference latency" },
              { v: "78%", l: "test coverage" },
              { v: "50,000", l: "records processed" },
            ].map((s) => (
              <Card key={s.l} className="border-border/70 p-4 text-center">
                <p className="text-xl font-semibold tracking-tight sm:text-2xl">{s.v}</p>
                <p className="mt-1 text-xs text-muted-foreground">{s.l}</p>
              </Card>
            ))}
          </div>
          <p className="mt-4 text-center text-[11px] text-muted-foreground/70">
            Sample values from a synthetic demo project — your metrics come from your code.
          </p>
        </div>
      </section>

      {/* ============ HOW IT WORKS ============ */}
      <section id="how-it-works" className="border-b border-border/60 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mb-12 max-w-2xl">
            <Badge variant="muted" className="mb-3">How it works</Badge>
            <h2 className="text-3xl font-semibold tracking-tight">From repository to resume bullet in four steps</h2>
            <p className="mt-3 text-muted-foreground">A transparent pipeline. You always see where every number comes from.</p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {STEPS.map((s) => (
              <Card key={s.n} className="group p-6 transition-all hover:card-shadow-hover">
                <span className="font-mono text-xs font-medium text-muted-foreground">{s.n}</span>
                <h3 className="mt-3 text-base font-semibold">{s.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{s.desc}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* ============ FEATURES ============ */}
      <section id="features" className="border-b border-border/60 bg-[#fafafa] py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mb-12 max-w-2xl">
            <Badge variant="muted" className="mb-3">Features</Badge>
            <h2 className="text-3xl font-semibold tracking-tight">Evidence-backed, not vibes</h2>
            <p className="mt-3 text-muted-foreground">
              ProjectIQ extracts what your project actually achieved — and tells you when it can&apos;t.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[
              { icon: FolderSearch, t: "Universal detection", d: "12 project categories detected automatically from structure, dependencies, and code patterns." },
              { icon: Gauge, t: "Real benchmarks", d: "Latency percentiles, throughput, error rates — measured in an isolated sandbox, never guessed." },
              { icon: ShieldCheck, t: "Verification status", d: "Auto-detected, measured, user-provided, estimated, or not-measured. Every metric is labeled." },
              { icon: Sparkles, t: "Resume generator", d: "ATS-friendly bullets built only from your verified metrics. Edit, copy, export to PDF." },
              { icon: LineChart, t: "Version comparison", d: "Compare analyses across commits and experiments. Only claim improvement with a documented baseline." },
              { icon: ShieldCheck, t: "Security first", d: "Sandboxed execution, secret detection, encrypted tokens, and full data ownership." },
            ].map((f) => (
              <Card key={f.t} className="p-6 transition-all hover:card-shadow-hover">
                <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-secondary">
                  <f.icon size={18} />
                </div>
                <h3 className="text-base font-semibold">{f.t}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{f.d}</p>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* ============ DASHBOARD PREVIEW ============ */}
      <section className="border-b border-border/60 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mb-12 max-w-2xl">
            <Badge variant="muted" className="mb-3">Example dashboard</Badge>
            <h2 className="text-3xl font-semibold tracking-tight">See your project as a set of facts</h2>
            <p className="mt-3 text-muted-foreground">
              Clean analytics with methodology attached to every number. Synthetic demo data shown.
            </p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2"><LatencyChart data={SAMPLE_LATENCY_SERIES} /></div>
            <ThroughputChart data={SAMPLE_THROUGHPUT} />
          </div>
          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            <div className="lg:col-span-2">
              <MetricBarChart
                data={[
                  { name: "ROC-AUC", value: 91.4, fill: "#6366f1" },
                  { name: "Test coverage %", value: 78, fill: "#22c55e" },
                  { name: "Maintainability", value: 82, fill: "#0ea5e9" },
                  { name: "F1-score", value: 0, fill: "#cbd5e1" },
                ]}
              />
              <p className="mt-3 text-xs text-muted-foreground">
                F1-score shown at zero with <span className="font-medium text-slate-500">Not measured</span> status — required evaluation data was unavailable. No invented value.
              </p>
            </div>
            <Card>
              <CardContent className="p-6">
                <h3 className="text-base font-semibold">Generated resume bullets</h3>
                <div className="mt-4 space-y-4">
                  {SAMPLE_BULLETS.map((b) => (
                    <div key={b.id} className="rounded-lg border border-border bg-[#fafafa] p-3.5 text-sm leading-relaxed">
                      <Quote size={12} className="mb-2 text-muted-foreground" />
                      {b.bullet_text}
                    </div>
                  ))}
                </div>
                <p className="mt-4 text-[11px] text-muted-foreground">Synthetic examples. Your bullets use your actual metrics.</p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* ============ CATEGORIES ============ */}
      <section id="categories" className="border-b border-border/60 bg-[#fafafa] py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mb-12 max-w-2xl">
            <Badge variant="muted" className="mb-3">Supported categories</Badge>
            <h2 className="text-3xl font-semibold tracking-tight">One engine, every kind of software</h2>
            <p className="mt-3 text-muted-foreground">Category-specific analyzers built on a common detection core.</p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {CATEGORIES.map((c) => (
              <Card key={c.label} className="flex items-start gap-4 p-5 transition-all hover:card-shadow-hover">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-secondary">
                  <c.icon size={17} />
                </div>
                <div>
                  <h3 className="text-sm font-semibold">{c.label}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{c.desc}</p>
                </div>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* ============ TRUST ============ */}
      <section className="border-b border-border/60 py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="grid items-center gap-12 lg:grid-cols-2">
            <div>
              <Badge variant="muted" className="mb-3">Trust & verification</Badge>
              <h2 className="text-3xl font-semibold tracking-tight">No fabricated metrics. Ever.</h2>
              <p className="mt-4 text-muted-foreground">
                Every metric in ProjectIQ carries its provenance. You can inspect the methodology,
                the source file, and the exact command that produced it.
              </p>
              <ul className="mt-8 space-y-4">
                {[
                  ["Automatically detected", "Extracted from your code structure — LOC, languages, frameworks, endpoints."],
                  ["Experimentally measured", "Produced by running your tests and benchmarks in an isolated sandbox."],
                  ["User-provided", "Facts you enter (dataset size, records). Clearly labeled, never called verified."],
                  ["Estimated", "Inferred values, explicitly marked and excluded from resume bullets."],
                  ["Not measured", "When data is missing, we explain exactly what's needed."],
                ].map(([t, d]) => (
                  <li key={t} className="flex gap-3">
                    <Check size={18} className="mt-0.5 shrink-0 text-emerald-600" />
                    <div>
                      <p className="text-sm font-semibold">{t}</p>
                      <p className="text-sm text-muted-foreground">{d}</p>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
            <Card className="overflow-hidden">
              <div className="border-b border-border bg-[#fafafa] px-5 py-3">
                <p className="text-xs font-medium text-muted-foreground">Metric evidence — ROC-AUC (5-fold CV)</p>
              </div>
              <CardContent className="space-y-4 p-5 text-sm">
                {[
                  ["Value", "0.914"],
                  ["Verification", "Experimentally measured"],
                  ["Methodology", "Stratified 5-fold cross-validation on held-out test split; mean ROC-AUC across folds."],
                  ["Source", "tests/test_metrics.py::test_roc_auc"],
                  ["Reproducibility", "Run pytest tests/test_metrics.py with the committed dataset."],
                  ["Measured at", new Date().toLocaleString()],
                ].map(([k, v]) => (
                  <div key={k} className="grid grid-cols-[110px_1fr] gap-4">
                    <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{k}</span>
                    <span className="font-mono text-[13px]">{v}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* ============ PRICING ============ */}
      <section id="pricing" className="border-b border-border/60 bg-[#fafafa] py-20">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="mb-12 text-center">
            <Badge variant="muted" className="mb-3">Pricing</Badge>
            <h2 className="text-3xl font-semibold tracking-tight">Start free, scale when you ship</h2>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {PRICING.map((p) => (
              <Card
                key={p.name}
                className={
                  p.highlight
                    ? "relative border-foreground/20 p-6 ring-1 ring-foreground/10 card-shadow-hover"
                    : "p-6"
                }
              >
                {p.highlight && (
                  <Badge className="absolute -top-3 left-6 bg-foreground text-background">Most popular</Badge>
                )}
                <h3 className="text-lg font-semibold">{p.name}</h3>
                <div className="mt-3 flex items-baseline gap-1">
                  <span className="text-4xl font-semibold tracking-tight">{p.price}</span>
                  <span className="text-sm text-muted-foreground">{p.period}</span>
                </div>
                <p className="mt-2 text-sm text-muted-foreground">{p.desc}</p>
                <ul className="mt-6 space-y-2.5">
                  {p.features.map((f) => (
                    <li key={f} className="flex items-center gap-2.5 text-sm">
                      <Check size={15} className="text-emerald-600" /> {f}
                    </li>
                  ))}
                </ul>
                <Link href="/signup" className="mt-7 block">
                  <Button variant={p.highlight ? "primary" : "outline"} className="w-full">
                    Get started
                  </Button>
                </Link>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* ============ FAQ ============ */}
      <section id="faq" className="py-20">
        <div className="mx-auto max-w-3xl px-4 sm:px-6">
          <div className="mb-12 text-center">
            <Badge variant="muted" className="mb-3">FAQ</Badge>
            <h2 className="text-3xl font-semibold tracking-tight">Questions, answered</h2>
          </div>
          <div className="space-y-3">
            {FAQS.map((f) => (
              <details key={f.q} className="group rounded-xl border border-border bg-white px-5 py-4 open:card-shadow">
                <summary className="flex cursor-pointer list-none items-center justify-between text-sm font-semibold">
                  {f.q}
                  <span className="ml-4 text-muted-foreground transition-transform group-open:rotate-45">+</span>
                </summary>
                <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{f.a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>

      {/* ============ FINAL CTA ============ */}
      <section className="border-t border-border/60 bg-[#fafafa] py-20">
        <div className="mx-auto max-w-3xl px-4 text-center sm:px-6">
          <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">Turn your projects into measurable achievements.</h2>
          <p className="mt-4 text-muted-foreground">Connect your first project in under two minutes.</p>
          <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
            <Link href="/signup"><Button size="lg">Analyze Your Project <ArrowRight size={16} /></Button></Link>
            <Link href="/login"><Button size="lg" variant="outline">Log in</Button></Link>
          </div>
        </div>
      </section>

      {/* ============ FOOTER ============ */}
      <footer className="border-t border-border/60 py-12">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-col items-start justify-between gap-8 md:flex-row">
            <div className="max-w-xs">
              <div className="flex items-center gap-2.5">
                <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-foreground text-background">
                  <BarChart3 size={14} strokeWidth={2.5} />
                </div>
                <span className="text-sm font-semibold">ProjectIQ</span>
              </div>
              <p className="mt-3 text-xs leading-relaxed text-muted-foreground">
                Universal project metrics & achievement intelligence. Built for students, developers, and builders.
              </p>
            </div>
            <div className="grid grid-cols-2 gap-12 sm:grid-cols-3">
              {[
                { h: "Product", links: ["Features", "Pricing", "Changelog", "Roadmap"] },
                { h: "Resources", links: ["Documentation", "API Reference", "Analyzers", "Security"] },
                { h: "Company", links: ["About", "Blog", "Contact", "Privacy"] },
              ].map((col) => (
                <div key={col.h}>
                  <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{col.h}</p>
                  <ul className="mt-3 space-y-2">
                    {col.links.map((l) => (
                      <li key={l}><a href="#" className="text-sm text-muted-foreground transition-colors hover:text-foreground">{l}</a></li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
          <div className="mt-10 flex flex-col items-center justify-between gap-3 border-t border-border/60 pt-6 text-xs text-muted-foreground sm:flex-row">
            <p>© {new Date().getFullYear()} ProjectIQ. All rights reserved.</p>
            <p>Your code. Your data. Your achievements.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}

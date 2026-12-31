"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowLeft, Sparkles, Loader2, Copy, Check, Pencil, FileDown,
  AlertTriangle, Info, Lock,
} from "lucide-react";
import { PageHeader } from "@/components/layout/app-shell";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/input";
import { EmptyState } from "@/components/ui/empty-state";
import { loadProject, loadBullets } from "@/lib/data";
import { ServiceErrorCard, isAuthError } from "@/components/service-error";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/utils";
import type { Project, ResumeBullet } from "@/lib/types";

function BulletCard({
  bullet, onSave,
}: {
  bullet: ResumeBullet;
  onSave: (id: string, text: string) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [text, setText] = useState(bullet.bullet_text);
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const [saving, setSaving] = useState(false);

  async function copy() {
    await navigator.clipboard.writeText(text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  }

  async function save() {
    setSaving(true);
    await onSave(bullet.id, text);
    setSaving(false);
    setEditing(false);
    setSaved(true);
    setTimeout(() => setSaved(false), 1600);
  }

  return (
    <Card className="p-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-secondary text-[11px] font-semibold">
            {bullet.variation_index + 1}
          </span>
          {bullet.is_edited && <Badge variant="muted" className="text-[10px]">edited</Badge>}
          {saved && <span className="text-[11px] text-emerald-600">Saved</span>}
        </div>
        <div className="flex items-center gap-1">
          {editing ? (
            <Button size="sm" variant="outline" onClick={save} disabled={saving}>
              {saving ? <Loader2 size={13} className="animate-spin" /> : <Check size={13} />} Save
            </Button>
          ) : (
            <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
              <Pencil size={13} /> Edit
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={copy}>
            {copied ? <Check size={13} className="text-emerald-600" /> : <Copy size={13} />} Copy
          </Button>
        </div>
      </div>

      <div className="mt-3">
        {editing ? (
          <Textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} className="text-sm leading-relaxed" />
        ) : (
          <p className="text-sm leading-relaxed">{text}</p>
        )}
      </div>

      {bullet.metrics_used.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-1.5 border-t border-border/60 pt-3">
          <span className="text-[11px] text-muted-foreground">Evidence:</span>
          {bullet.metrics_used.map((m) => (
            <Badge key={m.id} variant="outline" className="text-[10px]">
              {m.name}: {m.value != null ? formatNumber(m.value) : "—"}{m.unit ? ` ${m.unit}` : ""}
            </Badge>
          ))}
        </div>
      )}
    </Card>
  );
}

export default function ResumePage({ params }: { params: { id: string } }) {
  const id = params?.id;
  const [project, setProject] = useState<Project | null>(null);
  const [bullets, setBullets] = useState<ResumeBullet[] | null>(null);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const load = useCallback(() => {
    setLoadError(null); setProject(null); setBullets(null);
    loadProject(id)
      .then(({ project }) => setProject(project))
      .catch((e) => {
        const msg = e?.message || "The service is temporarily unreachable.";
        if (isAuthError(msg)) { window.location.href = "/login"; return; }
        setLoadError(msg);
      });
    loadBullets(id)
      .then(setBullets)
      .catch(() => setBullets([]));
  }, [id]);

  useEffect(() => { load(); }, [load]);

  async function generate() {
    setGenerating(true); setError(null);
    try {
      const r = await api.generateBullets(id);
      setBullets(r.bullets);
    } catch (e: any) {
      setError(
        e?.message
          ? `Generation failed: ${e.message}`
          : "Bullet generation is temporarily unavailable — your existing bullets are shown below."
      );
    } finally {
      setGenerating(false);
    }
  }

  async function saveBullet(bulletId: string, text: string) {
    setBullets((prev) => (prev || []).map((b) => (b.id === bulletId ? { ...b, bullet_text: text, is_edited: true } : b)));
    try {
      await api.updateBullet(bulletId, text);
    } catch {
      setError("Your edit couldn't be saved right now — it's shown locally for now.");
    }
  }

  if (loadError) {
    return (
      <>
        <div className="mb-2">
          <Link href={`/dashboard/projects/${id}/metrics`} className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
            <ArrowLeft size={13} /> Back to metrics
          </Link>
        </div>
        <PageHeader title="Resume bullets" description="Couldn't load this project." />
        <ServiceErrorCard message={loadError} onRetry={load} />
      </>
    );
  }

  if (!project || bullets === null) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 size={22} className="animate-spin text-muted-foreground" />
      </div>
    );
  }

  const hasMetrics = bullets.some((b) => b.metrics_used.length > 0);

  return (
    <>
      <div className="mb-2">
        <Link href={`/dashboard/projects/${id}/metrics`} className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
          <ArrowLeft size={13} /> Back to metrics
        </Link>
      </div>

      <PageHeader
        title="Resume bullets"
        description={`Evidence-backed achievements for ${project.name}. Only values supported by the actual analysis are used.`}
        action={
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => window.print()}>
              <FileDown size={14} /> Export PDF
            </Button>
            <Button size="sm" onClick={generate} disabled={generating}>
              {generating ? <Loader2 size={14} className="animate-spin" /> : <Sparkles size={14} />}
              {bullets.length ? "Regenerate" : "Generate bullets"}
            </Button>
          </div>
        }
      />

      {error && (
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-destructive/20 bg-destructive/5 px-3 py-2 text-sm text-destructive">
          <AlertTriangle size={15} className="mt-0.5 shrink-0" /> {error}
        </div>
      )}

      <div className="mb-4 flex items-start gap-3 rounded-xl border border-border bg-secondary/40 px-4 py-3 text-xs text-muted-foreground">
        <Lock size={15} className="mt-0.5 shrink-0" />
        <p>
          Bullets are generated strictly from <strong className="text-foreground">verified metrics</strong> attached to this project —
          never invented percentages, user counts, or business impact. ATS-friendly: strong action verbs, no tables or graphics.
        </p>
      </div>

      {bullets.length === 0 ? (
        <EmptyState
          icon={<Sparkles size={20} />}
          title="No resume bullets yet"
          description="Generate variations from this project's analysis. Each bullet cites the metrics it uses so you can defend every number in an interview."
          action={<Button onClick={generate} disabled={generating}><Sparkles size={14} /> Generate bullets</Button>}
        />
      ) : (
        <>
          {!hasMetrics && (
            <div className="mb-4 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
              <Info size={15} className="mt-0.5 shrink-0" />
              <p>
                No metrics are attached to these bullets yet — they describe what the project does, not measured impact.
                Run benchmarks or add measurements to strengthen them.
              </p>
            </div>
          )}
          <div className="space-y-3">
            {bullets.map((b) => (
              <BulletCard key={b.id} bullet={b} onSave={saveBullet} />
            ))}
          </div>
          <p className="mt-4 text-center text-xs text-muted-foreground">
            Export to PDF uses your browser&apos;s print dialog — choose &quot;Save as PDF&quot;.
          </p>
        </>
      )}
    </>
  );
}

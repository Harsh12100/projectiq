import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(n: number | null | undefined): string {
  if (n === null || n === undefined) return "—";
  if (Math.abs(n) >= 1_000_000) return (n / 1_000_000).toFixed(1).replace(/\.0$/, "") + "M";
  if (Math.abs(n) >= 1_000) return (n / 1_000).toFixed(1).replace(/\.0$/, "") + "k";
  if (Number.isInteger(n)) return n.toLocaleString();
  return n.toFixed(2).replace(/\.?0+$/, "");
}

// --- dashboard metric chips ---

const SHORT_NAMES: [RegExp, string][] = [
  [/^Accuracy \(model artifact\)/i, "Accuracy*"],
  [/^Accuracy/i, "Accuracy"],
  [/^F1-score/i, "F1"],
  [/^Precision/i, "Precision"],
  [/^Recall/i, "Recall"],
  [/^ROC-AUC/i, "ROC-AUC"],
  [/^Declared dependencies/i, "Deps"],
  [/^Lines of code/i, "LOC"],
  [/^Test-to-code ratio/i, "Tests"],
  [/^README documentation depth/i, "README"],
  [/^CI\/CD pipeline files/i, "CI"],
  [/^Type-hint coverage/i, "Hints"],
  [/^Comment density/i, "Comments"],
  [/^TODO\/FIXME markers/i, "TODOs"],
  [/^Average cyclomatic complexity/i, "Complexity"],
  [/^Project structure/i, "Dirs"],
];

export function shortMetricName(name: string): string {
  for (const [re, short] of SHORT_NAMES) {
    if (re.test(name)) return short;
  }
  return name.split(" (")[0];
}

export function formatMetricValue(m: { value: number | null; unit: string | null; value_text?: string | null }): string {
  if (m.value == null) return m.value_text || "—";
  if (m.unit === "ratio" && m.value <= 1) return `${Math.round(m.value * 100)}%`;
  if (m.unit === "%") return `${m.value}%`;
  return formatNumber(m.value);
}

/** Pick the most interesting measured metrics for a compact display strip. */
export function topMetrics<T extends { value: number | null; value_text?: string | null; verification_status: string; name: string }>(
  metrics: T[] | undefined | null,
  n = 3
): T[] {
  if (!metrics?.length) return [];
  const valued = metrics.filter((m) => m.value != null || m.value_text);
  const rank = (m: T) => {
    let r = 0;
    if (m.verification_status === "experimentally_measured") r -= 100; // measured first
    if (/accuracy|f1|roc|precision|recall/i.test(m.name)) r -= 50;    // ML outcomes next
    if (/dependencies|loc|readme|complexity/i.test(m.name)) r -= 10;  // then engineering
    if (/not measured|structure/i.test(m.name)) r += 50;              // placeholders last
    return r;
  };
  return [...valued].sort((a, b) => rank(a) - rank(b)).slice(0, n);
}

export function formatDate(d: string | null | undefined): string {
  if (!d) return "—";
  return new Date(d).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
}

export function formatDateTime(d: string | null | undefined): string {
  if (!d) return "—";
  return new Date(d).toLocaleString("en-US", {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  });
}

export function formatBytes(bytes: number | null | undefined): string {
  if (bytes === null || bytes === undefined) return "—";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  let v = bytes;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return `${v.toFixed(v >= 100 || i === 0 ? 0 : 1)} ${units[i]}`;
}

export const CATEGORY_LABELS: Record<string, string> = {
  ml: "Machine Learning",
  dl: "Deep Learning",
  genai: "Generative AI / RAG",
  nlp: "Natural Language Processing",
  cv: "Computer Vision",
  data_science: "Data Science",
  backend: "Backend / API Development",
  fullstack: "Full Stack Web Development",
  frontend: "Frontend Development",
  data_engineering: "Data Engineering",
  mobile: "Mobile Applications",
  other: "Other Software Projects",
};

export const CATEGORY_COLORS: Record<string, string> = {
  ml: "#6366f1", dl: "#8b5cf6", genai: "#ec4899", nlp: "#f43f5e",
  cv: "#f97316", data_science: "#14b8a6", backend: "#0ea5e9",
  fullstack: "#22c55e", frontend: "#eab308", data_engineering: "#06b6d4",
  mobile: "#a855f7", other: "#64748b",
};

export const VERIFICATION_STYLES: Record<string, { label: string; className: string }> = {
  automatically_detected: { label: "Auto-detected", className: "bg-sky-50 text-sky-700 border-sky-200" },
  experimentally_measured: { label: "Measured", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  user_provided: { label: "User-provided", className: "bg-amber-50 text-amber-700 border-amber-200" },
  estimated: { label: "Estimated", className: "bg-violet-50 text-violet-700 border-violet-200" },
  not_measured: { label: "Not measured", className: "bg-slate-50 text-slate-500 border-slate-200" },
};

export function initials(name: string | null | undefined): string {
  if (!name) return "P";
  return name.split(" ").map((p) => p[0]).slice(0, 2).join("").toUpperCase();
}

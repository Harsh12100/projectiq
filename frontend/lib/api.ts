"use client";

import type {
  AnalysisSummary, BenchmarkRun, DashboardStats, Metric, Project,
  ResumeBullet, AnalysisRequest, RepoInfo, ActivityLog, PriorityMetricsResponse,
} from "./types";

// Same-origin by default: Next.js rewrites proxy /api/v1/* to the FastAPI backend
// (see next.config.mjs). Set NEXT_PUBLIC_API_URL for a separately hosted backend.
const API_URL = process.env.NEXT_PUBLIC_API_URL || "";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

// Session token attached to every request when Supabase Auth is enabled
// (set by the AuthProvider on auth state changes).
let _authToken: string | null = null;
export function setAuthToken(token: string | null) {
  _authToken = token;
}

function friendlyNetworkError(): ApiError {
  return new ApiError("The service is temporarily unavailable — please try again in a few minutes.", 0);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
    ...((options.headers as Record<string, string>) || {}),
  };
  if (_authToken) headers["Authorization"] = `Bearer ${_authToken}`;

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { ...options, headers });
  } catch {
    throw friendlyNetworkError();
  }
  if (!res.ok) {
    let detail = "";
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : "";
    } catch { /* non-JSON error */ }
    throw new ApiError(detail || res.statusText, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export async function apiFetch(path: string, options: RequestInit = {}): Promise<unknown> {
  return request(path, options);
}

export const api = {
  // Analysis (public for demo — no auth required when backend runs in demo mode)
  analyzeZip: (file: File, name?: string) => {
    const fd = new FormData();
    fd.append("file", file);
    if (name) fd.append("name", name);
    return request<{ analysis: AnalysisSummary; project: Project; demo: boolean }>(
      "/api/v1/analyze", { method: "POST", body: fd }
    );
  },
  analyzeManual: (payload: AnalysisRequest & { code_files?: { path: string; content: string }[]; stack?: string }) =>
    request<{ analysis: AnalysisSummary; project: Project; demo: boolean }>(
      "/api/v1/analyze/manual", { method: "POST", body: JSON.stringify(payload) }
    ),

  // Projects
  getProjects: () => request<{ projects: Project[] }>("/api/v1/projects"),
  getProject: (id: string) => request<{ project: Project; analyses: AnalysisSummary[] }>(`/api/v1/projects/${id}`),
  deleteProject: (id: string) => request<{ ok: boolean }>(`/api/v1/projects/${id}`, { method: "DELETE" }),
  rerunAnalysis: (id: string) =>
    request<{ analysis: AnalysisSummary; project: Project }>(`/api/v1/projects/${id}/rerun`, { method: "POST" }),

  // Metrics
  getMetrics: (analysisId: string) => request<{ metrics: Metric[] }>(`/api/v1/analyses/${analysisId}/metrics`),
  getPriorityMetrics: (analysisId: string) =>
    request<PriorityMetricsResponse>(`/api/v1/analyses/${analysisId}/priority`),

  // Resume bullets
  generateBullets: (projectId: string, analysisId?: string) =>
    request<{ bullets: ResumeBullet[]; used_metrics: Metric[] }>(
      `/api/v1/projects/${projectId}/bullets`,
      { method: "POST", body: JSON.stringify({ analysis_id: analysisId }) }
    ),
  getBullets: (projectId: string) => request<{ bullets: ResumeBullet[] }>(`/api/v1/projects/${projectId}/bullets`),
  updateBullet: (id: string, text: string) =>
    request<{ bullet: ResumeBullet }>(`/api/v1/bullets/${id}`, { method: "PATCH", body: JSON.stringify({ bullet_text: text }) }),

  // Benchmarks
  runBenchmark: (projectId: string, type: string) =>
    request<{ benchmark: BenchmarkRun; metrics: Metric[] }>(
      `/api/v1/projects/${projectId}/benchmarks`,
      { method: "POST", body: JSON.stringify({ benchmark_type: type }) }
    ),

  // GitHub
  githubStatus: () => request<{ connected: boolean; username: string | null; via_env: boolean }>("/api/v1/github/status"),
  githubSaveToken: (token: string) =>
    request<{ ok: boolean; username: string }>("/api/v1/github/token", { method: "POST", body: JSON.stringify({ token }) }),
  githubDisconnect: () => request<{ ok: boolean }>("/api/v1/github/token", { method: "DELETE" }),
  githubRepos: () => request<{ repos: RepoInfo[]; username: string | null }>("/api/v1/github/repos"),
  analyzeGitHub: (fullName: string) =>
    request<{ analysis: AnalysisSummary; project: Project; demo: boolean; extraction?: { skipped: string[]; file_count: number } }>(
      "/api/v1/github/analyze", { method: "POST", body: JSON.stringify({ full_name: fullName }) }
    ),
  githubConnect: (code: string) =>
    request<{ ok: boolean; user: string }>("/api/v1/github/connect", { method: "POST", body: JSON.stringify({ code }) }),
  supabaseStatus: () =>
    request<{ connected: boolean; url_masked: string | null; buckets: { name: string; classes: Record<string, number> }[]; bound?: { project_id: string; project_name: string } | null; error?: string }>(
      "/api/v1/supabase/status"
    ),
  supabaseConnect: (url: string, serviceKey: string) =>
    request<{ connected: boolean; url_masked: string | null; buckets: { name: string; classes: Record<string, number> }[] }>(
      "/api/v1/supabase/connect", { method: "POST", body: JSON.stringify({ url, service_key: serviceKey }) }
    ),
  supabaseDisconnect: () => request<{ ok: boolean }>("/api/v1/supabase/connect", { method: "DELETE" }),

  // Dashboard
  getDashboard: () => request<DashboardStats>("/api/v1/dashboard"),
  getActivity: () => request<{ activity: ActivityLog[] }>("/api/v1/activity"),

  // Settings
  getSettings: () =>
    request<{ profile: { full_name: string | null; email: string; headline: string | null }; github_connected: boolean }>(
      "/api/v1/settings"
    ),
  updateProfile: (data: { full_name?: string; headline?: string }) =>
    request<{ ok: boolean }>("/api/v1/settings/profile", { method: "PATCH", body: JSON.stringify(data) }),
  deleteAccount: () => request<{ ok: boolean }>("/api/v1/settings/account", { method: "DELETE" }),
};

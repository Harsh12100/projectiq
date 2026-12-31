import { api } from "./api";
import type { DashboardStats, Project, AnalysisSummary, Metric, ResumeBullet, ActivityLog } from "./types";

/**
 * Data layer — straight to the backend. NO synthetic fallbacks: when the
 * service is unreachable, pages show an error + retry; when a workspace is
 * new, they show honest empty states. Users only ever see real data.
 */

export async function loadDashboard(): Promise<DashboardStats> {
  return api.getDashboard();
}

export async function loadProjects(): Promise<Project[]> {
  const r = await api.getProjects();
  return r.projects;
}

export async function loadProject(id: string): Promise<{ project: Project; analyses: AnalysisSummary[] }> {
  return api.getProject(id);
}

export async function loadMetrics(analysisId: string): Promise<Metric[]> {
  const r = await api.getMetrics(analysisId);
  return r.metrics;
}

export async function loadBullets(projectId: string): Promise<ResumeBullet[]> {
  const r = await api.getBullets(projectId);
  return r.bullets;
}

export async function loadActivity(): Promise<ActivityLog[]> {
  const r = await api.getActivity();
  return r.activity;
}

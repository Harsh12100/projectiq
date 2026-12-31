// ProjectIQ shared types — mirrors backend schemas

export type ProjectCategory =
  | "ml" | "dl" | "genai" | "nlp" | "cv" | "data_science"
  | "backend" | "fullstack" | "frontend" | "data_engineering" | "mobile" | "other";

export type SourceType = "github" | "zip" | "manual";
export type AnalysisStatus = "pending" | "running" | "completed" | "failed";

export type VerificationStatus =
  | "automatically_detected"
  | "experimentally_measured"
  | "user_provided"
  | "estimated"
  | "not_measured";

export interface UserProfile {
  id: string;
  email: string;
  full_name: string | null;
  avatar_url: string | null;
  headline: string | null;
}

export interface Project {
  id: string;
  name: string;
  description: string | null;
  category: ProjectCategory;
  source_type: SourceType;
  github_url: string | null;
  tech_stack: string[];
  languages: string[];
  frameworks: string[];
  is_synthetic: boolean;
  created_at: string;
  updated_at: string;
  latest_analysis?: AnalysisSummary | null;
  metrics_count?: number;
  bullets_count?: number;
}

export interface FileMetadata {
  file_path: string;
  file_size_bytes: number | null;
  language: string | null;
  loc: number;
}

export interface AnalysisSummary {
  id: string;
  project_id: string;
  status: AnalysisStatus;
  detected_category: ProjectCategory | null;
  summary: {
    overview?: string;
    architecture?: string;
    code_quality?: string;
    headline?: string;
  };
  code_quality: {
    total_loc?: number;
    files_analyzed?: number;
    languages?: string[];
    frameworks?: string[];
    test_coverage?: number | null;
    complexity_avg?: number | null;
    maintainability_index?: number | null;
    test_files?: number;
    has_tests?: boolean;
  };
  architecture: {
    structure?: string[];
    entry_points?: string[];
    api_endpoints?: ApiEndpoint[];
    databases?: string[];
  };
  recommendations: string[];
  metrics: Metric[];
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  /** Optional benchmark series (real when benchmarked; synthetic+labelled for demo projects). */
  latency_series?: { minute: number; p50: number; p95: number; p99: number }[];
  throughput_series?: { concurrent: number; rps: number; errorRate: number }[];
}

export interface ApiEndpoint {
  method: string;
  path: string;
  file: string;
}

export interface Metric {
  id: string;
  analysis_id: string;
  project_id: string;
  name: string;
  value: number | null;
  value_text?: string | null;
  unit: string | null;
  category: string;
  methodology: string;
  source: string | null;
  verification_status: VerificationStatus;
  reproducibility: string | null;
  measured_at: string;
}

export interface BenchmarkRun {
  id: string;
  project_id: string;
  benchmark_type: string;
  config: Record<string, unknown>;
  results: Record<string, unknown>;
  created_at: string;
}

export interface ResumeBullet {
  id: string;
  project_id: string;
  bullet_text: string;
  variation_index: number;
  metrics_used: { id: string; name: string; value: number | null; unit: string | null }[];
  is_edited: boolean;
  created_at: string;
}

export interface ActivityLog {
  id: string;
  action: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface DashboardStats {
  total_projects: number;
  total_metrics: number;
  total_bullets: number;
  category_distribution: { category: string; count: number }[];
  recent_projects: Project[];
  recent_activity: ActivityLog[];
}

export interface AnalysisRequest {
  name: string;
  description?: string;
  category?: string;
  tech_stack?: string[];
  github_url?: string;
  dataset_details?: string;
}

export interface RepoInfo {
  id: number;
  full_name: string;
  name: string;
  description: string | null;
  private: boolean;
  language: string | null;
  default_branch: string;
  html_url: string;
  updated_at: string;
}

// ---- Project-type playbook: the numbers that matter most for THIS project
export type PriorityWeight = "critical" | "high" | "medium" | "low";

export interface PriorityItem {
  key: string;
  label: string;
  weight: PriorityWeight;
  what: string;
  why: string;
  how_much: string;
  improve: string;
  interview: string;
  status: "measured" | "not_measured";
  value: number | null;
  value_text: string | null;
  unit: string | null;
  metric_name: string | null;
  verification: string;
}

export interface PriorityMetricsResponse {
  playbook: { key: string; title: string; headline: string; eval_skeleton?: string | null };
  items: PriorityItem[];
  measured_count: number;
  total: number;
}



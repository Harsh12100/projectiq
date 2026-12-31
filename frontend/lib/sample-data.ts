import type { Project, AnalysisSummary, Metric, ResumeBullet, ActivityLog } from "./types";

/**
 * DEMO SAMPLE DATA — clearly labeled synthetic.
 * Used only for the landing page showcase and empty-state previews.
 * NEVER used as analysis results. Real analysis always comes from the analyzer.
 */

export const SAMPLE_PROJECTS: Project[] = [
  {
    id: "sample-churn",
    name: "churn-predictor",
    description: "Customer churn prediction with gradient boosting and cross-validation.",
    category: "ml",
    source_type: "github",
    github_url: "https://github.com/example/churn-predictor",
    tech_stack: ["Python", "scikit-learn", "pandas", "FastAPI"],
    languages: ["Python"],
    frameworks: ["scikit-learn", "FastAPI"],
    is_synthetic: true,
    created_at: new Date(Date.now() - 86400e3 * 12).toISOString(),
    updated_at: new Date(Date.now() - 86400e3 * 2).toISOString(),
    metrics_count: 14,
    bullets_count: 4,
  },
  {
    id: "sample-api",
    name: "inventory-api",
    description: "REST API for inventory management with async workers and caching.",
    category: "backend",
    source_type: "zip",
    github_url: null,
    tech_stack: ["TypeScript", "FastAPI", "PostgreSQL", "Redis"],
    languages: ["TypeScript", "Python"],
    frameworks: ["FastAPI", "Pydantic"],
    is_synthetic: true,
    created_at: new Date(Date.now() - 86400e3 * 20).toISOString(),
    updated_at: new Date(Date.now() - 86400e3 * 5).toISOString(),
    metrics_count: 11,
    bullets_count: 5,
  },
  {
    id: "sample-rag",
    name: "doc-rag",
    description: "Retrieval-augmented generation over internal documentation.",
    category: "genai",
    source_type: "manual",
    github_url: null,
    tech_stack: ["Python", "LangChain", "pgvector", "OpenAI"],
    languages: ["Python"],
    frameworks: ["LangChain"],
    is_synthetic: true,
    created_at: new Date(Date.now() - 86400e3 * 30).toISOString(),
    updated_at: new Date(Date.now() - 86400e3 * 9).toISOString(),
    metrics_count: 9,
    bullets_count: 3,
  },
];

export const SAMPLE_ANALYSIS: AnalysisSummary = {
  id: "sample-analysis",
  project_id: "sample-churn",
  status: "completed",
  detected_category: "ml",
  summary: {
    headline: "Gradient-boosted churn classifier with 5-fold validation",
    overview: "A machine learning project implementing customer churn prediction using scikit-learn. The pipeline covers feature engineering, model training, cross-validation, and inference serving via FastAPI.",
    architecture: "Train → Validate → Serve. The training pipeline is modular; the API layer exposes a /predict endpoint with schema-validated input.",
    code_quality: "Clean, typed Python. Clear separation between data, training, and serving layers. Tests cover preprocessing and metric computation.",
  },
  code_quality: {
    total_loc: 3420,
    files_analyzed: 28,
    languages: ["Python"],
    frameworks: ["scikit-learn", "FastAPI", "pandas"],
    test_coverage: 78,
    complexity_avg: 4.2,
    maintainability_index: 82,
    test_files: 5,
    has_tests: true,
  },
  architecture: {
    structure: ["src/data", "src/features", "src/models", "src/api", "tests", "notebooks"],
    entry_points: ["src/train.py", "src/api/main.py"],
    api_endpoints: [{ method: "POST", path: "/predict", file: "src/api/main.py" }],
    databases: [],
  },
  recommendations: [
    "Add stratified sampling checks for class imbalance before training.",
    "Persist preprocessing transformers alongside the model for reproducibility.",
    "Add CI workflow to run tests and validation on every push.",
  ],
  metrics: [],
  started_at: new Date(Date.now() - 86400e3 * 2).toISOString(),
  completed_at: new Date(Date.now() - 86400e3 * 2 + 42e3).toISOString(),
  error_message: null,
};

export const SAMPLE_METRICS: Metric[] = [
  {
    id: "m1", analysis_id: "sample-analysis", project_id: "sample-churn",
    name: "ROC-AUC (5-fold CV)", value: 0.914, unit: "ratio", category: "ml",
    methodology: "Stratified 5-fold cross-validation on held-out test split; mean ROC-AUC across folds.",
    source: "tests/test_metrics.py::test_roc_auc", verification_status: "experimentally_measured",
    reproducibility: "Run pytest tests/test_metrics.py with the committed dataset.", measured_at: new Date().toISOString(),
  },
  {
    id: "m2", analysis_id: "sample-analysis", project_id: "sample-churn",
    name: "Dataset records", value: 50000, unit: "records", category: "ml",
    methodology: "Counted rows in the training dataset loaded by src/data/loader.py.",
    source: "src/data/loader.py", verification_status: "automatically_detected",
    reproducibility: "Load dataset and print len(df).", measured_at: new Date().toISOString(),
  },
  {
    id: "m3", analysis_id: "sample-analysis", project_id: "sample-churn",
    name: "Inference latency (p50)", value: 18.4, unit: "ms", category: "ml",
    methodology: "Median latency over 200 prediction requests to a locally served model.",
    source: "benchmarks/latency_benchmark.py", verification_status: "experimentally_measured",
    reproducibility: "Run benchmarks/latency_benchmark.py with warm model.", measured_at: new Date().toISOString(),
  },
  {
    id: "m4", analysis_id: "sample-analysis", project_id: "sample-churn",
    name: "Test coverage", value: 78, unit: "%", category: "quality",
    methodology: "pytest-cov line coverage across the package.",
    source: "pytest --cov=src", verification_status: "experimentally_measured",
    reproducibility: "Run pytest --cov=src tests/.", measured_at: new Date().toISOString(),
  },
  {
    id: "m5", analysis_id: "sample-analysis", project_id: "sample-churn",
    name: "F1-score", value: null, unit: "ratio", category: "ml",
    methodology: "Requires a labeled evaluation set with threshold tuning.",
    source: null, verification_status: "not_measured",
    reproducibility: null, measured_at: new Date().toISOString(),
  },
];

export const SAMPLE_BULLETS: ResumeBullet[] = [
  {
    id: "b1", project_id: "sample-churn", bullet_text:
      "Built a customer churn prediction pipeline achieving 91.4% ROC-AUC across 5-fold cross-validation on 50,000 records.",
    variation_index: 0,
    metrics_used: [
      { id: "m1", name: "ROC-AUC (5-fold CV)", value: 0.914, unit: "ratio" },
      { id: "m2", name: "Dataset records", value: 50000, unit: "records" },
    ],
    is_edited: false, created_at: new Date().toISOString(),
  },
  {
    id: "b2", project_id: "sample-churn", bullet_text:
      "Engineered an end-to-end ML pipeline — feature engineering, training, validation, and FastAPI serving — with 78% test coverage.",
    variation_index: 1,
    metrics_used: [{ id: "m4", name: "Test coverage", value: 78, unit: "%" }],
    is_edited: false, created_at: new Date().toISOString(),
  },
  {
    id: "b3", project_id: "sample-churn", bullet_text:
      "Reduced churn prediction latency to 18.4 ms p50 via model optimization and async inference serving.",
    variation_index: 2,
    metrics_used: [{ id: "m3", name: "Inference latency (p50)", value: 18.4, unit: "ms" }],
    is_edited: false, created_at: new Date().toISOString(),
  },
];

export const SAMPLE_ACTIVITY: ActivityLog[] = [
  { id: "a1", action: "analysis_completed", metadata: { project: "churn-predictor" }, created_at: new Date(Date.now() - 86400e3 * 2).toISOString() },
  { id: "a2", action: "bullet_generated", metadata: { project: "churn-predictor", count: 3 }, created_at: new Date(Date.now() - 86400e3 * 2 + 3600e3).toISOString() },
  { id: "a3", action: "project_created", metadata: { project: "doc-rag" }, created_at: new Date(Date.now() - 86400e3 * 9).toISOString() },
  { id: "a4", action: "analysis_completed", metadata: { project: "inventory-api" }, created_at: new Date(Date.now() - 86400e3 * 5).toISOString() },
];

export const SAMPLE_LATENCY_SERIES = Array.from({ length: 24 }, (_, i) => ({
  minute: i,
  p50: 16 + Math.sin(i / 3) * 3 + Math.random() * 2,
  p95: 42 + Math.cos(i / 4) * 8 + Math.random() * 4,
  p99: 78 + Math.sin(i / 2) * 12 + Math.random() * 6,
}));

export const SAMPLE_THROUGHPUT = Array.from({ length: 12 }, (_, i) => ({
  concurrent: (i + 1) * 10,
  rps: 320 + i * 45 + Math.random() * 20,
  errorRate: Math.max(0, (i - 7) * 0.4 + Math.random() * 0.2),
}));

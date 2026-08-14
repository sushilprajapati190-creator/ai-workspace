import axios from "axios";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
export const API = `${BACKEND_URL}/api`;

const http = axios.create({ baseURL: API, timeout: 300000 });

export const api = {
  ollamaStatus: () => http.get("/ollama/status").then((r) => r.data),
  ollamaRetry: () => http.post("/ollama/retry").then((r) => r.data),
  models: () => http.get("/models").then((r) => r.data),
  routePreview: (body) => http.post("/router/preview", body).then((r) => r.data),
  routerHistory: () => http.get("/router/history").then((r) => r.data),
  compile: (request) => http.post("/prompt/compile", { request }).then((r) => r.data),

  projects: () => http.get("/projects").then((r) => r.data),
  createProject: (body) => http.post("/projects", body).then((r) => r.data),
  getProject: (id) => http.get(`/projects/${id}`).then((r) => r.data),
  deleteProject: (id) => http.delete(`/projects/${id}`).then((r) => r.data),
  inspect: (id) => http.get(`/projects/${id}/inspect`).then((r) => r.data),
  codebaseMap: (id) => http.get(`/projects/${id}/codebase-map`).then((r) => r.data),
  brain: (id) => http.get(`/projects/${id}/brain`).then((r) => r.data),
  health: (id) => http.get(`/projects/${id}/health`).then((r) => r.data),
  index: (id) => http.post(`/projects/${id}/index`).then((r) => r.data),
  search: (id, query) => http.post(`/projects/${id}/search`, { query }).then((r) => r.data),
  memory: (id) => http.get(`/projects/${id}/memory`).then((r) => r.data),
  exportUrl: (id) => `${API}/projects/${id}/export`,

  filesList: (path, depth = 1) => http.post("/files/list", { path, depth }).then((r) => r.data),
  filesRead: (path) => http.post("/files/read", { path }).then((r) => r.data),
  filesWrite: (path, content) => http.post("/files/write", { path, content }).then((r) => r.data),
  filesSearch: (query, path = ".") => http.post("/files/search", { query, path }).then((r) => r.data),

  terminalRun: (command, cwd = ".") => http.post("/terminal/run", { command, cwd }).then((r) => r.data),

  gitStatus: (cwd = ".") => http.get("/git/status", { params: { cwd } }).then((r) => r.data),
  gitLog: (cwd = ".") => http.get("/git/log", { params: { cwd } }).then((r) => r.data),
  gitDiff: (cwd = ".") => http.get("/git/diff", { params: { cwd } }).then((r) => r.data),

  audit: (path = ".", category = "all") => http.post("/audits/run", { path, category }).then((r) => r.data),
  metrics: () => http.get("/metrics/system").then((r) => r.data),
  benchmark: (models = []) => http.post("/benchmark/run", { models }).then((r) => r.data),
  benchmarkHistory: () => http.get("/benchmark/history").then((r) => r.data),

  agentRun: (body) => http.post("/agent/run", body).then((r) => r.data),
  agentRuns: () => http.get("/agent/runs").then((r) => r.data),

  createCheckpoint: (id, label) => http.post(`/projects/${id}/checkpoint`, null, { params: { label } }).then((r) => r.data),
  checkpoints: (id) => http.get(`/projects/${id}/checkpoints`).then((r) => r.data),
  rollback: (id, cid) => http.post(`/projects/${id}/rollback/${cid}`).then((r) => r.data),
  buildCommand: (id) => http.get(`/projects/${id}/build-command`).then((r) => r.data),
  heal: (id, command) => http.post(`/projects/${id}/heal`, { command }).then((r) => r.data),
  improveAnalyze: (id) => http.get(`/projects/${id}/improve`).then((r) => r.data),
  improveApply: (id) => http.post(`/projects/${id}/improve/apply`).then((r) => r.data),
  screenshotToCode: (image_base64, prompt) => http.post("/vision/screenshot-to-code", { image_base64, prompt }).then((r) => r.data),
  visualCompare: (reference_base64, generated_base64) => http.post("/visual/compare", { reference_base64, generated_base64 }).then((r) => r.data),
  deploymentCheck: (id) => http.get(`/projects/${id}/deployment-check`).then((r) => r.data),
  dockerfile: (id) => http.get(`/projects/${id}/dockerfile`).then((r) => r.data),
  saveDockerfile: (id, content, filename) => http.post(`/projects/${id}/dockerfile/save`, { content, filename }).then((r) => r.data),
  protectedCheck: (path) => http.get("/files/protected-check", { params: { path } }).then((r) => r.data),
  writeFile: (path, content, approve) => http.post("/files/write", { path, content, approve }).then((r) => r.data),

  contractCheck: (id) => http.get(`/projects/${id}/contract-check`).then((r) => r.data),
  docs: (id) => http.get(`/projects/${id}/docs`).then((r) => r.data),
  saveDocs: (id, docs) => http.post(`/projects/${id}/docs/save`, { docs }).then((r) => r.data),
  testsDetect: (id) => http.get(`/projects/${id}/tests/detect`).then((r) => r.data),
  testsRun: (id, command) => http.post(`/projects/${id}/tests/run`, { command }).then((r) => r.data),
  previewDetect: () => http.get("/preview/detect").then((r) => r.data),
  previewScreenshot: (url) => http.post("/preview/screenshot", { url }).then((r) => r.data),
  contractFix: (id, method, path) => http.post(`/projects/${id}/contract-fix`, { method, path }).then((r) => r.data),
  regressionGate: (id, command) => http.post(`/projects/${id}/regression-gate`, { command }).then((r) => r.data),
  acceptChanges: (id, checkpoint_id) => http.post(`/projects/${id}/changes/accept`, { checkpoint_id }).then((r) => r.data),
  rejectChanges: (id, checkpoint_id) => http.post(`/projects/${id}/changes/reject`, { checkpoint_id }).then((r) => r.data),
  exportDocsUrl: (id) => `${API}/projects/${id}/export-docs`,
};

export function wsUrl() {
  const base = BACKEND_URL.replace(/^http/, "ws");
  return `${base}/api/ws/agent`;
}

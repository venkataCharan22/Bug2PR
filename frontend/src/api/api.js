import axios from 'axios'
import { API_BASE_URL, ENDPOINTS } from '../config/api.js'

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 120_000, // 2 minutes for long-running analysis
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor
api.interceptors.request.use(
  (config) => config,
  (error) => Promise.reject(error),
)

// Response interceptor
api.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const message =
      error.response?.data?.detail ||
      error.response?.data?.message ||
      error.message ||
      'An unexpected error occurred'
    return Promise.reject(new Error(message))
  },
)

// ─── Projects ─────────────────────────────────────────────────────────────

export const projectsApi = {
  list: (search) =>
    api.get(ENDPOINTS.projects, { params: search ? { search } : {} }),

  get: (id) => api.get(ENDPOINTS.project(id)),

  create: (data) => api.post(ENDPOINTS.projects, data),

  update: (id, data) => api.put(ENDPOINTS.project(id), data),

  delete: (id) => api.delete(ENDPOINTS.project(id)),

  getFiles: (id) => api.get(ENDPOINTS.projectFiles(id)),

  readFile: (id, filePath) =>
    api.post(ENDPOINTS.readFile(id), { file_path: filePath }),

  writeFile: (id, filePath, content) =>
    api.post(ENDPOINTS.writeFile(id), { file_path: filePath, content }),

  download: (id) =>
    `${API_BASE_URL}${ENDPOINTS.downloadProject(id)}`,

  getRisks: (id) => api.get(ENDPOINTS.projectRisks(id)),

  analyzeRisks: (id) => api.post(ENDPOINTS.analyzeRisks(id)),

  getReport: (id) => api.get(ENDPOINTS.projectReport(id)),

  getCheckpoints: (id) => api.get(ENDPOINTS.projectCheckpoints(id)),

  createCheckpoint: (id, name, description) =>
    api.post(ENDPOINTS.projectCheckpoints(id), null, {
      params: { name, description },
    }),
}

// ─── Upload ───────────────────────────────────────────────────────────────

export const uploadApi = {
  uploadZip: (file, projectName, description) => {
    const formData = new FormData()
    formData.append('file', file)
    formData.append('project_name', projectName)
    if (description) formData.append('description', description)
    return api.post(ENDPOINTS.uploadZip, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  uploadLogs: (projectId, file) => {
    const formData = new FormData()
    formData.append('file', file)
    return api.post(ENDPOINTS.uploadLogs(projectId), formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  uploadLogsText: (projectId, logsContent) => {
    const formData = new FormData()
    formData.append('logs_content', logsContent)
    return api.post(ENDPOINTS.uploadLogsText(projectId), formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },

  parseLogPreview: (logsContent) => {
    const formData = new FormData()
    formData.append('logs_content', logsContent)
    return api.post(ENDPOINTS.parseLogPreview, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
}

// ─── Git ──────────────────────────────────────────────────────────────────

export const gitApi = {
  clone: (data) => api.post(ENDPOINTS.cloneRepo, data),
  getInfo: (id) => api.get(ENDPOINTS.gitInfo(id)),
}

// ─── Analysis ─────────────────────────────────────────────────────────────

export const analysisApi = {
  run: (id, data) => api.post(ENDPOINTS.runAnalysis(id), data),
  getReport: (id) => api.get(ENDPOINTS.analysisReport(id)),
  codeScan: (id) => api.post(ENDPOINTS.codeScan(id)),
}

// ─── Comprehensive Analysis ───────────────────────────────────────────────

export const comprehensiveApi = {
  fullAnalysis: (id) => api.post(ENDPOINTS.fullAnalysis(id)),
  autoFix: (id, data) => api.post(ENDPOINTS.autoFix(id), data || {}),
  getReport: (id) => api.get(ENDPOINTS.comprehensiveReport(id)),
}

// ─── Help ─────────────────────────────────────────────────────────────────

export const helpApi = {
  ask: (question, projectId) =>
    api.post(ENDPOINTS.askHelp, { question, project_id: projectId }),
  getTopics: () => api.get(ENDPOINTS.helpTopics),
  getQuickstart: () => api.get(ENDPOINTS.quickstart),
}

// ─── Versions ─────────────────────────────────────────────────────────────

export const versionsApi = {
  getCheckpoints: (id) => api.get(ENDPOINTS.checkpoints(id)),
  createCheckpoint: (id, data) => api.post(ENDPOINTS.checkpoints(id), data),
  getModifications: (id) => api.get(ENDPOINTS.modifications(id)),
}

// ─── Execution ────────────────────────────────────────────────────────────

export const executionApi = {
  run: (id, command) =>
    api.post(ENDPOINTS.runCommand(id), { command }),
}

// ─── Bug2PR ───────────────────────────────────────────────────────────────

export const bug2prApi = {
  listAgents: () => api.get(ENDPOINTS.bug2prAgents),
  listDemoBugs: () => api.get(ENDPOINTS.bug2prListBugs),
  injectBug: (key) => api.post(ENDPOINTS.bug2prInjectBug, { key }),
  mttrStats: (projectId) =>
    api.get(ENDPOINTS.bug2prMttrStats, {
      params: projectId ? { project_id: projectId } : {},
    }),
  run: (payload) =>
    api.post(ENDPOINTS.bug2prRun, payload, { timeout: 180_000 }),
  fixRisk: (projectId, risk) =>
    api.post(
      ENDPOINTS.bug2prFixRisk,
      { project_id: projectId, risk, open_pr: true, notify_slack: true, run_test: true },
      { timeout: 180_000 },
    ),
  updateProjectGithub: (projectId, body) =>
    api.patch(ENDPOINTS.projectGithub(projectId), body),
}

export default api

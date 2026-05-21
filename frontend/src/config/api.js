export const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8001'
export const WS_BASE_URL = API_BASE_URL.replace(/^http/, 'ws')

export const ENDPOINTS = {
  // Projects
  projects: '/projects',
  project: (id) => `/projects/${id}`,
  projectFiles: (id) => `/projects/${id}/files`,
  readFile: (id) => `/projects/${id}/read-file`,
  writeFile: (id) => `/projects/${id}/write-file`,
  downloadProject: (id) => `/projects/${id}/download`,
  projectRisks: (id) => `/projects/${id}/risks`,
  analyzeRisks: (id) => `/projects/${id}/analyze-risks`,
  projectReport: (id) => `/projects/${id}/report`,
  projectCheckpoints: (id) => `/projects/${id}/checkpoints`,

  // Upload
  uploadZip: '/upload/zip',
  uploadLogs: (id) => `/upload/logs/${id}`,
  uploadLogsText: (id) => `/upload/logs-text/${id}`,
  parseLogPreview: '/upload/parse-log-preview',

  // Git
  cloneRepo: '/git/clone',
  gitInfo: (id) => `/git/info/${id}`,

  // Analysis
  runAnalysis: (id) => `/analysis/projects/${id}/run`,
  analysisReport: (id) => `/analysis/projects/${id}/report`,
  codeScan: (id) => `/analysis/projects/${id}/code-scan`,

  // Comprehensive
  fullAnalysis: (id) => `/comprehensive/projects/${id}/full-analysis`,
  autoFix: (id) => `/comprehensive/projects/${id}/auto-fix`,
  comprehensiveReport: (id) => `/comprehensive/projects/${id}/analysis-report`,

  // Execution
  runCommand: (id) => `/execution/projects/${id}/run`,

  // Help
  askHelp: '/help/ask',
  helpTopics: '/help/topics',
  quickstart: '/help/quickstart',

  // Versions
  checkpoints: (id) => `/versions/projects/${id}/checkpoints`,
  modifications: (id) => `/versions/projects/${id}/modifications`,

  // WebSocket
  agentStream: (id) => `${WS_BASE_URL}/ws/agent-stream/${id}`,

  // Bug2PR (autonomous bug-to-PR pipeline)
  bug2prRun: '/bug2pr/run',
  bug2prAgents: '/bug2pr/agents',
  bug2prInjectBug: '/bug2pr/inject-bug',
  bug2prListBugs: '/bug2pr/inject-bug',
  bug2prMttrStats: '/bug2pr/mttr/stats',
  bug2prFixRisk: '/bug2pr/fix-risk',
  bug2prSentry: '/bug2pr/sentry',

  // Project ↔ GitHub binding (PATCH /projects/:id/github)
  projectGithub: (id) => `/projects/${id}/github`,
}

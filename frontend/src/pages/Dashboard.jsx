import { useState, useEffect, useRef } from 'react'
import { useParams, useNavigate, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Play, FileText, Code2, Network, Download, Settings,
  AlertTriangle, CheckCircle, Clock, RefreshCw, Loader2,
  ChevronRight, Zap, FolderOpen, FileSearch, Shield,
  FolderPlus, Github, Upload, X,
} from 'lucide-react'
import { projectsApi, analysisApi, comprehensiveApi, uploadApi, gitApi, bug2prApi } from '../api/api.js'
import DebugPipeline from '../components/DebugPipeline.jsx'
import ResultsPanel from '../components/ResultsPanel.jsx'
import ErrorInputDialog from '../components/ErrorInputDialog.jsx'
import DownloadButton from '../components/DownloadButton.jsx'
import SmartHelpChatbot from '../components/SmartHelpChatbot.jsx'
import { ENDPOINTS } from '../config/api.js'

const StatCard = ({ icon: Icon, label, value, color = 'text-brand-400', sub }) => (
  <div className="glass-card p-4">
    <div className="flex items-start justify-between">
      <div>
        <p className="text-xs text-gray-500 mb-1">{label}</p>
        <p className={`text-2xl font-bold ${color}`}>{value ?? '—'}</p>
        {sub && <p className="text-xs text-gray-600 mt-0.5">{sub}</p>}
      </div>
      <div className="p-2 rounded-lg bg-white/5">
        <Icon size={16} className={color} />
      </div>
    </div>
  </div>
)

// ─── Attach Repository Modal ─────────────────────────────────────────────────

function GithubBindingModal({ project, isOpen, onClose, onSave, saving }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState(null)

  useEffect(() => {
    if (isOpen) {
      setUrl(project?.github_url || '')
      setError(null)
    }
  }, [isOpen, project])

  if (!isOpen) return null

  const handleSubmit = (e) => {
    e.preventDefault()
    setError(null)
    if (!url.trim()) {
      setError('Enter a GitHub URL or owner/repo')
      return
    }
    onSave({ github_url: url.trim() })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        onClick={onClose}
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
      />
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        className="relative w-full max-w-md glass-card p-6 z-10"
      >
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2.5">
            <div className="p-1.5 rounded-lg bg-brand-500/10 border border-brand-500/20">
              <FolderPlus size={16} className="text-brand-400" />
            </div>
            <h2 className="text-base font-semibold text-white">PR Target Repo</h2>
          </div>
          <button onClick={onClose} className="p-1 rounded hover:bg-white/5 text-gray-500">
            <X size={16} />
          </button>
        </div>

        <p className="text-xs text-gray-400 mb-3">
          Where Bug2PR should push pull requests for this project.
          Paste any GitHub URL — we'll parse <code className="text-brand-400">owner/repo</code> automatically.
        </p>

        <form onSubmit={handleSubmit}>
          <input
            type="text"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            placeholder="https://github.com/owner/repo or owner/repo"
            className="input-dark text-sm w-full mb-2"
            autoFocus
          />
          {project?.github_owner && project?.github_repo && (
            <p className="text-[11px] text-gray-500 mb-3">
              Currently: <code className="text-emerald-400">{project.github_owner}/{project.github_repo}</code>
            </p>
          )}
          {error && (
            <div className="text-xs text-red-400 mb-3">{error}</div>
          )}
          <div className="flex justify-end gap-2 mt-4">
            <button type="button" onClick={onClose} className="btn-ghost text-sm">Cancel</button>
            <button
              type="submit"
              disabled={saving}
              className="btn-gradient text-sm disabled:opacity-50"
            >
              {saving ? 'Saving…' : 'Save binding'}
            </button>
          </div>
        </form>
      </motion.div>
    </div>
  )
}


function AttachRepoModal({ projectId, isOpen, onClose, onAttached }) {
  const [tab, setTab] = useState('zip')        // 'zip' | 'github'
  const [zipFile, setZipFile] = useState(null)
  const [githubUrl, setGithubUrl] = useState('')
  const [branch, setBranch] = useState('main')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const handleZipChange = (e) => setZipFile(e.target.files[0] || null)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)
    setLoading(true)
    try {
      if (tab === 'zip') {
        if (!zipFile) { setError('Please select a ZIP file'); setLoading(false); return }
        // Upload the ZIP to the existing project by re-creating flow
        // We use the upload endpoint which creates a new project, so instead
        const formData = new FormData()
        formData.append('file', zipFile)
        formData.append('project_name', `project_${projectId}`)
        formData.append('project_id', String(projectId))
        const resp = await fetch(`http://localhost:8001/upload/zip`, {
          method: 'POST',
          body: formData,
        })
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}))
          throw new Error(err.detail || 'ZIP upload failed')
        }
        onAttached()
      } else {
        if (!githubUrl.trim()) { setError('Please enter a GitHub URL'); setLoading(false); return }
        const resp = await fetch(`http://localhost:8001/projects/${projectId}/attach-github`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ github_url: githubUrl, branch }),
        })
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}))
          throw new Error(err.detail || 'Clone failed')
        }
        onAttached()
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        onClick={onClose}
        className="absolute inset-0 bg-black/60 backdrop-blur-sm"
      />
      <motion.div
        initial={{ opacity: 0, scale: 0.95, y: 16 }}
        animate={{ opacity: 1, scale: 1, y: 0 }}
        className="relative w-full max-w-md glass-card p-6 z-10"
      >
        {/* Header */}
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2.5">
            <div className="p-1.5 rounded-lg bg-brand-500/10 border border-brand-500/20">
              <FolderPlus size={16} className="text-brand-400" />
            </div>
            <h2 className="text-base font-semibold text-white">Attach Repository</h2>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-white/5 text-gray-500 hover:text-gray-300">
            <X size={15} />
          </button>
        </div>

        {/* Tabs */}
        <div className="flex gap-1 p-1 bg-dark-800 rounded-lg mb-5">
          {[{ id: 'zip', label: 'Upload ZIP', icon: Upload }, { id: 'github', label: 'GitHub URL', icon: Github }].map(
            ({ id, label, icon: Icon }) => (
              <button
                key={id}
                onClick={() => setTab(id)}
                className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-md text-sm font-medium transition-all ${
                  tab === id ? 'bg-brand-600 text-white' : 'text-gray-400 hover:text-white'
                }`}
              >
                <Icon size={13} />
                {label}
              </button>
            ),
          )}
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          {tab === 'zip' ? (
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">Repository ZIP *</label>
              <input
                type="file"
                accept=".zip"
                onChange={handleZipChange}
                className="block w-full text-sm text-gray-400 file:mr-3 file:py-2 file:px-3
                           file:rounded-lg file:border-0 file:text-xs file:font-medium
                           file:bg-brand-600 file:text-white hover:file:bg-brand-700
                           cursor-pointer"
              />
              {zipFile && <p className="text-xs text-green-400 mt-1.5">Selected: {zipFile.name}</p>}
            </div>
          ) : (
            <div className="space-y-3">
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1.5">GitHub URL *</label>
                <input
                  className="input-dark"
                  placeholder="https://github.com/username/repo"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-gray-400 mb-1.5">Branch</label>
                <input
                  className="input-dark"
                  placeholder="main"
                  value={branch}
                  onChange={(e) => setBranch(e.target.value)}
                />
              </div>
            </div>
          )}

          {error && (
            <p className="text-sm text-red-400 flex items-center gap-1.5">
              <AlertTriangle size={13} /> {error}
            </p>
          )}

          <div className="flex gap-3">
            <button type="button" onClick={onClose} className="btn-ghost flex-1">Cancel</button>
            <button
              type="submit"
              disabled={loading}
              className="btn-gradient flex-1 flex items-center justify-center gap-2"
            >
              {loading ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
              {loading ? 'Attaching...' : 'Attach'}
            </button>
          </div>
        </form>
      </motion.div>
    </div>
  )
}

// ─── Dashboard ────────────────────────────────────────────────────────────────

export default function Dashboard() {
  const { projectId } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const id = parseInt(projectId)

  const [agentStatuses, setAgentStatuses] = useState({})
  const [progress, setProgress] = useState(0)
  const [isRunning, setIsRunning] = useState(false)
  const [showLogsDialog, setShowLogsDialog] = useState(false)
  const [showAttachRepo, setShowAttachRepo] = useState(false)
  const [showGithubEdit, setShowGithubEdit] = useState(false)
  const wsRef = useRef(null)

  const { data: project, isLoading: projLoading } = useQuery({
    queryKey: ['project', id],
    queryFn: () => projectsApi.get(id),
    enabled: !!id,
  })

  const { data: reportData, refetch: refetchReport } = useQuery({
    queryKey: ['report', id],
    queryFn: () => projectsApi.getReport(id),
    enabled: !!id,
    retry: false,
  })

  const { data: risksData } = useQuery({
    queryKey: ['risks', id],
    queryFn: () => projectsApi.getRisks(id),
    enabled: !!id,
    retry: false,
  })

  // WebSocket connection for live updates
  useEffect(() => {
    if (!id) return
    const wsUrl = ENDPOINTS.agentStream(id)
    const ws = new WebSocket(wsUrl)
    wsRef.current = ws

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data)
        if (data.type === 'agent_update') {
          setAgentStatuses((prev) => ({
            ...prev,
            [data.agent_name]: data.status,
          }))
          setProgress(data.progress || 0)
        } else if (data.type === 'analysis_complete') {
          setProgress(100)
          setIsRunning(false)
          qc.invalidateQueries(['report', id])
          qc.invalidateQueries(['project', id])
        }
      } catch {}
    }

    ws.onerror = () => {}
    ws.onclose = () => {}

    return () => ws.close()
  }, [id])

  const runAnalysisMutation = useMutation({
    mutationFn: () => comprehensiveApi.fullAnalysis(id),
    onMutate: () => {
      setIsRunning(true)
      setProgress(0)
      setAgentStatuses({})
    },
    onSuccess: (data) => {
      setIsRunning(false)
      setProgress(100)
      qc.invalidateQueries(['report', id])
      qc.invalidateQueries(['risks', id])
      qc.invalidateQueries(['project', id])
      // Auto-open editor at first affected file if errors found
      const firstFile = data?.debug_report?.affected_files?.[0]
      if (firstFile) {
        navigate(`/projects/${id}/editor?file=${encodeURIComponent(firstFile)}&line=1`)
      }
    },
    onError: () => {
      setIsRunning(false)
    },
  })

  const analyzeRisksMutation = useMutation({
    mutationFn: () => projectsApi.analyzeRisks(id),
    onSuccess: () => qc.invalidateQueries(['risks', id]),
  })

  const updateGithubMutation = useMutation({
    mutationFn: (body) => bug2prApi.updateProjectGithub(id, body),
    onSuccess: () => {
      qc.invalidateQueries(['project', id])
      setShowGithubEdit(false)
    },
  })

  if (projLoading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <Loader2 size={32} className="animate-spin text-brand-400" />
      </div>
    )
  }

  if (!project) {
    return (
      <div className="text-center py-20">
        <p className="text-gray-400">Project not found</p>
        <Link to="/projects" className="btn-ghost mt-4 inline-flex">Back to Projects</Link>
      </div>
    )
  }

  const report = reportData?.full_report || reportData
  const risks = risksData?.risks || []
  const criticalRisks = risks.filter((r) => r.risk_level === 'CRITICAL').length
  const highRisks = risks.filter((r) => r.risk_level === 'HIGH').length

  return (
    <div className="min-h-screen p-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2 text-xs text-gray-500 mb-1.5">
            <Link to="/projects" className="hover:text-gray-300">Projects</Link>
            <ChevronRight size={12} />
            <span className="text-gray-300">{project.name}</span>
          </div>
          <h1 className="text-2xl font-bold text-white">{project.name}</h1>
          {project.description && (
            <p className="text-sm text-gray-400 mt-0.5">{project.description}</p>
          )}
          <div className="flex items-center gap-2 mt-2 text-xs">
            <span className="text-gray-500">Bug2PR pushes to:</span>
            {project.github_owner && project.github_repo ? (
              <a
                href={`https://github.com/${project.github_owner}/${project.github_repo}`}
                target="_blank"
                rel="noreferrer"
                className="text-emerald-400 hover:underline font-mono"
              >
                {project.github_owner}/{project.github_repo}
              </a>
            ) : (
              <span className="text-amber-400 font-mono">(no repo bound — uses .env defaults)</span>
            )}
            <button
              onClick={() => setShowGithubEdit(true)}
              className="text-brand-400 hover:underline ml-1"
            >
              edit
            </button>
          </div>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          <DownloadButton projectId={id} />
          <Link
            to={`/projects/${id}/editor`}
            className="btn-ghost flex items-center gap-1.5 text-sm"
          >
            <Code2 size={14} />
            Editor
          </Link>
          <Link
            to={`/projects/${id}/report`}
            className="btn-ghost flex items-center gap-1.5 text-sm"
          >
            <FileText size={14} />
            Report
          </Link>
        </div>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-6">
        <StatCard
          icon={CheckCircle}
          label="Status"
          value={project.status}
          color={project.status === 'analyzed' ? 'text-green-400' : project.status === 'analyzing' ? 'text-yellow-400' : 'text-gray-400'}
        />
        <StatCard
          icon={AlertTriangle}
          label="Critical Risks"
          value={criticalRisks}
          color={criticalRisks > 0 ? 'text-red-400' : 'text-green-400'}
          sub={`${highRisks} high`}
        />
        <StatCard
          icon={Shield}
          label="Total Risks"
          value={risks.length}
          color="text-orange-400"
        />
        <StatCard
          icon={FileSearch}
          label="Confidence"
          value={report?.confidence_score ? `${Math.round(report.confidence_score * 100)}%` : '—'}
          color="text-brand-400"
        />
      </div>

      {/* Main content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Left: Pipeline + Controls */}
        <div className="space-y-4">
          {/* Analysis controls */}
          <div className="glass-card p-4">
            <h2 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
              <Zap size={15} className="text-brand-400" />
              Analysis Controls
            </h2>

            <div className="space-y-2">
              <button
                onClick={() => runAnalysisMutation.mutate()}
                disabled={isRunning || runAnalysisMutation.isPending}
                className="btn-gradient w-full flex items-center justify-center gap-2"
              >
                {isRunning ? (
                  <>
                    <Loader2 size={15} className="animate-spin" />
                    Analyzing...
                  </>
                ) : (
                  <>
                    <Play size={15} />
                    Run Full Analysis
                  </>
                )}
              </button>

              <button
                onClick={() => setShowLogsDialog(true)}
                className="btn-ghost w-full flex items-center justify-center gap-2 text-sm"
              >
                <FileText size={14} />
                Paste Logs
              </button>

              <button
                onClick={() => analyzeRisksMutation.mutate()}
                disabled={analyzeRisksMutation.isPending}
                className="btn-ghost w-full flex items-center justify-center gap-2 text-sm"
              >
                {analyzeRisksMutation.isPending ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <Shield size={14} />
                )}
                Analyze Risks
              </button>

              {!project.repo_path && (
                <button
                  onClick={() => setShowAttachRepo(true)}
                  className="w-full flex items-center justify-center gap-2 p-2.5 rounded-lg
                             bg-yellow-500/5 border border-yellow-500/20 hover:bg-yellow-500/10
                             transition-colors text-xs text-yellow-400 font-medium"
                >
                  <FolderPlus size={13} />
                  Attach Repository
                </button>
              )}
            </div>
          </div>

          {/* Pipeline visualization */}
          <div className="glass-card p-4">
            <h2 className="text-sm font-semibold text-white mb-3 flex items-center gap-2">
              <Network size={15} className="text-brand-400" />
              Debug Pipeline
            </h2>
            <DebugPipeline
              agentStatuses={agentStatuses}
              progress={progress}
              isRunning={isRunning}
              projectId={id}
            />
          </div>

          {/* Navigation shortcuts */}
          <div className="glass-card p-4">
            <h2 className="text-xs font-medium text-gray-500 uppercase tracking-wider mb-3">Quick Navigation</h2>
            <div className="space-y-1">
              {[
                { to: `/projects/${id}/editor`, icon: Code2, label: 'Code Editor' },
                { to: `/projects/${id}/report`, icon: FileText, label: 'Full Report' },
                { to: `/projects/${id}/agents`, icon: Network, label: 'Agent Monitor' },
              ].map(({ to, icon: Icon, label }) => (
                <Link key={to} to={to} className="nav-item">
                  <Icon size={14} />
                  {label}
                  <ChevronRight size={12} className="ml-auto text-gray-600" />
                </Link>
              ))}
            </div>
          </div>
        </div>

        {/* Center + Right: Results */}
        <div className="lg:col-span-2">
          <div className="glass-card p-4">
            <h2 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <FileSearch size={15} className="text-brand-400" />
              Analysis Results
            </h2>
            <ResultsPanel report={report} projectId={id} />
          </div>
        </div>
      </div>

      {/* Error input dialog */}
      <ErrorInputDialog
        projectId={id}
        isOpen={showLogsDialog}
        onClose={() => setShowLogsDialog(false)}
        onLogsUploaded={() => qc.invalidateQueries(['project', id])}
      />

      {/* Attach Repository modal */}
      <AttachRepoModal
        projectId={id}
        isOpen={showAttachRepo}
        onClose={() => setShowAttachRepo(false)}
        onAttached={() => {
          setShowAttachRepo(false)
          qc.invalidateQueries(['project', id])
          qc.invalidateQueries(['files', id])
        }}
      />

      {/* GitHub Binding Edit modal */}
      <GithubBindingModal
        project={project}
        isOpen={showGithubEdit}
        onClose={() => setShowGithubEdit(false)}
        onSave={(body) => updateGithubMutation.mutate(body)}
        saving={updateGithubMutation.isPending}
      />

      <SmartHelpChatbot projectId={id} />
    </div>
  )
}

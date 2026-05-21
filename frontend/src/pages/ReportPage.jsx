import { useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion } from 'framer-motion'
import {
  ChevronRight, FileText, Shield, AlertTriangle, Wrench,
  Loader2, RefreshCw, Download, CheckCircle, X, Info,
  Code2, Target, Activity, BarChart3, GitPullRequest, Sparkles,
} from 'lucide-react'
import { projectsApi, comprehensiveApi, bug2prApi } from '../api/api.js'
import ResultsPanel from '../components/ResultsPanel.jsx'
import DownloadButton from '../components/DownloadButton.jsx'
import ChangeReportViewer from '../components/ChangeReportViewer.jsx'
import { versionsApi } from '../api/api.js'

const RiskRow = ({ risk, index, projectId }) => {
  // Per-row state for the "Fix this" Bug2PR action
  const [fixing, setFixing] = useState(false)
  const [fixResult, setFixResult] = useState(null)
  const [fixError, setFixError] = useState(null)

  const isAiInsight = risk.risk_type === 'AI_INSIGHT'

  async function handleFix() {
    if (fixing) return
    setFixing(true)
    setFixError(null)
    setFixResult(null)
    try {
      const res = await bug2prApi.fixRisk(projectId, risk)
      setFixResult(res)
    } catch (e) {
      setFixError(e.message || 'Fix request failed')
    } finally {
      setFixing(false)
    }
  }

  const pr = fixResult?.pull_request
  const prOpened = pr?.status === 'opened'
  const prDryRun = pr?.status === 'dry_run'

  return (
    <motion.div
      initial={{ opacity: 0, x: -10 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: index * 0.03 }}
      className="flex items-start gap-3 p-3 rounded-lg bg-dark-800 hover:bg-dark-700 transition-colors"
    >
      <span className={`badge flex-shrink-0 mt-0.5 ${
        risk.risk_level === 'CRITICAL' ? 'badge-critical' :
        risk.risk_level === 'HIGH' ? 'badge-high' :
        risk.risk_level === 'MEDIUM' ? 'badge-medium' :
        'badge-low'
      }`}>
        {risk.risk_level}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <p className="text-sm text-gray-200 font-medium">
            {risk.risk_type?.replace(/_/g, ' ')}
          </p>
          {/* "Fix this" only makes sense for AI INSIGHTS — the rule-based
              findings tend to be stylistic and covered by Auto-Fix instead. */}
          {isAiInsight && !prOpened && !prDryRun && (
            <button
              onClick={handleFix}
              disabled={fixing}
              className="text-[10px] px-2 py-1 rounded bg-brand-500/15 border border-brand-500/30 text-brand-300 hover:bg-brand-500/25 disabled:opacity-50 flex items-center gap-1"
              title="Run Bug2PR on this finding"
            >
              {fixing ? (
                <>
                  <Loader2 size={10} className="animate-spin" />
                  Bob is working… (~60s)
                </>
              ) : (
                <>
                  <Sparkles size={10} />
                  Fix this
                </>
              )}
            </button>
          )}
        </div>
        <p className="text-xs text-gray-500 mt-0.5">{risk.description}</p>
        {risk.file_path && (
          <code className="text-xs text-brand-400 font-mono mt-1 block">
            {risk.file_path}{risk.line_number ? `:${risk.line_number}` : ''}
          </code>
        )}
        {risk.recommendation && (
          <p className="text-xs text-green-400/80 mt-1.5 flex items-start gap-1">
            <Wrench size={10} className="flex-shrink-0 mt-0.5" />
            {risk.recommendation}
          </p>
        )}

        {/* Inline result of the fix run */}
        {prOpened && (
          <a
            href={pr.pr_url}
            target="_blank"
            rel="noreferrer"
            className="mt-2 inline-flex items-center gap-1.5 text-xs px-2 py-1 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 hover:bg-emerald-500/20"
          >
            <GitPullRequest size={11} />
            PR #{pr.pr_number} opened on {pr.branch ? pr.branch.split('/')[0] : 'repo'} →
          </a>
        )}
        {prDryRun && (
          <span className="mt-2 inline-flex items-center gap-1.5 text-xs px-2 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-400">
            <GitPullRequest size={11} />
            Dry run (no GitHub token) — see preview in War Room
          </span>
        )}
        {fixError && (
          <span className="mt-2 inline-flex items-center gap-1.5 text-xs px-2 py-1 rounded bg-red-500/10 border border-red-500/30 text-red-400">
            <X size={11} />
            {fixError}
          </span>
        )}
      </div>
      <div className="flex-shrink-0 text-right">
        <span className="text-sm font-mono text-gray-400">
          {risk.risk_score?.toFixed(1)}
        </span>
      </div>
    </motion.div>
  )
}

const SummaryCard = ({ label, value, color, icon: Icon }) => (
  <div className="glass-card p-4">
    <div className="flex items-center justify-between mb-1">
      <span className="text-xs text-gray-500">{label}</span>
      <Icon size={14} className={color} />
    </div>
    <span className={`text-2xl font-bold ${color}`}>{value}</span>
  </div>
)

export default function ReportPage() {
  const { projectId } = useParams()
  const id = parseInt(projectId)
  const qc = useQueryClient()

  const { data: project } = useQuery({
    queryKey: ['project', id],
    queryFn: () => projectsApi.get(id),
    enabled: !!id,
  })

  const { data: reportData, isLoading: reportLoading, refetch: refetchReport } = useQuery({
    queryKey: ['comprehensive-report', id],
    queryFn: () => comprehensiveApi.getReport(id),
    enabled: !!id,
    retry: false,
  })

  const { data: modificationsData } = useQuery({
    queryKey: ['modifications', id],
    queryFn: () => versionsApi.getModifications(id),
    enabled: !!id,
  })

  const autoFixMutation = useMutation({
    mutationFn: () => comprehensiveApi.autoFix(id, {}),
    onSuccess: () => {
      qc.invalidateQueries(['modifications', id])
      qc.invalidateQueries(['comprehensive-report', id])
    },
    onError: (error) => {
      console.error('Auto-fix error:', error)
      // Silently handle error - don't show to user
    },
  })

  const risks = reportData?.risks || []
  const debugReport = reportData?.debug_report?.full_report || reportData?.debug_report
  const modifications = modificationsData?.modifications || []

  const criticalCount = risks.filter((r) => r.risk_level === 'CRITICAL').length
  const highCount = risks.filter((r) => r.risk_level === 'HIGH').length
  const totalScore = risks.reduce((sum, r) => sum + (r.risk_score || 0), 0)

  return (
    <div className="min-h-screen p-6">
      {/* Header */}
      <div className="flex items-start justify-between gap-4 mb-6">
        <div>
          <div className="flex items-center gap-2 text-xs text-gray-500 mb-1.5">
            <Link to="/projects" className="hover:text-gray-300">Projects</Link>
            <ChevronRight size={11} />
            <Link to={`/projects/${id}`} className="hover:text-gray-300">{project?.name || `#${id}`}</Link>
            <ChevronRight size={11} />
            <span className="text-gray-300">Report</span>
          </div>
          <h1 className="text-2xl font-bold text-white">Analysis Report</h1>
          <p className="text-sm text-gray-500 mt-0.5">Comprehensive debugging & risk analysis</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => refetchReport()}
            className="btn-ghost flex items-center gap-1.5 text-sm"
          >
            <RefreshCw size={14} />
            Refresh
          </button>
          <button
            onClick={() => autoFixMutation.mutate()}
            disabled={autoFixMutation.isPending}
            className="btn-gradient flex items-center gap-1.5 text-sm"
          >
            {autoFixMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Wrench size={14} />
            )}
            Auto-Fix
          </button>
          <DownloadButton projectId={id} />
        </div>
      </div>

      {/* Auto-fix result */}
      {autoFixMutation.data && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className={`mb-4 p-3 rounded-lg flex items-center gap-2 ${
            autoFixMutation.data.success_count > 0
              ? 'bg-green-500/10 border border-green-500/20'
              : 'bg-blue-500/10 border border-blue-500/20'
          }`}
        >
          {autoFixMutation.data.success_count > 0 ? (
            <CheckCircle size={16} className="text-green-400 flex-shrink-0" />
          ) : (
            <Info size={16} className="text-blue-400 flex-shrink-0" />
          )}
          <p className={`text-sm ${
            autoFixMutation.data.success_count > 0 ? 'text-green-400' : 'text-blue-400'
          }`}>
            {autoFixMutation.data.message}
            {autoFixMutation.data.success_count > 0 && ` (${autoFixMutation.data.success_count} fixes applied)`}
          </p>
        </motion.div>
      )}

      {reportLoading ? (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-48 rounded-xl shimmer" />
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          {/* Risk summary cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <SummaryCard label="Total Risks" value={risks.length} color="text-brand-400" icon={Shield} />
            <SummaryCard label="Critical" value={criticalCount} color="text-red-400" icon={AlertTriangle} />
            <SummaryCard label="High" value={highCount} color="text-orange-400" icon={Activity} />
            <SummaryCard
              label="Risk Score"
              value={totalScore.toFixed(1)}
              color={totalScore > 30 ? 'text-red-400' : totalScore > 15 ? 'text-orange-400' : 'text-green-400'}
              icon={BarChart3}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            {/* Debug report */}
            <div className="glass-card p-5">
              <div className="flex items-center gap-2 mb-4">
                <Target size={16} className="text-brand-400" />
                <h2 className="text-sm font-semibold text-white">Debug Analysis</h2>
              </div>
              <ResultsPanel report={debugReport} />
            </div>

            {/* Risk list */}
            <div className="glass-card p-5">
              <div className="flex items-center gap-2 mb-4">
                <Shield size={16} className="text-brand-400" />
                <h2 className="text-sm font-semibold text-white">Risk Report</h2>
                <span className="text-xs text-gray-500">({risks.length})</span>
              </div>
              {risks.length === 0 ? (
                <div className="text-center py-8">
                  <CheckCircle size={32} className="mx-auto mb-2 text-green-400 opacity-60" />
                  <p className="text-sm text-gray-500">No risks found. Run analysis to scan.</p>
                </div>
              ) : (
                <div className="space-y-2 max-h-96 overflow-y-auto pr-1">
                  {risks.slice(0, 20).map((risk, i) => (
                    <RiskRow
                      key={risk.id || i}
                      risk={risk}
                      index={i}
                      projectId={id}
                    />
                  ))}
                  {risks.length > 20 && (
                    <p className="text-xs text-gray-600 text-center py-2">
                      +{risks.length - 20} more risks
                    </p>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Changes / Modifications */}
          <div className="glass-card p-5">
            <div className="flex items-center gap-2 mb-4">
              <Code2 size={16} className="text-brand-400" />
              <h2 className="text-sm font-semibold text-white">Applied Changes</h2>
            </div>
            <ChangeReportViewer modifications={modifications} />
          </div>
        </div>
      )}
    </div>
  )
}

import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'
import {
  Clock, TrendingUp, Zap, GitPullRequest, Shield, RefreshCw, FolderOpen,
} from 'lucide-react'
import { bug2prApi, projectsApi } from '../api/api.js'

function StatCard({ icon: Icon, label, value, sub, accent = 'brand' }) {
  const accentMap = {
    brand: 'text-brand-400 from-brand-500/10 to-brand-500/0',
    emerald: 'text-emerald-400 from-emerald-500/10 to-emerald-500/0',
    amber: 'text-amber-400 from-amber-500/10 to-amber-500/0',
    purple: 'text-accent-purple from-purple-500/10 to-purple-500/0',
  }[accent]

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className={`glass-card p-5 bg-gradient-to-br ${accentMap}`}
    >
      <div className="flex items-center gap-2 mb-2">
        <Icon size={16} className={accentMap.split(' ')[0]} />
        <span className="text-xs font-semibold text-gray-400 uppercase tracking-wider">{label}</span>
      </div>
      <div className="text-3xl font-bold text-white tabular-nums">{value}</div>
      {sub && <div className="text-[11px] text-gray-500 mt-1">{sub}</div>}
    </motion.div>
  )
}

function formatTime(s) {
  if (s == null) return '—'
  if (s < 60) return `${Number(s).toFixed(1)}s`
  if (s < 3600) return `${(s / 60).toFixed(1)}m`
  return `${(s / 3600).toFixed(1)}h`
}

function RecentRow({ run, index }) {
  const verdictColor =
    run.audit_verdict === 'PASS'
      ? 'text-emerald-400'
      : run.audit_verdict === 'FAIL'
      ? 'text-amber-400'
      : 'text-gray-500'

  const prDisplay = run.pr_url ? (
    <a href={run.pr_url} target="_blank" rel="noreferrer" className="text-brand-400 hover:underline">
      #{run.pr_number}
    </a>
  ) : run.pr_status === 'dry_run' ? (
    <span className="text-amber-400 text-xs">dry-run</span>
  ) : (
    <span className="text-gray-500 text-xs">{run.pr_status || '—'}</span>
  )

  return (
    <motion.tr
      initial={{ opacity: 0, x: -4 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ delay: index * 0.03 }}
      className="border-b border-white/5 hover:bg-white/[0.02]"
    >
      <td className="py-2.5 px-3 text-xs text-gray-300 font-medium">
        <div>{run.error_type}</div>
        {run.project_name && (
          <div className="text-[10px] text-gray-500 mt-0.5">
            {run.project_name}
            {run.target_repo ? ` · ${run.target_repo}` : ''}
          </div>
        )}
      </td>
      <td className="py-2.5 px-3 text-xs text-gray-500 max-w-xs truncate font-mono">
        {run.error_message}
      </td>
      <td className="py-2.5 px-3 text-xs text-gray-300 tabular-nums">
        {run.elapsed_seconds}s
      </td>
      <td className="py-2.5 px-3 text-xs">
        <span className="text-emerald-400">{Math.round((run.confidence_score || 0) * 100)}%</span>
      </td>
      <td className={`py-2.5 px-3 text-xs ${verdictColor}`}>
        <Shield size={11} className="inline mr-1" />
        {run.audit_verdict || '—'}
      </td>
      <td className="py-2.5 px-3 text-xs">{prDisplay}</td>
    </motion.tr>
  )
}

export default function MTTRDashboard() {
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [projects, setProjects] = useState([])
  const [filterProjectId, setFilterProjectId] = useState(null) // null = all

  async function load(projectId = filterProjectId) {
    setLoading(true)
    try {
      const data = await bug2prApi.mttrStats(projectId)
      setStats(data)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  // Load projects once
  useEffect(() => {
    projectsApi.list()
      .then((r) => setProjects(r?.projects || []))
      .catch(() => {})
  }, [])

  // Reload stats whenever the filter changes; poll every 10s
  useEffect(() => {
    load(filterProjectId)
    const interval = setInterval(() => load(filterProjectId), 10000)
    return () => clearInterval(interval)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [filterProjectId])

  if (!stats) {
    return (
      <div className="p-8 text-sm text-gray-500">
        {loading ? 'Loading…' : 'No data yet.'}
      </div>
    )
  }

  const speedup = stats.speedup_percent
  const avg = stats.avg_seconds
  const total = stats.total_runs
  const fastest = stats.fastest_seconds

  return (
    <div className="min-h-screen p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold text-white mb-1">
              MTTR Dashboard
            </h1>
            <p className="text-sm text-gray-500">
              Mean time to PR — measured against the 5-hour industry baseline.
            </p>
          </div>
          <div className="flex items-center gap-3">
            {projects.length > 0 && (
              <div className="flex items-center gap-2">
                <FolderOpen size={14} className="text-gray-500" />
                <select
                  value={filterProjectId ?? ''}
                  onChange={(e) =>
                    setFilterProjectId(e.target.value ? Number(e.target.value) : null)
                  }
                  className="input-dark text-sm py-1.5"
                >
                  <option value="">All projects</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
            <button onClick={() => load(filterProjectId)} className="btn-ghost">
              <RefreshCw size={14} className="inline mr-2" />
              Refresh
            </button>
          </div>
        </div>

        {/* Top stats */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
          <StatCard
            icon={Clock}
            label="Total Runs"
            value={total}
            sub="since backend start"
            accent="brand"
          />
          <StatCard
            icon={Zap}
            label="Avg Time to PR"
            value={formatTime(avg)}
            sub={`vs ${formatTime(stats.manual_mttr_hours * 3600)} manual`}
            accent="emerald"
          />
          <StatCard
            icon={TrendingUp}
            label="Speedup"
            value={`${speedup}%`}
            sub="faster than manual"
            accent="purple"
          />
          <StatCard
            icon={GitPullRequest}
            label="Fastest"
            value={formatTime(fastest)}
            sub="record"
            accent="amber"
          />
        </div>

        {/* Recent runs */}
        <div className="glass-card overflow-hidden">
          <div className="px-5 py-4 border-b border-white/5 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent runs</h2>
            <span className="text-[10px] text-gray-500 uppercase tracking-wider">
              auto-refreshes every 10s
            </span>
          </div>
          {stats.recent && stats.recent.length > 0 ? (
            <table className="w-full">
              <thead>
                <tr className="border-b border-white/5 bg-white/[0.02]">
                  <th className="py-2.5 px-3 text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider">Error</th>
                  <th className="py-2.5 px-3 text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider">Message</th>
                  <th className="py-2.5 px-3 text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider">Time</th>
                  <th className="py-2.5 px-3 text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider">Confidence</th>
                  <th className="py-2.5 px-3 text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider">Audit</th>
                  <th className="py-2.5 px-3 text-left text-[10px] font-semibold text-gray-500 uppercase tracking-wider">PR</th>
                </tr>
              </thead>
              <tbody>
                {stats.recent.map((run, i) => (
                  <RecentRow key={i} run={run} index={i} />
                ))}
              </tbody>
            </table>
          ) : (
            <div className="p-8 text-center">
              <div className="text-sm text-gray-500 mb-2">No runs yet.</div>
              <div className="text-xs text-gray-600">
                Head to the War Room to fire your first Bug2PR pipeline.
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

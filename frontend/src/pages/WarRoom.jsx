import { useEffect, useMemo, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Play, Zap, GitPullRequest, Shield, FlaskConical,
  CheckCircle2, AlertTriangle, XCircle, Clock, Bug,
  Sparkles, Github, Send, Terminal, FolderOpen,
} from 'lucide-react'
import { bug2prApi, projectsApi } from '../api/api.js'
import { WS_BASE_URL } from '../config/api.js'

// Tip: this is the headline page — keep visuals tight and reactive.

const AGENT_STATUS = {
  IDLE: 'idle',
  RUNNING: 'running',
  COMPLETED: 'completed',
  FAILED: 'failed',
}

const DEFAULT_AGENTS = [
  { id: 'log_analyst',       display_name: 'Log Analyst',         avatar: '🔍', color: '#3B82F6', progress_at: 15 },
  { id: 'code_reader',       display_name: 'Code Reader',         avatar: '📂', color: '#8B5CF6', progress_at: 30 },
  { id: 'code_retrieval',    display_name: 'Code Retrieval',      avatar: '🧭', color: '#06B6D4', progress_at: 50 },
  { id: 'root_cause_analyst',display_name: 'Root Cause Analyst',  avatar: '🧠', color: '#F59E0B', progress_at: 70 },
  { id: 'fix_engineer',      display_name: 'Fix Engineer',        avatar: '🔧', color: '#10B981', progress_at: 85 },
  { id: 'test_writer',       display_name: 'Test Writer',         avatar: '🧪', color: '#EC4899', progress_at: 90 },
  { id: 'security_auditor',  display_name: 'Security Auditor',    avatar: '🛡️', color: '#EF4444', progress_at: 95 },
  { id: 'reporter',          display_name: 'Reporter',            avatar: '📤', color: '#6366F1', progress_at: 100 },
]

const AGENT_BUBBLES = {
  'Log Analyst':         'Parsing logs and isolating the error signal…',
  'Code Reader':         'Locating affected files and line numbers…',
  'Code Retrieval':      'Semantic search across the repo for context…',
  'Root Cause Analyst':  'Reasoning about *why* this bug happened…',
  'Fix Engineer':        'Writing the patch…',
  'Test Writer':         'Generating a regression test…',
  'Security Auditor':    'Auditing the patch for new vulnerabilities…',
  'Reporter':            'Compiling the report and opening the PR…',
}

function AgentAvatar({ agent, status, isActive }) {
  const statusBorder = {
    [AGENT_STATUS.IDLE]:      'border-white/10',
    [AGENT_STATUS.RUNNING]:   'border-yellow-400/50 animate-pulse',
    [AGENT_STATUS.COMPLETED]: 'border-emerald-400/60',
    [AGENT_STATUS.FAILED]:    'border-red-500/60',
  }[status]

  const statusBadge = {
    [AGENT_STATUS.IDLE]:      null,
    [AGENT_STATUS.RUNNING]:   <span className="status-dot bg-yellow-400 animate-pulse" />,
    [AGENT_STATUS.COMPLETED]: <CheckCircle2 size={12} className="text-emerald-400" />,
    [AGENT_STATUS.FAILED]:    <XCircle size={12} className="text-red-400" />,
  }[status]

  return (
    <motion.div
      initial={false}
      animate={{
        scale: isActive ? 1.05 : 1,
        boxShadow: isActive
          ? `0 0 32px ${agent.color}55`
          : '0 0 0 transparent',
      }}
      transition={{ type: 'spring', stiffness: 200, damping: 20 }}
      className={`relative flex flex-col items-center justify-center w-24 h-24 rounded-2xl bg-dark-900/80 backdrop-blur border-2 ${statusBorder}`}
    >
      <div className="text-3xl mb-1">{agent.avatar}</div>
      <div className="text-[10px] text-gray-400 text-center px-1 leading-tight">
        {agent.display_name}
      </div>
      <div className="absolute -top-1.5 -right-1.5 w-5 h-5 rounded-full bg-dark-900 border border-white/10 flex items-center justify-center">
        {statusBadge}
      </div>
    </motion.div>
  )
}

function SpeechBubble({ agentName, message, color }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8, scale: 0.9 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.25 }}
      className="relative max-w-md bg-dark-900/80 backdrop-blur border border-white/10 rounded-xl px-4 py-2.5 mb-2"
      style={{ borderLeftColor: color, borderLeftWidth: 3 }}
    >
      <div className="text-[10px] font-medium text-gray-500 mb-0.5">
        {agentName}
      </div>
      <div className="text-sm text-gray-200">{message}</div>
    </motion.div>
  )
}

function TimerDisplay({ seconds }) {
  return (
    <div className="flex flex-col items-center">
      <div className="flex items-baseline gap-1">
        <span className="text-5xl font-bold tabular-nums bg-gradient-to-r from-brand-400 to-accent-purple bg-clip-text text-transparent">
          {seconds.toFixed(1)}
        </span>
        <span className="text-sm text-gray-500">s</span>
      </div>
      <div className="text-xs text-gray-500 uppercase tracking-wider mt-0.5">
        time to PR
      </div>
    </div>
  )
}

function ResultPanel({ result }) {
  if (!result) return null

  const pr = result.pull_request || {}
  const audit = result.security_audit || {}
  const test = result.test_result || {}
  const pipeline = result.pipeline || {}

  const auditPass = audit.verdict === 'PASS'
  const testPass = test.passed
  const prOpened = pr.status === 'opened'
  const prDryRun = pr.status === 'dry_run'

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      className="mt-6 space-y-4"
    >
      <div className="grid grid-cols-3 gap-3">
        {/* Security Audit Card */}
        <div className="glass-card p-4">
          <div className="flex items-center gap-2 mb-2">
            <Shield size={16} className={auditPass ? 'text-emerald-400' : 'text-amber-400'} />
            <span className="text-xs font-semibold text-gray-400 uppercase">Security</span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className={`text-xl font-bold ${auditPass ? 'text-emerald-400' : 'text-amber-400'}`}>
              {audit.verdict || '—'}
            </span>
            <span className="text-xs text-gray-500">{audit.severity || ''}</span>
          </div>
          <div className="text-[10px] text-gray-500 mt-1">
            {audit.audit_method || '—'}
          </div>
        </div>

        {/* Test Card */}
        <div className="glass-card p-4">
          <div className="flex items-center gap-2 mb-2">
            <FlaskConical size={16} className={testPass ? 'text-emerald-400' : 'text-gray-400'} />
            <span className="text-xs font-semibold text-gray-400 uppercase">Regression Test</span>
          </div>
          <div className="flex items-baseline gap-2">
            <span className={`text-xl font-bold ${testPass ? 'text-emerald-400' : test.syntax_ok ? 'text-amber-400' : 'text-red-400'}`}>
              {testPass ? 'PASSED' : test.syntax_ok ? 'WRITTEN' : 'INVALID'}
            </span>
          </div>
          <div className="text-[10px] text-gray-500 mt-1">
            {pipeline.test_framework || 'pytest'} · {pipeline.test_method || ''}
          </div>
        </div>

        {/* PR Card */}
        <div className="glass-card p-4">
          <div className="flex items-center gap-2 mb-2">
            <GitPullRequest size={16} className={prOpened ? 'text-emerald-400' : 'text-gray-400'} />
            <span className="text-xs font-semibold text-gray-400 uppercase">Pull Request</span>
          </div>
          <div className="flex items-baseline gap-2">
            {prOpened ? (
              <a href={pr.pr_url} target="_blank" rel="noreferrer" className="text-xl font-bold text-brand-400 hover:underline">
                #{pr.pr_number} →
              </a>
            ) : prDryRun ? (
              <span className="text-xl font-bold text-amber-400">DRY-RUN</span>
            ) : (
              <span className="text-xl font-bold text-gray-400">—</span>
            )}
          </div>
          <div className="text-[10px] text-gray-500 mt-1">
            {prOpened ? pr.branch : prDryRun ? 'GITHUB_TOKEN missing' : pr.error || pr.status}
          </div>
        </div>
      </div>

      {/* Root cause + Fix snippet */}
      <div className="glass-card p-5">
        <h3 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
          <Sparkles size={14} className="text-brand-400" />
          Root cause &amp; Fix
        </h3>
        <div className="text-xs text-gray-400 mb-3 leading-relaxed">
          {pipeline.root_cause || '—'}
        </div>
        <div className="bg-dark-950 rounded-lg p-3 overflow-x-auto">
          <pre className="text-xs text-gray-300 whitespace-pre-wrap">
            <code>{pipeline.fix_code_snippet || '# no snippet'}</code>
          </pre>
        </div>
        {pipeline.fix_explanation && (
          <div className="text-xs text-gray-500 mt-3 italic">
            {pipeline.fix_explanation}
          </div>
        )}
      </div>

      {/* Generated test */}
      {pipeline.generated_test && (
        <div className="glass-card p-5">
          <h3 className="text-sm font-semibold text-gray-300 mb-3 flex items-center gap-2">
            <FlaskConical size={14} className="text-pink-400" />
            Generated regression test
            <span className="text-[10px] text-gray-500 font-normal">
              ({pipeline.test_name})
            </span>
          </h3>
          <div className="bg-dark-950 rounded-lg p-3 overflow-x-auto">
            <pre className="text-xs text-gray-300 whitespace-pre-wrap">
              <code>{pipeline.generated_test}</code>
            </pre>
          </div>
        </div>
      )}

      {/* PR preview (dry-run mode) */}
      {prDryRun && pr.preview && (
        <div className="glass-card p-5 border-amber-500/20">
          <h3 className="text-sm font-semibold text-amber-400 mb-3 flex items-center gap-2">
            <Github size={14} />
            Pull request preview (dry-run)
          </h3>
          <div className="text-xs text-gray-400 mb-1">
            <span className="text-gray-500">Title:</span> {pr.preview.title}
          </div>
          <div className="text-xs text-gray-400 mb-2">
            <span className="text-gray-500">Branch:</span> <code className="text-brand-400">{pr.preview.branch}</code>
          </div>
          <div className="bg-dark-950 rounded-lg p-3 max-h-64 overflow-y-auto">
            <pre className="text-xs text-gray-400 whitespace-pre-wrap">
              {pr.preview.body}
            </pre>
          </div>
        </div>
      )}
    </motion.div>
  )
}

export default function WarRoom() {
  const [agents, setAgents] = useState(DEFAULT_AGENTS)
  const [demoBugs, setDemoBugs] = useState([])
  const [logs, setLogs] = useState('')
  const [running, setRunning] = useState(false)
  const [agentStatuses, setAgentStatuses] = useState({})
  const [bubbles, setBubbles] = useState([])
  const [activeAgent, setActiveAgent] = useState(null)
  const [seconds, setSeconds] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [wsConnected, setWsConnected] = useState(false)
  const [selectedDemoKey, setSelectedDemoKey] = useState(null)
  const [projects, setProjects] = useState([])
  const [selectedProjectId, setSelectedProjectId] = useState(null)
  const timerRef = useRef(null)
  const wsRef = useRef(null)
  const sessionIdRef = useRef(null)

  const selectedProject = useMemo(
    () => projects.find((p) => p.id === selectedProjectId) || null,
    [projects, selectedProjectId],
  )

  const prTargetLabel = useMemo(() => {
    if (selectedProject?.github_owner && selectedProject?.github_repo) {
      return `${selectedProject.github_owner}/${selectedProject.github_repo}`
    }
    return null
  }, [selectedProject])

  // Bootstrap: load agent metadata + demo bug catalogue + projects
  useEffect(() => {
    Promise.allSettled([
      bug2prApi.listAgents(),
      bug2prApi.listDemoBugs(),
      projectsApi.list(),
    ]).then(([agentsRes, bugsRes, projectsRes]) => {
      if (agentsRes.status === 'fulfilled' && agentsRes.value?.agents) {
        setAgents(agentsRes.value.agents)
      }
      if (bugsRes.status === 'fulfilled' && bugsRes.value?.demo_bugs) {
        setDemoBugs(bugsRes.value.demo_bugs)
      }
      if (projectsRes.status === 'fulfilled' && projectsRes.value?.projects) {
        const ps = projectsRes.value.projects
        setProjects(ps)
        // Auto-select the most recent project that has a GitHub repo bound.
        // Fall back to the first project so the dropdown is never empty.
        const withRepo = ps.find((p) => p.github_owner && p.github_repo)
        setSelectedProjectId((withRepo || ps[0])?.id || null)
      }
    })
  }, [])

  // Timer
  useEffect(() => {
    if (running) {
      const start = Date.now()
      timerRef.current = setInterval(() => {
        setSeconds((Date.now() - start) / 1000)
      }, 100)
    } else if (timerRef.current) {
      clearInterval(timerRef.current)
    }
    return () => timerRef.current && clearInterval(timerRef.current)
  }, [running])

  function pushBubble(agentName, message, color) {
    setBubbles((prev) => [
      ...prev.slice(-5),
      { id: `${agentName}-${Date.now()}-${Math.random()}`, agentName, message, color },
    ])
  }

  // Open WebSocket to receive real-time agent_update events from the backend.
  // Resolves once {type: connected} is received (or fails after 3s).
  function openWebSocket(sessionId) {
    return new Promise((resolve, reject) => {
      try {
        const ws = new WebSocket(`${WS_BASE_URL}/ws/agent-stream/${sessionId}`)
        const timeout = setTimeout(() => {
          if (ws.readyState !== WebSocket.OPEN) {
            ws.close()
            reject(new Error('WebSocket timeout'))
          }
        }, 3000)

        ws.onopen = () => {
          clearTimeout(timeout)
          wsRef.current = ws
          setWsConnected(true)
          resolve(ws)
        }

        ws.onmessage = (evt) => {
          let msg
          try {
            msg = JSON.parse(evt.data)
          } catch {
            return
          }
          if (msg.type === 'agent_update' && msg.agent_id) {
            const id = msg.agent_id
            const status = msg.status === 'running' ? AGENT_STATUS.RUNNING : AGENT_STATUS.COMPLETED
            setAgentStatuses((s) => ({ ...s, [id]: status }))
            if (status === AGENT_STATUS.RUNNING) {
              setActiveAgent(id)
              const agent = DEFAULT_AGENTS.find((a) => a.id === id)
              pushBubble(
                msg.agent_name,
                AGENT_BUBBLES[msg.agent_name] || 'Thinking…',
                agent?.color || '#6366F1',
              )
            }
          } else if (msg.type === 'bug2pr_complete') {
            setActiveAgent(null)
          }
        }

        ws.onerror = () => {
          clearTimeout(timeout)
          setWsConnected(false)
        }

        ws.onclose = () => {
          setWsConnected(false)
          wsRef.current = null
        }
      } catch (e) {
        reject(e)
      }
    })
  }

  function closeWebSocket() {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.close()
    }
    wsRef.current = null
    setWsConnected(false)
  }

  useEffect(() => {
    return () => closeWebSocket()
  }, [])

  async function pickDemoBug(key) {
    try {
      const res = await bug2prApi.injectBug(key)
      if (res?.logs) {
        setLogs(res.logs)
        setSelectedDemoKey(key)
      }
    } catch (e) {
      setError(e.message)
    }
  }

  function handleLogsChange(e) {
    setLogs(e.target.value)
    // If the user edits the logs manually, drop the demo binding
    setSelectedDemoKey(null)
  }

  async function runPipeline() {
    if (!logs.trim()) {
      setError('Paste an error log or click a demo bug to begin')
      return
    }

    setError(null)
    setResult(null)
    setBubbles([])
    setAgentStatuses({})
    setSeconds(0)
    setRunning(true)

    // Use the selected project's id as the WebSocket channel AND for the
    // backend's GitHub repo lookup. When no project is selected we fall back
    // to a session-unique id so the WS still works and the backend uses the
    // .env-default repo.
    const channelId =
      selectedProjectId != null
        ? selectedProjectId
        : Date.now() % 2147483647
    sessionIdRef.current = channelId

    // Try to open WebSocket. If it fails, fall back to a JS-side animation
    // so the UI still feels alive.
    let usingRealStream = false
    try {
      await openWebSocket(channelId)
      usingRealStream = true
    } catch (e) {
      console.warn('WebSocket failed, falling back to simulated progression', e)
    }

    // If WebSocket is unavailable, simulate the agent progression so the
    // bubbles/statuses still update visibly while the pipeline runs.
    let simulateTimer = null
    if (!usingRealStream) {
      const seq = [...agents].sort((a, b) => a.progress_at - b.progress_at)
      let idx = 0
      const tick = () => {
        if (idx >= seq.length) return
        const a = seq[idx]
        setActiveAgent(a.id)
        setAgentStatuses((s) => ({ ...s, [a.id]: AGENT_STATUS.RUNNING }))
        pushBubble(a.display_name, AGENT_BUBBLES[a.display_name] || 'Thinking…', a.color)
        simulateTimer = setTimeout(() => {
          setAgentStatuses((s) => ({ ...s, [a.id]: AGENT_STATUS.COMPLETED }))
          idx += 1
          if (idx < seq.length) simulateTimer = setTimeout(tick, 400)
        }, 600)
      }
      tick()
    }

    try {
      const res = await bug2prApi.run({
        logs,
        project_id: channelId,           // WS broadcast + project repo lookup
        // Explicit override (used only when no project is selected)
        github_owner: selectedProject?.github_owner || undefined,
        github_repo: selectedProject?.github_repo || undefined,
        demo_key: selectedDemoKey,
        run_test: true,
        open_pr: true,
        notify_slack: true,
      })
      setResult(res)
      // Mark all completed
      setAgentStatuses(Object.fromEntries(agents.map((a) => [a.id, AGENT_STATUS.COMPLETED])))
      setActiveAgent(null)
    } catch (e) {
      setError(e.message)
      if (activeAgent) {
        setAgentStatuses((s) => ({ ...s, [activeAgent]: AGENT_STATUS.FAILED }))
      }
    } finally {
      if (simulateTimer) clearTimeout(simulateTimer)
      setRunning(false)
      // Keep WS open briefly to catch the final 'bug2pr_complete' event
      setTimeout(() => closeWebSocket(), 1500)
    }
  }

  const speedupPct = useMemo(() => {
    if (!result?.elapsed_seconds) return null
    const baseline = 5 * 3600 // 5 hours
    return Math.round((1 - result.elapsed_seconds / baseline) * 10000) / 100
  }, [result])

  return (
    <div className="min-h-screen p-8">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <div className="p-2 rounded-xl bg-gradient-to-br from-brand-500 to-accent-purple">
                <Bug size={20} className="text-white" />
              </div>
              <h1 className="text-2xl font-bold text-white">War Room</h1>
              <span className="badge bg-brand-500/20 text-brand-400 border border-brand-500/30">
                Bug2PR
              </span>
            </div>
            <p className="text-sm text-gray-500">
              Watch 8 AI specialists debate, fix, and ship your bug — autonomously.
            </p>
          </div>
          <TimerDisplay seconds={seconds} />
        </div>

        {/* Project picker + PR target */}
        <div className="glass-card p-4 mb-6 flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-3 flex-1 min-w-0">
            <FolderOpen size={16} className="text-brand-400 flex-shrink-0" />
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-xs text-gray-500 uppercase tracking-wider">
                Project
              </span>
              {projects.length > 0 ? (
                <select
                  value={selectedProjectId ?? ''}
                  onChange={(e) => {
                    const id = e.target.value ? Number(e.target.value) : null
                    setSelectedProjectId(id)
                  }}
                  disabled={running}
                  className="input-dark text-sm py-1.5 min-w-[180px]"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                      {p.github_owner && p.github_repo
                        ? ` (${p.github_owner}/${p.github_repo})`
                        : ' (no repo bound)'}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="text-xs text-gray-500">No projects yet — create one via the Projects page</span>
              )}
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <GitPullRequest size={13} className="text-gray-500" />
            <span className="text-gray-500">PR target:</span>
            {prTargetLabel ? (
              <a
                href={`https://github.com/${prTargetLabel}`}
                target="_blank"
                rel="noreferrer"
                className="text-emerald-400 hover:underline font-mono"
              >
                {prTargetLabel}
              </a>
            ) : (
              <span className="text-amber-400 font-mono">.env defaults</span>
            )}
          </div>
        </div>

        {/* Demo bug shortcuts */}
        <div className="mb-6">
          <div className="text-xs text-gray-500 uppercase tracking-wider mb-2">
            🎬 Demo bugs
          </div>
          <div className="flex flex-wrap gap-2">
            {demoBugs.map((b) => (
              <button
                key={b.key}
                onClick={() => pickDemoBug(b.key)}
                disabled={running}
                className="btn-ghost text-xs disabled:opacity-40"
              >
                <Zap size={12} className="inline mr-1" />
                {b.name}
              </button>
            ))}
          </div>
        </div>

        {/* Log input */}
        <div className="glass-card p-4 mb-6">
          <div className="flex items-start gap-2 mb-2">
            <Terminal size={16} className="text-gray-500 mt-1" />
            <div className="flex-1">
              <textarea
                value={logs}
                onChange={handleLogsChange}
                placeholder="Paste an error log or stack trace here…"
                rows={6}
                disabled={running}
                className="input-dark font-mono text-xs"
              />
            </div>
          </div>
          <div className="flex items-center justify-between">
            <div className="text-[11px] text-gray-500">
              {logs.length} chars · pipeline: 8 agents
            </div>
            <button
              onClick={runPipeline}
              disabled={running || !logs.trim()}
              className="btn-gradient disabled:opacity-40"
            >
              {running ? (
                <>
                  <span className="status-dot bg-white animate-pulse mr-2" />
                  Running pipeline…
                </>
              ) : (
                <>
                  <Play size={14} className="inline mr-2" />
                  Run Bug2PR
                </>
              )}
            </button>
          </div>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-sm text-red-300">
            <AlertTriangle size={14} className="inline mr-2" /> {error}
          </div>
        )}

        {/* Agent grid + bubbles */}
        <div className="grid grid-cols-12 gap-6">
          {/* Agent grid */}
          <div className="col-span-12 lg:col-span-7">
            <div className="glass-card p-6">
              <div className="text-xs text-gray-500 uppercase tracking-wider mb-4">
                Agents
              </div>
              <div className="grid grid-cols-4 gap-4 justify-items-center">
                {agents.map((a) => (
                  <AgentAvatar
                    key={a.id}
                    agent={a}
                    status={agentStatuses[a.id] || AGENT_STATUS.IDLE}
                    isActive={activeAgent === a.id}
                  />
                ))}
              </div>
            </div>
          </div>

          {/* Live debate */}
          <div className="col-span-12 lg:col-span-5">
            <div className="glass-card p-6 h-full min-h-[300px]">
              <div className="text-xs text-gray-500 uppercase tracking-wider mb-4 flex items-center justify-between">
                <span>Live debate</span>
                {running && (
                  wsConnected ? (
                    <span className="text-[10px] text-emerald-400">
                      <span className="status-dot bg-emerald-400 animate-pulse mr-1.5" />
                      live ws
                    </span>
                  ) : (
                    <span className="text-[10px] text-yellow-400">
                      <span className="status-dot bg-yellow-400 animate-pulse mr-1.5" />
                      simulated
                    </span>
                  )
                )}
              </div>
              <div className="space-y-1">
                <AnimatePresence>
                  {bubbles.map((b) => (
                    <SpeechBubble
                      key={b.id}
                      agentName={b.agentName}
                      message={b.message}
                      color={b.color}
                    />
                  ))}
                </AnimatePresence>
                {!bubbles.length && (
                  <div className="text-sm text-gray-600 italic">
                    Run Bug2PR to start the debate…
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Result panel */}
        {result && (
          <>
            {speedupPct !== null && (
              <div className="mt-6 glass-card p-4 flex items-center justify-between bg-gradient-to-r from-emerald-500/5 to-brand-500/5 border-emerald-500/20">
                <div className="flex items-center gap-3">
                  <Clock size={18} className="text-emerald-400" />
                  <div>
                    <div className="text-sm font-semibold text-emerald-400">
                      {speedupPct}% faster than manual debugging
                    </div>
                    <div className="text-[11px] text-gray-500">
                      Baseline: 5h industry MTTR · Bug2PR: {result.elapsed_seconds}s
                    </div>
                  </div>
                </div>
                {result.pull_request?.pr_url && (
                  <a
                    href={result.pull_request.pr_url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn-gradient"
                  >
                    <GitPullRequest size={14} className="inline mr-2" />
                    View PR
                  </a>
                )}
              </div>
            )}
            <ResultPanel result={result} />
          </>
        )}
      </div>
    </div>
  )
}

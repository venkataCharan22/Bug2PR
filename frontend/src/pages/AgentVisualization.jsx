import { useState, useEffect, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ChevronRight, Network, Activity, Wifi, WifiOff,
  FileSearch, MapPin, Database, Brain, Wrench, FileCheck,
  Clock, CheckCircle, Loader2, AlertCircle, Pause, Play, Zap,
} from 'lucide-react'
import { projectsApi, comprehensiveApi } from '../api/api.js'
import AnimatedGraph from '../components/AnimatedGraph.jsx'
import CheckpointManager from '../components/CheckpointManager.jsx'
import { ENDPOINTS } from '../config/api.js'

const AGENT_ICONS = {
  'Log Analysis': FileSearch,
  'Error Localization': MapPin,
  'Code Retrieval': Database,
  'Root Cause Analysis': Brain,
  'Fix Suggestion': Wrench,
  'Bug Report': FileCheck,
  'Static Analysis': Activity,
  'Risk Analysis': Activity,
  'Debug Pipeline': Brain,
}

const LOG_COLORS = {
  running: 'text-yellow-400',
  completed: 'text-green-400',
  error: 'text-red-400',
  connected: 'text-blue-400',
  analysis_complete: 'text-green-400',
}

function AgentCard({ name, status, lastMessage, progress }) {
  const Icon = AGENT_ICONS[name] || Activity

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      className={`glass-card p-4 transition-all duration-500 ${
        status === 'running' ? 'border-yellow-500/30 shadow-[0_0_15px_rgba(234,179,8,0.1)]' :
        status === 'completed' ? 'border-green-500/20' :
        status === 'error' ? 'border-red-500/20' :
        ''
      }`}
    >
      <div className="flex items-start gap-3">
        <div className={`p-2 rounded-lg border ${
          status === 'running' ? 'bg-yellow-500/10 border-yellow-500/30' :
          status === 'completed' ? 'bg-green-500/10 border-green-500/30' :
          status === 'error' ? 'bg-red-500/10 border-red-500/30' :
          'bg-white/5 border-white/5'
        }`}>
          <Icon size={16} className={
            status === 'running' ? 'text-yellow-400' :
            status === 'completed' ? 'text-green-400' :
            status === 'error' ? 'text-red-400' :
            'text-gray-500'
          } />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center justify-between gap-2">
            <p className="text-sm font-medium text-white">{name}</p>
            <div className="flex items-center gap-1.5">
              {status === 'running' && <Loader2 size={12} className="animate-spin text-yellow-400" />}
              {status === 'completed' && <CheckCircle size={12} className="text-green-400" />}
              {status === 'error' && <AlertCircle size={12} className="text-red-400" />}
              {status && (
                <span className={`text-xs capitalize ${
                  status === 'running' ? 'text-yellow-400' :
                  status === 'completed' ? 'text-green-400' :
                  status === 'error' ? 'text-red-400' :
                  'text-gray-600'
                }`}>
                  {status}
                </span>
              )}
            </div>
          </div>
          {lastMessage && (
            <p className="text-xs text-gray-500 mt-1 truncate">{lastMessage}</p>
          )}
          {status === 'running' && typeof progress === 'number' && (
            <div className="mt-2 h-1 bg-dark-800 rounded-full overflow-hidden">
              <motion.div
                className="h-full bg-yellow-500 rounded-full"
                initial={{ width: 0 }}
                animate={{ width: `${progress}%` }}
                transition={{ duration: 0.5 }}
              />
            </div>
          )}
        </div>
      </div>
    </motion.div>
  )
}

function ActivityLog({ entries }) {
  const endRef = useRef(null)
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [entries])

  return (
    <div className="font-mono text-xs space-y-1 max-h-64 overflow-y-auto">
      {entries.length === 0 ? (
        <p className="text-gray-600 py-4 text-center">Waiting for activity...</p>
      ) : (
        entries.map((entry, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, x: -5 }}
            animate={{ opacity: 1, x: 0 }}
            className="flex items-start gap-2"
          >
            <span className="text-gray-600 flex-shrink-0">{entry.time}</span>
            <span className={`flex-shrink-0 ${LOG_COLORS[entry.type] || 'text-gray-400'}`}>
              [{entry.type?.toUpperCase() || 'INFO'}]
            </span>
            <span className="text-gray-300">{entry.message}</span>
          </motion.div>
        ))
      )}
      <div ref={endRef} />
    </div>
  )
}

export default function AgentVisualization() {
  const { projectId } = useParams()
  const id = parseInt(projectId)

  const [connected, setConnected] = useState(false)
  const [agentStatuses, setAgentStatuses] = useState({})
  const [agentMessages, setAgentMessages] = useState({})
  const [activityLog, setActivityLog] = useState([])
  const [progress, setProgress] = useState(0)
  const [paused, setPaused] = useState(false)
  const wsRef = useRef(null)
  const qc = useQueryClient()

  const { data: project } = useQuery({
    queryKey: ['project', id],
    queryFn: () => projectsApi.get(id),
    enabled: !!id,
  })

  const runAnalysisMutation = useMutation({
    mutationFn: () => comprehensiveApi.fullAnalysis(id),
    onMutate: () => {
      setProgress(0)
      setAgentStatuses({})
      addLog('running', 'Analysis started...')
    },
    onSuccess: () => {
      qc.invalidateQueries(['project', id])
      addLog('analysis_complete', 'Analysis finished successfully')
    },
    onError: (err) => addLog('error', err.message || 'Analysis failed'),
  })

  const addLog = (type, message) => {
    const time = new Date().toLocaleTimeString('en-US', { hour12: false })
    setActivityLog((prev) => [...prev.slice(-200), { type, message, time }])
  }

  // WebSocket connection
  useEffect(() => {
    if (!id) return

    const connect = () => {
      const ws = new WebSocket(ENDPOINTS.agentStream(id))
      wsRef.current = ws

      ws.onopen = () => {
        setConnected(true)
        addLog('connected', 'WebSocket connected. Monitoring agent pipeline...')
      }

      ws.onmessage = (event) => {
        if (paused) return
        try {
          const data = JSON.parse(event.data)

          if (data.type === 'agent_update') {
            setAgentStatuses((prev) => ({ ...prev, [data.agent_name]: data.status }))
            setAgentMessages((prev) => ({ ...prev, [data.agent_name]: data.message || '' }))
            if (data.progress) setProgress(data.progress)
            addLog(data.status || 'running', `${data.agent_name}: ${data.message || data.status}`)
          } else if (data.type === 'analysis_complete') {
            setProgress(100)
            addLog('analysis_complete', 'Analysis pipeline completed successfully')
          } else if (data.type === 'error') {
            addLog('error', data.message || 'An error occurred')
          } else if (data.type === 'connected') {
            addLog('connected', data.message)
          }
        } catch {}
      }

      ws.onerror = () => {
        setConnected(false)
        addLog('error', 'WebSocket connection error')
      }

      ws.onclose = () => {
        setConnected(false)
        addLog('error', 'WebSocket disconnected')
        // Auto-reconnect after 3s
        setTimeout(connect, 3000)
      }
    }

    connect()
    return () => wsRef.current?.close()
  }, [id])

  const agentNames = [
    'Log Analysis', 'Error Localization', 'Code Retrieval',
    'Root Cause Analysis', 'Fix Suggestion', 'Bug Report',
  ]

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
            <span className="text-gray-300">Agent Monitor</span>
          </div>
          <h1 className="text-2xl font-bold text-white">Agent Visualization</h1>
          <p className="text-sm text-gray-500 mt-0.5">Real-time multi-agent pipeline monitoring</p>
        </div>

        {/* Controls */}
        <div className="flex items-center gap-3 flex-wrap">
          {/* Connection status pill */}
          <div className={`flex items-center gap-2 px-3 py-1.5 rounded-full border text-xs ${
            connected
              ? 'border-green-500/30 bg-green-500/5 text-green-400'
              : 'border-red-500/30 bg-red-500/5 text-red-400'
          }`}>
            {connected ? <Wifi size={12} /> : <WifiOff size={12} />}
            {connected ? 'Live' : 'Disconnected'}
          </div>

          {/* Pause / Resume */}
          <button
            onClick={() => setPaused(!paused)}
            className="btn-ghost flex items-center gap-1.5 text-sm"
          >
            {paused ? <Play size={14} /> : <Pause size={14} />}
            {paused ? 'Resume' : 'Pause'}
          </button>

          {/* Run Full Analysis */}
          <button
            onClick={() => runAnalysisMutation.mutate()}
            disabled={runAnalysisMutation.isPending}
            className="btn-gradient flex items-center gap-1.5 text-sm"
          >
            {runAnalysisMutation.isPending
              ? <Loader2 size={14} className="animate-spin" />
              : <Zap size={14} />}
            {runAnalysisMutation.isPending ? 'Analyzing...' : 'Run Analysis'}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Graph column */}
        <div className="space-y-4">
          <div className="glass-card p-4">
            <div className="flex items-center gap-2 mb-3">
              <Network size={15} className="text-brand-400" />
              <h2 className="text-sm font-semibold text-white">Pipeline Graph</h2>
            </div>
            <AnimatedGraph statuses={agentStatuses} />
          </div>

          {/* Progress */}
          <div className="glass-card p-4">
            <div className="flex justify-between text-xs text-gray-500 mb-2">
              <span>Overall Progress</span>
              <span>{progress}%</span>
            </div>
            <div className="h-2 bg-dark-800 rounded-full overflow-hidden">
              <motion.div
                className="h-full bg-gradient-to-r from-brand-500 to-accent-purple rounded-full"
                animate={{ width: `${progress}%` }}
                transition={{ duration: 0.5 }}
              />
            </div>
          </div>
        </div>

        {/* Agent cards */}
        <div className="space-y-3">
          <div className="flex items-center gap-2 mb-1">
            <Activity size={15} className="text-brand-400" />
            <h2 className="text-sm font-semibold text-white">Agent Status Cards</h2>
          </div>
          {agentNames.map((name) => (
            <AgentCard
              key={name}
              name={name}
              status={agentStatuses[name] || 'pending'}
              lastMessage={agentMessages[name]}
              progress={progress}
            />
          ))}
        </div>

        {/* Activity log + Checkpoints */}
        <div className="space-y-4">
          {/* Activity log */}
          <div className="glass-card p-4">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Clock size={15} className="text-brand-400" />
                <h2 className="text-sm font-semibold text-white">Activity Log</h2>
              </div>
              <button
                onClick={() => setActivityLog([])}
                className="text-xs text-gray-600 hover:text-gray-400 transition-colors"
              >
                Clear
              </button>
            </div>
            <div className="bg-dark-950 rounded-lg p-3 border border-white/5">
              <ActivityLog entries={activityLog} />
            </div>
          </div>

          {/* Checkpoints */}
          <div className="glass-card p-4">
            <CheckpointManager projectId={id} />
          </div>
        </div>
      </div>
    </div>
  )
}

import { useNavigate } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  FileSearch, MapPin, Database, Brain, Wrench, FileCheck,
  CheckCircle, Loader2, AlertCircle, ArrowRight,
} from 'lucide-react'

const PIPELINE_STEPS = [
  {
    id: 'log_analysis', wsKey: 'Log Analysis', label: 'Log Analysis', icon: FileSearch,
    description: 'Parse errors & stack traces',
    navTo: (id) => `/projects/${id}/editor`,
  },
  {
    id: 'error_localization', wsKey: 'Error Localization', label: 'Localization', icon: MapPin,
    description: 'Identify affected files',
    navTo: (id) => `/projects/${id}/editor`,
  },
  {
    id: 'code_retrieval', wsKey: 'Code Retrieval', label: 'Code Retrieval', icon: Database,
    description: 'Semantic code search',
    navTo: (id) => `/projects/${id}/editor`,
  },
  {
    id: 'root_cause_analysis', wsKey: 'Root Cause Analysis', label: 'Root Cause', icon: Brain,
    description: 'LLM reasoning analysis',
    navTo: (id) => `/projects/${id}/report`,
  },
  {
    id: 'fix_suggestion', wsKey: 'Fix Suggestion', label: 'Fix Suggestion', icon: Wrench,
    description: 'Generate code fixes',
    navTo: (id) => `/projects/${id}/report`,
  },
  {
    id: 'bug_report', wsKey: 'Bug Report', label: 'Bug Report', icon: FileCheck,
    description: 'Compile final report',
    navTo: (id) => `/projects/${id}/report`,
  },
]

function resolveStatus(step, agentStatuses) {
  return agentStatuses[step.id] || agentStatuses[step.wsKey] || agentStatuses[step.label] || 'pending'
}

const StepIcon = ({ step, status }) => {
  const Icon = step.icon
  if (status === 'running')   return <Loader2 size={16} className="animate-spin text-yellow-400" />
  if (status === 'completed') return <CheckCircle size={16} className="text-green-400" />
  if (status === 'error')     return <AlertCircle size={16} className="text-red-400" />
  return <Icon size={16} className="text-gray-500" />
}

const stepBorder = (status, clickable) => {
  const base = 'border transition-all duration-300 '
  if (status === 'running')   return base + 'border-yellow-500/50 bg-yellow-500/5'
  if (status === 'completed') return base + 'border-green-500/40 bg-green-500/5' + (clickable ? ' hover:border-green-400/70 hover:bg-green-500/10 cursor-pointer' : '')
  if (status === 'error')     return base + 'border-red-500/50 bg-red-500/5' + (clickable ? ' hover:border-red-400/70 cursor-pointer' : '')
  return base + 'border-white/5 bg-dark-800/50'
}

export default function DebugPipeline({ agentStatuses = {}, progress = 0, isRunning = false, projectId }) {
  const navigate = useNavigate()

  return (
    <div className="space-y-2">
      {/* Progress bar */}
      <div className="mb-4">
        <div className="flex justify-between text-xs text-gray-500 mb-1.5">
          <span>Analysis Progress</span>
          <span>{progress}%</span>
        </div>
        <div className="h-1.5 bg-dark-800 rounded-full overflow-hidden">
          <motion.div
            className="h-full bg-gradient-to-r from-brand-500 to-accent-purple rounded-full"
            initial={{ width: 0 }}
            animate={{ width: `${progress}%` }}
            transition={{ duration: 0.5, ease: 'easeOut' }}
          />
        </div>
      </div>

      {/* Pipeline steps */}
      <div className="space-y-1.5">
        {PIPELINE_STEPS.map((step, idx) => {
          const status = resolveStatus(step, agentStatuses)
          const clickable = (status === 'completed' || status === 'error') && !!projectId

          return (
            <motion.div
              key={step.id}
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ delay: idx * 0.05 }}
            >
              <div
                onClick={() => clickable && navigate(step.navTo(projectId))}
                className={`flex items-center gap-3 p-3 rounded-lg group ${stepBorder(status, clickable)}`}
                title={clickable ? `Open ${step.label} results →` : undefined}
              >
                <StepIcon step={step} status={status} />
                <div className="flex-1 min-w-0">
                  <p className={`text-sm font-medium truncate ${
                    status === 'completed' ? 'text-green-400' :
                    status === 'running'   ? 'text-yellow-400' :
                    status === 'error'     ? 'text-red-400' :
                    'text-gray-400'
                  }`}>
                    {step.label}
                  </p>
                  <p className="text-xs text-gray-600 truncate">{step.description}</p>
                </div>

                {status === 'running' && (
                  <div className="flex items-center gap-1">
                    {[0, 1, 2].map((i) => (
                      <motion.div
                        key={i}
                        className="w-1 h-1 rounded-full bg-yellow-400"
                        animate={{ opacity: [0.3, 1, 0.3] }}
                        transition={{ duration: 1, delay: i * 0.2, repeat: Infinity }}
                      />
                    ))}
                  </div>
                )}

                {clickable && (
                  <ArrowRight
                    size={13}
                    className="text-gray-600 group-hover:text-brand-400 flex-shrink-0 transition-colors"
                  />
                )}
              </div>
            </motion.div>
          )
        })}
      </div>

      {!isRunning && progress === 0 && (
        <p className="text-xs text-gray-600 text-center py-2">
          Upload logs and click "Run Full Analysis" to start
        </p>
      )}
      {progress === 100 && !isRunning && (
        <p className="text-xs text-green-500/70 text-center py-1 flex items-center justify-center gap-1">
          <CheckCircle size={11} />
          Click any step to view results
        </p>
      )}
    </div>
  )
}

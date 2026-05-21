import { motion } from 'framer-motion'
import {
  AlertTriangle, Target, FileCode, Wrench,
  ChevronDown, ChevronUp, Copy, CheckCircle, ExternalLink,
} from 'lucide-react'
import { useState } from 'react'
import { useNavigate } from 'react-router-dom'

const severityColor = (type) => {
  const map = {
    NullPointerError: 'text-red-400',
    IndexError: 'text-orange-400',
    TypeError: 'text-yellow-400',
    DatabaseError: 'text-red-400',
    SyntaxError: 'text-red-500',
  }
  return map[type] || 'text-brand-400'
}

const ConfidenceMeter = ({ score }) => {
  const pct = Math.round(score * 100)
  const color =
    pct >= 80 ? 'from-green-500 to-emerald-400' :
    pct >= 60 ? 'from-yellow-500 to-amber-400' :
    'from-red-500 to-rose-400'
  return (
    <div>
      <div className="flex justify-between text-xs text-gray-500 mb-1.5">
        <span>Confidence Score</span>
        <span className={pct >= 80 ? 'text-green-400' : pct >= 60 ? 'text-yellow-400' : 'text-red-400'}>
          {pct}%
        </span>
      </div>
      <div className="h-2 bg-dark-800 rounded-full overflow-hidden">
        <motion.div
          className={`h-full bg-gradient-to-r ${color} rounded-full`}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.8, ease: 'easeOut' }}
        />
      </div>
    </div>
  )
}

export const CopyButton = ({ text, label }) => {
  const [copied, setCopied] = useState(false)
  const copy = () => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }
  return (
    <button
      onClick={copy}
      className="flex items-center gap-1 px-2 py-1 rounded-md hover:bg-white/5 text-gray-500 hover:text-gray-300 transition-colors text-xs"
      title="Copy to clipboard"
    >
      {copied ? <CheckCircle size={12} className="text-green-400" /> : <Copy size={12} />}
      {label && <span>{copied ? 'Copied!' : label}</span>}
    </button>
  )
}

const Section = ({ icon: Icon, title, children, defaultOpen = true }) => {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="glass-card overflow-hidden">
      <button
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-4 py-3 hover:bg-white/3 transition-colors"
      >
        <div className="flex items-center gap-2.5">
          <Icon size={15} className="text-brand-400" />
          <span className="text-sm font-medium text-white">{title}</span>
        </div>
        {open ? <ChevronUp size={14} className="text-gray-500" /> : <ChevronDown size={14} className="text-gray-500" />}
      </button>
      {open && (
        <motion.div
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: 'auto', opacity: 1 }}
          className="px-4 pb-4"
        >
          {children}
        </motion.div>
      )}
    </div>
  )
}

export default function ResultsPanel({ report, projectId }) {
  const navigate = useNavigate()

  if (!report) {
    return (
      <div className="text-center py-12 text-gray-500">
        <FileCode size={40} className="mx-auto mb-3 opacity-30" />
        <p className="text-sm">No analysis report yet. Run analysis to see results.</p>
      </div>
    )
  }

  const openInEditor = (filePath, line = 1) => {
    if (!projectId) return
    navigate(`/projects/${projectId}/editor?file=${encodeURIComponent(filePath)}&line=${line}`)
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      className="space-y-3"
    >
      {/* Error type header */}
      <div className="glass-card p-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <AlertTriangle size={16} className="text-red-400" />
              <span className="text-xs text-gray-500 uppercase tracking-wider">Error Detected</span>
            </div>
            <h3 className={`text-xl font-bold ${severityColor(report.error_type)}`}>
              {report.error_type || 'Unknown Error'}
            </h3>
            {report.error_message && (
              <p className="text-sm text-gray-400 mt-1 line-clamp-2">{report.error_message}</p>
            )}
          </div>
          <span className={`badge ${
            report.severity === 'CRITICAL' ? 'badge-critical' :
            report.severity === 'ERROR'    ? 'badge-high' :
            report.severity === 'WARNING'  ? 'badge-medium' :
            'badge-low'
          }`}>
            {report.severity}
          </span>
        </div>
      </div>

      {/* Confidence */}
      <div className="glass-card p-4">
        <ConfidenceMeter score={report.confidence_score || 0} />
        {report.analysis_method && (
          <p className="text-xs text-gray-600 mt-2">
            Analysis method: <span className="text-gray-400">{report.analysis_method}</span>
          </p>
        )}
      </div>

      {/* Root Cause */}
      <Section icon={Target} title="Root Cause">
        <div className="flex items-start gap-2">
          <p className="text-sm text-gray-300 leading-relaxed flex-1">
            {report.root_cause || 'Root cause analysis pending'}
          </p>
          {report.root_cause && <CopyButton text={report.root_cause} />}
        </div>
      </Section>

      {/* Affected Files — clickable to open in editor */}
      {report.affected_files?.length > 0 && (
        <Section icon={FileCode} title={`Affected Files (${report.affected_files.length})`}>
          <div className="space-y-1.5">
            {report.affected_files.map((file, i) => (
              <div
                key={i}
                onClick={() => openInEditor(file, 1)}
                className={`flex items-center gap-2 py-1.5 px-2.5 rounded-md bg-dark-800 group transition-colors
                  ${projectId ? 'hover:bg-dark-700 cursor-pointer' : ''}`}
              >
                <div className="w-1.5 h-1.5 rounded-full bg-red-400 flex-shrink-0" />
                <code className="text-xs text-gray-300 font-mono truncate flex-1">{file}</code>
                {projectId && (
                  <ExternalLink size={11} className="text-gray-600 group-hover:text-brand-400 flex-shrink-0 transition-colors" />
                )}
              </div>
            ))}
          </div>
          {projectId && (
            <p className="text-[10px] text-gray-600 mt-2">Click any file to open in the editor</p>
          )}
        </Section>
      )}

      {/* Suggested Fix */}
      <Section icon={Wrench} title="Suggested Fix">
        <div className="space-y-3">
          <div className="flex items-start gap-2">
            <p className="text-sm text-gray-300 leading-relaxed flex-1">
              {report.suggested_fix || 'No fix suggested'}
            </p>
            {report.suggested_fix && <CopyButton text={report.suggested_fix} />}
          </div>
          {report.fix_code_snippet && (
            <div>
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-xs text-gray-500">Code to apply</span>
                <CopyButton text={report.fix_code_snippet} label="Copy code" />
              </div>
              <pre className="code-block text-xs overflow-x-auto max-h-48">
                {report.fix_code_snippet}
              </pre>
            </div>
          )}
          {report.fix_explanation && (
            <p className="text-xs text-gray-500 italic">{report.fix_explanation}</p>
          )}
        </div>
      </Section>

      {/* Code Context */}
      {report.code_snippet && (
        <Section icon={FileCode} title="Relevant Code Context" defaultOpen={false}>
          <div className="relative">
            <div className="absolute top-2 right-2 z-10">
              <CopyButton text={report.code_snippet} label="Copy" />
            </div>
            <pre className="code-block text-xs overflow-x-auto max-h-60 pr-16">
              {report.code_snippet}
            </pre>
          </div>
        </Section>
      )}
    </motion.div>
  )
}

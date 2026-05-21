import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { GitCommit, ChevronDown, ChevronUp, Plus, Minus, FileCode } from 'lucide-react'

function DiffLine({ line }) {
  if (line.startsWith('+')) {
    return (
      <div className="bg-green-500/10 border-l-2 border-green-500 px-2 py-0.5">
        <code className="text-xs text-green-400 font-mono">{line}</code>
      </div>
    )
  }
  if (line.startsWith('-')) {
    return (
      <div className="bg-red-500/10 border-l-2 border-red-500 px-2 py-0.5">
        <code className="text-xs text-red-400 font-mono">{line}</code>
      </div>
    )
  }
  return (
    <div className="px-2 py-0.5">
      <code className="text-xs text-gray-400 font-mono">{line}</code>
    </div>
  )
}

function generateSimpleDiff(original, modified) {
  if (!original || !modified) return []
  const origLines = original.split('\n').slice(0, 20)
  const modLines = modified.split('\n').slice(0, 20)
  const diff = []

  const maxLen = Math.max(origLines.length, modLines.length)
  for (let i = 0; i < maxLen; i++) {
    const orig = origLines[i]
    const mod = modLines[i]
    if (orig === mod) {
      if (orig !== undefined) diff.push(` ${orig}`)
    } else {
      if (orig !== undefined) diff.push(`-${orig}`)
      if (mod !== undefined) diff.push(`+${mod}`)
    }
  }
  return diff
}

function ChangeItem({ change }) {
  const [expanded, setExpanded] = useState(false)
  const diffLines = generateSimpleDiff(change.original_content, change.modified_content)

  return (
    <div className="glass-card overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center justify-between p-3 hover:bg-white/3 transition-colors"
      >
        <div className="flex items-center gap-2.5">
          <FileCode size={14} className="text-brand-400 flex-shrink-0" />
          <div className="text-left">
            <p className="text-sm font-medium text-white truncate max-w-xs">{change.file_path}</p>
            <p className="text-xs text-gray-500">{change.description || change.change_type}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-600">{new Date(change.created_at).toLocaleTimeString()}</span>
          {expanded ? <ChevronUp size={13} className="text-gray-500" /> : <ChevronDown size={13} className="text-gray-500" />}
        </div>
      </button>

      <AnimatePresence>
        {expanded && (
          <motion.div
            initial={{ height: 0 }}
            animate={{ height: 'auto' }}
            exit={{ height: 0 }}
            className="overflow-hidden"
          >
            <div className="border-t border-white/5 bg-dark-900 overflow-auto max-h-48">
              {diffLines.length > 0 ? (
                diffLines.map((line, i) => <DiffLine key={i} line={line} />)
              ) : (
                <p className="text-xs text-gray-600 p-3">No diff available</p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}

export default function ChangeReportViewer({ modifications = [] }) {
  if (!modifications.length) {
    return (
      <div className="text-center py-8 text-gray-500">
        <GitCommit size={32} className="mx-auto mb-2 opacity-30" />
        <p className="text-sm">No modifications recorded yet</p>
      </div>
    )
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center gap-2 mb-3">
        <GitCommit size={16} className="text-brand-400" />
        <span className="text-sm font-medium text-white">{modifications.length} Changes</span>
      </div>
      {modifications.map((change, i) => (
        <ChangeItem key={change.id || i} change={change} />
      ))}
    </div>
  )
}

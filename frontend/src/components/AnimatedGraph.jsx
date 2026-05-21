import { motion } from 'framer-motion'
import {
  FileSearch, MapPin, Database, Brain, Wrench, FileCheck,
} from 'lucide-react'

const NODES = [
  { id: 'log', label: 'Log Analysis', icon: FileSearch, x: 50, y: 20 },
  { id: 'local', label: 'Localization', icon: MapPin, x: 50, y: 35 },
  { id: 'retrieval', label: 'Code Retrieval', icon: Database, x: 50, y: 50 },
  { id: 'rootcause', label: 'Root Cause', icon: Brain, x: 50, y: 65 },
  { id: 'fix', label: 'Fix Suggestion', icon: Wrench, x: 50, y: 80 },
  { id: 'report', label: 'Bug Report', icon: FileCheck, x: 50, y: 95 },
]

const nodeStatusStyle = (status) => {
  switch (status) {
    case 'running':
      return 'border-yellow-500 bg-yellow-500/10 shadow-[0_0_12px_rgba(234,179,8,0.4)]'
    case 'completed':
      return 'border-green-500 bg-green-500/10 shadow-[0_0_12px_rgba(34,197,94,0.3)]'
    case 'error':
      return 'border-red-500 bg-red-500/10'
    default:
      return 'border-white/10 bg-dark-800/50'
  }
}

export default function AnimatedGraph({ statuses = {} }) {
  return (
    <div className="relative py-4 px-2">
      {/* Connection line */}
      <div className="absolute left-1/2 top-8 bottom-8 w-px bg-gradient-to-b from-brand-500/30 to-accent-purple/30 -translate-x-1/2" />

      <div className="space-y-3 relative z-10">
        {NODES.map((node, idx) => {
          const Icon = node.icon
          const status = statuses[node.label] || statuses[node.id] || 'pending'
          const delay = idx * 0.1

          return (
            <motion.div
              key={node.id}
              initial={{ opacity: 0, scale: 0.9 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ delay, duration: 0.3 }}
              className="flex justify-center"
            >
              <div
                className={`flex items-center gap-3 px-5 py-3 rounded-xl border transition-all duration-500 min-w-[200px] ${nodeStatusStyle(status)}`}
              >
                {/* Pulse ring for running state */}
                {status === 'running' && (
                  <motion.div
                    className="absolute inset-0 rounded-xl border border-yellow-500/30"
                    animate={{ scale: [1, 1.05, 1], opacity: [0.5, 0, 0.5] }}
                    transition={{ duration: 1.5, repeat: Infinity }}
                  />
                )}
                <Icon
                  size={16}
                  className={
                    status === 'running' ? 'text-yellow-400' :
                    status === 'completed' ? 'text-green-400' :
                    status === 'error' ? 'text-red-400' :
                    'text-gray-500'
                  }
                />
                <span className={`text-sm font-medium ${
                  status === 'running' ? 'text-yellow-300' :
                  status === 'completed' ? 'text-green-300' :
                  status === 'error' ? 'text-red-300' :
                  'text-gray-500'
                }`}>
                  {node.label}
                </span>
                <div className={`ml-auto w-2 h-2 rounded-full ${
                  status === 'running' ? 'bg-yellow-400 animate-pulse' :
                  status === 'completed' ? 'bg-green-400' :
                  status === 'error' ? 'bg-red-400' :
                  'bg-gray-600'
                }`} />
              </div>
            </motion.div>
          )
        })}
      </div>
    </div>
  )
}

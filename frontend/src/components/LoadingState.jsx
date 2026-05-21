import { motion } from 'framer-motion'
import { Loader2 } from 'lucide-react'

const STEPS = [
  'Parsing Logs',
  'Indexing Code',
  'Retrieving Context',
  'Running Root Cause Analysis',
  'Generating Fix',
  'Compiling Report',
]

export function LoadingState({ steps = STEPS, currentStep = 0, message = 'Analyzing...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 space-y-6">
      {/* Animated spinner */}
      <div className="relative">
        <div className="w-16 h-16 rounded-full border-2 border-brand-500/20" />
        <motion.div
          className="absolute inset-0 rounded-full border-2 border-transparent border-t-brand-500"
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
        />
        <div className="absolute inset-3 rounded-full bg-brand-500/10 flex items-center justify-center">
          <Loader2 size={18} className="text-brand-400 animate-spin" />
        </div>
      </div>

      <div className="text-center">
        <p className="text-sm font-medium text-white mb-1">{message}</p>
        <p className="text-xs text-gray-500">
          Step {currentStep + 1} of {steps.length}
        </p>
      </div>

      {/* Steps timeline */}
      <div className="w-full max-w-xs space-y-2">
        {steps.map((step, i) => (
          <motion.div
            key={step}
            initial={{ opacity: 0, x: -10 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.1 }}
            className="flex items-center gap-3"
          >
            <div className={`w-2 h-2 rounded-full flex-shrink-0 ${
              i < currentStep
                ? 'bg-green-400'
                : i === currentStep
                ? 'bg-yellow-400 animate-pulse'
                : 'bg-gray-700'
            }`} />
            <span className={`text-xs ${
              i < currentStep
                ? 'text-green-400 line-through'
                : i === currentStep
                ? 'text-yellow-400 font-medium'
                : 'text-gray-600'
            }`}>
              {step}
            </span>
            {i < currentStep && (
              <span className="text-xs text-green-400 ml-auto">Done</span>
            )}
            {i === currentStep && (
              <span className="text-xs text-yellow-400 ml-auto">Running...</span>
            )}
          </motion.div>
        ))}
      </div>
    </div>
  )
}

export function SkeletonCard({ lines = 3 }) {
  return (
    <div className="glass-card p-4 space-y-3">
      {Array.from({ length: lines }).map((_, i) => (
        <div
          key={i}
          className={`h-3 rounded shimmer ${
            i === 0 ? 'w-1/3' : i === lines - 1 ? 'w-2/3' : 'w-full'
          }`}
        />
      ))}
    </div>
  )
}

export function FullPageLoading({ message = 'Loading...' }) {
  return (
    <div className="flex items-center justify-center min-h-screen">
      <div className="text-center">
        <motion.div
          className="w-12 h-12 rounded-full border-2 border-brand-500/30 border-t-brand-500 mx-auto mb-4"
          animate={{ rotate: 360 }}
          transition={{ duration: 1, repeat: Infinity, ease: 'linear' }}
        />
        <p className="text-sm text-gray-400">{message}</p>
      </div>
    </div>
  )
}

export default LoadingState

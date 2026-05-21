import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { Bookmark, Plus, Clock, Loader2, Check } from 'lucide-react'
import { versionsApi } from '../api/api.js'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'

export default function CheckpointManager({ projectId }) {
  const [newName, setNewName] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [showForm, setShowForm] = useState(false)
  const qc = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['checkpoints', projectId],
    queryFn: () => versionsApi.getCheckpoints(projectId),
    enabled: !!projectId,
  })

  const createMutation = useMutation({
    mutationFn: () =>
      versionsApi.createCheckpoint(projectId, { name: newName, description: newDesc }),
    onSuccess: () => {
      qc.invalidateQueries(['checkpoints', projectId])
      setNewName('')
      setNewDesc('')
      setShowForm(false)
    },
  })

  const checkpoints = data?.checkpoints || []

  return (
    <div className="space-y-3">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Bookmark size={14} className="text-brand-400" />
          <span className="text-sm font-medium text-white">Checkpoints</span>
          <span className="text-xs text-gray-500">({checkpoints.length})</span>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="btn-ghost text-xs py-1.5 px-3 flex items-center gap-1.5"
        >
          <Plus size={12} />
          New
        </button>
      </div>

      {/* Create form */}
      <AnimatePresence>
        {showForm && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden"
          >
            <div className="glass-card p-3 space-y-2">
              <input
                className="input-dark text-xs py-2"
                placeholder="Checkpoint name *"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
              <input
                className="input-dark text-xs py-2"
                placeholder="Description (optional)"
                value={newDesc}
                onChange={(e) => setNewDesc(e.target.value)}
              />
              <button
                onClick={() => createMutation.mutate()}
                disabled={!newName.trim() || createMutation.isPending}
                className="btn-gradient text-xs py-1.5 w-full flex items-center justify-center gap-1.5"
              >
                {createMutation.isPending ? <Loader2 size={12} className="animate-spin" /> : <Check size={12} />}
                Save
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* List */}
      {isLoading ? (
        <div className="space-y-2">
          {[1, 2].map((i) => (
            <div key={i} className="h-10 rounded-lg shimmer" />
          ))}
        </div>
      ) : checkpoints.length === 0 ? (
        <p className="text-xs text-gray-600 text-center py-4">No checkpoints yet</p>
      ) : (
        <div className="space-y-1.5">
          {checkpoints.map((cp) => (
            <div
              key={cp.id}
              className="flex items-start gap-2.5 p-2.5 rounded-lg bg-dark-800 hover:bg-dark-700 transition-colors"
            >
              <div className="w-1.5 h-1.5 rounded-full bg-brand-400 mt-1.5 flex-shrink-0" />
              <div className="min-w-0">
                <p className="text-xs font-medium text-white truncate">{cp.name}</p>
                {cp.description && (
                  <p className="text-xs text-gray-500 truncate">{cp.description}</p>
                )}
                <div className="flex items-center gap-1 mt-1">
                  <Clock size={10} className="text-gray-600" />
                  <span className="text-[10px] text-gray-600">
                    {new Date(cp.created_at).toLocaleString()}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

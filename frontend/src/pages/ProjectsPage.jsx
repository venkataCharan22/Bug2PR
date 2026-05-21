import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Plus, Search, FolderOpen, Trash2, ExternalLink,
  Code2, Clock, LayoutGrid, List, X, Activity,
  Bug, GitBranch, Loader2,
} from 'lucide-react'
import { projectsApi } from '../api/api.js'
import FileUpload from '../components/FileUpload.jsx'
import SmartHelpChatbot from '../components/SmartHelpChatbot.jsx'

const StatusBadge = ({ status }) => {
  const map = {
    created: 'badge-info',
    ready: 'badge-low',
    analyzing: 'badge-medium',
    analyzed: 'badge-low',
    cloning: 'badge-medium',
    error: 'badge-critical',
  }
  return <span className={map[status] || 'badge-info'}>{status}</span>
}

function ProjectCard({ project, onDelete, onClick }) {
  const [deleting, setDeleting] = useState(false)

  const handleDelete = async (e) => {
    e.stopPropagation()
    if (!confirm('Delete this project?')) return
    setDeleting(true)
    await onDelete(project.id)
  }

  return (
    <motion.div
      layout
      initial={{ opacity: 0, scale: 0.95 }}
      animate={{ opacity: 1, scale: 1 }}
      exit={{ opacity: 0, scale: 0.95 }}
      whileHover={{ y: -2 }}
      onClick={() => onClick(project.id)}
      className="glass-card-hover p-5 cursor-pointer group"
    >
      {/* Header */}
      <div className="flex items-start justify-between gap-2 mb-3">
        <div className="flex items-center gap-2.5">
          <div className="p-2 rounded-lg bg-brand-500/10 border border-brand-500/20">
            <FolderOpen size={16} className="text-brand-400" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-white group-hover:text-brand-300 transition-colors truncate max-w-[160px]">
              {project.name}
            </h3>
            <StatusBadge status={project.status} />
          </div>
        </div>
        <button
          onClick={handleDelete}
          disabled={deleting}
          className="opacity-0 group-hover:opacity-100 p-1.5 rounded-lg hover:bg-red-500/10 hover:text-red-400 text-gray-600 transition-all"
        >
          {deleting ? <Loader2 size={13} className="animate-spin" /> : <Trash2 size={13} />}
        </button>
      </div>

      {/* Description */}
      <p className="text-xs text-gray-500 mb-3 line-clamp-2 min-h-[2.5rem]">
        {project.description || 'No description provided'}
      </p>

      {/* Footer */}
      <div className="flex items-center gap-3 text-xs text-gray-600">
        <div className="flex items-center gap-1">
          <Clock size={11} />
          {new Date(project.created_at).toLocaleDateString()}
        </div>
        {project.repo_path && (
          <div className="flex items-center gap-1 text-green-500/70">
            <Code2 size={11} />
            Repository
          </div>
        )}
      </div>

      {/* Open button */}
      <div className="mt-3 pt-3 border-t border-white/5 flex items-center justify-between">
        <span className="text-xs text-gray-600">#{project.id}</span>
        <span className="text-xs text-brand-400 flex items-center gap-1 opacity-0 group-hover:opacity-100 transition-opacity">
          Open <ExternalLink size={10} />
        </span>
      </div>
    </motion.div>
  )
}

export default function ProjectsPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [showCreate, setShowCreate] = useState(false)

  const { data, isLoading, isError } = useQuery({
    queryKey: ['projects', search],
    queryFn: () => projectsApi.list(search || undefined),
  })

  const deleteMutation = useMutation({
    mutationFn: (id) => projectsApi.delete(id),
    onSuccess: () => qc.invalidateQueries(['projects']),
  })

  const projects = data?.projects || []

  return (
    <div className="min-h-screen p-6">
      {/* Header */}
      <div className="mb-8">
        <div className="flex items-center gap-3 mb-2">
          <div className="p-2 rounded-xl bg-gradient-to-br from-brand-500 to-accent-purple">
            <Bug size={22} className="text-white" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white">AI Debugging Copilot</h1>
            <p className="text-sm text-gray-500">Multi-agent log & code analysis system</p>
          </div>
        </div>

        {/* Stats row */}
        <div className="flex gap-4 mt-4">
          {[
            { label: 'Total Projects', value: projects.length, color: 'text-brand-400' },
            { label: 'Analyzed', value: projects.filter((p) => p.status === 'analyzed').length, color: 'text-green-400' },
            { label: 'Analyzing', value: projects.filter((p) => p.status === 'analyzing').length, color: 'text-yellow-400' },
          ].map((stat) => (
            <div key={stat.label} className="glass-card px-4 py-2.5 flex items-center gap-3">
              <span className={`text-xl font-bold ${stat.color}`}>{stat.value}</span>
              <span className="text-xs text-gray-500">{stat.label}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Toolbar */}
      <div className="flex items-center gap-3 mb-5">
        <div className="relative flex-1 max-w-xs">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-500" />
          <input
            className="input-dark pl-9 py-2 text-sm"
            placeholder="Search projects..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          {search && (
            <button
              onClick={() => setSearch('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-300"
            >
              <X size={13} />
            </button>
          )}
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="btn-gradient flex items-center gap-2"
        >
          <Plus size={15} />
          New Project
        </button>
      </div>

      {/* Projects grid */}
      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="h-44 rounded-xl shimmer" />
          ))}
        </div>
      ) : isError ? (
        <div className="text-center py-16">
          <Activity size={40} className="mx-auto mb-3 text-red-400 opacity-50" />
          <p className="text-sm text-red-400">Failed to load projects. Is the backend running?</p>
          <p className="text-xs text-gray-600 mt-1">Check that uvicorn is running on port 8001</p>
        </div>
      ) : projects.length === 0 ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="text-center py-20"
        >
          <div className="w-20 h-20 rounded-full bg-brand-500/10 border border-brand-500/20 flex items-center justify-center mx-auto mb-4">
            <FolderOpen size={32} className="text-brand-400" />
          </div>
          <h3 className="text-lg font-semibold text-white mb-2">No Projects Yet</h3>
          <p className="text-sm text-gray-500 mb-5">
            Create a project by uploading a ZIP or cloning from GitHub
          </p>
          <button
            onClick={() => setShowCreate(true)}
            className="btn-gradient inline-flex items-center gap-2"
          >
            <Plus size={15} />
            Create First Project
          </button>
        </motion.div>
      ) : (
        <AnimatePresence mode="popLayout">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {projects.map((project) => (
              <ProjectCard
                key={project.id}
                project={project}
                onDelete={deleteMutation.mutateAsync}
                onClick={(id) => navigate(`/projects/${id}`)}
              />
            ))}
          </div>
        </AnimatePresence>
      )}

      {/* Create Project Modal */}
      <AnimatePresence>
        {showCreate && (
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setShowCreate(false)}
              className="absolute inset-0 bg-black/60 backdrop-blur-sm"
            />
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95 }}
              className="relative w-full max-w-md glass-card p-6 z-10"
            >
              <div className="flex items-center justify-between mb-5">
                <h2 className="text-base font-semibold text-white">New Project</h2>
                <button
                  onClick={() => setShowCreate(false)}
                  className="p-1.5 rounded-lg hover:bg-white/5 text-gray-500 hover:text-gray-300"
                >
                  <X size={16} />
                </button>
              </div>
              <FileUpload
                onProjectCreated={(project) => {
                  qc.invalidateQueries(['projects'])
                  setShowCreate(false)
                  if (project?.id) navigate(`/projects/${project.id}`)
                }}
              />
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      <SmartHelpChatbot />
    </div>
  )
}

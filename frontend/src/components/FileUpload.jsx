import { useState, useCallback } from 'react'
import { useDropzone } from 'react-dropzone'
import { motion, AnimatePresence } from 'framer-motion'
import { Upload, FileArchive, FileText, CheckCircle, X, Github, Loader2 } from 'lucide-react'
import { uploadApi, gitApi } from '../api/api.js'

export default function FileUpload({ onProjectCreated }) {
  const [mode, setMode] = useState('zip') // 'zip' | 'github' | 'logs'
  const [uploading, setUploading] = useState(false)
  const [projectName, setProjectName] = useState('')
  const [description, setDescription] = useState('')
  const [githubUrl, setGithubUrl] = useState('')
  const [branch, setBranch] = useState('main')
  const [zipFile, setZipFile] = useState(null)
  const [logsFile, setLogsFile] = useState(null)
  const [error, setError] = useState(null)
  const [success, setSuccess] = useState(false)
  const [projectId, setProjectId] = useState(null)

  const onDropZip = useCallback((acceptedFiles) => {
    const f = acceptedFiles[0]
    if (f) setZipFile(f)
  }, [])

  const onDropLogs = useCallback((acceptedFiles) => {
    const f = acceptedFiles[0]
    if (f) setLogsFile(f)
  }, [])

  const { getRootProps: getZipProps, getInputProps: getZipInput, isDragActive: isZipDrag } =
    useDropzone({ onDrop: onDropZip, accept: { 'application/zip': ['.zip'] }, maxFiles: 1 })

  const { getRootProps: getLogsProps, getInputProps: getLogsInput, isDragActive: isLogsDrag } =
    useDropzone({
      onDrop: onDropLogs,
      accept: { 'text/plain': ['.txt', '.log'], 'text/*': ['.log', '.txt'] },
      maxFiles: 1,
    })

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError(null)

    if (!projectName.trim()) {
      setError('Project name is required')
      return
    }

    try {
      setUploading(true)
      let result

      if (mode === 'zip') {
        if (!zipFile) { setError('Please select a ZIP file'); return }
        result = await uploadApi.uploadZip(zipFile, projectName, description)
      } else if (mode === 'github') {
        if (!githubUrl.trim()) { setError('Please enter a GitHub URL'); return }
        result = await gitApi.clone({ github_url: githubUrl, project_name: projectName, branch })
      }

      const pid = result?.project_id || result?.project?.id
      setProjectId(pid)

      // Upload logs if provided
      if (logsFile && pid) {
        await uploadApi.uploadLogs(pid, logsFile)
      }

      setSuccess(true)
      onProjectCreated?.(result?.project || { id: pid, name: projectName })

    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  if (success) {
    return (
      <motion.div
        initial={{ scale: 0.9, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        className="text-center py-10"
      >
        <div className="mx-auto mb-4 w-16 h-16 rounded-full bg-green-500/10 border border-green-500/30 flex items-center justify-center">
          <CheckCircle className="text-green-400" size={32} />
        </div>
        <h3 className="text-lg font-semibold text-white mb-1">Project Created!</h3>
        <p className="text-sm text-gray-400">Project ID: {projectId}</p>
      </motion.div>
    )
  }

  return (
    <div className="space-y-5">
      {/* Mode selector */}
      <div className="flex gap-2 p-1 bg-dark-800 rounded-lg">
        {[
          { id: 'zip', label: 'ZIP Upload', icon: FileArchive },
          { id: 'github', label: 'GitHub URL', icon: Github },
        ].map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setMode(id)}
            className={`flex-1 flex items-center justify-center gap-2 py-2 rounded-md text-sm font-medium transition-all ${
              mode === id
                ? 'bg-brand-600 text-white'
                : 'text-gray-400 hover:text-white'
            }`}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        {/* Project name */}
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5">Project Name *</label>
          <input
            className="input-dark"
            placeholder="my-awesome-project"
            value={projectName}
            onChange={(e) => setProjectName(e.target.value)}
          />
        </div>

        {/* Description */}
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5">Description</label>
          <input
            className="input-dark"
            placeholder="Optional description..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>

        {/* ZIP upload */}
        {mode === 'zip' && (
          <div>
            <label className="block text-xs font-medium text-gray-400 mb-1.5">Repository ZIP *</label>
            <div
              {...getZipProps()}
              className={`border-2 border-dashed rounded-lg p-6 text-center cursor-pointer transition-all ${
                isZipDrag
                  ? 'border-brand-500 bg-brand-500/5'
                  : zipFile
                  ? 'border-green-500/50 bg-green-500/5'
                  : 'border-white/10 hover:border-white/20'
              }`}
            >
              <input {...getZipInput()} />
              {zipFile ? (
                <div className="flex items-center justify-center gap-2">
                  <CheckCircle size={16} className="text-green-400" />
                  <span className="text-sm text-green-400">{zipFile.name}</span>
                  <button
                    type="button"
                    onClick={(e) => { e.stopPropagation(); setZipFile(null) }}
                    className="text-gray-500 hover:text-gray-300 ml-1"
                  >
                    <X size={14} />
                  </button>
                </div>
              ) : (
                <div>
                  <Upload size={24} className="mx-auto mb-2 text-gray-500" />
                  <p className="text-sm text-gray-400">
                    {isZipDrag ? 'Drop here' : 'Drag & drop .zip or click to browse'}
                  </p>
                </div>
              )}
            </div>
          </div>
        )}

        {/* GitHub URL */}
        {mode === 'github' && (
          <div className="space-y-3">
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">GitHub URL *</label>
              <input
                className="input-dark"
                placeholder="https://github.com/username/repo"
                value={githubUrl}
                onChange={(e) => setGithubUrl(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-gray-400 mb-1.5">Branch</label>
              <input
                className="input-dark"
                placeholder="main"
                value={branch}
                onChange={(e) => setBranch(e.target.value)}
              />
            </div>
          </div>
        )}

        {/* Logs upload (optional) */}
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5">
            Log File <span className="text-gray-600">(optional)</span>
          </label>
          <div
            {...getLogsProps()}
            className={`border-2 border-dashed rounded-lg p-4 text-center cursor-pointer transition-all ${
              isLogsDrag
                ? 'border-accent-cyan bg-accent-cyan/5'
                : logsFile
                ? 'border-green-500/50 bg-green-500/5'
                : 'border-white/10 hover:border-white/20'
            }`}
          >
            <input {...getLogsInput()} />
            {logsFile ? (
              <div className="flex items-center justify-center gap-2">
                <CheckCircle size={14} className="text-green-400" />
                <span className="text-sm text-green-400">{logsFile.name}</span>
              </div>
            ) : (
              <p className="text-sm text-gray-500">Drop .txt or .log file</p>
            )}
          </div>
        </div>

        {/* Error */}
        <AnimatePresence>
          {error && (
            <motion.div
              initial={{ opacity: 0, y: -4 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0 }}
              className="flex items-center gap-2 p-3 rounded-lg bg-red-500/10 border border-red-500/20 text-sm text-red-400"
            >
              <X size={14} />
              {error}
            </motion.div>
          )}
        </AnimatePresence>

        {/* Submit */}
        <button
          type="submit"
          disabled={uploading}
          className="btn-gradient w-full flex items-center justify-center gap-2"
        >
          {uploading ? (
            <>
              <Loader2 size={16} className="animate-spin" />
              {mode === 'github' ? 'Cloning...' : 'Uploading...'}
            </>
          ) : (
            <>
              <Upload size={16} />
              {mode === 'github' ? 'Clone Repository' : 'Create Project'}
            </>
          )}
        </button>
      </form>
    </div>
  )
}

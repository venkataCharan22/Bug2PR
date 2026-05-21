import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { X, FileText, Send, Loader2, MapPin, AlertTriangle, ExternalLink } from 'lucide-react'
import { uploadApi } from '../api/api.js'

const SEVERITY_COLORS = {
  CRITICAL: 'text-red-400 bg-red-500/10 border-red-500/20',
  ERROR: 'text-orange-400 bg-orange-500/10 border-orange-500/20',
  WARNING: 'text-yellow-400 bg-yellow-500/10 border-yellow-500/20',
  INFO: 'text-blue-400 bg-blue-500/10 border-blue-500/20',
}

export default function ErrorInputDialog({ projectId, isOpen, onClose, onLogsUploaded }) {
  const navigate = useNavigate()
  const [logsText, setLogsText] = useState('')
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState(null)
  const [preview, setPreview] = useState(null)
  const [previewing, setPreviewing] = useState(false)
  const debounceRef = useRef(null)

  // Debounced live parse preview
  useEffect(() => {
    if (!logsText.trim() || logsText.trim().length < 20) {
      setPreview(null)
      return
    }
    clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(async () => {
      setPreviewing(true)
      try {
        const result = await uploadApi.parseLogPreview(logsText)
        setPreview(result)
      } catch {
        // preview is best-effort
      } finally {
        setPreviewing(false)
      }
    }, 400)
    return () => clearTimeout(debounceRef.current)
  }, [logsText])

  // Reset on dialog close
  useEffect(() => {
    if (!isOpen) {
      setLogsText('')
      setPreview(null)
      setError(null)
    }
  }, [isOpen])

  const goToFile = (filePath, line) => {
    onClose()
    navigate(`/projects/${projectId}/editor?file=${encodeURIComponent(filePath)}&line=${line || 1}`)
  }

  const handleSubmit = async () => {
    if (!logsText.trim()) { setError('Please enter log content'); return }
    setError(null)
    setUploading(true)
    try {
      await uploadApi.uploadLogsText(projectId, logsText)
      onLogsUploaded?.()
      onClose()
      // Auto-navigate to editor at the first detected error location
      const firstPair = preview?.file_line_pairs?.[0]
      if (firstPair?.file) {
        navigate(
          `/projects/${projectId}/editor?file=${encodeURIComponent(firstPair.file)}&line=${firstPair.line || 1}`,
        )
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  return (
    <AnimatePresence>
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="absolute inset-0 bg-black/60 backdrop-blur-sm"
          />

          <motion.div
            initial={{ opacity: 0, scale: 0.95, y: 10 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 10 }}
            className="relative w-full max-w-2xl glass-card p-6 z-10"
          >
            {/* Header */}
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2.5">
                <div className="p-1.5 rounded-lg bg-brand-500/10 border border-brand-500/20">
                  <FileText size={16} className="text-brand-400" />
                </div>
                <h2 className="text-base font-semibold text-white">Paste Error Logs</h2>
              </div>
              <button
                onClick={onClose}
                className="p-1.5 rounded-lg hover:bg-white/5 text-gray-500 hover:text-gray-300 transition-colors"
              >
                <X size={16} />
              </button>
            </div>

            <p className="text-sm text-gray-400 mb-3">
              Paste your stack trace or error logs. Detected files open instantly in the editor.
            </p>

            <textarea
              className="w-full h-48 input-dark font-mono text-xs resize-none"
              placeholder={`Traceback (most recent call last):\n  File "app.py", line 42, in get_user\n    return user.name\nAttributeError: 'NoneType' object has no attribute 'name'`}
              value={logsText}
              onChange={(e) => setLogsText(e.target.value)}
              autoFocus
            />

            {/* Live parse preview panel */}
            <AnimatePresence>
              {(preview || previewing) && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="mt-3 rounded-lg bg-dark-800 border border-white/5 overflow-hidden"
                >
                  {previewing ? (
                    <div className="flex items-center gap-2 p-3 text-xs text-gray-500">
                      <Loader2 size={12} className="animate-spin" />
                      Analyzing log...
                    </div>
                  ) : preview && (
                    <div className="p-3 space-y-2">
                      {/* Error type badge + severity */}
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className={`text-xs px-2 py-0.5 rounded-full border font-medium ${
                          SEVERITY_COLORS[preview.severity] || SEVERITY_COLORS.INFO
                        }`}>
                          {preview.severity}
                        </span>
                        <span className="text-xs font-mono text-orange-300">{preview.error_type}</span>
                      </div>

                      {/* Error message */}
                      {preview.error_message && preview.error_message !== 'No logs provided' && (
                        <p className="text-xs text-gray-400 font-mono truncate">{preview.error_message}</p>
                      )}

                      {/* Clickable file locations */}
                      {preview.file_line_pairs?.length > 0 ? (
                        <div>
                          <p className="text-[10px] text-gray-600 uppercase tracking-wider mb-1.5 flex items-center gap-1">
                            <MapPin size={9} />
                            Detected locations — click to jump to file
                          </p>
                          <div className="space-y-1">
                            {preview.file_line_pairs.slice(0, 6).map((pair, i) => (
                              <button
                                key={i}
                                onClick={() => goToFile(pair.file, pair.line)}
                                className="w-full flex items-center gap-2 px-2 py-1.5 rounded text-xs font-mono
                                           bg-dark-900 hover:bg-brand-500/10 border border-white/5
                                           hover:border-brand-500/30 transition-all group text-left"
                              >
                                <span className="text-brand-400 flex-shrink-0 w-8">
                                  {pair.line > 0 ? `L${pair.line}` : '—'}
                                </span>
                                <span className="text-gray-300 truncate flex-1">{pair.file}</span>
                                <ExternalLink
                                  size={10}
                                  className="text-gray-600 group-hover:text-brand-400 flex-shrink-0 transition-colors"
                                />
                              </button>
                            ))}
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs text-gray-600">No file locations detected in this log.</p>
                      )}
                    </div>
                  )}
                </motion.div>
              )}
            </AnimatePresence>

            <AnimatePresence>
              {error && (
                <motion.p
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="text-sm text-red-400 mt-2 flex items-center gap-1.5"
                >
                  <AlertTriangle size={13} /> {error}
                </motion.p>
              )}
            </AnimatePresence>

            <div className="flex gap-3 mt-4">
              <button onClick={onClose} className="btn-ghost flex-1">Cancel</button>
              <button
                onClick={handleSubmit}
                disabled={uploading}
                className="btn-gradient flex-1 flex items-center justify-center gap-2"
              >
                {uploading ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
                {uploading ? 'Saving...' : 'Save & Open Editor'}
              </button>
            </div>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

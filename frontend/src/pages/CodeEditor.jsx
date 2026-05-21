import { useState, useCallback, useEffect, useRef } from 'react'
import { useParams, Link, useSearchParams } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ChevronRight, ChevronDown, File, Folder, FolderOpen,
  Save, Loader2, CheckCircle, Code2, AlertCircle,
  Bug, X, Copy, ExternalLink, ChevronLeft, MapPin,
  Wrench, Target, Shield, AlertTriangle, MessageCircle,
  Send, User,
} from 'lucide-react'
import { projectsApi, comprehensiveApi, uploadApi } from '../api/api.js'

// ─── Helpers ─────────────────────────────────────────────────────────────────

const EXT_COLORS = {
  '.py': 'text-yellow-400', '.js': 'text-yellow-300', '.jsx': 'text-cyan-400',
  '.ts': 'text-blue-400',  '.tsx': 'text-blue-300',  '.html': 'text-orange-400',
  '.css': 'text-pink-400', '.json': 'text-green-400', '.md': 'text-gray-400',
  '.sh': 'text-green-300', '.sql': 'text-purple-400',
}
const getExtColor = (filename) => EXT_COLORS[('.' + (filename?.split('.').pop() || '')).toLowerCase()] || 'text-gray-400'

function flattenTree(nodes, out = {}) {
  for (const n of nodes) { out[n.path] = n; if (n.children) flattenTree(n.children, out) }
  return out
}
function findNodeBySuffix(flatMap, suffix) {
  if (!suffix) return null
  const norm = suffix.replace(/\\/g, '/')
  if (flatMap[norm]) return flatMap[norm]
  for (const [path, node] of Object.entries(flatMap)) {
    if (path.endsWith('/' + norm) || path === norm) return node
  }
  const base = norm.split('/').pop()
  for (const [, node] of Object.entries(flatMap)) {
    if (node.type !== 'directory' && node.name === base) return node
  }
  return null
}

// ─── Copy Button ──────────────────────────────────────────────────────────────

function CopyBtn({ text, label = 'Copy' }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      onClick={() => { navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2000) }}
      className="flex items-center gap-1 px-2 py-0.5 rounded text-[10px] bg-dark-800 hover:bg-dark-700 border border-white/5 text-gray-400 hover:text-gray-200 transition-colors flex-shrink-0"
    >
      {copied ? <CheckCircle size={10} className="text-green-400" /> : <Copy size={10} />}
      {copied ? 'Copied!' : label}
    </button>
  )
}

// ─── File Tree Node ───────────────────────────────────────────────────────────

function TreeNode({ node, depth = 0, onSelect, selectedPath }) {
  const [expanded, setExpanded] = useState(depth < 2)
  const isDir = node.type === 'directory'
  const isSelected = node.path === selectedPath

  return (
    <div>
      <div
        onClick={() => isDir ? setExpanded(!expanded) : onSelect(node)}
        className={`flex items-center gap-1.5 py-1 px-2 rounded cursor-pointer text-xs transition-colors ${
          isSelected ? 'bg-brand-500/10 text-brand-300' : 'text-gray-400 hover:text-white hover:bg-white/5'
        }`}
        style={{ paddingLeft: depth * 12 + 8 }}
      >
        {isDir ? (
          <>
            {expanded ? <ChevronDown size={11} className="flex-shrink-0 text-gray-500" /> : <ChevronRight size={11} className="flex-shrink-0 text-gray-500" />}
            {expanded ? <FolderOpen size={13} className="flex-shrink-0 text-yellow-400" /> : <Folder size={13} className="flex-shrink-0 text-yellow-500/70" />}
          </>
        ) : (
          <>
            <span className="w-3.5" />
            <File size={13} className={`flex-shrink-0 ${getExtColor(node.name)}`} />
          </>
        )}
        <span className="truncate">{node.name}</span>
        {!isDir && node.size && (
          <span className="ml-auto text-[10px] text-gray-600 flex-shrink-0">
            {node.size < 1024 ? `${node.size}B` : `${(node.size / 1024).toFixed(0)}KB`}
          </span>
        )}
      </div>
      {isDir && expanded && node.children?.map((child) => (
        <TreeNode key={child.path} node={child} depth={depth + 1} onSelect={onSelect} selectedPath={selectedPath} />
      ))}
    </div>
  )
}

// ─── AI Error Panel ───────────────────────────────────────────────────────────

function ErrorPanel({ projectId, onJump, currentFile }) {
  const [showChat, setShowChat] = useState(false)
  const [logInput, setLogInput] = useState('')
  const [chatMessages, setChatMessages] = useState([])
  const [isAnalyzing, setIsAnalyzing] = useState(false)
  const chatEndRef = useRef(null)

  const { data: reportData, isLoading } = useQuery({
    queryKey: ['comprehensive-report', projectId],
    queryFn: () => comprehensiveApi.getReport(projectId),
    enabled: !!projectId,
    retry: false,
    staleTime: 30_000,
  })

  const debugReport = reportData?.debug_report?.full_report || reportData?.debug_report
  const risks = reportData?.risks || []

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chatMessages])

  const analyzeLog = async () => {
    if (!logInput.trim() || isAnalyzing) return
    
    const userMessage = { role: 'user', content: logInput, timestamp: Date.now() }
    setChatMessages(prev => [...prev, userMessage])
    setIsAnalyzing(true)
    
    try {
      const response = await uploadApi.parseLogPreview(logInput)
      const botMessage = {
        role: 'bot',
        content: response.error_message || 'Log analyzed successfully',
        data: response,
        timestamp: Date.now()
      }
      setChatMessages(prev => [...prev, botMessage])
      setLogInput('')
    } catch (error) {
      const errorMessage = {
        role: 'bot',
        content: `Error analyzing log: ${error.message}`,
        timestamp: Date.now()
      }
      setChatMessages(prev => [...prev, errorMessage])
    } finally {
      setIsAnalyzing(false)
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-32">
        <Loader2 size={20} className="animate-spin text-brand-400" />
      </div>
    )
  }

  if (showChat) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        exit={{ opacity: 0 }}
        className="flex flex-col h-full"
      >
        {/* Chat header with gradient */}
        <div className="relative flex items-center justify-between px-3 py-2.5 border-b border-white/5 flex-shrink-0 bg-gradient-to-r from-brand-500/5 to-purple-500/5">
          <div className="flex items-center gap-2">
            <motion.div
              animate={{ rotate: [0, 10, -10, 0] }}
              transition={{ duration: 2, repeat: Infinity, repeatDelay: 3 }}
              className="w-7 h-7 rounded-full bg-gradient-to-br from-brand-500/20 to-purple-500/20 border border-brand-500/30 flex items-center justify-center"
            >
              <Bug size={13} className="text-brand-400" />
            </motion.div>
            <div>
              <span className="text-xs font-semibold text-white">AI Log Analyzer</span>
              <div className="flex items-center gap-1 mt-0.5">
                <motion.div
                  animate={{ scale: [1, 1.2, 1] }}
                  transition={{ duration: 2, repeat: Infinity }}
                  className="w-1.5 h-1.5 rounded-full bg-green-400"
                />
                <span className="text-[9px] text-green-400">Ready</span>
              </div>
            </div>
          </div>
          <button
            onClick={() => setShowChat(false)}
            className="flex items-center gap-1 px-2 py-1 rounded-md text-[10px] text-gray-400 hover:text-white hover:bg-white/5 transition-all"
          >
            <ChevronLeft size={10} />
            Back
          </button>
        </div>

        {/* Chat messages with enhanced animations */}
        <div className="flex-1 overflow-y-auto p-3 space-y-3 bg-gradient-to-b from-transparent to-dark-900/20">
          {chatMessages.length === 0 ? (
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              className="text-center py-12"
            >
              <motion.div
                animate={{ y: [0, -10, 0] }}
                transition={{ duration: 3, repeat: Infinity }}
                className="relative inline-block"
              >
                <div className="absolute inset-0 bg-brand-500/20 blur-xl rounded-full" />
                <Bug size={40} className="relative mx-auto mb-3 text-brand-400" />
              </motion.div>
              <motion.p
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.2 }}
                className="text-sm text-gray-400 font-medium"
              >
                Paste your error logs below
              </motion.p>
              <motion.p
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: 0.4 }}
                className="text-xs text-gray-600 mt-1"
              >
                Get instant AI-powered analysis
              </motion.p>
              <motion.div
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={{ delay: 0.6 }}
                className="flex items-center justify-center gap-2 mt-4"
              >
                <div className="px-2 py-1 rounded-full bg-brand-500/10 border border-brand-500/20 text-[9px] text-brand-400">
                  Error Detection
                </div>
                <div className="px-2 py-1 rounded-full bg-purple-500/10 border border-purple-500/20 text-[9px] text-purple-400">
                  File Tracking
                </div>
                <div className="px-2 py-1 rounded-full bg-green-500/10 border border-green-500/20 text-[9px] text-green-400">
                  Quick Jump
                </div>
              </motion.div>
            </motion.div>
          ) : (
            chatMessages.map((msg, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, y: 10, scale: 0.95 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{ duration: 0.3, delay: i * 0.05 }}
                className={`flex gap-2 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
              >
                <motion.div
                  whileHover={{ scale: 1.1 }}
                  className={`w-7 h-7 rounded-full flex-shrink-0 flex items-center justify-center relative ${
                    msg.role === 'bot'
                      ? 'bg-gradient-to-br from-brand-500/20 to-brand-600/20 border border-brand-500/30'
                      : 'bg-gradient-to-br from-purple-500/20 to-purple-600/20 border border-purple-500/30'
                  }`}
                >
                  {msg.role === 'bot' && (
                    <motion.div
                      animate={{ rotate: 360 }}
                      transition={{ duration: 20, repeat: Infinity, ease: "linear" }}
                      className="absolute inset-0 rounded-full border-t border-brand-400/30"
                    />
                  )}
                  {msg.role === 'bot' ? <Bug size={12} className="text-brand-400 relative z-10" /> : <User size={12} className="text-purple-400 relative z-10" />}
                </motion.div>
                <div className={`flex-1 ${msg.role === 'user' ? 'text-right' : ''}`}>
                  <motion.div
                    whileHover={{ scale: 1.01 }}
                    className={`inline-block rounded-xl px-3 py-2 text-xs max-w-full shadow-lg ${
                      msg.role === 'bot'
                        ? 'bg-gradient-to-br from-dark-800 to-dark-900 text-gray-300 rounded-tl-sm border border-white/5'
                        : 'bg-gradient-to-br from-purple-500/10 to-purple-600/10 border border-purple-500/20 text-gray-300 rounded-tr-sm'
                    }`}
                  >
                    <p className="whitespace-pre-wrap break-words leading-relaxed">{msg.content}</p>
                  </motion.div>
                  {msg.data && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: 'auto' }}
                      transition={{ delay: 0.2 }}
                      className="mt-2 space-y-1.5"
                    >
                      {msg.data.error_type && (
                        <motion.div
                          whileHover={{ scale: 1.02 }}
                          className="bg-gradient-to-r from-dark-900 to-dark-800 rounded-lg px-2.5 py-1.5 border border-orange-500/20 shadow-lg"
                        >
                          <span className="text-[9px] text-gray-600 uppercase tracking-wider">Error Type</span>
                          <div className="flex items-center gap-1.5 mt-0.5">
                            <AlertTriangle size={10} className="text-orange-400" />
                            <span className="text-[11px] text-orange-400 font-mono font-semibold">{msg.data.error_type}</span>
                          </div>
                        </motion.div>
                      )}
                      {msg.data.files?.length > 0 && (
                        <motion.div
                          whileHover={{ scale: 1.02 }}
                          className="bg-gradient-to-r from-dark-900 to-dark-800 rounded-lg px-2.5 py-1.5 border border-brand-500/20 shadow-lg"
                        >
                          <span className="text-[9px] text-gray-600 uppercase tracking-wider">Affected Files</span>
                          <div className="space-y-1 mt-1">
                            {msg.data.files.map((file, idx) => (
                              <motion.button
                                key={idx}
                                whileHover={{ x: 3, scale: 1.02 }}
                                whileTap={{ scale: 0.98 }}
                                onClick={() => onJump(file, msg.data.line_numbers?.[idx] || 1)}
                                className="flex items-center gap-1.5 w-full text-left px-2 py-1 rounded bg-dark-800/50 hover:bg-dark-700 border border-white/5 hover:border-brand-500/30 transition-all group"
                              >
                                <File size={9} className="text-brand-400 flex-shrink-0" />
                                <span className="text-[10px] text-brand-400 group-hover:text-brand-300 font-mono truncate flex-1">
                                  {file}
                                </span>
                                <span className="text-[9px] text-gray-600 group-hover:text-gray-400">
                                  :{msg.data.line_numbers?.[idx] || '?'}
                                </span>
                                <ExternalLink size={8} className="text-gray-600 group-hover:text-brand-400 flex-shrink-0" />
                              </motion.button>
                            ))}
                          </div>
                        </motion.div>
                      )}
                    </motion.div>
                  )}
                </div>
              </motion.div>
            ))
          )}
          {isAnalyzing && (
            <motion.div
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              className="flex gap-2"
            >
              <div className="w-7 h-7 rounded-full bg-gradient-to-br from-brand-500/20 to-brand-600/20 border border-brand-500/30 flex items-center justify-center">
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                >
                  <Bug size={12} className="text-brand-400" />
                </motion.div>
              </div>
              <div className="flex items-center gap-2 px-3 py-2 rounded-xl bg-gradient-to-br from-dark-800 to-dark-900 border border-white/5">
                <span className="text-xs text-gray-400">Analyzing</span>
                {[0, 1, 2].map((i) => (
                  <motion.div
                    key={i}
                    className="w-1.5 h-1.5 rounded-full bg-brand-400"
                    animate={{ opacity: [0.3, 1, 0.3], scale: [1, 1.2, 1] }}
                    transition={{ duration: 1, delay: i * 0.2, repeat: Infinity }}
                  />
                ))}
              </div>
            </motion.div>
          )}
          <div ref={chatEndRef} />
        </div>

        {/* Enhanced chat input */}
        <motion.div
          initial={{ y: 20, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          className="p-3 border-t border-white/5 flex-shrink-0 bg-gradient-to-t from-dark-900/50 to-transparent"
        >
          <div className="relative">
            <textarea
              value={logInput}
              onChange={(e) => setLogInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                  e.preventDefault()
                  analyzeLog()
                }
              }}
              placeholder="Paste error logs here... (Ctrl+Enter to analyze)"
              className="w-full bg-gradient-to-br from-dark-800 to-dark-900 border border-white/10 rounded-lg px-3 py-2 text-xs text-gray-300 placeholder-gray-600 focus:outline-none focus:border-brand-500/50 focus:ring-2 focus:ring-brand-500/20 resize-none font-mono transition-all shadow-inner"
              rows={4}
            />
            {logInput && (
              <motion.div
                initial={{ opacity: 0, scale: 0.8 }}
                animate={{ opacity: 1, scale: 1 }}
                className="absolute top-2 right-2 px-2 py-0.5 rounded-full bg-brand-500/20 border border-brand-500/30 text-[9px] text-brand-400"
              >
                {logInput.length} chars
              </motion.div>
            )}
          </div>
          <div className="flex items-center justify-between mt-2">
            <div className="flex items-center gap-2">
              <span className="text-[9px] text-gray-600">Ctrl+Enter to send</span>
              <div className="flex items-center gap-1">
                <div className="w-1 h-1 rounded-full bg-brand-400/50" />
                <span className="text-[8px] text-gray-700">AI Powered</span>
              </div>
            </div>
            <motion.button
              whileHover={{ scale: 1.05 }}
              whileTap={{ scale: 0.95 }}
              onClick={analyzeLog}
              disabled={!logInput.trim() || isAnalyzing}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-[10px] font-medium transition-all shadow-lg ${
                logInput.trim() && !isAnalyzing
                  ? 'bg-gradient-to-r from-brand-500 to-brand-600 hover:from-brand-600 hover:to-brand-700 text-white shadow-brand-500/20'
                  : 'bg-dark-700 text-gray-600 cursor-not-allowed'
              }`}
            >
              {isAnalyzing ? (
                <>
                  <motion.div
                    animate={{ rotate: 360 }}
                    transition={{ duration: 1, repeat: Infinity, ease: "linear" }}
                  >
                    <Loader2 size={11} />
                  </motion.div>
                  Analyzing...
                </>
              ) : (
                <>
                  <Send size={11} />
                  Analyze Log
                </>
              )}
            </motion.button>
          </div>
        </motion.div>
      </motion.div>
    )
  }

  if (!debugReport && risks.length === 0) {
    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="flex flex-col h-full"
      >
        <div className="flex-1 flex flex-col items-center justify-center text-center py-8 px-4">
          <motion.div
            animate={{ y: [0, -10, 0], rotate: [0, 5, -5, 0] }}
            transition={{ duration: 4, repeat: Infinity }}
            className="relative"
          >
            <div className="absolute inset-0 bg-brand-500/20 blur-2xl rounded-full" />
            <Bug size={48} className="relative mx-auto mb-3 text-gray-700" />
          </motion.div>
          <motion.p
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="text-sm text-gray-500 font-medium"
          >
            No analysis report yet.
          </motion.p>
          <motion.p
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
            className="text-xs text-gray-700 mt-1"
          >
            Run analysis from the Dashboard first.
          </motion.p>
          <motion.button
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.5 }}
            whileHover={{ scale: 1.05, y: -2 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => setShowChat(true)}
            className="mt-6 flex items-center gap-2 px-4 py-2 rounded-lg bg-gradient-to-r from-brand-500/10 to-purple-500/10 border border-brand-500/30 text-brand-300 hover:from-brand-500/20 hover:to-purple-500/20 transition-all text-xs font-medium shadow-lg"
          >
            <MessageCircle size={13} />
            Or paste logs here
            <motion.div
              animate={{ x: [0, 3, 0] }}
              transition={{ duration: 1.5, repeat: Infinity }}
            >
              <ChevronRight size={11} />
            </motion.div>
          </motion.button>
        </div>
      </motion.div>
    )
  }

  // Build a unified error list from risks + affected_files
  const fileRisks = risks.filter(r => r.file_path)
  const affectedFiles = debugReport?.affected_files || []

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="flex flex-col h-full"
    >
      {/* Enhanced toggle button */}
      <div className="flex items-center justify-between px-3 py-2.5 border-b border-white/5 flex-shrink-0 bg-gradient-to-r from-transparent via-brand-500/5 to-transparent">
        <div className="flex items-center gap-2">
          <motion.div
            animate={{ rotate: [0, 5, -5, 0] }}
            transition={{ duration: 3, repeat: Infinity, repeatDelay: 2 }}
            className="w-6 h-6 rounded-full bg-gradient-to-br from-brand-500/20 to-brand-600/20 border border-brand-500/30 flex items-center justify-center"
          >
            <Bug size={11} className="text-brand-400" />
          </motion.div>
          <div>
            <span className="text-xs font-semibold text-white">Analysis Report</span>
            <div className="flex items-center gap-1 mt-0.5">
              <motion.div
                animate={{ scale: [1, 1.3, 1] }}
                transition={{ duration: 2, repeat: Infinity }}
                className="w-1 h-1 rounded-full bg-green-400"
              />
              <span className="text-[8px] text-gray-600">Live</span>
            </div>
          </div>
        </div>
        <motion.button
          whileHover={{ scale: 1.05 }}
          whileTap={{ scale: 0.95 }}
          onClick={() => setShowChat(true)}
          className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-[10px] font-medium bg-gradient-to-r from-brand-500/10 to-purple-500/10 border border-brand-500/30 text-brand-300 hover:from-brand-500/20 hover:to-purple-500/20 transition-all shadow-lg"
        >
          <MessageCircle size={11} />
          Log Chat
          <motion.div
            animate={{ x: [0, 2, 0] }}
            transition={{ duration: 1.5, repeat: Infinity }}
          >
            <ChevronRight size={9} />
          </motion.div>
        </motion.button>
      </div>

      <div className="flex-1 overflow-y-auto space-y-4 p-3 text-xs">
        {/* ── AI Root Cause + Fix ── */}
        {debugReport && (
          <section>
            <div className="flex items-center gap-1.5 mb-2">
              <Target size={12} className="text-brand-400" />
              <span className="text-[10px] uppercase tracking-wider text-gray-500 font-medium">AI Root Cause</span>
            </div>

          {/* Error type */}
          <div className="flex items-center gap-2 mb-2 flex-wrap">
            <span className={`px-2 py-0.5 rounded-full border text-[10px] font-medium ${
              debugReport.severity === 'CRITICAL' ? 'text-red-400 border-red-500/30 bg-red-500/10' :
              debugReport.severity === 'ERROR' ? 'text-orange-400 border-orange-500/30 bg-orange-500/10' :
              'text-yellow-400 border-yellow-500/30 bg-yellow-500/10'
            }`}>
              {debugReport.severity || 'ERROR'}
            </span>
            <code className="text-orange-300 font-mono">{debugReport.error_type}</code>
          </div>

          {/* Error message */}
          {debugReport.error_message && (
            <p className="text-gray-400 font-mono text-[10px] bg-dark-800 rounded px-2 py-1.5 mb-2 break-all">
              {debugReport.error_message}
            </p>
          )}

          {/* Root cause */}
          {debugReport.root_cause && (
            <div className="bg-dark-800 rounded p-2 mb-2 border border-white/5">
              <div className="flex items-start justify-between gap-1 mb-1">
                <span className="text-[10px] text-gray-500 uppercase tracking-wider">Root Cause</span>
                <CopyBtn text={debugReport.root_cause} />
              </div>
              <p className="text-gray-300 leading-relaxed">{debugReport.root_cause}</p>
            </div>
          )}

          {/* Suggested fix */}
          {debugReport.suggested_fix && (
            <div className="bg-dark-800 rounded p-2 mb-2 border border-green-500/10">
              <div className="flex items-start justify-between gap-1 mb-1">
                <span className="text-[10px] text-green-500/70 uppercase tracking-wider flex items-center gap-1">
                  <Wrench size={9} /> Suggested Fix
                </span>
                <CopyBtn text={debugReport.suggested_fix} />
              </div>
              <p className="text-green-300/80 leading-relaxed">{debugReport.suggested_fix}</p>
            </div>
          )}

          {/* Fix code snippet */}
          {debugReport.fix_code_snippet && (
            <div className="bg-dark-900 rounded border border-white/5 overflow-hidden mb-2">
              <div className="flex items-center justify-between px-2 py-1 border-b border-white/5">
                <span className="text-[10px] text-gray-500">Paste this fix</span>
                <CopyBtn text={debugReport.fix_code_snippet} label="Copy code" />
              </div>
              <pre className="p-2 text-[10px] text-gray-300 overflow-x-auto max-h-32 font-mono leading-relaxed">
                {debugReport.fix_code_snippet}
              </pre>
            </div>
          )}

          {/* Confidence */}
          {debugReport.confidence_score > 0 && (
            <div className="text-[10px] text-gray-600 flex items-center gap-1.5">
              <span>Confidence:</span>
              <div className="h-1 flex-1 bg-dark-800 rounded-full overflow-hidden">
                <div
                  className="h-full bg-brand-500 rounded-full"
                  style={{ width: `${Math.round(debugReport.confidence_score * 100)}%` }}
                />
              </div>
              <span className="text-gray-400">{Math.round(debugReport.confidence_score * 100)}%</span>
            </div>
          )}
        </section>
      )}

      {/* ── Affected Files ── */}
      {affectedFiles.length > 0 && (
        <section>
          <div className="flex items-center gap-1.5 mb-2">
            <MapPin size={12} className="text-red-400" />
            <span className="text-[10px] uppercase tracking-wider text-gray-500 font-medium">
              Affected Files ({affectedFiles.length})
            </span>
          </div>
          <div className="space-y-1">
            {affectedFiles.map((file, i) => (
              <button
                key={i}
                onClick={() => onJump(file, 1)}
                className={`w-full flex items-center gap-2 px-2 py-1.5 rounded bg-dark-800 hover:bg-dark-700
                  border border-white/5 hover:border-red-500/20 transition-all group text-left
                  ${currentFile === file ? 'border-red-500/30 bg-red-500/5' : ''}`}
              >
                <div className="w-1.5 h-1.5 rounded-full bg-red-400 flex-shrink-0" />
                <span className="font-mono text-gray-300 truncate flex-1">{file}</span>
                <ExternalLink size={9} className="text-gray-600 group-hover:text-brand-400 flex-shrink-0" />
              </button>
            ))}
          </div>
        </section>
      )}

      {/* ── Risk Issues by File ── */}
      {fileRisks.length > 0 && (
        <section>
          <div className="flex items-center gap-1.5 mb-2">
            <Shield size={12} className="text-orange-400" />
            <span className="text-[10px] uppercase tracking-wider text-gray-500 font-medium">
              Risk Issues ({fileRisks.length})
            </span>
          </div>
          <div className="space-y-2">
            {fileRisks.slice(0, 20).map((risk, i) => (
              <div
                key={i}
                className="bg-dark-800 rounded border border-white/5 overflow-hidden"
              >
                {/* File + line header — clickable */}
                <button
                  onClick={() => onJump(risk.file_path, risk.line_number || 1)}
                  className={`w-full flex items-center gap-2 px-2 py-1.5 hover:bg-dark-700 transition-colors text-left group
                    ${currentFile === risk.file_path ? 'bg-brand-500/5' : ''}`}
                >
                  <span className={`text-[9px] px-1.5 py-0.5 rounded font-medium flex-shrink-0 ${
                    risk.risk_level === 'CRITICAL' ? 'bg-red-500/20 text-red-400' :
                    risk.risk_level === 'HIGH'     ? 'bg-orange-500/20 text-orange-400' :
                    risk.risk_level === 'MEDIUM'   ? 'bg-yellow-500/20 text-yellow-400' :
                    'bg-blue-500/20 text-blue-400'
                  }`}>{risk.risk_level}</span>
                  <span className="font-mono text-gray-400 truncate flex-1 text-[10px]">
                    {risk.file_path?.split('/').pop()}
                    {risk.line_number ? `:${risk.line_number}` : ''}
                  </span>
                  <ExternalLink size={9} className="text-gray-600 group-hover:text-brand-400 flex-shrink-0" />
                </button>

                {/* Description + recommendation */}
                <div className="px-2 pb-2 space-y-1">
                  <p className="text-gray-500">{risk.risk_type?.replace(/_/g, ' ')}</p>
                  {risk.description && (
                    <p className="text-gray-400">{risk.description}</p>
                  )}
                  {risk.recommendation && (
                    <div className="flex items-start gap-1 mt-1.5 bg-dark-900 rounded px-1.5 py-1">
                      <Wrench size={9} className="text-green-400 mt-0.5 flex-shrink-0" />
                      <div className="flex-1 min-w-0">
                        <p className="text-green-300/80">{risk.recommendation}</p>
                      </div>
                      <CopyBtn text={risk.recommendation} />
                    </div>
                  )}
                </div>
              </div>
            ))}
            {fileRisks.length > 20 && (
              <p className="text-[10px] text-gray-600 text-center py-1">+{fileRisks.length - 20} more in Report page</p>
            )}
          </div>
        </section>
      )}
      </div>
    </motion.div>
  )
}

// ─── Main Component ───────────────────────────────────────────────────────────

export default function CodeEditor() {
  const { projectId } = useParams()
  const [searchParams] = useSearchParams()
  const id = parseInt(projectId)

  const targetFile = searchParams.get('file')
  const targetLine = parseInt(searchParams.get('line') || '0')

  const [selectedFile, setSelectedFile] = useState(null)
  const [content, setContent] = useState('')
  const [originalContent, setOriginalContent] = useState('')
  const [saveStatus, setSaveStatus] = useState('idle')
  const [errorLine, setErrorLine] = useState(null)
  const [showPanel, setShowPanel] = useState(false)  // AI Error Panel
  const textareaRef = useRef(null)
  const autoOpenDone = useRef(false)

  const { data: treeData, isLoading: treeLoading } = useQuery({
    queryKey: ['files', id],
    queryFn: () => projectsApi.getFiles(id),
    enabled: !!id,
  })

  const { data: project } = useQuery({
    queryKey: ['project', id],
    queryFn: () => projectsApi.get(id),
    enabled: !!id,
  })

  const readFileMutation = useMutation({
    mutationFn: (filePath) => projectsApi.readFile(id, filePath),
    onSuccess: (data) => { setContent(data.content); setOriginalContent(data.content) },
    onError: () => setContent('// Error loading file'),
  })

  const writeFileMutation = useMutation({
    mutationFn: ({ filePath, content }) => projectsApi.writeFile(id, filePath, content),
    onMutate: () => setSaveStatus('saving'),
    onSuccess: () => { setSaveStatus('saved'); setOriginalContent(content); setTimeout(() => setSaveStatus('idle'), 2000) },
    onError: () => { setSaveStatus('error'); setTimeout(() => setSaveStatus('idle'), 3000) },
  })

  const handleSelectFile = (node) => {
    setSelectedFile(node)
    setErrorLine(null)
    readFileMutation.mutate(node.path)
  }

  const handleSave = () => {
    if (!selectedFile) return
    writeFileMutation.mutate({ filePath: selectedFile.path, content })
  }

  // Jump to file + line (used by error panel & URL params)
  const jumpTo = useCallback((filePath, line) => {
    if (!treeData) return
    const flatMap = flattenTree(treeData.tree || [])
    const node = findNodeBySuffix(flatMap, decodeURIComponent(filePath))
    if (node && node.type !== 'directory') {
      setSelectedFile(node)
      setErrorLine(line || null)
      readFileMutation.mutate(node.path)
    }
  }, [treeData])

  // Auto-open from URL params
  useEffect(() => {
    if (!targetFile || !treeData || autoOpenDone.current) return
    autoOpenDone.current = true
    jumpTo(targetFile, targetLine)
    if (targetFile) setShowPanel(true)  // auto-open panel when navigating from error
  }, [treeData, targetFile])

  // Scroll to error line after content loads
  useEffect(() => {
    if (!errorLine || !content || readFileMutation.isPending) return
    const el = textareaRef.current
    if (!el) return
    const lines = content.split('\n')
    let charOffset = 0
    for (let i = 0; i < Math.min(errorLine - 1, lines.length); i++) charOffset += lines[i].length + 1
    setTimeout(() => {
      el.focus()
      el.setSelectionRange(charOffset, charOffset + (lines[errorLine - 1]?.length || 0))
      el.scrollTop = Math.max(0, (errorLine - 5)) * 19.2
    }, 100)
  }, [errorLine, content, readFileMutation.isPending])

  const isDirty = content !== originalContent
  const tree = treeData?.tree || []
  const lines = content.split('\n')

  return (
    <div className="h-screen flex flex-col">
      {/* ── Top bar ── */}
      <div className="flex items-center gap-3 px-4 py-2.5 border-b border-white/5 bg-dark-900/80 flex-shrink-0">
        <div className="flex items-center gap-2 text-xs text-gray-500">
          <Link to="/projects" className="hover:text-gray-300">Projects</Link>
          <ChevronRight size={11} />
          <Link to={`/projects/${id}`} className="hover:text-gray-300">{project?.name || `#${id}`}</Link>
          <ChevronRight size={11} />
          <span className="text-gray-300">Code Editor</span>
        </div>
        {selectedFile && (
          <>
            <ChevronRight size={11} className="text-gray-600" />
            <span className="text-xs text-gray-300 font-mono truncate max-w-xs">{selectedFile.path}</span>
            {isDirty && <span className="w-2 h-2 rounded-full bg-yellow-400 flex-shrink-0" />}
          </>
        )}
        {errorLine && (
          <div className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-red-500/10 border border-red-500/20 text-[10px] text-red-400">
            <AlertCircle size={9} />
            Error at line {errorLine}
          </div>
        )}
        <div className="ml-auto flex items-center gap-2">
          {/* AI Error Panel toggle */}
          <button
            onClick={() => setShowPanel(!showPanel)}
            className={`flex items-center gap-1.5 text-xs py-1.5 px-3 rounded-md transition-all border ${
              showPanel
                ? 'bg-brand-500/10 border-brand-500/30 text-brand-300'
                : 'bg-white/5 border-white/5 text-gray-400 hover:text-white'
            }`}
            title="Toggle AI Error Analysis panel"
          >
            <Bug size={13} />
            {showPanel ? 'Hide Analysis' : 'AI Analysis'}
          </button>

          {selectedFile && (
            <button
              onClick={handleSave}
              disabled={!isDirty || saveStatus === 'saving'}
              className={`flex items-center gap-1.5 text-xs py-1.5 px-3 rounded-md transition-all ${
                isDirty ? 'btn-gradient' : 'bg-white/5 text-gray-500 cursor-not-allowed'
              }`}
            >
              {saveStatus === 'saving' ? <Loader2 size={12} className="animate-spin" />
               : saveStatus === 'saved' ? <CheckCircle size={12} className="text-green-400" />
               : <Save size={12} />}
              {saveStatus === 'saved' ? 'Saved' : saveStatus === 'error' ? 'Error' : 'Save'}
            </button>
          )}
        </div>
      </div>

      {/* ── Body ── */}
      <div className="flex flex-1 overflow-hidden">
        {/* File tree sidebar */}
        <div className="w-52 flex-shrink-0 border-r border-white/5 overflow-y-auto bg-dark-900/60">
          <div className="px-3 py-2.5 border-b border-white/5">
            <div className="flex items-center gap-2">
              <Code2 size={13} className="text-brand-400" />
              <span className="text-xs font-medium text-gray-300">Files</span>
            </div>
          </div>
          {treeLoading ? (
            <div className="p-3 space-y-1.5">
              {Array.from({ length: 8 }).map((_, i) => (
                <div key={i} className="h-4 rounded shimmer" style={{ width: `${60 + Math.random() * 30}%` }} />
              ))}
            </div>
          ) : tree.length === 0 ? (
            <div className="p-4 text-center"><p className="text-xs text-gray-600">No repository</p></div>
          ) : (
            <div className="py-1">
              {tree.map((node) => (
                <TreeNode key={node.path} node={node} onSelect={handleSelectFile} selectedPath={selectedFile?.path} />
              ))}
            </div>
          )}
        </div>

        {/* Editor area */}
        <div className="flex-1 flex flex-col overflow-hidden min-w-0">
          {selectedFile ? (
            <>
              {/* Tab bar */}
              <div className="flex items-center border-b border-white/5 bg-dark-900/40 flex-shrink-0">
                <div className="flex items-center gap-2 px-4 py-2 bg-dark-800 border-r border-white/5">
                  <File size={12} className={getExtColor(selectedFile.name)} />
                  <span className="text-xs text-gray-300">{selectedFile.name}</span>
                  {isDirty && <span className="w-1.5 h-1.5 rounded-full bg-yellow-400" />}
                </div>
              </div>

              {readFileMutation.isPending ? (
                <div className="flex-1 flex items-center justify-center">
                  <Loader2 size={24} className="animate-spin text-brand-400" />
                </div>
              ) : (
                <div className="flex flex-1 overflow-hidden">
                  {/* Line number gutter */}
                  <div
                    className="select-none text-right pr-3 pt-4 pb-4 font-mono bg-dark-900/40 border-r border-white/5 overflow-hidden flex-shrink-0"
                    style={{ width: '3.5rem', lineHeight: '1.6', fontSize: '11px', color: '#4b5563' }}
                    aria-hidden
                  >
                    {lines.map((_, i) => {
                      const ln = i + 1
                      const isErr = ln === errorLine
                      return (
                        <div key={i} className={`px-1 ${isErr ? 'text-red-400 font-bold' : ''}`} style={{ lineHeight: '1.6' }}>
                          {isErr ? '▶' : ln}
                        </div>
                      )
                    })}
                  </div>

                  {/* Textarea */}
                  <div className="flex-1 relative overflow-hidden">
                    {errorLine && errorLine <= lines.length && (
                      <div
                        className="absolute left-0 right-0 bg-red-500/10 border-l-2 border-red-500 pointer-events-none"
                        style={{ top: `calc(${errorLine - 1} * 1.6em + 1rem)`, height: '1.6em', zIndex: 1 }}
                      />
                    )}
                    <textarea
                      ref={textareaRef}
                      className="absolute inset-0 w-full h-full p-4 bg-transparent text-gray-200 font-mono text-xs resize-none focus:outline-none"
                      style={{ lineHeight: '1.6', tabSize: 4, zIndex: 2 }}
                      value={content}
                      onChange={(e) => setContent(e.target.value)}
                      onKeyDown={(e) => {
                        if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); handleSave() }
                        if (e.key === 'Tab') {
                          e.preventDefault()
                          const s = e.target.selectionStart, end = e.target.selectionEnd
                          const nc = content.substring(0, s) + '    ' + content.substring(end)
                          setContent(nc)
                          setTimeout(() => { e.target.selectionStart = e.target.selectionEnd = s + 4 }, 0)
                        }
                      }}
                      spellCheck={false}
                    />
                  </div>
                </div>
              )}

              {/* Status bar */}
              <div className="flex items-center gap-4 px-4 py-1 border-t border-white/5 text-[10px] text-gray-600 flex-shrink-0">
                <span className="font-mono truncate">{selectedFile.path}</span>
                <span>{lines.length} lines</span>
                <span>{content.length} chars</span>
                {errorLine && <span className="flex items-center gap-1 text-red-400"><AlertCircle size={9} />Error at line {errorLine}</span>}
                <span className="ml-auto">
                  {saveStatus === 'saved' && <span className="text-green-400">Saved</span>}
                  {saveStatus === 'error' && <span className="text-red-400">Save failed</span>}
                  {isDirty && saveStatus === 'idle' && <span className="text-yellow-400">Modified (Ctrl+S)</span>}
                </span>
              </div>
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <Code2 size={48} className="mx-auto mb-3 text-gray-700" />
                <p className="text-sm text-gray-500">Select a file to edit</p>
                <p className="text-xs text-gray-700 mt-1">Click any file in the tree on the left</p>
              </div>
            </div>
          )}
        </div>

        {/* ── AI Error Analysis Panel ── */}
        <AnimatePresence>
          {showPanel && (
            <motion.div
              initial={{ width: 0, opacity: 0 }}
              animate={{ width: 320, opacity: 1 }}
              exit={{ width: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="flex-shrink-0 border-l border-white/5 bg-dark-900/80 overflow-hidden flex flex-col"
            >
              {/* Panel header */}
              <div className="flex items-center justify-between px-3 py-2.5 border-b border-white/5 flex-shrink-0">
                <div className="flex items-center gap-2">
                  <Bug size={13} className="text-brand-400" />
                  <span className="text-xs font-semibold text-white">AI Error Analysis</span>
                </div>
                <button
                  onClick={() => setShowPanel(false)}
                  className="p-1 rounded hover:bg-white/5 text-gray-500 hover:text-gray-300 transition-colors"
                >
                  <X size={13} />
                </button>
              </div>

              {/* Panel body — scrollable */}
              <div className="flex-1 overflow-hidden">
                <ErrorPanel
                  projectId={id}
                  onJump={(file, line) => jumpTo(file, line)}
                  currentFile={selectedFile?.path}
                />
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

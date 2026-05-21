import { useState, useRef, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { MessageCircle, X, Send, Bot, User, Loader2, Minimize2 } from 'lucide-react'
import { helpApi } from '../api/api.js'

const WelcomeMessage = {
  id: 'welcome',
  role: 'bot',
  content: "Hi! I'm your AI Debugging Copilot assistant. Ask me anything about using this system — uploading code, running analysis, understanding results, or configuring Ollama.",
  timestamp: new Date().toISOString(),
}

function Message({ msg }) {
  const isBot = msg.role === 'bot'
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      className={`flex gap-2 ${isBot ? '' : 'flex-row-reverse'}`}
    >
      <div className={`w-7 h-7 rounded-full flex-shrink-0 flex items-center justify-center ${
        isBot ? 'bg-brand-500/20 border border-brand-500/30' : 'bg-accent-purple/20 border border-accent-purple/30'
      }`}>
        {isBot ? <Bot size={13} className="text-brand-400" /> : <User size={13} className="text-accent-purple" />}
      </div>
      <div className={`max-w-[80%] ${isBot ? '' : 'items-end flex flex-col'}`}>
        <div className={`rounded-xl px-3 py-2 text-sm ${
          isBot
            ? 'bg-dark-800 text-gray-200 rounded-tl-sm'
            : 'bg-brand-600/20 border border-brand-500/20 text-gray-200 rounded-tr-sm'
        }`}>
          <p className="leading-relaxed whitespace-pre-wrap">{msg.content}</p>
        </div>
        {msg.code_example && (
          <pre className="mt-1.5 text-xs code-block overflow-x-auto max-w-full">
            {msg.code_example}
          </pre>
        )}
        {msg.related_topics?.length > 0 && (
          <div className="flex flex-wrap gap-1 mt-2">
            {msg.related_topics.map((t) => (
              <span key={t} className="badge badge-info text-[10px]">{t}</span>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  )
}

export default function SmartHelpChatbot({ projectId }) {
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState([WelcomeMessage])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const messagesEndRef = useRef(null)

  useEffect(() => {
    if (open) messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, open])

  const sendMessage = async () => {
    if (!input.trim() || loading) return
    const question = input.trim()
    setInput('')

    const userMsg = { id: Date.now(), role: 'user', content: question }
    setMessages((prev) => [...prev, userMsg])
    setLoading(true)

    try {
      const resp = await helpApi.ask(question, projectId)
      const botMsg = {
        id: Date.now() + 1,
        role: 'bot',
        content: resp.answer,
        code_example: resp.code_example,
        related_topics: resp.related_topics,
      }
      setMessages((prev) => [...prev, botMsg])
    } catch {
      setMessages((prev) => [...prev, {
        id: Date.now() + 1,
        role: 'bot',
        content: 'Sorry, I had trouble fetching that answer. Please make sure the backend is running.',
      }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <>
      {/* Floating button */}
      <motion.button
        whileHover={{ scale: 1.05 }}
        whileTap={{ scale: 0.95 }}
        onClick={() => setOpen(true)}
        className="fixed bottom-6 right-6 z-40 w-12 h-12 rounded-full btn-gradient flex items-center justify-center shadow-glow-md"
      >
        <MessageCircle size={20} />
      </motion.button>

      {/* Chat panel */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 20, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 20, scale: 0.95 }}
            className="fixed bottom-20 right-6 z-50 w-80 h-96 glass-card flex flex-col overflow-hidden shadow-glass"
          >
            {/* Header */}
            <div className="flex items-center justify-between p-3 border-b border-white/5">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-full bg-brand-500/20 border border-brand-500/30 flex items-center justify-center">
                  <Bot size={13} className="text-brand-400" />
                </div>
                <div>
                  <p className="text-xs font-semibold text-white">AI Assistant</p>
                  <p className="text-[10px] text-green-400">Online</p>
                </div>
              </div>
              <button
                onClick={() => setOpen(false)}
                className="p-1.5 rounded-lg hover:bg-white/5 text-gray-500 hover:text-gray-300 transition-colors"
              >
                <X size={13} />
              </button>
            </div>

            {/* Messages */}
            <div className="flex-1 overflow-y-auto p-3 space-y-3">
              {messages.map((msg) => (
                <Message key={msg.id} msg={msg} />
              ))}
              {loading && (
                <div className="flex gap-2">
                  <div className="w-7 h-7 rounded-full bg-brand-500/20 border border-brand-500/30 flex items-center justify-center">
                    <Bot size={13} className="text-brand-400" />
                  </div>
                  <div className="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-dark-800">
                    {[0, 1, 2].map((i) => (
                      <motion.div
                        key={i}
                        className="w-1.5 h-1.5 rounded-full bg-gray-500"
                        animate={{ opacity: [0.3, 1, 0.3] }}
                        transition={{ duration: 0.8, delay: i * 0.2, repeat: Infinity }}
                      />
                    ))}
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Input */}
            <div className="p-3 border-t border-white/5">
              <div className="flex gap-2">
                <input
                  className="input-dark text-xs py-2 flex-1"
                  placeholder="Ask anything..."
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && sendMessage()}
                />
                <button
                  onClick={sendMessage}
                  disabled={loading || !input.trim()}
                  className="btn-gradient p-2 flex-shrink-0"
                >
                  {loading ? <Loader2 size={14} className="animate-spin" /> : <Send size={14} />}
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </>
  )
}

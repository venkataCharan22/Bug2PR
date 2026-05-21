import { Download, Loader2 } from 'lucide-react'
import { useState } from 'react'
import { ENDPOINTS } from '../config/api.js'

export default function DownloadButton({ projectId, className = '' }) {
  const [downloading, setDownloading] = useState(false)

  const handleDownload = async () => {
    setDownloading(true)
    try {
      const url = `${ENDPOINTS.downloadProject(projectId)}`
      const a = document.createElement('a')
      a.href = `http://localhost:8001${url}`
      a.download = `project_${projectId}.zip`
      document.body.appendChild(a)
      a.click()
      document.body.removeChild(a)
    } finally {
      setTimeout(() => setDownloading(false), 1500)
    }
  }

  return (
    <button
      onClick={handleDownload}
      disabled={downloading}
      className={`btn-ghost flex items-center gap-2 ${className}`}
    >
      {downloading ? (
        <Loader2 size={14} className="animate-spin" />
      ) : (
        <Download size={14} />
      )}
      {downloading ? 'Preparing...' : 'Download'}
    </button>
  )
}

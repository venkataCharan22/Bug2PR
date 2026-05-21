import { Routes, Route, Navigate } from 'react-router-dom'
import { AnimatePresence } from 'framer-motion'
import ProjectsPage from './pages/ProjectsPage.jsx'
import Dashboard from './pages/Dashboard.jsx'
import CodeEditor from './pages/CodeEditor.jsx'
import ReportPage from './pages/ReportPage.jsx'
import AgentVisualization from './pages/AgentVisualization.jsx'
import WarRoom from './pages/WarRoom.jsx'
import MTTRDashboard from './pages/MTTRDashboard.jsx'
import Layout from './components/Layout.jsx'

export default function App() {
  return (
    <AnimatePresence mode="wait">
      <Routes>
        <Route path="/" element={<Navigate to="/war-room" replace />} />
        <Route element={<Layout />}>
          <Route path="/war-room" element={<WarRoom />} />
          <Route path="/mttr" element={<MTTRDashboard />} />
          <Route path="/projects" element={<ProjectsPage />} />
          <Route path="/projects/:projectId" element={<Dashboard />} />
          <Route path="/projects/:projectId/editor" element={<CodeEditor />} />
          <Route path="/projects/:projectId/report" element={<ReportPage />} />
          <Route path="/projects/:projectId/agents" element={<AgentVisualization />} />
        </Route>
      </Routes>
    </AnimatePresence>
  )
}

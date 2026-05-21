import { Outlet, NavLink, useParams, useLocation } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Bug, FolderOpen, LayoutDashboard, Code2,
  FileText, Network, Zap, Sparkles, TrendingUp,
} from 'lucide-react'

const NavItem = ({ to, icon: Icon, label, end = false }) => (
  <NavLink
    to={to}
    end={end}
    className={({ isActive }) =>
      isActive ? 'nav-item-active' : 'nav-item'
    }
  >
    <Icon size={16} />
    <span>{label}</span>
  </NavLink>
)

export default function Layout() {
  const { projectId } = useParams()
  const location = useLocation()

  return (
    <div className="flex h-screen overflow-hidden">
      {/* Sidebar */}
      <aside className="w-60 flex-shrink-0 flex flex-col bg-dark-900/80 backdrop-blur-sm border-r border-white/5">
        {/* Logo */}
        <div className="p-5 border-b border-white/5">
          <div className="flex items-center gap-2.5">
            <div className="p-1.5 rounded-lg bg-gradient-to-br from-brand-500 to-accent-purple">
              <Bug size={18} className="text-white" />
            </div>
            <div>
              <p className="text-sm font-semibold text-white leading-tight">Bug2PR</p>
              <p className="text-[10px] text-gray-500">Autonomous bug-to-PR</p>
            </div>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 p-3 overflow-y-auto space-y-1">
          <p className="section-header mt-2">Bug2PR</p>
          <NavItem to="/war-room" icon={Sparkles} label="War Room" />
          <NavItem to="/mttr" icon={TrendingUp} label="MTTR Dashboard" />

          <p className="section-header mt-4">Workspace</p>
          <NavItem to="/projects" icon={FolderOpen} label="Projects" end />

          {projectId && (
            <>
              <p className="section-header mt-4">Project</p>
              <NavItem
                to={`/projects/${projectId}`}
                icon={LayoutDashboard}
                label="Dashboard"
                end
              />
              <NavItem
                to={`/projects/${projectId}/editor`}
                icon={Code2}
                label="Code Editor"
              />
              <NavItem
                to={`/projects/${projectId}/report`}
                icon={FileText}
                label="Report"
              />
              <NavItem
                to={`/projects/${projectId}/agents`}
                icon={Network}
                label="Agent Monitor"
              />
            </>
          )}
        </nav>

        {/* Bottom status */}
        <div className="p-3 border-t border-white/5">
          <div className="flex items-center gap-2 px-3 py-2 rounded-lg bg-green-500/5 border border-green-500/10">
            <span className="status-dot-completed" />
            <span className="text-xs text-green-400">Backend connected</span>
          </div>
        </div>
      </aside>

      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        <motion.div
          key={location.pathname}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.2 }}
          className="min-h-full"
        >
          <Outlet />
        </motion.div>
      </main>
    </div>
  )
}

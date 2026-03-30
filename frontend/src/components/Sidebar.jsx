import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, Database, GitBranch, FlaskConical,
  BookOpen, LogOut, HardDrive, User,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const NAV = [
  { to: '/dashboard',     icon: LayoutDashboard, label: 'Dashboard'    },
  { to: '/datasets',      icon: Database,         label: 'Datasets'     },
  { to: '/preprocessing', icon: GitBranch,        label: 'Preprocessing'},
  { to: '/experiments',   icon: FlaskConical,     label: 'Experiments'  },
  { to: '/learning',      icon: BookOpen,         label: 'Learning'     },
]

export default function Sidebar() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  return (
    <aside className="fixed top-0 left-0 h-full w-60 flex flex-col z-50 sidebar-scroll overflow-y-auto"
           style={{ background: '#0F1629' }}>

      {/* Logo */}
      <div className="flex items-center gap-3 px-5 py-5 border-b border-white/10">
        <div className="w-8 h-8 rounded-lg flex items-center justify-center"
             style={{ background: 'linear-gradient(135deg,#6366F1,#06B6D4)' }}>
          <FlaskConical size={16} className="text-white" />
        </div>
        <div>
          <p className="text-white font-bold text-base leading-tight">ML Studio</p>
          <p className="text-slate-400 text-xs">v1.0</p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 px-3 py-4 space-y-1">
        <p className="text-slate-500 text-xs font-semibold uppercase tracking-wider px-3 pb-2">
          Workspace
        </p>
        {NAV.map(({ to, icon: Icon, label }) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) =>
              `nav-item flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium
               ${isActive
                 ? 'bg-primary-500/20 text-white border-l-2 border-primary-500 pl-[10px]'
                 : 'text-slate-400 hover:bg-white/8 hover:text-white'}`
            }
          >
            <Icon size={17} />
            {label}
          </NavLink>
        ))}
      </nav>

      {/* Bottom section */}
      <div className="px-3 pb-4 border-t border-white/10 pt-4 space-y-1">
        {/* User */}
        <div className="flex items-center gap-3 px-3 py-2.5 rounded-lg">
          <div className="w-7 h-7 rounded-full flex items-center justify-center text-white text-xs font-bold shrink-0"
               style={{ background: 'linear-gradient(135deg,#6366F1,#06B6D4)' }}>
            {user?.name?.[0]?.toUpperCase() || 'U'}
          </div>
          <div className="min-w-0">
            <p className="text-white text-xs font-semibold truncate">{user?.name || 'User'}</p>
            <p className="text-slate-500 text-xs truncate">{user?.email || ''}</p>
          </div>
        </div>

        {/* Logout */}
        <button
          onClick={handleLogout}
          className="nav-item w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-slate-400 hover:bg-red-500/10 hover:text-red-400"
        >
          <LogOut size={16} />
          Sign Out
        </button>
      </div>
    </aside>
  )
}

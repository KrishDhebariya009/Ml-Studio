import { Outlet } from 'react-router-dom'
import Sidebar from './Sidebar'

export default function Layout() {
  return (
    <div className="flex min-h-screen bg-slate-100">
      <Sidebar />
      {/* Main — offset by sidebar width */}
      <div className="flex-1 flex flex-col min-w-0" style={{ marginLeft: '240px' }}>
        <Outlet />
      </div>
    </div>
  )
}

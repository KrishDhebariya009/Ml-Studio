import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import Layout from './components/Layout'
import Login from './pages/Login'
import Register from './pages/Register'
import Dashboard from './pages/Dashboard'
import Datasets from './pages/Datasets'
import Preprocessing from './pages/Preprocessing'
import Experiments from './pages/Experiments'
import ExperimentDetail from './pages/ExperimentDetail'
import Learning from './pages/Learning'

function PrivateRoute({ children }) {
  const { user, loading } = useAuth()
  if (loading) return (
    <div className="min-h-screen flex items-center justify-center bg-slate-100">
      <div className="flex flex-col items-center gap-3">
        <div className="w-10 h-10 border-4 border-primary-500 border-t-transparent rounded-full animate-spin-slow" />
        <p className="text-slate-500 text-sm font-medium">Loading ML Studio…</p>
      </div>
    </div>
  )
  return user ? children : <Navigate to="/login" replace />
}

function PublicRoute({ children }) {
  const { user, loading } = useAuth()
  if (loading) return null
  return user ? <Navigate to="/dashboard" replace /> : children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          {/* Public */}
          <Route path="/login"    element={<PublicRoute><Login /></PublicRoute>} />
          <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />

          {/* Protected — all wrapped in Layout */}
          <Route path="/" element={<PrivateRoute><Layout /></PrivateRoute>}>
            <Route index                        element={<Navigate to="/dashboard" replace />} />
            <Route path="dashboard"             element={<Dashboard />} />
            <Route path="datasets"              element={<Datasets />} />
            <Route path="preprocessing"         element={<Preprocessing />} />
            <Route path="experiments"           element={<Experiments />} />
            <Route path="experiments/:id"       element={<ExperimentDetail />} />
            <Route path="learning"              element={<Learning />} />
          </Route>

          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

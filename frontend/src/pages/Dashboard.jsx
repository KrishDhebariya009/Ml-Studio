import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Database, GitBranch, FlaskConical, Clock,
  Upload, Plus, BookOpen, ArrowRight,
  TrendingUp, CheckCircle2, XCircle, Loader2, Trophy,
} from 'lucide-react'
import { dashboardAPI } from '../api/client'
import { useAuth } from '../context/AuthContext'
import Topbar from '../components/Topbar'

function StatCard({ icon: Icon, label, value, sub, color }) {
  return (
    <div className="bg-white rounded-xl p-5 border border-slate-200 hover:shadow-md transition-shadow">
      <div className="flex items-start justify-between mb-3">
        <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ background: color + '18' }}>
          <Icon size={18} style={{ color }} />
        </div>
        {sub && <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-500">{sub}</span>}
      </div>
      <p className="text-2xl font-bold text-slate-900">{value ?? '—'}</p>
      <p className="text-xs text-slate-500 mt-0.5">{label}</p>
    </div>
  )
}

function StatusDot({ status }) {
  const cfg = {
    completed: { bg: 'bg-emerald-100', text: 'text-emerald-700', dot: 'bg-emerald-500', label: 'Completed' },
    running:   { bg: 'bg-blue-100',    text: 'text-blue-700',    dot: 'bg-blue-500',    label: 'Running' },
    failed:    { bg: 'bg-red-100',     text: 'text-red-700',     dot: 'bg-red-500',     label: 'Failed' },
    created:   { bg: 'bg-slate-100',   text: 'text-slate-600',   dot: 'bg-slate-400',   label: 'Created' },
  }
  const c = cfg[status] || cfg.created
  return (
    <span className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-medium ${c.bg} ${c.text}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${c.dot}`} />
      {c.label}
    </span>
  )
}

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

export default function Dashboard() {
  const { user }    = useAuth()
  const navigate    = useNavigate()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error,   setError]   = useState('')

  useEffect(() => {
    dashboardAPI.get()
      .then(r => setData(r.data))
      .catch(() => setError('Failed to load dashboard.'))
      .finally(() => setLoading(false))
  }, [])

  const summary = data?.summary || {}

  return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Dashboard" subtitle="Your ML workspace overview" />

      <main className="flex-1 p-6 space-y-6 animate-fade-in">

        {/* Welcome banner */}
        <div className="rounded-xl p-6 text-white relative overflow-hidden"
             style={{ background: 'linear-gradient(135deg,#4F46E5 0%,#6366F1 50%,#06B6D4 100%)' }}>
          <div className="absolute top-0 right-0 w-64 h-64 rounded-full opacity-10"
               style={{ background: 'white', transform: 'translate(30%,-30%)' }} />
          <div className="absolute bottom-0 left-1/2 w-32 h-32 rounded-full opacity-10"
               style={{ background: 'white', transform: 'translateY(40%)' }} />
          <div className="relative">
            <h2 className="text-xl font-bold mb-1">
              Welcome back, {user?.name?.split(' ')[0] || 'there'} 👋
            </h2>
            <p className="text-indigo-100 text-sm">
              You have {summary.total_experiments || 0} experiments —{' '}
              {summary.experiments_by_status?.completed || 0} completed successfully.
            </p>
            <div className="flex gap-3 mt-4">
              <button onClick={() => navigate('/datasets')}
                      className="px-4 py-2 bg-white text-indigo-700 rounded-lg text-sm font-semibold hover:bg-indigo-50 transition-colors flex items-center gap-2">
                <Upload size={14} /> Upload Dataset
              </button>
              <button onClick={() => navigate('/experiments')}
                      className="px-4 py-2 bg-white/20 text-white rounded-lg text-sm font-semibold hover:bg-white/30 transition-colors flex items-center gap-2">
                <Plus size={14} /> New Experiment
              </button>
            </div>
          </div>
        </div>

        {/* Stats */}
        {loading ? (
          <div className="flex justify-center py-12">
            <Loader2 size={28} className="text-primary-500 animate-spin-slow" />
          </div>
        ) : error ? (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-red-600 text-sm">{error}</div>
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <StatCard icon={Database}    label="Total Datasets"     value={summary.total_datasets}
                        color="#6366F1" sub={`${data?.recent_datasets?.length || 0} recent`} />
              <StatCard icon={GitBranch}   label="Preprocessed"        value={summary.total_preprocessed}
                        color="#06B6D4" />
              <StatCard icon={FlaskConical} label="Experiments"         value={summary.total_experiments}
                        color="#F59E0B" sub={`${summary.experiments_by_status?.completed || 0} done`} />
              <StatCard icon={Clock}       label="Experiment Statuses" value={`${summary.experiments_by_status?.running || 0} running`}
                        color="#10B981" />
            </div>

            {/* Experiment status breakdown */}
            {summary.experiments_by_status && (
              <div className="bg-white rounded-xl p-5 border border-slate-200">
                <h3 className="text-sm font-semibold text-slate-700 mb-3">Experiment Status</h3>
                <div className="grid grid-cols-4 gap-3">
                  {Object.entries(summary.experiments_by_status).map(([s, n]) => {
                    const colors = {
                      created: 'bg-slate-100 text-slate-600',
                      running: 'bg-blue-50 text-blue-700',
                      completed: 'bg-emerald-50 text-emerald-700',
                      failed: 'bg-red-50 text-red-700',
                    }
                    return (
                      <div key={s} className={`rounded-lg px-3 py-2 text-center ${colors[s] || colors.created}`}>
                        <p className="text-lg font-bold">{n}</p>
                        <p className="text-xs capitalize">{s}</p>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

            <div className="grid lg:grid-cols-2 gap-6">

              {/* Recent Datasets */}
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
                  <h3 className="text-sm font-semibold text-slate-800">Recent Datasets</h3>
                  <button onClick={() => navigate('/datasets')}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium flex items-center gap-1">
                    View All <ArrowRight size={12} />
                  </button>
                </div>
                {data?.recent_datasets?.length === 0 ? (
                  <div className="px-5 py-8 text-center text-slate-400 text-sm">No datasets yet</div>
                ) : (
                  <div className="divide-y divide-slate-50">
                    {data?.recent_datasets?.map(d => (
                      <div key={d.id} className="flex items-center gap-3 px-5 py-3 table-row-hover">
                        <div className="w-8 h-8 rounded-lg bg-indigo-50 flex items-center justify-center shrink-0">
                          <Database size={14} className="text-primary-500" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-slate-800 truncate">{d.name}</p>
                          <p className="text-xs text-slate-400">{fmt(d.uploaded_at)}</p>
                        </div>
                        <span className="text-xs font-mono text-slate-400 hidden sm:block">
                          {d.file_hash?.slice(0,8)}…
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Recent Experiments */}
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
                  <h3 className="text-sm font-semibold text-slate-800">Recent Experiments</h3>
                  <button onClick={() => navigate('/experiments')}
                          className="text-xs text-primary-600 hover:text-primary-700 font-medium flex items-center gap-1">
                    View All <ArrowRight size={12} />
                  </button>
                </div>
                {data?.recent_experiments?.length === 0 ? (
                  <div className="px-5 py-8 text-center text-slate-400 text-sm">No experiments yet</div>
                ) : (
                  <div className="divide-y divide-slate-50">
                    {data?.recent_experiments?.map(e => (
                      <div key={e.id}
                           className="flex items-center gap-3 px-5 py-3 table-row-hover cursor-pointer"
                           onClick={() => navigate(`/experiments/${e.id}`)}>
                        <div className="w-8 h-8 rounded-lg bg-amber-50 flex items-center justify-center shrink-0">
                          <FlaskConical size={14} className="text-amber-500" />
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium text-slate-800 truncate">{e.name}</p>
                          <p className="text-xs text-slate-400 capitalize">{e.problem_type}</p>
                        </div>
                        <StatusDot status={e.status} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>

            {/* Top Models */}
            {data?.top_models?.length > 0 && (
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <div className="flex items-center gap-2 px-5 py-4 border-b border-slate-100">
                  <Trophy size={15} className="text-amber-500" />
                  <h3 className="text-sm font-semibold text-slate-800">Best Models Across Experiments</h3>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-slate-100">
                        {['Experiment', 'Type', 'Best Model', 'Metric', 'Score'].map(h => (
                          <th key={h} className="px-5 py-2.5 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">{h}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-50">
                      {data.top_models.map((m, i) => (
                        <tr key={i} className="table-row-hover cursor-pointer"
                            onClick={() => navigate(`/experiments/${m.experiment_id}`)}>
                          <td className="px-5 py-3 font-medium text-slate-800">{m.experiment_name}</td>
                          <td className="px-5 py-3 capitalize text-slate-600">{m.problem_type}</td>
                          <td className="px-5 py-3 text-primary-600 font-medium">{m.best_model}</td>
                          <td className="px-5 py-3 text-slate-500">{m.primary_metric}</td>
                          <td className="px-5 py-3 font-bold text-emerald-600">
                            {typeof m.best_value === 'number' ? m.best_value.toFixed(4) : m.best_value}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  )
}

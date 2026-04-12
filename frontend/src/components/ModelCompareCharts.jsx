import { useEffect, useState } from 'react'
import { Loader2, AlertCircle } from 'lucide-react'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, Cell, Legend,
} from 'recharts'
import { experimentsAPI } from '../api/client'

const COLORS = [
  '#6366F1', '#10B981', '#F59E0B', '#EF4444', '#3B82F6',
  '#8B5CF6', '#EC4899', '#14B8A6', '#F97316', '#84CC16',
]

function ChartCard({ title, children }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5">
      <p className="text-sm font-semibold text-slate-700 mb-4">{title}</p>
      {children}
    </div>
  )
}

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow-lg px-3 py-2 text-xs">
      <p className="font-semibold text-slate-700 mb-1">{label}</p>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.fill || p.color }}>
          {p.name}: {typeof p.value === 'number' ? p.value.toFixed(4) : p.value}
        </p>
      ))}
    </div>
  )
}

export default function ModelCompareCharts({ expId, problemType }) {
  const [data,    setData]    = useState(null)
  const [loading, setLoading] = useState(true)
  const [error,   setError]   = useState('')

  useEffect(() => {
    if (!expId) return
    setLoading(true)
    experimentsAPI.compareResults(expId)
      .then(r => setData(r.data))
      .catch(() => setError('Failed to load comparison data.'))
      .finally(() => setLoading(false))
  }, [expId])

  if (loading) return (
    <div className="flex justify-center py-16">
      <Loader2 size={24} className="text-primary-500 animate-spin-slow" />
    </div>
  )
  if (error) return (
    <div className="flex items-center gap-2 text-red-500 text-sm py-8">
      <AlertCircle size={16} />{error}
    </div>
  )
  if (!data?.comparison?.length) return (
    <p className="text-slate-400 text-sm py-8 text-center">No completed results to chart.</p>
  )

  const completed = data.comparison.filter(r => r.status === 'completed')
  if (!completed.length) return (
    <p className="text-slate-400 text-sm py-8 text-center">No completed results to chart.</p>
  )

  const pt = problemType || data.problem_type || 'classification'

  // Determine metrics to chart based on problem type
  const isClassification = pt === 'classification'
  const isRegression     = pt === 'regression'
  const isClustering     = pt === 'clustering'

  const primaryMetric = isClassification ? 'f1_score'
    : isRegression ? 'r2_score'
    : 'silhouette_score'

  const errorMetric = isClassification ? null
    : isRegression ? { key: 'mae', label: 'MAE' }
    : null

  const secondaryMetric = isClassification
    ? { key: 'accuracy', label: 'Accuracy' }
    : isRegression
    ? { key: 'rmse', label: 'RMSE' }
    : null

  // Build chart data rows
  const chartData = completed.map((r, i) => ({
    name:            r.model_name,
    [primaryMetric]: typeof r[primaryMetric] === 'number' ? +r[primaryMetric].toFixed(4) : null,
    ...(secondaryMetric && typeof r[secondaryMetric.key] === 'number'
      ? { [secondaryMetric.key]: +r[secondaryMetric.key].toFixed(4) } : {}),
    ...(errorMetric && typeof r[errorMetric.key] === 'number'
      ? { [errorMetric.key]: +r[errorMetric.key].toFixed(4) } : {}),
    training_time:   typeof r.training_time === 'number' ? +r.training_time.toFixed(2) : null,
    _color:          COLORS[i % COLORS.length],
  }))

  const primaryLabel = isClassification ? 'F1 Score'
    : isRegression ? 'R² Score'
    : 'Silhouette Score'

  const primaryDomain = isRegression ? [undefined, undefined] : [0, 1]

  return (
    <div className="space-y-5">
      {/* Primary metric chart */}
      <ChartCard title={`${primaryLabel} by Model`}>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 40 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
            <XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-25} textAnchor="end" interval={0} />
            <YAxis tick={{ fontSize: 11 }} domain={primaryDomain} />
            <Tooltip content={<CustomTooltip />} />
            <Bar dataKey={primaryMetric} name={primaryLabel} radius={[4,4,0,0]}>
              {chartData.map((entry, i) => (
                <Cell key={i} fill={entry._color} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* Secondary metric (accuracy / RMSE) */}
      {secondaryMetric && chartData.some(d => d[secondaryMetric.key] != null) && (
        <ChartCard title={`${secondaryMetric.label} by Model`}>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-25} textAnchor="end" interval={0} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey={secondaryMetric.key} name={secondaryMetric.label} radius={[4,4,0,0]}>
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={entry._color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      )}

      {/* Error metric for regression (MAE) */}
      {errorMetric && chartData.some(d => d[errorMetric.key] != null) && (
        <ChartCard title={`${errorMetric.label} by Model (lower is better)`}>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-25} textAnchor="end" interval={0} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey={errorMetric.key} name={errorMetric.label} radius={[4,4,0,0]}>
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={entry._color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      )}

      {/* Training time */}
      {chartData.some(d => d.training_time != null) && (
        <ChartCard title="Training Time (seconds)">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={chartData} margin={{ top: 4, right: 16, left: 0, bottom: 40 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
              <XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-25} textAnchor="end" interval={0} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip content={<CustomTooltip />} />
              <Bar dataKey="training_time" name="Training Time (s)" radius={[4,4,0,0]}>
                {chartData.map((entry, i) => (
                  <Cell key={i} fill={entry._color} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
      )}
    </div>
  )
}

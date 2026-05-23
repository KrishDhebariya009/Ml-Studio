/**
 * FeatureImportanceChart
 * ----------------------
 * Horizontal bar chart of global feature importance.
 * Supports tree_importance, coefficient, permutation types.
 *
 * Props:
 *   data : { type, features: [{name, importance}] }
 */
import { useState } from 'react'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'

const TYPE_LABEL = {
  tree_importance: 'Native Tree Importance',
  coefficient:     'Linear Coefficient (|value|)',
  permutation:     'Permutation Importance',
  unavailable:     'Unavailable',
}

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow px-3 py-2 text-xs">
      <p className="font-semibold text-slate-800 mb-0.5 max-w-[200px] break-words">{d.name}</p>
      <p className="text-indigo-600">Importance: <strong>{d.importance.toFixed(6)}</strong></p>
    </div>
  )
}

export default function FeatureImportanceChart({ data }) {
  const [showAll, setShowAll] = useState(false)

  if (!data) return (
    <div className="flex items-center justify-center py-12 text-slate-400 text-sm">
      No feature importance data available.
    </div>
  )

  if (data.type === 'unavailable') return (
    <div className="flex items-center justify-center py-12 text-red-400 text-sm">
      {data.error || 'Feature importance could not be computed for this model.'}
    </div>
  )

  const all     = data.features || []
  const display = showAll ? all : all.slice(0, 15)
  const maxImp  = Math.max(...display.map(f => Math.abs(f.importance)), 1e-9)

  return (
    <div>
      {/* Method badge */}
      <div className="flex items-center justify-between mb-4">
        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium
                         bg-indigo-50 text-indigo-700">
          {TYPE_LABEL[data.type] || data.type}
        </span>
        <span className="text-xs text-slate-400">{all.length} features total</span>
      </div>

      <ResponsiveContainer width="100%" height={Math.max(220, display.length * 32)}>
        <BarChart data={display} layout="vertical" margin={{ left: 0, right: 24, top: 4, bottom: 4 }}>
          <XAxis
            type="number"
            domain={[0, maxImp]}
            tickFormatter={v => v.toFixed(3)}
            tick={{ fontSize: 10, fill: '#94a3b8' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={160}
            tick={{ fontSize: 11, fill: '#475569' }}
            axisLine={false}
            tickLine={false}
            tickFormatter={v => v.length > 22 ? v.slice(0, 20) + '…' : v}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: '#f1f5f9' }} />
          <Bar dataKey="importance" radius={[0, 4, 4, 0]}>
            {display.map((entry, i) => (
              <Cell
                key={i}
                fill={`hsl(${245 - Math.round((i / display.length) * 60)}, 70%, ${55 + Math.round((i / display.length) * 15)}%)`}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      {all.length > 15 && (
        <button
          onClick={() => setShowAll(v => !v)}
          className="mt-3 text-xs text-indigo-600 hover:text-indigo-800 font-medium"
        >
          {showAll ? `Show top 15 only` : `Show all ${all.length} features`}
        </button>
      )}
    </div>
  )
}

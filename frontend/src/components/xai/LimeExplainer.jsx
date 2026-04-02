/**
 * LimeExplainer
 * -------------
 * LIME explanation for a user-supplied row.
 * Shows feature contributions as a horizontal bar chart.
 *
 * Props:
 *   resultId     : number
 *   featureNames : string[]
 *   featureStats : { [name]: { min, max, mean, median } }
 *   sampleRow    : { [name]: number }
 */
import { useState, useEffect } from 'react'
import { Loader2, FlaskConical } from 'lucide-react'
import {
  BarChart, Bar, XAxis, YAxis, ReferenceLine,
  Tooltip, ResponsiveContainer, Cell,
} from 'recharts'
import { explainAPI } from '../../api/client'
import RowInputForm from './RowInputForm'

const POSITIVE = '#10B981'
const NEGATIVE = '#EF4444'

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null
  const d = payload[0].payload
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow px-3 py-2 text-xs">
      <p className="font-semibold text-slate-700 mb-1 max-w-[220px] break-words">{d.name}</p>
      <p style={{ color: d.contribution >= 0 ? POSITIVE : NEGATIVE }}>
        Contribution: <strong>{d.contribution >= 0 ? '+' : ''}{d.contribution?.toFixed(6)}</strong>
      </p>
    </div>
  )
}

export default function LimeExplainer({ resultId, featureNames, featureStats, sampleRow }) {
  const [row,     setRow]     = useState(sampleRow || {})
  const [result,  setResult]  = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')

  useEffect(() => {
    if (sampleRow && Object.keys(row).length === 0) setRow(sampleRow)
  }, [sampleRow])

  const run = async () => {
    setLoading(true); setError(''); setResult(null)
    try {
      const r = await explainAPI.lime(resultId, row)
      setResult(r.data.lime)
    } catch (err) {
      setError(err.response?.data?.error || 'LIME computation failed.')
    } finally {
      setLoading(false)
    }
  }

  const handleChange = (name, val) => setRow(v => ({ ...v, [name]: val }))
  const handleReset  = () => setRow(sampleRow || {})

  // Parse LIME features (name format: "feature <= value" or "feature > value")
  const chartData = (result?.features || [])
    .sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution))

  const pushUp   = chartData.filter(f => f.contribution > 0)
  const pushDown = chartData.filter(f => f.contribution < 0)

  return (
    <div className="space-y-5">
      {/* Input form */}
      <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
        <RowInputForm
          featureNames={featureNames}
          featureStats={featureStats}
          values={row}
          onChange={handleChange}
          onReset={handleReset}
          disabled={loading}
        />
        <button
          onClick={run}
          disabled={loading}
          className="mt-4 flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold
                     text-white disabled:opacity-60 transition-all hover:opacity-90"
          style={{ background: 'linear-gradient(135deg,#F59E0B,#D97706)' }}
        >
          {loading ? <><Loader2 size={14} className="animate-spin" /> Computing LIME…</>
                   : <><FlaskConical size={14} /> Explain this row</>}
        </button>
      </div>

      {error && (
        <p className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-3">{error}</p>
      )}

      {result && !result.error && (
        <div className="space-y-4">
          {/* Prediction pill */}
          <div className="flex items-center gap-3">
            <div className="bg-white rounded-xl border border-slate-100 px-4 py-2.5 text-center">
              <p className="text-xs text-slate-400 mb-0.5">LIME Prediction</p>
              <p className="text-base font-bold text-amber-600">{result.prediction?.toFixed(4)}</p>
            </div>
            {result.predicted_class !== null && result.predicted_class !== undefined && (
              <div className="bg-white rounded-xl border border-slate-100 px-4 py-2.5 text-center">
                <p className="text-xs text-slate-400 mb-0.5">Predicted Class</p>
                <p className="text-base font-bold text-slate-800">{result.predicted_class}</p>
              </div>
            )}
          </div>

          {/* Bar chart */}
          <div className="bg-white rounded-xl border border-slate-100 p-4">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
              Feature Contributions (LIME rules)
            </p>
            <ResponsiveContainer width="100%" height={Math.max(180, chartData.length * 32)}>
              <BarChart data={chartData} layout="vertical" margin={{ left: 0, right: 40, top: 4, bottom: 4 }}>
                <XAxis type="number" tickFormatter={v => v.toFixed(3)}
                       tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" width={180}
                       tick={{ fontSize: 10, fill: '#475569' }} axisLine={false} tickLine={false}
                       tickFormatter={v => v.length > 24 ? v.slice(0, 22) + '…' : v} />
                <ReferenceLine x={0} stroke="#e2e8f0" />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: '#f8fafc' }} />
                <Bar dataKey="contribution" radius={[0, 4, 4, 0]}>
                  {chartData.map((entry, i) => (
                    <Cell key={i} fill={entry.contribution >= 0 ? POSITIVE : NEGATIVE} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Plain-English narrative */}
          <div className="rounded-xl p-4 border border-amber-100 bg-amber-50">
            <p className="text-xs font-semibold text-amber-700 mb-2">Plain-English Summary</p>
            <p className="text-xs text-amber-800 leading-relaxed">
              LIME built a local surrogate model around this prediction.
              {pushUp.length > 0 && (
                <> Conditions <strong>supporting</strong> the prediction: {pushUp.slice(0,3).map(f => f.name).join('; ')}.</>
              )}
              {pushDown.length > 0 && (
                <> Conditions <strong>opposing</strong> it: {pushDown.slice(0,3).map(f => f.name).join('; ')}.</>
              )}
            </p>
          </div>
        </div>
      )}

      {result?.error && (
        <p className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-3">{result.error}</p>
      )}
    </div>
  )
}

/**
 * ShapExplainer
 * -------------
 * SHAP values for a user-supplied row.
 * Shows base value → contribution bars → final prediction.
 *
 * Props:
 *   resultId     : number
 *   featureNames : string[]
 *   featureStats : { [name]: { min, max, mean, median } }
 *   sampleRow    : { [name]: number }
 */
import { useState, useEffect } from 'react'
import { Loader2, Zap } from 'lucide-react'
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
      <p className="font-semibold text-slate-800 mb-1 max-w-[200px] break-words">{d.name}</p>
      <p className="text-slate-500">Feature value: <strong>{d.value?.toFixed(4)}</strong></p>
      <p style={{ color: d.shap >= 0 ? POSITIVE : NEGATIVE }}>
        SHAP: <strong>{d.shap >= 0 ? '+' : ''}{d.shap?.toFixed(6)}</strong>
      </p>
    </div>
  )
}

export default function ShapExplainer({ resultId, featureNames, featureStats, sampleRow }) {
  const [row,    setRow]    = useState(sampleRow || {})
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,  setError]  = useState('')

  // Sync when sampleRow loads for the first time
  useEffect(() => {
    if (sampleRow && Object.keys(row).length === 0) setRow(sampleRow)
  }, [sampleRow])

  const run = async () => {
    setLoading(true); setError(''); setResult(null)
    try {
      const r = await explainAPI.shap(resultId, row)
      setResult(r.data.shap)
    } catch (err) {
      setError(err.response?.data?.error || 'SHAP computation failed.')
    } finally {
      setLoading(false)
    }
  }

  const handleChange = (name, val) => setRow(v => ({ ...v, [name]: val }))
  const handleReset  = () => setRow(sampleRow || {})

  // Top 12 by |shap| for chart
  const chartData = result?.features
    ? [...result.features].sort((a, b) => Math.abs(b.shap) - Math.abs(a.shap)).slice(0, 12)
    : []

  const pushUp   = chartData.filter(f => f.shap > 0).sort((a, b) => b.shap - a.shap)
  const pushDown = chartData.filter(f => f.shap < 0).sort((a, b) => a.shap - b.shap)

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
          style={{ background: 'linear-gradient(135deg,#06B6D4,#0891B2)' }}
        >
          {loading ? <><Loader2 size={14} className="animate-spin" /> Computing SHAP…</>
                   : <><Zap size={14} /> Explain this row</>}
        </button>
      </div>

      {error && (
        <p className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-3">{error}</p>
      )}

      {result && !result.error && (
        <div className="space-y-4">
          {/* Summary strip */}
          <div className="grid grid-cols-3 gap-3">
            {[
              { label: 'Base Value (E[f(x)])', val: result.base_value?.toFixed(4), color: 'text-slate-700' },
              { label: 'SHAP Sum',             val: ((result.prediction ?? 0) - (result.base_value ?? 0)).toFixed(4), color: 'text-indigo-600' },
              { label: 'Final Prediction',     val: result.prediction?.toFixed(4), color: 'text-emerald-600' },
            ].map(({ label, val, color }) => (
              <div key={label} className="bg-white rounded-xl border border-slate-100 p-3 text-center">
                <p className="text-xs text-slate-400 mb-1">{label}</p>
                <p className={`text-lg font-bold ${color}`}>{val}</p>
              </div>
            ))}
          </div>

          {/* Bar chart */}
          <div className="bg-white rounded-xl border border-slate-100 p-4">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-3">
              Top Feature Contributions
            </p>
            <ResponsiveContainer width="100%" height={Math.max(180, chartData.length * 30)}>
              <BarChart data={chartData} layout="vertical" margin={{ left: 0, right: 40, top: 4, bottom: 4 }}>
                <XAxis type="number" tickFormatter={v => v.toFixed(3)}
                       tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" width={150}
                       tick={{ fontSize: 11, fill: '#475569' }} axisLine={false} tickLine={false}
                       tickFormatter={v => v.length > 20 ? v.slice(0, 18) + '…' : v} />
                <ReferenceLine x={0} stroke="#e2e8f0" />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: '#f8fafc' }} />
                <Bar dataKey="shap" radius={[0, 4, 4, 0]}>
                  {chartData.map((entry, i) => (
                    <Cell key={i} fill={entry.shap >= 0 ? POSITIVE : NEGATIVE} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Plain-English narrative */}
          <div className="rounded-xl p-4 border border-indigo-100"
               style={{ background: 'linear-gradient(135deg,#EEF2FF,#F0FDFE)' }}>
            <p className="text-xs font-semibold text-indigo-700 mb-2">How to read this</p>
            <p className="text-xs text-indigo-800 leading-relaxed">
              The base value ({result.base_value?.toFixed(3)}) is the model's average prediction.
              {pushUp.length > 0 && (
                <> Features pushing the prediction <strong>higher</strong>: {pushUp.slice(0,3).map(f => `${f.name} (+${f.shap.toFixed(3)})`).join(', ')}.</>
              )}
              {pushDown.length > 0 && (
                <> Features pushing it <strong>lower</strong>: {pushDown.slice(0,3).map(f => `${f.name} (${f.shap.toFixed(3)})`).join(', ')}.</>
              )}
              {' '}Final prediction: <strong>{result.prediction?.toFixed(4)}</strong>.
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

/**
 * BiasDetection
 * -------------
 * Runs bias analysis for a chosen sensitive column.
 * Shows per-group metrics in a color-coded table.
 *
 * Props:
 *   resultId     : number
 *   problemType  : string
 *   featureNames : string[]
 */
import { useState } from 'react'
import { Loader2, ShieldCheck, ShieldAlert } from 'lucide-react'
import { explainAPI } from '../../api/client'

function disparityColor(disparity) {
  if (disparity > 0.1)  return 'text-red-600 bg-red-50'
  if (disparity > 0.05) return 'text-amber-600 bg-amber-50'
  return 'text-emerald-600 bg-emerald-50'
}

function metricCell(value) {
  const pct = (value * 100).toFixed(1) + '%'
  return pct
}

export default function BiasDetection({ resultId, problemType, featureNames }) {
  const [col,     setCol]     = useState('')
  const [result,  setResult]  = useState(null)
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState('')

  const run = async () => {
    if (!col) return
    setLoading(true); setError(''); setResult(null)
    try {
      const r = await explainAPI.bias(resultId, col)
      setResult(r.data.bias)
    } catch (err) {
      setError(err.response?.data?.error || 'Bias analysis failed.')
    } finally {
      setLoading(false)
    }
  }

  const groups     = result?.groups     ? Object.entries(result.groups)     : []
  const disparity  = result?.disparity  || {}
  const isClassification = problemType === 'classification'

  // Metric keys depend on problem type
  const metricKeys = isClassification ? ['accuracy', 'f1_score'] : ['r2_score', 'rmse']

  // Worst disparity
  const maxDisp = disparity ? Math.max(...Object.values(disparity).map(Number)) : 0

  return (
    <div className="space-y-5">
      {/* Column selector */}
      <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
        <p className="text-xs font-semibold text-slate-600 uppercase tracking-wider mb-3">
          Select Sensitive Feature
        </p>
        <div className="flex gap-3">
          <select
            value={col}
            onChange={e => setCol(e.target.value)}
            disabled={loading}
            className="flex-1 px-3 py-2 rounded-lg border border-slate-200 text-sm text-slate-700
                       bg-white focus:outline-none focus:ring-2 focus:ring-red-300 focus:border-red-400
                       disabled:opacity-50"
          >
            <option value="">— Choose a feature —</option>
            {featureNames.map(name => (
              <option key={name} value={name}>{name}</option>
            ))}
          </select>
          <button
            onClick={run}
            disabled={loading || !col}
            className="flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold
                       text-white disabled:opacity-60 transition-all hover:opacity-90"
            style={{ background: 'linear-gradient(135deg,#EF4444,#DC2626)' }}
          >
            {loading ? <><Loader2 size={14} className="animate-spin" /> Analysing…</>
                     : <><ShieldCheck size={14} /> Analyse</>}
          </button>
        </div>
        <p className="text-xs text-slate-400 mt-2">
          Continuous features are auto-binned into quartiles (Q1–Q4).
        </p>
      </div>

      {error && <p className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-3">{error}</p>}

      {result && !result.error && groups.length > 0 && (
        <div className="space-y-4">
          {/* Disparity summary */}
          <div className="grid grid-cols-2 gap-3">
            {metricKeys.map(key => {
              const disp = disparity[key] ?? 0
              const cc   = disparityColor(disp)
              return (
                <div key={key} className={`rounded-xl border px-4 py-3 ${cc.replace('text-', 'border-').replace('bg-', 'bg-')}`}
                     style={{ borderColor: 'inherit' }}>
                  <p className="text-xs font-medium capitalize mb-1">{key.replace('_', ' ')} Disparity</p>
                  <div className="flex items-center gap-2">
                    {disp > 0.1
                      ? <ShieldAlert size={16} />
                      : <ShieldCheck size={16} />}
                    <span className="text-lg font-black">{(disp * 100).toFixed(1)}%</span>
                  </div>
                  <p className="text-[10px] mt-0.5 opacity-70">
                    {disp > 0.1 ? 'High disparity — model may be biased'
                      : disp > 0.05 ? 'Moderate — worth investigating'
                      : 'Low — model treats groups fairly'}
                  </p>
                </div>
              )
            })}
          </div>

          {/* Per-group metrics table */}
          <div className="bg-white rounded-xl border border-slate-100 overflow-hidden">
            <div className="px-4 py-3 border-b border-slate-100">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                Per-Group Metrics — <span className="text-slate-700 normal-case font-bold">{result.sensitive_col}</span>
                <span className="text-slate-400 font-normal ml-2">({result.total_samples} test samples)</span>
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50">
                    <th className="px-4 py-2.5 text-left text-xs font-semibold text-slate-500 uppercase">Group</th>
                    <th className="px-4 py-2.5 text-left text-xs font-semibold text-slate-500 uppercase">Count</th>
                    {metricKeys.map(k => (
                      <th key={k} className="px-4 py-2.5 text-left text-xs font-semibold text-slate-500 uppercase">
                        {k.replace('_', ' ')}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {groups.sort((a,b) => b[1].count - a[1].count).map(([grpName, metrics]) => (
                    <tr key={grpName} className="hover:bg-slate-50 transition-colors">
                      <td className="px-4 py-3 font-semibold text-slate-800">{grpName}</td>
                      <td className="px-4 py-3 text-slate-500">{metrics.count}</td>
                      {metricKeys.map(k => {
                        const val = metrics[k] ?? 0
                        const allVals = groups.map(([,m]) => m[k] ?? 0)
                        const isWorst = allVals.length > 1 && val === Math.min(...allVals)
                        const isBest  = allVals.length > 1 && val === Math.max(...allVals)
                        return (
                          <td key={k} className="px-4 py-3">
                            <span className={`font-mono text-xs font-bold
                              ${isWorst && k !== 'rmse' ? 'text-red-600' : ''}
                              ${isBest  && k !== 'rmse' ? 'text-emerald-600' : ''}
                              ${isWorst && k === 'rmse' ? 'text-red-600' : ''}
                              ${isBest  && k === 'rmse' ? 'text-emerald-600' : ''}
                              ${!isWorst && !isBest ? 'text-slate-700' : ''}`}>
                              {k === 'rmse' ? val.toFixed(4) : metricCell(val)}
                            </span>
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Interpretation */}
          <div className="rounded-xl p-4 border border-red-100 bg-red-50">
            <p className="text-xs font-semibold text-red-700 mb-1">Interpretation</p>
            <p className="text-xs text-red-800 leading-relaxed">
              {maxDisp > 0.1
                ? `The model shows significant performance gaps across ${result.sensitive_col} groups (max disparity: ${(maxDisp*100).toFixed(1)}%). Consider resampling, re-weighting, or using a fairness-aware algorithm.`
                : maxDisp > 0.05
                ? `Moderate disparity detected (${(maxDisp*100).toFixed(1)}%). The model may perform differently across groups — further investigation is recommended.`
                : `The model appears to treat all ${result.sensitive_col} groups fairly (disparity < 5%).`}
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

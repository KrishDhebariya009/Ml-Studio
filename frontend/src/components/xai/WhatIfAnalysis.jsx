/**
 * WhatIfAnalysis
 * --------------
 * Interactive What-If panel. User edits feature values and sees
 * the model's prediction update in real-time (debounced).
 *
 * Props:
 *   resultId     : number
 *   problemType  : string
 *   featureNames : string[]
 *   featureStats : { [name]: { min, max, mean, median } }
 *   sampleRow    : { [name]: number }
 */
import { useState, useEffect, useRef } from 'react'
import { Loader2, Sliders, TrendingUp } from 'lucide-react'
import { explainAPI } from '../../api/client'
import RowInputForm from './RowInputForm'

export default function WhatIfAnalysis({ resultId, problemType, featureNames, featureStats, sampleRow }) {
  const [row,        setRow]       = useState(sampleRow || {})
  const [result,     setResult]    = useState(null)
  const [baseline,   setBaseline]  = useState(null)
  const [loading,    setLoading]   = useState(false)
  const [error,      setError]     = useState('')
  const debounceRef = useRef(null)

  useEffect(() => {
    if (sampleRow && Object.keys(row).length === 0) setRow(sampleRow)
  }, [sampleRow])

  // Auto-predict on row change with 600ms debounce
  useEffect(() => {
    if (!featureNames?.length) return
    clearTimeout(debounceRef.current)
    debounceRef.current = setTimeout(() => predict(row), 600)
    return () => clearTimeout(debounceRef.current)
  }, [row, featureNames])

  const predict = async (currentRow) => {
    setLoading(true); setError('')
    try {
      const r = await explainAPI.predict(resultId, currentRow)
      setResult(r.data.prediction)
    } catch (err) {
      setError(err.response?.data?.error || 'Prediction failed.')
    } finally {
      setLoading(false)
    }
  }

  const handleChange = (name, val) => setRow(v => ({ ...v, [name]: val }))

  const handleReset = () => {
    const defaults = sampleRow || {}
    setRow(defaults)
    setBaseline(null)
  }

  const pinBaseline = () => setBaseline(result)

  // Class probabilities (classification)
  const probs = result?.probabilities
    ? Object.entries(result.probabilities).sort((a, b) => b[1] - a[1])
    : []

  const delta = baseline !== null && result !== null
    ? (result.prediction ?? 0) - (baseline.prediction ?? 0)
    : null

  return (
    <div className="space-y-5">
      {/* Live prediction card */}
      <div className="grid sm:grid-cols-2 gap-3">
        {/* Current prediction */}
        <div className="bg-white rounded-xl border-2 border-violet-200 p-4 relative overflow-hidden">
          <div className="absolute top-3 right-3">
            {loading && <Loader2 size={14} className="text-violet-400 animate-spin" />}
          </div>
          <p className="text-xs font-semibold text-violet-500 uppercase tracking-wider mb-1">Live Prediction</p>
          {result ? (
            <>
              <p className="text-3xl font-black text-violet-700">
                {result.prediction?.toFixed(4)}
              </p>
              {result.confidence !== undefined && (
                <p className="text-xs text-slate-400 mt-1">
                  Confidence: <span className="font-semibold text-slate-600">{(result.confidence * 100).toFixed(1)}%</span>
                </p>
              )}
              {delta !== null && (
                <p className={`text-xs font-semibold mt-1 ${delta >= 0 ? 'text-emerald-600' : 'text-red-500'}`}>
                  {delta >= 0 ? '▲' : '▼'} {Math.abs(delta).toFixed(4)} vs baseline
                </p>
              )}
            </>
          ) : (
            <p className="text-slate-400 text-sm">—</p>
          )}
        </div>

        {/* Probabilities (classification) */}
        {probs.length > 0 && (
          <div className="bg-white rounded-xl border border-slate-100 p-4">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Class Probabilities</p>
            <div className="space-y-2">
              {probs.map(([cls, prob]) => (
                <div key={cls}>
                  <div className="flex justify-between text-xs mb-0.5">
                    <span className="text-slate-600 font-medium">Class {cls}</span>
                    <span className="text-slate-700 font-bold">{(prob * 100).toFixed(1)}%</span>
                  </div>
                  <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{ width: `${prob * 100}%`, background: 'linear-gradient(90deg,#8B5CF6,#6366F1)' }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Baseline button */}
      {result && (
        <div className="flex gap-2">
          <button
            onClick={pinBaseline}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200
                       text-xs font-medium text-slate-600 hover:bg-slate-50 transition-colors"
          >
            <TrendingUp size={12} /> Pin as baseline
          </button>
          {baseline && (
            <span className="flex items-center gap-1 text-xs text-slate-400">
              Baseline: <strong className="text-slate-600">{baseline.prediction?.toFixed(4)}</strong>
            </span>
          )}
        </div>
      )}

      {error && <p className="text-sm text-red-600 bg-red-50 rounded-lg px-4 py-3">{error}</p>}

      {/* Input form */}
      <div className="bg-slate-50 rounded-xl p-4 border border-slate-100">
        <div className="flex items-center gap-2 mb-4">
          <Sliders size={14} className="text-violet-500" />
          <p className="text-xs font-semibold text-slate-600 uppercase tracking-wider">
            Adjust Features — prediction updates automatically
          </p>
        </div>
        <RowInputForm
          featureNames={featureNames}
          featureStats={featureStats}
          values={row}
          onChange={handleChange}
          onReset={handleReset}
          disabled={loading}
        />
      </div>

      {/* How to use tip */}
      <div className="rounded-xl p-4 border border-violet-100" style={{ background: '#F5F3FF' }}>
        <p className="text-xs font-semibold text-violet-700 mb-1">How to use What-If</p>
        <p className="text-xs text-violet-800 leading-relaxed">
          Change any feature value above and watch the Live Prediction update automatically.
          Click <strong>Pin as baseline</strong> to save the current prediction, then keep changing
          values to see how each feature drives the output up or down.
        </p>
      </div>
    </div>
  )
}

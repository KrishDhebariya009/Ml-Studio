import { useEffect, useState } from 'react'
import { Loader2, AlertCircle, BarChart2, Database, FileOutput } from 'lucide-react'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis,
  CartesianGrid, Tooltip, Cell,
} from 'recharts'
import { datasetsAPI, preprocessAPI } from '../api/client'

const COLORS = [
  '#6366F1','#10B981','#F59E0B','#EF4444','#3B82F6',
  '#8B5CF6','#EC4899','#14B8A6','#F97316','#84CC16',
]

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null
  return (
    <div className="bg-white border border-slate-200 rounded-lg shadow-lg px-3 py-2 text-xs">
      <p className="font-semibold text-slate-700 mb-1 max-w-[180px] truncate">{label}</p>
      {payload.map((p, i) => (
        <p key={i} style={{ color: p.fill || p.color }}>
          {p.name}: {typeof p.value === 'number' ? p.value.toFixed(2) : p.value}
        </p>
      ))}
    </div>
  )
}

export default function DatasetInspector() {
  const [sourceType, setSourceType] = useState('raw')     // 'raw' | 'preprocessed'
  const [datasets,   setDatasets]   = useState([])
  const [preprocessed, setPreprocessed] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [target,     setTarget]     = useState('')
  const [data,       setData]       = useState(null)
  const [loading,    setLoading]    = useState(false)
  const [error,      setError]      = useState('')

  // Load both lists on mount
  useEffect(() => {
    datasetsAPI.list().then(r => setDatasets(r.data.datasets || [])).catch(() => {})
    preprocessAPI.listResults().then(r => setPreprocessed(r.data.items || [])).catch(() => {})
  }, [])

  // Reset selection when source type changes
  useEffect(() => {
    setSelectedId('')
    setTarget('')
    setData(null)
    setError('')
  }, [sourceType])

  const currentList = sourceType === 'raw' ? datasets : preprocessed

  const handleAnalyze = async () => {
    if (!selectedId) { setError('Please select a dataset.'); return }
    setLoading(true); setError(''); setData(null)
    try {
      const r = sourceType === 'raw'
        ? await datasetsAPI.analyze(parseInt(selectedId), target || null)
        : await preprocessAPI.analyzeResult(parseInt(selectedId), target || null)
      setData(r.data)
      // Auto-select target if returned from server and none chosen
      if (!target && r.data.target) setTarget(r.data.target)
    } catch (e) {
      setError(e.response?.data?.error || 'Analysis failed.')
    } finally {
      setLoading(false)
    }
  }

  // Re-run when target changes (if data already loaded)
  const applyTarget = async () => {
    if (!selectedId) return
    setLoading(true); setError('')
    try {
      const r = sourceType === 'raw'
        ? await datasetsAPI.analyze(parseInt(selectedId), target || null)
        : await preprocessAPI.analyzeResult(parseInt(selectedId), target || null)
      setData(r.data)
    } catch (e) {
      setError(e.response?.data?.error || 'Analysis failed.')
    } finally {
      setLoading(false)
    }
  }

  const numericCols = data?.col_stats?.filter(c => c.mean !== null).map(c => c.name) || []

  return (
    <div className="space-y-5">
      {/* Source toggle */}
      <div className="flex gap-3">
        <div className="flex gap-1 bg-white rounded-xl border border-slate-200 p-1">
          {[['raw','Raw Datasets', Database], ['preprocessed','Preprocessed', FileOutput]].map(([k, label, Icon]) => (
            <button key={k} onClick={() => setSourceType(k)}
                    className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition-all
                      ${sourceType === k ? 'text-white shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
                    style={sourceType === k ? { background: 'linear-gradient(135deg,#6366F1,#4F46E5)' } : {}}>
              <Icon size={14} />{label}
            </button>
          ))}
        </div>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {/* Dataset selector */}
          <div>
            <label className="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">
              {sourceType === 'raw' ? 'Dataset' : 'Preprocessed Dataset'}
            </label>
            <select value={selectedId} onChange={e => { setSelectedId(e.target.value); setData(null); setTarget('') }}
                    className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all text-slate-800">
              <option value="">— Select —</option>
              {currentList.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>

          {/* Target column */}
          <div>
            <label className="block text-xs font-semibold text-slate-500 uppercase tracking-wider mb-1.5">
              Target Column <span className="text-slate-400 normal-case font-normal">(for correlation)</span>
            </label>
            {data ? (
              <select value={target} onChange={e => setTarget(e.target.value)}
                      className="w-full px-3 py-2.5 rounded-lg border border-slate-200 bg-white text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all text-slate-800">
                <option value="">— None —</option>
                {numericCols.map(c => <option key={c} value={c}>{c}</option>)}
              </select>
            ) : (
              <input value={target} onChange={e => setTarget(e.target.value)}
                     placeholder="e.g. Next_Day_Close"
                     className="w-full px-3 py-2.5 rounded-lg border border-slate-200 text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all" />
            )}
          </div>

          {/* Actions */}
          <div className="flex items-end gap-2">
            <button onClick={data ? applyTarget : handleAnalyze}
                    disabled={loading || !selectedId}
                    className="flex-1 py-2.5 rounded-lg text-sm font-semibold text-white flex items-center justify-center gap-2 disabled:opacity-50 transition-all hover:opacity-90"
                    style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
              {loading
                ? <><Loader2 size={14} className="animate-spin-slow" />Analysing…</>
                : <><BarChart2 size={14} />{data ? 'Update' : 'Analyse'}</>
              }
            </button>
          </div>
        </div>

        {error && (
          <div className="flex items-center gap-2 bg-red-50 border border-red-200 rounded-lg px-3 py-2 text-sm text-red-600">
            <AlertCircle size={14} className="shrink-0" />{error}
          </div>
        )}
      </div>

      {/* Results */}
      {data && (
        <div className="space-y-5">
          {/* Summary cards */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              ['Rows',    data.rows?.toLocaleString()],
              ['Columns', data.cols],
              ['Missing Cols', data.missing_data?.length || 0],
              ['Numeric Cols', data.col_stats?.filter(c => c.mean !== null).length || 0],
            ].map(([l, v]) => (
              <div key={l} className="bg-white rounded-xl border border-slate-200 px-4 py-3">
                <p className="text-xs text-slate-500">{l}</p>
                <p className="text-xl font-bold text-slate-800 mt-0.5">{v ?? '—'}</p>
              </div>
            ))}
          </div>

          {/* Column stats table */}
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-100 bg-slate-50">
              <p className="text-sm font-semibold text-slate-700">Column Statistics</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="bg-slate-50 border-b border-slate-100">
                    {['Column','Type','Mean','Std','Min','Max','Missing %'].map(h => (
                      <th key={h} className="px-4 py-2.5 text-left font-semibold text-slate-500 uppercase tracking-wider whitespace-nowrap">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {data.col_stats?.map((col, i) => (
                    <tr key={col.name} className={i % 2 === 0 ? 'bg-white' : 'bg-slate-50/50'}>
                      <td className="px-4 py-2.5 font-medium text-slate-800 max-w-[160px] truncate" title={col.name}>
                        {col.name === target && (
                          <span className="mr-1 text-indigo-500 text-xs">★</span>
                        )}
                        {col.name}
                      </td>
                      <td className="px-4 py-2.5 text-slate-400 font-mono">{col.dtype}</td>
                      <td className="px-4 py-2.5 text-slate-600">{col.mean != null ? col.mean.toLocaleString() : '—'}</td>
                      <td className="px-4 py-2.5 text-slate-600">{col.std  != null ? col.std.toLocaleString()  : '—'}</td>
                      <td className="px-4 py-2.5 text-slate-600">{col.min  != null ? col.min.toLocaleString()  : '—'}</td>
                      <td className="px-4 py-2.5 text-slate-600">{col.max  != null ? col.max.toLocaleString()  : '—'}</td>
                      <td className="px-4 py-2.5">
                        {col.missing_pct > 0 ? (
                          <span className={`font-semibold ${col.missing_pct > 30 ? 'text-red-500' : col.missing_pct > 10 ? 'text-amber-500' : 'text-slate-500'}`}>
                            {col.missing_pct}%
                          </span>
                        ) : <span className="text-emerald-500">0%</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Missing values chart */}
          {data.missing_data?.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <p className="text-sm font-semibold text-slate-700 mb-4">Missing Values by Column</p>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={data.missing_data} margin={{ top: 4, right: 16, left: 0, bottom: 60 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" />
                  <XAxis dataKey="col" tick={{ fontSize: 10 }} angle={-35} textAnchor="end" interval={0} />
                  <YAxis tick={{ fontSize: 11 }} unit="%" domain={[0, 100]} />
                  <Tooltip content={<CustomTooltip />} />
                  <Bar dataKey="missing_pct" name="Missing %" radius={[4,4,0,0]}>
                    {data.missing_data.map((entry, i) => (
                      <Cell key={i} fill={entry.missing_pct > 30 ? '#EF4444' : entry.missing_pct > 10 ? '#F59E0B' : '#6366F1'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {/* Correlation chart */}
          {data.correlations?.length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-5">
              <p className="text-sm font-semibold text-slate-700 mb-1">
                Correlation with <span className="text-indigo-600">{data.target}</span>
              </p>
              <p className="text-xs text-slate-400 mb-4">Top 20 features by absolute correlation</p>
              <ResponsiveContainer width="100%" height={280}>
                <BarChart
                  data={data.correlations}
                  layout="vertical"
                  margin={{ top: 4, right: 40, left: 120, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#F1F5F9" horizontal={false} />
                  <XAxis type="number" domain={[-1, 1]} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="col" tick={{ fontSize: 11 }} width={115} />
                  <Tooltip content={<CustomTooltip />} />
                  <Bar dataKey="correlation" name="Correlation" radius={[0,4,4,0]}>
                    {data.correlations.map((entry, i) => (
                      <Cell key={i} fill={entry.correlation >= 0 ? '#6366F1' : '#EF4444'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          {data.correlations?.length === 0 && target && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl px-4 py-3 text-sm text-amber-700">
              No correlations found. Make sure the target column exists and is numeric.
            </div>
          )}
        </div>
      )}

      {/* Empty state */}
      {!data && !loading && (
        <div className="flex flex-col items-center py-16 gap-3 text-slate-400">
          <BarChart2 size={36} className="text-slate-200" />
          <p className="text-sm">Select a dataset and click Analyse to inspect it.</p>
        </div>
      )}
    </div>
  )
}

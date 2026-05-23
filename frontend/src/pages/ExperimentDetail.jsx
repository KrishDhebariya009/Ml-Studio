import { useEffect, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import {
  Play, Loader2, AlertCircle, CheckCircle2, Trophy,
  Download, ArrowLeft, Clock, Database, GitBranch,
  XCircle, RefreshCw, BarChart2, Info, ChevronDown, ChevronUp,
  Sparkles,
} from 'lucide-react'
import { useNavigate as useNav } from 'react-router-dom'
import { experimentsAPI } from '../api/client'
import Topbar from '../components/Topbar'
import ModelCompareCharts from '../components/ModelCompareCharts'

/* ─── helpers ─────────────────────────────────────────────────────────── */
function StatusBadge({ status, large }) {
  const cfg = {
    completed: { cls: 'bg-emerald-100 text-emerald-700', icon: CheckCircle2 },
    running:   { cls: 'bg-blue-100 text-blue-700',       icon: Loader2 },
    failed:    { cls: 'bg-red-100 text-red-700',         icon: XCircle },
    created:   { cls: 'bg-slate-100 text-slate-600',     icon: Clock },
  }
  const { cls, icon: Icon } = cfg[status] || cfg.created
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full font-semibold capitalize
      ${large ? 'px-3 py-1 text-sm' : 'px-2.5 py-0.5 text-xs'} ${cls}`}>
      <Icon size={large ? 14 : 11} className={status === 'running' ? 'animate-spin-slow' : ''} />
      {status}
    </span>
  )
}

function MetricValue({ value }) {
  if (value === null || value === undefined) return <span className="text-slate-400">—</span>
  if (typeof value === 'number') return <span>{value.toFixed(4)}</span>
  return <span>{String(value)}</span>
}

function MetricBar({ value }) {
  if (typeof value !== 'number' || value < 0 || value > 1) return null
  return (
    <div className="metric-bar mt-1">
      <div className="metric-bar-fill" style={{ width: `${Math.min(value * 100, 100)}%` }} />
    </div>
  )
}

function ConfusionMatrix({ matrix }) {
  if (!Array.isArray(matrix)) return null
  return (
    <div className="mt-2">
      <p className="text-xs text-slate-500 mb-1">Confusion Matrix</p>
      <div className="overflow-x-auto">
        <table className="text-xs border-collapse">
          <tbody>
            {matrix.map((row, i) => (
              <tr key={i}>
                {row.map((cell, j) => (
                  <td key={j}
                      className={`border border-slate-200 px-3 py-1.5 text-center font-mono
                        ${i === j ? 'bg-primary-50 text-primary-700 font-bold' : 'text-slate-600'}`}>
                    {cell}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function ModelResultCard({ result, isBest, expId }) {
  const [expanded, setExpanded] = useState(false)
  const navToXAI = useNav()
  const metrics = result.metrics || {}
  const scalarMetrics = Object.entries(metrics).filter(([, v]) => typeof v === 'number')
  const matrix = metrics.confusion_matrix
  const clusterDist = metrics.cluster_distribution

  const downloadModel = () => {
    const t = localStorage.getItem('ml_token')
    fetch(`http://localhost:5000/experiments/${expId}/download/${result.model_name}`, {
      headers: { Authorization: `Bearer ${t}` }
    }).then(r => r.blob()).then(b => {
      const a = document.createElement('a'); a.href = URL.createObjectURL(b)
      a.download = `${result.model_name}.pkl`; a.click()
    })
  }

  const goExplain = () => navToXAI(`/learning?exp_id=${expId}&result_id=${result.id}`)

  return (
    <div className={`rounded-xl border-2 overflow-hidden transition-all
      ${isBest ? 'border-amber-300 shadow-md' : 'border-slate-200'}
      ${result.status === 'failed' ? 'opacity-75' : ''}`}>

      {/* Card header */}
      <div className={`px-5 py-4 flex items-center justify-between
        ${isBest ? 'bg-gradient-to-r from-amber-50 to-white' : 'bg-white'}`}>
        <div className="flex items-center gap-3">
          {isBest && (
            <div className="w-7 h-7 rounded-full bg-amber-100 flex items-center justify-center shrink-0">
              <Trophy size={14} className="text-amber-600" />
            </div>
          )}
          <div>
            <div className="flex items-center gap-2">
              <p className="font-bold text-slate-900 text-sm">{result.model_name}</p>
              {isBest && <span className="text-xs bg-amber-100 text-amber-700 px-2 py-0.5 rounded-full font-semibold">Best</span>}
            </div>
            {result.training_time && (
              <p className="text-xs text-slate-400 mt-0.5 flex items-center gap-1">
                <Clock size={10} /> {result.training_time.toFixed(2)}s
              </p>
            )}
          </div>
        </div>

        <div className="flex items-center gap-2">
          <StatusBadge status={result.status} />
          {result.status === 'completed' && (
            <>
              {/* Explain with XAI */}
              <button onClick={goExplain}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold
                                 text-indigo-600 bg-indigo-50 hover:bg-indigo-100 transition-colors"
                      title="Explain this model">
                <Sparkles size={11} /> Explain
              </button>
              <button onClick={downloadModel}
                      className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 transition-colors" title="Download .pkl">
                <Download size={14} />
              </button>
            </>
          )}
          {scalarMetrics.length > 0 && (
            <button onClick={() => setExpanded(v => !v)}
                    className="p-1.5 rounded-lg text-slate-400 hover:text-primary-600 hover:bg-primary-50 transition-colors">
              {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            </button>
          )}
        </div>
      </div>

      {/* Error */}
      {result.status === 'failed' && result.error_message && (
        <div className="px-5 py-3 bg-red-50 border-t border-red-100">
          <p className="text-xs text-red-600 flex items-start gap-1.5">
            <AlertCircle size={12} className="shrink-0 mt-0.5" />
            {result.error_message}
          </p>
        </div>
      )}

      {/* Metrics (compact row always visible for completed) */}
      {result.status === 'completed' && scalarMetrics.length > 0 && (
        <div className="px-5 pb-4 pt-1 bg-white border-t border-slate-50">
          <div className="grid grid-cols-3 gap-2 mt-2">
            {scalarMetrics.slice(0, expanded ? scalarMetrics.length : 3).map(([k, v]) => (
              <div key={k} className="bg-slate-50 rounded-lg p-2.5">
                <p className="text-xs text-slate-500 truncate">{k}</p>
                <p className="text-sm font-bold text-slate-900 mt-0.5">{v.toFixed(4)}</p>
                <MetricBar value={v} />
              </div>
            ))}
          </div>
          {expanded && matrix && <ConfusionMatrix matrix={matrix} />}
          {expanded && clusterDist && (
            <div className="mt-3">
              <p className="text-xs text-slate-500 mb-1">Cluster Distribution</p>
              <div className="flex flex-wrap gap-2">
                {Object.entries(clusterDist).map(([k, v]) => (
                  <span key={k} className="px-2.5 py-1 bg-cyan-50 text-cyan-700 rounded-full text-xs font-medium">
                    Cluster {k}: {v}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/* ─── Compare Table ────────────────────────────────────────────────────── */
function CompareTable({ expId, problemType }) {
  const [data, setData]     = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    experimentsAPI.compareResults(expId)
      .then(r => setData(r.data))
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [expId])

  if (loading) return <div className="flex justify-center py-8"><Loader2 size={20} className="text-primary-500 animate-spin-slow" /></div>
  if (!data?.comparison?.length) return null

  const rows = data.comparison
  const primaryMetric = data.primary_metric
  const metricKeys = rows.length > 0
    ? Object.keys(rows[0]).filter(k => !['model_name','status','training_time','error_message'].includes(k))
    : []

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-100 bg-slate-50">
            <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">Model</th>
            <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">Status</th>
            <th className="px-4 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">Time (s)</th>
            {metricKeys.map(k => (
              <th key={k} className={`px-4 py-3 text-left text-xs font-semibold uppercase tracking-wider
                ${k === primaryMetric ? 'text-primary-600' : 'text-slate-500'}`}>
                {k === primaryMetric ? `★ ${k}` : k}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-50">
          {rows.map((row, i) => (
            <tr key={i} className={i === 0 && row.status === 'completed' ? 'best-model-row' : 'table-row-hover'}>
              <td className="px-4 py-3 font-semibold text-slate-800">
                {i === 0 && row.status === 'completed' && (
                  <span className="inline-flex items-center gap-1 text-amber-600 mr-1">
                    <Trophy size={12} />
                  </span>
                )}
                {row.model_name}
              </td>
              <td className="px-4 py-3"><StatusBadge status={row.status} /></td>
              <td className="px-4 py-3 text-slate-500">{row.training_time?.toFixed(2) ?? '—'}</td>
              {metricKeys.map(k => (
                <td key={k} className={`px-4 py-3 font-mono text-xs
                  ${k === primaryMetric ? 'font-bold text-primary-700' : 'text-slate-700'}`}>
                  {typeof row[k] === 'number' ? row[k].toFixed(4) : (row[k] ?? '—')}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

/* ─── Main page ────────────────────────────────────────────────────────── */
export default function ExperimentDetail() {
  const { id }     = useParams()
  const navigate   = useNavigate()
  const [exp,      setExp]      = useState(null)
  const [results,  setResults]  = useState([])
  const [bestId,   setBestId]   = useState(null)
  const [loading,  setLoading]  = useState(true)
  const [running,  setRunning]  = useState(false)
  const [runError, setRunError] = useState('')
  const [tab,      setTab]      = useState('cards')

  const load = () => {
    setLoading(true)
    experimentsAPI.get(id)
      .then(r => {
        setExp(r.data)
        setResults(r.data.results || [])
        if ((r.data.results || []).length > 0) {
          experimentsAPI.bestResult(id)
            .then(b => setBestId(b.data.best_model?.model_name))
            .catch(() => {})
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [id])

  const handleRun = async () => {
    setRunning(true); setRunError('')
    try {
      const r = await experimentsAPI.run(id)
      setResults(r.data.results || [])
      setExp(e => ({ ...e, status: r.data.status }))
      if (r.data.results?.length) {
        experimentsAPI.bestResult(id)
          .then(b => setBestId(b.data.best_model?.model_name))
          .catch(() => {})
      }
    } catch (err) {
      setRunError(err.response?.data?.error || 'Training failed.')
    } finally {
      setRunning(false)
    }
  }

  if (loading) return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Experiment Detail" />
      <div className="flex-1 flex items-center justify-center">
        <Loader2 size={28} className="text-primary-500 animate-spin-slow" />
      </div>
    </div>
  )

  if (!exp) return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Not Found" />
      <div className="flex-1 flex items-center justify-center text-slate-400">Experiment not found.</div>
    </div>
  )

  const ptColor = {
    classification: 'bg-indigo-50 text-indigo-700',
    regression:     'bg-amber-50 text-amber-700',
    clustering:     'bg-cyan-50 text-cyan-700',
  }

  return (
    <div className="flex flex-col min-h-screen">
      <Topbar
        title={exp.name}
        subtitle={`${exp.problem_type} · ${exp.source_type === 'preprocessed' ? `Preprocessed #${exp.preprocessed_id}` : `Dataset #${exp.dataset_id}`}`}
      />

      <main className="flex-1 p-6 space-y-5 animate-fade-in">

        {/* Back */}
        <button onClick={() => navigate('/experiments')}
                className="flex items-center gap-1.5 text-slate-500 hover:text-slate-800 text-sm font-medium transition-colors">
          <ArrowLeft size={15} /> Back to Experiments
        </button>

        {/* Header card */}
        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 rounded-xl flex items-center justify-center shrink-0"
                   style={{ background: 'linear-gradient(135deg,#6366F1,#06B6D4)' }}>
                <BarChart2 size={22} className="text-white" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-slate-900">{exp.name}</h2>
                <div className="flex flex-wrap items-center gap-2 mt-1.5">
                  <StatusBadge status={exp.status} large />
                  <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${ptColor[exp.problem_type] || 'bg-slate-100 text-slate-600'}`}>
                    {exp.problem_type}
                  </span>
                  {exp.target_column && (
                    <span className="text-xs text-slate-500 font-mono bg-slate-100 px-2 py-0.5 rounded">
                      target: {exp.target_column}
                    </span>
                  )}
                </div>
              </div>
            </div>

            {/* Run button */}
            <button onClick={handleRun}
                    disabled={running || exp.status === 'running'}
                    className="flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold text-white transition-all disabled:opacity-60 hover:opacity-90 shrink-0"
                    style={{ background: running ? '#4338CA' : 'linear-gradient(135deg,#10B981,#059669)' }}>
              {running ? (
                <><Loader2 size={15} className="animate-spin-slow" />Training… (please wait)</>
              ) : exp.status === 'completed' ? (
                <><RefreshCw size={15} /> Re-run</>
              ) : (
                <><Play size={15} /> Run Experiment</>
              )}
            </button>
          </div>

          {/* Config pills */}
          <div className="flex flex-wrap gap-2 mt-4 pt-4 border-t border-slate-100">
            {[
              [`Train: ${Math.round(exp.train_size * 100)}%`, Database],
              [`Random State: ${exp.random_state}`, Info],
              [exp.shuffle ? 'Shuffled' : 'Not shuffled', GitBranch],
              ...(exp.stratify ? [['Stratified', CheckCircle2]] : []),
            ].map(([label, Icon]) => (
              <span key={label} className="flex items-center gap-1.5 px-3 py-1 bg-slate-100 rounded-full text-xs text-slate-600 font-medium">
                <Icon size={11} />{label}
              </span>
            ))}
          </div>

          {/* Models */}
          <div className="flex flex-wrap gap-1.5 mt-3">
            {exp.selected_models?.map(m => (
              <span key={m} className="px-2.5 py-0.5 bg-indigo-50 text-indigo-700 rounded-full text-xs font-medium">{m}</span>
            ))}
          </div>

          {/* Error */}
          {exp.status === 'failed' && exp.error_message && (
            <div className="mt-3 flex items-start gap-2 bg-red-50 border border-red-100 rounded-lg px-4 py-3 text-sm text-red-600">
              <AlertCircle size={15} className="shrink-0 mt-0.5" />{exp.error_message}
            </div>
          )}
        </div>

        {/* Run error */}
        {runError && (
          <div className="flex items-start gap-2 bg-red-50 border border-red-200 rounded-xl px-4 py-3 text-sm text-red-600">
            <AlertCircle size={15} className="shrink-0 mt-0.5" />{runError}
          </div>
        )}

        {/* Results */}
        {results.length > 0 && (
          <div>
            {/* Tab toggle */}
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-slate-800">
                Results ({results.filter(r => r.status === 'completed').length}/{results.length} completed)
              </h3>
              <div className="flex gap-1 bg-white rounded-lg border border-slate-200 p-1">
                {[['cards','Model Cards'], ['table','Compare Table'], ['charts','Charts']].map(([k,l]) => (
                  <button key={k} onClick={() => setTab(k)}
                          className={`px-3 py-1.5 rounded text-xs font-semibold transition-all
                            ${tab === k ? 'text-white shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
                          style={tab === k ? { background: 'linear-gradient(135deg,#6366F1,#4F46E5)' } : {}}>
                    {l}
                  </button>
                ))}
              </div>
            </div>

            {tab === 'cards' && (
              <div className="grid lg:grid-cols-2 gap-4">
                {results.map(r => (
                  <ModelResultCard
                    key={r.id}
                    result={r}
                    isBest={r.model_name === bestId}
                    expId={id}
                  />
                ))}
              </div>
            )}

            {tab === 'table' && (
              <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
                <CompareTable expId={id} problemType={exp.problem_type} />
              </div>
            )}

            {tab === 'charts' && (
              <ModelCompareCharts expId={id} problemType={exp.problem_type} />
            )}
          </div>
        )}

        {/* Empty state — not run yet */}
        {results.length === 0 && !running && (
          <div className="bg-white rounded-xl border border-slate-200 flex flex-col items-center py-16 gap-3 text-slate-400">
            <Play size={40} className="text-slate-200" />
            <p className="text-sm">No results yet. Click <span className="font-semibold text-primary-600">Run Experiment</span> to start training.</p>
          </div>
        )}

        {/* Running animation */}
        {running && (
          <div className="bg-white rounded-xl border border-indigo-200 flex flex-col items-center py-16 gap-4">
            <div className="relative">
              <div className="w-16 h-16 rounded-full border-4 border-indigo-100 flex items-center justify-center">
                <Loader2 size={28} className="text-primary-500 animate-spin-slow" />
              </div>
            </div>
            <div className="text-center">
              <p className="font-semibold text-slate-800">Training in progress…</p>
              <p className="text-sm text-slate-400 mt-1">This may take a moment depending on dataset size and models selected.</p>
            </div>
          </div>
        )}
      </main>
    </div>
  )
}

import { useEffect, useState } from 'react'
import {
  GitBranch, ChevronRight, Check, Loader2, AlertCircle,
  Eye, Download, Trash2, X, CheckCircle2, RefreshCw,
  Layers, Database, FileOutput, Info,
} from 'lucide-react'
import { preprocessAPI, datasetsAPI } from '../api/client'
import Topbar from '../components/Topbar'

/* ─── shared helpers ───────────────────────────────────────────────────── */
function Modal({ open, onClose, children, title, width = 'max-w-xl' }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(0,0,0,0.5)' }}>
      <div className={`bg-white rounded-2xl shadow-2xl w-full ${width} animate-fade-in`}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <h3 className="text-base font-semibold text-slate-800">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600"><X size={18} /></button>
        </div>
        <div className="px-6 py-5 max-h-[80vh] overflow-y-auto">{children}</div>
      </div>
    </div>
  )
}

function StepCircle({ n, active, done }) {
  return (
    <div className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold shrink-0 transition-all
      ${done  ? 'bg-emerald-500 text-white'
      : active ? 'text-white'   : 'bg-slate-200 text-slate-400'}`}
      style={active && !done ? { background: 'linear-gradient(135deg,#6366F1,#4F46E5)' } : {}}>
      {done ? <Check size={14} /> : n}
    </div>
  )
}

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: '2-digit' })
}

const PROBLEM_TYPES = [
  { value: 'classification', label: 'Classification',  desc: 'Predict discrete class labels'   },
  { value: 'regression',     label: 'Regression',       desc: 'Predict continuous numeric values'},
  { value: 'clustering',     label: 'Clustering',       desc: 'Discover groups in unlabelled data'},
  { value: 'not_sure',       label: 'Not Sure',         desc: 'Let the system recommend'         },
]

/* ─── Tab: New Pipeline ─────────────────────────────────────────────────── */
function NewPipelineTab() {
  const [datasets,     setDatasets]     = useState([])
  const [step,         setStep]         = useState(1)
  const [datasetId,    setDatasetId]    = useState('')
  const [problemType,  setProblemType]  = useState('')
  const [candidates,   setCandidates]   = useState([])
  const [meta,         setMeta]         = useState(null)
  const [selected,     setSelected]     = useState(null)
  const [pipelineName, setPipelineName] = useState('')
  const [force,        setForce]        = useState(false)
  const [generating,   setGenerating]   = useState(false)
  const [applying,     setApplying]     = useState(false)
  const [genError,     setGenError]     = useState('')
  const [applyResult,  setApplyResult]  = useState(null)

  useEffect(() => {
    datasetsAPI.list().then(r => setDatasets(r.data.datasets || [])).catch(() => {})
  }, [])

  const handleGenerate = async () => {
    if (!datasetId || !problemType) { setGenError('Select a dataset and problem type.'); return }
    setGenerating(true); setGenError(''); setCandidates([]); setMeta(null); setSelected(null)
    try {
      const r = await preprocessAPI.generate({ dataset_id: parseInt(datasetId), problem_type: problemType })
      setCandidates(r.data.candidates || [])
      setMeta(r.data.meta)
      setStep(2)
    } catch (err) {
      setGenError(err.response?.data?.error || 'Failed to generate pipeline.')
    } finally {
      setGenerating(false)
    }
  }

  const handleApply = async () => {
    if (!selected) { setGenError('Select a candidate pipeline.'); return }
    if (!pipelineName.trim()) { setGenError('Enter a name for this preprocessed dataset.'); return }
    setApplying(true); setGenError('')
    try {
      const r = await preprocessAPI.apply({
        dataset_id: parseInt(datasetId),
        pipeline:   selected.pipeline,
        name:       pipelineName.trim(),
        force_recompute: force,
      })
      setApplyResult(r.data)
      setStep(3)
    } catch (err) {
      setGenError(err.response?.data?.error || 'Failed to apply pipeline.')
    } finally {
      setApplying(false)
    }
  }

  const reset = () => {
    setStep(1); setDatasetId(''); setProblemType(''); setCandidates([])
    setMeta(null); setSelected(null); setPipelineName(''); setApplyResult(null)
    setGenError(''); setForce(false)
  }

  const dsName = datasets.find(d => String(d.id) === String(datasetId))?.name || ''

  return (
    <div className="space-y-6">
      {/* Step indicators */}
      <div className="flex items-center gap-2">
        {['Configure', 'Select Pipeline', 'Result'].map((label, i) => (
          <div key={i} className="flex items-center gap-2">
            <div className="flex items-center gap-2">
              <StepCircle n={i+1} active={step === i+1} done={step > i+1} />
              <span className={`text-sm font-medium ${step === i+1 ? 'text-slate-900' : step > i+1 ? 'text-emerald-600' : 'text-slate-400'}`}>
                {label}
              </span>
            </div>
            {i < 2 && <div className={`flex-1 h-0.5 w-12 ${step > i+1 ? 'bg-emerald-400' : 'bg-slate-200'}`} />}
          </div>
        ))}
      </div>

      {genError && (
        <div className="flex items-center gap-2 bg-red-50 border border-red-200 rounded-lg px-4 py-3 text-sm text-red-600">
          <AlertCircle size={15} className="shrink-0" />{genError}
        </div>
      )}

      {/* STEP 1 */}
      {step === 1 && (
        <div className="bg-white rounded-xl border border-slate-200 p-6 space-y-5">
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">Dataset</label>
            <select value={datasetId} onChange={e => setDatasetId(e.target.value)}
                    className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-white text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all text-slate-800">
              <option value="">— Select a dataset —</option>
              {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">Problem Type</label>
            <div className="grid grid-cols-2 gap-2">
              {PROBLEM_TYPES.map(p => (
                <div key={p.value}
                     onClick={() => setProblemType(p.value)}
                     className={`candidate-card rounded-lg border-2 p-3 ${problemType === p.value ? 'selected' : 'border-slate-200'}`}>
                  <p className="text-sm font-semibold text-slate-800">{p.label}</p>
                  <p className="text-xs text-slate-500 mt-0.5">{p.desc}</p>
                </div>
              ))}
            </div>
          </div>

          <button onClick={handleGenerate} disabled={generating || !datasetId || !problemType}
                  className="w-full py-2.5 rounded-lg text-sm font-semibold text-white flex items-center justify-center gap-2 disabled:opacity-50 transition-all hover:opacity-90"
                  style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
            {generating ? <><Loader2 size={15} className="animate-spin-slow" />Analysing dataset…</> : <><Layers size={15} />Generate Pipeline Candidates</>}
          </button>
        </div>
      )}

      {/* STEP 2 */}
      {step === 2 && (
        <div className="space-y-4">
          {/* Meta summary */}
          {meta && (
            <div className="bg-indigo-50 border border-indigo-100 rounded-xl p-4">
              <p className="text-xs font-semibold text-indigo-700 uppercase tracking-wider mb-2">Dataset Analysis</p>
              <div className="grid grid-cols-4 gap-2 text-center">
                {[['Rows', meta.rows?.toLocaleString()], ['Cols', meta.cols],
                  ['Numeric', meta.num_cols], ['Categorical', meta.cat_cols]].map(([l,v]) => (
                  <div key={l} className="bg-white rounded-lg py-2">
                    <p className="font-bold text-slate-900 text-sm">{v ?? '—'}</p>
                    <p className="text-xs text-slate-500">{l}</p>
                  </div>
                ))}
              </div>
              {meta.target_hint && (
                <p className="text-xs text-indigo-700 mt-2">
                  💡 Suggested target: <span className="font-semibold">{meta.target_hint}</span>
                </p>
              )}
            </div>
          )}

          {/* Candidates */}
          <p className="text-sm font-semibold text-slate-700">Choose a pipeline candidate:</p>
          <div className="space-y-3">
            {candidates.map((c, i) => (
              <div key={i}
                   onClick={() => setSelected(c)}
                   className={`candidate-card rounded-xl border-2 p-4 ${selected?.candidate_id === c.candidate_id ? 'selected' : 'border-slate-200 bg-white'}`}>
                <div className="flex items-start justify-between mb-2">
                  <div>
                    <p className="text-sm font-bold text-slate-900">{c.name || c.candidate_id}</p>
                    <p className="text-xs text-slate-500 mt-0.5">{c.summary}</p>
                  </div>
                  <div className="flex items-center gap-1 shrink-0 ml-3">
                    {selected?.candidate_id === c.candidate_id && (
                      <span className="flex items-center gap-1 text-xs font-semibold text-primary-600 bg-primary-50 px-2 py-0.5 rounded-full">
                        <Check size={11} />Selected
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {c.pipeline?.map((step, si) => (
                    <span key={si} className="px-2 py-0.5 bg-slate-100 text-slate-600 rounded text-xs font-medium">
                      {si+1}. {step.step_name}
                    </span>
                  ))}
                </div>
              </div>
            ))}
          </div>

          {/* Name + options */}
          {selected && (
            <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-3">
              <div>
                <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1.5">
                  Name for this preprocessed dataset
                </label>
                <input value={pipelineName} onChange={e => setPipelineName(e.target.value)}
                       placeholder="e.g. customer_clf_A"
                       className="w-full px-4 py-2.5 rounded-lg border border-slate-200 text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all" />
              </div>
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={force} onChange={e => setForce(e.target.checked)}
                       className="w-4 h-4 rounded text-primary-600" />
                <span className="text-xs text-slate-600">Force recompute (ignore cache)</span>
              </label>
            </div>
          )}

          <div className="flex gap-3">
            <button onClick={() => setStep(1)}
                    className="px-4 py-2.5 text-sm font-medium text-slate-600 rounded-lg border border-slate-200 hover:bg-slate-50">
              ← Back
            </button>
            <button onClick={handleApply} disabled={applying || !selected || !pipelineName.trim()}
                    className="flex-1 py-2.5 rounded-lg text-sm font-semibold text-white flex items-center justify-center gap-2 disabled:opacity-50 transition-all hover:opacity-90"
                    style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
              {applying ? <><Loader2 size={15} className="animate-spin-slow" />Applying pipeline…</> : <>Apply Pipeline →</>}
            </button>
          </div>
        </div>
      )}

      {/* STEP 3 — Result */}
      {step === 3 && applyResult && (
        <div className="space-y-4">
          <div className={`rounded-xl border p-5 ${applyResult.cached ? 'border-amber-200 bg-amber-50' : 'border-emerald-200 bg-emerald-50'}`}>
            <div className="flex items-center gap-2 mb-3">
              <CheckCircle2 size={20} className={applyResult.cached ? 'text-amber-600' : 'text-emerald-600'} />
              <p className="font-semibold text-slate-800">
                {applyResult.cached ? 'Cache Hit — Returned Existing Result' : 'Pipeline Applied Successfully'}
              </p>
            </div>
            {applyResult.cached && (
              <p className="text-xs text-amber-700 mb-3">{applyResult.message}</p>
            )}
            <div className="grid grid-cols-2 gap-3">
              {[
                ['Preprocessed ID', `#${applyResult.preprocessed_id}`],
                ['Name', applyResult.name],
                ['Rows In',  applyResult.rows_in?.toLocaleString()],
                ['Rows Out', applyResult.rows_out?.toLocaleString()],
                ['Cols In',  applyResult.cols_in],
                ['Cols Out', applyResult.cols_out],
              ].map(([l,v]) => (
                <div key={l} className="bg-white rounded-lg p-2.5">
                  <p className="text-xs text-slate-500">{l}</p>
                  <p className="text-sm font-semibold text-slate-800 mt-0.5">{v ?? '—'}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="flex gap-3">
            <button onClick={reset}
                    className="flex-1 py-2.5 rounded-lg text-sm font-semibold text-white flex items-center justify-center gap-2 hover:opacity-90"
                    style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
              <RefreshCw size={14} /> Apply Another Pipeline
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

/* ─── Tab: My Results ───────────────────────────────────────────────────── */
function MyResultsTab() {
  const [items,       setItems]      = useState([])
  const [loading,     setLoading]    = useState(true)
  const [previewOpen, setPreviewOpen]= useState(false)
  const [logOpen,     setLogOpen]    = useState(false)
  const [deleteOpen,  setDeleteOpen] = useState(false)
  const [selected,    setSelected]   = useState(null)
  const [preview,     setPreview]    = useState(null)
  const [previewLoad, setPreviewLoad]= useState(false)
  const [deleting,    setDeleting]   = useState(false)

  const load = () => {
    setLoading(true)
    preprocessAPI.listResults()
      .then(r => setItems(r.data.items || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const openPreview = async (item) => {
    setSelected(item); setPreviewOpen(true); setPreview(null); setPreviewLoad(true)
    try {
      const r = await preprocessAPI.previewResult(item.id, 15)
      setPreview(r.data)
    } catch { setPreview({ error: 'Failed to load preview.' }) }
    finally { setPreviewLoad(false) }
  }

  const handleDelete = async () => {
    if (!selected) return
    setDeleting(true)
    try {
      await preprocessAPI.deleteResult(selected.id)
      setItems(x => x.filter(i => i.id !== selected.id))
      setDeleteOpen(false)
    } catch {} finally { setDeleting(false) }
  }

  const downloadCSV = (item) => {
    const t = localStorage.getItem('ml_token')
    fetch(`http://localhost:5000/preprocessed/${item.id}/download`, {
      headers: { Authorization: `Bearer ${t}` }
    }).then(r => r.blob()).then(b => {
      const a = document.createElement('a'); a.href = URL.createObjectURL(b)
      a.download = `${item.name}.csv`; a.click()
    })
  }

  return (
    <div>
      {loading ? (
        <div className="flex justify-center py-16"><Loader2 size={24} className="text-primary-500 animate-spin-slow" /></div>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center py-16 gap-3 text-slate-400">
          <FileOutput size={36} className="text-slate-200" />
          <p className="text-sm">No preprocessed datasets yet. Apply a pipeline first.</p>
        </div>
      ) : (
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50">
                  {['Name','Source Dataset','Rows In→Out','Cols In→Out','Created','Actions'].map(h => (
                    <th key={h} className="px-5 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-50">
                {items.map(item => (
                  <tr key={item.id} className="table-row-hover">
                    <td className="px-5 py-3.5">
                      <p className="font-medium text-slate-800">{item.name}</p>
                      <p className="text-xs text-slate-400 font-mono mt-0.5">id: {item.id}</p>
                    </td>
                    <td className="px-5 py-3.5 text-slate-500 text-xs">dataset #{item.dataset_id}</td>
                    <td className="px-5 py-3.5">
                      <span className="text-slate-800 font-medium">{item.rows_in?.toLocaleString()}</span>
                      <span className="text-slate-400 mx-1">→</span>
                      <span className="text-emerald-700 font-medium">{item.rows_out?.toLocaleString()}</span>
                    </td>
                    <td className="px-5 py-3.5">
                      <span className="text-slate-800 font-medium">{item.cols_in}</span>
                      <span className="text-slate-400 mx-1">→</span>
                      <span className="text-emerald-700 font-medium">{item.cols_out}</span>
                    </td>
                    <td className="px-5 py-3.5 text-slate-400 text-xs">{fmt(item.created_at)}</td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-1.5">
                        <button onClick={() => openPreview(item)} title="Preview"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-primary-600 hover:bg-primary-50 transition-colors">
                          <Eye size={15} />
                        </button>
                        <button onClick={() => { setSelected(item); setLogOpen(true) }} title="View Log"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-amber-600 hover:bg-amber-50 transition-colors">
                          <Info size={15} />
                        </button>
                        <button onClick={() => downloadCSV(item)} title="Download"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 transition-colors">
                          <Download size={15} />
                        </button>
                        <button onClick={() => { setSelected(item); setDeleteOpen(true) }} title="Delete"
                                className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition-colors">
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Preview modal */}
      <Modal open={previewOpen} onClose={() => setPreviewOpen(false)} title={`Preview: ${selected?.name}`} width="max-w-5xl">
        {previewLoad ? <div className="flex justify-center py-8"><Loader2 size={22} className="text-primary-500 animate-spin-slow" /></div>
        : preview?.error ? <p className="text-red-500 text-sm">{preview.error}</p>
        : preview ? (
          <div className="overflow-x-auto">
            <table className="w-full text-xs border-collapse">
              <thead>
                <tr className="bg-slate-50">
                  {preview.columns?.map(c => (
                    <th key={c} className="px-3 py-2 text-left text-slate-600 font-semibold border border-slate-200 whitespace-nowrap">{c}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.data?.map((row, i) => (
                  <tr key={i} className={i % 2 === 0 ? 'bg-white' : 'bg-slate-50'}>
                    {row.map((cell, j) => (
                      <td key={j} className="px-3 py-1.5 border border-slate-100 text-slate-700 whitespace-nowrap">
                        {cell === null ? <span className="text-slate-300">null</span> : String(cell)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-xs text-slate-400 mt-2">Showing {preview.rows} rows × {preview.columns?.length} columns</p>
          </div>
        ) : null}
      </Modal>

      {/* Log Modal */}
      <Modal open={logOpen} onClose={() => setLogOpen(false)} title={`Preprocessing Log: ${selected?.name}`} width="max-w-2xl">
        {selected && (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              {[
                ['Rows In', selected.rows_in], ['Rows Out', selected.rows_out],
                ['Cols In', selected.cols_in], ['Cols Out', selected.cols_out],
              ].map(([l,v]) => (
                <div key={l} className="bg-slate-50 rounded-lg p-3">
                  <p className="text-xs text-slate-500">{l}</p>
                  <p className="text-base font-bold text-slate-800">{v ?? '—'}</p>
                </div>
              ))}
            </div>
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Pipeline Steps</p>
              <pre className="bg-slate-900 text-emerald-400 text-xs rounded-lg p-4 overflow-auto max-h-64">
                {JSON.stringify(JSON.parse(selected.pipeline_json || '[]'), null, 2)}
              </pre>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete modal */}
      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete Preprocessed Dataset">
        <div className="flex items-start gap-3 mb-5">
          <div className="w-10 h-10 rounded-full bg-red-100 flex items-center justify-center shrink-0">
            <Trash2 size={18} className="text-red-600" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-800">Delete <span className="font-bold">{selected?.name}</span>?</p>
            <p className="text-xs text-red-500 mt-2">This will delete the CSV file and all references. Experiments using this dataset may be affected.</p>
          </div>
        </div>
        <div className="flex justify-end gap-2">
          <button onClick={() => setDeleteOpen(false)} className="px-4 py-2 text-sm text-slate-600 rounded-lg hover:bg-slate-100">Cancel</button>
          <button onClick={handleDelete} disabled={deleting}
                  className="flex items-center gap-2 px-4 py-2 text-sm font-semibold text-white bg-red-500 hover:bg-red-600 rounded-lg disabled:opacity-60">
            {deleting && <Loader2 size={14} className="animate-spin-slow" />}
            {deleting ? 'Deleting…' : 'Delete'}
          </button>
        </div>
      </Modal>
    </div>
  )
}

/* ─── Main page ─────────────────────────────────────────────────────────── */
export default function Preprocessing() {
  const [tab, setTab] = useState('new')

  return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Preprocessing" subtitle="Build and apply preprocessing pipelines" />
      <main className="flex-1 p-6 animate-fade-in">

        {/* Tabs */}
        <div className="flex gap-1 bg-white rounded-xl border border-slate-200 p-1 mb-6 w-fit">
          {[['new', 'New Pipeline'], ['results', 'My Results']].map(([k, label]) => (
            <button key={k} onClick={() => setTab(k)}
                    className={`px-4 py-2 rounded-lg text-sm font-semibold transition-all
                      ${tab === k ? 'text-white shadow-sm' : 'text-slate-500 hover:text-slate-700'}`}
                    style={tab === k ? { background: 'linear-gradient(135deg,#6366F1,#4F46E5)' } : {}}>
              {label}
            </button>
          ))}
        </div>

        {tab === 'new'     && <NewPipelineTab />}
        {tab === 'results' && <MyResultsTab />}
      </main>
    </div>
  )
}

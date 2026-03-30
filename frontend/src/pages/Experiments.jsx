import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Plus, FlaskConical, ChevronRight, Loader2, X,
  AlertCircle, CheckCircle2, Clock, Zap, Trash2,
} from 'lucide-react'
import { experimentsAPI, datasetsAPI, preprocessAPI } from '../api/client'
import Topbar from '../components/Topbar'

function StatusBadge({ status }) {
  const cfg = {
    completed: 'bg-emerald-100 text-emerald-700',
    running:   'bg-blue-100 text-blue-700',
    failed:    'bg-red-100 text-red-700',
    created:   'bg-slate-100 text-slate-600',
  }
  return (
    <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${cfg[status] || cfg.created}`}>
      {status}
    </span>
  )
}

function Modal({ open, onClose, children, title, width = 'max-w-2xl' }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4" style={{ background: 'rgba(0,0,0,0.55)' }}>
      <div className={`bg-white rounded-2xl shadow-2xl w-full ${width} animate-fade-in max-h-[90vh] flex flex-col`}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100 shrink-0">
          <h3 className="text-base font-semibold text-slate-800">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600"><X size={18} /></button>
        </div>
        <div className="px-6 py-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  )
}

const PROBLEM_TYPES = ['classification', 'regression', 'clustering']

const ALL_MODELS = {
  classification: ['LogisticRegression','KNN','SVM','DecisionTree','RandomForest','NaiveBayes','XGBoost'],
  regression:     ['LinearRegression','Ridge','Lasso','DecisionTreeRegressor','RandomForestRegressor','SVR','XGBoostRegressor'],
  clustering:     ['KMeans','DBSCAN','AgglomerativeClustering','GaussianMixture'],
}

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: '2-digit' })
}

function CreateExpModal({ open, onClose, onCreated }) {
  const [datasets,        setDatasets]      = useState([])
  const [preprocessed,    setPreprocessed]  = useState([])
  const [availableModels, setAvailModels]   = useState([])
  const [sourceType,      setSourceType]    = useState('preprocessed')
  const [form, setForm] = useState({
    name: '', problem_type: 'classification', target_column: '',
    train_size: 0.8, random_state: 42, shuffle: true, stratify: false,
    dataset_id: '', preprocessed_id: '',
  })
  const [selectedModels, setSelectedModels] = useState([])
  const [saving,  setSaving]  = useState(false)
  const [error,   setError]   = useState('')

  useEffect(() => {
    if (!open) return
    datasetsAPI.list().then(r => setDatasets(r.data.datasets || [])).catch(() => {})
    preprocessAPI.listResults().then(r => setPreprocessed(r.data.items || [])).catch(() => {})
  }, [open])

  useEffect(() => {
    if (!form.problem_type) return
    experimentsAPI.availableModels(form.problem_type)
      .then(r => {
        const models = (r.data.models || []).map(m => m.model_name)
        setAvailModels(models)
        setSelectedModels([])
      })
      .catch(() => setAvailModels(ALL_MODELS[form.problem_type] || []))
  }, [form.problem_type])

  const toggleModel = (m) =>
    setSelectedModels(s => s.includes(m) ? s.filter(x => x !== m) : [...s, m])

  const handleSubmit = async () => {
    setError('')
    if (!form.name.trim()) { setError('Name is required.'); return }
    if (!form.problem_type) { setError('Problem type is required.'); return }
    if (form.problem_type !== 'clustering' && !form.target_column.trim()) {
      setError('Target column is required for classification/regression.'); return
    }
    if (selectedModels.length === 0) { setError('Select at least one model.'); return }
    if (sourceType === 'preprocessed' && !form.preprocessed_id) {
      setError('Select a preprocessed dataset.'); return
    }
    if (sourceType === 'dataset' && !form.dataset_id) {
      setError('Select a dataset.'); return
    }

    setSaving(true)
    try {
      const body = {
        name:            form.name.trim(),
        problem_type:    form.problem_type,
        target_column:   form.problem_type === 'clustering' ? undefined : form.target_column.trim(),
        train_size:      parseFloat(form.train_size),
        random_state:    parseInt(form.random_state),
        shuffle:         form.shuffle,
        stratify:        form.stratify,
        selected_models: selectedModels,
      }
      if (sourceType === 'preprocessed') body.preprocessed_id = parseInt(form.preprocessed_id)
      else body.dataset_id = parseInt(form.dataset_id)

      const r = await experimentsAPI.create(body)
      onCreated(r.data.experiment)
      onClose()
    } catch (err) {
      const e = err.response?.data
      setError(Array.isArray(e?.error) ? e.error.join(' ') : (e?.error || 'Failed to create experiment.'))
    } finally {
      setSaving(false)
    }
  }

  const set = (k, v) => setForm(f => ({ ...f, [k]: v }))

  return (
    <Modal open={open} onClose={onClose} title="Create New Experiment" width="max-w-2xl">
      <div className="space-y-5">

        {error && (
          <div className="flex items-center gap-2 bg-red-50 border border-red-200 rounded-lg px-4 py-3 text-sm text-red-600">
            <AlertCircle size={15} className="shrink-0" />{error}
          </div>
        )}

        {/* Name */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1.5">Experiment Name</label>
          <input value={form.name} onChange={e => set('name', e.target.value)}
                 placeholder="e.g. Customer Churn v1"
                 className="w-full px-4 py-2.5 rounded-lg border border-slate-200 text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all" />
        </div>

        {/* Source type */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">Data Source</label>
          <div className="flex gap-2">
            {[['preprocessed','Preprocessed Dataset'],['dataset','Raw Dataset']].map(([k,l]) => (
              <button key={k} onClick={() => setSourceType(k)}
                      className={`flex-1 py-2.5 rounded-lg text-sm font-semibold border-2 transition-all
                        ${sourceType === k ? 'border-primary-500 bg-primary-50 text-primary-700' : 'border-slate-200 text-slate-500 hover:border-slate-300'}`}>
                {l}
              </button>
            ))}
          </div>
        </div>

        {/* Dataset picker */}
        {sourceType === 'preprocessed' ? (
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1.5">Preprocessed Dataset</label>
            <select value={form.preprocessed_id} onChange={e => set('preprocessed_id', e.target.value)}
                    className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-white text-sm focus:border-primary-500 transition-all">
              <option value="">— Select —</option>
              {preprocessed.map(p => <option key={p.id} value={p.id}>{p.name} (id:{p.id}, {p.cols_out} cols)</option>)}
            </select>
          </div>
        ) : (
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1.5">Raw Dataset</label>
            <select value={form.dataset_id} onChange={e => set('dataset_id', e.target.value)}
                    className="w-full px-4 py-2.5 rounded-lg border border-slate-200 bg-white text-sm focus:border-primary-500 transition-all">
              <option value="">— Select —</option>
              {datasets.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </div>
        )}

        {/* Problem type */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">Problem Type</label>
          <div className="grid grid-cols-3 gap-2">
            {PROBLEM_TYPES.map(pt => (
              <button key={pt} onClick={() => set('problem_type', pt)}
                      className={`py-2.5 rounded-lg text-sm font-semibold border-2 capitalize transition-all
                        ${form.problem_type === pt ? 'border-primary-500 bg-primary-50 text-primary-700' : 'border-slate-200 text-slate-500 hover:border-slate-300'}`}>
                {pt}
              </button>
            ))}
          </div>
        </div>

        {/* Target column */}
        {form.problem_type !== 'clustering' && (
          <div>
            <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-1.5">Target Column</label>
            <input value={form.target_column} onChange={e => set('target_column', e.target.value)}
                   placeholder="e.g. churn, price, label"
                   className="w-full px-4 py-2.5 rounded-lg border border-slate-200 text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all" />
          </div>
        )}

        {/* Models */}
        <div>
          <label className="block text-xs font-semibold text-slate-600 uppercase tracking-wider mb-2">
            Select Models ({selectedModels.length} selected)
          </label>
          <div className="grid grid-cols-2 gap-2">
            {availableModels.map(m => (
              <div key={m} onClick={() => toggleModel(m)}
                   className={`model-card rounded-lg border-2 px-3 py-2 flex items-center gap-2
                     ${selectedModels.includes(m) ? 'selected' : 'border-slate-200'}`}>
                <div className={`w-4 h-4 rounded flex items-center justify-center shrink-0 border-2 transition-all
                  ${selectedModels.includes(m) ? 'bg-primary-500 border-primary-500' : 'border-slate-300'}`}>
                  {selectedModels.includes(m) && <Check size={10} className="text-white" />}
                </div>
                <span className="text-xs font-medium text-slate-700">{m}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Advanced settings */}
        <details className="bg-slate-50 rounded-xl border border-slate-200">
          <summary className="px-4 py-3 text-xs font-semibold text-slate-600 uppercase tracking-wider cursor-pointer">
            Advanced Settings
          </summary>
          <div className="px-4 pb-4 space-y-3">
            <div>
              <label className="flex items-center justify-between text-xs font-medium text-slate-600 mb-1.5">
                <span>Train Size: {Math.round(form.train_size * 100)}%</span>
                <span className="text-slate-400">Test: {Math.round((1-form.train_size)*100)}%</span>
              </label>
              <input type="range" min="50" max="95" value={Math.round(form.train_size*100)}
                     onChange={e => set('train_size', e.target.value / 100)}
                     className="w-full accent-indigo-500" />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Random State</label>
              <input type="number" value={form.random_state} onChange={e => set('random_state', e.target.value)}
                     className="w-24 px-3 py-1.5 rounded-lg border border-slate-200 text-sm" />
            </div>
            <div className="flex gap-6">
              <label className="flex items-center gap-2 cursor-pointer">
                <input type="checkbox" checked={form.shuffle} onChange={e => set('shuffle', e.target.checked)}
                       className="w-4 h-4 rounded text-primary-600" />
                <span className="text-xs text-slate-600">Shuffle</span>
              </label>
              {form.problem_type === 'classification' && (
                <label className="flex items-center gap-2 cursor-pointer">
                  <input type="checkbox" checked={form.stratify} onChange={e => set('stratify', e.target.checked)}
                         className="w-4 h-4 rounded text-primary-600" />
                  <span className="text-xs text-slate-600">Stratify split</span>
                </label>
              )}
            </div>
          </div>
        </details>

        <div className="flex justify-end gap-3 pt-2">
          <button onClick={onClose}
                  className="px-4 py-2.5 text-sm font-medium text-slate-600 rounded-lg hover:bg-slate-100 transition-colors">
            Cancel
          </button>
          <button onClick={handleSubmit} disabled={saving}
                  className="flex items-center gap-2 px-5 py-2.5 text-sm font-semibold text-white rounded-lg disabled:opacity-50 transition-all hover:opacity-90"
                  style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
            {saving && <Loader2 size={14} className="animate-spin-slow" />}
            {saving ? 'Creating…' : 'Create Experiment'}
          </button>
        </div>
      </div>
    </Modal>
  )
}

function Check({ size, className }) {
  return (
    <svg xmlns="http://www.w3.org/2000/svg" width={size} height={size} viewBox="0 0 24 24"
         fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" className={className}>
      <polyline points="20 6 9 17 4 12" />
    </svg>
  )
}

export default function Experiments() {
  const navigate   = useNavigate()
  const [exps,    setExps]    = useState([])
  const [loading, setLoading] = useState(true)
  const [create,  setCreate]  = useState(false)
  const [deleting, setDeleting] = useState(null)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [selectedDel, setSelectedDel] = useState(null)

  const load = () => {
    setLoading(true)
    experimentsAPI.list()
      .then(r => setExps(r.data.experiments || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const handleCreated = (exp) => {
    setExps(e => [exp, ...e])
    navigate(`/experiments/${exp.id}`)
  }

  const handleDelete = async () => {
    if (!selectedDel) return
    setDeleting(selectedDel.id)
    try {
      await experimentsAPI.delete(selectedDel.id)
      setExps(e => e.filter(x => x.id !== selectedDel.id))
      setDeleteOpen(false)
    } catch {} finally { setDeleting(null) }
  }

  const ptColor = {
    classification: 'bg-indigo-50 text-indigo-700',
    regression:     'bg-amber-50 text-amber-700',
    clustering:     'bg-cyan-50 text-cyan-700',
  }

  return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Experiments" subtitle="Train and compare ML models" />

      <main className="flex-1 p-6 animate-fade-in">

        <div className="flex justify-end mb-5">
          <button onClick={() => setCreate(true)}
                  className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold text-white transition-all hover:opacity-90"
                  style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
            <Plus size={15} /> New Experiment
          </button>
        </div>

        {loading ? (
          <div className="flex justify-center py-16"><Loader2 size={24} className="text-primary-500 animate-spin-slow" /></div>
        ) : exps.length === 0 ? (
          <div className="flex flex-col items-center py-20 gap-3 text-slate-400">
            <FlaskConical size={44} className="text-slate-200" />
            <p className="text-sm">No experiments yet.</p>
            <button onClick={() => setCreate(true)}
                    className="mt-1 px-4 py-2 bg-primary-50 text-primary-600 rounded-lg text-sm font-medium hover:bg-primary-100">
              Create your first experiment
            </button>
          </div>
        ) : (
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50">
                    {['Name','Type','Source','Models','Status','Created','Actions'].map(h => (
                      <th key={h} className="px-5 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {exps.map(exp => (
                    <tr key={exp.id} className="table-row-hover cursor-pointer"
                        onClick={() => navigate(`/experiments/${exp.id}`)}>
                      <td className="px-5 py-3.5">
                        <p className="font-semibold text-slate-800">{exp.name}</p>
                        {exp.target_column && <p className="text-xs text-slate-400 mt-0.5">target: {exp.target_column}</p>}
                      </td>
                      <td className="px-5 py-3.5">
                        <span className={`px-2.5 py-0.5 rounded-full text-xs font-semibold capitalize ${ptColor[exp.problem_type] || 'bg-slate-100 text-slate-600'}`}>
                          {exp.problem_type}
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        <span className="text-xs text-slate-500 capitalize">
                          {exp.source_type === 'preprocessed'
                            ? `Pre #${exp.preprocessed_id}`
                            : `Dataset #${exp.dataset_id}`}
                        </span>
                      </td>
                      <td className="px-5 py-3.5">
                        <span className="text-xs font-medium text-slate-600">
                          {exp.selected_models?.length} model{exp.selected_models?.length !== 1 ? 's' : ''}
                        </span>
                      </td>
                      <td className="px-5 py-3.5"><StatusBadge status={exp.status} /></td>
                      <td className="px-5 py-3.5 text-xs text-slate-400">{fmt(exp.created_at)}</td>
                      <td className="px-5 py-3.5" onClick={e => e.stopPropagation()}>
                        <div className="flex items-center gap-1">
                          <button onClick={() => navigate(`/experiments/${exp.id}`)}
                                  className="p-1.5 rounded-lg text-slate-400 hover:text-primary-600 hover:bg-primary-50 transition-colors">
                            <ChevronRight size={15} />
                          </button>
                          <button onClick={() => { setSelectedDel(exp); setDeleteOpen(true) }}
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
      </main>

      <CreateExpModal open={create} onClose={() => setCreate(false)} onCreated={handleCreated} />

      {/* Delete confirm */}
      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete Experiment" width="max-w-md">
        <div className="flex items-start gap-3 mb-5">
          <div className="w-10 h-10 rounded-full bg-red-100 flex items-center justify-center shrink-0">
            <Trash2 size={18} className="text-red-600" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-800">Delete <span className="font-bold">{selectedDel?.name}</span>?</p>
            <p className="text-xs text-red-500 mt-2">All results and saved model files (.pkl) will be permanently deleted.</p>
          </div>
        </div>
        <div className="flex justify-end gap-2">
          <button onClick={() => setDeleteOpen(false)} className="px-4 py-2 text-sm text-slate-600 rounded-lg hover:bg-slate-100">Cancel</button>
          <button onClick={handleDelete} disabled={!!deleting}
                  className="flex items-center gap-2 px-4 py-2 text-sm font-semibold text-white bg-red-500 hover:bg-red-600 rounded-lg disabled:opacity-60">
            {deleting && <Loader2 size={14} className="animate-spin-slow" />}
            Delete
          </button>
        </div>
      </Modal>
    </div>
  )
}

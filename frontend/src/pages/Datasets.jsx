import { useEffect, useState, useRef } from 'react'
import {
  Upload, Database, Trash2, Eye, Download, X, AlertCircle,
  CheckCircle2, Loader2, FileSpreadsheet, FileText, Search,
  Info,
} from 'lucide-react'
import { datasetsAPI } from '../api/client'
import Topbar from '../components/Topbar'

function Badge({ children, color = 'slate' }) {
  const map = {
    slate:   'bg-slate-100 text-slate-600',
    indigo:  'bg-indigo-50 text-indigo-700',
    emerald: 'bg-emerald-50 text-emerald-700',
    red:     'bg-red-50 text-red-600',
  }
  return <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${map[color]}`}>{children}</span>
}

function Modal({ open, onClose, children, title, width = 'max-w-lg' }) {
  if (!open) return null
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4"
         style={{ background: 'rgba(0,0,0,0.5)' }}>
      <div className={`bg-white rounded-2xl shadow-2xl w-full ${width} animate-fade-in`}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-slate-100">
          <h3 className="text-base font-semibold text-slate-800">{title}</h3>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-600">
            <X size={18} />
          </button>
        </div>
        <div className="px-6 py-5">{children}</div>
      </div>
    </div>
  )
}

function FileIcon({ name }) {
  const ext = name?.split('.').pop()?.toLowerCase()
  if (ext === 'csv') return <FileText size={16} className="text-emerald-600" />
  return <FileSpreadsheet size={16} className="text-blue-600" />
}

function fmt(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: '2-digit' })
}

export default function Datasets() {
  const [datasets, setDatasets] = useState([])
  const [loading,  setLoading]  = useState(true)
  const [search,   setSearch]   = useState('')

  const [uploadOpen,  setUploadOpen]  = useState(false)
  const [detailOpen,  setDetailOpen]  = useState(false)
  const [deleteOpen,  setDeleteOpen]  = useState(false)
  const [selected,    setSelected]    = useState(null)
  const [detail,      setDetail]      = useState(null)
  const [detailLoad,  setDetailLoad]  = useState(false)

  const [uploadFile,  setUploadFile]  = useState(null)
  const [uploading,   setUploading]   = useState(false)
  const [uploadMsg,   setUploadMsg]   = useState({ type: '', text: '' })
  const [deleting,    setDeleting]    = useState(false)
  const [dragOver,    setDragOver]    = useState(false)
  const fileRef = useRef()

  const load = () => {
    setLoading(true)
    datasetsAPI.list()
      .then(r => setDatasets(r.data.datasets || []))
      .catch(() => {})
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  const handleDrop = (e) => {
    e.preventDefault(); setDragOver(false)
    const f = e.dataTransfer.files[0]
    if (f) setUploadFile(f)
  }

  const handleUpload = async () => {
    if (!uploadFile) { setUploadMsg({ type: 'error', text: 'Select a file first.' }); return }
    const ext = uploadFile.name.split('.').pop().toLowerCase()
    if (!['csv','xls','xlsx'].includes(ext)) {
      setUploadMsg({ type: 'error', text: 'Only .csv, .xls, .xlsx files allowed.' }); return
    }
    setUploading(true); setUploadMsg({ type: '', text: '' })
    const fd = new FormData()
    fd.append('file', uploadFile)
    try {
      const r = await datasetsAPI.upload(fd)
      setUploadMsg({ type: 'success', text: r.data.msg || 'File uploaded successfully!' })
      setUploadFile(null)
      load()
    } catch (err) {
      setUploadMsg({ type: 'error', text: err.response?.data?.error || 'Upload failed.' })
    } finally {
      setUploading(false)
    }
  }

  const openDetail = async (ds) => {
    setSelected(ds); setDetailOpen(true); setDetail(null); setDetailLoad(true)
    try {
      const r = await datasetsAPI.meta(ds.id)
      setDetail(r.data)
    } catch { setDetail({ error: 'Failed to load metadata.' }) }
    finally { setDetailLoad(false) }
  }

  const handleDelete = async () => {
    if (!selected) return
    setDeleting(true)
    try {
      await datasetsAPI.delete(selected.id)
      setDatasets(d => d.filter(x => x.id !== selected.id))
      setDeleteOpen(false)
    } catch { }
    finally { setDeleting(false) }
  }

  const filtered = datasets.filter(d =>
    d.name.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Datasets" subtitle="Manage your raw data uploads" />

      <main className="flex-1 p-6 animate-fade-in">

        {/* Header row */}
        <div className="flex flex-col sm:flex-row gap-3 mb-5">
          <div className="relative flex-1">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input value={search} onChange={e => setSearch(e.target.value)}
                   placeholder="Search datasets…"
                   className="w-full pl-9 pr-4 py-2.5 rounded-lg border border-slate-200 bg-white text-sm focus:border-primary-500 focus:ring-2 focus:ring-primary-100 transition-all" />
          </div>
          <button onClick={() => { setUploadOpen(true); setUploadMsg({ type:'', text:'' }); setUploadFile(null) }}
                  className="flex items-center gap-2 px-4 py-2.5 rounded-lg text-sm font-semibold text-white transition-all hover:opacity-90"
                  style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
            <Upload size={15} /> Upload Dataset
          </button>
        </div>

        {/* Table */}
        <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">
          {loading ? (
            <div className="flex justify-center py-16">
              <Loader2 size={24} className="text-primary-500 animate-spin-slow" />
            </div>
          ) : filtered.length === 0 ? (
            <div className="flex flex-col items-center py-16 text-slate-400 gap-3">
              <Database size={36} className="text-slate-200" />
              <p className="text-sm">{search ? 'No datasets match your search.' : 'No datasets yet. Upload one to get started.'}</p>
              {!search && (
                <button onClick={() => setUploadOpen(true)}
                        className="mt-1 px-4 py-2 bg-primary-50 text-primary-600 rounded-lg text-sm font-medium hover:bg-primary-100 transition-colors">
                  Upload Dataset
                </button>
              )}
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-100 bg-slate-50">
                    {['Name','File Hash','Uploaded At','Actions'].map(h => (
                      <th key={h} className="px-5 py-3 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-50">
                  {filtered.map(ds => (
                    <tr key={ds.id} className="table-row-hover">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-2.5">
                          <FileIcon name={ds.name} />
                          <span className="font-medium text-slate-800 truncate max-w-xs">{ds.name}</span>
                        </div>
                      </td>
                      <td className="px-5 py-3.5">
                        <span className="font-mono text-xs text-slate-400 bg-slate-50 px-2 py-0.5 rounded">
                          {ds.file_hash?.slice(0,16)}…
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-slate-500 text-xs">{fmt(ds.uploaded_at)}</td>
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-1.5">
                          <button onClick={() => openDetail(ds)}
                                  className="p-1.5 rounded-lg text-slate-400 hover:text-primary-600 hover:bg-primary-50 transition-colors" title="View metadata">
                            <Eye size={15} />
                          </button>
                          <a href={datasetsAPI.download(ds.id) + `?token=${localStorage.getItem('ml_token')}`}
                             onClick={e => {
                               e.preventDefault()
                               const t = localStorage.getItem('ml_token')
                               fetch(`http://localhost:5000/datasets/${ds.id}/download`, { headers: { Authorization: `Bearer ${t}` } })
                                 .then(r => r.blob()).then(b => {
                                   const a = document.createElement('a'); a.href = URL.createObjectURL(b)
                                   a.download = ds.name; a.click()
                                 })
                             }}
                             className="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 transition-colors" title="Download">
                            <Download size={15} />
                          </a>
                          <button onClick={() => { setSelected(ds); setDeleteOpen(true) }}
                                  className="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition-colors" title="Delete">
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="px-5 py-3 border-t border-slate-50 text-xs text-slate-400">
                Showing {filtered.length} of {datasets.length} datasets
              </div>
            </div>
          )}
        </div>
      </main>

      {/* Upload Modal */}
      <Modal open={uploadOpen} onClose={() => setUploadOpen(false)} title="Upload Dataset">
        <div
          onDragOver={e => { e.preventDefault(); setDragOver(true) }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          onClick={() => fileRef.current?.click()}
          className={`border-2 border-dashed rounded-xl p-8 text-center cursor-pointer transition-all
            ${dragOver ? 'border-primary-500 bg-primary-50' : 'border-slate-200 hover:border-primary-300 hover:bg-slate-50'}`}
        >
          <input ref={fileRef} type="file" accept=".csv,.xls,.xlsx" className="hidden"
                 onChange={e => setUploadFile(e.target.files[0])} />
          <Upload size={28} className={`mx-auto mb-3 ${dragOver ? 'text-primary-500' : 'text-slate-300'}`} />
          {uploadFile ? (
            <div>
              <p className="font-semibold text-slate-800 text-sm">{uploadFile.name}</p>
              <p className="text-slate-400 text-xs mt-1">{(uploadFile.size / 1024).toFixed(1)} KB</p>
            </div>
          ) : (
            <div>
              <p className="text-slate-600 text-sm font-medium">Drop file here or <span className="text-primary-600">browse</span></p>
              <p className="text-slate-400 text-xs mt-1">Supports .csv, .xls, .xlsx — max 50 MB</p>
            </div>
          )}
        </div>

        {uploadMsg.text && (
          <div className={`mt-3 flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm
            ${uploadMsg.type === 'success' ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-600'}`}>
            {uploadMsg.type === 'success' ? <CheckCircle2 size={15} /> : <AlertCircle size={15} />}
            {uploadMsg.text}
          </div>
        )}

        <div className="flex justify-end gap-2 mt-5">
          <button onClick={() => setUploadOpen(false)}
                  className="px-4 py-2 text-sm font-medium text-slate-600 rounded-lg hover:bg-slate-100 transition-colors">
            Cancel
          </button>
          <button onClick={handleUpload} disabled={uploading || !uploadFile}
                  className="flex items-center gap-2 px-4 py-2 text-sm font-semibold text-white rounded-lg transition-all disabled:opacity-50"
                  style={{ background: 'linear-gradient(135deg,#6366F1,#4F46E5)' }}>
            {uploading && <Loader2 size={14} className="animate-spin-slow" />}
            {uploading ? 'Uploading…' : 'Upload'}
          </button>
        </div>
      </Modal>

      {/* Detail Modal */}
      <Modal open={detailOpen} onClose={() => setDetailOpen(false)} title={`Dataset: ${selected?.name}`} width="max-w-2xl">
        {detailLoad ? (
          <div className="flex justify-center py-8">
            <Loader2 size={22} className="text-primary-500 animate-spin-slow" />
          </div>
        ) : detail?.error ? (
          <p className="text-red-500 text-sm">{detail.error}</p>
        ) : detail?.meta ? (
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              {[
                { label: 'Rows', value: detail.meta.rows?.toLocaleString() },
                { label: 'Columns', value: detail.meta.cols },
                { label: 'Numeric Cols', value: detail.meta.numeric_columns?.length },
              ].map(({ label, value }) => (
                <div key={label} className="bg-slate-50 rounded-lg p-3 text-center">
                  <p className="text-lg font-bold text-slate-900">{value ?? '—'}</p>
                  <p className="text-xs text-slate-500">{label}</p>
                </div>
              ))}
            </div>
            <div>
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">Columns</p>
              <div className="flex flex-wrap gap-1.5 max-h-32 overflow-y-auto">
                {[...(detail.meta.numeric_columns||[]), ...(detail.meta.categorical_columns||[])].map(c => (
                  <span key={c} className="px-2 py-0.5 bg-slate-100 text-slate-600 rounded text-xs">{c}</span>
                ))}
              </div>
            </div>
            {detail.meta.target_hint && (
              <div className="bg-amber-50 border border-amber-100 rounded-lg p-3">
                <div className="flex items-center gap-2 mb-1">
                  <Info size={13} className="text-amber-600" />
                  <p className="text-xs font-semibold text-amber-700">Suggested Target Column</p>
                </div>
                <p className="text-sm font-medium text-amber-900">{detail.meta.target_hint}</p>
              </div>
            )}
            {detail.meta.id_candidates?.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider mb-2">ID Columns (will be dropped in preprocessing)</p>
                <div className="flex flex-wrap gap-1.5">
                  {detail.meta.id_candidates.map(c => (
                    <span key={c} className="px-2 py-0.5 bg-red-50 text-red-600 border border-red-100 rounded text-xs">{c}</span>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : null}
      </Modal>

      {/* Delete Confirm Modal */}
      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete Dataset">
        <div className="flex items-start gap-3 mb-5">
          <div className="w-10 h-10 rounded-full bg-red-100 flex items-center justify-center shrink-0">
            <Trash2 size={18} className="text-red-600" />
          </div>
          <div>
            <p className="text-sm font-medium text-slate-800">Are you sure you want to delete this dataset?</p>
            <p className="text-sm text-slate-500 mt-1 font-semibold">{selected?.name}</p>
            <p className="text-xs text-red-500 mt-2">This will permanently delete the file. Any preprocessed versions referencing this dataset may be affected.</p>
          </div>
        </div>
        <div className="flex justify-end gap-2">
          <button onClick={() => setDeleteOpen(false)}
                  className="px-4 py-2 text-sm font-medium text-slate-600 rounded-lg hover:bg-slate-100">
            Cancel
          </button>
          <button onClick={handleDelete} disabled={deleting}
                  className="flex items-center gap-2 px-4 py-2 text-sm font-semibold text-white bg-red-500 hover:bg-red-600 rounded-lg transition-colors disabled:opacity-60">
            {deleting && <Loader2 size={14} className="animate-spin-slow" />}
            {deleting ? 'Deleting…' : 'Delete'}
          </button>
        </div>
      </Modal>
    </div>
  )
}

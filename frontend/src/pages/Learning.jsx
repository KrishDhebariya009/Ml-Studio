/**
 * Learning.jsx — Explainable AI Hub
 * -----------------------------------
 * Flow:
 *   1. User selects a completed experiment (dropdown)
 *   2. User selects a model result within that experiment
 *   3. Five XAI tabs appear: Feature Importance | SHAP | LIME | What-If | Bias
 *
 * Supports deep-linking via ?exp_id=X&result_id=Y (set by ExperimentDetail)
 */
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  Loader2, Target, Layers, FlaskConical,
  Sliders, ShieldCheck, ChevronDown, AlertCircle, Sparkles,
} from 'lucide-react'
import Topbar from '../components/Topbar'
import { experimentsAPI, explainAPI } from '../api/client'
import FeatureImportanceChart from '../components/xai/FeatureImportanceChart'
import ShapExplainer          from '../components/xai/ShapExplainer'
import LimeExplainer          from '../components/xai/LimeExplainer'
import WhatIfAnalysis         from '../components/xai/WhatIfAnalysis'
import BiasDetection          from '../components/xai/BiasDetection'

// ─────────────────────────────────────────────────────────────────────────────
// Tab config
// ─────────────────────────────────────────────────────────────────────────────
const TABS = [
  { key: 'importance', label: 'Feature Importance', icon: Target,       color: '#6366F1', bg: '#EEF2FF', tag: 'Global XAI' },
  { key: 'shap',       label: 'SHAP',               icon: Layers,       color: '#06B6D4', bg: '#ECFEFF', tag: 'SHAP' },
  { key: 'lime',       label: 'LIME',               icon: FlaskConical, color: '#F59E0B', bg: '#FFFBEB', tag: 'LIME' },
  { key: 'whatif',     label: 'What-If',            icon: Sliders,      color: '#8B5CF6', bg: '#F5F3FF', tag: 'Interactive' },
  { key: 'bias',       label: 'Bias Detection',     icon: ShieldCheck,  color: '#EF4444', bg: '#FEF2F2', tag: 'Fairness' },
]

// ─────────────────────────────────────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────────────────────────────────────
function Select({ label, value, onChange, options, placeholder, disabled }) {
  return (
    <div className="flex flex-col gap-1">
      {label && <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider">{label}</label>}
      <div className="relative">
        <select
          value={value}
          onChange={e => onChange(e.target.value)}
          disabled={disabled}
          className="w-full appearance-none px-3 py-2.5 pr-8 rounded-xl border border-slate-200 bg-white
                     text-sm text-slate-700 font-medium focus:outline-none focus:ring-2
                     focus:ring-indigo-300 focus:border-indigo-400 disabled:opacity-50"
        >
          <option value="">{placeholder}</option>
          {options.map(o => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
        <ChevronDown size={14} className="absolute right-2.5 top-3 text-slate-400 pointer-events-none" />
      </div>
    </div>
  )
}

// ─────────────────────────────────────────────────────────────────────────────
// Main page
// ─────────────────────────────────────────────────────────────────────────────
export default function Learning() {
  const [searchParams]   = useSearchParams()

  // Experiment + result selection
  const [experiments,   setExperiments]   = useState([])
  const [expLoading,    setExpLoading]    = useState(true)
  const [selectedExpId, setSelectedExpId] = useState(searchParams.get('exp_id') || '')
  const [experiment,    setExperiment]    = useState(null)
  const [selectedResId, setSelectedResId] = useState(searchParams.get('result_id') || '')
  const [result,        setResult]        = useState(null)

  // XAI data
  const [tab,           setTab]           = useState('importance')
  const [importance,    setImportance]    = useState(null)
  const [impLoading,    setImpLoading]    = useState(false)
  const [featureInfo,   setFeatureInfo]   = useState(null)
  const [featLoading,   setFeatLoading]   = useState(false)
  const [xaiError,      setXaiError]      = useState('')

  // ── Load completed experiments ──────────────────────────────────────────────
  useEffect(() => {
    experimentsAPI.list()
      .then(r => {
        const completed = (r.data.experiments || []).filter(e => e.status === 'completed')
        setExperiments(completed)
        // Auto-select from URL param
        if (searchParams.get('exp_id')) {
          const found = completed.find(e => String(e.id) === searchParams.get('exp_id'))
          if (found) setExperiment(found)
        }
      })
      .catch(() => {})
      .finally(() => setExpLoading(false))
  }, [])

  // ── Load full experiment when selectedExpId changes ─────────────────────────
  useEffect(() => {
    if (!selectedExpId) { setExperiment(null); setResult(null); setSelectedResId(''); return }
    experimentsAPI.get(selectedExpId)
      .then(r => {
        setExperiment(r.data)
        setResult(null)
        // Auto-select result from URL param (only once)
        const urlResId = searchParams.get('result_id')
        if (urlResId) {
          const found = (r.data.results || []).find(res => String(res.id) === urlResId && res.status === 'completed')
          if (found) { setSelectedResId(urlResId); setResult(found) }
        }
      })
      .catch(() => {})
  }, [selectedExpId])

  // ── When result changes, load importance + feature info ─────────────────────
  useEffect(() => {
    if (!selectedResId || !experiment) return

    const res = (experiment.results || []).find(r => String(r.id) === selectedResId)
    setResult(res || null)

    if (!res || res.status !== 'completed') return

    setXaiError('')

    // Feature importance
    setImpLoading(true)
    explainAPI.importance(selectedResId)
      .then(r => setImportance(r.data.feature_importance))
      .catch(e => setXaiError(e.response?.data?.error || 'Failed to load feature importance.'))
      .finally(() => setImpLoading(false))

    // Feature info (for form)
    setFeatLoading(true)
    explainAPI.features(selectedResId)
      .then(r => setFeatureInfo(r.data))
      .catch(() => {})
      .finally(() => setFeatLoading(false))

  }, [selectedResId, experiment])

  // ── Derived values ───────────────────────────────────────────────────────────
  const experimentOptions = experiments.map(e => ({
    value: String(e.id),
    label: `${e.name} (${e.problem_type})`,
  }))

  const completedResults = (experiment?.results || []).filter(r => r.status === 'completed')

  const resultOptions = completedResults.map(r => ({
    value: String(r.id),
    label: r.model_name,
  }))

  const isClustering  = experiment?.problem_type === 'clustering'
  const showXAI       = !!result && result.status === 'completed'

  const activeTabs = TABS.filter(t =>
    isClustering ? t.key === 'importance' : true
  )

  // ── Render ───────────────────────────────────────────────────────────────────
  return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Explainability Hub" subtitle="Understand why your model makes every prediction" />

      <main className="flex-1 p-6 space-y-5 animate-fade-in">

        {/* Hero banner */}
        <div className="rounded-2xl overflow-hidden relative"
             style={{ background: 'linear-gradient(135deg,#1E1B4B 0%,#312E81 50%,#1E3A5F 100%)' }}>
          {[
            { size: 200, top: '-60px', right: '-40px',   opacity: 0.06 },
            { size: 120, top: '20px',  right: '120px',   opacity: 0.04 },
            { size: 300, bottom: '-100px', left: '-60px', opacity: 0.05 },
          ].map((c, i) => (
            <div key={i} className="absolute rounded-full bg-white"
                 style={{ width: c.size, height: c.size, top: c.top, right: c.right,
                          bottom: c.bottom, left: c.left, opacity: c.opacity }} />
          ))}
          <div className="relative px-8 py-8 flex flex-col lg:flex-row items-start lg:items-center gap-6">
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2">
                <div className="w-7 h-7 rounded-lg bg-white/10 flex items-center justify-center">
                  <Sparkles size={14} className="text-indigo-300" />
                </div>
                <span className="text-indigo-300 text-xs font-semibold tracking-wide uppercase">Explainable AI</span>
              </div>
              <h1 className="text-2xl font-bold text-white mb-2">Select a model to start exploring</h1>
              <p className="text-indigo-200 text-sm max-w-xl leading-relaxed">
                Feature Importance · SHAP · LIME · What-If Analysis · Bias Detection
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5 shrink-0">
              {TABS.map(t => (
                <span key={t.key}
                      className="px-2.5 py-1 rounded-full text-xs font-medium text-indigo-200
                                 border border-indigo-500/30"
                      style={{ background: 'rgba(99,102,241,0.15)' }}>
                  {t.tag}
                </span>
              ))}
            </div>
          </div>
        </div>

        {/* Selectors */}
        <div className="bg-white rounded-xl border border-slate-200 p-5">
          <div className="grid sm:grid-cols-2 gap-4">
            <Select
              label="Experiment"
              value={selectedExpId}
              onChange={v => { setSelectedExpId(v); setSelectedResId(''); setImportance(null); setFeatureInfo(null) }}
              options={experimentOptions}
              placeholder={expLoading ? 'Loading…' : '— Select a completed experiment —'}
              disabled={expLoading}
            />
            <Select
              label="Model"
              value={selectedResId}
              onChange={v => setSelectedResId(v)}
              options={resultOptions}
              placeholder={selectedExpId ? '— Select a model —' : '— Select experiment first —'}
              disabled={!selectedExpId || !experiment}
            />
          </div>

          {experiment && !completedResults.length && (
            <p className="mt-3 text-xs text-amber-600 flex items-center gap-1.5">
              <AlertCircle size={12} /> This experiment has no completed model results.
            </p>
          )}

          {isClustering && showXAI && (
            <p className="mt-3 text-xs text-cyan-600 bg-cyan-50 rounded-lg px-3 py-2">
              Clustering model detected. Only Feature Importance is available (SHAP / LIME / What-If require a supervised target).
            </p>
          )}
        </div>

        {/* XAI Panel */}
        {showXAI && (
          <div className="bg-white rounded-xl border border-slate-200 overflow-hidden">

            {/* Tab bar */}
            <div className="flex overflow-x-auto border-b border-slate-100 bg-slate-50">
              {activeTabs.map(t => {
                const Icon    = t.icon
                const isActive = tab === t.key
                return (
                  <button
                    key={t.key}
                    onClick={() => setTab(t.key)}
                    className={`flex items-center gap-1.5 px-5 py-3.5 text-xs font-semibold
                      whitespace-nowrap border-b-2 transition-all shrink-0
                      ${isActive
                        ? 'border-current'
                        : 'border-transparent text-slate-500 hover:text-slate-700 hover:bg-slate-100'}`}
                    style={isActive ? { color: t.color, borderColor: t.color } : {}}
                  >
                    <span className="w-5 h-5 rounded flex items-center justify-center shrink-0"
                          style={isActive ? { background: t.bg } : {}}>
                      <Icon size={12} style={isActive ? { color: t.color } : {}} />
                    </span>
                    {t.label}
                    <span className="hidden sm:inline px-1.5 py-0.5 rounded-full text-[10px] font-medium"
                          style={{ background: t.bg, color: t.color }}>
                      {t.tag}
                    </span>
                  </button>
                )
              })}
            </div>

            {/* Active tab heading */}
            <div className="px-6 pt-5 pb-1">
              {(() => {
                const t = activeTabs.find(t => t.key === tab)
                if (!t) return null
                return (
                  <div className="flex items-center gap-2 mb-1">
                    <div className="w-7 h-7 rounded-lg flex items-center justify-center"
                         style={{ background: t.bg }}>
                      <t.icon size={14} style={{ color: t.color }} />
                    </div>
                    <div>
                      <h2 className="text-sm font-bold text-slate-800">{t.label}</h2>
                      <p className="text-xs text-slate-400">
                        Model: <span className="font-semibold text-slate-600">{result.model_name}</span>
                        {' · '}{experiment.problem_type}
                        {' · '}Training time: {result.training_time?.toFixed(2)}s
                      </p>
                    </div>
                  </div>
                )
              })()}
            </div>

            {/* Tab content */}
            <div className="px-6 pb-6 pt-4">

              {xaiError && (
                <div className="flex items-start gap-2 bg-red-50 border border-red-100 rounded-lg
                                px-4 py-3 text-sm text-red-600 mb-4">
                  <AlertCircle size={14} className="shrink-0 mt-0.5" />{xaiError}
                </div>
              )}

              {/* Feature Importance */}
              {tab === 'importance' && (
                impLoading
                  ? <div className="flex justify-center py-12"><Loader2 size={22} className="text-indigo-500 animate-spin" /></div>
                  : <FeatureImportanceChart data={importance || result.feature_importance} />
              )}

              {/* SHAP */}
              {tab === 'shap' && (
                featLoading
                  ? <div className="flex justify-center py-12"><Loader2 size={22} className="text-cyan-500 animate-spin" /></div>
                  : <ShapExplainer
                      resultId={Number(selectedResId)}
                      featureNames={featureInfo?.feature_names || []}
                      featureStats={featureInfo?.feature_stats || {}}
                      sampleRow={featureInfo?.sample_row || {}}
                    />
              )}

              {/* LIME */}
              {tab === 'lime' && (
                featLoading
                  ? <div className="flex justify-center py-12"><Loader2 size={22} className="text-amber-500 animate-spin" /></div>
                  : <LimeExplainer
                      resultId={Number(selectedResId)}
                      featureNames={featureInfo?.feature_names || []}
                      featureStats={featureInfo?.feature_stats || {}}
                      sampleRow={featureInfo?.sample_row || {}}
                    />
              )}

              {/* What-If */}
              {tab === 'whatif' && (
                featLoading
                  ? <div className="flex justify-center py-12"><Loader2 size={22} className="text-violet-500 animate-spin" /></div>
                  : <WhatIfAnalysis
                      resultId={Number(selectedResId)}
                      problemType={experiment.problem_type}
                      featureNames={featureInfo?.feature_names || []}
                      featureStats={featureInfo?.feature_stats || {}}
                      sampleRow={featureInfo?.sample_row || {}}
                    />
              )}

              {/* Bias Detection */}
              {tab === 'bias' && (
                featLoading
                  ? <div className="flex justify-center py-12"><Loader2 size={22} className="text-red-500 animate-spin" /></div>
                  : <BiasDetection
                      resultId={Number(selectedResId)}
                      problemType={experiment.problem_type}
                      featureNames={featureInfo?.feature_names || []}
                    />
              )}

            </div>
          </div>
        )}

        {/* Empty state — no selection */}
        {!showXAI && !expLoading && (
          <div className="bg-white rounded-xl border border-slate-100 flex flex-col items-center py-20 gap-3 text-slate-300">
            <Sparkles size={44} />
            <p className="text-sm text-slate-400">
              {!selectedExpId
                ? 'Select a completed experiment above to begin.'
                : !selectedResId
                ? 'Now select a model to explore its explanations.'
                : 'Selected model has no completed results.'}
            </p>
          </div>
        )}

      </main>
    </div>
  )
}

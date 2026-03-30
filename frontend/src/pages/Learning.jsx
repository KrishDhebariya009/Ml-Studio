import { BookOpen, Sparkles, BarChart2, Target, GitBranch, Layers, Lock } from 'lucide-react'
import Topbar from '../components/Topbar'

const UPCOMING = [
  {
    icon: Target,
    title: 'Feature Importance',
    desc: 'Understand which features your model relies on most — globally across all predictions.',
    color: '#6366F1',
    bg:    '#EEF2FF',
    tag:   'Global XAI',
  },
  {
    icon: Layers,
    title: 'SHAP Explanations',
    desc: 'SHapley Additive exPlanations — the gold standard for explaining individual predictions with mathematical guarantees.',
    color: '#06B6D4',
    bg:    '#ECFEFF',
    tag:   'SHAP',
  },
  {
    icon: BarChart2,
    title: 'Per-Prediction Explain',
    desc: 'Pass any row of data and get a breakdown of exactly which features pushed the prediction up or down.',
    color: '#10B981',
    bg:    '#ECFDF5',
    tag:   'Local XAI',
  },
  {
    icon: GitBranch,
    title: 'LIME Explanations',
    desc: 'Local Interpretable Model-agnostic Explanations — build simple approximations around individual predictions.',
    color: '#F59E0B',
    bg:    '#FFFBEB',
    tag:   'LIME',
  },
  {
    icon: BarChart2,
    title: 'What-If Analysis',
    desc: 'Interactively change feature values and see how the prediction changes — without retraining.',
    color: '#8B5CF6',
    bg:    '#F5F3FF',
    tag:   'Interactive',
  },
  {
    icon: Target,
    title: 'Bias Detection',
    desc: 'Check if sensitive columns (age, gender, etc.) have disproportionate impact on model predictions.',
    color: '#EF4444',
    bg:    '#FEF2F2',
    tag:   'Fairness',
  },
]

export default function Learning() {
  return (
    <div className="flex flex-col min-h-screen">
      <Topbar title="Learning" subtitle="Model explainability and AI education" />

      <main className="flex-1 p-6 animate-fade-in">

        {/* Hero */}
        <div className="rounded-2xl overflow-hidden relative mb-8"
             style={{ background: 'linear-gradient(135deg,#1E1B4B 0%,#312E81 50%,#1E3A5F 100%)' }}>
          <div className="absolute inset-0 overflow-hidden">
            {/* Decorative circles */}
            {[
              { size: 200, top: '-60px', right: '-40px',  opacity: 0.06 },
              { size: 120, top: '20px',  right: '120px',  opacity: 0.04 },
              { size: 300, bottom: '-100px', left: '-60px', opacity: 0.05 },
            ].map((c, i) => (
              <div key={i}
                   className="absolute rounded-full bg-white"
                   style={{ width: c.size, height: c.size, top: c.top, right: c.right, bottom: c.bottom, left: c.left, opacity: c.opacity }} />
            ))}
          </div>

          <div className="relative px-8 py-10 flex flex-col lg:flex-row items-start lg:items-center gap-6">
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-3">
                <div className="w-8 h-8 rounded-lg bg-white/10 flex items-center justify-center">
                  <Sparkles size={16} className="text-indigo-300" />
                </div>
                <span className="text-indigo-300 text-sm font-semibold">Coming Soon</span>
              </div>
              <h1 className="text-3xl font-bold text-white mb-3">Explainable AI</h1>
              <p className="text-indigo-200 text-base max-w-xl leading-relaxed">
                The Learning section will teach you <em>why</em> your model makes every prediction.
                Powered by SHAP and LIME — fully free, runs locally alongside your trained models.
              </p>
              <div className="flex flex-wrap gap-2 mt-4">
                {['SHAP','LIME','Feature Importance','What-If Analysis','Bias Detection'].map(tag => (
                  <span key={tag}
                        className="px-3 py-1 rounded-full text-xs font-medium text-indigo-200 border border-indigo-500/30"
                        style={{ background: 'rgba(99,102,241,0.15)' }}>
                    {tag}
                  </span>
                ))}
              </div>
            </div>

            {/* Big lock icon */}
            <div className="shrink-0 w-24 h-24 rounded-2xl flex items-center justify-center"
                 style={{ background: 'rgba(255,255,255,0.08)', backdropFilter: 'blur(8px)' }}>
              <BookOpen size={44} className="text-indigo-300" />
            </div>
          </div>
        </div>

        {/* What's coming */}
        <div className="mb-6">
          <h2 className="text-base font-bold text-slate-800 mb-1">What's Coming</h2>
          <p className="text-sm text-slate-500">
            These XAI features will be available after your model is trained — no extra cost, no external API.
          </p>
        </div>

        <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {UPCOMING.map((item, i) => (
            <div key={i}
                 className="bg-white rounded-xl border border-slate-200 p-5 relative overflow-hidden group hover:shadow-md transition-shadow">
              {/* Lock overlay */}
              <div className="absolute top-3 right-3">
                <Lock size={14} className="text-slate-300" />
              </div>

              <div className="w-10 h-10 rounded-xl flex items-center justify-center mb-3"
                   style={{ background: item.bg }}>
                <item.icon size={18} style={{ color: item.color }} />
              </div>

              <div className="flex items-start justify-between gap-2 mb-2">
                <h3 className="text-sm font-bold text-slate-800">{item.title}</h3>
                <span className="shrink-0 px-2 py-0.5 rounded-full text-xs font-semibold"
                      style={{ background: item.bg, color: item.color }}>
                  {item.tag}
                </span>
              </div>

              <p className="text-xs text-slate-500 leading-relaxed">{item.desc}</p>
            </div>
          ))}
        </div>

        {/* How it will work */}
        <div className="mt-8 bg-white rounded-xl border border-slate-200 p-6">
          <h2 className="text-base font-bold text-slate-800 mb-4">How It Will Work</h2>
          <div className="grid sm:grid-cols-3 gap-4">
            {[
              { step: '01', title: 'Train a Model',    desc: 'Run any experiment. SHAP values will be auto-computed on your test set after training completes.' },
              { step: '02', title: 'View Explanations', desc: 'Open the Explain tab in any model result — see global feature importance and per-row breakdowns.' },
              { step: '03', title: 'Interact & Export', desc: 'Run what-if scenarios by changing input values. Export SHAP plots or download explanation JSON.' },
            ].map(({ step, title, desc }) => (
              <div key={step} className="flex gap-4">
                <div className="w-10 h-10 rounded-xl flex items-center justify-center text-primary-600 font-black text-sm shrink-0"
                     style={{ background: '#EEF2FF' }}>
                  {step}
                </div>
                <div>
                  <p className="text-sm font-bold text-slate-800 mb-1">{title}</p>
                  <p className="text-xs text-slate-500 leading-relaxed">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Quote */}
        <div className="mt-6 rounded-xl p-5 border border-indigo-100"
             style={{ background: 'linear-gradient(135deg,#EEF2FF,#F0FDFE)' }}>
          <p className="text-sm text-indigo-800 italic leading-relaxed">
            "A model that can't explain itself is a liability.
             Explainable AI doesn't just make models interpretable — it makes them <strong>trustworthy</strong>."
          </p>
          <p className="text-xs text-indigo-500 mt-2 font-medium">— ML Studio Learning Module (coming soon)</p>
        </div>
      </main>
    </div>
  )
}

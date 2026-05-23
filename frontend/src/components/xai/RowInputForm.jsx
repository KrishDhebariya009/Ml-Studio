/**
 * RowInputForm
 * -----------
 * Reusable input form for entering feature values used by
 * SHAP, LIME, and What-If panels.
 *
 * Props:
 *   featureNames : string[]
 *   featureStats : { [name]: { min, max, mean, median } }
 *   values       : { [name]: number }
 *   onChange     : (name, value) => void
 *   onReset      : () => void            — reset to medians
 *   disabled     : bool
 */
export default function RowInputForm({ featureNames, featureStats, values, onChange, onReset, disabled }) {
  if (!featureNames?.length) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-3">
        <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Input Features</p>
        <button
          onClick={onReset}
          disabled={disabled}
          className="text-xs text-indigo-600 hover:text-indigo-800 font-medium disabled:opacity-40"
        >
          Reset to defaults
        </button>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
        {featureNames.map(name => {
          const stats = featureStats?.[name] || {}
          const val   = values?.[name] ?? stats.median ?? 0
          return (
            <div key={name}>
              <label className="block text-xs font-medium text-slate-600 mb-1 truncate" title={name}>
                {name}
              </label>
              <input
                type="number"
                step="any"
                value={val}
                disabled={disabled}
                onChange={e => onChange(name, parseFloat(e.target.value) || 0)}
                className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 text-sm
                           text-slate-800 bg-white focus:outline-none focus:ring-2
                           focus:ring-indigo-300 focus:border-indigo-400
                           disabled:bg-slate-50 disabled:text-slate-400"
              />
              {stats.min !== undefined && (
                <p className="text-[10px] text-slate-400 mt-0.5">
                  {stats.min.toFixed(2)} – {stats.max.toFixed(2)}
                </p>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

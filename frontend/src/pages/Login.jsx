import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { FlaskConical, Eye, EyeOff, Loader2, AlertCircle } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export default function Login() {
  const { login } = useAuth()
  const navigate  = useNavigate()

  const [form, setForm]       = useState({ email: '', password: '' })
  const [showPwd, setShowPwd] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState('')

  const handleChange = (e) => {
    setForm(f => ({ ...f, [e.target.name]: e.target.value }))
    setError('')
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    if (!form.email || !form.password) { setError('Please fill in all fields.'); return }
    setLoading(true)
    try {
      await login(form.email, form.password)
      navigate('/dashboard')
    } catch (err) {
      setError(err.response?.data?.msg || 'Invalid email or password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex"
         style={{ background: 'linear-gradient(135deg,#0F1629 0%,#1E1B4B 50%,#0F1629 100%)' }}>

      {/* Left — branding */}
      <div className="hidden lg:flex flex-col justify-center px-16 flex-1">
        <div className="flex items-center gap-3 mb-10">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center"
               style={{ background: 'linear-gradient(135deg,#6366F1,#06B6D4)' }}>
            <FlaskConical size={20} className="text-white" />
          </div>
          <span className="text-white font-bold text-xl">ML Studio</span>
        </div>
        <h1 className="text-4xl font-bold text-white leading-tight mb-4">
          Train. Evaluate.<br />Deploy with confidence.
        </h1>
        <p className="text-slate-400 text-base max-w-sm leading-relaxed">
          Your end-to-end machine learning workspace — from raw data to trained models, all in one place.
        </p>

        {/* Feature pills */}
        <div className="flex flex-wrap gap-2 mt-8">
          {['Auto Preprocessing', 'Multi-Model Training', 'Experiment Tracking', 'Model Export'].map(f => (
            <span key={f}
                  className="px-3 py-1.5 rounded-full text-xs font-medium text-indigo-300 border border-indigo-500/30"
                  style={{ background: 'rgba(99,102,241,0.1)' }}>
              {f}
            </span>
          ))}
        </div>
      </div>

      {/* Right — form */}
      <div className="flex items-center justify-center w-full lg:w-[480px] px-6 py-12 lg:bg-white/5 lg:backdrop-blur-sm lg:border-l lg:border-white/10">
        <div className="w-full max-w-sm">

          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-2 mb-8">
            <div className="w-8 h-8 rounded-lg flex items-center justify-center"
                 style={{ background: 'linear-gradient(135deg,#6366F1,#06B6D4)' }}>
              <FlaskConical size={16} className="text-white" />
            </div>
            <span className="text-white font-bold text-lg">ML Studio</span>
          </div>

          <h2 className="text-2xl font-bold text-white mb-1">Welcome back</h2>
          <p className="text-slate-400 text-sm mb-8">Sign in to your workspace</p>

          {error && (
            <div className="mb-4 flex items-center gap-2 bg-red-500/10 border border-red-500/30 rounded-lg px-4 py-3">
              <AlertCircle size={15} className="text-red-400 shrink-0" />
              <p className="text-red-300 text-sm">{error}</p>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Email */}
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Email</label>
              <input
                name="email"
                type="email"
                autoComplete="email"
                value={form.email}
                onChange={handleChange}
                placeholder="you@example.com"
                className="w-full px-4 py-2.5 rounded-lg text-sm text-white placeholder-slate-500 border focus:border-primary-500 transition-colors"
                style={{ background: 'rgba(255,255,255,0.07)', borderColor: 'rgba(255,255,255,0.12)' }}
              />
            </div>

            {/* Password */}
            <div>
              <label className="block text-xs font-semibold text-slate-300 mb-1.5">Password</label>
              <div className="relative">
                <input
                  name="password"
                  type={showPwd ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={form.password}
                  onChange={handleChange}
                  placeholder="••••••••"
                  className="w-full px-4 py-2.5 pr-10 rounded-lg text-sm text-white placeholder-slate-500 border focus:border-primary-500 transition-colors"
                  style={{ background: 'rgba(255,255,255,0.07)', borderColor: 'rgba(255,255,255,0.12)' }}
                />
                <button type="button" onClick={() => setShowPwd(v => !v)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-200">
                  {showPwd ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg text-sm font-semibold text-white transition-all flex items-center justify-center gap-2 mt-2"
              style={{ background: loading ? '#4338CA' : 'linear-gradient(135deg,#6366F1,#4F46E5)' }}
            >
              {loading && <Loader2 size={15} className="animate-spin-slow" />}
              {loading ? 'Signing in…' : 'Sign In'}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-slate-400">
            Don't have an account?{' '}
            <Link to="/register" className="text-primary-400 hover:text-primary-300 font-semibold">
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}

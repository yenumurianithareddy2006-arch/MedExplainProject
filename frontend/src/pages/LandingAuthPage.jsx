import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  BellRing,
  CheckCircle2,
  FileText,
  Globe,
  HeartPulse,
  Lock,
  MessageSquareText,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react'
import DisclaimerBanner from '../components/DisclaimerBanner'
import { useAuth } from '../contexts/AuthContext'
import { useLanguage } from '../contexts/LanguageContext'

export default function LandingAuthPage() {
  const { login, register } = useAuth()
  const { lang, setLang, t } = useLanguage()
  const navigate = useNavigate()

  const [mode, setMode] = useState('login') // 'login' | 'signup'
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [preferredLanguage, setPreferredLanguage] = useState(lang)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')

    if (mode === 'signup' && fullName.trim().length < 2) {
      setError('Please enter your full name (at least 2 characters).')
      return
    }
    if (!email.includes('@')) {
      setError('Please enter a valid email address.')
      return
    }
    if (password.length < 6) {
      setError(
        mode === 'signup'
          ? 'Password must be at least 6 characters.'
          : 'Please enter your password (minimum 6 characters).'
      )
      return
    }

    setSubmitting(true)
    try {
      if (mode === 'login') {
        await login(email.trim(), password)
      } else {
        await register({
          full_name: fullName.trim(),
          email: email.trim(),
          password,
          preferred_language: preferredLanguage,
        })
      }
      navigate('/dashboard')
    } catch (err) {
      setError(err.message || 'Authentication failed. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  const features = [
    { icon: FileText, title: 'Smart OCR Extraction', desc: 'PDF, JPG & PNG lab reports or prescriptions.' },
    { icon: MessageSquareText, title: 'Cited RAG Chatbot', desc: 'Grounded in your report + MedlinePlus/WHO/NIH.' },
    { icon: TrendingUp, title: 'Trend Comparison', desc: 'Compare lab values across dates with alerts.' },
    { icon: BellRing, title: 'Medicine Reminders', desc: 'Daily, weekly or custom schedules + voice alerts.' },
  ]

  return (
    <div className="min-h-screen bg-gradient-to-br from-teal-50/70 via-slate-50 to-indigo-50/70">
      {/* Top Bar */}
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-teal-600 to-indigo-600 text-white shadow-md">
            <HeartPulse className="h-5 w-5" />
          </div>
          <div>
            <span className="text-xl font-extrabold tracking-tight text-slate-900">MedExplain</span>
            <p className="text-[11px] font-medium text-teal-700">Educational Health AI</p>
          </div>
        </div>

        <div className="flex items-center rounded-xl border border-slate-200 bg-white p-1 shadow-sm">
          <Globe className="mx-1.5 h-3.5 w-3.5 text-slate-500" />
          <button
            type="button"
            onClick={() => {
              setLang('en')
              setPreferredLanguage('en')
            }}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
              lang === 'en' ? 'bg-teal-600 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            English
          </button>
          <button
            type="button"
            onClick={() => {
              setLang('te')
              setPreferredLanguage('te')
            }}
            className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
              lang === 'te' ? 'bg-teal-600 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            తెలుగు
          </button>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-12 pt-2 sm:px-6 lg:grid-cols-12">
        {/* Left Hero */}
        <div className="space-y-6 lg:col-span-7">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-teal-200 bg-white px-3.5 py-1 text-xs font-semibold text-teal-700 shadow-sm">
            <ShieldCheck className="h-4 w-4" />
            English & తెలుగు • Voice-Assisted • Strictly Educational
          </span>

          <h1 className="text-3xl font-extrabold leading-tight tracking-tight text-slate-900 sm:text-5xl">
            {t.auth.welcomeTitle}
          </h1>

          <p className="max-w-xl text-base leading-relaxed text-slate-600">
            {t.auth.welcomeSubtitle}
          </p>

          <div className="grid gap-3.5 sm:grid-cols-2">
            {features.map((f) => {
              const Icon = f.icon
              return (
                <div key={f.title} className="card flex items-start gap-3 p-4">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{f.title}</h3>
                    <p className="text-xs text-slate-500">{f.desc}</p>
                  </div>
                </div>
              )
            })}
          </div>

          <DisclaimerBanner />
        </div>

        {/* Right Auth Card */}
        <div className="lg:col-span-5">
          <div className="card p-6 shadow-xl shadow-slate-200/60 sm:p-7">
            <div className="mb-5 grid grid-cols-2 rounded-xl bg-slate-100 p-1">
              <button
                type="button"
                onClick={() => {
                  setMode('login')
                  setError('')
                }}
                className={`rounded-lg py-2 text-sm font-semibold transition ${
                  mode === 'login' ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600'
                }`}
              >
                {t.auth.loginTab}
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode('signup')
                  setError('')
                }}
                className={`rounded-lg py-2 text-sm font-semibold transition ${
                  mode === 'signup' ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600'
                }`}
              >
                {t.auth.signupTab}
              </button>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              {mode === 'signup' && (
                <div>
                  <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                    {t.auth.fullName}
                  </label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g., Priya Reddy"
                    className="input-field"
                  />
                </div>
              )}

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                  {t.auth.email}
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="input-field"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                  {t.auth.password}
                </label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Minimum 6 characters"
                  className="input-field"
                />
              </div>

              {mode === 'signup' && (
                <div>
                  <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                    {t.auth.preferredLanguage}
                  </label>
                  <div className="grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => setPreferredLanguage('en')}
                      className={`flex items-center justify-center gap-1.5 rounded-xl border py-2 text-xs font-semibold transition ${
                        preferredLanguage === 'en'
                          ? 'border-teal-500 bg-teal-50 text-teal-800'
                          : 'border-slate-200 text-slate-600'
                      }`}
                    >
                      {preferredLanguage === 'en' && <CheckCircle2 className="h-3.5 w-3.5" />}
                      English
                    </button>
                    <button
                      type="button"
                      onClick={() => setPreferredLanguage('te')}
                      className={`flex items-center justify-center gap-1.5 rounded-xl border py-2 text-xs font-semibold transition ${
                        preferredLanguage === 'te'
                          ? 'border-teal-500 bg-teal-50 text-teal-800'
                          : 'border-slate-200 text-slate-600'
                      }`}
                    >
                      {preferredLanguage === 'te' && <CheckCircle2 className="h-3.5 w-3.5" />}
                      తెలుగు (Telugu)
                    </button>
                  </div>
                </div>
              )}

              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-700">
                  {error}
                </div>
              )}

              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                <Lock className="h-4 w-4" />
                {submitting
                  ? 'Please wait...'
                  : mode === 'login'
                  ? t.auth.loginBtn
                  : t.auth.signupBtn}
              </button>
            </form>

            <p className="mt-5 text-center text-xs text-slate-500">
              {mode === 'login' ? t.auth.noAccount : t.auth.haveAccount}{' '}
              <button
                type="button"
                onClick={() => {
                  setMode(mode === 'login' ? 'signup' : 'login')
                  setError('')
                }}
                className="font-semibold text-teal-700 hover:underline"
              >
                {mode === 'login' ? t.auth.signupTab : t.auth.loginTab}
              </button>
            </p>
          </div>
        </div>
      </main>
    </div>
  )
}

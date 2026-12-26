import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Clock,
  FileText,
  MessageSquareText,
  Pill,
  Sparkles,
  TrendingUp,
  UploadCloud,
} from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../contexts/AuthContext'
import { useLanguage } from '../contexts/LanguageContext'
import { useReminders } from '../contexts/ReminderContext'

export default function DashboardPage() {
  const { user } = useAuth()
  const { t } = useLanguage()
  const { refreshSchedule, logDoseAction } = useReminders()
  const navigate = useNavigate()

  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [demoLoading, setDemoLoading] = useState(false)
  const [toastMsg, setToastMsg] = useState('')

  const loadDashboard = async () => {
    try {
      const res = await api.dashboard()
      setData(res)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadDashboard()
  }, [])

  const handleLoadDemo = async () => {
    setDemoLoading(true)
    setToastMsg('')
    try {
      const res = await api.loadDemo()
      setToastMsg(res.message)
      await loadDashboard()
      await refreshSchedule()
    } catch (err) {
      setToastMsg(err.message || 'Could not load demo data.')
    } finally {
      setDemoLoading(false)
    }
  }

  const handleQuickDose = async (dose, status) => {
    await logDoseAction(dose, status, 15)
    await loadDashboard()
  }

  if (loading) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="card h-28 animate-pulse bg-slate-100" />
        ))}
      </div>
    )
  }

  const stats = [
    {
      label: t.dashboard.totalReports,
      value: data?.total_reports ?? 0,
      icon: FileText,
      color: 'bg-teal-50 text-teal-700',
    },
    {
      label: t.dashboard.activeMeds,
      value: data?.active_medicines ?? 0,
      icon: Pill,
      color: 'bg-indigo-50 text-indigo-700',
    },
    {
      label: t.dashboard.takenToday,
      value: data?.taken_today ?? 0,
      icon: Check,
      color: 'bg-emerald-50 text-emerald-700',
    },
    {
      label: t.dashboard.pendingToday,
      value: data?.pending_today ?? 0,
      icon: Clock,
      color: 'bg-amber-50 text-amber-700',
    },
  ]

  return (
    <div className="space-y-6">
      {/* Greeting Banner */}
      <div className="flex flex-col gap-4 rounded-2xl bg-gradient-to-r from-teal-700 via-teal-600 to-indigo-600 p-6 text-white shadow-lg sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold tracking-tight sm:text-3xl">
            {t.dashboard.greeting}, {user?.full_name?.split(' ')[0]}
          </h1>
          <p className="mt-1 text-sm text-teal-50">{t.dashboard.subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2.5">
          <button
            onClick={handleLoadDemo}
            disabled={demoLoading}
            className="inline-flex items-center gap-2 rounded-xl bg-white/15 px-4 py-2.5 text-sm font-semibold text-white ring-1 ring-white/30 backdrop-blur transition hover:bg-white/25 disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            {demoLoading ? t.dashboard.loadingDemo : t.dashboard.loadDemo}
          </button>
          <button
            onClick={() => navigate('/upload')}
            className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-sm font-semibold text-teal-800 shadow transition hover:bg-teal-50"
          >
            <UploadCloud className="h-4 w-4" />
            {t.nav.upload}
          </button>
        </div>
      </div>

      {toastMsg && (
        <div className="rounded-xl border border-teal-200 bg-teal-50 px-4 py-3 text-sm font-medium text-teal-800">
          {toastMsg}
        </div>
      )}

      {/* AI Engine Mode Indicator — only shown when GROQ_API_KEY is NOT configured */}
      {data?.ai_status &&
        (data.ai_status.groq_configured === false ||
          (data.ai_status.groq_configured === undefined && data.ai_status.configured === false)) && (
        <div className="flex flex-col gap-2 rounded-xl border border-indigo-200 bg-indigo-50/70 px-4 py-3 text-xs text-indigo-900 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-2">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
            <span>
              <strong>Educational Fallback Mode Active:</strong> Add{' '}
              <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px]">
                GROQ_API_KEY
              </code>{' '}
              to <code className="font-mono text-[11px]">backend/.env</code> for live Groq AI
              (openai/gpt-oss-120b). Curated ChromaDB knowledge base (
              {data.ai_status.rag?.document_count || 0} topics) is ready and active.
            </span>
          </div>
          <Link to="/profile" className="shrink-0 font-semibold text-indigo-700 hover:underline">
            Setup Guide →
          </Link>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => {
          const Icon = s.icon
          return (
            <div key={s.label} className="card flex items-center justify-between p-5">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {s.label}
                </p>
                <p className="mt-1 text-3xl font-extrabold text-slate-900">{s.value}</p>
              </div>
              <div className={`flex h-12 w-12 items-center justify-center rounded-2xl ${s.color}`}>
                <Icon className="h-6 w-6" />
              </div>
            </div>
          )
        })}
      </div>

      {/* Quick Actions */}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {[
          { to: '/upload', label: t.nav.upload, icon: UploadCloud, desc: 'PDF, JPG or PNG' },
          { to: '/compare', label: t.nav.compare, icon: TrendingUp, desc: 'Charts across dates' },
          { to: '/medicine', label: t.nav.medicine, icon: Pill, desc: 'Schedules & alerts' },
          { to: '/chat', label: t.nav.chat, icon: MessageSquareText, desc: 'Voice & cited RAG' },
        ].map((a) => {
          const Icon = a.icon
          return (
            <Link
              key={a.to}
              to={a.to}
              className="card group flex items-center gap-3.5 p-4 transition hover:border-teal-300 hover:shadow-md"
            >
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 text-teal-700 transition group-hover:bg-teal-600 group-hover:text-white">
                <Icon className="h-5 w-5" />
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-bold text-slate-900">{a.label}</p>
                <p className="text-xs text-slate-500">{a.desc}</p>
              </div>
              <ArrowRight className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-teal-600" />
            </Link>
          )
        })}
      </div>

      {/* Recent Reports & Today's Medicine Reminders */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="card p-5 lg:col-span-7">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">{t.dashboard.recentReports}</h2>
            <Link to="/history" className="text-xs font-semibold text-teal-700 hover:underline">
              View All →
            </Link>
          </div>
          {data?.recent_reports?.length ? (
            <div className="divide-y divide-slate-100">
              {data.recent_reports.map((r) => (
                <Link
                  key={r.id}
                  to={`/reports/${r.id}`}
                  className="flex items-center justify-between gap-3 py-3 transition hover:bg-slate-50 rounded-xl px-2 -mx-2"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="truncate text-sm font-semibold text-slate-900">{r.title}</p>
                      {r.is_demo && (
                        <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                          DEMO
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {r.report_type} • {r.report_date || 'No date'}
                      {r.lab_name ? ` • ${r.lab_name}` : ''}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2 text-xs">
                    {r.abnormal_count > 0 ? (
                      <span className="rounded-full bg-rose-50 px-2.5 py-0.5 font-semibold text-rose-700">
                        {r.abnormal_count} flagged
                      </span>
                    ) : (
                      <span className="rounded-full bg-teal-50 px-2.5 py-0.5 font-semibold text-teal-700">
                        {r.parameter_count} tests
                      </span>
                    )}
                  </div>
                </Link>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
              {t.dashboard.noReportsYet}
            </div>
          )}
        </div>

        <div className="card p-5 lg:col-span-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">{t.dashboard.upcomingReminders}</h2>
            <Link to="/medicine" className="text-xs font-semibold text-indigo-700 hover:underline">
              Manage →
            </Link>
          </div>
          {data?.upcoming_doses?.length ? (
            <div className="space-y-2.5">
              {data.upcoming_doses.map((d) => (
                <div
                  key={`${d.medicine_id}-${d.slot_name}`}
                  className="flex items-center justify-between gap-2 rounded-xl border border-slate-100 bg-slate-50/70 p-3"
                >
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">
                      {d.medicine_name}
                    </p>
                    <p className="text-xs text-slate-500">
                      {d.scheduled_time} • {d.slot_name} • {d.meal_timing.replace('_', ' ')}
                    </p>
                  </div>
                  {d.status === 'pending' || d.status === 'snoozed' ? (
                    <button
                      onClick={() => handleQuickDose(d, 'taken')}
                      className="shrink-0 rounded-lg bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-700"
                    >
                      {t.medicine.taken}
                    </button>
                  ) : (
                    <span
                      className={`shrink-0 rounded-full px-2.5 py-1 text-xs font-semibold ${
                        d.status === 'taken'
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-slate-200 text-slate-600'
                      }`}
                    >
                      {t.statuses[d.status] || d.status}
                    </span>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center text-sm text-slate-500">
              {t.dashboard.noMedsToday}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

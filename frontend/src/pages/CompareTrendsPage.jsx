import React, { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Loader2,
  Minus,
  TrendingUp,
} from 'lucide-react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api/client'
import { ReadAloudButton } from '../components/VoiceButton'
import { useLanguage } from '../contexts/LanguageContext'
import { useSpeech } from '../hooks/useSpeech'

export default function CompareTrendsPage() {
  const { lang, t } = useLanguage()
  const speech = useSpeech(lang)

  const [reports, setReports] = useState([])
  const [selectedIds, setSelectedIds] = useState([])
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(true)
  const [comparing, setComparing] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api
      .listReports()
      .then((list) => {
        setReports(list || [])
        if ((list || []).length >= 2) {
          setSelectedIds([list[0].id, list[1].id])
        }
      })
      .finally(() => setLoading(false))
  }, [])

  const toggleReport = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    )
  }

  const handleCompare = async () => {
    if (selectedIds.length < 2) {
      setError('Select at least 2 reports to compare.')
      return
    }
    setComparing(true)
    setError('')
    try {
      const res = await api.compareReports({ reportIds: selectedIds, language: lang })
      setResult(res)
    } catch (err) {
      setError(err.message || 'Comparison failed.')
    } finally {
      setComparing(false)
    }
  }

  const directionIcon = (dir) => {
    if (dir === 'up') return <ArrowUpRight className="h-4 w-4 text-rose-600" />
    if (dir === 'down') return <ArrowDownRight className="h-4 w-4 text-teal-600" />
    return <Minus className="h-4 w-4 text-slate-400" />
  }

  if (loading) return <div className="card h-64 animate-pulse bg-slate-100" />

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">{t.nav.compare}</h1>
        <p className="mt-1 text-sm text-slate-600">
          Select 2 or more uploaded reports across different dates to inspect parameter trends,
          reference-range shifts, and lab changes.
        </p>
      </div>

      {/* Report Selector */}
      <div className="card space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-bold text-slate-800">
            Select Reports ({selectedIds.length} selected)
          </h2>
          <button
            onClick={handleCompare}
            disabled={selectedIds.length < 2 || comparing}
            className="btn-primary text-xs"
          >
            {comparing ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Comparing...
              </>
            ) : (
              <>
                <TrendingUp className="h-4 w-4" />
                Compare Selected Reports
              </>
            )}
          </button>
        </div>

        {reports.length < 2 ? (
          <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-600">
            Upload at least 2 reports (or click <strong>Load Demo Data</strong> on the Dashboard) to
            unlock trend comparison.
          </p>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {reports.map((r) => {
              const checked = selectedIds.includes(r.id)
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => toggleReport(r.id)}
                  className={`flex items-start gap-3 rounded-xl border p-3.5 text-left transition ${
                    checked
                      ? 'border-teal-500 bg-teal-50/70 ring-1 ring-teal-200'
                      : 'border-slate-200 bg-white hover:bg-slate-50'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    readOnly
                    className="mt-1 h-4 w-4 rounded accent-teal-600"
                  />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-slate-900">{r.title}</p>
                    <p className="text-xs text-slate-500">
                      {r.report_date || 'No date'} • {r.lab_name || r.report_type}
                    </p>
                  </div>
                </button>
              )
            })}
          </div>
        )}

        {error && (
          <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
            {error}
          </p>
        )}
      </div>

      {/* Results */}
      {result && (
        <div className="space-y-6">
          {/* Unit / Lab / Range Change Flags */}
          {result.flags?.length > 0 && (
            <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
              <div className="mb-1.5 flex items-center gap-2 text-sm font-bold text-amber-900">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                Lab / Unit / Reference Range Change Alerts
              </div>
              <ul className="space-y-1 text-xs text-amber-800">
                {result.flags.map((f, i) => (
                  <li key={i}>• {f}</li>
                ))}
              </ul>
            </div>
          )}

          {/* AI Trend Summary */}
          <div className="card space-y-3 border-teal-100 p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-base font-bold text-slate-900">AI Trend Summary</h2>
              <ReadAloudButton text={result.trend_summary} speech={speech} />
            </div>
            <p className="rounded-xl bg-teal-50/50 p-4 text-sm leading-relaxed text-slate-800">
              {result.trend_summary}
            </p>
            {result.doctor_questions?.length > 0 && (
              <div>
                <p className="mb-1 text-xs font-bold uppercase tracking-wide text-slate-500">
                  Questions to Ask Your Doctor
                </p>
                <ul className="space-y-1 text-xs text-slate-700">
                  {result.doctor_questions.map((q, i) => (
                    <li key={i}>• {q}</li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          {/* Interactive Recharts Line Charts */}
          <div className="grid gap-5 lg:grid-cols-2">
            {result.series.map((s) => {
              const chartData = s.points.map((pt) => ({
                date: pt.report_date,
                value: pt.result_numeric,
                unit: pt.unit,
                lab: pt.lab_name || '',
                range: pt.reference_range_text,
              }))
              const lastPt = s.points[s.points.length - 1]
              const bandLow = lastPt?.ref_low
              const bandHigh = lastPt?.ref_high

              return (
                <div key={s.canonical_name} className="card p-5">
                  <div className="mb-3 flex items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">{s.display_name}</h3>
                      <p className="text-xs text-slate-500">
                        Unit: {lastPt?.unit || '—'} • Ref: {lastPt?.reference_range_text || '—'}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-semibold capitalize text-slate-700">
                      {directionIcon(s.direction)}
                      {s.direction}
                    </div>
                  </div>

                  <div className="h-52 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={chartData} margin={{ top: 10, right: 16, left: -12, bottom: 5 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748b' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#64748b' }} domain={['auto', 'auto']} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: '12px',
                            border: '1px solid #e2e8f0',
                            fontSize: '12px',
                          }}
                        />
                        {bandLow !== null && bandHigh !== null && (
                          <ReferenceArea
                            y1={bandLow}
                            y2={bandHigh}
                            fill="#99f6e4"
                            fillOpacity={0.28}
                          />
                        )}
                        <Line
                          type="monotone"
                          dataKey="value"
                          stroke="#0d9488"
                          strokeWidth={2.5}
                          dot={{ r: 5, fill: '#0f766e', strokeWidth: 2, stroke: '#ffffff' }}
                          activeDot={{ r: 7 }}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>

                  {s.change_notes?.length > 0 && (
                    <div className="mt-2 rounded-lg bg-amber-50 px-3 py-1.5 text-[11px] font-medium text-amber-800">
                      {s.change_notes.join(' • ')}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}

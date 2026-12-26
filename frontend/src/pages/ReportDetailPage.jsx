import React, { useEffect, useMemo, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  ArrowLeft,
  Check,
  Download,
  Edit3,
  FileText,
  Loader2,
  MessageSquareText,
  Pill,
  Plus,
  RefreshCw,
  Sparkles,
  X,
} from 'lucide-react'
import { api } from '../api/client'
import { RangeBar, StatusBadge } from '../components/StatusBadge'
import { ReadAloudButton } from '../components/VoiceButton'
import { useLanguage } from '../contexts/LanguageContext'
import { useSpeech } from '../hooks/useSpeech'

/** Lightweight inline renderer for **bold** and bulleted Simple Prescription Explanations */
function FormattedExplanation({ text }) {
  if (!text) return null
  const lines = text.split('\n').filter((ln) => ln.trim().length > 0)

  const renderInlineBold = (str) => {
    const parts = str.split(/(\*\*[^*]+\*\*)/g)
    return parts.map((part, i) => {
      if (part.startsWith('**') && part.endsWith('**')) {
        return (
          <strong key={i} className="font-bold text-slate-900">
            {part.slice(2, -2)}
          </strong>
        )
      }
      return <React.Fragment key={i}>{part}</React.Fragment>
    })
  }

  return (
    <div className="space-y-2 text-sm leading-relaxed text-slate-800">
      {lines.map((line, idx) => {
        const trimmed = line.trim()
        const isSubBullet = /^[-–]\s+/.test(trimmed)
        const isMainBullet = /^•\s+/.test(trimmed)
        if (isSubBullet) {
          return (
            <div key={idx} className="flex items-start gap-2 pl-5 text-sm text-slate-700">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-500" />
              <span>{renderInlineBold(trimmed.replace(/^[-–]\s+/, ''))}</span>
            </div>
          )
        }
        if (isMainBullet) {
          return (
            <div key={idx} className="pt-1 text-sm text-slate-900">
              {renderInlineBold(trimmed)}
            </div>
          )
        }
        return <p key={idx}>{renderInlineBold(trimmed)}</p>
      })}
    </div>
  )
}

export default function ReportDetailPage() {
  const { id } = useParams()
  const { lang, t } = useLanguage()
  const speech = useSpeech(lang)

  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [mode, setMode] = useState('simple') // 'simple' | 'detailed'
  const [explaining, setExplaining] = useState(false)
  const [filterStatus, setFilterStatus] = useState('all')
  const [sortBy, setSortBy] = useState('default')
  const [editingParam, setEditingParam] = useState(null)
  const [editForm, setEditForm] = useState({
    test_name: '',
    result_text: '',
    unit: '',
    reference_range_text: '',
  })
  const [showAddParam, setShowAddParam] = useState(false)
  const [showLabTableAnyway, setShowLabTableAnyway] = useState(false)
  const [pdfLoading, setPdfLoading] = useState(null)

  const isPrescription = (report?.report_type || '').toLowerCase().includes('prescription')

  const loadReport = async () => {
    setLoading(true)
    try {
      const r = await api.getReport(id)
      setReport(r)
    } catch (err) {
      setError(err.message || 'Could not load report.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadReport()
  }, [id]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleGenerateExplanation = async (targetMode = mode, force = false) => {
    if (!report) return
    setExplaining(true)
    try {
      const updated = await api.explainReport(report.id, {
        language: lang,
        mode: targetMode,
        forceRefresh: force,
      })
      setReport(updated)
    } catch (err) {
      alert(err.message || 'Could not generate explanation.')
    } finally {
      setExplaining(false)
    }
  }

  useEffect(() => {
    if (!report) return
    const rxMode = (report.report_type || '').toLowerCase().includes('prescription')
    const activeMode = rxMode ? 'simple' : mode
    const key = `summary_${activeMode}_${lang}`
    if (!report[key] && (report.parameters?.length > 0 || rxMode) && !explaining) {
      handleGenerateExplanation(activeMode, false)
    }
  }, [lang, mode, report?.id]) // eslint-disable-line react-hooks/exhaustive-deps

  const filteredParams = useMemo(() => {
    if (!report?.parameters) return []
    let list = [...report.parameters]
    if (filterStatus !== 'all') {
      list = list.filter((p) => p.status === filterStatus)
    }
    if (sortBy === 'name') {
      list.sort((a, b) => a.test_name.localeCompare(b.test_name))
    } else if (sortBy === 'status') {
      const order = { high: 0, low: 1, unclear: 2, normal: 3 }
      list.sort((a, b) => (order[a.status] ?? 9) - (order[b.status] ?? 9))
    }
    return list
  }, [report, filterStatus, sortBy])

  const startEdit = (p) => {
    setEditingParam(p.id)
    setEditForm({
      test_name: p.test_name,
      result_text: p.result_text,
      unit: p.unit,
      reference_range_text: p.reference_range_text,
    })
  }

  const saveEdit = async (paramId) => {
    try {
      await api.updateParameter(report.id, paramId, { ...editForm, verified_by_user: true })
      setEditingParam(null)
      await loadReport()
    } catch (err) {
      alert(err.message || 'Failed to update parameter.')
    }
  }

  const handleAddParam = async (e) => {
    e.preventDefault()
    try {
      await api.addParameter(report.id, { ...editForm, verified_by_user: true })
      setShowAddParam(false)
      setEditForm({ test_name: '', result_text: '', unit: '', reference_range_text: '' })
      await loadReport()
    } catch (err) {
      alert(err.message || 'Could not add parameter.')
    }
  }

  const handlePdfDownload = async (pdfLang) => {
    setPdfLoading(pdfLang)
    try {
      await api.downloadReportPdf(report.id, pdfLang)
    } catch (err) {
      alert(err.message || 'Failed to download PDF.')
    } finally {
      setPdfLoading(null)
    }
  }

  const handleConfirmDraftMed = async (med) => {
    await api.createMedicine({
      name: med.name,
      purpose_note: med.purpose_note || '',
      dosage_note: med.dosage_note || 'As prescribed',
      meal_timing: med.meal_timing || 'after_food',
      frequency_type: med.frequency_type || 'daily',
      days_of_week: [],
      time_slots: med.time_slots?.length ? med.time_slots : [{ slot: 'morning', time: '08:00' }],
      start_date: new Date().toISOString().slice(0, 10),
      confirmed_by_user: true,
      source_report_id: report.id,
      voice_reminder: true,
      notes: med.notes || '',
    })
    alert(`Added "${med.name}" to My Medicine schedule.`)
  }

  if (loading) return <div className="card h-64 animate-pulse bg-slate-100" />
  if (error || !report) {
    return (
      <div className="card p-6 text-center">
        <p className="text-sm font-medium text-rose-700">{error || 'Report not found.'}</p>
        <Link to="/history" className="btn-secondary mt-4">
          Back to Health History
        </Link>
      </div>
    )
  }

  const effectiveMode = isPrescription ? 'simple' : mode
  const activeSummary =
    report[`summary_${effectiveMode}_${lang}`] ||
    report.summary_simple_en ||
    ''
  const expField = `explanation_${effectiveMode}_${lang}`
  // Strip markdown ** / bullet symbols for smooth Read Aloud TTS speech
  const speechText = activeSummary.replace(/\*\*/g, '').replace(/•/g, '').replace(/\n+/g, '. ')

  const PrescriptionDraftsCard = () =>
    report.suggested_medicines?.length > 0 ? (
      <div className="card border-indigo-200 bg-indigo-50/50 p-5">
        <div className="mb-1 flex items-center gap-2 text-sm font-bold text-indigo-900">
          <Pill className="h-4 w-4" />
          {lang === 'te'
            ? 'ప్రిస్క్రిప్షన్ నుండి గుర్తించిన మందులు (నిర్ధారించిన తర్వాతే జోడించబడతాయి)'
            : 'Extracted Prescription Drafts (Confirm Before Activating)'}
        </div>
        <p className="mb-3 text-xs text-indigo-800/80">
          {lang === 'te'
            ? 'ఈ డ్రాఫ్ట్‌లు స్వయంచాలకంగా యాక్టివేట్ కావు. దయచేసి మీ డాక్టర్ ప్రిస్క్రిప్షన్‌తో సరిచూసి మాత్రమే జోడించండి.'
            : 'These drafts are never activated automatically. Always verify each name, dose, and timing against your doctor’s prescription.'}
        </p>
        <div className="grid gap-2.5 sm:grid-cols-2">
          {report.suggested_medicines.map((m, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between gap-2 rounded-xl bg-white p-3.5 shadow-sm ring-1 ring-indigo-100"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-bold text-slate-900">{m.name}</p>
                <p className="text-xs text-slate-600">
                  {m.dosage_note || 'As prescribed'} • {(m.meal_timing || 'after_food').replace('_', ' ')}
                </p>
              </div>
              <button
                onClick={() => handleConfirmDraftMed(m)}
                className="btn-indigo shrink-0 px-3 py-1.5 text-xs"
              >
                {lang === 'te' ? 'నిర్ధారించి జోడించు' : 'Confirm & Add'}
              </button>
            </div>
          ))}
        </div>
      </div>
    ) : null

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <Link
            to="/history"
            className="mb-2 inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-teal-700"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            {t.nav.history}
          </Link>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-extrabold text-slate-900">{report.title}</h1>
            <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
              {report.report_type}
            </span>
            {report.is_demo && (
              <span className="rounded-full bg-indigo-100 px-2.5 py-0.5 text-xs font-bold text-indigo-700">
                DEMO
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Date: {report.report_date || 'N/A'}
            {report.lab_name ? ` • ${report.lab_name}` : ''} • OCR: {report.ocr_engine}
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <Link to={`/chat?reportId=${report.id}`} className="btn-indigo text-xs">
            <MessageSquareText className="h-4 w-4" />
            {t.common.askAiAbout}
          </Link>
          <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white p-1">
            <Download className="mx-1.5 h-3.5 w-3.5 text-slate-500" />
            {['en', 'te', 'bilingual'].map((pl) => (
              <button
                key={pl}
                disabled={Boolean(pdfLoading)}
                onClick={() => handlePdfDownload(pl)}
                className="rounded-lg px-2 py-1 text-xs font-semibold text-slate-700 transition hover:bg-teal-50 hover:text-teal-700 disabled:opacity-50"
              >
                {pdfLoading === pl ? '...' : pl === 'en' ? 'PDF EN' : pl === 'te' ? 'PDF తె' : 'Bilingual'}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* For Prescriptions, show Extracted Prescription Drafts prominently AT THE TOP */}
      {isPrescription && <PrescriptionDraftsCard />}

      {/* Module 3 & 4: GenAI Explanation / Simple Prescription Explanation Card */}
      <div className="card space-y-4 border-teal-100 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                {isPrescription
                  ? lang === 'te'
                    ? 'సులభమైన ప్రిస్క్రిప్షన్ వివరణ (తెలుగు)'
                    : 'Simple Prescription Explanation (English)'
                  : `Plain-Language Summary (${lang === 'te' ? 'తెలుగు' : 'English'})`}
              </h2>
              <p className="text-xs text-slate-500">
                {isPrescription
                  ? lang === 'te'
                    ? 'క్లిష్టమైన పదాలు లేకుండా — అస్పష్టమైన వివరాలను డాక్టర్/ఫార్మసిస్ట్‌తో ధృవీకరించాలి'
                    : 'Jargon-free everyday overview — unclear handwriting is flagged for verification'
                  : 'Educational explanation — never diagnostic'}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!isPrescription && (
              <div className="flex rounded-xl bg-slate-100 p-1">
                <button
                  onClick={() => setMode('simple')}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                    mode === 'simple' ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  {t.common.simple}
                </button>
                <button
                  onClick={() => setMode('detailed')}
                  className={`rounded-lg px-3 py-1 text-xs font-semibold ${
                    mode === 'detailed' ? 'bg-white text-teal-700 shadow-sm' : 'text-slate-600'
                  }`}
                >
                  {t.common.detailed}
                </button>
              </div>
            )}
            <ReadAloudButton text={speechText} speech={speech} />
            <button
              onClick={() => handleGenerateExplanation(effectiveMode, true)}
              disabled={explaining}
              className="btn-secondary px-2.5 py-1.5 text-xs"
              title="Regenerate Explanation"
            >
              {explaining ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" />
              )}
            </button>
          </div>
        </div>

        <div className="rounded-xl bg-teal-50/50 p-4">
          {explaining ? (
            <div className="flex items-center gap-2 text-sm text-teal-800">
              <Loader2 className="h-4 w-4 animate-spin" />
              {isPrescription
                ? lang === 'te'
                  ? 'సులభమైన ప్రిస్క్రిప్షన్ వివరణ సిద్ధమవుతోంది...'
                  : 'Generating simple jargon-free prescription explanation...'
                : 'Generating educational explanation...'}
            </div>
          ) : activeSummary ? (
            <FormattedExplanation text={activeSummary} />
          ) : (
            <p className="text-sm text-slate-600">
              Click the refresh button to generate an explanation for this document.
            </p>
          )}
        </div>

        {!isPrescription && report.doctor_questions?.length > 0 && (
          <div>
            <p className="mb-1.5 text-xs font-bold uppercase tracking-wide text-slate-500">
              Questions to Discuss With Your Doctor
            </p>
            <ul className="space-y-1 text-xs text-slate-700">
              {report.doctor_questions.map((q, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-0.5 text-teal-600">•</span>
                  <span>{q}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* For non-prescription reports that also happen to include suggested medicines */}
      {!isPrescription && <PrescriptionDraftsCard />}

      {/* Module 2: Parameter Analysis — adapted cleanly for Prescriptions */}
      {isPrescription && report.parameters.length === 0 && !showLabTableAnyway ? (
        <div className="card flex flex-col gap-3 border-slate-200 bg-slate-50/80 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white text-slate-500 ring-1 ring-slate-200">
              <FileText className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-slate-800">
                {lang === 'te'
                  ? 'ల్యాబ్ పారామీటర్ విశ్లేషణ ఈ ప్రిస్క్రిప్షన్‌కు వర్తించదు'
                  : 'Lab Parameter Analysis Applies to Blood / Lab Reports'}
              </h3>
              <p className="mt-0.5 text-xs text-slate-600">
                {lang === 'te'
                  ? 'ఈ డాక్యుమెంట్ ప్రిస్క్రిప్షన్‌గా గుర్తించబడింది. మందుల వివరాలు మరియు సులభమైన వివరణ పై భాగంలో ఇవ్వబడ్డాయి.'
                  : 'This document is detected as a Prescription, so there are no numeric lab values to compare against reference ranges. Review the Extracted Prescription Drafts and Simple Prescription Explanation above.'}
              </p>
            </div>
          </div>
          <button
            onClick={() => setShowLabTableAnyway(true)}
            className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
          >
            Add Lab Value Manually
          </button>
        </div>
      ) : (
        <div className="card overflow-hidden">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-5 py-4">
            <h2 className="text-base font-bold text-slate-900">
              Parameter Analysis ({filteredParams.length})
            </h2>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
              >
                <option value="all">All Statuses</option>
                <option value="high">High Only</option>
                <option value="low">Low Only</option>
                <option value="normal">Normal Only</option>
                <option value="unclear">Unclear / Review</option>
              </select>
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
              >
                <option value="default">Original Order</option>
                <option value="status">Flagged First</option>
                <option value="name">Alphabetical</option>
              </select>
              <button
                onClick={() => {
                  setShowAddParam(!showAddParam)
                  setEditForm({ test_name: '', result_text: '', unit: '', reference_range_text: '' })
                }}
                className="btn-secondary px-3 py-1.5 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Row
              </button>
            </div>
          </div>

          {showAddParam && (
            <form
              onSubmit={handleAddParam}
              className="grid gap-2 border-b border-slate-100 bg-slate-50 px-5 py-3 sm:grid-cols-5"
            >
              <input
                required
                placeholder="Test Name"
                className="input-field py-1.5 text-xs"
                value={editForm.test_name}
                onChange={(e) => setEditForm({ ...editForm, test_name: e.target.value })}
              />
              <input
                required
                placeholder="Result (e.g. 13.5)"
                className="input-field py-1.5 text-xs"
                value={editForm.result_text}
                onChange={(e) => setEditForm({ ...editForm, result_text: e.target.value })}
              />
              <input
                placeholder="Unit (g/dL)"
                className="input-field py-1.5 text-xs"
                value={editForm.unit}
                onChange={(e) => setEditForm({ ...editForm, unit: e.target.value })}
              />
              <input
                placeholder="Range (12.0 - 16.0)"
                className="input-field py-1.5 text-xs"
                value={editForm.reference_range_text}
                onChange={(e) => setEditForm({ ...editForm, reference_range_text: e.target.value })}
              />
              <button type="submit" className="btn-primary py-1.5 text-xs">
                Save Row
              </button>
            </form>
          )}

          <div className="overflow-x-auto">
            <table className="w-full min-w-[780px] text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3">Test</th>
                  <th className="px-4 py-3">Result</th>
                  <th className="px-4 py-3">Reference Range</th>
                  <th className="px-4 py-3">Visual Scale</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Verify / Edit</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredParams.map((p) => {
                  const isEditing = editingParam === p.id
                  const explanation = p[expField] || p.explanation_simple_en || ''
                  return (
                    <React.Fragment key={p.id}>
                      <tr className={p.needs_review && !p.verified_by_user ? 'bg-amber-50/40' : ''}>
                        <td className="px-5 py-3.5 align-top">
                          {isEditing ? (
                            <input
                              className="input-field py-1 text-xs"
                              value={editForm.test_name}
                              onChange={(e) => setEditForm({ ...editForm, test_name: e.target.value })}
                            />
                          ) : (
                            <div>
                              <p className="font-semibold text-slate-900">{p.test_name}</p>
                              {p.verified_by_user && (
                                <span className="inline-flex items-center gap-1 text-[10px] font-semibold text-teal-700">
                                  <Check className="h-3 w-3" /> Verified
                                </span>
                              )}
                            </div>
                          )}
                        </td>
                        <td className="px-4 py-3.5 align-top font-bold text-slate-900">
                          {isEditing ? (
                            <div className="flex gap-1">
                              <input
                                className="input-field w-20 py-1 text-xs"
                                value={editForm.result_text}
                                onChange={(e) =>
                                  setEditForm({ ...editForm, result_text: e.target.value })
                                }
                              />
                              <input
                                className="input-field w-16 py-1 text-xs"
                                value={editForm.unit}
                                onChange={(e) => setEditForm({ ...editForm, unit: e.target.value })}
                              />
                            </div>
                          ) : (
                            <span>
                              {p.result_text}{' '}
                              <span className="text-xs font-medium text-slate-500">{p.unit}</span>
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3.5 align-top text-xs text-slate-600">
                          {isEditing ? (
                            <input
                              className="input-field w-28 py-1 text-xs"
                              value={editForm.reference_range_text}
                              onChange={(e) =>
                                setEditForm({ ...editForm, reference_range_text: e.target.value })
                              }
                            />
                          ) : (
                            p.reference_range_text || '—'
                          )}
                        </td>
                        <td className="px-4 py-3.5 align-top">
                          <RangeBar
                            value={p.result_numeric}
                            refLow={p.ref_low}
                            refHigh={p.ref_high}
                            status={p.status}
                          />
                        </td>
                        <td className="px-4 py-3.5 align-top">
                          <StatusBadge status={p.status} />
                        </td>
                        <td className="px-4 py-3.5 align-top text-right">
                          {isEditing ? (
                            <div className="inline-flex gap-1">
                              <button
                                onClick={() => saveEdit(p.id)}
                                className="rounded-lg bg-teal-600 p-1.5 text-white hover:bg-teal-700"
                                title="Save & Verify"
                              >
                                <Check className="h-3.5 w-3.5" />
                              </button>
                              <button
                                onClick={() => setEditingParam(null)}
                                className="rounded-lg bg-slate-200 p-1.5 text-slate-700 hover:bg-slate-300"
                                title="Cancel"
                              >
                                <X className="h-3.5 w-3.5" />
                              </button>
                            </div>
                          ) : (
                            <button
                              onClick={() => startEdit(p)}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                            >
                              <Edit3 className="h-3.5 w-3.5" />
                              Edit
                            </button>
                          )}
                        </td>
                      </tr>
                      {explanation && (
                        <tr className="bg-slate-50/50">
                          <td colSpan={6} className="px-5 py-2.5">
                            <div className="flex flex-wrap items-start justify-between gap-2">
                              <p className="max-w-4xl text-xs leading-relaxed text-slate-600">
                                <strong className="text-slate-700">Meaning:</strong> {explanation}
                              </p>
                              <ReadAloudButton text={explanation} speech={speech} size="xs" />
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  )
                })}
                {filteredParams.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-5 py-8 text-center text-sm text-slate-500">
                      No matching parameters found for this filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Extracted Raw Text Accordion */}
      <details className="card p-5">
        <summary className="cursor-pointer text-sm font-bold text-slate-700">
          View Extracted OCR Text
        </summary>
        <pre className="mt-3 max-h-64 overflow-auto rounded-xl bg-slate-900 p-4 text-xs leading-relaxed text-slate-100">
          {report.extracted_text || 'No raw text recorded.'}
        </pre>
      </details>
    </div>
  )
}

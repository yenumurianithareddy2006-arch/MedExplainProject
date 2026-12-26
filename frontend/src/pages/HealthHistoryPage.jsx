import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  FileText,
  MessageSquareText,
  Search,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import { api } from '../api/client'
import { VoiceMicButton } from '../components/VoiceButton'
import { useLanguage } from '../contexts/LanguageContext'
import { useSpeech } from '../hooks/useSpeech'

const REPORT_TYPE_FILTERS = [
  'All',
  'Complete Blood Count (CBC)',
  'Lipid Profile',
  'Thyroid Panel',
  'Blood Glucose / HbA1c',
  'Liver Function Test (LFT)',
  'Kidney Function Test (KFT)',
  'Prescription',
  'General Lab Report',
]

export default function HealthHistoryPage() {
  const { lang, t } = useLanguage()
  const speech = useSpeech(lang)

  const [reports, setReports] = useState([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [reportType, setReportType] = useState('All')
  const [deleteTarget, setDeleteTarget] = useState(null)

  const loadReports = async (q = search, rt = reportType) => {
    setLoading(true)
    try {
      const list = await api.listReports({
        search: q,
        reportType: rt === 'All' ? '' : rt,
      })
      setReports(list || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadReports('', 'All')
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const timer = setTimeout(() => {
      loadReports(search, reportType)
    }, 220)
    return () => clearTimeout(timer)
  }, [search, reportType]) // eslint-disable-line react-hooks/exhaustive-deps

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return
    try {
      await api.deleteReport(deleteTarget.id)
      setDeleteTarget(null)
      await loadReports(search, reportType)
    } catch (err) {
      alert(err.message || 'Could not delete report.')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">{t.nav.history}</h1>
          <p className="mt-0.5 text-sm text-slate-600">
            Chronological history of all your uploaded medical reports & prescriptions ({reports.length}{' '}
            shown).
          </p>
        </div>
        <Link to="/upload" className="btn-primary">
          <UploadCloud className="h-4 w-4" />
          {t.nav.upload}
        </Link>
      </div>

      {/* Search & Filter Bar */}
      <div className="card flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by report title, lab name, test name, or date..."
            className="input-field pl-9"
          />
        </div>
        <VoiceMicButton
          speech={speech}
          compact
          onResult={(transcript) => setSearch(transcript)}
        />
        <select
          value={reportType}
          onChange={(e) => setReportType(e.target.value)}
          className="input-field sm:w-56"
        >
          {REPORT_TYPE_FILTERS.map((rt) => (
            <option key={rt} value={rt}>
              {rt}
            </option>
          ))}
        </select>
      </div>

      {/* Report List */}
      {loading ? (
        <div className="space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="card h-24 animate-pulse bg-slate-100" />
          ))}
        </div>
      ) : reports.length === 0 ? (
        <div className="card p-10 text-center">
          <FileText className="mx-auto h-10 w-10 text-slate-300" />
          <p className="mt-3 text-sm font-semibold text-slate-700">No reports found</p>
          <p className="mt-1 text-xs text-slate-500">
            Try changing your search filter, upload a new report, or load demo data from the Dashboard.
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <div
              key={r.id}
              className="card flex flex-col gap-4 p-5 transition hover:border-teal-200 hover:shadow-md sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="flex items-start gap-3.5">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-teal-50 text-teal-700">
                  <FileText className="h-5 w-5" />
                </div>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Link
                      to={`/reports/${r.id}`}
                      className="text-base font-bold text-slate-900 hover:text-teal-700"
                    >
                      {r.title}
                    </Link>
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
                      {r.report_type}
                    </span>
                    {r.is_demo && (
                      <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-bold text-indigo-700">
                        DEMO
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-slate-500">
                    Report Date: {r.report_date || 'N/A'}
                    {r.lab_name ? ` • ${r.lab_name}` : ''} • Uploaded:{' '}
                    {new Date(r.uploaded_at).toLocaleDateString()} • {r.parameter_count} tests
                    {r.abnormal_count > 0 && ` • ${r.abnormal_count} flagged`}
                  </p>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <Link to={`/reports/${r.id}`} className="btn-primary px-3 py-1.5 text-xs">
                  {t.common.openReport}
                </Link>
                <Link to={`/chat?reportId=${r.id}`} className="btn-secondary px-3 py-1.5 text-xs">
                  <MessageSquareText className="h-3.5 w-3.5" />
                  Chat
                </Link>
                <button
                  onClick={() => setDeleteTarget(r)}
                  className="inline-flex items-center gap-1 rounded-xl border border-rose-200 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-50"
                  title="Permanently Delete"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Permanent Deletion Confirmation Modal */}
      {deleteTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm">
          <div className="card w-full max-w-md space-y-4 p-6 shadow-2xl">
            <h3 className="text-lg font-bold text-slate-900">Permanently Delete Report?</h3>
            <p className="text-sm text-slate-600">
              This will permanently remove <strong>{deleteTarget.title}</strong>, its uploaded file,
              extracted lab values, and saved chatbot conversation history. This action cannot be
              undone.
            </p>
            <div className="flex justify-end gap-2">
              <button onClick={() => setDeleteTarget(null)} className="btn-secondary">
                {t.common.cancel}
              </button>
              <button
                onClick={handleConfirmDelete}
                className="rounded-xl bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
              >
                Delete Permanently
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

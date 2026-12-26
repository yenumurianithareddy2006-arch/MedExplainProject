import React, { useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, FileText, Loader2, Pill, UploadCloud } from 'lucide-react'
import { api } from '../api/client'
import { useLanguage } from '../contexts/LanguageContext'

const REPORT_TYPES = [
  '',
  'Complete Blood Count (CBC)',
  'Lipid Profile',
  'Thyroid Panel',
  'Blood Glucose / HbA1c',
  'Liver Function Test (LFT)',
  'Kidney Function Test (KFT)',
  'Prescription',
  'General Lab Report',
]

export default function UploadReportPage() {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const inputRef = useRef(null)

  const [file, setFile] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const [title, setTitle] = useState('')
  const [reportType, setReportType] = useState('')
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState('')
  const [uploadedReport, setUploadedReport] = useState(null)

  const handleSelectFile = (selected) => {
    setError('')
    if (!selected) return
    const okExt = /\.(pdf|jpg|jpeg|png)$/i.test(selected.name)
    if (!okExt) {
      setError('Unsupported file format. Please upload a PDF, JPG, or PNG file.')
      return
    }
    if (selected.size > 15 * 1024 * 1024) {
      setError('File exceeds 15 MB limit.')
      return
    }
    setFile(selected)
    if (!title) {
      setTitle(selected.name.replace(/\.[^.]+$/, '').replace(/[_-]+/g, ' '))
    }
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragOver(false)
    handleSelectFile(e.dataTransfer.files?.[0])
  }

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!file) {
      setError('Please select a medical report or prescription file.')
      return
    }
    setUploading(true)
    setError('')
    try {
      const fd = new FormData()
      fd.append('file', file)
      fd.append('title', title.trim())
      fd.append('report_type_override', reportType)
      const res = await api.uploadReport(fd)
      setUploadedReport(res)
    } catch (err) {
      setError(err.message || 'Upload failed. Please try again.')
    } finally {
      setUploading(false)
    }
  }

  const handleAddDraftMedicine = async (med) => {
    try {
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
        source_report_id: uploadedReport.id,
        voice_reminder: true,
        notes: med.notes || 'Confirmed by user from uploaded prescription.',
      })
      alert(`Added "${med.name}" to My Medicine schedule.`)
    } catch (err) {
      alert(err.message || 'Could not add medicine.')
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">{t.upload.title}</h1>
        <p className="mt-1 text-sm text-slate-600">{t.upload.subtitle}</p>
      </div>

      {!uploadedReport ? (
        <form onSubmit={handleUpload} className="card space-y-5 p-6">
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragOver(true)
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDrop}
            onClick={() => inputRef.current?.click()}
            className={`flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed p-10 text-center transition ${
              dragOver
                ? 'border-teal-500 bg-teal-50'
                : file
                ? 'border-teal-400 bg-teal-50/40'
                : 'border-slate-300 bg-slate-50 hover:border-teal-400 hover:bg-teal-50/30'
            }`}
          >
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              className="hidden"
              onChange={(e) => handleSelectFile(e.target.files?.[0])}
            />
            {file ? (
              <>
                <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-teal-100 text-teal-700">
                  <FileText className="h-6 w-6" />
                </div>
                <p className="mt-3 text-sm font-bold text-slate-900">{file.name}</p>
                <p className="text-xs text-slate-500">
                  {(file.size / 1024).toFixed(1)} KB • Click to replace
                </p>
              </>
            ) : (
              <>
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-white text-teal-600 shadow-sm ring-1 ring-slate-200">
                  <UploadCloud className="h-7 w-7" />
                </div>
                <p className="mt-3 text-sm font-semibold text-slate-800">{t.upload.dropHint}</p>
                <p className="mt-1 text-xs text-slate-500">{t.upload.supported}</p>
              </>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                {t.upload.customTitle}
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Annual CBC Checkup"
                className="input-field"
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                {t.upload.typeOverride}
              </label>
              <select
                value={reportType}
                onChange={(e) => setReportType(e.target.value)}
                className="input-field"
              >
                <option value="">Auto-detect Report Type</option>
                {REPORT_TYPES.filter(Boolean).map((rt) => (
                  <option key={rt} value={rt}>
                    {rt}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-sm text-rose-700">
              {error}
            </div>
          )}

          <button type="submit" disabled={uploading || !file} className="btn-primary w-full py-3">
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                {t.upload.analyzing}
              </>
            ) : (
              <>
                <UploadCloud className="h-4 w-4" />
                {t.upload.uploadBtn}
              </>
            )}
          </button>
        </form>
      ) : (
        <div className="card space-y-5 p-6">
          <div className="flex items-start gap-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
              <CheckCircle2 className="h-6 w-6" />
            </div>
            <div>
              <h2 className="text-lg font-bold text-slate-900">
                Report Extracted Successfully!
              </h2>
              <p className="text-xs text-slate-500">
                {uploadedReport.title} • {uploadedReport.report_type} • Engine:{' '}
                <code className="rounded bg-slate-100 px-1.5 py-0.5">{uploadedReport.ocr_engine}</code>
              </p>
            </div>
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Parameters Extracted</p>
              <p className="text-xl font-extrabold text-slate-900">
                {uploadedReport.parameters?.length || 0}
              </p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Report Date</p>
              <p className="text-sm font-bold text-slate-900">
                {uploadedReport.report_date || 'Not detected'}
              </p>
            </div>
            <div className="rounded-xl bg-slate-50 p-3">
              <p className="text-xs text-slate-500">Prescription Drafts</p>
              <p className="text-xl font-extrabold text-indigo-700">
                {uploadedReport.suggested_medicines?.length || 0}
              </p>
            </div>
          </div>

          {uploadedReport.suggested_medicines?.length > 0 && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-4">
              <div className="mb-2 flex items-center gap-2 text-sm font-bold text-indigo-900">
                <Pill className="h-4 w-4" />
                Draft Medicine Suggestions (Requires Your Confirmation)
              </div>
              <p className="mb-3 text-xs text-indigo-800">
                These drafts are NOT activated automatically. Confirm each against your doctor’s
                prescription before adding to My Medicine.
              </p>
              <div className="space-y-2">
                {uploadedReport.suggested_medicines.map((m, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white p-3 ring-1 ring-indigo-100"
                  >
                    <div>
                      <p className="text-sm font-semibold text-slate-900">{m.name}</p>
                      <p className="text-xs text-slate-500">
                        {m.dosage_note} • {m.meal_timing?.replace('_', ' ')}
                      </p>
                    </div>
                    <button
                      onClick={() => handleAddDraftMedicine(m)}
                      className="btn-indigo px-3 py-1.5 text-xs"
                    >
                      Confirm & Add
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex flex-wrap gap-3">
            <button
              onClick={() => navigate(`/reports/${uploadedReport.id}`)}
              className="btn-primary"
            >
              View Analysis & Explanations
            </button>
            <button
              onClick={() => navigate(`/chat?reportId=${uploadedReport.id}`)}
              className="btn-secondary"
            >
              Ask AI About This Report
            </button>
            <button
              onClick={() => {
                setUploadedReport(null)
                setFile(null)
                setTitle('')
              }}
              className="btn-secondary"
            >
              Upload Another
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

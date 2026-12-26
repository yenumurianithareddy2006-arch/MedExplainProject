import React, { useEffect, useState } from 'react'
import { BellRing, CheckCircle2, Cpu, Database, Globe, Save, Volume2 } from 'lucide-react'
import { api } from '../api/client'
import { useAuth } from '../contexts/AuthContext'
import { useLanguage } from '../contexts/LanguageContext'

export default function ProfilePage() {
  const { user, updateUser } = useAuth()
  const { t } = useLanguage()

  const [fullName, setFullName] = useState(user?.full_name || '')
  const [preferredLanguage, setPreferredLanguage] = useState(user?.preferred_language || 'en')
  const [voiceEnabled, setVoiceEnabled] = useState(user?.voice_enabled !== false)
  const [notificationsEnabled, setNotificationsEnabled] = useState(
    user?.notifications_enabled !== false
  )
  const [status, setStatus] = useState(null)
  const [savedMsg, setSavedMsg] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    api.systemStatus().then(setStatus).catch(() => {})
  }, [])

  const handleSave = async (e) => {
    e.preventDefault()
    setSaving(true)
    setSavedMsg('')
    try {
      const updated = await api.updateProfile({
        full_name: fullName.trim(),
        preferred_language: preferredLanguage,
        voice_enabled: voiceEnabled,
        notifications_enabled: notificationsEnabled,
      })
      updateUser(updated)
      setSavedMsg('Profile and language preferences saved successfully.')
    } catch (err) {
      setSavedMsg(err.message || 'Could not update profile.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-slate-900">{t.nav.profile}</h1>
        <p className="mt-1 text-sm text-slate-600">
          Manage your language, voice assistance, notification preferences, and view AI backend status.
        </p>
      </div>

      <form onSubmit={handleSave} className="card space-y-5 p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="input-field"
            />
          </div>
          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700">Email</label>
            <input type="email" disabled value={user?.email || ''} className="input-field bg-slate-50 text-slate-500" />
          </div>
        </div>

        <div>
          <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
            <Globe className="h-3.5 w-3.5 text-teal-600" />
            Default Application Language
          </label>
          <div className="grid max-w-sm grid-cols-2 gap-2.5">
            <button
              type="button"
              onClick={() => setPreferredLanguage('en')}
              className={`rounded-xl border py-2.5 text-sm font-semibold transition ${
                preferredLanguage === 'en'
                  ? 'border-teal-500 bg-teal-50 text-teal-800'
                  : 'border-slate-200 text-slate-600'
              }`}
            >
              English
            </button>
            <button
              type="button"
              onClick={() => setPreferredLanguage('te')}
              className={`rounded-xl border py-2.5 text-sm font-semibold transition ${
                preferredLanguage === 'te'
                  ? 'border-teal-500 bg-teal-50 text-teal-800'
                  : 'border-slate-200 text-slate-600'
              }`}
            >
              తెలుగు (Telugu)
            </button>
          </div>
        </div>

        <div className="space-y-3 border-t border-slate-100 pt-4">
          <label className="flex cursor-pointer items-center justify-between gap-4 rounded-xl bg-slate-50 p-3.5">
            <div className="flex items-center gap-2.5">
              <Volume2 className="h-4 w-4 text-teal-600" />
              <div>
                <p className="text-sm font-semibold text-slate-900">Voice Assistance (TTS Alerts)</p>
                <p className="text-xs text-slate-500">
                  Read due medicine reminders aloud in English or Telugu.
                </p>
              </div>
            </div>
            <input
              type="checkbox"
              checked={voiceEnabled}
              onChange={(e) => setVoiceEnabled(e.target.checked)}
              className="h-4 w-4 accent-teal-600"
            />
          </label>

          <label className="flex cursor-pointer items-center justify-between gap-4 rounded-xl bg-slate-50 p-3.5">
            <div className="flex items-center gap-2.5">
              <BellRing className="h-4 w-4 text-indigo-600" />
              <div>
                <p className="text-sm font-semibold text-slate-900">Browser Notifications</p>
                <p className="text-xs text-slate-500">
                  Display desktop notifications when a scheduled medicine dose is due.
                </p>
              </div>
            </div>
            <input
              type="checkbox"
              checked={notificationsEnabled}
              onChange={(e) => setNotificationsEnabled(e.target.checked)}
              className="h-4 w-4 accent-indigo-600"
            />
          </label>
        </div>

        {savedMsg && (
          <div className="flex items-center gap-2 rounded-xl bg-teal-50 px-3.5 py-2.5 text-xs font-semibold text-teal-800">
            <CheckCircle2 className="h-4 w-4" />
            {savedMsg}
          </div>
        )}

        <button type="submit" disabled={saving} className="btn-primary">
          <Save className="h-4 w-4" />
          {saving ? 'Saving...' : t.common.save}
        </button>
      </form>

      {/* AI & Vector Store Status Card */}
      {status && (
        <div className="card space-y-4 p-6">
          <h2 className="text-base font-bold text-slate-900">AI & RAG Knowledge Base Status</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="rounded-xl bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                <Cpu className="h-4 w-4 text-teal-600" />
                LLM Engine
              </div>
              <p className="mt-1.5 text-sm font-bold text-slate-900">
                {status.ai.groq_configured || status.ai.configured
                  ? `Live Groq (${status.ai.model}) • Key ${status.ai.groq_key_masked || 'loaded'}`
                  : 'Educational Fallback / Mock Mode'}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Vision OCR: {status.ai.vision_model || 'meta-llama/llama-4-scout-17b-16e-instruct'}
              </p>
            </div>
            <div className="rounded-xl bg-slate-50 p-4">
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                <Database className="h-4 w-4 text-indigo-600" />
                ChromaDB Vector Store
              </div>
              <p className="mt-1.5 text-sm font-bold text-slate-900">
                {status.rag.chromadb_active ? 'Connected & Seeded' : 'In-Memory KB Fallback'}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                {status.rag.document_count} trusted medical entries (MedlinePlus, WHO, NIH)
              </p>
            </div>
          </div>

          {!(status.ai.groq_configured || status.ai.configured) && (
            <div className="rounded-xl border border-indigo-200 bg-indigo-50/60 p-4 text-xs leading-relaxed text-indigo-900">
              <p className="font-bold">How to enable Live Groq AI (Free Tier):</p>
              <ol className="mt-1.5 list-inside list-decimal space-y-1">
                <li>Get a free API key from <code className="font-mono">https://console.groq.com/keys</code>.</li>
                <li>Open <code className="font-mono">backend/.env</code> (or copy <code className="font-mono">backend/.env.example</code>).</li>
                <li>Add: <code className="rounded bg-white px-1 font-mono">GROQ_API_KEY=gsk_your_key_here</code></li>
                <li>Restart the FastAPI backend server.</li>
              </ol>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

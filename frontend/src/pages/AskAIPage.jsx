import React, { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  BookOpen,
  Bot,
  Loader2,
  Send,
  ShieldAlert,
  Trash2,
  User,
} from 'lucide-react'
import { api } from '../api/client'
import { ReadAloudButton, VoiceMicButton } from '../components/VoiceButton'
import { useLanguage } from '../contexts/LanguageContext'
import { useSpeech } from '../hooks/useSpeech'

function renderChatContent(text) {
  if (!text) return null
  return text.split('\n').map((line, i) => {
    const parts = line.split(/(\*\*[^*]+\*\*)/g)
    return (
      <span key={i} className="block min-h-[0.5rem]">
        {parts.map((p, j) =>
          p.startsWith('**') && p.endsWith('**') ? (
            <strong key={j} className="font-bold">
              {p.slice(2, -2)}
            </strong>
          ) : (
            <React.Fragment key={j}>{p}</React.Fragment>
          )
        )}
      </span>
    )
  })
}

export default function AskAIPage() {
  const { lang, t } = useLanguage()
  const speech = useSpeech(lang)
  const [searchParams, setSearchParams] = useSearchParams()

  const [reports, setReports] = useState([])
  const [selectedReportId, setSelectedReportId] = useState(searchParams.get('reportId') || '')
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [loading, setLoading] = useState(true)
  const bottomRef = useRef(null)

  useEffect(() => {
    api
      .listReports()
      .then((list) => {
        setReports(list || [])
        const fromUrl = searchParams.get('reportId')
        if (fromUrl && list.some((r) => String(r.id) === fromUrl)) {
          setSelectedReportId(fromUrl)
        } else if (list.length > 0) {
          setSelectedReportId(String(list[0].id))
        }
      })
      .finally(() => setLoading(false))
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!selectedReportId) {
      setMessages([])
      return
    }
    api.getChatHistory(selectedReportId).then((hist) => setMessages(hist || []))
  }, [selectedReportId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = async (e) => {
    e?.preventDefault()
    if (!input.trim() || !selectedReportId || sending) return
    const q = input.trim()
    setInput('')
    setSending(true)

    const tempUser = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: q,
      sources: [],
      safety_refusal: false,
    }
    setMessages((prev) => [...prev, tempUser])

    try {
      const reply = await api.sendChat(selectedReportId, { message: q, language: lang })
      setMessages((prev) => [...prev, reply])
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `err-${Date.now()}`,
          role: 'assistant',
          content: err.message || 'Unable to get a response right now.',
          sources: [],
          safety_refusal: false,
        },
      ])
    } finally {
      setSending(false)
    }
  }

  const handleClear = async () => {
    if (!selectedReportId || !confirm('Clear chat history for this report?')) return
    await api.clearChat(selectedReportId)
    setMessages([])
  }

  const suggestedQuestions =
    lang === 'te'
      ? [
          'ఈ రిపోర్ట్‌లో సాధారణ పరిధి కంటే భిన్నంగా ఉన్న విలువలు ఏవి?',
          'హిమోగ్లోబిన్ (Hemoglobin) పరీక్ష దేనిని కొలుస్తుంది?',
          'నా డాక్టర్‌ను అడగవలసిన ముఖ్యమైన ప్రశ్నలు ఏవి?',
        ]
      : [
          'Which values in this report are outside the printed reference range?',
          'What does LDL Cholesterol measure in simple terms?',
          'What helpful questions should I ask my doctor about this report?',
        ]

  if (loading) return <div className="card h-96 animate-pulse bg-slate-100" />

  return (
    <div className="flex h-[calc(100vh-11rem)] min-h-[540px] flex-col gap-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">{t.nav.chat}</h1>
          <p className="text-xs text-slate-500">
            RAG Chatbot grounded in your selected report + trusted MedlinePlus / WHO / NIH knowledge base.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <select
            value={selectedReportId}
            onChange={(e) => {
              setSelectedReportId(e.target.value)
              setSearchParams({ reportId: e.target.value })
            }}
            className="input-field max-w-xs py-2 text-xs"
          >
            {reports.length === 0 && <option value="">No reports uploaded</option>}
            {reports.map((r) => (
              <option key={r.id} value={String(r.id)}>
                {r.title} ({r.report_date || 'No date'})
              </option>
            ))}
          </select>
          {selectedReportId && messages.length > 0 && (
            <button onClick={handleClear} className="btn-secondary p-2 text-rose-600" title="Clear Chat">
              <Trash2 className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Chat Thread */}
      <div className="card flex min-h-0 flex-1 flex-col overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto p-5">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-50 text-teal-700">
                <Bot className="h-7 w-7" />
              </div>
              <h2 className="mt-3 text-base font-bold text-slate-900">
                Ask About Your Report in {lang === 'te' ? 'తెలుగు' : 'English'}
              </h2>
              <p className="mt-1 max-w-md text-xs text-slate-500">
                Use the microphone button to speak your question or pick a prompt below. MedExplain
                never diagnoses diseases or suggests changing medications.
              </p>
              <div className="mt-4 flex flex-wrap justify-center gap-2">
                {suggestedQuestions.map((q) => (
                  <button
                    key={q}
                    disabled={!selectedReportId}
                    onClick={() => setInput(q)}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:border-teal-300 hover:bg-teal-50 disabled:opacity-50"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {m.role === 'assistant' && (
                <div
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-xl ${
                    m.safety_refusal
                      ? 'bg-amber-100 text-amber-700'
                      : 'bg-teal-100 text-teal-700'
                  }`}
                >
                  {m.safety_refusal ? <ShieldAlert className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                </div>
              )}

              <div
                className={`max-w-[82%] space-y-2 rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-teal-600 text-white'
                    : m.safety_refusal
                    ? 'border border-amber-200 bg-amber-50 text-amber-950'
                    : 'border border-slate-200 bg-slate-50 text-slate-800'
                }`}
              >
                <div className="space-y-1">{renderChatContent(m.content)}</div>

                {m.role === 'assistant' && (
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <ReadAloudButton
                      text={(m.content || '').replace(/\*\*/g, '').replace(/•/g, '')}
                      speech={speech}
                      size="xs"
                    />
                  </div>
                )}

                {m.sources?.length > 0 && (
                  <div className="border-t border-slate-200/70 pt-2">
                    <p className="mb-1 flex items-center gap-1 text-[10px] font-bold uppercase tracking-wide text-slate-500">
                      <BookOpen className="h-3 w-3" />
                      Cited Sources
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {m.sources.map((s, idx) => (
                        <span
                          key={idx}
                          className="rounded-lg bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700 ring-1 ring-slate-200"
                          title={s.snippet}
                        >
                          {s.source_name} — {s.title}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {m.role === 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-indigo-100 text-indigo-700">
                  <User className="h-4 w-4" />
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-teal-600" />
              Searching report & trusted medical knowledge base...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Input Bar */}
        <form
          onSubmit={handleSend}
          className="flex items-center gap-2 border-t border-slate-100 bg-white p-3"
        >
          <VoiceMicButton
            speech={speech}
            compact
            onResult={(transcript) =>
              setInput((prev) => (prev ? `${prev} ${transcript}` : transcript))
            }
          />
          <input
            type="text"
            disabled={!selectedReportId || sending}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              lang === 'te'
                ? 'మీ రిపోర్ట్ గురించి ఇక్కడ టైప్ చేయండి లేదా మైక్ నొక్కండి...'
                : 'Ask about a lab value, unit, or medical term...'
            }
            className="input-field flex-1"
          />
          <button
            type="submit"
            disabled={!selectedReportId || !input.trim() || sending}
            className="btn-primary px-4"
          >
            <Send className="h-4 w-4" />
          </button>
        </form>
      </div>
    </div>
  )
}

import React from 'react'
import { Mic, MicOff, Volume2, Square } from 'lucide-react'
import { useLanguage } from '../contexts/LanguageContext'

export function ReadAloudButton({ text, speech, label, size = 'sm' }) {
  const { t, lang } = useLanguage()
  if (!speech.ttsSupported) return null

  const cls =
    size === 'xs'
      ? 'inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-600 hover:bg-teal-50 hover:text-teal-700 hover:border-teal-200 transition'
      : 'inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-teal-50 hover:text-teal-700 hover:border-teal-200 transition'

  return (
    <button
      type="button"
      onClick={() => {
        if (speech.speaking) speech.stopSpeaking()
        else speech.speak(text, lang)
      }}
      className={cls}
      title={speech.speaking ? t.voice.stopReading : t.voice.readAloud}
    >
      {speech.speaking ? (
        <>
          <Square className="h-3.5 w-3.5 fill-rose-500 text-rose-500" />
          <span>{t.voice.stopReading}</span>
        </>
      ) : (
        <>
          <Volume2 className="h-3.5 w-3.5 text-teal-600" />
          <span>{label || t.voice.readAloud}</span>
        </>
      )}
    </button>
  )
}

export function VoiceMicButton({ speech, onResult, compact = false }) {
  const { t, lang } = useLanguage()

  const handleToggle = () => {
    if (!speech.sttSupported) {
      alert(t.voice.unsupported)
      return
    }
    if (speech.listening) {
      speech.stopListening()
    } else {
      speech.startListening(onResult)
    }
  }

  return (
    <button
      type="button"
      onClick={handleToggle}
      className={`inline-flex items-center justify-center gap-1.5 rounded-xl border font-semibold transition ${
        speech.listening
          ? 'border-rose-300 bg-rose-50 text-rose-700 animate-pulse'
          : 'border-indigo-200 bg-indigo-50 text-indigo-700 hover:bg-indigo-100'
      } ${compact ? 'p-2.5' : 'px-3 py-2 text-xs'}`}
      title={`${t.voice.listen} (${lang === 'te' ? 'te-IN' : 'en-IN'})`}
    >
      {speech.listening ? <MicOff className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
      {!compact && <span>{speech.listening ? t.voice.listening : t.voice.listen}</span>}
    </button>
  )
}

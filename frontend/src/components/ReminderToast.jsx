import React from 'react'
import { BellRing, Check, Clock, Volume2, X } from 'lucide-react'
import { useLanguage } from '../contexts/LanguageContext'
import { useReminders } from '../contexts/ReminderContext'
import { useSpeech } from '../hooks/useSpeech'

export default function ReminderToast() {
  const { activeAlert, dismissAlert, logDoseAction } = useReminders()
  const { lang, t } = useLanguage()
  const speech = useSpeech(lang)

  if (!activeAlert) return null

  const voiceMsg = t.medicine.reminderVoiceText(
    activeAlert.medicine_name,
    activeAlert.meal_timing || 'any_time'
  )

  const handleAction = async (status) => {
    if (activeAlert.isTest) {
      dismissAlert()
      return
    }
    await logDoseAction(activeAlert, status, 15)
  }

  return (
    <div className="fixed bottom-5 right-5 z-50 w-[340px] max-w-[calc(100vw-2rem)] rounded-2xl border border-teal-200 bg-white p-4 shadow-2xl shadow-teal-900/15">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-teal-100 text-teal-700">
            <BellRing className="h-5 w-5 animate-bounce" />
          </div>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wide text-teal-700">
              {activeAlert.isTest ? 'Test Medicine Alert' : 'Medicine Reminder Due'}
            </p>
            <h4 className="text-sm font-bold text-slate-900">{activeAlert.medicine_name}</h4>
          </div>
        </div>
        <button
          onClick={dismissAlert}
          className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="mt-2.5 text-xs text-slate-600">
        <p>{activeAlert.dosage_note || 'Follow your doctor’s prescription'}</p>
        <p className="mt-0.5 font-medium text-slate-700">
          Time: {activeAlert.scheduled_time} • {activeAlert.meal_timing?.replace('_', ' ')}
        </p>
      </div>

      <div className="mt-3 flex flex-wrap gap-2">
        <button
          onClick={() => handleAction('taken')}
          className="flex-1 inline-flex items-center justify-center gap-1 rounded-xl bg-teal-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-teal-700"
        >
          <Check className="h-3.5 w-3.5" />
          {t.medicine.taken}
        </button>
        <button
          onClick={() => handleAction('snoozed')}
          className="inline-flex items-center justify-center gap-1 rounded-xl border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
        >
          <Clock className="h-3.5 w-3.5" />
          {t.medicine.snooze15}
        </button>
        <button
          onClick={() => handleAction('skipped')}
          className="inline-flex items-center justify-center rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
        >
          {t.medicine.skip}
        </button>
        <button
          onClick={() => speech.speak(voiceMsg, lang)}
          className="inline-flex items-center justify-center rounded-xl border border-indigo-200 bg-indigo-50 p-1.5 text-indigo-700 hover:bg-indigo-100"
          title={t.voice.readAloud}
        >
          <Volume2 className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}

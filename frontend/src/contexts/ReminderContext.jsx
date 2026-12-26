import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { api } from '../api/client'
import { playReminderChime, useSpeech } from '../hooks/useSpeech'
import { useAuth } from './AuthContext'
import { useLanguage } from './LanguageContext'

const ReminderContext = createContext(null)

export function ReminderProvider({ children }) {
  const { user } = useAuth()
  const { lang, t } = useLanguage()
  const { speak } = useSpeech(lang)
  const [todayDoses, setTodayDoses] = useState([])
  const [activeAlert, setActiveAlert] = useState(null)
  const notifiedKeysRef = useRef(new Set())

  const triggerAlert = useCallback(
    (dose, forceSpeak = false) => {
      setActiveAlert(dose)
      playReminderChime()

      const bodyText = t.medicine.reminderVoiceText(dose.medicine_name, dose.meal_timing || 'any_time')

      if (
        (user?.notifications_enabled !== false) &&
        typeof window !== 'undefined' &&
        'Notification' in window &&
        Notification.permission === 'granted'
      ) {
        try {
          new Notification(`MedExplain Reminder: ${dose.medicine_name}`, {
            body: bodyText,
          })
        } catch {
          // ignore
        }
      }

      if ((forceSpeak || (dose.voice_reminder && user?.voice_enabled !== false))) {
        speak(bodyText, lang)
      }
    },
    [lang, speak, t.medicine, user]
  )

  const refreshSchedule = useCallback(async () => {
    if (!user) return
    try {
      const doses = await api.getTodaySchedule()
      setTodayDoses(doses || [])

      for (const d of doses || []) {
        const key = `${d.medicine_id}-${d.scheduled_date}-${d.slot_name}-${d.status}`
        if (d.is_due_now && !notifiedKeysRef.current.has(key)) {
          notifiedKeysRef.current.add(key)
          triggerAlert(d)
          break
        }
      }
    } catch {
      // ignore transient network errors
    }
  }, [triggerAlert, user])

  useEffect(() => {
    if (!user) {
      setTodayDoses([])
      setActiveAlert(null)
      return
    }
    refreshSchedule()
    const timer = setInterval(refreshSchedule, 30000)
    return () => clearInterval(timer)
  }, [refreshSchedule, user])

  const logDoseAction = async (dose, status, snoozeMinutes = 15) => {
    await api.logDose({
      medicine_id: dose.medicine_id,
      scheduled_date: dose.scheduled_date,
      slot_name: dose.slot_name,
      scheduled_time: dose.scheduled_time,
      status,
      snooze_minutes: snoozeMinutes,
    })
    if (
      activeAlert &&
      activeAlert.medicine_id === dose.medicine_id &&
      activeAlert.slot_name === dose.slot_name
    ) {
      setActiveAlert(null)
    }
    await refreshSchedule()
  }

  const testVoiceReminder = () => {
    triggerAlert(
      {
        medicine_id: -1,
        medicine_name: 'Metformin 500mg (Sample Test)',
        dosage_note: '1 tablet as prescribed by doctor',
        meal_timing: 'after_food',
        slot_name: 'morning',
        scheduled_time: new Date().toTimeString().slice(0, 5),
        scheduled_date: new Date().toISOString().slice(0, 10),
        voice_reminder: true,
        isTest: true,
      },
      true
    )
  }

  return (
    <ReminderContext.Provider
      value={{
        todayDoses,
        activeAlert,
        dismissAlert: () => setActiveAlert(null),
        refreshSchedule,
        logDoseAction,
        testVoiceReminder,
      }}
    >
      {children}
    </ReminderContext.Provider>
  )
}

export function useReminders() {
  return useContext(ReminderContext)
}

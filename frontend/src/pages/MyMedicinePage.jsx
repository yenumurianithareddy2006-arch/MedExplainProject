import React, { useEffect, useState } from 'react'
import {
  BellRing,
  Check,
  Clock,
  Edit3,
  Pause,
  Pill,
  Play,
  Plus,
  Trash2,
  Volume2,
  X,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api } from '../api/client'
import { useLanguage } from '../contexts/LanguageContext'
import { useReminders } from '../contexts/ReminderContext'

const WEEKDAYS = [
  { key: 'mon', label: 'Mon' },
  { key: 'tue', label: 'Tue' },
  { key: 'wed', label: 'Wed' },
  { key: 'thu', label: 'Thu' },
  { key: 'fri', label: 'Fri' },
  { key: 'sat', label: 'Sat' },
  { key: 'sun', label: 'Sun' },
]

const SLOT_DEFAULTS = {
  morning: '08:00',
  afternoon: '14:00',
  evening: '18:00',
  night: '21:00',
}

const emptyForm = () => ({
  name: '',
  purpose_note: '',
  dosage_note: '1 tablet as prescribed',
  meal_timing: 'after_food',
  frequency_type: 'daily',
  days_of_week: ['mon'],
  time_slots: [{ slot: 'morning', time: '08:00' }],
  start_date: new Date().toISOString().slice(0, 10),
  end_date: '',
  voice_reminder: true,
  notes: '',
})

export default function MyMedicinePage() {
  const { t } = useLanguage()
  const { todayDoses, refreshSchedule, logDoseAction, testVoiceReminder } = useReminders()

  const [medicines, setMedicines] = useState([])
  const [adherence, setAdherence] = useState(null)
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [form, setForm] = useState(emptyForm())
  const [notifPerm, setNotifPerm] = useState(
    typeof window !== 'undefined' && 'Notification' in window ? Notification.permission : 'unsupported'
  )

  const loadAll = async () => {
    try {
      const [meds, adh] = await Promise.all([api.listMedicines(), api.getWeeklyAdherence()])
      setMedicines(meds || [])
      setAdherence(adh)
      await refreshSchedule()
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const requestNotifPermission = async () => {
    if (!('Notification' in window)) return
    const res = await Notification.requestPermission()
    setNotifPerm(res)
  }

  const toggleSlot = (slotKey) => {
    setForm((prev) => {
      const exists = prev.time_slots.some((s) => s.slot === slotKey)
      if (exists) {
        if (prev.time_slots.length === 1) return prev // keep at least 1
        return { ...prev, time_slots: prev.time_slots.filter((s) => s.slot !== slotKey) }
      }
      return {
        ...prev,
        time_slots: [...prev.time_slots, { slot: slotKey, time: SLOT_DEFAULTS[slotKey] }],
      }
    })
  }

  const updateSlotTime = (slotKey, time) => {
    setForm((prev) => ({
      ...prev,
      time_slots: prev.time_slots.map((s) => (s.slot === slotKey ? { ...s, time } : s)),
    }))
  }

  const toggleDay = (dayKey) => {
    setForm((prev) => {
      if (prev.frequency_type === 'weekly') {
        return { ...prev, days_of_week: [dayKey] }
      }
      const exists = prev.days_of_week.includes(dayKey)
      const next = exists
        ? prev.days_of_week.filter((d) => d !== dayKey)
        : [...prev.days_of_week, dayKey]
      return { ...prev, days_of_week: next.length ? next : [dayKey] }
    })
  }

  const handleSave = async (e) => {
    e.preventDefault()
    try {
      const payload = {
        ...form,
        end_date: form.end_date || null,
        confirmed_by_user: true,
      }
      if (editingId) {
        await api.updateMedicine(editingId, payload)
      } else {
        await api.createMedicine(payload)
      }
      setShowForm(false)
      setEditingId(null)
      setForm(emptyForm())
      await loadAll()
    } catch (err) {
      alert(err.message || 'Could not save medicine schedule.')
    }
  }

  const handleEdit = (m) => {
    setEditingId(m.id)
    setForm({
      name: m.name,
      purpose_note: m.purpose_note || '',
      dosage_note: m.dosage_note || '',
      meal_timing: m.meal_timing || 'after_food',
      frequency_type: m.frequency_type || 'daily',
      days_of_week: m.days_of_week?.length ? m.days_of_week : ['mon'],
      time_slots: m.time_slots?.length ? m.time_slots : [{ slot: 'morning', time: '08:00' }],
      start_date: m.start_date,
      end_date: m.end_date || '',
      voice_reminder: m.voice_reminder,
      notes: m.notes || '',
    })
    setShowForm(true)
  }

  const handlePauseToggle = async (m) => {
    await api.updateMedicine(m.id, { is_active: !m.is_active })
    await loadAll()
  }

  const handleDelete = async (id) => {
    if (!confirm('Delete this medicine schedule?')) return
    await api.deleteMedicine(id)
    await loadAll()
  }

  const handleDoseAction = async (dose, status) => {
    await logDoseAction(dose, status, 15)
    await loadAll()
  }

  if (loading) return <div className="card h-64 animate-pulse bg-slate-100" />

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900">{t.medicine.title}</h1>
          <p className="mt-0.5 text-sm text-slate-600">{t.medicine.subtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {notifPerm === 'default' && (
            <button onClick={requestNotifPermission} className="btn-secondary text-xs">
              <BellRing className="h-4 w-4 text-indigo-600" />
              Enable Notifications
            </button>
          )}
          <button onClick={testVoiceReminder} className="btn-secondary text-xs">
            <Volume2 className="h-4 w-4 text-teal-600" />
            {t.medicine.testAlert}
          </button>
          <button
            onClick={() => {
              setEditingId(null)
              setForm(emptyForm())
              setShowForm(true)
            }}
            className="btn-primary text-xs"
          >
            <Plus className="h-4 w-4" />
            {t.medicine.addMedicine}
          </button>
        </div>
      </div>

      {/* Add / Edit Medicine Modal/Card */}
      {showForm && (
        <form onSubmit={handleSave} className="card space-y-4 border-teal-200 p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">
              {editingId ? 'Edit Medicine Schedule' : t.medicine.addMedicine}
            </h2>
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <p className="rounded-xl bg-amber-50 px-3 py-2 text-xs font-medium text-amber-800">
            Reminder: Enter only medicines and schedules confirmed from your doctor’s prescription.
          </p>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Medicine Name *
              </label>
              <input
                required
                className="input-field"
                placeholder="e.g., Metformin 500mg"
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Purpose Note (optional)
              </label>
              <input
                className="input-field"
                placeholder="e.g., Diabetes / BP / Vitamin"
                value={form.purpose_note}
                onChange={(e) => setForm({ ...form, purpose_note: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Dosage Note
              </label>
              <input
                className="input-field"
                placeholder="e.g., 1 tablet as prescribed"
                value={form.dosage_note}
                onChange={(e) => setForm({ ...form, dosage_note: e.target.value })}
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-4">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Meal Timing</label>
              <select
                className="input-field"
                value={form.meal_timing}
                onChange={(e) => setForm({ ...form, meal_timing: e.target.value })}
              >
                <option value="before_food">Before Food</option>
                <option value="after_food">After Food</option>
                <option value="with_food">With Food</option>
                <option value="any_time">Any Time</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Frequency</label>
              <select
                className="input-field"
                value={form.frequency_type}
                onChange={(e) => setForm({ ...form, frequency_type: e.target.value })}
              >
                <option value="daily">Every Day</option>
                <option value="weekly">Weekly Once</option>
                <option value="custom_days">Custom Days of Week</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">Start Date *</label>
              <input
                type="date"
                required
                className="input-field"
                value={form.start_date}
                onChange={(e) => setForm({ ...form, start_date: e.target.value })}
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                End Date (optional)
              </label>
              <input
                type="date"
                className="input-field"
                value={form.end_date}
                onChange={(e) => setForm({ ...form, end_date: e.target.value })}
              />
            </div>
          </div>

          {(form.frequency_type === 'weekly' || form.frequency_type === 'custom_days') && (
            <div>
              <label className="mb-1.5 block text-xs font-semibold text-slate-700">
                {form.frequency_type === 'weekly' ? 'Select Day of Week' : 'Select Days of Week'}
              </label>
              <div className="flex flex-wrap gap-2">
                {WEEKDAYS.map((d) => {
                  const active = form.days_of_week.includes(d.key)
                  return (
                    <button
                      type="button"
                      key={d.key}
                      onClick={() => toggleDay(d.key)}
                      className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                        active
                          ? 'border-teal-500 bg-teal-600 text-white'
                          : 'border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
                      }`}
                    >
                      {d.label}
                    </button>
                  )
                })}
              </div>
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-slate-700">
              Time Slots & Custom Times
            </label>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {Object.keys(SLOT_DEFAULTS).map((slotKey) => {
                const match = form.time_slots.find((s) => s.slot === slotKey)
                return (
                  <div
                    key={slotKey}
                    className={`rounded-xl border p-3 transition ${
                      match ? 'border-teal-400 bg-teal-50/50' : 'border-slate-200 bg-slate-50/50'
                    }`}
                  >
                    <label className="flex cursor-pointer items-center gap-2 text-xs font-semibold capitalize text-slate-800">
                      <input
                        type="checkbox"
                        checked={Boolean(match)}
                        onChange={() => toggleSlot(slotKey)}
                        className="accent-teal-600"
                      />
                      {slotKey}
                    </label>
                    {match && (
                      <input
                        type="time"
                        value={match.time}
                        onChange={(e) => updateSlotTime(slotKey, e.target.value)}
                        className="input-field mt-2 py-1 text-xs"
                      />
                    )}
                  </div>
                )
              })}
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={form.voice_reminder}
              onChange={(e) => setForm({ ...form, voice_reminder: e.target.checked })}
              className="accent-teal-600"
            />
            Announce reminder aloud in English / Telugu when due
          </label>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="btn-secondary"
            >
              {t.common.cancel}
            </button>
            <button type="submit" className="btn-primary">
              {editingId ? 'Update Schedule' : 'Confirm & Save Schedule'}
            </button>
          </div>
        </form>
      )}

      {/* Today's Dose Tracker + Weekly Adherence Chart */}
      <div className="grid gap-6 lg:grid-cols-12">
        <div className="card p-5 lg:col-span-7">
          <h2 className="mb-4 text-base font-bold text-slate-900">{t.medicine.todayTracker}</h2>
          {todayDoses.length === 0 ? (
            <p className="rounded-xl bg-slate-50 p-6 text-center text-sm text-slate-500">
              {t.dashboard.noMedsToday}
            </p>
          ) : (
            <div className="space-y-3">
              {todayDoses.map((d) => (
                <div
                  key={`${d.medicine_id}-${d.slot_name}`}
                  className="flex flex-col gap-3 rounded-xl border border-slate-100 bg-slate-50/70 p-3.5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-sm font-bold text-slate-900">{d.medicine_name}</p>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                          d.status === 'taken'
                            ? 'bg-emerald-100 text-emerald-700'
                            : d.status === 'skipped'
                            ? 'bg-slate-200 text-slate-600'
                            : d.status === 'snoozed'
                            ? 'bg-amber-100 text-amber-800'
                            : 'bg-indigo-100 text-indigo-700'
                        }`}
                      >
                        {t.statuses[d.status] || d.status}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      {d.scheduled_time} • {d.slot_name} • {d.meal_timing.replace('_', ' ')} •{' '}
                      {d.dosage_note}
                    </p>
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    <button
                      onClick={() => handleDoseAction(d, 'taken')}
                      className="inline-flex items-center gap-1 rounded-lg bg-teal-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-teal-700"
                    >
                      <Check className="h-3.5 w-3.5" />
                      {t.medicine.taken}
                    </button>
                    <button
                      onClick={() => handleDoseAction(d, 'snoozed')}
                      className="inline-flex items-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                    >
                      <Clock className="h-3.5 w-3.5" />
                      {t.medicine.snooze15}
                    </button>
                    <button
                      onClick={() => handleDoseAction(d, 'skipped')}
                      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                    >
                      {t.medicine.skip}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5 lg:col-span-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">{t.medicine.weeklyAdherence}</h2>
            <span className="rounded-full bg-teal-50 px-2.5 py-0.5 text-xs font-bold text-teal-700">
              {adherence?.overall_pct ?? 0}% Taken
            </span>
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={adherence?.days || []} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="day_label" tick={{ fontSize: 11, fill: '#64748b' }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: '#64748b' }} />
                <Tooltip contentStyle={{ borderRadius: '10px', fontSize: '12px' }} />
                <Bar dataKey="taken" name="Taken" stackId="a" fill="#0d9488" radius={[0, 0, 0, 0]} />
                <Bar dataKey="skipped" name="Skipped" stackId="a" fill="#cbd5e1" />
                <Bar dataKey="pending" name="Pending" stackId="a" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2 text-xs text-slate-500">
            {adherence?.total_taken ?? 0} taken out of {adherence?.total_scheduled ?? 0} scheduled
            doses in the last 7 days.
          </p>
        </div>
      </div>

      {/* All Medicine Schedules List */}
      <div className="card p-5">
        <h2 className="mb-4 text-base font-bold text-slate-900">
          Saved Schedules ({medicines.length})
        </h2>
        {medicines.length === 0 ? (
          <p className="rounded-xl bg-slate-50 p-6 text-center text-sm text-slate-500">
            No medicines added yet. Click <strong>{t.medicine.addMedicine}</strong> or upload a
            prescription.
          </p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {medicines.map((m) => (
              <div
                key={m.id}
                className={`rounded-2xl border p-4 transition ${
                  m.is_active ? 'border-slate-200 bg-white' : 'border-slate-200 bg-slate-50 opacity-75'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-700">
                      <Pill className="h-5 w-5" />
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <h3 className="text-sm font-bold text-slate-900">{m.name}</h3>
                        {m.is_demo && (
                          <span className="rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-bold text-indigo-700">
                            DEMO
                          </span>
                        )}
                        {!m.is_active && (
                          <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-bold text-slate-600">
                            PAUSED
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-slate-500">
                        {m.purpose_note || 'No purpose note'} • {m.dosage_note}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-medium text-slate-600">
                  <span className="rounded-lg bg-slate-100 px-2 py-0.5 capitalize">
                    {m.frequency_type.replace('_', ' ')}
                  </span>
                  <span className="rounded-lg bg-slate-100 px-2 py-0.5 capitalize">
                    {m.meal_timing.replace('_', ' ')}
                  </span>
                  {m.time_slots.map((s) => (
                    <span
                      key={s.slot}
                      className="rounded-lg bg-teal-50 px-2 py-0.5 font-semibold text-teal-700"
                    >
                      {s.slot}: {s.time}
                    </span>
                  ))}
                </div>

                <div className="mt-3 flex items-center justify-end gap-1.5 border-t border-slate-100 pt-2.5">
                  <button
                    onClick={() => handleEdit(m)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    {t.common.edit}
                  </button>
                  <button
                    onClick={() => handlePauseToggle(m)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50"
                  >
                    {m.is_active ? (
                      <>
                        <Pause className="h-3.5 w-3.5" /> {t.common.pause}
                      </>
                    ) : (
                      <>
                        <Play className="h-3.5 w-3.5" /> {t.common.resume}
                      </>
                    )}
                  </button>
                  <button
                    onClick={() => handleDelete(m.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-700 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

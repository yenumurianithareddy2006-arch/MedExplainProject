import React from 'react'
import { AlertTriangle, CheckCircle2, HelpCircle, ArrowDown, ArrowUp } from 'lucide-react'
import { useLanguage } from '../contexts/LanguageContext'

export function StatusBadge({ status }) {
  const { t } = useLanguage()
  const s = (status || 'unclear').toLowerCase()

  const styles = {
    normal: 'bg-teal-50 text-teal-800 border-teal-200',
    low: 'bg-amber-50 text-amber-800 border-amber-200',
    high: 'bg-rose-50 text-rose-800 border-rose-200',
    unclear: 'bg-slate-100 text-slate-700 border-slate-300',
  }

  const icons = {
    normal: <CheckCircle2 className="h-3.5 w-3.5 text-teal-600" />,
    low: <ArrowDown className="h-3.5 w-3.5 text-amber-600" />,
    high: <ArrowUp className="h-3.5 w-3.5 text-rose-600" />,
    unclear: <HelpCircle className="h-3.5 w-3.5 text-slate-500" />,
  }

  const label = t.statuses[s] || s

  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
        styles[s] || styles.unclear
      }`}
    >
      {icons[s] || icons.unclear}
      {label}
    </span>
  )
}

export function RangeBar({ value, refLow, refHigh, status }) {
  if (value === null || value === undefined || (refLow === null && refHigh === null)) {
    return (
      <div className="flex items-center gap-1.5 text-xs text-slate-400">
        <AlertTriangle className="h-3.5 w-3.5" />
        <span>No visual scale</span>
      </div>
    )
  }

  const low = refLow !== null && refLow !== undefined ? refLow : 0
  const high = refHigh !== null && refHigh !== undefined ? refHigh : low + Math.max(value * 1.4, 10)
  const span = Math.max(high - low, 1)
  const minDomain = Math.max(0, low - span * 0.4)
  const maxDomain = high + span * 0.4
  const total = Math.max(maxDomain - minDomain, 1)

  const clampPct = (n) => Math.max(2, Math.min(98, ((n - minDomain) / total) * 100))
  const normalStart = clampPct(low)
  const normalEnd = clampPct(high)
  const markerPos = clampPct(value)

  const dotColor =
    status === 'high'
      ? 'bg-rose-600 ring-rose-200'
      : status === 'low'
      ? 'bg-amber-500 ring-amber-200'
      : 'bg-teal-600 ring-teal-200'

  return (
    <div className="w-32 sm:w-40">
      <div className="relative h-2 w-full overflow-visible rounded-full bg-slate-200">
        <div
          className="absolute top-0 h-2 rounded-full bg-teal-300/80"
          style={{
            left: `${normalStart}%`,
            width: `${Math.max(4, normalEnd - normalStart)}%`,
          }}
        />
        <span
          className={`absolute top-1/2 h-3.5 w-3.5 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ${dotColor}`}
          style={{ left: `${markerPos}%` }}
          title={`Value: ${value}`}
        />
      </div>
      <div className="mt-1 flex justify-between text-[10px] text-slate-400">
        <span>{refLow !== null ? refLow : '0'}</span>
        <span>{refHigh !== null ? refHigh : '∞'}</span>
      </div>
    </div>
  )
}

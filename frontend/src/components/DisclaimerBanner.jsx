import React from 'react'
import { ShieldAlert } from 'lucide-react'
import { useLanguage } from '../contexts/LanguageContext'

export default function DisclaimerBanner({ compact = false }) {
  const { t } = useLanguage()
  return (
    <div
      className={`flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/90 text-amber-900 ${
        compact ? 'px-3 py-2 text-xs' : 'px-4 py-2.5 text-xs sm:text-sm'
      }`}
      role="alert"
    >
      <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
      <p className="leading-snug font-medium">{t.disclaimerShort}</p>
    </div>
  )
}
